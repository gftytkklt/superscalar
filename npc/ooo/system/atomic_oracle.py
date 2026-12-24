#!/usr/bin/env python3
"""Check one single-hart RV64IMA program against a fresh P2 NEMU REF."""
from collections import Counter
from pathlib import Path
import re
import sys

from oracle import EBREAK, FLASH, RAM, Ref, access, require


def events(path):
    # Only the ROB head can issue data requests. Cache accepts (L/S),
    # completions (l/s) and retirement are separate, strictly ordered edges.
    pending = []
    last = -1
    ended = False
    with path.open(encoding="ascii") as stream:
        for n, line in enumerate(stream, 1):
            loc = f"{path}:{n}"
            fields = line.split()
            require(not ended and len(fields) == 9, f"{loc} malformed/trailing event")
            kind = fields.pop(1)
            require(all(re.fullmatch(r"[0-9a-fA-F]{1,16}", s) for s in fields), f"{loc} hex")
            cycle, pc, insn, rd, data, addr, mask, cause = (int(s, 16) for s in fields)
            require(last < cycle, f"{loc} cycle order")
            last = cycle
            if kind in ("L", "S", "l", "s"):
                require(not (pc or insn or rd or cause), f"{loc} memory metadata")
                if kind in ("l", "s"):
                    require(not (addr or mask), f"{loc} response metadata")
                if kind in ("L", "s"):
                    require(data == 0, f"{loc} unexpected data")
                pending.append((kind, addr, mask, data))
                continue
            require(kind in ("R", "T") and not (addr or mask), f"{loc} architectural event")
            ended = kind == "T"
            yield kind, pc, insn, rd, data, cause, pending
            pending = []
    require(ended, f"{path} missing terminal trap")


def memory(insn, x, reservation, counts):
    # Predict ownership independently of rd, including SC with rd=x0 and
    # successful stores that happen to write the previous value.
    op = insn & 127
    if op in (3, 0x23):
        kind, addr, mask, _ = access(insn, x)
        return kind + kind.lower(), addr, mask.bit_length(), None if kind == "S" else reservation
    if op != 0x2f:
        return "", 0, 0, reservation
    fn, width = insn >> 27, insn >> 12 & 7
    require(width in (2, 3) and fn in (0, 1, 2, 3, 4, 8, 12, 16, 20, 24, 28),
            f"invalid atomic instruction {insn:#x}")
    addr, size = x[insn >> 15 & 31], 1 << width
    require(addr % size == 0 and any(lo <= addr and addr + size <= hi for lo, hi in RAM),
            f"outside atomic RAM: addr={addr:#x} bytes={size}")
    if fn == 2:
        require((insn >> 20 & 31) == 0, "LR with nonzero rs2")
        counts["lr"] += 1
        return "Ll", addr, size, (addr, size)
    if fn == 3:
        success = reservation == (addr, size)
        counts["sc_ok" if success else "sc_fail"] += 1
        return "Ss" if success else "", addr, size, None
    counts["amo"] += 1
    return "LlSs", addr, size, None


def check(lib, binary, trace):
    image = binary.read_bytes()
    require(0 < len(image) <= FLASH[1] - FLASH[0] and not len(image) % 4, "invalid image")
    ref = Ref(lib, image)
    pc, x = ref.state()
    require(pc == FLASH[0] and x == [0] * 32, "REF initial state")
    reservation = None
    counts = Counter()
    retired = 0
    for kind, dut_pc, insn, rd, data, cause, transfers in events(trace):
        where = f"event {retired} REF pc={pc:#x}"
        require(pc == dut_pc and pc % 4 == 0 and FLASH[0] <= pc < FLASH[0] + len(image),
                f"{where} PC")
        require(insn == int.from_bytes(ref.read(pc, 4), "little"), f"{where} instruction")
        if kind == "T":
            require(insn == EBREAK and cause == 3 and not (rd or data or transfers),
                    f"{where} EBREAK")
            require(x[10] == 0, f"{where} program failed a0={x[10]:#x}")
            continue

        op = insn & 127
        writes = op in (3, 0x13, 0x17, 0x1b, 0x2f, 0x33, 0x37, 0x3b, 0x67, 0x6f)
        require(writes or op in (0x23, 0x63) or (insn & 0x707f) == 0x0f, f"{where} ISA")
        require(rd == ((insn >> 7 & 31) if writes else 0) and (rd or not data) and not cause,
                f"{where} invalid writeback or cause")
        seq, addr, size, reservation = memory(insn, x, reservation, counts)
        actual = "".join(t[0] for t in transfers)
        require(actual == seq, f"{where} memory sequence={actual or '-'} expected={seq or '-'}")
        for request, response in zip(transfers[::2], transfers[1::2]):
            require(request[1:3] == (addr, (1 << size) - 1), f"{where} address or mask")
            if request[0] == "L":
                old = int.from_bytes(ref.read(addr, size), "little")
                got = response[3] & ((1 << (size * 8)) - 1)
                require(got == old, f"{where} load response={got:#x} expected={old:#x}")

        # Execute once, after comparing the old bytes. The reference now
        # contains the exact new value expected on the CPU-side write.
        ref.lib.difftest_exec(1)
        pc, after = ref.state()
        if rd:
            x[rd] = data
        if x != after:
            bad = next(i for i in range(32) if x[i] != after[i])
            raise ValueError(f"{where} x{bad} RTL={x[bad]:#x} REF={after[bad]:#x}")
        if "S" in seq:
            new = int.from_bytes(ref.read(addr, size), "little")
            got = transfers[-2][3]
            require(got == new, f"{where} store data={got:#x} expected={new:#x}")
        retired += 1
    atomics = sum(counts.values())
    require(atomics, "no atomic instructions retired")
    print(f"[PASS] atomic {binary.name} retired={retired} atomics={atomics} "
          f"lr={counts['lr']} sc_ok={counts['sc_ok']} sc_fail={counts['sc_fail']} "
          f"amo={counts['amo']} terminal=EBREAK")


if __name__ == "__main__":
    try:
        require(len(sys.argv) == 4, "usage: atomic_oracle.py REF_SO IMAGE TRACE")
        check(*(Path(p).resolve() for p in sys.argv[1:]))
    except Exception as error:
        sys.exit(f"[FAIL] atomic {error}")
