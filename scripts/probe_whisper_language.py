"""Show which language token a Whisper registry model uses, without printing any transcript.

Run in the model's environment from the repository root, with the model selected:

    TWASR_MODEL=adapters/models/breeze-asr-26.toml HF_HUB_OFFLINE=1 PYTHONPATH=. \\
        $TWASR_ENVS/hf/bin/python scripts/probe_whisper_language.py MANIFEST > probe.json
"""

import collections
import json
import statistics
import sys

import soundfile
import torch

from adapters import whisper_hf


def main(manifest: str) -> dict:
    rows = [json.loads(line) for line in open(manifest, encoding="utf-8")]
    model, processor, network = whisper_hf._engine()
    names = processor.tokenizer.convert_ids_to_tokens
    special = set(processor.tokenizer.all_special_ids)
    calls: list[list[int]] = []

    def record(module, args, kwargs):
        ids = kwargs.get("input_ids", args[0] if args else None)
        if ids is not None and set(ids[0].tolist()) <= special:
            calls.append(ids[0].tolist())

    hook = network.model.decoder.register_forward_pre_hook(record, with_kwargs=True)
    prompts = {}
    first: dict[str, dict] = {}
    for row in rows:
        first.setdefault(row["language"], row)
    for language, row in [*first.items(), ("", rows[0])]:
        calls.clear()
        whisper_hf.transcribe(row["audio"], language)
        prompts[language or "(hint withheld)"] = [names(ids) for ids in calls]
    hook.remove()

    start = network.generation_config.decoder_start_token_id
    languages = torch.tensor(sorted(network.generation_config.lang_to_id.values()), device=network.device)
    found = collections.defaultdict(lambda: {"detected": collections.Counter(), "own_prefix": collections.Counter()})
    mass = collections.defaultdict(list)
    for row in rows:
        audio, rate = soundfile.read(row["audio"], dtype="float32", always_2d=True)
        features = processor(audio.mean(axis=1), sampling_rate=rate, return_tensors="pt").input_features
        prefix = [start]
        with torch.inference_mode():
            encoded = network.model.encoder(features.to(network.device, network.dtype))
            detected = int(network.detect_language(encoder_outputs=encoded)[0])
            found[row["language"]]["detected"][names(detected)] += 1
            for _ in range(3):
                ids = torch.tensor([prefix], device=network.device)
                probs = network(encoder_outputs=encoded, decoder_input_ids=ids).logits[0, -1].float().softmax(-1)
                if len(prefix) == 1:
                    mass[row["language"]].append(float(probs[languages].sum()))
                prefix.append(int(probs.argmax()))
        found[row["language"]]["own_prefix"][" ".join(names(prefix[1:]))] += 1

    return {
        "model": model.name,
        "manifest": manifest,
        "adapter_prompts": prompts,
        "languages": {
            language: {
                "clips": sum(counts["detected"].values()),
                "detected": dict(counts["detected"].most_common()),
                "language_mass": round(statistics.mean(mass[language]), 4),
                "own_prefix": dict(counts["own_prefix"].most_common()),
            }
            for language, counts in found.items()
        },
    }


if __name__ == "__main__":
    json.dump(main(sys.argv[1]), sys.stdout, indent=1, ensure_ascii=False)
    print()
