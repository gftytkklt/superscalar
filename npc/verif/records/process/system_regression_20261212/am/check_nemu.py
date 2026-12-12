#!/usr/bin/env python3
"""Bounded AM checks against the existing RV64 NEMU, using a private disk copy."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
from subprocess import Popen, STDOUT, TimeoutExpired
import time

ROOT = Path(__file__).resolve().parents[6]
BIN = ROOT / "nemu/build/riscv64-nemu-interpreter"
DISK = ROOT / "navy-apps/build/ramdisk.img"
ANSI = re.compile(r"\x1b\[[0-9;]*m")
GOOD = re.compile(r"nemu: HIT GOOD TRAP at pc = 0x[0-9a-f]+")
BAD = re.compile(r"ABORT|BAD TRAP|panic|Assertion fail|invalid opcode", re.I)
CASES = "hHapiktvmd"
FINITE = "hHap"


def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def evidence(case, text, expected):
    if case == "h":
        return text.count("Hello, AM World @ riscv64\n") == 10
    if case == "H":
        return "Usage: make run mainargs=*" in text and all(f"  {c}: " in text for c in CASES)
    if case == "a":
        return [int(x) for x in re.findall(r"Already play (\d+)/56844 bytes", text)] == [
            *range(4096, 56844, 4096), 56844]
    if case == "p":
        return "Not supported architecture." in text
    if case == "i":
        return bool(re.search(r"y = yield\n[tdy]*t[tdy]*y", text))
    if case == "k":
        return "Try to press any key (uart or keyboard)..." in text
    if case == "t":
        return all(x in text for x in ["GMT (1 second).", "GMT (2 seconds)."])
    if case == "v":
        ticks = re.findall(r"^(\d+): FPS = ([1-9]\d*)$", text, re.M)
        return len(ticks) >= 2 and int(ticks[1][0]) > int(ticks[0][0])
    if case == "m":
        return bool(re.search(r"\n0{16}", text))
    if case == "d":
        if not re.search(r"Loop 10\^7 time elapse: [1-9]\d* ms", text):
            return False
        if "Screen size: 800 x 600" not in text or "Test End!\n" not in text:
            return False
        image = text.partition("Show first 512 bytes\n")[2].partition("Test End!")[0]
        return "".join(image.split()) == expected.hex()
    raise ValueError(case)


def run(case, images, output, expected):
    image, elf = (images / (case + ext) for ext in (".bin", ".elf"))
    log = output / (case + ".log")
    args = ["stdbuf", "-o0", "-e0", BIN, "-b", "-l", output / (case + ".host.log"),
            "-e", elf, image]
    env = dict(os.environ, NAVY_HOME=str(output), SDL_AUDIODRIVER="dummy", SDL_VIDEODRIVER="dummy")
    bounded_stop = False
    with log.open("xb") as out:
        proc = Popen(args, cwd=output, stdout=out, stderr=STDOUT, env=env)
        start = time.monotonic()
        try:
            while proc.poll() is None and time.monotonic() - start < 90:
                time.sleep(0.025)
                text = ANSI.sub("", log.read_text(errors="replace"))
                if BAD.search(text):
                    break
                if case not in FINITE and evidence(case, text, expected) and proc.poll() is None:
                    bounded_stop = True
                    break
        finally:
            if proc.poll() is None:
                proc.terminate()
            try:
                proc.wait(timeout=2)
            except TimeoutExpired:
                proc.kill()
                proc.wait()
    text = ANSI.sub("", log.read_text(errors="replace"))
    ok = evidence(case, text, expected) and not BAD.search(text)
    if case in FINITE:
        ok &= proc.returncode == 0 and len(GOOD.findall(text)) == text.count("GOOD TRAP") == 1
        status = "UNSUPPORTED_RETURN" if case == "p" else "PASS"
    else:
        # SDL translates SIGTERM to SDL_QUIT. NEMU_QUIT prints statistics and returns 0.
        # Require that this process reached the event *before* we requested termination.
        ok &= (bounded_stop and not GOOD.search(text) and proc.returncode == 0
               and "total guest instructions =" in text)
        status = "OBSERVED"
    return {"case": case, "code": proc.returncode, "status": status if ok else "FAIL",
            "stop_after_event": bounded_stop, "sha256": sha(image), "log": sha(log)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("images", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    (output / "build").mkdir()
    copy = output / "build/ramdisk.img"
    shutil.copyfile(DISK, copy)
    initial = sha(copy)
    with copy.open("rb") as f:
        sample = f.read(512)
    if len(sample) != 512 or initial != sha(DISK):
        raise RuntimeError("invalid disk copy")
    rows = []
    for case in CASES:
        result = run(case, args.images.resolve(), output, sample)
        rows.append(result)
        print(case, result["status"], result["code"], flush=True)
    unchanged = initial == sha(copy)
    (output / "result.json").write_text(json.dumps(dict(nemu=sha(BIN), disk=initial,
        unchanged=unchanged, cases=rows), indent=2) + "\n")
    if not unchanged or any(r["status"] == "FAIL" for r in rows):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
