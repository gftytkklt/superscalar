#!/usr/bin/env python3
"""Build and check all 31 standalone programs. No recursive NPC make requests."""
import argparse
import csv
import importlib.util
import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import re
import resource
import shutil
import subprocess
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[5]
PREVIOUS = HERE.parents[1] / 'system_regression_20261212/periph'
# Reuse the prior read-only model linker, launcher and strict terminal parser.
spec = importlib.util.spec_from_file_location('previous', PREVIOUS / 'run_probes.py')
old = importlib.util.module_from_spec(spec)
spec.loader.exec_module(old)
old.LIMIT.update(clint_probe=2_000_000, mtime_probe=2_000_000)
CONTROLS = ('clint_probe', 'mtime_probe', 'regression', 'char-test', 'psram_asm64',
            'flash_data_probe', 'flash_probe', 'psram_wb')
FAST_OBS = ('clint_probe', 'mtime_probe', 'psram_asm64', 'uart_tx_probe',
            'char-test', 'gpio_demo', 'vga_fill')
LOOPS = ('gpio_demo', 'vga_fill')
LONG = ('psram_wb', 'sdram_ext_probe', 'memtest_soc', 'sdram_rank_probe', *LOOPS)


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def sources():
    src = ROOT / 'npc/test_prog'
    return [*sorted(src.glob('*.c')), src / 'makefile', src / 'mtime.h', ROOT / 'npc/scripts/linker-soc.ld']


def build(w, models):
    (w / 'log').mkdir(parents=True)
    npc = w / 'npc'
    for source in sources():
        target = w / source.relative_to(ROOT)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    src = npc / 'test_prog'
    env = dict(os.environ, NPC_HOME=str(npc), CCACHE_DISABLE='1')
    for probe in sorted(src.glob('*.c')):
        with (src / (probe.name + '.log')).open('wb') as out:
            subprocess.run(['make', 'image', 'PROC=' + probe.name], env=env, cwd=src,
                           stdout=out, stderr=subprocess.STDOUT, check=True)
    # Build a seeded rollover case and a control with the previous one-pass read.
    test = w / 'rollover'
    test.mkdir()
    for name in ('makefile','mtime.h'):
        shutil.copy2(src/name, test)
    for name in ('roll','torn'):
        prefix = '#define TORN_READ\n' if name == 'torn' else ''
        (test/(name+'.c')).write_text(prefix + (HERE/'roll.c').read_text())
        with (test/(name+'.c.log')).open('wb') as out:
            subprocess.run(['make', 'image', 'PROC='+name+'.c'], env=env, cwd=test,
                           stdout=out, stderr=subprocess.STDOUT, check=True)
    for name, target in [('r45', w), ('fast', w/'fast')]:
        target.mkdir(exist_ok=True)
        # observe.cpp uses #include "observe.h", so this local file takes precedence.
        shutil.copy2(HERE / 'observe.h', target)
        old.observe_model(target, models[name].parent / 'obj_dir')
    build_controls(w)


def build_controls(w):
    bins = w/'npc/test_prog/build'
    out = w/'controls'
    archive = w/'originals'
    out.mkdir(exist_ok=True)
    archive.mkdir(exist_ok=True)
    for name in ('psram_wb', 'flash_data_probe', 'flash_probe'):
        text_len = int(re.search(r'\.text\s+([a-f\d]+)', (bins/(name+'.txt')).read_text())[1], 16)
        data = (bins/(name+'.bin')).read_bytes()
        require(text_len < len(data), name+' missing data section')
        (out/(name+'.bin')).write_bytes(data[:text_len])
    # Independently force the source register of each SD to zero. Leave both comparisons.
    asm = (bins/'psram_asm64.bin').read_bytes()
    for i, op in enumerate([0x0122b023, 0x0132b423]):
        enc = op.to_bytes(4, 'little')
        require(asm.count(enc) == 1, 'unexpected SD opcode')
        fault = asm.replace(enc, (op & ~(31 << 20)).to_bytes(4, 'little'))
        (out/f'psram_asm64_bad{i}.bin').write_bytes(fault)
    with zipfile.ZipFile(PREVIOUS/'evidence.zip') as z:
        for n in CONTROLS:
            group = 'verify' if n in ('flash_data_probe', 'psram_wb') else 'build'
            (archive/(n+'.bin')).write_bytes(z.read(f'npc/test_prog/{group}/{n}.bin'))
        for n in ['flash_data_probe', 'psram_wb']:
            (out/(n+'_legacy.bin')).write_bytes(z.read('npc/test_prog/build/'+n+'.bin'))


def jobs(w, models):
    bins = w/'npc/test_prog/build'
    images = sorted(bins.glob('*.bin'))
    require(len(images) == 31 and {img.stem for img in images} ==
            {src.stem for src in sources() if src.suffix == '.c'}, 'probe inventory')
    for img in images:
        for label in ('r45', 'fast', 'obs'):
            yield models[label], label, img
        if img.stem in FAST_OBS:
            yield models['fobs'], 'fobs', img
        if img.stem in CONTROLS:
            yield models['before'], 'before', img
            for label in ('before', 'r45', 'fast'):
                yield models[label], 'old-'+label, w/'originals'/img.name
    for k in ('roll','torn'):
        for label in ('r45','fast','obs','fobs'):
            yield models[label], label, w/'rollover/build'/(k+'.bin')
    for img in sorted((w/'controls').glob('*.bin')):
        yield models['r45'], 'control', img


