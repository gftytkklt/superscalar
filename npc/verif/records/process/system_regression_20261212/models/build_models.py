"""Rebuild the functional DIFF pair away from the course root Makefile."""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[5]
OBS = HERE.parent / "nvboard"
SOC_PATCH = HERE.parents[1] / "system_repairs_20261212/fabric/ysyxSoC.patch"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build(dest, old=False, board=True):
    dest = dest.resolve()
    dest.mkdir(parents=True, exist_ok=False)
    env = dict(os.environ, NVBOARD_HOME=str(dest/"nvboard"), NPC_HOME=str(dest/"npc"),
               CCACHE_DIR=str(dest.parent/"ccache"), PYTHONDONTWRITEBYTECODE="1")
    for item in ["npc/Makefile", "npc/.npc_config", "npc/constr", "npc/csrc", "npc/vsrc",
                 "npc/verif/perf", "npc/ysyxSoC/perip", "npc/ysyxSoC/generated"] + (["nvboard"] if board else []):
        src, dst = ROOT/item, dest/item
        dst.parent.mkdir(parents=True, exist_ok=True)
        if src.is_dir():
            shutil.copytree(src, dst, ignore=shutil.ignore_patterns("build", ".git", "__pycache__"))
        else:
            shutil.copy2(src, dst)

    def run(args, cwd=dest, **kwargs):
        return subprocess.run(args, env=env, check=True, cwd=cwd, **kwargs)

    if old:
        # Use the pre-repair SoC copy including the previous local R45 changes.
        # Only undo this batch. No edits in either real repository.
        patch = subprocess.check_output(["git", "archive", "65edf6c", "npc/Makefile",
                                         "npc/csrc", "npc/vsrc", "npc/verif/perf"], cwd=ROOT)
        run(["tar", "-xf", "-"], input=patch)
        run(["git", "apply", "--reverse", "--exclude=soc/SoC.scala", SOC_PATCH],
            cwd=dest/"npc/ysyxSoC")

    for variant in (["fast"] if not old else []) + (["nv"] if board else []):
        make = ["make", "-C", "npc", "BUILD_DIR="+str(dest/variant), "DIFF=1",
                "PERF=0", "WITH_TRACE=0", "WITH_SDL="+str(int(variant=="nv")),
                "VERILATOR=verilator -j 4"]
        with (dest/(variant+".log")).open("w") as log:
            if variant == "nv":
                run(make + ["-j4", "nvboard-archive"], stdout=log, stderr=subprocess.STDOUT)
            run(make + [dest/variant/"ysyxSoCFull"], stdout=log, stderr=subprocess.STDOUT)
        print(variant, sha(dest/variant/"ysyxSoCFull"), flush=True)

    if not board:
        return
    obj = dest/"nv/obj_dir"
    flags = subprocess.check_output(["sdl2-config", "--cflags"], text=True).split()
    run(["g++", "-std=c++14", "-O2", "-I"+str(dest/"nvboard/include"), *flags,
         "-c", OBS/"observe.cpp", "-o", "board-observe.o"], cwd=obj)
    libs = subprocess.check_output(["llvm-config", "--libs"], text=True).split()
    sdl = subprocess.check_output(["sdl2-config", "--libs"], text=True).split()
    objects = ("board-observe.o soctest.o trace.o difftest.o memory.o probe.o auto_bind.o "
               "verilated.o verilated_dpi.o verilated_threads.o VysyxSoCFull__ALL.a").split()
    link = [*objects, "-Wl,--wrap=_ZN4Term7feed_chEh,--wrap=_Z14nvboard_updatev,"
            "--wrap=SDL_UpdateTexture,--wrap=SDL_RenderPresent", *libs, "-ldl",
            dest/"nvboard/build/nvboard.a", *sdl, "-lSDL2_image", "-lSDL2_ttf", "-pthread", "-latomic"]
    run(["g++", *link, "-o", dest/"observe"], cwd=obj)
    if not old:
        run(["g++", "-O2", "-c", OBS/"control.cpp", "-o", dest/"control.o"])
        run(["g++", "-Wl,--wrap=_Z10vga_updatev", dest/"control.o", *link,
             "-o", dest/"masked"], cwd=obj)
    print("observe", sha(dest/"observe"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--fast-only", action="store_true")
    parser.add_argument("--compare-old", action="store_true")
    args = parser.parse_args()
    if args.compare_old and args.fast_only:
        parser.error("Old control applies to NVBoard only")
    build(args.out/"models", board=not args.fast_only)
    if args.compare_old:
        build(args.out/"oldmodels", old=True)
