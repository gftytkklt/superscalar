#!/usr/bin/env python3
"""Predict Sv39 port events from REF memory, including implicit PTE updates."""
from collections import Counter
from pathlib import Path
import sys

from oracle import EBREAK, FLASH, Ref, U64, require
from priv_oracle import M, S, U, MRET, SRET, MSTATUS, MPP, SPP, events, update_csr

# The two faults at 0xf0000800 are different: S cannot fetch the U page,
# then U can fetch it but cannot read supervisor data.
FAULTS = (
    (S, 0x30000264, 13, 0x40203000), (S, 0x30000294, 13, 0x40204000),
    (S, 0x300002c4, 15, 0x40202000), (S, 0x300002dc, 15, 0x40202000),
    (S, 0x300002f4, 15, 0x40202000), (S, 0x30000320, 13, 0x8000000000),
    (S, 0x40202000, 12, 0x40202000), (S, 0xf0000800, 12, 0xf0000800),
    (U, 0xf0000800, 13, 0x40200000), (U, 0xf0000820, 8, 0),
    (S, 0x30000700, 3, 0x30000700),
)


def pair(seq, kind, addr, value):
    read = kind in ('P', 'L')
    seq.extend([(kind, addr, 0xff, 0 if read else value),
                (kind.lower(), 0, 0, value if read else 0)])


def read(ref, seq, addr):
    # An instruction can load the very PTE whose A bit its fetch just set.
    for kind, pa, _, value in reversed(seq):
        if kind == "W" and pa == addr:
            return value
    return int.from_bytes(ref.read(addr, 8), "little")


def walk(ref, seq, va, denied, dirty=False):
    # This image uses one root and valid entries throughout. Use the known
    # fault vector to decide permission, not the DUT's trap or PTE writes.
    if va >> 38 not in (0, (1 << 26) - 1):
        require(denied, "noncanonical address")
        return None
    page = 0x80000000
    for shift in (30, 21, 12):
        addr = page + 8 * ((va >> shift) & 511)
        pte = read(ref, seq, addr)
        pair(seq, "P", addr, pte)
        page = pte >> 10 << 12
        if pte & 0xa:
            updated = pte | (0xc0 if dirty else 0x40)
            if not denied and pte != updated:
                pair(seq, "W", addr, updated)
            return page | (va & ((1 << shift) - 1))
    raise ValueError(f"missing leaf at VA {va:#x}")


def data_port(ref, seq, insn, x, translated, fault, reservation):
    op = insn & 127
    if op not in (3, 0x23, 0x2f):
        return reservation
    require((insn >> 12 & 7) == 3, "expected doubleword")
    imm = ((insn >> 25) << 5 | (insn >> 7 & 31)) if op == 0x23 else insn >> 20
    addr = x[insn >> 15 & 31]
    if op != 0x2f:
        addr = (addr + (imm ^ 0x800) - 0x800) & U64
    fn = insn >> 27 if op == 0x2f else None
    # The first SC is unpaired. Both aliases are already dirty at the
    # second SC, which must succeed only with a matching physical address.
    dirty = op == 0x23 or fn == 0 or (fn == 3 and reservation is not None)
    pa = walk(ref, seq, addr, fault, dirty) if translated else addr
    if fault:
        return None
    value = x[insn >> 20 & 31]
    if op == 3 or fn in (0, 2):
        old = read(ref, seq, pa)
        pair(seq, "L", pa, old)
        if fn == 2:
            return pa
        if op == 3:
            return reservation
        value = (value + old) & U64
    if fn != 3 or reservation == pa:
        pair(seq, "S", pa, value)
    return None


def check(lib, binary, trace, reference):
    image, baseline = binary.read_bytes(), reference.read_bytes()
    alias = binary.stem == "sv39_alias"
    # NEMU compares LR/SC virtual addresses. The paired run changes only
    # rs1 of one successful SC. Check the alternate PTE path independently.
    expected = bytearray(baseline)
    if alias:
        require(expected[0x220:0x224] == bytes.fromhex("2f337918"), "SC template")
        expected[0x221] ^= 0x80
    require(image == expected, "unexpected image difference")
    ref = Ref(lib, baseline)
    pc, x = ref.state()
    require(pc == FLASH[0] and x == [0] * 32, "REF initialization")
    mode, shadow = M, {MSTATUS: MPP}
    retired = traps = returns = 0
    counts = Counter()
    reservation = None
    for event in events(trace, ptw=True):
        kind, actual, insn, rd, data, cause, origin, to_s, target, transfers = event
        where = f"pc={pc:#x} event={retired+traps}"
        require((actual, origin) == (pc, mode), f"{where} PC or mode")
        fault = FAULTS[traps] if FAULTS[traps][:2] == (mode, pc) else None
        fetch_fault = fault and fault[2] == 12
        seq = []
        pa = walk(ref, seq, pc, fetch_fault) if mode != M else pc
        off = pa - FLASH[0]
        require(fetch_fault or 0 <= off <= len(image)-4, f"{where} code PA")
        require(insn == (0 if fetch_fault else int.from_bytes(image[off:off+4], "little")),
                f"{where} instruction")
        translated = mode != M or shadow[MSTATUS] & (1 << 17)
        reservation = data_port(ref, seq, insn, x, translated, fault, reservation)
        require(transfers == seq, f"{where} transfers={transfers} expected={seq}")
        counts.update(t[0] for t in seq)
        if fault:
            terminal = fault[2] == 3
            require((kind, rd, cause, data, to_s, target) ==
                    ("T", 0, *fault[2:], int(not terminal), 0x30000634 if terminal else 0x30000600),
                    f"{where} trap payload")
            traps += 1
            if terminal:
                require(insn == EBREAK and x[10] == 0, f"{where} exit")
                continue
            shadow[MSTATUS] = (shadow[MSTATUS] & ~SPP) | mode << 8
            mode, reservation = S, None
        else:
            op = insn & 127
            writes = op not in (0x23, 0x63) and (op != 0x73 or insn & 0x7000)
            dest = (insn >> 7 & 31) if writes else 0
            require((kind, rd, cause, to_s, target) == ("R", dest, 0, 0, 0) and (rd or not data),
                    f"{where} retirement metadata")
            if insn in (MRET, SRET):
                mask, shift = (MPP, 11) if insn == MRET else (SPP, 8)
                mode = (shadow[MSTATUS] & mask) >> shift
                shadow[MSTATUS] &= ~(mask | (1 << 17))
                returns += 1
                reservation = None
            elif op == 0x73 and insn & 0x7000:
                update_csr(shadow, insn, x)
            retired += 1
        ref.lib.difftest_exec(1)
        pc, after = ref.state()
        if rd:
            x[rd] = data
        require(after == x, f"{where} GPR mismatch x{rd}")
        for tag, addr, _, value in seq:
            if tag in ("W", "S"):
                require(ref.read(addr, 8) == value.to_bytes(8, "little"), f"{where} REF {tag} data")
    require((retired, traps, returns) == (367, len(FAULTS), 12), "incomplete path")
    print(f"[PASS] sv39 {binary.name} retired={retired} traps={traps-1} returns={returns} "
          f"pte_reads={counts['P']} ad_writes={counts['W']} terminal=EBREAK")


if __name__ == "__main__":
    try:
        require(len(sys.argv) == 5, "usage: sv39_oracle.py REF_SO IMAGE TRACE BASELINE")
        check(*(Path(p).resolve() for p in sys.argv[1:]))
    except Exception as error:
        sys.exit(f"[FAIL] sv39 {error}")
