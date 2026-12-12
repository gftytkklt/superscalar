#!/usr/bin/env python3
"""Run or recheck an isolated AM workload. Terminal and bounded event checks are distinct."""
import argparse
import hashlib
import json
from pathlib import Path
import os
import re
import signal
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[5]
REF = ROOT / "nemu/build/riscv64-nemu-interpreter-so"
OLD = HERE.parents[1] / "system_repairs_20261212/backups/ysyxSoCFull"
sys.path.insert(0, str(ROOT / "npc/verif"))
from riscv_tests_run import classify, measurement

# Opaque image identity is checked separately. Every model uses the same REF.
# Columns: source, model, selector, simulation half-cycle budget, expected stopping rule.
CASES = {
    "quick-h": ("headless", "fast", "h", 200000000, "terminal"),
    "full-fast-i": ("headless", "fast", "i", 5000000000, "watch"),
    "full-fast-d": ("headless", "fast", "d", 5000000000, "watch"),
    "scan-fast-d": ("scan", "fast", "d", 100000000, "event"),
    "quick-a": ("headless", "fast", "a", 140000000, "terminal"),
    "new-h": ("headless", "new", "h", 800000000, "terminal"),
    "old-h": ("headless", "old", "h", 800000000, "old-pc"),
    "new-t": ("headless", "new", "t", 800000000, "event"),
    "new-d": ("headless", "new", "d", 800000000, "event"),
    "one-new-h": ("one", "new", "h", 4000000, "short"),
    "one-old-h": ("one", "old", "h", 4000000, "short"),
    "longer-new-h": ("one", "new", "h", 8000000, "terminal"),
    "longer-old-h": ("one", "old", "h", 8000000, "old-pc"),
    "one-fast-k": ("one", "fast", "k", 2400000, "event"),
    "one-new-k": ("one", "new", "k", 7500000, "event"),
    "one-old-k": ("one", "old", "k", 7500000, "event"),
    "one-fast-H": ("one", "fast", "H", 8000000, "terminal"),
    "one-fast-p": ("one", "fast", "p", 8000000, "terminal"),
    "one-fast-m": ("one", "fast", "m", 1600000, "event"),
    "one-fast-t": ("one", "fast", "t", 6200000, "event"),
    "one-fast-v": ("one", "fast", "v", 28000000, "event"),
    "yield-fast-i": ("yield", "fast", "i", 5000000, "event"),
}
ANSI = re.compile(r"\033\[[0-9;]*m")
FATAL = re.compile(r"ABORT|BAD TRAP|does not match|%Error|finish requested by RTL|Assertion fail|PERF-CHECK FAIL")
HELLO = "Hello, AM World @ riscv64\n"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


SNAP = re.compile(
    r"PERF\[snap @ \d+\]: cycles=\d+ deliver=\d+ decode=\d+ retire=\d+ lsu=\d+ exu=\d+"
    r" \| ifu_miss=\d+ mul_cyc=\d+ lsu_lat=\d+ \| mem=\d+ csr=\d+ branch=\d+"
    r" compute=\d+ other=\d+ bubble=\d+\n")


def event(letter, log):
    # The simulator prints this diagnostic in the middle of serial characters.
    # Strip only a complete, exact record for UART matching. Check the raw log for errors.
    log = SNAP.sub("", log)
    if letter == "h":
        return log.count(HELLO) == 10
    if letter == "H":
        return "Usage: make run mainargs=*" in log and all(f"  {x}: " in log for x in "hHidmtkvap")
    if letter == "a":
        return (log.count("WARNING: riscv64-npc does not support audio\n") == 1
                and "Already play " not in log)
    if letter == "p":
        return "Not supported architecture." in log
    if letter == "k":
        return "Try to press any key (uart or keyboard)..." in log
    if letter == "t":
        return "GMT (1 second)." in log and "GMT (2 seconds)." in log
    if letter == "v":
        return bool(re.search(r"^\d+: FPS = [1-9]\d*$", log, re.M))
    if letter == "m":
        return bool(re.search(r"^0{16}", log, re.M))
    if letter == "i":
        return bool(re.search(r"y = yield\ny{2}", log))
    if letter == "d":
        return bool(re.search(
            r"^heap = \[80096000, 80400000\)\nInput device test skipped\.\n"
            r"Loop 10\^7 time elapse: [0-9]+ ms\nScreen size: 640 x 480\n"
            r"SKIP GPU acceleration: testing framebuffer instead\.\n"
            r"SKIP storage: no disk\.\nTest End!\n", log, re.M))
    raise ValueError(letter)


def watched_event(letter, raw):
    serial = SNAP.sub("", raw)
    if letter == "i":
        return bool(re.search(r"y = yield\n[td]*y", serial))
    if letter == "d":
        return "Test End!\n" in serial
    raise ValueError(letter)


