#!/usr/bin/env python3
"""Rebuild all local bare-metal probes without invoking the course's Git hook."""
import argparse
import csv
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import resource
import shutil
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[5]
REF = ROOT / "nemu/build/riscv64-nemu-interpreter-so"
PRE = HERE.parents[1] / "system_repairs_20261212/backups/ysyxSoCFull"
POST = ROOT / "npc/build/ysyxSoCFull"
LIMIT = {"char-test": 50000, "clint_probe": 100000, "mtime_probe": 100000,
         "gpio_demo": 4500000, "vga_fill": 14000000}
OLD_FLAGS = ["CC=riscv64-linux-gnu-gcc -fkeep-static-functions"]
EXTRACT = ["OBJCOPY=riscv64-linux-gnu-objcopy -j .srodata* -j .rodata*"]


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def build(w, key, variant, flags):
    # Override the final recursive Make command only. The original
    # compiler, linker, objcopy, objdump and flags are still used.
    choice = {"build":"build", "keep":"build", "keepdata":"verify", "fixture":"controls"}[variant]
    src = w / 'npc/test_prog'
    out = src / choice
    cmd = ["make", "MAKE=:", f"PROC={key}.c", f"BUILD_DIR={choice}", *flags, "run"]
    with (w / "log" / f"{key}.{variant}").open("w") as log:
        rc = subprocess.run(cmd, cwd=src, env=dict(os.environ, CCACHE_DISABLE="1",
                            NPC_HOME=str(w / 'npc')), stdout=log, stderr=subprocess.STDOUT).returncode
    if rc and variant != "build":
        raise RuntimeError(f"build failed for {key} ({variant})")
    return None if rc else out / f"{key}.bin"


def controls(w):
    src = w / "npc/test_prog"
    def guest(name, extra, old, new):
        orig = (src / f"{name}.c").read_text()
        if orig.count(old) != 1:
            raise RuntimeError("test source changed: " + name)
        key = name + "_" + extra
        (src / f"{key}.c").write_text(orig.replace(old, new))
        return build(w, key, 'fixture', OLD_FLAGS + EXTRACT)

    yield guest('uart_tx_probe', 'finish', '  return 0;', '  __asm__ volatile(".rept 256; nop; .endr"); return 0;')
    yield guest('char-test', 'finish', '  // while (1);', '  __asm__ volatile("li a0,0; ebreak");')
    for name in ('clint_probe', 'mtime_probe'):
        old = re.search(r'  unsigned int lo = .*?\n  unsigned int hi = .*?\n  return .*?;',
                        (src / f"{name}.c").read_text()).group()
        yield guest(name, "ld", old, "  return *(volatile unsigned long long *)CLINT_MTIME;")
    yield guest("regression", "aligned", "w = 0xcafebabeL", "w = 0xcafebabcL")
    yield guest("regression", "wait", "csrw mepc, %0", "csrw mepc, %0; .rept 12; nop; .endr")
    yield guest("psram_asm64", "check", '"ebreak\\n"',
                '"bne a0, s2, 2f\\nbne a1, s3, 2f\\nli a0, 0\\nebreak\\n2: li a0, 1\\nebreak\\n"')
    padded = src / 'controls/flash_probe_seeded.bin'
    raw = (src / 'build/flash_probe.bin').read_bytes()
    if len(raw) > 0x1c0:
        raise RuntimeError("seed overwrites payload")
    padded.write_bytes(raw.ljust(0x1c0, b'\0') + bytes.fromhex("12345678"))
    yield padded


def setup(w):
    for d in ['npc/test_prog', 'npc/scripts', 'log', 'payloads']:
        (w / d).mkdir(parents=True, exist_ok=True)
    originals = sorted((ROOT / 'npc/test_prog').glob('*.c'))
    for p in [*originals, ROOT / 'npc/test_prog/makefile', ROOT / 'npc/scripts/linker-soc.ld']:
        shutil.copyfile(p, w / p.relative_to(ROOT))
    base, full, alt = [], [], []
    for p in originals:
        k = p.stem
        b = build(w, k, 'build', [])
        if b is None:
            log = (w / 'log' / f'{k}.build').read_text()
            if "undefined reference to" not in log or "run" not in log:
                raise RuntimeError(log)
            b = build(w, k, 'keep', OLD_FLAGS)
        base.append(b)
        contents = b.with_suffix('.txt').read_text()
        f = b
        if re.search(r'\s\.s?rodata', contents):
            f = build(w, k, 'keepdata', OLD_FLAGS + EXTRACT)
            if b.read_bytes() == f.read_bytes():
                raise RuntimeError(f'section recovery failed: {k}')
            alt.append(w / 'payloads' / b.name)
        full.append(w / 'payloads' / b.name)
        shutil.copyfile(f, full[-1])
    return base, full, alt, list(controls(w))


