"""Use the isolated model copies to run RT baseline and diagnostic controls."""
import argparse
import concurrent.futures
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'rt'))
import rt_regress as rt


def build(work,variant):
    base=work/variant
    base.mkdir(exist_ok=False)
    old=variant=='baseline'
    src=work/('oldmodels' if old else 'models')/'npc'
    if not (src/'vsrc').is_dir():
        raise FileNotFoundError('First run models/build_models.py --compare-old')
    shutil.copytree(src,base/'npc')
    rtl=base/'npc/vsrc/ysyx_22040750.v'
    identity={'before':rt.digest(rtl)}
    if 'gated' in variant:
        text=rtl.read_text()
        line="wire wr_issue = (I_mem_rlast && replace_dirty && ~mmio_process)"
        rt.need(text.count(line)==1,'unexpected wr_issue')
        rtl.write_text(text.replace(line,line.replace('I_mem_rlast','rd_x_done')))
    identity['during']=rt.digest(rtl)
    ver='verilator -j 4'
    if variant.startswith('watch'):
        ver+=' '+str(HERE.parent/'rt/sdram_watch.sv')
    exe=base/'out/ysyxSoCFull'
    perf = str(int(old or 'r45' in variant))
    args=['make','-C','npc','DIFF=1','PERF='+perf,'PERF_R45='+perf,
          'WITH_TRACE=0','WITH_SDL=0','VERILATOR='+ver,'BUILD_DIR='+str(exe.parent),exe]
    with (base/'build.log').open('xb') as log:
        subprocess.run(args,cwd=base,check=True,stdout=log,stderr=subprocess.STDOUT,
                       env=dict(os.environ,NPC_HOME=str(base/'npc'),CCACHE_DIR=str(work/'ccache')))
    identity.update(model=rt.digest(exe),ref=rt.digest(rt.REF))
    (base/'inputs.json').write_text(json.dumps(identity,indent=2)+'\n')
    print(variant,identity,flush=True)
    return exe


def job(kind):
    img=getattr(opt,kind).resolve()
    log=exe.parents[1]/(kind+'.log')
    meta=dict(image=rt.digest(img))
    if opt.variant.startswith('watch'):
        end='13000000' if 'r45' in opt.variant else '2200000'
        with log.open('xb') as f:
            run=subprocess.run([exe,img,rt.REF],cwd=log.parent,env=dict(os.environ,SIM_END=end),
                               stdout=f,stderr=subprocess.STDOUT,timeout=180)
        text=log.read_text()
        rt.need(run.returncode==3 and f't={end} reach SIM_END' in text and
                'difftest init end' in text and not rt.ERR.search(text),'unexpected end')
        meta.update(rc=run.returncode)
    else:
        meta.update(rt.run(kind,exe,img,log,3000))
    (log.with_suffix('.json')).write_text(json.dumps(meta,indent=2)+'\n')
    print(opt.variant,kind,meta,flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('work',type=Path)
    parser.add_argument('variant',choices=['baseline','gated','gated-r45','watch-current','watch-gated',
                                          'watch-current-r45','watch-gated-r45'])
    parser.add_argument('--sdram',type=Path,required=True)
    parser.add_argument('--psram',type=Path)
    opt=parser.parse_args()
    exe=build(opt.work.resolve(),opt.variant)
    jobs=['sdram','psram'] if opt.psram and opt.variant=='baseline' else ['sdram']
    with concurrent.futures.ThreadPoolExecutor(max_workers=len(jobs)) as pool:
        list(pool.map(job,jobs))
