"""Isolate the course Makefile and build NVBoard with the original SDL observer."""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[5]
OBS = HERE.parents[1] / "system_regression_20261212/nvboard/observe.cpp"
VGA = Path("npc/ysyxSoC/perip/vga/vga_top_apb.v")


def build(dest, baseline, prior_probe):
    dest.mkdir(parents=True, exist_ok=False)
    env = dict(os.environ, NVBOARD_HOME=str(dest/"nvboard"), NPC_HOME=str(dest/"npc"),
               CCACHE_DIR=str(dest.parent/"ccache"), PYTHONDONTWRITEBYTECODE="1")
    for item in ["npc/Makefile", "npc/.npc_config", "npc/constr", "npc/csrc", "npc/vsrc",
                 "npc/verif/perf", "npc/ysyxSoC/perip", "npc/ysyxSoC/generated", "nvboard"]:
        src, dst = ROOT/item, dest/item
        dst.parent.mkdir(parents=True, exist_ok=True)
        if src.is_dir():
            shutil.copytree(src, dst, ignore=shutil.ignore_patterns("build", ".git", "__pycache__"))
        else:
            shutil.copy2(src, dst)
    if prior_probe:
        # Recreate the first validation matrix exactly. The subsequent run
        # uses the current SDRAM monitor on both startup images and both fills.
        probe = "npc/verif/perf/sdramprobe.sv"
        (dest/probe).write_bytes(subprocess.check_output(["git", "-C", ROOT, "show", "65edf6c:"+probe]))
    if baseline:
        # Use the exact pre-fix VGA only. All other components stay current.
        before = subprocess.check_output(["git", "-C", ROOT/"npc/ysyxSoC", "show",
                                          "796b2c54:perip/vga/vga_top_apb.v"])
        (dest/VGA).write_bytes(before)
    with (dest/"sources.sha256").open("x") as out:
        for path in sorted(p for p in dest.rglob("*") if p.is_file() and p.name != "sources.sha256"):
            print(hashlib.sha256(path.read_bytes()).hexdigest(), path.relative_to(dest), file=out)

    def run(args, cwd=dest, **kw):
        subprocess.run(args, cwd=cwd, env=env, check=True, **kw)

    make = ["make", "-C", "npc", "BUILD_DIR="+str(dest/"nv"), "DIFF=1", "PERF=0",
            "WITH_TRACE=0", "WITH_SDL=1", "VERILATOR=verilator -j 4"]
    with (dest/"nv.log").open("x") as log:
        for target in (["-j4", "nvboard-archive"], [dest/"nv/ysyxSoCFull"]):
            run(make + target, stdout=log, stderr=subprocess.STDOUT)
    obj = dest/"nv/obj_dir"
    flags = subprocess.check_output(["sdl2-config", "--cflags"], text=True).split()
    run(["g++", "-std=c++14", "-O2", "-I"+str(dest/"nvboard/include"), *flags,
         "-c", OBS, "-o", "board-observe.o"], cwd=obj)
    libs = subprocess.check_output(["llvm-config", "--libs"], text=True).split()
    sdl = subprocess.check_output(["sdl2-config", "--libs"], text=True).split()
    objects = ("board-observe.o soctest.o trace.o difftest.o memory.o probe.o auto_bind.o "
               "verilated.o verilated_dpi.o verilated_threads.o VysyxSoCFull__ALL.a").split()
    run(["g++", *objects, "-Wl,--wrap=_ZN4Term7feed_chEh,--wrap=_Z14nvboard_updatev,"
         "--wrap=SDL_UpdateTexture,--wrap=SDL_RenderPresent", *libs, "-ldl",
         dest/"nvboard/build/nvboard.a", *sdl, "-lSDL2_image", "-lSDL2_ttf", "-pthread",
         "-latomic", "-o", dest/"observe"], cwd=obj)
    for path in (dest/VGA, OBS, dest/"nv/ysyxSoCFull", dest/"observe"):
        print(hashlib.sha256(path.read_bytes()).hexdigest(), path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("--baseline", action="store_true", help="change only VGA to 796b2c54")
    parser.add_argument("--prior-probe", action="store_true", help="use the original 6181e68e monitor")
    args = parser.parse_args()
    build(args.work.resolve()/("baseline" if args.baseline else "models"), args.baseline, args.prior_probe)