def observe_model(w, obj):
    inc = Path(subprocess.check_output(['verilator', '--getenv', 'VERILATOR_ROOT'],
                                        text=True).strip()) / 'include'
    host = (ROOT / 'npc/csrc/soctest.cpp').read_text()
    for target, replacement in [('int main(', '#include "observe.h"\nint main('),
                                ('\n        soc->eval();', '\n        soc->eval();\n        observe();'),
                                ('\n    soc->final();', '\n    conclude();\n    soc->final();')]:
        if host.count(target)!=1:
            raise RuntimeError('expected exactly one anchor ' + target)
        host = host.replace(target, replacement)
    (w / 'observe.cpp').write_text(host)
    objs = [obj / (n+'.o') for n in ['difftest','memory','probe','trace']]
    cmd = ['g++', '-O3', '-std=c++17','-DTOP_NAME=VysyxSoCFull','-DCONFIG_DIFFTEST',
           '-I'+str(ROOT/'npc/csrc/include'),'-I'+str(obj),'-I'+str(HERE),'-I'+str(inc),
           '-I'+str(inc/'vltstd'),'observe.cpp',*objs,*sorted(obj.glob('verilated*.o')),
           obj/'VysyxSoCFull__ALL.a','-pthread','-ldl','-o','observe']
    subprocess.run(cmd,cwd=w,check=True,env=dict(os.environ,CCACHE_DISABLE='1'))
    return w / 'observe'


def execute(w, args):
    model, label, img = args
    stem = f'{img.stem}.{label}'
    limits = LIMIT.get(img.stem, 200_000_000)
    env = dict(os.environ, SIM_END=str(limits), WAVE_ON='0', RETIRE_TRACE='',
               PERF_CTR_TRACE='', CACHESIM_TRACE='')
    with (w/'log'/(stem+'.log')).open('wb') as log:
        job = subprocess.run([model,img,REF],cwd=w,env=env,timeout=900,
                             stdout=log,stderr=subprocess.STDOUT)
    (w/'log'/(stem+'.rc')).write_text(str(job.returncode)+'\n')
    print(stem, job.returncode,flush=True)


def runs(w, observed, setup_groups):
    base, full, alt, fixtures = setup_groups
    for group,prefix in [(base,""),(alt,"data-"),(fixtures,"")]:
        for img in group:
            yield PRE, prefix+"pre",img
            yield POST,prefix+"post",img
    for img in full+fixtures:
        yield observed,"obs",img
    for img in base:
        if img.name in {x.name for x in alt}:
            yield observed,"text-obs",img


def result(w,label,img):
    stem = img.stem + '.' + label
    rc = int((w/'log'/(stem+'.rc')).read_text())
    raw = (w/'log'/(stem+'.log')).read_text(errors='replace')
    log = re.sub(r'\x1b\[[0-9;]*m','',raw)
    ref = re.findall(r'nemu: HIT (GOOD|BAD) TRAP at pc = (0x[\da-f]+)',log)
    if label.endswith("pre") and img.stem in {"uart_tx_probe","uart_tx_probe_finish","char-test_finish"}:
        log = re.sub(r'^A(?=\d+: HIT (?:GOOD|BAD) TRAP)', '', log, flags=re.M)
    dut = re.findall(r'^(\d+): HIT (GOOD|BAD) TRAP at pc = (0x[\da-f]+)',log,re.M)
    cycles = re.findall(r'^PERF\[ebreak\]: cycles=(\d+)',log,re.M)
    old = label.endswith("pre")
    normal = (log.count('difftest: ON') == log.count('init difftest at port ') == 1
              and (old or '\ninit difftest at port 0\n' in log)
              and log.strip().endswith('bye ysyx!')
              and (old or 'PERF-CHECK FAIL' not in log)
              and all(x not in log for x in ('%Error','finish requested by RTL','invalid or incomplete')))
    code = 'ERROR'
    if normal and 'DIFF ABORT' in log and 'does not match!' in log and not dut and rc == int(not old):
        code = 'ABORT'
    elif normal and 'reach SIM_END' in log and not dut and not ref and 'ABORT' not in log and rc == (0 if old else 3):
        code = 'STOP'
    elif (normal and len(dut) == len(ref) == len(cycles) == 1 and 'ABORT' not in log
          and 'does not match' not in log and 'SIM_END' not in log
          and (old or (int(dut[0][2],16)==int(ref[0][1],16) and log.count('PERF-CHECK OK')==3))):
        if rc==0 and ref[0][0]==dut[0][1]=='GOOD' and 'BAD TRAP' not in log:
            code='GOOD'
        if rc==int(not old) and dut[0][1]=='BAD':
            code='BAD'
    return code,rc,cycles[0] if len(cycles)==1 else '-',log


