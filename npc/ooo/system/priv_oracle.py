#!/usr/bin/env python3
"""Check deterministic M/S/U programs against a fresh single-hart NEMU REF."""
from collections import Counter
from pathlib import Path
import re
import sys

from atomic_oracle import memory
from oracle import EBREAK, FLASH, Ref, require


M, S, U = 3, 1, 0
ECALL, MRET, SRET = 0x73, 0x30200073, 0x10200073
MSTATUS, SSTATUS, MEDELEG = 0x300, 0x100, 0x302
MTVEC, STVEC, MEPC, SEPC = 0x305, 0x105, 0x341, 0x141
MPP, SPP, TVM, TSR = 3 << 11, 1 << 8, 1 << 20, 1 << 22

# Expected synchronous paths (origin, cause, handler) and successful xRET
# counts from the three self-checks. The host EBREAK is accounted separately.
PATHS = {
    "m1_p5_priv": ([(M, 11, M), (M, 2, M), (M, 2, M),
                    (S, 2, S), (S, 2, S), (S, 9, M),
                    (U, 2, S), (U, 2, S), (U, 8, S)], 11, U),
    "m1_p5_tvm_tsr": ([(S, 2, M), (S, 2, M)], 4, U),
    "m1_p6_atomic": ([(M, 4, M), (M, 6, M)], 2, M),
}


def events(path, exit_pc=None, *, ptw=False):
    pending = []
    last = -1
    ended = False
    with path.open(encoding="ascii") as stream:
        for n, line in enumerate(stream, 1):
            loc = f"{path}:{n}"
            fields = line.split()
            require(not ended and len(fields) in (9, 12), f"{loc} malformed/trailing event")
            kind = fields.pop(1)
            require(all(re.fullmatch(r"[0-9a-fA-F]{1,16}", s) for s in fields), f"{loc} hex")
            cycle, pc, insn, rd, data, addr, mask, cause, *priv = (int(s, 16) for s in fields)
            require(last < cycle, f"{loc} cycle order")
            last = cycle
            if kind in ("L", "l", "S", "s") or (ptw and kind in ("P", "p", "W", "w")):
                require(not (priv or pc or insn or rd or cause), f"{loc} memory metadata")
                if kind in ("l", "s", "p", "w"):
                    require(not (addr or mask), f"{loc} response metadata")
                if kind in ("L", "s", "P", "w"):
                    require(not data, f"{loc} unexpected data")
                pending.append((kind, addr, mask, data))
                continue
            require(kind in ("R", "T") and len(priv) == 3 and not (addr or mask),
                    f"{loc} architectural event")
            ended = kind == "T" and insn == EBREAK and (exit_pc is None or pc == exit_pc)
            yield kind, pc, insn, rd, data, cause, *priv, pending
            pending = []
    require(ended, f"{path} missing terminal EBREAK")


def exception(insn, x, mode, status, pc):
    # The REF exports PC/GPR only. Derive the fault payload independently for
    # the instructions used by these programs, including the restricted CSRs.
    if insn == EBREAK:
        return 3, pc
    if insn == ECALL:
        return 8 + mode, 0
    if insn & 127 == 0x2f:
        address = x[insn >> 15 & 31]
        if address % (1 << (insn >> 12 & 7)):
            return (4 if insn >> 27 == 2 else 6), address
    if insn & 127 == 0x73:
        if insn == MRET:
            illegal = mode != M
        elif insn == SRET:
            illegal = mode == U or (mode == S and status & TSR)
        else:
            csr, op, rs1 = insn >> 20, insn >> 12 & 7, insn >> 15 & 31
            write = op in (1, 5) or rs1 != 0
            illegal = (csr == 0x7ff or mode < (csr >> 8 & 3) or
                       (write and csr >> 10 == 3) or (csr == 0x180 and mode == S and status & TVM))
        if illegal:
            return 2, insn
    return None


def update_csr(shadow, insn, x):
    # Track only the fields needed to predict privilege and control flow.
    csr, op, rs1 = insn >> 20, insn >> 12 & 7, insn >> 15 & 31
    if csr not in shadow and csr != SSTATUS:
        return
    source = rs1 if op >= 5 else x[rs1]
    key = MSTATUS if csr == SSTATUS else csr
    old = shadow[key]
    value = {1: source, 2: old | source, 3: old & ~source}[op & 3]
    shadow[key] = ((old & ~SPP) | (value & SPP)) if csr == SSTATUS else value


