#!/usr/bin/env bash
# Environment "blackbear": BlackBear-ASR through its own package, blackbear_ice, which pins torch 2.11
# and transformers 5.14 (older than the shared hf environment) and ships Triton kernels for Barbet's
# Mamba layers.
#
#   bash adapters/envs/blackbear.sh            build from the pinned blackbear.txt
#   bash adapters/envs/blackbear.sh --compile  re-resolve blackbear.in into blackbear.txt, then build
source "$(dirname "${BASH_SOURCE[0]}")/_lib.sh"

make_env blackbear 3.12
if [ "${1:-}" = "--compile" ]; then
	compile_lock
fi
install_locked
# The commit is the git component of adapters/models/blackbear-asr.toml; change both together.
clone_pinned https://github.com/OpenFormosa/blackbear-asr 55ea058abc3309333370fe75c3e65bd38d71a934 blackbear-asr
uv pip install --python "$PY" --no-deps -e "$ENV_DIR/src/blackbear-asr"
install_twasr
