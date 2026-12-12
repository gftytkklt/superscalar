"""Recalculate the paired benchmark statistics from complete execution logs."""
import argparse
import csv
import json
from pathlib import Path
import re
import sys

from run_matrix import CASES, HASH, PREV, REF_SHA
from check_bench import NOISE, check
from amat_report import parse_log
from transactions import require, stream


# Match the original records in models.sha256. DIFF=0 was perf0 there.
BEFORE_MODELS = {
    "r45-new": "187dbad5a8e5eab191156084a8c706de04f563d94eb4a90b62ece58311cb71e9",
    "direct": "9a8b58d94d4afa9089ba40c74ef82a44bc429553dea265b480c31e1d4b95dd36",
    "r35": "6231a6103b522cfeb6a533b956d894ef6ede8ee6f309e166520b4876b0f23247",
    "perf": "f11971d83cf34b4530d72f4ee3e70d8ba5f0083f9a488c4ffc7c52e4e035cde8",
}


def get_stats(folder, name, meta, strict):
    mode, image = CASES[name]
    raw = (folder / (name + ".log")).read_text()
    rc = int((folder / (name + ".rc")).read_text())
    require("SDRAMPROBE " not in raw, f"{name}: SDRAM slave diagnostics")
    header = check(raw, rc, mode, image)
    require(all(meta[k] == value for k, value in header.items()), f"{name}: run manifest")
    if "image" in meta:
        # The first run only stored the REF PC in "ref". Its executable was
        # checked against the same fixed hash by run_matrix before simulation.
        if "ref_sha256" in meta:
            require(meta["ref_sha256"] == (REF_SHA if mode != "perf" else None), "REF identity")
        expect = dict(DIFF=int(mode != "perf"), PERF=int(mode != "direct"),
                      PERF_R45=int(mode in ("r45-new", "before")), PERF_R426=0,
                      WITH_SDL=0, WAVE=0, WITH_TRACE=0, DEBUG_AXIDLY=0, DEBUG_APBDLY=0)
        require(all(meta["config"][k] == str(v) for k, v in expect.items()), f"{name}: mode")
        require(meta["image"] == HASH[image] and meta["mode"] == mode, f"{name}: identity")
    s = NOISE.sub("", re.sub(r"\x1b\[[0-9;]*m", "", raw))

    def one(pattern):
        values = re.findall(pattern, s, re.M)
        require(len(values) == 1, f"{name}: missing or duplicate {pattern}")
        return values[0]

    c, wb = header["cycles"], header["wb"]
    stamp = int(one(r"^(\d+): HIT GOOD TRAP"))
    require(stamp == 2 * c + 39, f"{name}: reference half-cycle offset")
    apb = int(one(r"^APBDLY_CHECK: n_txn=(\d+) "))
    rdmmio, wrmmio = reversed(tuple(map(int, one(
        r"^PERF\[ebreak\]  rd_region: .*? mmio=(\d+) .*rd_mmio=(\d+)$"))))
    guest = None
    if mode != "perf":
        guest = int(one(r"total guest instructions = (\d+)$"))
        require(guest + rdmmio + wrmmio == wb, f"{name}: WB vs REF + MMIO")
    tx = stream(raw, header["beats"], header["writes"], strict=strict)
    require(int(one(r"^PMEM COUNT: aw_hs=(\d+) ")) == header["writes"], f"{name}: AW vs B")

    def ticks(field):
        ms, frac = map(int, one("^" + field + r": (\d+)\.(\d{3}) ms$"))
        return ms * 1000 + frac

    scored, total = ticks("Scored time"), ticks("Total  time")
    require(0 < scored <= total <= c, f"{name}: timer window")
    report = parse_log(raw) if mode != "direct" else {}
    return dict(**header, guest=guest, scored=scored, total=total, rdmmio=rdmmio, wrmmio=wrmmio,
                wb_rate=wb/c, apb=apb, tmt=report.get("tmt"), i_amat=report.get("amat"),
                d_mmio=report.get("dx", {}).get("mmio_cycles"), tx=tx)


