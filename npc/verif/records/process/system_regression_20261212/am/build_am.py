#!/usr/bin/env python3
"""Build the AM tests into a fresh, isolated tree. Never run a platform Make target."""
import argparse
import hashlib
import os
from pathlib import Path
import subprocess as sp

ROOT = Path(__file__).resolve().parents[6]
APP = Path("am-kernels/tests/am-tests")
ALL = "hidtvkampH"
# (ARCH, WITH_SDL, specialize selector, cases)
VARIANTS = {
    "nv": ("riscv64-npc", "y", False, "hkv"),
    "nv-one": ("riscv64-npc", "y", True, "hkv"),
    "headless": ("riscv64-npc", "0", False, ALL),
    "one": ("riscv64-npc", "0", True, ALL),
    "scan": ("riscv64-npc", "0", False, "d"),
    "yield": ("riscv64-npc", "0", True, "i"),
    "nemu": ("riscv64-nemu", "0", False, "hkvHdmitap"),
}


def build(target, variant, cases):
    arch, sdl, specialize, default = VARIANTS[variant]
    if cases and (set(cases) - set(default) or len(cases) != len(set(cases))):
        raise ValueError("Invalid or duplicate test")
    dest = target / variant
    dest.mkdir(parents=True, exist_ok=False)
    with sp.Popen(["tar", "--exclude=build", "--exclude=.git", "-cf", "-",
                   "abstract-machine", APP, "npc/.npc_config"], cwd=ROOT, stdout=sp.PIPE) as pack:
        sp.run(["tar", "-xf", "-", "-C", dest], stdin=pack.stdout, check=True)
        if pack.wait():
            raise RuntimeError("tar failed")
    env = dict(os.environ, AM_HOME=str(dest / "abstract-machine"), NPC_HOME=str(dest / "npc"),
               CCACHE_DIR=str(dest / "ccache"))
    # Do not vary file-name strings in AM panic()/assert() with the scratch location.
    # The first run used this prefix without a map. Keep the same embedded path.
    if any(ch.isspace() or ch == '=' for ch in str(dest)):
        raise ValueError("use an isolated path without whitespace or '='")
    env["CFLAGS"] = f"-fmacro-prefix-map={dest}=/tmp/ysyx-regression-1212/am/{variant}"
    for key in ("MAKEFLAGS", "MFLAGS", "MAKEFILES", "MAKEOVERRIDES", "BOOT_S", "LDS", "HEAP_SIZE"):
        env.pop(key, None)
    app = dest / APP
    path = app / "src/main.c"
    if variant == "scan":
        # Keep the complete original dispatcher and BSS. Only shorten timer_test's spin.
        scan = app / "src/tests/devscan.c"
        source = scan.read_text()
        if source.count("< 10000000;") != 1:
            raise ValueError("Unknown scan loop")
        scan.write_text(source.replace("< 10000000;", "< 1000;"))
    if variant == "yield":
        # Explicit short-wait CTE probe; never used for the original 10^7-loop case.
        intr = app / "src/tests/intr.c"
        source = intr.read_text()
        if source.count("< 10000000;") != 1:
            raise ValueError("Unknown yield loop")
        intr.write_text(source.replace("< 10000000;", "< 1000;"))
    original = path.read_text()
    for case in cases or default:
        command = ["make", "-C", app, "-j3", "image", "ARCH=" + arch,
                   "BOOT_MODE=psram", "WITH_SDL=" + sdl, "mainargs=" + case]
        if specialize:
            # Optional fast diagnostic only. The full image uses the unmodified switch.
            token = "switch (args[0])"
            if original.count(token) != 1:
                raise ValueError("Unknown AM test dispatcher")
            path.write_text(original.replace(token, "switch ('%s')" % case))
            command.append("HEAP_SIZE=0x400000")
        with (dest / (case + ".build")).open("xb") as log:
            sp.run(command, cwd=dest, env=env, stdout=log, stderr=sp.STDOUT, check=True)
        for ext in (".bin", ".elf"):
            data = (app / "build" / ("amtest-" + arch + ext)).read_bytes()
            if not data or (ext == ".elf" and data[:4] != b"\x7fELF"):
                raise ValueError("invalid image")
            out = dest / (case + ext)
            out.write_bytes(data)
            print(hashlib.sha256(data).hexdigest(), out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new directory or parent of new variants")
    parser.add_argument("variant", nargs="+", choices=list(VARIANTS))
    parser.add_argument("--cases", help="letters to build, e.g. hkv")
    args = parser.parse_args()
    for mode in args.variant:
        build(args.output.resolve(), mode, args.cases)
