"""Run fixed MicroBench images against an explicit DUT. Keep every run out of tree."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = Path(__file__).resolve().parent
PREV = HERE.parents[1] / "system_regression_20261212/bench"
ROOT = HERE.parents[5]
sys.path.insert(0, str(PREV))
from build_images import HASH
from check_bench import CONFIGS, LEGACY, check, need

REF_SHA = "e43d0863c43980ec1dcdeabfbee193aa97f575b747af452d8c30b80ecf74c972"
CASES = {n: (mode, image) for n, (mode, image) in CONFIGS.items() if mode not in (LEGACY, "z")}
for image in ("mapped-current-xip", "mapped-current-sdram-heap"):
    CASES["r45-new-" + image] = ("r45-new", image)
    CASES["before-" + image] = ("before", image)


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def validate(binary, mode):
    stamp = binary.parent / ".build_cfg"
    actual = dict(row.split("=", 1) for row in stamp.read_text().splitlines())
    expected = dict(DIFF=int(mode != "perf"), PERF=int(mode != "direct"),
                    PERF_R45=int(mode in ("r45-new", "before")), PERF_R426=0,
                    WITH_SDL=0, WAVE=0, WITH_TRACE=0, DEBUG_AXIDLY=0, DEBUG_APBDLY=0)
    for key, value in expected.items():
        need(str(value) == actual.get(key), f"{stamp} expected {key}={value}, got {actual.get(key)}")
    if mode == "before":
        need(sha(binary) == "187dbad5a8e5eab191156084a8c706de04f563d94eb4a90b62ece58311cb71e9",
             "unrecognized comparison model")
    return actual


def run(out, name, binary, images, ref):
    mode, image = CASES[name]
    config = validate(binary, mode)
    guest = images / (image + ".bin")
    need(sha(guest) == HASH[image], f"{guest}: wrong binary")
    args = [binary, guest] + ([ref] if mode != "perf" else [])
    identity = {"model": sha(binary), "image": sha(guest), "mode": mode, "config": config,
                "ref_sha256": sha(ref) if mode != "perf" else None}
    log = out / (name + ".log")
    env = dict(os.environ, SIM_END="400000000", WAVE_ON="0")
    for key in ("PERF_CTR_TRACE", "CACHESIM_TRACE", "RETIRE_TRACE"):
        env.pop(key, None)
    print(f"START {name}", flush=True)
    with log.open("xb") as f:
        proc = subprocess.run(["timeout", "-k", "5s", "1800", *args], cwd=out, env=env,
                              stdout=f, stderr=subprocess.STDOUT)
    (out / (name + ".rc")).write_text(str(proc.returncode) + "\n")
    need(sha(guest) == HASH[image] and sha(binary) == identity["model"] and
         (mode == "perf" or sha(ref) == identity["ref_sha256"]), "inputs changed")
    raw = log.read_text()
    need("SDRAMPROBE " not in raw, "SDRAM slave diagnostics")
    result = check(raw, proc.returncode, mode, image)
    (out / (name + ".json")).write_text(json.dumps({**identity, **result}, indent=2) + "\n")
    print(f"OK {name} cycles={result['cycles']} WB={result['wb']} B={result['writes']}", flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("mode", choices=sorted({m for m, _ in CASES.values()}))
    ap.add_argument("binary", type=Path)
    ap.add_argument("images", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--ref", type=Path, default=ROOT / "nemu/build/riscv64-nemu-interpreter-so")
    ap.add_argument("--jobs", type=int, default=2)
    ap.add_argument("--case", action="append", dest="cases")
    args = ap.parse_args()
    runs = [n for n, (m, _) in CASES.items() if m == args.mode]
    if args.cases:
        need(set(args.cases) <= set(runs) and len(set(args.cases)) == len(args.cases), "incompatible cases")
        runs = args.cases
    if args.mode != "perf":
        need(sha(args.ref) == REF_SHA,
             "use the same REF as the original matrix")
    args.out.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        rows = [pool.submit(run, args.out.resolve(), n, args.binary.resolve(),
                            args.images.resolve(), args.ref.resolve()) for n in runs]
        for row in rows:
            row.result()


if __name__ == "__main__":
    main()
