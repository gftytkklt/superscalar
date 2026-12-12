"""Prepare isolated nanos-lite inputs for the supplementary regression."""
from pathlib import Path
import hashlib
import os
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[6]
NEMU = ROOT / 'nemu/build/riscv64-nemu-interpreter'
NV = ROOT / 'navy-apps'
REF = ROOT / 'nemu/build/riscv64-nemu-interpreter-so'
BIN = ROOT / 'npc/build/ysyxSoCFull'
OLD = Path(__file__).resolve().parents[2] / 'system_repairs_20261212/backups/ysyxSoCFull'
DISK = NV / 'build/ramdisk.img'
GUEST = ROOT / 'nanos-lite/build/nanos-lite-riscv64-nemu.bin'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def env(work):
    return dict(os.environ, AM_HOME=str(work / 'abstract-machine'), NAVY_HOME=str(work / 'navy-apps'),
                NEMU_HOME=str(work / 'nemu'), NPC_HOME=str(work / 'npc'), CCACHE_DISABLE='1',
                HOME=str(work), XDG_CONFIG_HOME=str(work), SDL_VIDEODRIVER='dummy',
                SDL_AUDIODRIVER='dummy')


def replace(path, find, subst):
    src = path.read_text()
    assert src.count(find) == 1, find
    path.write_text(src.replace(find, subst))


def build(work, mode):
    work.mkdir()
    ns = work / 'nanos-lite'
    nv = work / 'navy-apps'
    n = mode in ('diag','rebuilt')
    cpu = 'riscv64-nemu' if n else 'riscv64-npc'
    for name in ('abstract-machine','nanos-lite'):
        shutil.copytree(ROOT/name,work/name,symlinks=True,
                        ignore=shutil.ignore_patterns('build','.git','__pycache__'))
    (nv/'build').mkdir(parents=True)
    (ns/'build').mkdir()
    (work/'nemu').mkdir()
    (work/'npc').mkdir()
    for name in ('libs','scripts'):
        (nv/name).symlink_to(NV/name)
    if mode in ['diag','full','rebuilt']:
        shutil.copyfile(DISK, nv/'build/ramdisk.img')
        shutil.copyfile(NV/'build/ramdisk.h',nv/'build/ramdisk.h')
    else:
        # Kernel-only and VME negative probes never request any file contents.
        (nv/'build/ramdisk.img').write_bytes(bytes(512))
        (nv/'build/ramdisk.h').write_text('// Empty test disk\n')
    (ns/'build/ramdisk.img').symlink_to(nv/'build/ramdisk.img')
    for name, target in [('files.h',nv/'build/ramdisk.h'),('syscall.h',NV/'libs/libos/src/syscall.h')]:
        (ns/'src'/name).unlink(missing_ok=True)
        (ns/'src'/name).symlink_to(target)
    proc = ns/'src/proc.c'
    cfg = ns/'include/common.h'
    if mode=='diag':
        replace(proc,'  current->cp = prev;', '  PCB *before = current;\n  current->cp = prev;')
        replace(proc,'  return current->cp;',r'''  static unsigned total, fg, hello, switches;
  ++total;
  if (current == &pcb[3]) {
    ++hello;
    if (before != current) ++switches;
    assert(total % 100 == 0);
  } else {
    assert(current == fg_pcb && total % 100 != 0);
    ++fg;
  }
  if (total % 100 == 0)
    printf("SCHED total=%u fg=%u hello=%u switches=%u\n", total, fg, hello, switches);
  return current->cp;''')
    elif mode in ('kload','kcheck','short'):
        replace(cfg, '#define HAS_VME', '//#define HAS_VME')
        replace(cfg, '#define FG_PROCESS', '//#define FG_PROCESS')
        replace(cfg, '//#define TEST_KLOAD', '#define TEST_KLOAD')
        if mode == 'short':
            replace(ns/'include/proc.h', '(8 * PGSIZE)', '(1 * PGSIZE)')
        if mode in ('kcheck','short'):
            replace(proc, '    j ++;', '''    static unsigned int entries;
    assert((uintptr_t)arg == ((entries & 1) ? 0xabcdef01UL : 0xdeadbeefUL));
    assert(j == 1 + entries / 2);
    if (++entries == 8) halt(0);
    j ++;''')
    argv = ['make','-j3','--no-print-directory','ARCH='+cpu,'git_commit=','image']
    if not n:
        argv.extend(['WITH_SDL=1' if mode == 'short' else 'WITH_SDL=0', 'BOOT_MODE='+('xip' if mode == 'full' else 'psram')])
    with (work/'build.log').open('wb') as log:
        rc = subprocess.run(argv,cwd=ns,env=env(work),stdout=log,stderr=subprocess.STDOUT,timeout=150).returncode
    print(mode, 'build',rc,'bytes', (nv/'build/ramdisk.img').stat().st_size, flush=True)
    if mode in ('full','vme'):
        report=(work/'build.log').read_text()
        assert rc != 0 and 'undefined reference' in report and '__am_user_area' in report and '__am_lookup_page' in report
        assert ('overflowed by' in report)==(mode=='full')
        return
    assert rc == 0, work/'build.log'
    for suffix in ['bin','elf']:
        out = ns / ('build/nanos-lite-'+cpu+'.'+suffix)
        print(mode, suffix, out.stat().st_size, sha(out), flush=True)
        (work/('image.'+suffix)).symlink_to(out)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('assertions require Python without -O')
    target = Path(sys.argv[1]).resolve()
    for m in sys.argv[2:]:
        if m not in ('diag','full','vme','kload','kcheck','short','rebuilt'):
            raise SystemExit('unknown test mode')
        build(target/m, m)
