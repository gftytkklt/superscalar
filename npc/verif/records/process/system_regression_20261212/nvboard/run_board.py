"""Off-screen end-to-end checks. A known VGA displacement is a real failure."""
import argparse
import collections
import concurrent.futures
import hashlib
import os
from pathlib import Path
import re
import resource
import shutil
import struct
import subprocess
import sys

HERE = Path(__file__).resolve().parent
# Offline capture checkers can also import this module after shallow extraction.
ROOT = (HERE / "../../../../../..").resolve()
REF = ROOT / 'nemu/build/riscv64-nemu-interpreter-so'
LIMITS = dict(h=360000000, k=158000000, v=250000000, gpio=12500000,
              fill=56000000, rt=180000000, shell=100000000)
SMALL = dict(h=8000000, k=8000000, v=62000000, gpio=12500000,
             fill=13000000, rt=100000000, shell=100000000)
ANSI = re.compile(r'\x1b\[[0-9;]*m')


def ensure(condition, msg):
    if not condition:
        raise ValueError(msg)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_probe(out, case):
    folder = out/"npc/test_prog"
    shutil.copytree(ROOT/"npc/test_prog", folder, ignore=shutil.ignore_patterns('build'))
    shutil.copytree(ROOT/"npc/scripts", out/'npc/scripts')
    prog = {'gpio': 'gpio_demo', 'fill': 'vga_fill'}[case]
    env = dict(os.environ, NPC_HOME=str(out/'npc'), CCACHE_DISABLE='1')
    subprocess.run(['make', 'MAKE=:', 'PROC='+prog+'.c', 'run'], cwd=folder,
                   check=True, env=env)
    return folder/'build'/(prog+'.bin')


def check(directory, case, limit, old=False, masked=False):
    """Read only this case. A timer event alone can never satisfy the checks."""
    text = ANSI.sub('', (directory/'run.log').read_text(errors='replace'))
    rc = int((directory/'rc').read_text())
    events = (directory/'events.log').read_text()
    term = directory/'term.txt'
    uart = term.read_text(errors='replace') if term.exists() else ''
    ensure(text.count('difftest: ON')==1 and text.count('difftest init end')==1, 'DIFF startup')
    if not old:
        ensure(re.findall(r'init difftest at port (.*)',text)==['0'], 'REF port')
    ensure(not any(x in text for x in ('ABORT','HIT BAD TRAP','does not match',
                  'finish requested by RTL','%Error','PERF-CHECK FAIL')), 'simulator error')
    ensure(text.rstrip().endswith('bye ysyx!'), 'incomplete log')
    if case == 'h':
        pcs = re.findall(r'HIT GOOD TRAP at pc = (0x[0-9a-f]+)', text)
        ensure(rc==0 and len(pcs)==2 and int(pcs[0],16)==int(pcs[1],16)
               and text.count('PERF-CHECK OK ')==3 and 'SIM_END' not in text,
               'Hello terminal/PC/counters')
        ensure(text.count('Hello, AM World @ riscv64')==10, 'Hello lines')
        if term.exists():
            ensure(uart.count('Hello, AM World @ riscv64')==10, 'serial lines')
        return '10 greetings, PC '+pcs[-1]
    ensure(rc==(0 if old else 3) and re.findall(r'\[SIM\] t=(\d+) reach SIM_END',text)==[str(limit)]
           and 'HIT GOOD TRAP' not in text, 'unexpected exit or watchdog')
    if case=='k':
        last=-1
        for line in ('Try to press any key', 'Got  (kbd): A (43) DOWN',
                     'Got  (kbd): A (43) UP','Got (uart): Z (90)'):
            ensure(uart.count(line)==1 and uart.index(line)>last,'UART event '+line)
            last=uart.index(line)
        ensure(re.findall(r'event cycle=\d+ type=(\d+)',events)==['768','769','1025','1026','771'],
               'SDL event sequence')
        return 'PS/2 A down/up, UART Z'
    if case=='gpio':
        rows = re.findall(r'gpio \d+ in=(\w+) led=(\w+) seg=(\w+)',events)
        ensure([s for s in dict.fromkeys(r[0] for r in rows)]==['0000','0001','8001'],'switches')
        seen=set()
        pattern='9f250d9949411f01'
        sequence=[]
        for _,led,seg in rows:
            val=int(led,16)
            if not val:
                continue
            ensure(val & (val-1)==0, 'LED not one-hot')
            i=val.bit_length()-1
            if not sequence or i!=sequence[-1]:
                sequence.append(i)
            off=2*(i%8)
            if seg==pattern[off:]+pattern[:off]:
                seen.add(i)
        ensure(seen==set(range(16)) and len(sequence)>16 and
               all(t==i%16 for i,t in enumerate(sequence)), 'LED/segment rotation')
        return '2 switches, 16 LEDs, 8 segment rotations'
    frames=re.findall(r'vga \d+ lit=(\d+) hash=(\w+) gradient_bad=(\d+)',events)
    nonzero={(size,code) for size,code,_ in frames if int(size)>0}
    if case=='fill':
        ensure(frames,'no render')
        raw=(directory/'frame.raw').read_bytes()
        ensure(len(raw)==640*480*4, 'partial frame')
        rgb=[v&0xffffff for v, in struct.iter_unpack('<I',raw)]
        expect=[((x&255)<<16)|((y&255)*257) for y in range(480) for x in range(640)]
        wrong=sum(a!=b for a,b in zip(rgb,expect))
        ensure(wrong==int(frames[-1][2]), 'capture and receiver disagree')
        if wrong:
            shifted=sum(a!=expect[i-10] for i,a in enumerate(rgb))
            raise ValueError(f'{wrong}/307200 wrong RGB positions, {shifted} wrong at offset +10')
        return '307200 exact RGB values' + (' (receiver control)' if masked else '')
    if case=='v':
        ensure(len(nonzero)>5 and sum(int(a)>=300000 for a,b in nonzero)>=2,
               'video frames')
        ensure(re.search(r'\d+: FPS = [1-9]\d*',uart), 'video heartbeat')
        return f'{len(nonzero)} distinct nonblack render samples, FPS reported'
    if case in ('rt','shell'):
        marks=['Hello RISC-V!', 'msh />am_hello rtc', 'Hello, AbstractMachine!',
               "mainargs = 'rtc'.", 'msh />am_snake', 'GAME OVER', 'Press Q to Exit']
        i=0
        for mark in marks:
            i=uart.index(mark,i)+len(mark)
        ensure(len(nonzero)>4,'no visible snake motion')
        if case=='shell':
            ensure(re.search(r'msh />version.*Thread Operating System.*5\.0\.1.*msh />',uart[i:],re.S),
                   'msh did not consume version command after the game')
            ensure(re.findall(r'event cycle=\d+ type=(\d+)',events)==
                   ['768','769','1025','1026']+['771']*7+['768','769'],
                   'missing PS/2, UART or return key events')
            return f'msh + hello + snake + Q + version 5.0.1 + msh, {len(nonzero)} distinct nonblack samples'
        return f'msh + hello + snake game over, {len(nonzero)} distinct nonblack samples'
    raise ValueError(case)


