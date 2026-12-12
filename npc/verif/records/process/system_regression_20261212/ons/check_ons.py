#!/usr/bin/env python3
"""Exercise the local ONScripter media via SDL2 offscreen, without writing live assets."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import shutil
import struct
import subprocess as sp
import tempfile
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[5]
NAVY = ROOT / "navy-apps"
NANOS = ROOT / "nanos-lite"
DISK = NAVY / "build/ramdisk.img"
OLD_KERNEL = NANOS / "build/nanos-lite-riscv64-nemu.bin"
EMULATOR = ROOT / "nemu/build/riscv64-nemu-interpreter"
MEDIA = ["arc.nsa", "arc1.nsa", "default.ttf", "envdata", "nscript.dat"]
TITLE = "rgb=479385 hash=7675592c19409ef8"
NTERM = ("hash=ec9865b3306a7ca9", "hash=67cf764b7f223f67")
PROMPT = "rgb=69888"
SKIP = shutil.ignore_patterns("build", ".git", "__pycache__")


def require(ok, label):
    if not ok:
        raise RuntimeError(label)


def sha(f):
    with f.open("rb") as data:
        return hashlib.file_digest(data, "sha256").hexdigest()


def entry(f):
    with f.open("rb") as data:
        header = data.read(32)
    require(header[:6] == b"\x7fELF\x02\x01", "ELF64 required")
    return f"Jump to entry = {struct.unpack_from('<Q', header, 24)[0]:#x}"


def compile_target(folder, target, env, log):
    with log.open("ab") as fp:
        sp.run(["make", "-s", "-j3", "-C", folder, *target], stdout=fp,
               stderr=sp.STDOUT, check=True, env=env, timeout=600)


def rebuild(work, probe, cases):
    source = work / "navy-apps"
    for folder in ("apps/onscripter", "scripts", "libs"):
        shutil.copytree(NAVY / folder, source / folder, ignore=SKIP)
    shutil.copy2(NAVY / "Makefile", source)
    for name in ("apps/onscripter/repo/include/ONScripter.h", "libs/libc/Makefile"):
        require((source / name).is_file(), "Missing local sources: " + name)
    if probe:
        event = source / "libs/libminiSDL/src/event.c"
        needle = "if (ev->type > SDL_USEREVENT) return 0;"
        original = event.read_text()
        require(original.count(needle) == 1, "miniSDL input has changed")
        if probe == "trace":
            replacement = ('if (ev->type > SDL_USEREVENT) { '
                           'fprintf(stderr, "OBS rejected=%d base=%d\\n", ev->type, SDL_USEREVENT); '
                           'return 0; }')
            original = "#include <stdio.h>\n" + original
        else:
            replacement = "if (ev->type > SDL_USEREVENT + 6) return 0;"
        event.write_text(original.replace(needle, replacement))
    env = dict(os.environ, NAVY_HOME=str(source), CCACHE_DIR=str(work / "ccache"))
    for isa in ("native", "riscv64"):
        if isa == "native" and "native" not in cases:
            continue
        if isa == "riscv64" and cases == ["native"]:
            continue
        compile_target(source / "apps/onscripter", ["ISA="+isa, "VME=1", "app"],
                       env, work / (isa + ".log"))
    if "native" in cases:
        compile_target(source / "libs/libos", ["ISA=native"], env, work / "native.log")
    return source


def prepare_disk(run, rv):
    # Keep original bytes and offsets for the baseline. A rebuilt ELF can change length.
    disk = run / "build/ramdisk.img"
    disk.parent.mkdir()
    table = (NAVY / "build/ramdisk.h").read_text()
    rows = re.findall(r'\{"([^"]+)", (\d+), (\d+)\},', table)
    names = {row[0] for row in rows}
    require({"/"+f for f in MEDIA} | {"/bin/onscripter", "/bin/nterm"} <= names, "missing files")
    header = []
    with DISK.open("rb") as src, disk.open("wb") as dst:
        for name, length, offset in rows:
            require(src.tell() == int(offset), "input ramdisk index mismatch")
            data = src.read(int(length))
            require(len(data) == int(length), "truncated disk")
            if name[1:] in MEDIA or name in ("/bin/onscripter", "/bin/nterm"):
                require(data == (NAVY / "fsimg" / name[1:]).read_bytes(), "fsimg differs: "+name)
            if name == "/bin/onscripter":
                data = rv.read_bytes()
            header.append('{"%s", %d, %d},\n' % (name, len(data), dst.tell()))
            dst.write(data)
        dst.write(bytes(-dst.tell() % 512))
    return disk, "".join(header)


def boot_image(run, mode, table):
    am, ns = run / "abstract-machine", run / "nanos-lite"
    shutil.copytree(ROOT / "abstract-machine", am, ignore=SKIP)
    for source in ("src", "include", "resources"):
        shutil.copytree(NANOS / source, ns / source, ignore=SKIP)
    shutil.copy2(NANOS / "Makefile", ns)
    (ns / "build").mkdir()
    (ns / "build/ramdisk.img").symlink_to(run / "build/ramdisk.img")
    (ns / "src/files.h").write_text(table)
    if mode == "direct":
        proc = ns / "src/proc.c"
        text = proc.read_text()
        require('"/bin/pal", "--skip"' in text, "unexpected foreground configuration")
        proc.write_text(text.replace('"/bin/pal", "--skip"', '"/bin/onscripter", "-r", "/"')
                        .replace('"/bin/pal"', '"/bin/onscripter"'))
    for inc in ("libc/include", "libos/src/syscall.h"):
        path = run / "libs" / inc
        path.parent.mkdir(exist_ok=True, parents=True)
        path.symlink_to(NAVY / "libs" / inc)
    env = dict(os.environ, NAVY_HOME=str(run), AM_HOME=str(am), CCACHE_DIR=str(run / "ccache"))
    compile_target(ns, ["ARCH=riscv64-nemu", "image"], env, run / "build.log")
    return ns / "build/nanos-lite-riscv64-nemu.bin"


def readlog(log):
    return log.read_text(errors="replace")


def exercise(work, apps, mode, fresh, timeout):
    run = work / mode
    run.mkdir(mode=0o700)
    ctl, log = run / "control", run / "test.log"
    ctl.touch()
    env = dict(os.environ, NAVY_HOME=str(run), HOME=str(run), XDG_RUNTIME_DIR=str(run),
               SDL_RENDER_DRIVER="software", SDL_AUDIODRIVER="dummy", LD_PRELOAD=str(work / "observe.so"))
    for name in ("NWM_APP", "DISPLAY", "WAYLAND_DISPLAY", "SDL_VIDEODRIVER", "LD_AUDIT"):
        env.pop(name, None)
    app = apps / "apps/onscripter/build"
    meta = {"mode": mode, "rebuilt": fresh}
    if mode == "native":
        env.update(SDL_VIDEODRIVER="offscreen", LIBGL_ALWAYS_SOFTWARE="1")
        runtime = apps / "libs/libos/build/native.so"
        env["LD_PRELOAD"] += ":" + str(runtime)
        assets = run / "fsimg"
        assets.mkdir()
        for path in MEDIA:
            shutil.copy2(NAVY / "fsimg" / path, assets)
        args = [app / "onscripter-native", "-r", assets]
        meta.update(elf=sha(args[0]), runtime=sha(runtime))
    else:
        env["SDL_VIDEODRIVER"] = "dummy"
        rv = app / "onscripter-riscv64"
        disk, table = prepare_disk(run, rv)
        if not fresh:
            require(sha(disk) == sha(DISK), "original disk image changed")
        kernel = boot_image(run, mode, table) if mode == "direct" or fresh else OLD_KERNEL
        args = ["stdbuf", "-oL", "-eL", EMULATOR, "-b", kernel]
        elf, term = entry(rv), entry(NAVY / "fsimg/bin/nterm")
        meta.update(elf=sha(rv), disk=sha(disk), kernel=sha(kernel), nemu=sha(EMULATOR),
                    ons_entry=elf.split()[-1], terminal_entry=term.split()[-1])

    (run / "inputs.json").write_text(json.dumps(meta, indent=2)+"\n")

    def send(keys):
        with ctl.open("a") as fp:
            fp.write(keys)

    def until(fragment, start=0):
        while time.monotonic() < deadline:
            data = readlog(log)
            if "OBS rejected=7 base=2" in data:
                raise RuntimeError(f"{mode}: ONS_BREAK_EVENT rejected, see {log}")
            if fragment in data[start:]:
                return data.index(fragment, start) + len(fragment)
            if task.poll() is not None:
                break
            time.sleep(0.1)
        raise RuntimeError(f"{mode}: missing {fragment!r}, see {log}")

    print("start", mode, flush=True)
    with log.open("wb") as fp:
        task = sp.Popen(args, cwd=run, env=env, stdout=fp, stderr=sp.STDOUT)
        deadline = time.monotonic() + timeout
        try:
            index = 0
            if mode == "nterm":
                index = until("Finish initialization")
                send("*")
                index = until("code=59 state=1", index)
                index = until(PROMPT, index)
                send("/bin/onscripter -r /!")
                index = until("code=40 state=1", index)
            if mode != "native":
                index = until(elf, index)
                index = until("ONScripter-Jh version", index)
                until("title2.png", index)
            index = until(TITLE, index)
            time.sleep(0.6)
            send("^q~")
            index = until("code=225 state=1", index)
            index = until("code=20 state=1", index)
            if mode != "native":
                index = until(term, index)
                for marker in NTERM:
                    until(marker, index)
                send(">")
            task.wait(timeout=15)
            require(task.returncode == 0, f"{mode}: unexpected rc {task.returncode}")
        finally:
            if task.poll() is None:
                task.kill()
                task.wait()
    data = readlog(log)
    for required in ("ONScripter-Jh version", "Display: 800 x 600", "S_TT_WAR00.png",
                     "BGM04.OGG", "title.png", "title2.png", TITLE):
        require(required in data, f"{mode}: missing {required}")
    for invalid in ("Assertion", "panic", "ABORT", "BAD TRAP", "invalid surface", "rc=-1"):
        require(invalid not in data, f"{mode}: found {invalid}")
    if mode != "native":
        require(data.count(elf) == 1 and data.count(term) == 2, f"{mode}: unexpected exec count")
        require("ONSTEST quit" in data and "total guest instructions" in data, "missing NEMU exit")
        meta["disk_after"] = sha(disk)
    meta.update(status="PASS", rc=task.returncode, title=TITLE, log=sha(log))
    print(mode, meta["status"], flush=True)
    return meta


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--rebuild", action="store_true", help="rebuild both applications and nanos kernels")
    ap.add_argument("--timeout", type=int, default=600, help="wall limit in seconds per case")
    ap.add_argument("--cases", nargs="+", choices=["native", "direct", "nterm"],
                    default=["native", "direct", "nterm"])
    ap.add_argument("--event-probe", choices=["trace", "allow"],
                    help="temporary source experiment only (requires --rebuild)")
    args = ap.parse_args()
    if args.event_probe and not args.rebuild:
        ap.error("--event-probe requires --rebuild")
    if len(set(args.cases)) != len(args.cases) or args.timeout <= 0:
        ap.error("expected distinct cases and a positive timeout")
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    work = Path(tempfile.mkdtemp(prefix="ons-check-")).resolve()
    print("logs:", work, flush=True)
    sp.run(["gcc", "-O2", "-fPIC", "-shared", "-Werror", "-Wall", HERE/"observe.c",
            "-o", work/"observe.so", "-ldl", "-lSDL2"], check=True)
    before = {p: sha(NAVY/"fsimg"/p) for p in MEDIA}
    before["disk"] = sha(DISK)
    apps = rebuild(work, args.event_probe, args.cases) if args.rebuild else NAVY
    with ThreadPoolExecutor(max_workers=3) as pool:
        runs = [pool.submit(exercise, work, apps, mode, args.rebuild, args.timeout)
                for mode in args.cases]
        results = []
        for name, job in zip(args.cases, runs):
            try:
                results.append(job.result())
            except Exception as error:
                print(name, "FAIL", error, flush=True)
                record = work / name / "inputs.json"
                item = json.loads(record.read_text()) if record.exists() else {"mode": name}
                item.update(status="FAIL", failure=str(error))
                results.append(item)
    require(before["disk"] == sha(DISK) and all(before[p] == sha(NAVY/"fsimg"/p) for p in MEDIA),
            "live assets changed")
    (work/"result.json").write_text(json.dumps({"inputs": before, "probe": args.event_probe, "results": results}, indent=2)+"\n")
    if any(item["status"] != "PASS" for item in results):
        raise SystemExit(1)
    print("PASS", work/"result.json")


if __name__ == "__main__":
    main()
