"""Check translated.S control flow and all PTW, UART and RAM transfers."""
from itertools import zip_longest
from pathlib import Path

from oracle import EBREAK, FLASH, require
from priv_oracle import M, S, MRET, events


BASE, ROOT, UART = FLASH[0], 0x80000000, 0x50000000
HANDLER, EXIT = BASE + 0x200, BASE + 0x300
PTE = (0xcf, 0xcf, 0x04000001)
# PC -> (cause, virtual tval, instruction). The two JALRs retire before
# the corresponding fetch faults, and their links identify the resume PCs.
FAULTS = {
    BASE+0x100: (5, 0x02004000, 0x00093b83), BASE+0x104: (7, 0x02004000, 0x01793023),
    BASE+0x114: (5, 0x42004000, 0x0009bb83), BASE+0x118: (7, 0x42004000, 0x0179b023),
    BASE+0x128: (5, UART, 0x000a5b83), BASE+0x12c: (7, UART, 0x017a2023),
    BASE+0x130: (5, UART, 0x100a3baf), BASE+0x134: (7, UART, 0x000a3baf),
    UART: (1, UART, 0),
    BASE+0x13c: (5, ROOT, 0x00043b83), BASE+0x140: (7, ROOT, 0x01743023),
    ROOT: (1, ROOT, 0), EXIT: (3, EXIT, EBREAK),
}


def path():
    for pc in range(BASE, BASE+0x7c, 4):
        yield pc, M
    for pc in range(BASE+0x100, BASE+0x164, 4):
        yield pc, S
        if pc in (BASE+0x138, BASE+0x144):
            pc = UART if pc == BASE+0x138 else ROOT
            yield pc, S
        if pc in FAULTS:
            cause = FAULTS[pc][0]
            for off in range(0, {1: 20, 5: 28, 7: 36}[cause], 4):
                yield HANDLER + off, M
            off = 44 if cause == 1 else 36
            for i in (off, off+4, 52, 56, 60):
                yield HANDLER + i, M
    yield EXIT, S


def transfers(pc, mode):
    out = []
    off = pc - BASE

    def pte(index):
        out.extend([("P", ROOT+8*index, 0xff, 0), ("p", 0, 0, PTE[index])])

    if mode == S and pc >= BASE+0x10c:
        pte(pc >> 30)
        if off in (0x114, 0x118, 0x11c, 0x120, 0x128, 0x12c, 0x130, 0x134, 0x158):
            pte(1)
        if off in (0x13c, 0x140):
            pte(2)  # The next PTE would be a forbidden implicit UART read.
    if off in (0x18, 0x1c, 0x28):
        i = (0x18, 0x1c, 0x28).index(off)
        out.extend([("S", ROOT+8*i, 0xff, PTE[i]), ("s", 0, 0, 0)])
    if off == 0x11c:
        out.extend([("S", 0x10000007, 1, 0x55), ("s", 0, 0, 0)])
    if off == 0x120:
        out.extend([("L", 0x10000007, 1, 0), ("l", 0, 0, 0x55)])
    if off == 0x158:
        out.extend([("S", 0x0f000100, 0xff, 0x600d), ("s", 0, 0, 0)])
    return out


def check(trace: Path):
    retired = traps = returns = reads = 0
    results = {BASE+0x120: (6, 0x55), BASE+0x138: (1, BASE+0x13c),
               BASE+0x144: (1, BASE+0x148), BASE+0x15c: (10, 0)}
    instructions = {BASE+0x78: MRET, BASE+0x108: 0x18049073, BASE+0x10c: 0x12000073,
                    BASE+0x110: 0x100f, HANDLER+60: MRET}
    for expected, event in zip_longest(path(), events(trace, ptw=True)):
        require(expected and event, "translated incomplete or trailing path")
        kind, pc, insn, rd, data, cause, mode, to_s, target, actual = event
        where = f"translated pc={pc:#x}"
        require((pc, mode) == expected, f"{where} expected PC={expected[0]:#x} mode={expected[1]}")
        require(actual == transfers(pc, mode), f"{where} transfers={actual}")
        reads += sum(row[0] == "P" for row in actual)
        if pc in FAULTS:
            code, va, inst = FAULTS[pc]
            require((kind, cause, data, insn, rd, to_s, target) == ("T", code, va, inst, 0, 0, HANDLER),
                    f"{where} trap payload")
            results.update({HANDLER: (5, code), HANDLER+4: (6, pc), HANDLER+8: (7, va)})
            traps += 1
        else:
            require(kind == "R" and not (cause or to_s or target), f"{where} unexpected trap")
            if pc in instructions:
                require(insn == instructions[pc], f"{where} instruction")
            if pc in results:
                require((rd, data) == results[pc], f"{where} result")
            returns += insn == MRET
            retired += 1
    require(traps == returns == len(FAULTS) and reads == 36, "translated coverage")
    return (f"[PASS] translated retired={retired} traps={traps-1} returns={returns} "
            f"pte_reads={reads} terminal=EBREAK")
