#!/usr/bin/env bash
# Environment "hf": Transformers-native models (Whisper family, Cohere Transcribe, Fun-ASR-Nano,
# Nemotron) and faster-whisper (Taiwan Tongues).
#
# Not installed here: faster-whisper's CTranslate2 loads CUDA 12 cuBLAS (libcublas.so.12) from the
# system, while this environment's torch ships CUDA 13 libraries only.
#
#   bash adapters/envs/hf.sh            build from the pinned hf.txt
#   bash adapters/envs/hf.sh --compile  re-resolve hf.in into hf.txt, then build
source "$(dirname "${BASH_SOURCE[0]}")/_lib.sh"

make_env hf 3.12
if [ "${1:-}" = "--compile" ]; then
	compile_lock
fi
install_locked
install_twasr
