"""Capture two independent delay profiles and check the resulting witnesses."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import argparse
import hashlib
import json
import subprocess
import sys
import tempfile

from images import negatives, require, validate


def save(path, data):
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")


def hashes(paths):
    return {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}


def capture(board, firmware):
    model = board / "obj/Vp2_top"
    fw, elf = (firmware / ("fw_jump." + ext) for ext in ("bin", "elf"))
    boot, probe, bounds, translated = (board / (name + ".bin")
                                       for name in ("boot", "probe", "bounds", "translated"))
    dtb = board / "ooo.dtb"
    images = fw, elf, dtb, probe, boot
    out = Path(tempfile.mkdtemp(prefix="run-", dir=board))
    print("Evidence", out, flush=True)
    files = [model, *images, bounds, translated, board / "soc.v", board.parent / "p2/ooo_soc.v",
             Path("Makefile"), Path("../vsrc/ysyx_22040750.v"), Path("../verif/tb_signatures.h"),
             Path("system/p2_top.sv"), Path("system/observe.h"), Path("system/axi.h"),
             *Path("rtl").glob("*.sv"), *Path("platform").glob("*.S"),
             *Path("platform").glob("*.py"), *Path("system").glob("*.py"),
             *(Path("platform") / p for p in ("model.cpp", "uart.h", "uart_test.cpp"))]
    initial = hashes(files)
    save(out / "inputs.json", initial)
    save(out / "layout.json", validate(*images))
    print("[PASS] image negatives", len(negatives(*images, out)), flush=True)

    def profile(delay):
        for name, args in (("bounds", [bounds]), ("translated", [translated, "--translated"]),
                           ("firmware", [boot, fw, dtb, probe])):
            prefix = out / f"{name}-{delay}"
            with prefix.with_suffix(".log").open("w") as log:
                subprocess.run([model, prefix, str(delay), *args], stdout=log, stderr=subprocess.STDOUT,
                               check=True, timeout=1200)
            msg = prefix.with_suffix(".log").read_text().strip()
            require(msg.startswith("[PASS] cycle="), f"incomplete model run {prefix}")
            print(prefix.name, msg, flush=True)

    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(profile, (0, 3)))
    require(initial == hashes(files), "platform inputs changed")
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--board", type=Path, required=True)
    parser.add_argument("--firmware", type=Path, required=True)
    args = parser.parse_args()
    out = capture(args.board, args.firmware)
    subprocess.run([sys.executable, "-B", "platform/verify.py", out], check=True)


if __name__ == "__main__":
    main()