def verify(w, runs, replay=False):
    rows = []
    logs, cycles = {}, {}
    require(len(runs) == 147, 'unexpected run inventory')
    for model, label, img in runs:
        key = img.stem
        state, rc, ticks, log = old.result(w, label, img)
        expected = 'STOP' if key in LOOPS else 'GOOD'
        if label.endswith('before'):
            if key in ('clint_probe', 'mtime_probe'):
                expected = 'STOP'
                require('t=2000000 reach SIM_END' in log, key+' original stall')
            if key == 'regression':
                expected = 'ABORT'
                require('does not match! ref: cafebabc, dut: cafebabe' in log, 'MEPC counterexample')
        if label.startswith('old-'):
            if key == 'char-test':
                expected = 'STOP'
            if key == 'psram_asm64':
                expected = 'BAD'
                require('ret code=0x9234567800000000h' in log, 'legacy a0')
        if key == 'torn' or (label == 'control' and not key.endswith('_legacy')):
            expected = 'BAD'
            require('ret code=0x1h' in log and 'nemu: HIT BAD TRAP' in log, 'fault not detected '+key)
        require(state == expected, f'{key} {label} {state} rc={rc} expected {expected}')
        if key in LOOPS:
            require(f't={old.LIMIT[key]} reach SIM_END' in log, key+' stopped early')
        if label in ('fast','r45') and key in ('char-test','uart_tx_probe'):
            require(re.search(r'^A(?:PERF-CHECK|EQ )', log, re.M), key+' FIFO byte '+label)
        if key == 'mtime_probe' and label in ('fast','r45','old-fast','old-r45'):
            stamps = [int(t,16) for t in re.findall(r'^0x([0-9a-f]{16})$',log,re.M)]
            require(len(stamps) == 16 and all(a < b for a,b in zip([0]+stamps, stamps)), label+' timer')
        logs[key,label] = log
        cycles[key,label] = ticks
        if label in ('obs','fobs'):
            peer = 'r45' if label == 'obs' else 'fast'
            require(cycles[key,peer] == ticks, key+' observer timing')
        rows.append([key,label,old.digest(img),state,rc,ticks,old.digest(w/'log'/f'{key}.{label}.log')])
    validate_signatures(w, logs)
    if replay:
        with (w/'outcomes.tsv').open() as src:
            recorded = list(csv.reader(src, delimiter='\t'))[1:]
        require(recorded == [[str(x) for x in row] for row in rows], 'image or result mismatch')
        return
    with (w/'outcomes.tsv').open('w') as out:
        writer = csv.writer(out, delimiter='\t', lineterminator='\n')
        writer.writerow(['name','run','bin_sha256','terminal','rc','ebreak_cycles','log_sha256'])
        writer.writerows(rows)


