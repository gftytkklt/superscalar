#!/usr/bin/env python3
"""B4-Q3 分支预测估算。需同次运行的取指、WB 和对应的 32 位指令反汇编。"""
import argparse
from pathlib import Path

import b4_quant_eval as b4q1
from amat_report import parse_log


def pht_predictor(conds, bits=10):
    """2-bit 饱和计数器 PHT（PC[bits+1:2] 索引），返回 (mispred, 状态表大小)。"""
    n = 1 << bits
    pht = [1] * n  # weakly not-taken
    mis = 0
    for pc, taken, _ in conds:
        idx = (pc >> 2) & (n - 1)
        if (pht[idx] >= 2) != taken:
            mis += 1
        pht[idx] = min(3, pht[idx] + 1) if taken else max(0, pht[idx] - 1)
    return mis, n


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--trace", required=True)
    ap.add_argument("--retire-trace", required=True)
    ap.add_argument("--objdump", required=True)
    ap.add_argument("--perf-log", type=Path, help="同次仿真的完整 PERF=1 日志，用于推算 IPC")
    ap.add_argument("--out", type=Path, default=Path("tmp/b4_q3"))
    args = ap.parse_args()

    instr = b4q1.parse_objdump(args.objdump)
    fetch, ret = b4q1.paired_streams(args, instr)
    cycles = None
    if args.perf_log:
        try:
            run = parse_log(args.perf_log.read_text())
        except (ValueError, OSError) as exc:
            ap.error(str(exc))
        if (len(ret) != run["retire"] or ret[-1] != run["pc"] or
                len(fetch) != run["ic"]["hit"] + run["ic"]["miss"]):
            ap.error("PERF 日志与 WB 数、结束 PC 或取指请求数不符")
        cycles = run["cycles"]

    conds, jal, jalr, fences = [], 0, 0, 0
    for i, pc in enumerate(ret):
        it = instr[pc]
        if it["kind"] == "branch":
            fall = (pc + 4) & 0xffffffff
            target = it["target"]
            if (i + 1 == len(ret) or target in (None, fall) or
                    ret[i + 1] not in (fall, target)):
                ap.error(f"0x{pc:08x} 无法从下一 WB PC 唯一判断方向")
            conds.append((pc, ret[i + 1] == target, target))
        elif it["kind"] == "jal":
            jal += 1
        elif it["kind"] == "jalr":
            jalr += 1
        elif it["mn"] == "fence.i":
            fences += 1

    taken = sum(tk for _, tk, _ in conds)
    ntaken = len(conds) - taken
    base = taken + jal + jalr
    btfn = sum((target < pc) != tk for pc, tk, target in conds)
    dyn, n = pht_predictor(conds)
    rows = [
        ("always-not-taken", taken, jal + jalr),
        ("always-taken", ntaken, jal + jalr),
        ("BTFN", btfn, jal + jalr),
        (f"2-bit PHT（{n} 项）", dyn, jal + jalr),
        ("完美方向预测", 0, jal + jalr),
        ("完美方向与跳转目标预测", 0, 0),
    ]
    lines = [
        f"# branchsim  F={len(fetch):,} WB={len(ret):,} cond={len(conds):,}（taken={taken:,} not-taken={ntaken:,}）"
        f" jal={jal:,} jalr={jalr:,} fence.i={fences}",
        f"# 基线气泡={base:,}（taken cond + jal + jalr），final 周期={cycles or 'n/a'}",
        "# 每个方向错误和未预测跳转各按一拍估算，忽略重叠与时序代价。无配套 PERF 日志时只列次数。",
        "",
        "| 策略 | 方向错误 | 估算气泡 | 相对基线节省 | 估算加速 | 估算 IPC |",
        "|---|---|---|---|---|---|",
    ]
    for label, mis, jumps in rows:
        bubbles = mis + jumps
        saved = base - bubbles
        speedup = ipc = "n/a"
        if cycles:
            estimate = cycles - saved
            if estimate <= 0:
                ap.error("估计周期非正，请检查日志与模型")
            speedup, ipc = f"{cycles/estimate:.5f}×", f"{len(ret)/estimate:.5f}"
        lines.append(f"| {label} | {mis:,} | {bubbles:,} | {saved:,} | {speedup} | {ipc} |")
    text = "\n".join(lines)
    print(text)
    args.out.mkdir(exist_ok=True, parents=True)
    output = args.out / "b4_q3_branchsim.md"
    output.write_text(text + "\n")
    print(f"[OUT] {output}")


if __name__ == "__main__":
    main()
