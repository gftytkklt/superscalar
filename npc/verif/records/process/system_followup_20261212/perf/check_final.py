"""Verify that enabling the repaired slave probe changes diagnostics only."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re

from compare import get_stats
from transactions import BEAT, require

BASE = re.compile(r"BASE ([RW]): addr=0x([\da-f]{8}) data=0x([\da-f]{8})(?: strb=([01]{4}))? last=([01])")


def expected_master(raw):
    expected = {"R": [], "W": []}
    for m in BEAT.finditer(raw):
        tag, addr, word, mask, last = m.groups()
        off = int(addr, 16) - 0xa0000000
        if 0 <= off < 0x4000:
            for half in range(2):
                data = (int(word, 16) >> (32 * half)) & 0xffffffff
                strobe = format(int(mask, 16) >> (4 * half) & 15, "04b") if mask else None
                expected[tag].append((off + half * 4, data, strobe, half * int(last)))
    require(sum(map(len, expected.values())) < 60000, "BASE would truncate")
    return expected


def slave(raw):
    actual = {"R": [], "W": []}
    for tag, addr, word, mask, last in BASE.findall(raw):
        actual[tag].append((int(addr, 16), int(word, 16), mask or None, int(last)))
    require(raw.count("BASE R:") == len(actual["R"]) and raw.count("BASE W:") == len(actual["W"]),
            "malformed BASE")
    return actual


def compare(folder, initial, rows):
    for name, record in rows.items():
        if not record["after"]["writes"]:
            continue
        meta = json.loads((folder / f"{name}.json").read_text())
        require(meta["ref_sha256"] == record["ref_sha256"] and meta["image"] == record["image"] and
                meta["config"] == record["config"], f"{name}: model inputs changed")
        after = get_stats(folder, name, meta, True)
        after["tx"].pop("order")
        log_id = after.pop("log_sha256")
        require(after == {k: v for k, v in record["after"].items() if k != "log_sha256"},
                f"{name}: counters, data or endpoint changed")
        raw = (folder / f"{name}.log").read_text()
        old = slave((initial / f"{name}.log").read_text())
        expected = expected_master(raw)
        require(slave(raw) == expected, f"{name}: slave does not mirror master")
        missing = sum(sum((Counter(expected[k]) - Counter(old[k])).values()) for k in expected)
        extra = sum(sum((Counter(old[k]) - Counter(expected[k])).values()) for k in expected)
        yield name, dict(model=meta["model"], log=log_id, cycles=after["cycles"], wb=after["wb"],
                         base_read=len(expected["R"]), base_write=len(expected["W"]),
                         prior_base_missing=missing, prior_base_extra=extra)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("folder", type=Path)
    ap.add_argument("initial", type=Path)
    ap.add_argument("summary", type=Path)
    args = ap.parse_args()
    verified = dict(compare(args.folder, args.initial, json.loads(args.summary.read_text())))
    require(len(verified) == 7, "need all seven heap cases")
    print(json.dumps(verified, indent=2))


if __name__ == "__main__":
    main()