def validate_signatures(w, logs):
    def sig(name, pos, width, values):
        buf = bytearray(8192)
        for a,x in re.findall(r'^OBS SRAM ([0-9a-f]+) ([0-9a-f]+)$', logs[name,'obs'], re.M):
            ix = int(a,16)
            buf[ix:ix+8] = int(x,16).to_bytes(8,'little')
        expected = b''.join(x.to_bytes(width,'little') for x in values)
        require(buf[pos:pos+len(expected)] == expected, name+' SRAM signature')

    def traffic(name, label, reads, writes, region='psram'):
        line = next(s for s in logs[name,label].splitlines() if 'rd_region:' in s)
        a,b = line.split(' | st_region: ')
        require(re.search(region+r'(?:\(heap,cache\))?='+str(reads)+r'\b',a)
                and re.search(region+'='+str(writes)+r'\b',b), f'{name} {label} {line}')

    for label in ('r45','fast','obs'):
        traffic('memtest_soc',label,30720,30720)
        traffic('psram_wb',label,16384,16384)
        traffic('psram_asm64',label,2,2)
        traffic('psram_dt',label,500,500)
        traffic('psram_evict',label,17,1032)
        traffic('psram_mix',label,16,48)
        for k,n in [('sdram_probe',3),('sdram_ext_probe',16384),('sdram_rank_probe',8192)]:
            traffic(k,label,n,n,'sdram')
            if n>3 and label!='fast':
                require(re.search(r'AXIDLY_CHECK: n_rbeats=[1-9]\d* eq_viol_r=0 burst_mismatch=0 \| n_b=[1-9]\d* eq_viol_b=0',logs[k,label]), k)
    for key in ('psram_wb','psram_wb_legacy'):
        traffic(key,'control',1,16384)
    require('flash(rodata)=5 ' in logs['flash_data_probe','r45'], 'expected four LBU and one LW')
    for label in ('obs','fobs'):
        for name,n in [('clint_probe',2),('mtime_probe',16),('roll',2)]:
            records = re.findall(r'^OBS (AR [0-9a-f]+|R)$',logs[name,label],re.M)
            require(records == ['AR 0200bffc','R','AR 0200bff8','R','AR 0200bffc','R']*n, name+' CLINT '+label)
        torn = re.findall(r'^OBS (AR [0-9a-f]+|R)$',logs['torn',label],re.M)
        require(torn == ['AR 0200bff8','R','AR 0200bffc','R'], 'legacy mtime split')
        require('OBS SRAM 0a00 00000001fffffffd' in logs['torn',label], 'torn timestamp')
        require(re.search(r'OBS SRAM 0a00 000000010000[0-9a-f]{4}', logs['roll',label]), 'rollover retry')
        require('OBS LD 9234567800000000 1122334455667788' in logs['psram_asm64',label], 'PSRAM load data')
        edges = [(int(t),int(v)) for t,v in re.findall(r'^OBS TX (\d+) (\d)$',logs['uart_tx_probe',label],re.M)]
        require(edges and [(t-edges[0][0],v) for t,v in edges] ==
                [(0,0),(16,1),(32,0),(112,1),(128,0),(144,1)],'UART bits for A')
        require(re.search(r'OBS VGA bad=0 frames=[1-9]\d*',logs['vga_fill',label]), 'VGA raster '+label)
        rolling = re.findall(r'OBS G ([0-9a-f]{4}) ([0-9a-f]{8}) ([0-9a-f]{16})',logs['gpio_demo',label])
        for i in range(9):
            phase = i%8
            digits, pins = '12345678', '9f250d9949411f01'
            require((f'{1<<i:04x}',digits[phase:]+digits[:phase],pins[phase*2:]+pins[:phase*2]) in rolling, 'GPIO '+label+str(i))
    sig('cache_soc',0,4,[0x11223344,0x55667788,0xaabbccdd])
    sig('sram_probe',0x900,4,[0x55,0xaa,0x55aa])
    sig('memtest_soc',0,8,[0,0x4d45534d])
    sig('flash_data_probe',0xa00,4,[0x12,0x34,0x78563412,0x56,0x78])
    insn = (w/'npc/test_prog/build/flash_inst_probe.bin').read_bytes()
    sig('flash_inst_probe',0xa00,4,[*insn[:4],int.from_bytes(insn[:4],'little'),int.from_bytes(insn[12:16],'big')])
    sig('flash_probe',0x800,4,[0x12,0x34,0x56,0x78,0x78563412])
    sig('psram_c64',0xc00,4,[0,0x92345678,0x12345678])
    sig('psram_dt',0xc00,8,[0x1111111111111111,0xffffffffffffffff])
    sig('psram_evict',0xc00,8,[0xffff0000])
    sig('psram_lw',0xc00,4,[0x92345678,0,0x11223344])
    sig('psram_mix',0xc00,8,[0x2222222222222222]+[((0x80000004+8*i)^0x12345678)<<32 for i in range(16)])
    sig('psram_p64',0xb00,4,[0,0x92345678,0x92345678,0x12345678,0,1])
    sig('psram_probe',0xb00,8,[0x12345678,0x92345678,0x92345678,0x9234567812345678,1])
    sig('psram_wb',0xc00,4,[0xdeadbeef,0xffffffff])
    sig('regression',0x10,1,[ord('P')])
    sig('regression',0x88,8,[0xcafebabc,0xfffffffffffffffa,0xfffffffffffffff2,
        0xfffffffffffffffe,0x10000000,0xfffffffff0000000,0x41])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out', required=True, type=Path)
    for name in ['before','r45','fast']:
        p.add_argument('--'+name, type=Path)
    p.add_argument('--jobs',type=int,default=4)
    p.add_argument('--check-logs', action='store_true', help='recheck a previous output directory')
    args = p.parse_args()
    w = args.out.resolve()
    models = {}
    for k in ('before','r45','fast'):
        path = getattr(args,k)
        if not args.check_logs and path is None:
            p.error('--'+k+' is required to run simulations')
        models[k] = path.resolve() if path else None
    models.update(obs=w/'observe', fobs=w/'fast/observe')
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    if not args.check_logs:
        build(w, models)
    runs = list(jobs(w, models))
    if not args.check_logs:
        inputs = {k:old.digest(v) for k,v in models.items()}
        inputs.update({str(src.relative_to(ROOT)):old.digest(src) for src in
                       [*sources(),old.REF,HERE/'observe.h',HERE/'roll.c',PREVIOUS/'run_probes.py',PREVIOUS/'evidence.zip']})
        (w/'inputs.json').write_text(json.dumps(inputs,indent=2)+'\n')
        ordered = sorted(runs, key=lambda j:j[2].stem not in LONG)
        with ThreadPoolExecutor(args.jobs) as pool:
            list(pool.map(lambda j:old.execute(w,j), ordered))
    verify(w, runs, args.check_logs)
    print('PASS: 31 probes, 2 models, 38 observed runs, 32 historical comparisons, 7 controls, 8 rollover runs')


if __name__ == '__main__':
    main()
