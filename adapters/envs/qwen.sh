#!/usr/bin/env bash
# Environment "qwen": Qwen3-ASR 1.7B and 0.6B through the vendor's qwen-asr package (Transformers
# backend). qwen-asr pins transformers 4.57.6, which conflicts with the hf environment.
#
#   bash adapters/envs/qwen.sh            build from the pinned qwen.txt
#   bash adapters/envs/qwen.sh --compile  re-resolve qwen.in into qwen.txt, then build
source "$(dirname "${BASH_SOURCE[0]}")/_lib.sh"

make_env qwen 3.12
if [ "${1:-}" = "--compile" ]; then
	compile_lock
fi
install_locked
install_twasr
