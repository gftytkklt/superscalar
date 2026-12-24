"""Sv39 dirty writebacks and negative controls for the cache harness."""
from collections import deque
from oracle import require


def physical(trace, bus):
    # All software and implicit writes in these probes are aligned SDs.
    # Compare each evicted line to the stores accepted before eviction.
    stores = deque()
    for line in trace.read_text().splitlines():
        row = line.split()
        if row[1] in ("S", "W"):
            require(row[7] == "ff", "expected full store")
            stores.append(tuple(int(row[i], 16) for i in (0, 6, 5)))
    words, dirty = {}, set()
    direct, beats = [], 0
    aw = response = next_word = None
    for line in bus.read_text().splitlines():
        cycle, kind, addr, _, *rest = line.split()
        if kind not in ("AW", "W", "B"):
            continue
        addr = int(addr, 16)
        while stores and stores[0][0] <= int(cycle):
            _, pa, value = stores.popleft()
            words[pa] = value
            if pa >= 0x80000000:
                dirty.add(pa & ~31)
        if kind == "AW":
            require(aw is None and response is None, "overlapping AXI writes")
            aw = addr
        elif kind == "B":
            require(response == addr and rest == ["0"], "AXI write response")
            response = None
        else:
            require(aw == addr and rest[2] == "1", "AXI write address or last")
            response, aw = addr, None
            data, mask = (int(s, 16) for s in rest[:2])
            if addr < 0x80000000:
                direct.append((addr, mask, data))
                continue
            base = addr & ~31
            require(base in dirty and addr == (base if next_word is None else next_word),
                    "unexpected PSRAM writeback")
            lane = addr & 7
            require(mask == 15 << lane and
                    (data ^ words.get(addr & ~7, 0)) & (0xffffffff << (8 * lane)) == 0,
                    "PSRAM writeback data")
            beats += 1
            next_word = addr + 4
            if next_word == base + 32:
                dirty.remove(base)
                next_word = None
    require(not stores and aw is None and response is None and next_word is None and beats,
            "incomplete AXI writes")
    require(direct == [(0x0f000100, 0xff, 0x600d)], "SRAM signature")
    return beats * 4 + 8


def mutations(trace, name):
    rows = [line.split() for line in trace.read_text().splitlines()]
    def first(kind, pc=None):
        return next(i for i, r in enumerate(rows)
                    if r[1] == kind and (pc is None or int(r[2], 16) == pc))
    if name == "sv39":
        tests = (("pte-read", first("p"), 5, 1, "transfers="),
                 ("ad-write", first("W"), 5, 64, "transfers="),
                 ("failed-sc",
                  next(i for i, r in enumerate(rows) if r[1] == "W" and r[6] == "80002008"),
                  5, 128, "transfers="),
                 ("pte-addr", first("P"), 6, 8, "transfers="))
    elif name == "sv39_alias":
        sc = first("R", 0x30000220)
        tests = (("alias-result", sc, 5, 1, "GPR mismatch"),
                 ("alias-store", sc-2, 6, 8, "transfers="))
    else:
        tests = (("fault-tval", first("T"), 5, 1, "trap payload"),
                 ("fault-cause", first("T"), 8, 1, "trap payload"),
                 ("sfence", first("R", 0x4000e008), 5, 1, "stale mapping"),
                 ("satp", first("R", 0x4000e010), 5, 1, "stale mapping"))
    for label, idx, field, bit, reason in tests:
        bad = [r.copy() for r in rows]
        bad[idx][field] = f"{int(bad[idx][field], 16) ^ bit:x}"
        yield label, bad, reason