def execute(out, exe, image, case, limit):
    env = dict(os.environ, SDL_VIDEODRIVER='dummy', SDL_AUDIODRIVER='dummy',
               SDL_RENDER_DRIVER='software', NV_CASE=case, SIM_END=str(limit),
               NVBOARD_HOME=str(exe.parent/'nvboard'))
    # Unwrapped simulator lives one directory below the wrapper.
    if exe.name=='ysyxSoCFull':
        env['NVBOARD_HOME']=str(exe.parents[1]/'nvboard')
    out.mkdir(parents=True, exist_ok=False)
    (out/'inputs').write_text(''.join(sha(p)+'  '+str(p)+'\n' for p in (exe,image,REF)))
    with (out/'run.log').open('wb') as log,(out/'events.log').open('wb') as events:
        run=subprocess.run(['timeout','-k','4','1800','stdbuf','-oL',exe,image,REF],
                           stdout=log,stderr=events,env=env,cwd=out)
    (out/'rc').write_text(str(run.returncode)+'\n')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('work',type=Path,help='root containing models/ and optionally oldmodels/')
    parser.add_argument('--cases',nargs='+',choices=list(LIMITS),default=list(LIMITS))
    parser.add_argument('--short', action='store_true', help='specialize AM entry at compile time')
    parser.add_argument('--compare-old',action='store_true',help='include old VGA and keyboard controls')
    parser.add_argument('--jobs',type=int,default=3)
    args=parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    work=args.work.resolve()
    run=work/('short-board' if args.short else 'full-board')
    run.mkdir(exist_ok=False)
    am='nv-one' if args.short else 'nv'
    tests=''.join(c for c in args.cases if c in ('h','k','v'))
    if tests:
        subprocess.run([sys.executable,'-B',HERE.parent/'am/build_am.py',run,am,'--cases',tests],
                       cwd=ROOT,check=True)
    def job(case):
        if case in ('h','k','v'):
            image=run/am/(case+'.bin')
        elif case in ('rt','shell'):
            subprocess.run([sys.executable,'-B',HERE.parent/'rt/rt_regress.py','nv',
                            '--output',run/(case+'-build')],cwd=ROOT,check=True)
            image=run/(case+'-build')/'rt/bsp/abstract-machine/build/rtthread-riscv64-npc.bin'
        else:
            image=build_probe(run/(case+'-build'),case)
        exe='nv/ysyxSoCFull' if case=='h' and not args.short else 'observe'
        variants=[('current',work/'models'/exe)]
        if case=='fill':
            variants.append(('control',work/'models/masked'))
        if args.compare_old and case in ('k','fill'):
            variants.append(('old',work/'oldmodels/observe'))
        limit=(SMALL if args.short else LIMITS)[case]
        bad=0
        for name,model in variants:
            folder=run/(name+'-'+case)
            execute(folder,model,image,case,limit)
            try:
                reason=check(folder,case,limit,name=='old',name=='control')
                print(name,case,'OBSERVED' if case!='h' else 'PASS',reason,flush=True)
            except (ValueError,OSError) as error:
                print(name,case,'FAIL',str(error),flush=True)
                bad+=1
        return bad
    ensure(len(set(args.cases))==len(args.cases),'duplicate case')
    with concurrent.futures.ThreadPoolExecutor(args.jobs) as pool:
        return int(sum(pool.map(job,args.cases))>0)


if __name__=='__main__':
    sys.exit(main())
