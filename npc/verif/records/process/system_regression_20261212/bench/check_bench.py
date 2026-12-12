"""Check a MicroBench test run, including UART, simulation and PERF outcomes."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[3] / "perf"))
from amat_report import parse_log

KERNELS = "qsort queen bf fib sieve 15pz dinic lzip ssort md5".split()
# Only remove known debug records. They can interrupt the UART mid-word.
NOISE = re.compile(r"(?:BASE [RW]: |DC[RW]: |PERF\[snap @ |AXIEQ [BR]: |EQ t1'-t0=)[^\n]*\n")
LEGACY = "r45-old"
LAYOUTS = ("xip", "sdram-heap", "psram")
CONFIGS = {
    **{f"{kind}-{layout}": (kind, layout) for kind in ("r45-new", LEGACY, "direct")
       for layout in LAYOUTS},
    "z-sdram-heap": ("z", "sdram-heap"),
    "perf-xip": ("perf", "xip"),
    "perf-checkout-xip": ("perf", "checkout-xip"),
    **{"r35-" + layout: ("r35", layout) for layout in (
        "xip", "sdram-heap", "archive", "current-xip", "current-sdram-heap",
        "historic-xip", "mapped-historic-xip", "mapped-current-xip", "mapped-current-sdram-heap")},
}


def need(result, reason):
    if not result:
        raise ValueError(reason)


def check(raw, status, kind, image):
    text = re.sub(r"\x1b\[[0-9;]*m", "", raw)
    need(status == 0, f"simulator status {status}")
    need(not re.search(r"ABORT|BAD TRAP|SIM_END|STUCK|TIMEOUT|HANG|does not match|%Error|"
                       r"\$finish|finish requested by RTL|Assertion failed", text), "failure marker")
    s = NOISE.sub("", text)

    def one(pattern):
        values = re.findall(pattern, s, re.M)
        need(len(values) == 1, f"expected one {pattern}, found {len(values)}")
        return values[0]

    path, size = one(r"^The image is (.+), size = (\d+)$")
    need(Path(path).name == image + ".bin", "wrong image")
    one(r"^======= Running MicroBench \[input \*test\*\] =======$")
    need(re.findall(r"^\[([a-z0-9]+)\] .+?: \* Passed\.$", s, re.M) == KERNELS, "kernel list")
    need(s.count(" Passed.") == 10 and not re.search(r"Ignored |Failed\.|MicroBench FAIL", s),
         "kernel results")
    one(r"^MicroBench PASS$")
    one(r"^Total  time: .+ ms$")
    need(s.rstrip().endswith("bye ysyx!"), "incomplete output")
    dut = int(one(r"^\d+: HIT GOOD TRAP at pc = (0x[\da-fA-F]+)$"), 16)
    diff = kind != "perf"
    need(one(r"^difftest: (\w+)$") == ("ON" if diff else "OFF"), "DIFF mode")
    need(s.count("HIT GOOD TRAP") == 1 + diff, "trap count")
    ref, port = None, None
    if diff:
        ref = int(one(r"nemu: HIT GOOD TRAP at pc = (0x[\da-fA-F]+)$"), 16)
        port = int(one(r"^init difftest at port (-?\d+)$"))
        if kind != LEGACY:
            need(dut == ref and port == 0, "DUT and REF terminal/initialization mismatch")
    cycles, wb = map(int, one(r"^PERF\[final\]: cycles=(\d+) retire=(\d+) "))
    beats, errors, mismatch, writes, werr = map(
        int, one(r"^AXIDLY_CHECK: n_rbeats=(\d+) eq_viol_r=(\d+) burst_mismatch=(\d+)"
                 r" \| n_b=(\d+) eq_viol_b=(\d+) "))
    need(not mismatch, "AXI burst length")
    sdram = "sdram-heap" in image or image == "archive"
    need((beats > 0 and writes > 0) if sdram else (beats == writes == 0), "storage route")
    if kind != LEGACY:
        end = tuple(map(int, one(r"^PERF\[ebreak\]: cycles=(\d+) retire=(\d+) ")))
        need((cycles - 1, wb) == end and wb > 0, "retirement window")
        need(sorted(re.findall(r"^PERF-CHECK OK (\w+)", s, re.M)) == ["cat_sum", "fetch", "pipeline"]
             and s.count("PERF-CHECK ") == 3, "counter checks")
        if kind not in ("direct", "z"):
            parse_log(raw)
        if sdram:
            rd, wr = map(int, one(r"^PERF\[ebreak\]  rd_region: .*? sdram=(\d+) "
                                  r"\| st_region: .*? sdram=(\d+) "))
            if kind == "z":
                need((rd, wr) == (beats, writes), "single-beat route")
            else:
                need(beats % 4 == 0 and beats < rd and writes < wr, "cache route")
    return dict(cycles=cycles, wb=wb, dut=hex(dut), ref=hex(ref) if diff else None,
                port=port, beats=beats, writes=writes, size=int(size),
                checks_failed=text.count("PERF-CHECK FAIL"), log_sha256=hashlib.sha256(raw.encode()).hexdigest())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("names", nargs="*", help="case names (default: complete matrix)")
    parser.add_argument("--directory", type=Path, default=HERE)
    args = parser.parse_args()
    result = {}
    for name in args.names or CONFIGS:
        kind, image = CONFIGS[name]
        file = args.directory / (name + ".log")
        try:
            result[name] = check(file.read_text(), int(file.with_suffix(".rc").read_text()), kind, image)
        except (OSError, ValueError) as error:
            parser.error(f"{name}: {error}")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