def verdict(case, rc, raw, reason=None):
    variant, model, letter, cap, stop = CASES[case]
    log = ANSI.sub("", raw)
    if "difftest: ON\n" not in log or log.count("difftest: ") != 1 or FATAL.search(log):
        return "FAIL"
    if model != "old" and re.findall("^init difftest at port (.*)$", log, re.M) != ["0"]:
        return "FAIL"
    # The short and long workloads print the same labels. Check the variant on replay.
    if letter in ("i", "d") and not re.search(
            rf"^The image is .*/{variant}/{letter}\.bin, size = \d+$", log, re.M):
        return "FAIL"
    exact = log.count("reach SIM_END") == 1 and f"t={cap} reach SIM_END" in log
    if stop == "watch":
        if rc == 124 and reason == "timeout":
            return "TIMEOUT"
        serial = SNAP.sub("", log)
        if letter == "d":
            valid = event(letter, log) and re.search(r"Loop 10\^7 time elapse: [1-9]\d* ms", serial)
        else:
            valid = HELLO in serial and "  t = timer, d = device, y = yield\n" in serial
        if (reason == "event" and rc == -signal.SIGTERM and "reach SIM_END" not in log and
                "HIT GOOD TRAP" not in log and valid and watched_event(letter, log)):
            return "OBSERVED_THEN_STOPPED"
        return "FAIL"
    if stop == "short":
        if (exact and rc == (0 if model == "old" else 3) and 0 < log.count(HELLO) < 10
                and "HIT GOOD TRAP" not in log):
            return "EARLY_STOP_CONTROL"
        return "FAIL"
    if stop == "event" and "HIT GOOD TRAP" not in log and event(letter, log):
        if rc == 124:
            return "OBSERVED_BEFORE_TIMEOUT"
        if exact and rc == (0 if model == "old" else 3):
            return "OBSERVED"
    if rc == 124:
        return "TIMEOUT"
    if rc or not event(letter, log) or "reach SIM_END" in log or log.count("HIT GOOD TRAP") != 2:
        return "FAIL"
    if stop == "old-pc":
        ref = re.findall(r"nemu: HIT GOOD TRAP at pc = (0x[0-9a-f]+)", log)
        dut = re.findall(r"^\d+: HIT GOOD TRAP at pc = (0x[0-9a-f]+)", log, re.M)
        if len(dut) == len(ref) == 1 and int(dut[0], 16) + 4 == int(ref[0], 16):
            return "OLD_PC_CONTROL"
        return "FAIL"
    if (stop != "terminal" or classify("npc", True, rc, raw)[0] != "PASS"
            or measurement(raw)[1] != "OK"):
        return "FAIL"
    return "UNSUPPORTED_RETURN" if letter in ("a", "p") else "PASS"


def watch(sim, image, ref, output, cap, wall, sink):
    started = time.monotonic()
    letter = image.stem
    # yield emits only one byte with no newline.
    buf = "-o0" if letter == "i" else "-oL"
    proc = subprocess.Popen(["stdbuf", buf, sim, image, ref], cwd=output,
                            env=dict(os.environ, SIM_END=str(cap), WAVE_ON="0"),
                            stdout=sink, stderr=subprocess.STDOUT)
    try:
        while proc.poll() is None:
            raw = Path(sink.name).read_text(errors="replace")
            if FATAL.search(raw):
                why = "error"
            elif watched_event(letter, raw):
                why = "event"
            elif time.monotonic() - started >= wall:
                why = "timeout"
            else:
                time.sleep(0.2)
                continue
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
            return (124 if why == "timeout" else proc.returncode), why
        return proc.returncode, "natural"
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("images", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("cases", nargs="+", choices=CASES)
    parser.add_argument("--fast", type=Path)
    parser.add_argument("--wall", type=int, default=1800)
    parser.add_argument("--check-only", action="store_true")
    args = parser.parse_args()
    models = {"new": ROOT / "npc/build/ysyxSoCFull", "old": OLD, "fast": args.fast}
    output = args.output.resolve()
    if not args.check_only:
        output.mkdir(parents=True, exist_ok=True)
    failed = False
    for case in args.cases:
        variant, model, letter, cap, stop = CASES[case]
        image = args.images.resolve() / variant / (letter + ".bin")
        sim = models[model]
        if not sim:
            parser.error("--fast required for " + case)
        log, state = (output / (case + ext) for ext in (".log", ".state"))
        if not args.check_only:
            with log.open("xb") as sink:
                if stop == "watch":
                    rc, reason = watch(sim.resolve(), image, REF, output, cap, args.wall, sink)
                else:
                    run = subprocess.run(["timeout", "-k", "5", str(args.wall), sim.resolve(), image, REF],
                                         cwd=output, env=dict(os.environ, SIM_END=str(cap), WAVE_ON="0"),
                                         stdout=sink, stderr=subprocess.STDOUT)
                    rc, reason = run.returncode, None
            with state.open("x") as f:
                f.write(f"rc={rc}\n")
                if reason:
                    f.write(f"stop={reason}\n")
        state_text = state.read_text()
        rc = int(re.findall(r"rc=(-?\d+)", state_text)[0])
        reason = re.search(r"^stop=(\w+)$", state_text, re.M)
        text = log.read_text(errors="replace")
        status = verdict(case, rc, text, reason.group(1) if reason else None)
        row = {"case": case, "image": sha(image), "npc": sha(sim), "ref": sha(REF),
               "log": sha(log), "rc": rc, "status": status}
        if reason:
            row["stop"] = reason.group(1)
        if status in ("PASS", "UNSUPPORTED_RETURN"):
            row["cycles"] = int(measurement(text)[0])
        print(json.dumps(row), flush=True)
        failed |= status in ("FAIL", "TIMEOUT", "OBSERVED_BEFORE_TIMEOUT")
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
