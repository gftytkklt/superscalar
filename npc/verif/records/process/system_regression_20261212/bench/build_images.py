"""Rebuild the exact MicroBench test inputs without modifying the worktree."""
import argparse
import hashlib
import os
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[6]
MB = Path("am-kernels/benchmarks/microbench")
# find order in original isolated run vs checkout. Preserve both to replay the experiments.
MB_ORDER = (
    "dinic/dinic.cc sieve/sieve.c lzip/lzip.c lzip/quicklz.c fib/fib.c 15pz/15pz.cc "
    "qsort/qsort.c queen/queen.c ssort/ssort.cc bench.c md5/md5.c bf/bf.c",
    "ssort/ssort.cc queen/queen.c bench.c bf/bf.c fib/fib.c lzip/lzip.c "
    "lzip/quicklz.c 15pz/15pz.cc qsort/qsort.c md5/md5.c dinic/dinic.cc sieve/sieve.c"
)
KLIB_ORDER = ("string.c stdio.c stdlib.c cpp.c int64.c",
              "stdio.c cpp.c int64.c stdlib.c string.c")
HASH = {
    "xip": "65fa6592a2a7c14595614ab882eeb3535fe4e199bcbf46eea123b87e2a54dafe",
    "sdram-heap": "44cb7560573414e167ba29c69f3922c8fa2501215c96a31f233f87ec1b3c03b8",
    "psram": "8a7fdc0e4fbd9dff272cd5d4b9a5350d60cc4fc0a44b8b9502da10e224149ab1",
    "checkout-xip": "047e1b0e54daad68dcb8303b5752768d63f6272d9c3d202de069a0e65986cc64",
    "historic-xip": "a1452cf2edcedc4abe61e57e89168602212c83b324db3cce2071422993e1a87a",
    "current-xip": "d9310a4fcf6464cbe77c24a8de0da6f4cead4266b65cd9968bc2d8401b003ae9",
    "current-sdram-heap": "1b2684e456ae0ff8f8fe03cb975fe6b576f23dfcabe1f09da8302d19dd31843e",
    "mapped-current-xip": "29c1aaaf1d68157d0d9ca25080575f0f8e01c5b23a9467f46abcb707210cf9bb",
    "mapped-current-sdram-heap": "8163c522f21a08b3781bddf74cd9c464f64555d66ed24e4a9a1149c5b6129f8c",
    "mapped-historic-xip": "1c24bcf30674dae6f56da10e056b2b0db0f8de6ef38cb5f1f198562acf2d419d",
    "archive": "c073286c7a7bdcfec5bc5bec6547c659200188cb3a33921d5548d48ed85df12a",
}


def pin(directory, names):
    file = directory / "Makefile"
    sources = ["src/" + n for n in names.split()]
    found = {str(f.relative_to(directory)) for f in (directory/"src").rglob("*")
             if f.suffix in (".c", ".cc")}
    if set(sources) != found:
        raise ValueError(f"source drift: {found ^ set(sources)}")
    s, count = re.subn(r"^SRCS\s*=.*$", "SRCS = " + " ".join(sources), file.read_text(), flags=re.M)
    if count != 1:
        raise ValueError(f"unknown source definition: {file}")
    file.write_text(s)


def build(work, name):
    layout = "sdram-heap" if name.endswith("sdram-heap") or name == "archive" else name.split("-")[-1]
    directory = work / name
    directory.mkdir()
    old = "historic" in name or name == "archive"
    copy = ["tar", "-cf", "-", "--exclude=build", "--exclude=.git", MB, "npc/.npc_config"]
    if not old:
        copy.append("abstract-machine")
    for cmd in [copy] + ([["git", "archive", "1c546b5", "--", "abstract-machine"]] if old else []):
        data = subprocess.check_output(cmd, cwd=ROOT)
        subprocess.run(["tar", "-xf", "-"], input=data, cwd=directory, check=True)
    src = directory / MB
    am = directory / "abstract-machine"
    ordered = name not in ("xip", "sdram-heap", "psram")
    pin(src, MB_ORDER[ordered])
    pin(am / "klib", KLIB_ORDER[ordered and not name.startswith("checkout-")])
    # Assertions embed __FILE__ in .rodata. Encode the original build prefix.
    prefix = ("/home/gftyt/ysyx-workbench" if name.startswith("mapped-") or name == "archive"
              else "/tmp/ysyx-regression-1212/bench/" + name)
    env = dict(os.environ, AM_HOME=str(am), NPC_HOME=str(directory / "npc"),
               CCACHE_DIR=str(work / "ccache"), CFLAGS=f"-ffile-prefix-map={directory}={prefix}")
    for k in ("MAKEFLAGS", "MAKEOVERRIDES", "MFLAGS", "LDS", "BOOT_S"):
        env.pop(k, None)
    with (work / (name + ".build.log")).open("xb") as log:
        subprocess.run(["make", "-j3", "ARCH=riscv64-npc", "BOOT_MODE=" + layout,
                        "HEAP_SIZE=0x400000", "DIFF=1", "WITH_SDL=0", "mainargs=test", "image"],
                       cwd=src, env=env, stdout=log, stderr=subprocess.STDOUT, check=True)
    data = (src / "build/microbench-riscv64-npc.bin").read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    if digest != HASH[name]:
        raise ValueError(f"binary differs: {name}: {digest} != {HASH[name]}")
    with (work / (name + ".bin")).open("xb") as out:
        out.write(data)
    print(name, digest, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new directory")
    parser.add_argument("names", nargs="*", help="optional image names, default all")
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir()
    for name in args.names or HASH:
        if name not in HASH:
            parser.error(f"unknown image {name}")
        build(out, name)
