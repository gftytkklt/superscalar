#!/usr/bin/env python3
"""Run a DIFF=1 SoC and its matching REF in a temporary directory."""
import argparse
import hashlib
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[6]
NPC = ROOT / 'npc'
IMAGES = ROOT / 'am-kernels/tests/cpu-tests/build'


def rebuild_counts(work, makefile):
    """Count top-level Verilator invocations without touching build artifacts."""
    work.mkdir()
    shutil.copy2(makefile, work / 'Makefile')
    shutil.copytree(NPC / 'csrc', work / 'csrc')
    (work / 'verif').symlink_to(NPC / 'verif')
    for folder in ('vsrc', 'ysyxSoC/perip', 'ysyxSoC/generated'):
        (work / folder).mkdir(parents=True)
    stub = work / 'count.sh'
    stub.write_text('#!/bin/sh\nset -eu\nwhile [ "$1" != -o ]; do shift; done\n'
                    'touch "$2"\necho built >> count\n')
    stub.chmod(0o700)
    counts = []
    for flag, touch in [(0, ''), (0, ''), (0, 'csrc/include/memory.h'),
                        (1, ''), (1, ''), (1, 'Makefile')]:
        if touch:
            (work / touch).touch()
        subprocess.run(['make', '-s', 'default', 'git_commit=', 'WITH_SDL=0',
                        f'VERILATOR={stub}', f'DEBUG_AXIDLY={flag}'], cwd=work,
                       env={'PATH': os.environ['PATH']}, check=True, timeout=15)
        counts.append(len((work / 'count').read_text().splitlines()))
    return counts


def check(work, npc, ref):
    def run(case, args, rc, required, until=1000000):
        env = dict(os.environ, SIM_END=str(until), WAVE_ON='0', LC_ALL='C')
        for name in ['RETIRE_TRACE', 'CACHESIM_TRACE', 'PERF_CTR_TRACE']:
            env.pop(name, None)
        proc = subprocess.run([npc, *args], cwd=work, env=env, timeout=20,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        text = re.sub(r'\x1b\[[0-9;]*m', '', proc.stdout.decode(errors='replace'))
        if (proc.returncode != rc or required not in text
                or 'DIFF ABORT' in text or 'PERF-CHECK FAIL' in text
                or (rc > 1 and 'HIT ' in text)):
            raise RuntimeError(f'{case}: rc={proc.returncode}\n{text}')
        print(f'{case} rc={proc.returncode} {required}')
        return text

    # Read both boundary words from MROM, return their OR in a0, then ebreak.
    mrom = work / 'mrom.bin'
    mrom.write_bytes(struct.pack('<6I', 0x200002b7, 0x0002a503, 0x20001337,
                                 0xffc32583, 0x00b56533, 0x00100073))
    dummy = IMAGES / 'dummy-riscv64-npc.bin'
    wrong = IMAGES / 'wrong-riscv64-npc.bin'
    for image, rc, trap in [(dummy, 0, 'GOOD'), (wrong, 1, 'BAD'), (mrom, 0, 'GOOD')]:
        text = run(image.name, [image, ref], rc, f'HIT {trap} TRAP')
        pcs = re.findall(r'(?:^\d+: |nemu: )HIT (\w+) TRAP at pc = (0x[0-9a-f]+)', text, re.M)
        if (len(pcs) != 2 or any(t != trap for t, _ in pcs)
                or not re.search(r'^\d+: HIT ', text, re.M) or 'nemu: HIT ' not in text
                or int(pcs[0][1], 16) != int(pcs[1][1], 16)
                or (image == mrom and int(pcs[0][1], 16) != 0x30000014)
                or re.findall('^difftest: (.*)$', text, re.M) != ['ON']
                or re.findall('^init difftest at port (.*)$', text, re.M) != ['0']):
            raise RuntimeError(text)
        print(f'  PC={pcs[0][1]} port=0 DIFF=ON')

    (work / 'empty').touch()
    with (work / 'oversize').open('wb') as f:
        f.truncate(16 * 1024**2 + 1)
    run('missing arguments', [], 2, 'usage:')
    run('missing REF argument', [dummy], 2, 'usage:')
    run('empty path', ['', ref], 2, 'no program provided')
    run('absent image', ['absent', ref], 2, 'No such file')
    for name in ['empty', 'oversize']:
        run(name, [name, ref], 2, 'invalid or incomplete image')
    run('absent REF', [dummy, './absent.so'], 2, 'dlopen ./absent.so failed')
    run('missing symbol', [dummy, 'libc.so.6'], 2, 'missing REF symbol: difftest_memcpy')
    run('stop before reset release', [dummy, ref], 3, 't=2 reach SIM_END', until=2)
    (work / 'loop.bin').write_bytes(struct.pack('<I', 0x0000006f))  # jal x0,0
    run('loop', ['loop.bin', ref], 3, 't=20000 reach SIM_END', until=20000)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--npc', type=Path, default=NPC / 'build/ysyxSoCFull')
    parser.add_argument('--ref', type=Path, default=ROOT / 'nemu/build/riscv64-nemu-interpreter-so')
    args = parser.parse_args()
    binaries = (args.npc.resolve(strict=True), args.ref.resolve(strict=True))
    for path in binaries:
        print(path, hashlib.sha256(path.read_bytes()).hexdigest())
    with tempfile.TemporaryDirectory() as tmp:
        workdir = Path(tmp)
        check(workdir, *binaries)
        counts = rebuild_counts(workdir / 'make-test', NPC / 'Makefile')
        print('build counts', counts)
        if counts != [1, 1, 2, 3, 3, 4]:
            raise RuntimeError('wrong build dependencies')
    print('Host checks PASS')
