"""Build the two headless variants from a fresh isolated copy. No course run target."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
from pathlib import Path
import os
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[6]


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def build(work):
    work.mkdir(exist_ok=False, parents=True)
    for rel in ('Makefile','.npc_config','constr','csrc','vsrc','verif/perf','ysyxSoC/perip',
                'ysyxSoC/generated'):
        src, dest = ROOT/'npc'/rel, work/'npc'/rel
        dest.parent.mkdir(parents=True,exist_ok=True)
        if src.is_dir():
            shutil.copytree(src, dest, ignore=shutil.ignore_patterns('build','.git','__pycache__'))
        else:
            shutil.copy2(src, dest)
    def one(label):
        binary = work/label/'ysyxSoCFull'
        perf = str(int(label=='r45'))
        cmd=['make','-C','npc','BUILD_DIR='+str(binary.parent),'WITH_TRACE=0','WITH_SDL=0',
             'DIFF=1','PERF='+perf,'PERF_R45='+perf,'VERILATOR=verilator -j 4',str(binary)]
        with (work/(label+'.log')).open('wb') as log:
            subprocess.run(cmd,cwd=work,check=True,env=dict(os.environ, NPC_HOME=str(work/'npc'),
                           CCACHE_DIR=str(work.parent/'ccache')), stdout=log,stderr=subprocess.STDOUT)
        print(label,sha(binary),flush=True)
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(one,['fast','r45']))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory',type=Path)
    build(parser.parse_args().directory.resolve())
