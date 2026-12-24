"""Check M-mode access faults, recoveries and every CPU-side data transfer."""
from pathlib import Path

from oracle import EBREAK, FLASH, require
from priv_oracle import M, MRET, events


BASE = FLASH[0]
HANDLER, EXIT = BASE + 0xe00, BASE + 0xf00
UART, CMP, TIME = 0x10000000, 0x02004000, 0x0200bff8
RAM = (0x80000000, 0x81fffff8, 0x82000000, 0x83fffff8, 0x84000000, 0x87fffff8)

# Every fault slot in bounds.S uses s1 as base and s5 as data register.
# Fetch failures carry no instruction bits. SC and AMO use x0 as rs2.
LBU, LHU, LW, LD = 0x4ca83, 0x4da83, 0x4aa83, 0x4ba83
SB, SH, SW, SD = 0x01548023, 0x01549023, 0x0154a023, 0x0154b023
LRW, LRD, SCW, SCD, AMO = 0x1004aaaf, 0x1004baaf, 0x1804aaaf, 0x1804baaf, 0x4baaf
FAULTS = (
    (5, 0x7ffffff8, LD), (7, 0x7ffffff8, SD),
    (5, 0x88000000, LD), (7, 0x88000000, SD), (1, 0x88000000, 0),
    (5, 0x180000000, LD), (7, 0x180000000, SD), (1, 0x180000000, 0),
    (5, 0xffffffff80000000, LRD), (7, 0xffffffff80000000, AMO),
    (7, BASE, SD), (1, 0x31000000, 0), (1, 0x0f000000, 0),
    (1, UART, 0), (5, UART, LHU), (7, UART, SH), (5, UART, LW), (7, UART, SW),
    (5, UART, LD), (7, UART, SD), (4, UART+1, LW), (6, UART+1, SW),
    (5, UART+8, LBU), (7, UART+8, SB), (5, UART, LRW), (7, UART, SCW),
    (7, UART, AMO), (5, 0x110000000, LBU), (7, 0x110000000, SB),
    (1, CMP, 0), (5, CMP, LBU), (7, CMP, SB), (5, CMP+4, LHU), (7, CMP+4, SH),
    (5, CMP+8, LD), (7, 0x02000000, SW), (5, CMP, LRD), (7, CMP, SCD),
    (7, CMP, AMO), (5, TIME, LHU), (7, TIME, SD), (7, TIME, SW), (7, TIME+4, SW),
)

# Physical transfers, in program order. Only the two advancing timer reads
# have runtime values, bounded by rdtime before and after the MMIO sequence.
ACCESSES = (
    *((op, addr, 0xff, i) for op in "SL" for i, addr in enumerate(RAM, 1)),
    ("L", RAM[-1], 0xff, 6), ("S", RAM[-1], 0xff, 13),
    ("S", RAM[-1]+7, 1, 0x7a), ("L", RAM[-1]+7, 1, 0x7a),
    ("L", RAM[-1], 0xff, 0x7a0000000000000d),
    ("S", CMP, 0xff, 0), ("S", CMP, 0xff, 0x123456789abcdef0),
    ("L", CMP, 0xff, 0x123456789abcdef0),
    ("S", CMP, 0xf, 0x89abcdef), ("L", CMP, 0xf, 0x89abcdef),
    ("S", CMP+4, 0xf, 0xfedcba98), ("L", CMP+4, 0xf, 0xfedcba98),
    ("L", CMP, 0xff, 0xfedcba9889abcdef),
    ("L", TIME, 0xff, None), ("L", TIME, 0xf, None), ("L", TIME+4, 0xf, 0),
    ("L", CMP, 0xff, 0xfedcba9889abcdef), ("S", 0x0f000100, 0xff, 0x600d),
)


def check(trace: Path):
    pc, resume, a0 = BASE, None, None
    csr_reads, clock, mtip = {}, [], []
    retired = traps = returns = access = fences = 0
    for kind, actual, insn, rd, data, cause, mode, to_s, target, transfers in events(trace):
        where = f"bounds pc={actual:#x}"
        require(actual == pc and mode == M, f"{where} expected PC={pc:#x} M-mode")
        slot = BASE + 0x300 + traps * 64
        code, addr, inst = FAULTS[traps] if traps < len(FAULTS) else (3, EXIT, EBREAK)
        if pc == (addr if code in (1, 3) else slot):
            require(not transfers, f"{where} trap side effect")
            require((kind, insn, rd, data, cause, to_s, target) == ("T", inst, 0, addr, code, 0, HANDLER),
                    f"{where} trap payload")
            if code != 3:
                csr_reads = {HANDLER: code, HANDLER+8: pc, HANDLER+16: addr}
                resume, pc = slot+4, HANDLER
                traps += 1
            continue
        require(kind == "R" and not (cause or to_s or target), f"{where} unexpected trap")
        retired += 1
        if pc in csr_reads:
            require((rd, data) == (5, csr_reads[pc]), f"{where} handler CSR")
        if rd == 10:
            a0 = data
        if insn & ~0xf80 == 0xc0102073:
            clock.append(data)
        if insn & ~0xf80 == 0x34402073:
            mtip.append(data & 0x80)
        if insn == 0x100f:
            require(access == 6, f"{where} FENCE.I order")
            fences += 1

        op = insn & 127
        seq = {3: "Ll", 0x23: "Ss", 0x2f: "LlSs"}.get(op, "")
        require("".join(row[0] for row in transfers) == seq, f"{where} transfer sequence")
        for request, response in zip(transfers[::2], transfers[1::2]):
            require(access < len(ACCESSES), f"{where} extra transfer")
            action, pa, mask, value = ACCESSES[access]
            require(request[:3] == (action, pa, mask), f"{where} request {request}")
            if action == "L":
                loaded = response[3] & ((1 << (8 * mask.bit_count())) - 1)
                require(rd == (insn >> 7 & 31) and data == loaded, f"{where} load result")
                if value is None:
                    clock.append(data)
                else:
                    require(data == value, f"{where} readback")
            else:
                require(request[3] == value, f"{where} store value")
            access += 1
        if insn == MRET:
            require(pc == HANDLER + 32 and resume is not None, f"{where} MRET")
            pc, resume = resume, None
            returns += 1
        elif op == 0x6f:  # JALs skip forward over padding or the wrong-path UART access.
            pc += ((insn >> 20) & 0x7fe) | ((insn >> 9) & 0x800) | (insn & 0xff000)
        elif op == 0x67:
            require(pc == slot and code == 1 and insn == 0x48067, f"{where} fetch fault jump")
            pc = addr
        else:
            pc += 4  # All conditional branches go to fail and must fall through.

    require(pc == EXIT and a0 == 0 and traps == returns == len(FAULTS)
            and access == len(ACCESSES) and fences == 1, "incomplete bounds path")
    require(mtip == [128, 0], "bounds MTIP level")
    require(len(clock) == 4 and clock == sorted(clock) and clock[0] < clock[-1],
            f"bounds time/mtime {clock}")
    return (f"[PASS] bounds retired={retired} traps={traps} returns={returns} "
            f"transfers={access} time/mtime={clock} terminal=EBREAK")
