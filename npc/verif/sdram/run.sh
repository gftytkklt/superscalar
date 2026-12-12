#!/usr/bin/env bash
# Separate 64-to-32 bridge and 32-bit SDRAM controller regressions.
set -euo pipefail
cd "$(dirname "$0")"
perip="$(cd ../../ysyxSoC/perip && pwd)"
work=$(mktemp -d "${TMPDIR:-/tmp}/npc-sdram.XXXXXXXX")
trap 'rm -rf -- "$work"' EXIT

build_tb() {
  local top=$1
  shift
  verilator --binary -j 4 -Wno-fatal --timescale 1ns/1ps -O2 --top-module "$top" \
    --Mdir "$work/$top" "$@" -o test >/dev/null
}

run_tb() {
  local top=$1 marker=$2 log="$work/$1.log"
  shift 2
  "$work/$top/test" "$@" 2>&1 | tee "$log"
  if [[ $(grep -Fxc "$marker" "$log") != 1 ]] ||
      grep -Eq 'MISMATCH|TIMEOUT|FAILURES|%Error|%Fatal' "$log"; then
    echo "Invalid $top result" >&2
    return 1
  fi
}

build_tb tb_axi64to32 "$perip/amba/axi64to32.v" tb_axi64to32.sv
run_tb tb_axi64to32 '[BRIDGE] ALL PASS'
build_tb tb "$perip/sdram/sdram_top_axi.v" \
  "$perip/sdram/core_sdram_axi4/sdram_axi.v" \
  "$perip/sdram/core_sdram_axi4/sdram_axi_core.v" \
  "$perip/sdram/core_sdram_axi4/sdram_axi_pmem.v" \
  "$perip/sdram/sdram.v" tb_sdram_ctrl.sv
run_tb tb '[TB] ALL PASS' "$@"
for test in A B C D E F G H I; do
  [[ $(grep -c "^\\[TB\\] $test " "$work/tb.log") == 1 ]] || {
    echo "Missing or duplicate test $test" >&2
    exit 1
  }
done
