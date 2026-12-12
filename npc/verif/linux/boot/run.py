#!/usr/bin/env python3
"""Bounded native boot, FIFO input, and actual shell-output assertions."""
import argparse
import hashlib
import shutil
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

root = Path(__file__).resolve().parents[4]
build = root / 'npc/verif/build'
p = argparse.ArgumentParser()
p.add_argument('--out', type=Path, default=build / 'linux-boot/nemu-p8')
p.add_argument('--opensbi-out', type=Path)
p.add_argument('--kernel-out', type=Path, default=build / 'linux-kernel/nemu-p8')
p.add_argument('--initramfs-out', type=Path, default=build / 'linux-initramfs/nemu-p8')
p.add_argument('--dtb-out', type=Path, default=build / 'linux-dtb/nemu')
p.add_argument('--timeout', type=float, default=180, help='automatic boot/shell timeout (seconds)')
p.add_argument('--interactive', action='store_true', help='keep a live serial terminal; Ctrl+C/Ctrl+] exit NEMU; no automatic timeout')
a = p.parse_args()
if a.interactive and not sys.stdin.isatty():
    p.error('--interactive requires a terminal on stdin')
out = a.out.resolve()
out.mkdir(parents=True, exist_ok=True)
if not a.interactive:
    (out / 'result.json').unlink(missing_ok=True)
    (out / 'manifest.json').unlink(missing_ok=True)
opensbi = (a.opensbi_out or out / 'opensbi').resolve() / 'platform/generic'
firmware = opensbi / 'firmware/fw_jump.bin'
kernel = a.kernel_out.resolve() / 'arch/riscv/boot/Image'
dtb = a.dtb_out.resolve() / 'nemu.dtb'
elf = firmware.with_suffix('.elf')
# Check firmware memory footprint, including BSS, independently of flat .bin size.
headers = subprocess.check_output(['riscv64-linux-gnu-readelf', '-lW', str(elf)], text=True)
(out / 'firmware-loads.txt').write_text(headers)
for line in headers.splitlines():
    fields = line.split()
    if fields and fields[0] == 'LOAD':
        base, size = int(fields[3], 16), int(fields[5], 16)
        if not (0x80000000 <= base <= base + size <= 0x80200000):
            raise SystemExit('Firmware LOAD/BSS overlaps next image or lies outside reserved area')
if kernel.stat().st_size > 0x2000000 or dtb.stat().st_size > 0x5e00000:
    raise SystemExit('Kernel/DTB exceeds planned memory interval')
fifo = out / ('serial-interactive.fifo' if a.interactive else 'serial-input.fifo')
if fifo.exists():
    raise SystemExit(f'Refusing to replace existing FIFO: {fifo}')
os.mkfifo(fifo, 0o600)
fd = os.open(fifo, os.O_RDWR | os.O_NONBLOCK)
log_path = out / ('boot-interactive.log' if a.interactive else 'boot.log')
cmd = [str(root / 'nemu/build/riscv64-nemu-interpreter'), '-b', '--timer-source=mtimer',
       f'--serial-input={fifo}', f'--kernel={kernel}', f'--dtb={dtb}', str(firmware)]
(out / ('interactive-command.json' if a.interactive else 'boot-command.json')).write_text(json.dumps(cmd, indent=2) + '\n')
env = dict(os.environ)
if not a.interactive:
    env.update(SDL_VIDEODRIVER='dummy', SDL_AUDIODRIVER='dummy')
proc = None
try:
    with log_path.open('wb') as log:
        if a.interactive:
            from console import interact
            print(f'Console log: {log_path}', flush=True)
            proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                    stderr=subprocess.STDOUT, env=env, start_new_session=True)
            (out / 'interactive-pid').write_text(str(proc.pid) + '\n')
            status = interact(proc, fd, log)
            # A deliberate console stop is a successful make run invocation.
            raise SystemExit(0 if status == 130 else status)
        proc = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, env=env)
        (out / 'pid').write_text(str(proc.pid) + '\n')
        deadline = time.monotonic() + a.timeout
        listing_start = init_start = None
        while time.monotonic() < deadline:
            text = log_path.read_bytes().decode(errors='replace').replace('\r', '')
            if listing_start is None and '/ # ' in text:
                listing_start = len(text)
                os.write(fd, b'ls / && echo M1P8_OK\n')
            if listing_start is not None and init_start is None:
                listing = text[listing_start:]
                marker = re.search(r'(?m)^(?:/ # )?M1P8_OK$', listing)
                if marker:
                    # Accept multi-column and multi-line ls output. Later /init
                    # contents and kernel messages cannot supply missing names.
                    if not {'dev', 'proc', 'sys', 'bin'} <= set(listing[:marker.start()].split()):
                        raise RuntimeError('Root directory output missing')
                    init_start = len(text)
                    os.write(fd, b'cat /init && echo M1P8_DONE\n')
            if init_start is not None and re.search(r'(?m)^(?:/ # )?M1P8_DONE$', text[init_start:]):
                for expected in ['OpenSBI', 'Linux version', 'Run /init as init process']:
                    if expected not in text:
                        raise RuntimeError(f'Missing boot/shell evidence: {expected}')
                if '#!/bin/sh' not in text[init_start:].splitlines():
                    raise RuntimeError('Missing /init contents')
                assets = [firmware, elf, kernel, dtb,
                          a.initramfs_out.resolve() / 'initramfs.cpio.gz',
                          root / 'nemu/build/riscv64-nemu-interpreter',
                          root / 'npc/verif/build/linux-kernel/nemu/arch/riscv/boot/Image',
                          root / 'npc/verif/build/linux-initramfs/nemu/initramfs.cpio.gz']
                configs = {'nemu.config': root/'nemu/.config',
                           'kernel.config': a.kernel_out.resolve() / '.config',
                           'opensbi.config': opensbi / 'kconfig/.config'}
                for name, source in configs.items():
                    shutil.copyfile(source, out/name)
                    assets.append(out/name)
                manifest = {str(path): {'size': path.stat().st_size,
                            'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}
                            for path in assets}
                (out / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
                break
            if proc.poll() is not None:
                raise RuntimeError(f'NEMU exited {proc.returncode}: inspect {log_path}')
            time.sleep(0.1)
        else:
            raise TimeoutError(f'Boot/shell timeout: inspect {log_path}')
finally:
    if proc is not None and proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
    os.close(fd)
    fifo.unlink()

# Publish success only after the evidence and process cleanup are complete.
if not a.interactive:
    result = {'status': 'PASS', 'commands': ['ls / && echo M1P8_OK', 'cat /init && echo M1P8_DONE'],
              'termination': 'host terminated after shell assertions; no guest halt claimed'}
    (out / 'result.json.tmp').write_text(json.dumps(result, indent=2) + '\n')
    (out / 'result.json.tmp').replace(out / 'result.json')
    print(f'Linux native shell PASS: {log_path}')
