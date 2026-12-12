#!/usr/bin/env python3
"""Verify miniSDL's event range, history and optional RV64 nterm integration."""
import argparse
import os
from pathlib import Path
import re
import resource
import shutil
import subprocess as sp
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parents[1] / "system_regression_20261212/ons"))
import check_ons as ons

SDL = ons.NAVY / "libs/libminiSDL"
EVENT = SDL / "src/event.c"
CASE = HERE / "check_events.c"
PASS = "PASS miniSDL 256 types, 2x256 symbols, Push/Add, masks, wrap"
CC = ["gcc", "-std=gnu11", "-g", "-O1", "-no-pie", "-ffunction-sections", "-Wl,--gc-sections",
      "-I", SDL / "include", "-I", ons.NAVY / "libs/libndl/include"]
SAN = ["-fsanitize=address,undefined", "-fno-sanitize-recover=all"]
PROBE = """
#include <SDL.h>
void CallbackHelper(void) {}
int NDL_PollEvent(char *buf, int len) { return 0; }
int main(void) {
  int types[] = {2,3,7,8,9,10,31,32,255};
  for (int i = 0; i < 9; ++i) {
    SDL_Event e = {.type = types[i]}, out;
    int r = SDL_PushEvent(&e);
    if (r != SDL_PollEvent(&out) || (r && out.type != types[i])) return 1;
    printf("%d", r);
  }
  puts("");
}
"""


def host(work):
    # No invalid shifts or bad key indices in this comparison, even on pre-F0092.
    (work / "probe.c").write_text(PROBE)
    print("Accepted by Push/Poll for type 2,3,7,8,9,10,31,32,255")
    revisions = [("9251511", "111111111"), ("7eb176d", "100000000"),
                 ("65edf6c", "100000000"), ("current", "111110000")]
    for label, expected in revisions:
        source = EVENT
        if label != "current":
            source = work / (label + ".c")
            path = str(EVENT.relative_to(ons.ROOT))
            source.write_bytes(sp.check_output(["git", "show", label + ":" + path], cwd=ons.ROOT))
        sp.run([*CC, work / "probe.c", source, "-o", work / "probe"], check=True)
        got = sp.check_output([work / "probe"], text=True, timeout=5).strip()
        print(label, got, ons.sha(source))
        ons.require(got == expected, f"{label}: expected {expected}, got {got}")

    env = dict(os.environ, ASAN_OPTIONS="detect_leaks=0")
    sp.run([*CC, *SAN, CASE, EVENT, SDL / "src/timer.c", SDL / "src/audio.c",
            "-o", work / "events"], check=True)
    print(sp.check_output([work / "events"], text=True, env=env, timeout=10), end="")

    # Optional local F0092 fixtures. Only update the stale negative case in a copy.
    old = HERE.parents[1] / "code_correctness_review/crp-f0092/local"
    if (old / "api-cases.h").exists() and (old / "host.c").exists():
        original = (old / "api-cases.h").read_text()
        ons.require(original.count("{3,31,32,255}") == 1, "F0092 fixture changed")
        (work / "api-cases.h").write_text(original.replace("{3,31,32,255}", "{10,31,32,255}"))
        shutil.copy2(old / "host.c", work)
        sp.run([*CC, *SAN, work / "host.c", EVENT, "-o", work / "f92"], check=True)
        print(sp.check_output([work / "f92"], text=True, env=env, timeout=10), end="")
    else:
        print("SKIP optional F0092 local fixtures")


