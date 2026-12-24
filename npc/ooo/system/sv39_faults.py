"""Known-answer paths for sv39_faults.S, including the physical PTW port."""
from oracle import EBREAK, FLASH, require
from priv_oracle import M, S, MRET, events


BASE, ROOT, ALIAS = FLASH[0], 0x80000000, 0x4000e000
HANDLER, EXIT = BASE + 0xe00, BASE + 0xf00
# Expected cause and tval in the order of the fixed 64-byte fault slots.
FAULTS = (
    (5, 0x40000000), (7, 0x40000000), (1, 0x40001000), (5, 0x40001000),
    (7, 0x40002000), (5, 0x40002000), (7, 0x40002000), (7, 0x40002000),
    (15, 0x40003000), (15, 0x40003000), (13, 0x40004000), (15, 0x40005000),
    (13, 0x40006000), (12, 0x40007000), (1, 0x40008000), (4, 0x40009004),
    (6, 0x40009004), (6, 0x40009004), (13, 0x40009000), (15, 0x40009000),
    (5, 0x4000a000), (12, 0x4000b000), (13, 0x4000c000), (15, 0x4000d000),
    (13, 0x40200000), (13, 0x40400000), (13, 0x40600000), (13, 0x40800000),
    (5, 0xc0000000), (7, 0xc0000000), (7, 0xc0200000), (1, 0xc0400000),
    (5, 0x100000000), (7, 0x100000000), (1, 0x100000000), (13, 0x140000000),
    (13, 0x4000000000), (15, 0xffffff8000000000), (12, 0xffffff8000000000),
)


def setup():
    # M-mode initialization stores, in program order. Slot 9 starts invalid.
    pages = {
        0: (0xcf, 0x20000801, 0x200000c7, 0x0c000c01, 0x60000001, 0x200004c7),
        2: (0x20000c01, 0x200004c7, 0x20000c11, 0x20000c41, 0x20000c81),
        3: (0x600040cf, 0x4c0000cb, 0x0c0000cf, 0x200040c3, 0x200040c5,
            0x00400000200040c7, 0x20000c01, 0x200040c7, 0x200040cb, 0,
            0x201000c7, 0x0c00005b, 0x80000000200040c7, 0x20000000200040c7,
            0x0c00044b),
        1: (0xcf, 0x20001001),
        4: (0x20001401,),
    }
    for page, words in pages.items():
        for i, pte in enumerate(words):
            if pte:
                yield ROOT + 4096 * page + 8 * i, pte
    yield ROOT + 0x5070, 0x0c00044b


def walk(root, va, tables):
    # No TLB or speculative translated fetches. Every legal PTE read must
    # complete with the exact word. No A/D writes are allowed in this image.
    sequence = []
    if va >> 38 not in (0, (1 << 26) - 1):
        return sequence
    for shift in (30, 21, 12):
        addr = root + 8 * ((va >> shift) & 511)
        if addr >= 1 << 32:
            break
        pte = tables.get(addr, 0)
        sequence.extend([("P", addr, 0xff, 0), ("p", 0, 0, pte)])
        if pte & 0xff != 1:  # only expected non-leaf flags in this image
            break
        root = pte >> 10 << 12
    return sequence


def check(image, trace):
    rom = image.read_bytes()
    tables = dict(setup())
    stores = setup()
    for i in range(4):
        start = 0x3000 + 8 * i
        tables[BASE + start] = int.from_bytes(rom[start:start + 8], "little")
    pc, mode, root = BASE, M, ROOT
    resume, ra, a0 = BASE + 0x2c0, None, None
    handler_reads = {}
    traps = retired = returns = reads = 0
    signature = False
    for kind, actual, insn, rd, data, cause, origin, to_s, target, transfers in events(trace, ptw=True):
        where = f"sv39_faults event {retired + traps} pc={actual:#x}"
        require(actual == pc and origin == mode, f"{where} expected PC={pc:#x} mode={mode}")
        slot = BASE + 0x300 + traps * 0x40
        code, va = FAULTS[traps] if traps < len(FAULTS) else (3, EXIT)
        fetch = code in (1, 12)
        fault = pc == (va if fetch or code == 3 else slot)
        off = pc - BASE
        if ALIAS <= pc < ALIAS + 24:
            # The instruction after each synchronization must come from
            # the new page. The fence itself is identical in both pages.
            off = (0x2000 if pc - ALIAS in (8, 12) else 0x1000) + pc - ALIAS
        expected = 0 if fault and fetch else int.from_bytes(rom[off:off+4], "little")
        require(insn == expected, f"{where} instruction")
        pending = walk(root, pc, tables) if mode == S else []
        if fault:
            require((kind, rd, data, cause, to_s, target) == ("T", 0, va, code, 0, HANDLER),
                    f"{where} trap payload")
            if code in (5, 7, 13, 15):
                pending += walk(root, va, tables)
            handler_reads = {HANDLER: code, HANDLER + 8: pc, HANDLER + 16: va}
            resume, pc, mode = slot + 4, HANDLER, M
            traps += 1
        else:
            require(kind == "R" and not (cause or to_s or target), f"{where} unexpected trap")
            retired += 1
            op = insn & 127
            if pc in handler_reads:
                require((rd, data) == (5, handler_reads[pc]), f"{where} handler CSR")
            if rd == 10:
                a0 = data
            if op == 0x23:
                if mode == M:
                    pair = next(stores, None)
                    require(pair is not None, f"{where} extra store")
                    addr, value = pair
                elif pc == ALIAS:
                    addr, value = ROOT + 0x3070, 0x0c00084b
                    pending += walk(root, addr, tables)
                    tables[addr] = value
                else:
                    require(not signature and root == ROOT + 4096, f"{where} signature order")
                    signature = True
                    addr, value = 0x0f000100, 0x600d
                    pending += walk(root, addr, tables)
                pending.extend([("S", addr, 0xff, value), ("s", 0, 0, 0)])
            elif op == 3:
                pending += walk(root, 0xc0600000, tables)
                pending.extend([("L", ROOT, 0xff, 0), ("l", 0, 0, 0xcf)])
                require(rd == 5 and data == 0xcf, f"{where} Flash PTE read")
            if pc == ALIAS + 12:
                root += 4096
            if pc in (ALIAS + 8, ALIAS + 16):
                marker = (11, 0x123) if pc == ALIAS + 8 else (12, 0x456)
                require((rd, data) == marker, f"{where} stale mapping")
            if insn == MRET:
                require(mode == M and resume is not None, f"{where} MRET")
                pc, mode, resume = resume, S, None
                returns += 1
            elif op == 0x6f:  # every JAL skips forward over .org padding
                pc += ((insn >> 20) & 0x7fe) | ((insn >> 9) & 0x800) | (insn & 0xff000)
            elif op == 0x67:
                if pc == slot and fetch:
                    pc = va
                elif pc == ALIAS + 20:
                    pc = ra
                else:
                    require(rd == 1 and data == pc + 4, f"{where} alias link")
                    pc, ra = ALIAS, pc + 4
            else:  # conditional branches only go to fail
                pc += 4
        require(transfers == pending, f"{where} transfers={transfers} expected={pending}")
        reads += sum(op == "P" for op, *_ in pending)
    require(traps == returns == len(FAULTS) + 1 and next(stores, None) is None
            and signature and a0 == 0 and code == 3 and insn == EBREAK,
            "incomplete sv39_faults path")
    return (f"[PASS] sv39 {image.name} retired={retired} traps={traps-1} "
            f"returns={returns} pte_reads={reads} terminal=EBREAK")
