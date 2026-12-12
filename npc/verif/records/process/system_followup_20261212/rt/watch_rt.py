"""Observe real D-cache replacement traffic during the same finite SDRAM boot windows."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess

from run_rt import HERE, OLD, REF, rt, image_bytes

LIMIT = {'fast': 2200000, 'r45': 13000000}


def inspect(raw, trace, wb, timing):
    text = re.sub(r'\x1b\[[0-9;]*m', '', raw)
    rt.need('SDRAMPROBE ' not in text, 'SDRAM protocol alarm')
    rt.need('difftest: ON' in text and 'difftest init end' in text and not rt.ERR.search(text), 'DIFF')
    rt.need(f't={LIMIT[timing]} reach SIM_END' in text and text.rstrip().endswith('bye ysyx!'), 'limit')
    def fields(pattern):
        matches = re.findall(pattern, text)
        rt.need(len(matches) == 1, pattern)
        return tuple(map(int, matches[0]))
    cycles, retire = fields(r'PERF\[final\]: cycles=(\d+) retire=(\d+) ')
    rt.need(cycles == LIMIT[timing]//2 - 20 and len(wb.splitlines()) == retire, 'window or retire mismatch')
    rt.ordered(trace, ['W a0004800\n', 'R 30004960\n'])
    progressed = 'W a0004808\n' in trace and 'R 30004968\n' in trace
    aw, b, early = fields(r'RTDC total_aw=(\d+) total_b=(\d+) dirty_write_without_rvalid=(\d+)')
    rows = [(int(c), row) for c, row in re.findall(r'^RTDC c=\s*(\d+) a=30004960 (.*)$', text, re.M)]
    def edges(mark):
        return [c for c, row in rows if mark in row]
    final_read = edges('R=111')
    writes = edges('AW=11:a0004160')
    responses = edges('B=11')
    rt.need(len(final_read) == 1 and writes and len(writes) == len(responses), 'incomplete target')
    rt.need(all(a < r for a, r in zip(writes, responses)), 'write response order')
    rt.need(0 <= aw-b <= 1, 'outstanding writes')
    records = re.findall(r'^RTWB (.+)$', text, re.M)
    rt.need(len(records) == 1, 'missing replacement monitor')
    monitor = {k: int(v) for k, v in re.findall(r'(\w+)=(\d+)', records[0])}
    rt.need(monitor['invalid_last'] > 0 and monitor['victims'] > 0, 'vacuous window')
    return dict(cycles=cycles, retire=retire, continued=progressed, total_aw=aw, total_b=b,
                early=early, last=final_read[0], writes=writes, responses=responses,
                data=edges('W=11'), wlast=edges('W=111'), allocated=edges('st=0020'), **monitor)


def violations(d):
    failures = []
    if not d['continued'] or d['retire'] <= 11551:
        failures.append('no progress')
    if d['early'] or d['invalid_launch'] or d['premature_sram']:
        failures.append('unqualified refill action')
    if d['error_cycles'] or d['victims'] != d['b'] + d['pending'] or \
            d['aw'] != d['b'] + d['accepted'] or d['w'] != 4*d['b'] + d['beats']:
        failures.append('replacement transaction mismatch')
    if len(d['writes']) != 1 or d['last'] >= d['writes'][0] or len(d['data']) != 4 or \
            d['wlast'] != d['data'][-1:] or d['allocated'] != [d['responses'][-1] + 1]:
        failures.append('target ordering or duplication')
    return failures


def verdict(d, timing, before):
    errors = violations(d)
    if not before:
        rt.need(not errors, f'{timing} {errors}')
    else:
        count, missing, delta = (7, 3575, 0) if timing == 'fast' else (9, 5187, 39)
        rt.need(len(d['writes']) == count and max(d['writes']) < d['last'] and
                d['early'] == missing and d['responses'][-1] == d['last'] + delta, 'old signature')
        rt.need('target ordering or duplication' in errors and 'unqualified refill action' in errors and
                ('no progress' in errors) == (timing == 'fast'), 'wrong set of negative controls')
    return errors


def build_and_run(src, root, timing, before, images):
    out = root/timing
    out.mkdir()
    exe = out/'ysyxSoCFull'
    perf = str(int(timing == 'r45'))
    bind = [OLD/'sdram_watch.sv', HERE/'replacement_check.sv']
    make = ['make', '-C', str(src), 'BUILD_DIR='+str(out), 'DIFF=1', 'PERF='+perf,
            'PERF_R45='+perf, 'WITH_SDL=0', 'WITH_TRACE=0',
            'VERILATOR=verilator -j 3 '+' '.join(map(str, bind)), str(exe)]
    with (out/'build.log').open('xb') as f:
        subprocess.run(make, check=True, timeout=300, stdout=f, stderr=subprocess.STDOUT,
                       env=dict(os.environ, NPC_HOME=str(src), CCACHE_DIR=str(root/'ccache')))
    img = out/'sdram.bin'
    img.write_bytes(image_bytes('sdram', images))
    rt.need(rt.digest(rt.REF) == REF, 'REF identity')
    env = dict(os.environ, SIM_END=str(LIMIT[timing]), RETIRE_TRACE='retire', CACHESIM_TRACE='access',
               WAVE_ON='0')
    env.pop('PERF_CTR_TRACE', None)
    log = out/'run.log'
    with log.open('xb') as f:
        proc = subprocess.run([exe, img, rt.REF], cwd=out, env=env, stdout=f,
                              stderr=subprocess.STDOUT, timeout=300)
    rt.need(proc.returncode == 3, f'unexpected rc={proc.returncode}')
    files = [src/'vsrc/ysyx_22040750.v', *bind, exe, img, rt.REF, log, out/'access', out/'retire']
    info = {f.name: rt.digest(f) for f in files}
    data = inspect(log.read_text(), (out/'access').read_text(), (out/'retire').read_text(), timing)
    print(root.name, timing, data, flush=True)
    errors = verdict(data, timing, before)
    (out/'result.json').write_text(json.dumps(dict(before=before, timing=timing, hashes=info,
                                                   rc=proc.returncode, metrics=data,
                                                   violations=errors), indent=2)+'\n')


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('source', type=Path, help='model build copy of npc')
    cli.add_argument('dest', type=Path)
    cli.add_argument('--before', action='store_true', help='require the two old failures')
    cli.add_argument('--images', type=Path, default=HERE/'evidence')
    args = cli.parse_args()
    dest = args.dest.resolve()
    dest.mkdir(parents=True)
    shutil.copytree(args.source, dest/'npc', ignore=shutil.ignore_patterns('build', '.git', '__pycache__'))
    for timing in LIMIT:
        build_and_run(dest/'npc', dest, timing, args.before, args.images)
