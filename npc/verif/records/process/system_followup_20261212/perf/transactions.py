"""Check the D-cache master SDRAM event stream for whole-line writebacks."""
from collections import Counter, defaultdict
from hashlib import sha256
import re

BEAT = re.compile(r"DC([RW]): addr=0x([0-9a-fA-F]{8}) data=0x([0-9a-fA-F]{16})"
                  r"(?: strb=([0-9a-fA-F]{2}))? last=([01])")


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def stream(text, read_beats, write_count, *, strict=True):
    require("truncated after" not in text, "incomplete probe data")
    n = Counter()
    lines = {}
    pending = {"R": [], "W": []}
    digests = {kind: sha256() for kind in ("R", "W", "unique_W")}
    # Preserve the order of every event at one address, including R/W
    # interleaving. Do not identify histories using just the last line value.
    history = defaultdict(bytearray)
    unique_order = []
    repeats = Counter()
    for match in BEAT.finditer(text):
        channel, raw_address, word, mask, last = match.groups()
        addr = int(raw_address, 16)
        require(0xa0000000 <= addr < 0xa8000000, "wrong SDRAM range")
        require(mask == ("ff" if channel == "W" else None), "expected full line")
        words = pending[channel]
        require((addr & 31) == 8 * len(words) and (not words or words[-1][0]+8 == addr),
                f"out of order {channel} beat at {addr:#x}")
        words.append((addr, int(word, 16)))
        require((last == "1") == (len(words) == 4), f"bad LAST at {addr:#x}")
        if last != "1":
            continue
        n[channel] += 1
        base = words[0][0]
        line = b"".join(value.to_bytes(8, "little") for _, value in words)
        words.clear()
        digests[channel].update(base.to_bytes(4, "little") + line)
        previous, value = lines.get(base, ("cold", None))
        if channel == "R":
            if value is not None:
                n["read_after_write"] += 1
                require(line == value, f"wrong refill of {base:#x}")
            history[base].extend(b"R" + line)
            lines[base] = ("R", value)
        else:
            require(previous != "cold", f"write before allocation at {base:#x}")
            if previous == "W":
                require(line == value, f"unexplained dirty-line change {base:#x}")
                repeats[base] += 1
            else:
                unique_order.append(hex(base))
                history[base].extend(b"W" + line)
                digests["unique_W"].update(base.to_bytes(4, "little") + line)
            lines[base] = ("W", line)
    require(not any(pending.values()), "partial line at termination")
    require(4 * n["R"] == read_beats == text.count("DCR:"), "read totals disagree")
    require(n["W"] == write_count and 4 * n["W"] == text.count("DCW:"), "write totals disagree")
    if strict:
        require(not repeats, "repeated writeback without a new refill")
    digests["per_address"] = sha256()
    for base, history_bytes in sorted(history.items()):
        digests["per_address"].update(base.to_bytes(4, "little"))
        digests["per_address"].update(len(history_bytes).to_bytes(4, "little"))
        digests["per_address"].update(history_bytes)
    return dict(order=unique_order, lines_read=n["R"], lines_written=n["W"], checked_refills=n["read_after_write"],
                repeated=sum(repeats.values()), affected_lines=len(repeats),
                first_repeat=hex(next(iter(repeats))) if repeats else None,
                stream_sha256={k: v.hexdigest() for k, v in digests.items()})
