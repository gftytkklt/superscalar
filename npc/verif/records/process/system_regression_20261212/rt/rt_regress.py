"""Build isolated RT images and verify simulator runs without course run targets."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import tempfile
import time

HERE = Path(__file__).resolve().parent
# Offline capture checkers can also import this module after shallow extraction.
ROOT = (HERE / "../../../../../..").resolve()
NPC = ROOT / "npc/build/ysyxSoCFull"
REF = ROOT / "nemu/build/riscv64-nemu-interpreter-so"
NEMU = ROOT / "nemu/build/riscv64-nemu-interpreter"
CASES = ("psram", "sdram", "clock", "apps", "sync", "nv")
ERR = re.compile(r"ABORT|BAD TRAP|does not match|[Aa]ssertion.*fail|finish requested|"
                 r"Unhandled event|PERF-CHECK FAIL|AM app .*: (?:thread|no memory)|"
                 r"RT SYNC FAIL|F47 FAIL|command not found|%Error")
MONITOR = re.compile(r"(?:PERF\[snap @ [^\n]*|EQ t1'-t0=[^\n]*|"
                     r"(?:DCR|DCW|BASE [RW]): (?:addr=0x|truncated)[^\n]*)\n")
CMDS = ('help', 'date', 'version', 'free', 'ps', 'pwd', 'ls',
        'memtrace', 'memcheck', 'utest_list', 'am_hello')
BENCH = ('qsort', 'queen', 'bf', 'fib', 'sieve', '15pz', 'dinic', 'lzip', 'ssort', 'md5')


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def need(ok, message):
    if not ok:
        raise ValueError(message)


def serial_view(text):
    clean = re.sub(r"\x1b\[[0-9;]*m", "", text.replace('\r', ''))
    clean = MONITOR.sub("", clean)
    i = clean.find("am-apps.data.size")
    return clean[i:] if i >= 0 else ""


def ordered(text, markers):
    pos = 0
    for marker in markers:
        found = text.find(marker, pos)
        need(found >= 0, f"missing/out of sequence: {marker}")
        pos = found + len(marker)
    return pos


def check(kind, raw):
    clean = re.sub(r"\x1b\[[0-9;]*m", "", raw)
    need("reach SIM_END" not in clean, "stopped at simulator limit")
    err = ERR.search(clean)
    if err:
        raise ValueError(err.group())
    if kind not in ('clock', 'apps'):
        need(clean.count("difftest: ON") == 1 and "difftest init end" in clean, "DIFF must run")
        need(re.findall(r"init difftest at port (.*)", clean) == ['0'], "unexpected init port")
    s = serial_view(raw)
    need(re.search(r"am-apps.data.size = [1-9]\d*, am-apps.bss.size = [1-9]\d*", s), "empty app sections")
    pre = ["Thread Operating System", "Hello RISC-V!"]
    ordered(s, pre)
    if kind in ("psram", "sdram"):
        bounds = (0x80000000, 0x80400000) if kind == 'psram' else (0xa0000000, 0xa8000000)
        heap = re.search(r"heap: \[0x(\w+) - 0x(\w+)\]", s)
        need(heap and bounds[0] <= int(heap[1], 16) < int(heap[2], 16) <= bounds[1], "heap range")
        for app in ('hello', 'microbench', 'snake', 'typing_game'):
            need(re.search('am_' + app + r'\s+- AM ', s), "msh registration: " + app)
        need(re.search(r'tshell\s+20\s+running', s) and re.search(r'tidle0\s+31\s+ready', s),
             "no runnable shell or idle thread")
        ordered(s, pre+["msh />"+c for c in CMDS]+["Hello, AbstractMachine!", "mainargs = ''.", "msh />"])
        # A non-terminating BSP is checked up to the command following am_hello.
        return s[:s.index("msh />", s.index("mainargs = ''."))+6]
    if kind in ('apps', 'clock'):
        need(clean.count('HIT GOOD TRAP') == 1 and 'nemu: HIT GOOD TRAP' in clean,
             "no unique NEMU GOOD trap")
    if kind == "clock":
        ordered(s, ["F47 CLOCK", "F47 TIMEOUT", "F47 SOFT callback=1", "F47 PREEMPT", "F47 RT GUEST PASS"])
        m = re.search(r'F47 CLOCK ticks=(\d+) elapsed_us=(\d+)', s)
        need(m and 90 <= int(m[1]) <= 110 and int(m[2]) >= 1000000, "RT clock")
        m = re.search(r'F47 TIMEOUT ticks=(\d+) result=(-?\d+)', s)
        need(m and 5 <= int(m[1]) <= 10 and int(m[2]) == -2, "timeout")
        m = re.search(r'F47 SOFT callback=1 elapsed_us=(\d+)', s)
        need(m and 0 < int(m[1]) < 500000, "soft timer")
        m = re.search(r'F47 PREEMPT peer=(\d+) own=(\d+) isr_switches=(\d+)', s)
        need(m and min(int(m[1]), int(m[2])) > 0 and int(m[3]) >= 3, "context switch")
    elif kind in ('sync', 'apps'):
        before, after = ('startup', 'resume') if kind == 'sync' else ('before', 'after')
        ordered(s, [f"mainargs = '{before}'.", "msh />am_microbench test", "MicroBench PASS",
                    f"mainargs = '{after}'."])
        need(re.findall(r'^\[(\w+)\].* Passed\.', s, re.M) == list(BENCH), "microbench incomplete")
        if kind == 'apps':
            ordered(s, ["MicroBench PASS", "msh />am_typing_game", "Type 'ESC' to exit",
                        "Hit: ", "msh />am_snake", "GAME OVER", "Press Q to Exit",
                        "mainargs = 'after'.", "msh />done", "RT APPS"])
            m = re.search(r'RT APPS typing.frames=(\d+) pixels=(\d+) A=1 ESC=1 '
                          r'snake.frames=(\d+) pixels=(\d+) Q=(\d+)', s)
            need(m and int(m[1]) >= 4 and int(m[3]) >= 3 and int(m[5]) > 0 and
                 min(int(m[2]), int(m[4])) > 1000, "keyboard/frame count")
            scores = re.findall(r'Hit: (\d+); Miss: \d+; Wrong: (\d+)', s)
            need(scores and sum(map(int, scores[-1])) > 0, "typing game did not process a letter")
        else:
            ordered(s, ["mainargs = 'resume'.", "msh />rtproof", "RT SYNC PASS count=8"])
            need(clean.count('HIT GOOD TRAP') == 2 and 'nemu: HIT GOOD TRAP' in clean and
                 re.search(r'^\d+: HIT GOOD TRAP', clean, re.M), "missing REF or DUT GOOD trap")
            checks = sorted(re.findall(r"^PERF-CHECK OK (\w+)", clean, re.M))
            need(checks == ["cat_sum", "fetch", "pipeline"], "performance checks")
            both = re.findall(r'HIT GOOD TRAP at pc = (0x[\da-fA-F]+)', clean)
            need(len(both) == 2 and int(both[0], 16) == int(both[1], 16), "DUT/REF terminal PC")
    return s


def build(kind, base, with_sdl=False):
    target = 'nemu' if kind in ('clock', 'apps') else 'npc'
    arch = 'riscv64-' + target
    for name in ["abstract-machine", "rt", "am-kernels/kernels/hello", "am-kernels/kernels/snake",
                 "am-kernels/kernels/typing-game", "am-kernels/benchmarks/microbench"]:
        shutil.copytree(ROOT/name, base/name, symlinks=True,
                        ignore=shutil.ignore_patterns(".git", "build", "__pycache__"))
    (base/'npc').mkdir()
    shutil.copy2(ROOT/'npc/.npc_config', base/'npc/.npc_config')
    bsp = base/'rt/bsp/abstract-machine'
    listing = bsp/'files.mk'
    listing.write_text(re.sub(r"/[^\s]*/rt/", str(base/'rt')+'/', listing.read_text()))
    env = dict(os.environ, AM_HOME=str(base/'abstract-machine'), NEMU_HOME=str(base/'nemu'),
               NPC_HOME=str(base/'npc'), CCACHE_DISABLE='1')
    if target == 'npc':
        lds, startup = (('linker-sdram-rt.ld', 'start_sram.S') if kind == 'sdram' else
                        ('linker-psram-ssbl.ld', 'start_fsbl.S'))
        env.update(LDS=str(base/'abstract-machine/scripts'/lds), BOOT_S='riscv/npc/'+startup)
    make = ["make", "ARCH="+arch, "git_commit=", "WITH_SDL="+('y' if (kind == 'nv' or with_sdl) else '0')]
    with (base/'build.log').open('xb') as log:
        def run(*args):
            subprocess.run(make+list(args), cwd=bsp, env=env, stdout=log, stderr=subprocess.STDOUT,
                           check=True, timeout=180)
        inputs = {'apps': 'ps\nam_hello before\nam_microbench test\ngame1\nam_typing_game\n'
                  'game2\nam_snake\nam_hello after\nps\ndone\n',
                  'sync': 'am_hello startup\nam_microbench test\nam_hello resume\nrtproof\n',
                  'nv': 'am_hello rtc\nam_snake\n'}
        run("update")
        if kind in inputs:
            uart = bsp/'src/uart.c'
            src = uart.read_text()
            original = next(x for x in src.splitlines() if 'static const char *p =' in x)
            uart.write_text(src.replace(original, '  static const char *p = ' +
                            json.dumps(inputs[kind])+';'))
        if target == 'nemu':
            # Test-only linker augmentation mirroring the CRP-F0047 guest.
            ld = base/'rt-extra-test.ld'
            ld.write_text((bsp/'extra.ld').read_text().replace('.data.extra : {', '''.data.extra : {
    . = ALIGN(8);
    __am_apps_data_start = .;
    *(__am_apps.data*) *(__am_apps.sdata*)
    __am_apps_data_end = .;
    . = ALIGN(8);
    __am_apps_bss_start = .;
    *(__am_apps.bss*) *(__am_apps.sbss*) *(__am_apps.scommon*)
    __am_apps_bss_end = .;
    . = ALIGN(8);'''))
            env['LDFLAGS'] = '-T ' + str(ld)
            if kind == 'apps':
                env['LDFLAGS'] += ' --wrap=ioe_read --wrap=ioe_write'
        fixture = {'apps': 'rt_apps.c', 'clock': 'clock_guest.c', 'sync': 'rt_sync.c'}.get(kind)
        if fixture:
            shutil.copyfile(HERE/fixture, bsp/'src'/fixture)
        run('-j4', 'image')
    elf = bsp/'build'/('rtthread-'+arch+'.elf')
    sections = subprocess.check_output(['riscv64-linux-gnu-readelf', '-Wl', elf], text=True)
    (base/'readelf.log').write_text(sections)
    if target == 'npc':
        start = 'a' if kind == 'sdram' else '8'
        need(re.search(r'LOAD\s+0x\w+\s+0x0*' + start + '0000000\\s', sections), "wrong load segment")
    return elf.with_suffix('.bin')


def run(kind, binary, image, log, timeout):
    native = kind in ('clock', 'apps')
    args = ([binary, '-b', image] if native else [binary, image, REF])
    env = dict(os.environ, SDL_AUDIODRIVER='dummy', SDL_VIDEODRIVER='dummy',
               SIM_END='500000000', WAVE_ON='0')
    for key in ('CACHESIM_TRACE', 'PERF_CTR_TRACE', 'RETIRE_TRACE'):
        env.pop(key, None)
    start = time.monotonic()
    stop = 'natural'
    resident = kind in ('psram', 'sdram')
    with log.open('xb') as out:
        p = subprocess.Popen(args, cwd=log.parent, env=env, stdout=out, stderr=subprocess.STDOUT)
        try:
            if resident:
                with log.open('r', errors='replace') as stream:
                    buf = ''
                    while p.poll() is None:
                        if time.monotonic() - start > timeout:
                            raise TimeoutError(log)
                        fresh = stream.read()
                        if not fresh:
                            time.sleep(.3)
                            continue
                        # A single read may contain more than 64 KiB of SDRAM probes.
                        buf = buf[-65536:] + fresh
                        if ERR.search(buf):
                            raise ValueError('runtime error: '+str(log))
                        snaps = re.findall(r'PERF\[snap [^\n]*?: cycles=(\d+).*? retire=(\d+)', buf)
                        if len(snaps) >= 3 and snaps[-1][1] == snaps[-3][1]:
                            raise ValueError(f'no WB progress in last three snapshots: {snaps[-3:]}')
                        # Memory probes can split the prompt and even a command name.
                        tail = MONITOR.sub("", buf.replace('\r', ''))
                        if "msh />" in tail or "mainargs" in tail:
                            raw = log.read_bytes().decode(errors='replace')
                            if not re.search(r"mainargs = ''\.\s*msh />", serial_view(raw)):
                                time.sleep(.3)
                                continue
                            check(kind, raw)
                            stop = 'after-am_hello-prompt'
                            p.terminate()
                            break
                        time.sleep(.3)
                rc = p.wait(timeout=10)
                need(stop != 'natural' and rc == -signal.SIGTERM, f'unexpected stop {stop}, rc={rc}')
            else:
                rc = p.wait(timeout=timeout)
                need(rc == 0, f'guest exit {rc}')
        finally:
            if p.poll() is None:
                p.kill()
                p.wait()
    serial = check(kind, log.read_bytes().decode(errors='replace'))
    log.with_suffix('.serial').write_text(serial)
    return {'binary': str(binary), 'sha256': digest(binary), 'rc': rc, 'stop': stop,
            'seconds': round(time.monotonic()-start, 2),
            'serial_sha256': digest(log.with_suffix('.serial'))}


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument('kind', choices=CASES)
    cli.add_argument('--output', type=Path)
    cli.add_argument('--build-only', action='store_true')
    cli.add_argument('--with-sdl', action='store_true',
                     help='Use the board UART divisor when building a PSRAM/SDRAM image')
    cli.add_argument('--npc', type=Path, default=NPC)
    cli.add_argument('--old', type=Path, help='compare earlier NPC on same unmodified RT image')
    cli.add_argument('--timeout', type=int, default=1800)
    a = cli.parse_args()
    if a.with_sdl:
        need(a.build_only and a.kind in ('psram', 'sdram'), '--with-sdl needs psram/sdram --build-only')
    if a.old:
        need(not a.build_only and a.kind in ('psram', 'sdram'), '--old supports unmodified BSP runs only')
    work = a.output.resolve() if a.output else Path(tempfile.mkdtemp(prefix='rt-check-')).resolve()
    if a.output:
        work.mkdir(parents=True)
    print('workspace', work, flush=True)
    image = build(a.kind, work, with_sdl=a.with_sdl)
    results = {'case': a.kind, 'image': str(image), 'sha256': digest(image)}
    if a.kind == 'nv' or a.build_only:
        print(json.dumps(results))
        return
    native = a.kind in ('apps', 'clock')
    if not native:
        results['REF'] = digest(REF)
    results['current'] = run(a.kind, NEMU if native else a.npc.resolve(),
                             image, work/'new.log', a.timeout)
    if a.old:
        results['old'] = run(a.kind, a.old.resolve(), image, work/'old.log', a.timeout)
        need(results['current']['serial_sha256'] == results['old']['serial_sha256'], 'UART changed')
    s = json.dumps(results, indent=2)
    print(s)
    (work/'result.json').write_text(s+'\n')


if __name__ == '__main__':
    main()
