#!/usr/bin/env bash
# Environment "mimo": Xiaomi MiMo-V2.5-ASR, run through the vendor's own inference code at a
# pinned commit. It needs torch 2.6, transformers 4.49 and flash-attn 2.7.4, which conflict with hf.
#
#   bash adapters/envs/mimo.sh            build from the pinned mimo.txt
#   bash adapters/envs/mimo.sh --compile  re-resolve mimo.in into mimo.txt, then build
source "$(dirname "${BASH_SOURCE[0]}")/_lib.sh"

make_env mimo 3.12
if [ "${1:-}" = "--compile" ]; then
	compile_lock --generate-hashes
fi
install_locked
clone_pinned https://github.com/XiaomiMiMo/MiMo-V2.5-ASR.git 4032c95f1d9c33873f8eb29c38422ce2df5bd605 MiMo-V2.5-ASR
install_twasr