def check(lib, binary, trace):
    require(binary.stem in PATHS, f"unknown privilege program {binary.name}")
    path, expected_returns, final_mode = PATHS[binary.stem]
    image = binary.read_bytes()
    require(0 < len(image) <= FLASH[1] - FLASH[0] and not len(image) % 4, "invalid image")
    ref = Ref(lib, image)
    pc, x = ref.state()
    require(pc == FLASH[0] and x == [0] * 32, "REF initial state")
    shadow = {MSTATUS: MPP, MEDELEG: 0, MTVEC: 0, STVEC: 0, MEPC: 0, SEPC: 0}
    mode = M
    retired = returns = 0
    traps = []
    reservation = None
    counts = Counter()
    for kind, dut_pc, insn, rd, data, cause, dut_mode, to_s, target, transfers in events(trace):
        where = f"event {retired + len(traps)} REF pc={pc:#x}"
        require(dut_pc == pc and pc % 4 == 0 and FLASH[0] <= pc < FLASH[0] + len(image),
                f"{where} PC={dut_pc:#x}")
        require(insn == int.from_bytes(ref.read(pc, 4), "little"), f"{where} instruction")
        require(dut_mode == mode, f"{where} mode={dut_mode} expected={mode}")
        fault = exception(insn, x, mode, shadow[MSTATUS], pc)
        next_pc = None
        seq = ""
        if fault:
            require(kind == "T", f"{where} expected trap")
            require(not (rd or transfers), f"{where} trap side effect")
            require(cause == fault[0], f"{where} cause={cause} expected={fault[0]}")
            require(data == fault[1], f"{where} tval={data:#x} expected={fault[1]:#x}")
            delegated = mode != M and bool(shadow[MEDELEG] & (1 << cause))
            require(to_s == delegated, f"{where} delegation")
            next_pc = shadow[STVEC if delegated else MTVEC] & ~3
            require(target == next_pc, f"{where} target={target:#x} expected={next_pc:#x}")
            if insn == EBREAK:
                require(x[10] == 0 and mode == final_mode, f"{where} program failed a0={x[10]:#x}")
                continue
            shadow[SEPC if delegated else MEPC] = pc
            mask, shift = (SPP, 8) if delegated else (MPP, 11)
            shadow[MSTATUS] = (shadow[MSTATUS] & ~mask) | mode << shift
            handler = S if delegated else M
            traps.append((mode, cause, handler))
            mode = handler
            reservation = None
        else:
            require(kind == "R", f"{where} unexpected trap")
            require(not (cause or to_s or target), f"{where} retirement metadata")
            op = insn & 127
            writes = op not in (0x23, 0x63, 0x0f) and insn not in (MRET, SRET)
            require(rd == ((insn >> 7 & 31) if writes else 0) and (rd or not data),
                    f"{where} writeback")
            seq, addr, size, reservation = memory(insn, x, reservation, counts)
            require("".join(t[0] for t in transfers) == seq, f"{where} memory sequence")
            for request, response in zip(transfers[::2], transfers[1::2]):
                require(request[1:3] == (addr, (1 << size) - 1), f"{where} address or mask")
                if request[0] == "L":
                    old = int.from_bytes(ref.read(addr, size), "little")
                    require(response[3] & ((1 << (8 * size)) - 1) == old, f"{where} load response")
            if insn in (MRET, SRET):
                mask, shift = (MPP, 11) if insn == MRET else (SPP, 8)
                mode = (shadow[MSTATUS] & mask) >> shift
                shadow[MSTATUS] &= ~mask
                next_pc = shadow[MEPC if insn == MRET else SEPC] & ~3
                reservation = None
                returns += 1
            elif op == 0x73:
                update_csr(shadow, insn, x)
            retired += 1

        # Advance REF for each synchronous exception as well as each retired
        # instruction. The next loop checks the first post-trap / xRET PC.
        ref.lib.difftest_exec(1)
        pc, after = ref.state()
        if next_pc is not None:
            require(pc == next_pc, f"{where} next PC={pc:#x} expected={next_pc:#x}")
        if rd:
            x[rd] = data
        if x != after:
            bad = next(i for i in range(32) if x[i] != after[i])
            raise ValueError(f"{where} x{bad} RTL={x[bad]:#x} REF={after[bad]:#x}")
        if "S" in seq:
            new = int.from_bytes(ref.read(addr, size), "little")
            require(transfers[-2][3] == new, f"{where} store data")
    require(traps == path and returns == expected_returns, f"incomplete path {traps} returns={returns}")
    print(f"[PASS] priv {binary.name} retired={retired} traps={len(traps)} "
          f"returns={returns} terminal=EBREAK")


if __name__ == "__main__":
    try:
        require(len(sys.argv) == 4, "usage: priv_oracle.py REF_SO IMAGE TRACE")
        check(*(Path(p).resolve() for p in sys.argv[1:]))
    except Exception as error:
        sys.exit(f"[FAIL] priv {error}")
