"""Run a finite NEMU guest or NPC image and validate its application-level markers."""
import argparse
import struct
from pathlib import Path
import re
import shutil
import subprocess

from fixture import BIN, OLD, REF, NEMU, DISK, GUEST, sha, env


def inspect_audio(path):
    # The file also contains the earlier PAL session. Inspect the last
    # 4096 interleaved S16 values only, after the terminal's audiotest.
    data = path.read_bytes()
    assert len(data) >= 8192 and len(data)%2==0
    samples = struct.unpack('<4096h',data[-8192:])
    nonzero = sum(x!=0 for x in samples)
    edges = sum(x<=0<y for x,y in zip(samples,samples[1:]))
    assert nonzero > 3900 and min(samples)<-2800 and max(samples)>2800
    assert 18 <= edges <= 23
    return dict(bytes=len(data),sha256=sha(path),s16_tail=len(samples),nonzero=nonzero,
                min=min(samples),max=max(samples),upcrossings=edges)


def inspect_native(text, rc, diagnostic=False):
    assert rc == 0 and '(nemu) si 300000000' in text and '(nemu) q' in text
    assert 'Initializing processes...' in text and 'Finish initialization' in text
    assert 'disk: blksz=512 blkcnt=291067' in text
    assert not re.search(r'HIT (?:BAD|GOOD) TRAP|ABORT|Assertion.*failed|[Pp]anic|invalid opcode', text)
    entries = re.findall(r'Jump to entry = (0x[\da-f]+)', text)
    assert entries == ['0x40047a7c', '0x40011994', '0x4000b66c', '0x40005574'], entries
    hello = list(map(int, re.findall(r'Hello World from Navy-apps for the (\d+)th time!', text)))
    assert len(hello) >= 2 and hello == list(range(2, len(hello)+2)), hello
    windows = re.findall(r'SCHED total=(\d+) fg=(\d+) hello=(\d+) switches=(\d+)', text)
    assert (len(windows) >= 2) if diagnostic else ('SCHED ' not in text)
    for i, row in enumerate(windows, 1):
        assert tuple(map(int, row)) == (i*100, i*99, i, i), row
    return dict(images=entries, hello_count=len(hello), schedule_windows=len(windows))


def inspect_npc(text, rc, infinite=False, legacy=False):
    # Snapshot diagnostics may physically split a UART line. Keep the original log.
    text = re.sub(r'\x1b\[[0-9;]*m|PERF\[snap [^\n]+\n', '', text)
    assert 'difftest: ON' in text and 'difftest init end' in text
    if not legacy:
        assert re.findall('init difftest at port (.*)', text) == ['0']
    assert not re.search(r'HIT BAD|DIFF ABORT|Assertion.*failed|[Pp]anic|finish requested by RTL', text)
    assert 'Finish initialization' in text and 'using embedded ramdisk: 512 bytes' in text
    observations = re.findall(r"with arg '(0x[\da-f]+)' for the (\d+)th time!", text)
    assert len(observations) >= 8
    for i, (arg, index) in enumerate(observations):
        assert arg == ('0xabcdef01' if i % 2 else '0xdeadbeef') and int(index) == i//2+1
    if infinite:
        assert rc == 3 and 't=100000000 reach SIM_END' in text and 'HIT GOOD' not in text
        return dict(observed_slots=len(observations), stop='bounded observation, not guest exit')
    assert rc == 0 and 'reach SIM_END' not in text and len(observations) == 8
    host = re.findall(r'(?m)^\d+: HIT GOOD TRAP at pc = (0x[\da-f]+)$', text)
    ref = re.findall(r'nemu: HIT GOOD TRAP at pc = (0x[\da-f]+)', text)
    assert len(host) == len(ref) == 1
    delta = int(host[0], 16)-int(ref[0], 16)
    if legacy:
        assert delta == -4, 'baseline host PC mismatch is no longer reproduced'
    else:
        assert delta == 0 and 'PERF-CHECK FAIL' not in text
        assert sorted(re.findall(r'PERF-CHECK OK (\w+)', text)) == ['cat_sum','fetch','pipeline']
    cycles = re.findall(r'PERF\[ebreak\]: cycles=(\d+) retire=(\d+)', text)
    assert len(cycles) == 1
    return dict(slots=len(observations), host=host[0], ref=ref[0], delta=delta, legacy=legacy,
                cycles=int(cycles[0][0]), wb_events=int(cycles[0][1]))


def run():
    if not __debug__:
        raise SystemExit("requires Python without -O")
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('folder', type=Path, help='root of the isolated fixtures')
    ap.add_argument('mode', choices=['prod','diag','rebuilt','short','kcheck','kload'])
    ap.add_argument('--fast', type=Path, help='DIFF=1, PERF=0 model')
    ap.add_argument('--old', action='store_true', help='old R45 model, diagnostic only')
    opt = ap.parse_args()
    which = opt.mode
    native = which in ('prod','diag','rebuilt')
    if (native and (opt.old or opt.fast)) or (opt.old and (opt.fast or which == 'kload')):
        raise SystemExit('incompatible mode')
    wd = opt.folder.resolve()/which
    if which == 'prod':
        (wd/'navy-apps/build').mkdir(parents=True)
        shutil.copyfile(DISK, wd/'navy-apps/build/ramdisk.img')
    image = GUEST if which=='prod' else wd/'image.bin'
    runenv = env(wd)
    if native:
        cmd = [NEMU, image]
    else:
        runenv['SIM_END'] = str(100000000 if which in ['short','kload'] else 500000000)
        runenv['WAVE_ON'] = '0'
        for k in ['RETIRE_TRACE','PERF_CTR_TRACE','CACHESIM_TRACE']:
            runenv.pop(k, None)
        cmd = [OLD if opt.old else opt.fast.resolve() if opt.fast else BIN, image, REF]
    out = wd / ('run-' + sha(cmd[0])[:8] + '.log')
    print('input hashes', [sha(i) for i in cmd], flush=True)
    with out.open('xb') as log:
        rc = subprocess.run(cmd,cwd=wd,env=runenv,stdout=log,stderr=subprocess.STDOUT,
                            input=b'si 300000000\nq\n' if native else None,
                            timeout=300 if native else 2200).returncode
    text = out.read_text(errors='replace')
    if native:
        assert sha(DISK) == sha(wd/'navy-apps/build/ramdisk.img')
        print(inspect_native(text,rc,which=='diag'))
    else:
        print(inspect_npc(text,rc,which=='kload',opt.old))


if __name__ == '__main__':
    run()
