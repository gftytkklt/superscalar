#!/usr/bin/env python3
"""Check the automatic P8 runner in an isolated tree with existing images."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
BUILD = Path("npc/verif/build")
BOOT = Path("npc/verif/linux/boot/run.py")
BINARY = Path("nemu/build/riscv64-nemu-interpreter")


def check(success, message):
    if not success:
        raise RuntimeError(message)


def test(work):
    # No default P8 image paths are populated. A hardcoded fallback must fail.
    out = work / 'evidence'
    inputs = {
        'opensbi': (BUILD/'linux-boot/nemu-p8/opensbi',
                    ['platform/generic/firmware/fw_jump.bin',
                     'platform/generic/firmware/fw_jump.elf', 'platform/generic/kconfig/.config']),
        'kernel': (BUILD/'linux-kernel/nemu-p8', ['arch/riscv/boot/Image', '.config']),
        'initramfs': (BUILD/'linux-initramfs/nemu-p8', ['initramfs.cpio.gz']),
        'dtb': (BUILD/'linux-dtb/nemu', ['nemu.dtb']),
    }

    def copy(src, dst):
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT/src, dst)

    for path in [BOOT, BINARY, Path('nemu/.config'), BUILD/'linux-kernel/nemu/arch/riscv/boot/Image',
                 BUILD/'linux-initramfs/nemu/initramfs.cpio.gz']:
        copy(path, work/path)
    cmd = [sys.executable, work/BOOT, '--out', out]
    for name, (source, files) in inputs.items():
        cmd.extend([f'--{name}-out', work/name])
        for path in files:
            copy(source/path, work/name/path)

    def run(mode, expected, timeout=5):
        env = dict(os.environ, CASE=mode, NAVY_HOME=str(work))
        proc = subprocess.run([*cmd, '--timeout', str(timeout)], env=env, cwd=work,
                              timeout=timeout+12, text=True, capture_output=True)
        check(not (out/'serial-input.fifo').exists(), 'leaked FIFO')
        result, manifest = out/'result.json', out/'manifest.json'
        if expected:
            check(proc.returncode and expected in proc.stderr, proc.stderr)
            check(not result.exists() and not manifest.exists(), 'stale success evidence')
        else:
            check(proc.returncode == 0, proc.stderr)
            check(json.loads(result.read_text())['status'] == 'PASS', 'missing PASS')
            entries = json.loads(manifest.read_text())
            check(len(entries) == 11, 'wrong manifest length')
            for path, item in entries.items():
                data = Path(path).read_bytes()
                check(len(data) == item['size'] and hashlib.sha256(data).hexdigest() == item['sha256'], path)
        print(f'{mode}: rc={proc.returncode} PASS', flush=True)

    run('native', None, timeout=90)
    # Replace only the temporary interpreter copy to control the serial stream.
    (work/BINARY).write_text("""#!/usr/bin/env python3
import sys, os, time
fd = os.open(next(x.split('=',1)[1] for x in sys.argv if x.startswith('--serial-input=')), os.O_RDONLY)
print('OpenSBI Linux version Run /init as init process')
print('/ # ', end='', flush=True)
os.read(fd, 4096)
if os.environ['CASE'] != 'missing-listing':
    print('bin  dev')
    print('proc   sys')
print('M1P8_OK', flush=True)
os.read(fd, 4096)
if os.environ['CASE'] != 'missing-init':
    print('#!/bin/sh')
    print('mount /dev /sys /proc /bin')
print('M1P8_DONE', flush=True)
time.sleep(20)
""")
    run('multiline', None)
    run('missing-listing', 'Root directory output missing')
    run('missing-init', 'Missing /init contents')
    (work/'nemu/.config').unlink()
    run('missing-config', 'FileNotFoundError')


if __name__ == '__main__':
    with tempfile.TemporaryDirectory(prefix='m1-p8-smoke-') as d:
        test(Path(d))
