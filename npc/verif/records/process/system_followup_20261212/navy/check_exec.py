"""Isolated old/new exec-test builds, NTerm sessions and real guest path controls."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import shutil
import struct
import subprocess as sp
import sys
import time

HERE = Path(__file__).resolve().parent
SHARED = HERE.parents[1] / 'system_regression_20261212/navy'
sys.path.insert(0, str(SHARED))
from fixture import DISK, NEMU, NV, ROOT, env, replace, sha

APP = 'tests/exec-test'
SOURCE = 'navy-apps/' + APP + '/main.c'
SKIP = shutil.ignore_patterns('.git', 'build', '__pycache__')


def run_build(cwd, variables, mode, log, work):
    cmd = ['make', '--no-print-directory', '-j3', *variables, 'git_commit=', mode]
    with log.open('wb') as out:
        sp.run(cmd, cwd=cwd, env=env(work), stdout=out, stderr=sp.STDOUT, timeout=300, check=True)


def compile_pair(work):
    nv = work/'navy-apps'
    for source in ('scripts', 'libs/libc', 'libs/libos', APP):
        shutil.copytree(NV/source, nv/source, ignore=SKIP)
    shutil.copyfile(NV/'Makefile', nv/'Makefile')
    assert (nv/'libs/libc/Makefile').is_file()
    before = sp.check_output(['git', 'show', '65edf6c:'+SOURCE], cwd=ROOT)
    for ver, data in [('old',before),('new',(ROOT/SOURCE).read_bytes())]:
        (nv/APP/'main.c').write_bytes(data)
        (nv/APP/'build/riscv64/main.o').unlink(missing_ok=True)
        run_build(nv/APP, ['ISA=riscv64','VME=1'], 'app', work/('build-'+ver+'.log'), work)
        shutil.copyfile(nv/APP/'build/exec-test-riscv64',work/(ver+'.elf'))


def pack(work, ver):
    nv = work/'navy-apps'
    dst = nv/'build'
    dst.mkdir(exist_ok=True)
    app = (work/(ver+'.elf')).read_bytes()
    rows = []
    changed = 0
    with DISK.open('rb') as src, (dst/'ramdisk.img').open('wb') as out:
        for row in (NV/'build/ramdisk.h').read_text().splitlines():
            if row.startswith('//'):
                continue
            name, size, offset = re.fullmatch(r'\{"([^"]+)", (\d+), (\d+)\},',row).groups()
            assert src.tell()==int(offset)
            data = src.read(int(size))
            assert len(data)==int(size)
            if name=='/bin/exec-test':
                assert data==(NV/'fsimg/bin/exec-test').read_bytes()
                data=app
                changed+=1
            rows.append('{"%s", %d, %d},\n' % (name, len(data), out.tell()))
            out.write(data)
        assert changed==1 and not any(src.read())
        out.write(bytes(-out.tell()%512))
    (dst/'ramdisk.h').write_text(''.join(rows))
    return dict(elf=sha(work/(ver+'.elf')), disk=sha(dst/'ramdisk.img'),
                table=sha(dst/'ramdisk.h'), files=len(rows), entry=hex(struct.unpack_from('<Q',app,24)[0]))


def kernel(work, label, arg0=None, path=None):
    nv = work/'navy-apps'
    ns = work/('nanos-'+label)
    shutil.copytree(ROOT/'nanos-lite',ns,symlinks=True,ignore=SKIP)
    (ns/'build').mkdir()
    for name, source in [('build/ramdisk.img','build/ramdisk.img'),('src/files.h','build/ramdisk.h'),
                         ('src/syscall.h','libs/libos/src/syscall.h')]:
        (ns/name).unlink(missing_ok=True)
        (ns/name).symlink_to(nv/source)
    if arg0 is not None:
        # Diagnostic launch selects the real file independently of argv[0].
        # Keep the real exec chain. Only sample SYS_exit on a returning main.
        replace(ns/'include/common.h', '#define FG_PROCESS', '//#define FG_PROCESS')
        replace(ns/'include/common.h', '// #define TEST_NTERM', '#define TEST_NTERM')
        replace(ns/'src/proc.c', '''    char *const argv[] = {"/bin/nterm", NULL};
    char *const envp[] = {NULL};
    assert(context_uload(&pcb[0], "/bin/nterm", argv, envp) == 0);
  }
  switch_boot_pcb();
  #elif defined(TEST_KLOAD)''', '''    char *const argv[] = {"%s", NULL};
    char *const envp[] = {"PATH=%s", NULL};
    assert(context_uload(&pcb[0], "/bin/exec-test", argv, envp) == 0);
  }
  switch_boot_pcb();
  #elif defined(TEST_KLOAD)''' % (arg0,path))
        replace(ns/'src/syscall.c','case SYS_exit: sys_exit(a[1]);break;',
                'case SYS_exit: printf("TEST main exit=%lu\\n", (unsigned long)a[1]); halt(a[1] != 1); break;')
    run_build(ns,['ARCH=riscv64-nemu'],'image',work/('kernel-'+label+'.log'),work)
    return ns/'build/nanos-lite-riscv64-nemu.bin'


def exercise(work, image, label, entry, cmd, expected_error=None, diagnostic=False):
    rd = work/label
    rd.mkdir()
    ctrl = rd/'control'
    ctrl.touch()
    runenv = env(work)
    if not diagnostic:
        runenv.update(CRP_OBSERVE=str(rd),CRP_CONTROL=str(ctrl),LD_PRELOAD=str(work/'observe.so'))
    log = rd/'guest.log'
    with log.open('wb') as out:
        proc = sp.Popen([NEMU,'-b',image],env=runenv,cwd=rd,stdout=out,stderr=sp.STDOUT)
    def read():
        return log.read_text(errors='replace')
    def wait_for(check):
        until = time.monotonic()+90
        while not check(read()):
            assert proc.poll() is None and time.monotonic()<until,read()[-600:]
            time.sleep(.1)
    def key(name):
        with ctrl.open('a') as out:
            out.write('key '+name+'\n')
        time.sleep(.25)
    name, *args = cmd.split()
    first = int(args[0]) if args else 1
    marker = 'Jump to entry = '+entry
    try:
        if not diagnostic:
            wait_for(lambda s:s.count('Hello World from Navy-apps')>=5)
            time.sleep(4)
            key('F2')
            time.sleep(6)
            for char in cmd:
                key('Space' if char==' ' else char.upper())
            key('Return')
        if expected_error and diagnostic:
            assert proc.wait(timeout=90)==0
        elif expected_error:
            wait_for(lambda s:expected_error in s and 'Jump to entry = 0x40011994' in s.split(expected_error)[1])
        else:
            wait_for(lambda s:f'{name}: argv[1] = {first+3}\n' in s)
            assert proc.poll() is None
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except sp.TimeoutExpired:
                proc.kill()
                proc.wait()
    return verify(rd, cmd, marker, expected_error, diagnostic, sha(image))


def verify(rd, cmd, marker, expected_error, diagnostic, image_sha):
    name, *args = cmd.split()
    first = int(args[0]) if args else 1
    body = (rd/'guest.log').read_text(errors='replace')
    assert not re.search(r'BAD TRAP|ABORT|Assertion.*failed|[Pp]anic|Segmentation fault',body)
    if not diagnostic:
        keys = (rd/'observe.log').read_text().splitlines()
        assert len(keys)==len(cmd)+2 and all('down=1 up=1' in k and 'code=0 ' not in k for k in keys)
    if expected_error and not diagnostic:
        assert expected_error in body and 'Jump to entry = 0x40011994' in body.split(expected_error)[1]
    values = list(map(int,re.findall('(?m)^'+re.escape(name)+r': argv\[1\] = (\d+)\n',body)))
    if expected_error:
        assert values==[first] and body.count(expected_error)==1
        if diagnostic:
            assert 'TEST main exit=1\n' in body and 'HIT GOOD TRAP' in body
    else:
        assert values[:4]==list(range(first,first+4))
        assert ' failed\n' not in body and 'TEST main exit' not in body and 'HIT GOOD' not in body
    assert body.count(marker)>=len(values)
    chunks = body.split(marker)
    for i, value in enumerate(values):
        assert f'{name}: argv[1] = {value}\n' in chunks[i+1]
    result=dict(label=rd.name,command=cmd,diagnostic=diagnostic,image=image_sha,argv1=values[:4],
                entries=body.count(marker),expected_error=expected_error,
                stop='guest exit code 1 verified' if diagnostic and expected_error else 'external observation stop')
    print(result,flush=True)
    return result


def main(work):
    work.mkdir(exist_ok=False)
    disk=sha(DISK)
    report={'source':sha(ROOT/SOURCE),'disk':disk,'nemu':sha(NEMU),'cases':[]}
    compile_pair(work)
    shutil.copytree(ROOT/'abstract-machine',work/'abstract-machine',ignore=SKIP)
    sp.run(['gcc','-shared','-fPIC',SHARED/'observe_sdl.c','-o',work/'observe.so','-ldl','-pthread'],check=True)
    for ver in ('old','new'):
        meta = report[ver] = pack(work,ver)
        image = kernel(work,ver)
        cases = [(ver+'-bare','exec-test','exec-test: execl failed' if ver=='old' else None),
                 (ver+'-absolute','/bin/exec-test',None)]
        if ver=='new':
            cases.append(('new-argument','exec-test 27',None))
        with ThreadPoolExecutor(2) as pool:
            jobs=[pool.submit(exercise,work,image,label,meta['entry'],cmd,err) for label,cmd,err in cases]
            report['cases'].extend(job.result() for job in jobs)
        assert meta['disk']==sha(work/'navy-apps/build/ramdisk.img')
    for label, cmd, path, fail in [
        ('bad-path','exec-test','/missing',True),
        ('bad-file','/absent/exec-test','/bin',True),
        ('bypass','/bin/exec-test','/missing',False),
        ('second-dir','exec-test','/missing:/bin',False),
    ]:
        image=kernel(work,label,cmd,path)
        case=exercise(work,image,label,meta['entry'],cmd,'exec-test: execlp failed' if fail else None,True)
        report['cases'].append(dict(case,path=path))
    assert meta['disk']==sha(work/'navy-apps/build/ramdisk.img') and sha(DISK)==disk
    (work/'results.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('run without -O')
    if sys.argv[1:]==['--check-logs']:
        rd=HERE/'local'
        report=json.loads((rd/'results.json').read_text())
        assert len(report['cases'])==9
        for case in report['cases']:
            label=case['label']
            ver='old' if label.startswith('old-') else 'new'
            marker='Jump to entry = '+report[ver]['entry']
            result=verify(rd/label,case['command'],marker,case['expected_error'],case['diagnostic'],case['image'])
            assert result=={k:v for k,v in case.items() if k!='path'}
    elif len(sys.argv)==2:
        main(Path(sys.argv[1]).resolve())
    else:
        raise SystemExit('usage: check_exec.py NEW_DIR | --check-logs')
