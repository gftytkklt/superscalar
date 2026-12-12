#!/usr/bin/env python3
"""Build in a temporary directory and check model, sweep and area front end."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

src = Path(__file__).resolve().parent
env = dict(os.environ, CCACHE_DISABLE="1")


def run(*args, reject=False):
    result = subprocess.run(args, capture_output=True, text=True, env=env, timeout=30)
    expected = (2 if args[0] == sys.executable else 1) if reject else 0
    if result.returncode != expected or (reject and (not result.stderr or result.stdout)):
        raise RuntimeError(f"{args}: exit {result.returncode}\n{result.stdout}\n{result.stderr}")
    return result.stdout


def check(condition, label):
    if not condition:
        raise RuntimeError(label)


def test_cachesim(tmp_path):
    tmp = tmp_path
    build = ['g++', '-std=c++17', '-O2', '-Wall', '-Wextra', '-Werror',
             '-I', src, src/'cachesim.cpp']
    exe, trace = tmp/'cachesim', tmp/'sample'
    run(*build, src/'main.cpp', '-o', exe)
    fixture = tmp/'victim.cpp'
    fixture.write_text('''
#include "cachesim.h"
#include <cassert>
#include <stdexcept>
using namespace ysyx;
int main() {
  CacheParams p(32,64,2,false);
  Cache c(p);
  std::vector<Access> tr = {
    {OP_WRITE,0x80000000}, {OP_WRITE,0x80000800}, {OP_READ,0x30000000},
    {OP_READ,0x30000004}, {OP_READ,0x0f000000}
  };
  auto cycles = replay(c,tr);
  assert(c.misses()==3 && c.hits()==1 && c.wb_cycles()==167);
  assert(c.refill_cycles()==2289 && c.mmio_cycles()==8);
  assert(cycles==2466 && cycles==c.stall_cycles()+c.direct_cycles());
  for (auto bad : {CacheParams(48), CacheParams(32,3), CacheParams(32,64,0)}) {
    try { Cache reject(bad); return 1; } catch(const std::invalid_argument&) {}
  }
}
''')
    run(*build, fixture, '-o', tmp/'victim')
    run(tmp/'victim')
    for bad in ('', 'F', 'F -1', 'W 100000000', 'X 0', 'F a\nR 0x', 'R 0 extra', 'W 1zz'):
        trace.write_text(bad)
        run(exe, trace, reject=True)
    trace.write_text('F 30000000\nF 30000020\nW 80000000\nW 80000800\nR 30000000\n')
    pair = ['--i', 'sram=4', '--d', 'sram=4']
    bad_args = [
        ['--unknown'], ['--cal', '--cal'], ['--set', '0:1,2,3'], ['--total'], ['--total', '2x'],
        ['--total', '1'], ['--total', '-1'], ['--total', '4294967298'], ['--i', 'sram=4'],
        [*pair, '--tsv'], [*pair, '--total', '6'], ['--d', 'sram=4', '--i', 'sram=4:sram=4'],
        ['--i', 'sram=3:blk=48:ways=1', '--d', 'sram=5:blk=16:ways=5'],
        ['--i', 'sram=4:blk=32:ways=2x', '--d', 'sram=4'],
    ]
    for args in bad_args:
        run(exe, trace, *args, reject=True)
    check('TMT(refill+wb+mmio)=5074' in run(exe, trace, *pair), 'victim cost')
    check('TMT(refill+wb+mmio)=17587' in run(exe, trace, *pair, '--cal'), 'calibrated cost')
    files = []
    for total, count in [(4,6), (6,15), (8,21), (10,33), (12,42), (16,58), (24,103)]:
        args = [exe, trace, '--total', str(total), '--cal']
        data = run(*args, '--tsv')
        lines = data.splitlines()
        check(len(lines) == count, (total, len(lines)))
        check('TMT=17587 p_mem=0.7500' in run(*args).splitlines()[0], 'fixed baseline')
        for line in lines:
            tag, t, i, d, ib, iw, db, dw, ih, dh, tmt = line.split('\t')
            check(tag == 'TSV' and total == int(t) == int(i)+int(d), line)
            for n, b, w in [(i,ib,iw), (d,db,dw)]:
                check(int(b)*int(w) == 16*int(n) and int(b).bit_count()==1, line)
        files.append(tmp/f'{total}.tsv')
        files[-1].write_text(data)
    area = [sys.executable, src/'dse_area.py']
    report = run(*area, *files)
    check('56,608.71' in report and '17,587' in report, 'area model')
    run(*area, files[0], reject=True)
    run(*area, files[2], files[2], reject=True)
    bad = tmp/'bad.tsv'
    for row in ('', 'bad row', 'TSV\t8\t3\t5\t48\t1\t16\t5\t90\t95\t10',
                'TSV\t8\t2\t4\t32\t1\t32\t2\t90\t95\t10',
                'TSV\t4\t2\t2\t32\t1\t32\t1\tnan\t95\t10',
                'TSV\t4\t2\t2\t32\t1\t32\t1\t90\t95\t0'):
        bad.write_text(row)
        run(*area, files[2], bad, reject=True)
    print('PASS: victim/replay, single-point costs, 278 candidates and fixed baseline, '
          'area estimate, 8 trace + 14 option + 8 area rejections')


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as work:
        test_cachesim(Path(work))
