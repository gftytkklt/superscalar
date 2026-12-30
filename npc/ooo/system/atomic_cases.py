"""Directed exception programs and independent RV64A coverage/negative checks."""
from itertools import product
from atomic_oracle import events
from oracle import RAM, require


AMO = {"add": 0, "swap": 1, "xor": 4, "or": 8, "and": 12,
       "min": 16, "max": 20, "minu": 24, "maxu": 28}
OPS = (*AMO.values(), 2, 3)
UA = {f"ua_amo{op}_{suffix}": (fn, width)
      for op, fn in AMO.items() for suffix, width in (("w", 2), ("d", 3))}


def fault_cases():
    # x1 holds the address. An illegal LR or selector must not be masked by
    # misalignment or a prohibited address. SC has no preceding reservation.
    def encode(op, width, rs2=0):
        return op << 27 | rs2 << 20 | 1 << 15 | width << 12 | 2 << 7 | 0x2f

    sram = 0x0f0000b7
    cases = {}
    for fn in set(range(32)) - set(OPS):
        cases[f"reserved-{fn}"] = ([sram, encode(fn, 2)], 2, None)
    for f3 in (0, 1, 4, 5, 6, 7):
        cases[f"bad-width-{f3}"] = ([sram, encode(0, f3)], 2, None)
    for width in (2, 3):
        cases[f"lr-rs2-{width}"] = ([0x00100093, encode(2, width, 1)], 2, None)
        for fn, kind in ((2, "lr"), (3, "sc"), (0, "amo")):
            op = encode(fn, width)
            for title, addr in (("misaligned", [sram, 0x00108093]),
                                ("misaligned-flash", [0x300000b7, 0x00108093]),
                                ("flash", [0x300000b7]), ("clint", [0x020000b7]),
                                ("sdram", [0xa00000b7, 0x02009093, 0x0200d093]),
                                ("psram-end", [0x804000b7, 0x02009093, 0x0200d093]),
                                ("sram-end", [0x0f0020b7]), ("high-alias", [0x800000b7])):
                cause = (4 if fn == 2 else 6) + int(not title.startswith("misaligned"))
                cases[f"{kind}-{width}-{title}"] = (addr + [op], cause, None)
    return cases


def coverage(name, trace):
    # Check what actually retired, even if the image and REF agree with
    # each other but the binary came from a different test.
    seen = set()
    executed = []
    for kind, _, insn, _, _, _, requests in events(trace):
        if kind == "R" and insn & 127 == 0x2f:
            fn, width = insn >> 27, insn >> 12 & 7
            executed.append((fn, width))
            if requests:
                seen.add((fn, insn >> 25 & 3, width, requests[0][1]))
    if name in UA:
        require(set(executed) == {UA[name]}, f"{name} wrong AMO or width")
        return
    if name == "ua_lrsc":
        require(set(executed) == {(0, 2), (2, 2), (3, 2)} and
                executed.count((2, 2)) >= 1025 and executed.count((3, 2)) >= 1028,
                "lrsc missing loop or SC tests")
        return
    if name == "atomic_jobs":
        require({(0, 2), (0, 3), (2, 2), (3, 2)} <= set(executed), "missing job operations")
        return
    # Each RAM must exercise every encoding at both W offsets and at D.
    require(name == "atomic_probe", f"unknown atomic program {name}")
    expected = {(fn, order, width, base + offset)
                for fn, order, (width, offset), (base, _) in
                product(OPS, range(4), ((2, 0), (2, 4), (3, 0)), RAM)}
    require(expected <= seen, f"missing atomic combinations {sorted(expected - seen)}")
    print(f"[PASS] atomic op/order/width/address combinations={len(expected)}")


def mutations(trace):
    rows = trace.read_text().splitlines()
    insns = [(i, int(line.split()[3], 16)) for i, line in enumerate(rows) if " R " in line]
    amo = next(i for i, insn in insns if insn & 127 == 0x2f and insn >> 27 == 1)
    failed = next(i for i, insn in insns if insn & 127 == 0x2f and insn >> 27 == 3
                  and rows[i].split()[5] == "1")
    # Re-number after inserting/removing events so only the protocol is bad.
    def edit(start, end, replacement):
        changed = rows[:start] + replacement + rows[end:]
        return [f"{i - int(' R1 ' in row):x} {row.split(' ', 1)[1]}"
                for i, row in enumerate(changed)]

    write = rows[amo-2:amo]
    yield "lost-amo-write", edit(amo-2, amo, []), "memory sequence"
    yield "duplicate-amo-write", edit(amo, amo, write), "memory sequence"
    yield "early-amo-retire", edit(amo-1, amo+1, rows[amo-1:amo+1][::-1]), "memory sequence"
    yield "failed-sc-write", edit(failed, failed, write), "memory sequence"
    for index, label, reason in ((amo-3, "read", "load response"), (amo-2, "write", "store data"),
                                 (amo, "result", "RTL=")):
        fields = rows[index].split()
        fields[5] = f"{int(fields[5], 16) ^ 1:x}"
        yield f"wrong-amo-{label}", edit(index, index+1, [" ".join(fields)]), reason