def guest(work):
    # Build fresh binaries, append privately to a full disk, and change the nterm index.
    navy = work / "navy-apps"
    for sub in ("apps/nterm", "scripts", "libs"):
        shutil.copytree(ons.NAVY / sub, navy / sub, ignore=ons.SKIP)
    shutil.copy2(ons.NAVY / "Makefile", navy)
    ons.require((navy / "libs/libc/Makefile").is_file(), "missing Navy libc")
    app = navy / "tests/events"
    app.mkdir(parents=True)
    shutil.copy2(CASE, app)
    (app / "Makefile").write_text("NAME = events\nSRCS = check_events.c\n"
                                  "LIBS = libminiSDL libndl\ninclude $(NAVY_HOME)/Makefile\n")
    env = dict(os.environ, NAVY_HOME=str(navy), CCACHE_DIR=str(work / "ccache"))
    for p in (navy / "apps/nterm", app):
        ons.compile_target(p, ["ISA=riscv64", "VME=1", "app"], env, work / "navy.log")
    term, events = navy / "apps/nterm/build/nterm-riscv64", app / "build/events-riscv64"
    header = (ons.NAVY / "build/ramdisk.h").read_text()
    ons.require('"/bin/events"' not in header, "unexpected existing test")
    (work / "build").mkdir()
    disk = work / "build/ramdisk.img"
    shutil.copy2(ons.DISK, disk)
    with disk.open("ab") as f:
        header, count = re.subn(r'\{"/bin/nterm", \d+, \d+\},',
                                '{"%s", %d, %d},' % ("/bin/nterm", term.stat().st_size, f.tell()), header)
        ons.require(count == 1, "unexpected nterm index")
        f.write(term.read_bytes())
        header += '\n{"/bin/events", %d, %d},\n' % (events.stat().st_size, f.tell())
        f.write(events.read_bytes())
        f.write(bytes(-f.tell() % 512))
    kernel = ons.boot_image(work, "nterm", header)
    for p in (term, events, kernel, disk, ons.EMULATOR):
        print(p.name, ons.sha(p))
    sp.run(["gcc", "-O2", "-fPIC", "-shared", "-Werror", "-Wall", ons.HERE / "observe.c",
            "-o", work / "observe.so", "-ldl", "-lSDL2"], check=True)
    env.update(NAVY_HOME=str(work), HOME=str(work), XDG_RUNTIME_DIR=str(work), SDL_VIDEODRIVER="dummy",
               SDL_AUDIODRIVER="dummy", SDL_RENDER_DRIVER="software", LD_PRELOAD=str(work / "observe.so"))
    for var in ("DISPLAY", "WAYLAND_DISPLAY", "NWM_APP", "LD_AUDIT"):
        env.pop(var, None)

    ctl, log = work / "control", work / "guest.log"
    ctl.touch()
    args = ["stdbuf", "-oL", "-eL", ons.EMULATOR, "-b", kernel]
    with log.open("wb") as fp:
        task = sp.Popen(args, cwd=work, env=env, stdout=fp, stderr=sp.STDOUT)
        try:
            deadline, end = time.monotonic() + 120, 0
            for target, send in [("Finish initialization", "*"), ("code=59 state=1", ""),
                                 (ons.PROMPT, "events!"), ("code=40 state=1", ""),
                                 (ons.entry(events), ""), (PASS, ""), (ons.entry(term), ""),
                                 (ons.PROMPT, ">")]:
                while True:
                    data = ons.readlog(log)
                    ons.require("assertion" not in data.lower(), "guest assertion")
                    if target in data[end:]:
                        end = data.index(target, end) + len(target)
                        break
                    ons.require(task.poll() is None and time.monotonic() < deadline, "missing " + target)
                    time.sleep(0.1)
                with ctl.open("a") as control:
                    control.write(send)
            ons.require(task.wait(timeout=15) == 0, "NEMU exit")
        finally:
            if task.poll() is None:
                task.kill()
                task.wait()
    data = ons.readlog(log)
    ons.require(data.count(ons.entry(term)) == 2 and data.count(ons.entry(events)) == 1, "exec count")
    ons.require("ONSTEST quit" in data and "total guest instructions" in data, "incomplete exit")
    for invalid in ("Assertion", "panic", "ABORT", "BAD TRAP", "rc=-1"):
        ons.require(invalid not in data, "unexpected " + invalid)
    print("PASS F2 -> rebuilt nterm -> RV64 events -> rebuilt nterm", ons.sha(log))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--guest", action="store_true", help="also boot in RV64 NEMU with rebuilt nterm")
    args = parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    directory = Path(tempfile.mkdtemp(prefix="mini-events-")).resolve()
    print("logs:", directory, flush=True)
    host(directory)
    if args.guest:
        guest(directory)
