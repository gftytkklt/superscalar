"""Run the two unedited BSP startup command lists with WITH_SDL=y."""
import argparse
from pathlib import Path
import gzip
import re
import sys
from run_board import HERE, execute, ensure, ANSI, REF, sha
sys.path.insert(0,str(HERE.parent/'rt'))
import rt_regress as rt


def check(folder, kind, limit, old):
    log=folder/'run.log'
    raw=log.read_bytes() if log.exists() else gzip.decompress((folder/'run.log.gz').read_bytes())
    text=ANSI.sub('',raw.decode(errors='replace'))
    term=folder/'term.txt'
    ensure(text.count('difftest: ON')==1 and text.count('difftest init end')==1, 'DIFF startup')
    ensure(not rt.ERR.search(text) and text.rstrip().endswith('bye ysyx!'), 'simulation error')
    ensure(int((folder/'rc').read_text())==(0 if old else 3) and
           re.findall(r'\[SIM\] t=(\d+) reach SIM_END',text)==[str(limit)],'wrong end')
    snaps=re.findall(r'PERF\[snap @ \d+\]: cycles=(\d+).*? retire=(\d+) lsu=(\d+)',text)
    if len(snaps)>=2 and len(set((w,l) for _,w,l in snaps))==1 and not term.exists():
        ensure(kind=='sdram' and all((w,l)==('11551','2305') for _,w,l in snaps),
               'different stall signature')
        print(kind, 'old' if old else 'current', 'FAIL: no UART, unchanged retire/lsu',snaps)
        return False
    ensure(not old,'old reference unexpectedly advanced, inspect serial log')
    # Check the wire-decoded UART independently of the host debug printout.
    serial=rt.check(kind,text[:text.index(f'[SIM] t={limit} reach SIM_END')])
    uart=ANSI.sub('',term.read_text()).replace('\r','')
    ensure(uart.startswith(serial),'NVBoard serial differs from host transcript')
    print(kind,'OBSERVED',len(serial),'bytes, complete msh list + hello + prompt')
    return True


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('work',type=Path,help='output root of build_models.py')
    ap.add_argument('kind',choices=['psram','sdram'])
    ap.add_argument('--compare-old',action='store_true',help='compare the old SDRAM stall')
    opts=ap.parse_args()
    work=opts.work.resolve()
    kind=opts.kind
    if opts.compare_old and kind!='sdram':
        ap.error('Use --compare-old for SDRAM only')
    out=work/('nv-boot-'+kind)
    out.mkdir(exist_ok=False)
    image=rt.build(kind,out/'build',with_sdl=True)
    print('image',sha(image),'ref',sha(REF),flush=True)
    limit=160000000 if kind=='psram' else 40000000
    results=[]
    for old in ([False,True] if opts.compare_old else [False]):
        folder=out/('old' if old else 'current')
        exe=work/('oldmodels' if old else 'models')/'observe'
        execute(folder,exe,image,'boot-'+kind,limit)
        results.append(check(folder,kind,limit,old))
    raise SystemExit(int(not all(results)))
