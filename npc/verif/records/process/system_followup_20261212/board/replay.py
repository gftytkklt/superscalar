"""Re-run NVBoard using the original unshifted-pixel, wire and command oracles."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from contextlib import redirect_stdout
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
PREV = HERE.parents[1] / "system_regression_20261212/nvboard"
sys.path.insert(0, str(PREV))
from run_board import check, ensure, execute, LIMITS, sha, SMALL
import boot_rt

CASES = ["board-v", "boot-sdram", "board-fill", "board-k", "boot-psram", "board-shell",
         "board-h", "baseline-fill", "board-gpio", "short-h", "short-k", "short-v",
         "original-sdram", "short-fill"]
OLD_ERROR = "307200/307200 wrong RGB positions, 0 wrong at offset +10"


def settings(name):
    group, case = name.split("-")
    if group in ("boot","original"):
        # Both BSP images must reach the same full serial command list.
        limit = 160000000 if group=="boot" else 40000000
        image = (PREV/"boot"/case/"current/inputs").read_text().splitlines()[1].split()[0]
        return "boot-"+case, limit, image
    records = json.loads((PREV/"evidence/results.json").read_text())
    source = "board-fill" if case=="fill" else name
    previous = next(record for record in records if record["test"] == source)
    return case, (SMALL if group in ("short", "baseline") else LIMITS)[case], previous["image"]


def result(folder, name):
    case, limit, digest = settings(name)
    hashes = [r.split()[0] for r in (folder/"inputs").read_text().splitlines()]
    ensure(len(hashes)==3 and hashes[1]==digest, "image mismatch "+name)
    if case.startswith("boot-"):
        ensure(boot_rt.check(folder, case[5:], limit, False), "stalled startup")
        raw = boot_rt.ANSI.sub("", (folder/"run.log").read_bytes().decode(errors="replace"))
        serial = boot_rt.rt.check(case[5:], raw.partition(f"[SIM] t={limit} reach SIM_END")[0])
        decoded = boot_rt.ANSI.sub("", (folder/"term.txt").read_text()).replace("\r", "")
        ensure(serial == decoded, "wire serial differs from host transcript")
        message = f"11 boot commands, hello and return to msh, {len(serial)} bytes"
    elif name == "baseline-fill":
        try:
            check(folder, "fill", limit)
        except ValueError as err:
            ensure(str(err) == OLD_ERROR, "not the original failure: "+str(err))
            message = str(err)
        else:
            raise ValueError("unfixed VGA passed unexpectedly")
    else:
        message = check(folder, case, limit)
    status = "CONTROL" if name == "baseline-fill" else ("PASS" if case == "h" else "OBSERVED")
    files = {f.name: sha(f) for f in sorted(folder.iterdir()) if f.is_file()}
    return dict(test=name, status=status, detail=message, limit=limit, rc=int((folder/"rc").read_text()),
                model=hashes[0], image=hashes[1], ref=hashes[2], files=files)


def run(work, name):
    case, limit, digest = settings(name)
    folder = work/"runs"/name
    if case in ("h", "k", "v"):
        image = work/"images"/("nv-one" if name.startswith("short-") else "nv")/(case+".bin")
    else:
        image = work/"images"/(case+".bin")
    ensure(sha(image)==digest, "different workload "+name)
    model = "baseline" if name=="baseline-fill" else "models"
    exe = work/model/("nv/ysyxSoCFull" if name=="board-h" else "observe")
    print("start", name, digest, flush=True)
    execute(folder, exe, image, case, limit)
    report = result(folder, name)
    print(name, report["status"], report["detail"], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--cases", nargs="+", choices=CASES, default=CASES)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    work = args.work.resolve()
    if args.check:
        for name in args.cases:
            with redirect_stdout(sys.stderr):
                row = result(work/"runs"/name, name)
            print(json.dumps(row))
    else:
        with ThreadPoolExecutor(args.jobs) as pool:
            list(pool.map(lambda name: run(work, name), args.cases))