def pair(folder, previous, name):
    mode, image = CASES[name]
    if image.startswith("mapped-current") and mode == "r45-new":
        oldname, oldfolder = "before-" + image, folder
        oldmeta = json.loads((folder / (oldname + ".json")).read_text())
        require(oldmeta["model"] == BEFORE_MODELS[mode], f"{name}: before model")
    else:
        oldname, oldfolder, oldmeta = name, PREV, previous[name]
    meta = json.loads((folder / (name + ".json")).read_text())
    old = get_stats(oldfolder, oldname, oldmeta, False)
    new = get_stats(folder, name, meta, True)
    require(old["dut"] == new["dut"] and old["size"] == new["size"], f"{name}: DUT PC or size")
    if "config" in oldmeta:
        require(oldmeta["config"] == meta["config"], f"{name}: mode changed")
    diff = {key: new[key] - old[key] for key in (
        "cycles", "wb", "guest", "rdmmio", "wrmmio", "scored", "total", "apb",
        "beats", "writes", "tmt", "i_amat", "d_mmio") if new[key] is not None}
    same = {key: old["tx"]["stream_sha256"][key] == new["tx"]["stream_sha256"][key]
            for key in ("R", "W", "unique_W", "per_address")}
    require(same["R"] and same["per_address"], f"{name}: read or address history changed")
    old_order, new_order = old["tx"].pop("order"), new["tx"].pop("order")
    require(len(old_order) == len(new_order), f"{name}: different write count after deduplication")
    positions = [(i, x, y) for i, (x, y) in enumerate(zip(old_order, new_order), 1) if x != y]
    # Report (and pin) the one observed cross-address swap, instead of
    # claiming that every global stream matches after removing duplicates.
    expected = ([(3504, "0xa00101e0", "0xa0000520"), (3505, "0xa0000520", "0xa00101e0")]
                if name == "r35-current-sdram-heap" else [])
    require(positions == expected and same["unique_W"] == (not positions), f"{name}: global write order")
    require(new["writes"] + old["tx"]["repeated"] == old["writes"], f"{name}: B delta")
    return dict(image=meta["image"], model=meta["model"], before_model=BEFORE_MODELS[mode],
                write_order_changes=positions, ref_sha256=REF_SHA if mode != "perf" else None,
                config=meta["config"], before=old, after=new, delta=diff, equal_streams=same)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--case", action="append", dest="cases")
    parser.add_argument("--csv", type=Path)
    args = parser.parse_args()
    model_ids = {line.split()[0] for line in (PREV / "models.sha256").read_text().splitlines()}
    require({REF_SHA, *BEFORE_MODELS.values()} <= model_ids, "missing original DUT/REF identities")
    previous = json.loads((PREV / "results.json").read_text())
    cases = args.cases or [name for name, (mode, _) in CASES.items() if mode != "before"]
    rows = {}
    for name in cases:
        rows[name] = pair(args.folder, previous, name)
        print(f"{name} verified", file=sys.stderr, flush=True)
    if args.csv:
        with args.csv.open("w") as out:
            writer = csv.writer(out, lineterminator="\n")
            fields = ["cycles", "wb", "guest", "rdmmio", "wrmmio", "scored", "total",
                      "wb_rate", "apb", "beats", "writes", "tmt", "i_amat", "d_mmio"]
            writer.writerow(["case", "image", "model", "phase", *fields,
                             "repeated", "checked_refills", "same_read_stream", "same_unique_writes", "same_per_address"])
            for case, result in rows.items():
                for phase in ("before", "after"):
                    m = result[phase]
                    writer.writerow([case, result["image"], result["model"] if phase == "after" else result["before_model"],
                                     phase, *(m[k] for k in fields), m["tx"]["repeated"], m["tx"]["checked_refills"],
                                     result["equal_streams"]["R"], result["equal_streams"]["unique_W"],
                                     result["equal_streams"]["per_address"]])
    print(json.dumps(rows, indent=2))


if __name__ == "__main__":
    main()
