"""Transcribe benchmark segments with a Whisper-architecture model (scratch venv, outside the repo).

usage: transcribe.py MODEL_ID OUT_DIR [LANG ...]
Writes OUT_DIR/<lang>.jsonl with {"id","text"} per segment. Greedy decoding, fp16, language hint
zh for zh-TW/nan-TW/hak-TW and en for en, task=transcribe, no prompt, no timestamps.
"""
import json, os, sys, time
import soundfile as sf
import torch
from transformers import WhisperForConditionalGeneration, WhisperProcessor

DATA = "/mnt/HDD2/proj_benchmark/Taiwan-ASR-Benchmark/data"
META = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "realdata", "meta")
HINT = {"zh-TW": "zh", "nan-TW": "zh", "hak-TW": "zh", "en": "en"}

def main(model_id, out_dir, *langs):
    langs = langs or ("zh-TW", "en", "nan-TW", "hak-TW")
    os.makedirs(out_dir, exist_ok=True)
    proc = WhisperProcessor.from_pretrained(model_id)
    model = WhisperForConditionalGeneration.from_pretrained(model_id, torch_dtype=torch.float16).cuda().eval()
    for lang in langs:
        rows = [json.loads(x) for x in open(f"{META}/{lang}.jsonl", encoding="utf-8")]
        rows.sort(key=lambda r: -r["duration"])
        out_path = f"{out_dir}/{lang}.jsonl"
        t0 = time.time(); audio_s = 0.0
        with open(out_path, "w", encoding="utf-8") as out:
            for i in range(0, len(rows), 16):
                batch = rows[i:i + 16]
                wavs = []
                for r in batch:
                    wav, sr = sf.read(f"{DATA}/{lang}/{r['file_name']}", dtype="float32")
                    assert sr == 16000 and wav.ndim == 1
                    wavs.append(wav); audio_s += len(wav) / sr
                feats = proc(wavs, sampling_rate=16000, return_tensors="pt", return_attention_mask=True)
                with torch.no_grad():
                    ids = model.generate(feats.input_features.cuda().half(), attention_mask=feats.attention_mask.cuda(),
                                         language=HINT[lang], task="transcribe", num_beams=1, do_sample=False,
                                         max_new_tokens=440)
                texts = proc.batch_decode(ids, skip_special_tokens=True)
                for r, t in zip(batch, texts):
                    out.write(json.dumps({"id": r["id"], "text": t.strip()}, ensure_ascii=False) + "\n")
        print(f"{model_id} {lang}: {len(rows)} segs, {audio_s/3600:.2f} h audio, {time.time()-t0:.0f} s wall", flush=True)

if __name__ == "__main__":
    main(*sys.argv[1:])