def verify(w, observed, groups):
    base,full,alt,fixtures = groups
    jobs = list(runs(w,observed,groups))
    out = []
    handles = {}
    for model,label,img in jobs:
        code,rc,cyc,log = result(w,label,img)
        out.append([img.stem,label,digest(img),code,rc,cyc,digest(w/'log'/f'{img.stem}.{label}.log')])
        handles[(img.stem,label)]=(code,cyc,log)
    with (w/'outcomes.tsv').open('w') as f:
        wr=csv.writer(f,delimiter='\t',lineterminator='\n')
        wr.writerow(['name','run','bin_sha256','terminal','rc','ebreak_cycles','log_sha256'])
        wr.writerows(out)
    def check(cond,msg):
        if not cond: raise RuntimeError(msg)
    def trace(name,label='obs'):
        return handles[name,label][2]
    def mem(name,pos,n,label='obs'):
        buf = bytearray(8192)
        for a,x in re.findall(r'^OBS SRAM ([0-9a-f]+) ([0-9a-f]+)$',trace(name,label),re.M):
            ix=int(a,16)
            buf[ix:ix+8]=int(x,16).to_bytes(8,'little')
        return int.from_bytes(buf[pos:pos+n],'little')
    def sig(name,base,width,values,label='obs'):
        actual=[mem(name,base+i*width,width,label) for i in range(len(values))]
        check(actual==values,f'{name} {label} expected={values} actual={actual}')
    def clint(name):
        return re.findall(r'^OBS (AR [0-9a-f]+|R)$',trace(name),re.M)
    def traffic(name,n,which='psram'):
        line = next(t for t in trace(name).splitlines() if 'rd_region:' in t)
        a,b=line.split(' | st_region: ')
        check(re.search(which+r'(?:\(heap,cache\))?='+str(n)+r'\b',a)
              and re.search(which+'='+str(n)+r'\b',b),f'{name} access count {line}')
    # Signature checks go beyond GOOD. Many of the probes explicitly clear a0.
    check(len(base)==31 and len(full)==31 and len(alt)==7 and len(fixtures)==8,'input inventory')
    for _,lab,img in jobs:
        k=img.stem
        expected='GOOD'
        if k in LIMIT: expected='STOP'
        if k=='psram_asm64': expected='BAD'
        if k in ('regression','regression_wait') or (k in ('sdram_ext_probe','sdram_rank_probe') and lab=='pre'):
            expected='ABORT'
        check(handles[k,lab][0]==expected,f'{k} {lab}: expected {expected}, got {handles[k,lab][0]}')
        if lab in ['obs','text-obs'] and expected in ['GOOD','BAD']:
            pair = 'data-post' if lab=='obs' and img.name in {x.name for x in alt} else 'post'
            check(handles[k,lab][1]==handles[k,pair][1],f'{k} altered timing')
    for key in ['clint_probe','mtime_probe']:
        check(clint(key)==['AR 0200bff8','R','AR 0200bffc'],f'{key} high word wait')
    for key,n in [('clint_probe_ld',2),('mtime_probe_ld',16)]:
        check(clint(key)==['AR 0200bff8','R']*n,f'{key} LD read count')
    t=[int(e,16) for e in re.findall(r'0x([0-9a-f]{16})\n', trace('mtime_probe_ld','post').split('PERF-CHECK')[0])]
    check(len(t)==16 and all(a<b for a,b in zip([0]+t,t)),f'timer monotonic {t}')
    for k in ['regression','regression_wait']:
        for lab in ['pre','post','obs']:
            check('reg a1 does not match! ref: cafebabc, dut: cafebabe' in trace(k,lab)
                  or re.search(r'reg \w+ does not match! ref: cafebabc, dut: cafebabe',trace(k,lab)),k)
    check('ref: 11110807, dut: 22220807' in trace('sdram_rank_probe','pre'),'rank fault')
    check('ref: 7, dut: 807' in trace('sdram_ext_probe','pre'),'extension fault')
    for k,n in [('sdram_probe',3),('sdram_ext_probe',16384),('sdram_rank_probe',8192)]:
        traffic(k,n,'sdram')
        if n>3:
            check(re.search(r'AXIDLY_CHECK: n_rbeats=[1-9]\d* eq_viol_r=0 burst_mismatch=0 \| n_b=[1-9]\d* eq_viol_b=0',trace(k)),k)
    sig('cache_soc',0,4,[0x11223344,0x55667788,0xaabbccdd])
    sig('sram_probe',0x900,4,[0x55,0xaa,0x55aa])
    sig('memtest_soc',0,8,[0,0x4d45534d])
    traffic('memtest_soc',30720)
    sig('flash_data_probe',0xa00,4,[0x12,0x34,0x78563412,0x56,0x78])
    sig('flash_data_probe',0xa00,4,[0x12,0x34,0,0x56,0x78],'text-obs')
    insn=(w/'payloads/flash_inst_probe.bin').read_bytes()
    sig('flash_inst_probe',0xa00,4,[*insn[:4],int.from_bytes(insn[:4],'little'),int.from_bytes(insn[12:16],'big')])
    sig('flash_probe',0x800,4,[0]*5)
    sig('flash_probe_seeded',0x800,4,[0x12,0x34,0x56,0x78,0x78563412])
    check('OBS GPR 9234567800000000 1122334455667788' in trace('psram_asm64'),'PSRAM 64-bit register data')
    sig('psram_c64',0xc00,4,[0,0x92345678,0x12345678])
    sig('psram_dt',0xc00,8,[0x1111111111111111,0xffffffffffffffff])
    sig('psram_evict',0xc00,8,[0xffff0000])
    sig('psram_lw',0xc00,4,[0x92345678,0,0x11223344])
    sig('psram_mix',0xc00,8,[0x2222222222222222]+[((0x80000004+8*i)^0x12345678)<<32 for i in range(16)])
    sig('psram_p64',0xb00,4,[0,0x92345678,0x92345678,0x12345678,0,1])
    sig('psram_probe',0xb00,8,[0x12345678,0x92345678,0x92345678,0x9234567812345678,1])
    sig('psram_wb',0xc00,4,[0xdeadbeef,0xffffffff])
    traffic('psram_wb',16384)
    sig('psram_dt',0xc00,8,[0,0xffffffffffffffff],'text-obs')
    sig('psram_mix',0xc00,8,[0],'text-obs')
    sig('psram_p64',0xb08,8,[0],'text-obs')
    sig('psram_probe',0xb18,8,[0],'text-obs')
    sig('psram_wb',0xc00,4,[0xdeadbeef,0],'text-obs')
    sig('regression_aligned',0x88,8,[0xcafebabc,0xfffffffffffffffa,0xfffffffffffffff2,
        0xfffffffffffffffe,0x10000000,0xfffffffff0000000,0x41])
    check('rd_region: psram(heap,cache)=1 ' in trace('psram_wb','post'),'text-only false success')
    check('A[SIM]' in trace('char-test','post') and 'APERF-CHECK' in trace('uart_tx_probe','post'),'UART FIFO')
    for k in ['uart_tx_probe', 'uart_tx_probe_finish']:
        edges=[(int(t),int(v)) for t,v in re.findall(r'^OBS TX (\d+) (\d)$',trace(k),re.M)]
        check(edges and [(t-edges[0][0],v) for t,v in edges]==[(0,0),(16,1),(32,0),(112,1),(128,0),(144,1)],'serial bits for A')
    check(re.search(r'OBS VGA bad=0 frames=[1-9]\d*',trace('vga_fill')), 'VGA output')
    rolling = re.findall(r'OBS G ([0-9a-f]{4}) ([0-9a-f]{8}) ([0-9a-f]{16})',trace('gpio_demo'))
    for i in range(9):
        phase=i%8
        digits='12345678'
        pins='9f250d9949411f01'
        check((f'{1<<i:04x}',digits[phase:]+digits[:phase],pins[phase*2:]+pins[:phase*2]) in rolling,'GPIO phase '+str(i))
    print('Reproduced expected signatures and known failures. Application exceptions remain, see outcomes.tsv.')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--obj',type=Path,required=True,help='matching R45 serialized Verilator obj_dir')
    parser.add_argument('--out',type=Path,required=True,help='new scratch directory')
    parser.add_argument('--jobs',type=int,default=4)
    parser.add_argument('--reproduce',action='store_true',help='exit 0 if known issues reproduce exactly')
    args=parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    w=args.out.resolve()
    w.mkdir(parents=True)
    groups=setup(w)
    observer=observe_model(w,args.obj.resolve())
    versions={str(p):digest(p) for p in [PRE,POST,REF,observer,*sorted((ROOT/'npc/test_prog').glob('*.c')),
              ROOT/'npc/test_prog/makefile',ROOT/'npc/scripts/linker-soc.ld']}
    (w/'inputs.json').write_text(json.dumps(versions,indent=2)+'\n')
    jobs=sorted(runs(w,observer,groups),key=lambda x:x[2].stem not in ['psram_wb','sdram_ext_probe','memtest_soc'])
    with ThreadPoolExecutor(args.jobs) as workers:
        list(workers.map(lambda j:execute(w,j),jobs))
    verify(w,observer,groups)
    # A baseline match does not imply a fully passing application suite.
    return 0 if args.reproduce else 1


if __name__=='__main__':
    raise SystemExit(main())
