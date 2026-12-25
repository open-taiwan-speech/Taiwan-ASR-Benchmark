#!/usr/bin/env bash
# Environment "firered": FireRedASR2-AED and FireRedASR2-LLM, run through the vendor's own code.
#
#   bash adapters/envs/firered.sh            build from the pinned firered.txt
#   bash adapters/envs/firered.sh --compile  re-resolve firered.in into firered.txt, then build
source "$(dirname "${BASH_SOURCE[0]}")/_lib.sh"

make_env firered 3.12
if [ "${1:-}" = "--compile" ]; then
	compile_lock
fi
install_locked
clone_pinned https://github.com/FireRedTeam/FireRedASR2S 4e7d9aaf4482a47cec1724807026b9b151926eb5 FireRedASR2S
install_twasr
