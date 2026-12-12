#!/usr/bin/env bash
# TARGET=npc|nemu. Optional RT_DIR, SKIP_FILE, DIFF, MAXCYC, WALL, LOGDIR,
# OUT, SOC_BIN, REF_SO, NEMU_BIN. Keep the established shell entry point.
set -eu
exec python3 "$(dirname "$0")/riscv_tests_run.py" "$@"
