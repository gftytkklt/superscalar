#!/usr/bin/env python3
"""Compile small isolated checks using the current Verilator or Spike objects."""
import argparse
import os
from pathlib import Path
import re
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[5]
SPIKE = ROOT / 'nemu/tools/spike-diff'
IMAGE = ROOT / 'am-kernels/tests/cpu-tests/build/dummy-riscv64-npc.bin'


def execute(args, cwd, rc=0, **env):
    proc = subprocess.run(args, cwd=cwd, timeout=120, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, env=dict(os.environ, CCACHE_DISABLE='1', **env))
    text = re.sub(r'\x1b\[[0-9;]*m', '', proc.stdout.decode(errors='replace'))
    if proc.returncode != rc:
        raise RuntimeError(f'{args} returned {proc.returncode}, expected {rc}\n{text}')
    return text


def check_spike(tmp):
    # Compile just socketif against local Boost. The archived copy uses 1.74.
    includes = ['fesvr', 'riscv', 'disasm', 'customext', 'fdt', 'softfloat',
                'spike_main', 'spike_dasm', 'build']
    cc = ['g++', '-std=c++17', '-O1', '-I.', '-Irepo', '-I../../include']
    cc += [f'-Irepo/{name}' for name in includes]
    libs = [f'repo/build/lib{name}.a' for name in
            ['spike_main', 'riscv', 'disasm', 'softfloat', 'fesvr', 'fdt']]
    execute([*cc, '-c', 'repo/riscv/socketif.cc', '-o', tmp / 'socketif.o'], SPIKE)
    execute([*cc, '-g', '-fsanitize=address', '-no-pie', '-fno-omit-frame-pointer',
             HERE / 'spike_cfg.cc', tmp / 'socketif.o', *libs, '-lboost_regex',
             '-o', tmp / 'spike'], SPIKE)
    print(execute([tmp / 'spike'], tmp,
                  ASAN_OPTIONS='detect_stack_use_after_return=1:detect_leaks=0'), end='')


def check_model(tmp, obj, ref):
    inc = Path(execute(['verilator', '--getenv', 'VERILATOR_ROOT'], tmp).strip()) / 'include'
    cc = ['g++', '-std=c++17', '-O1', f'-I{ROOT}/npc/csrc/include', f'-I{obj}',
          f'-I{inc}', f'-I{inc}/vltstd']
    execute([*cc, HERE / 'check_memory.cc', ROOT / 'npc/csrc/util/memory.cpp',
             '-Wl,--wrap=fread', '-o', tmp / 'memory'], tmp)
    (tmp / 'image').write_bytes(bytes.fromhex('98 ba dc fe'))
    print(execute([tmp / 'memory', 'image'], tmp), end='')
    for case in ['flash-oob', 'mrom-oob']:
        text = execute([tmp / 'memory', case], tmp, 2)
        if 'DPI memory read outside backing store' not in text:
            raise RuntimeError(text)
        print(text, end='')

    # Inject gotFinish alongside a natural EBREAK. A successful host trap would be false.
    (tmp / 'finish.cc').write_text(
        '#include <verilated.h>\nextern "C" void __real_sim_end();\n'
        'extern "C" void __wrap_sim_end() { __real_sim_end(); Verilated::gotFinish(true); }\n')
    objs = [obj / f'{name}.o' for name in ['soctest', 'trace', 'difftest', 'memory', 'probe']]
    execute([*cc, tmp / 'finish.cc', *objs, *obj.glob('verilated*.o'),
             obj / 'VysyxSoCFull__ALL.a', '-Wl,--wrap=sim_end', '-pthread', '-ldl',
             '-o', tmp / 'finish'], tmp)
    text = execute([tmp / 'finish', IMAGE, ref], tmp, 1, SIM_END='1000000', WAVE_ON='0',
                   RETIRE_TRACE='', CACHESIM_TRACE='', PERF_CTR_TRACE='')
    if ('$finish requested by RTL' not in text or 'nemu: HIT GOOD TRAP' not in text
            or re.search(r'^\d+: HIT ', text, re.M) or 'DIFF ABORT' in text):
        raise RuntimeError(text)
    print('gotFinish + EBREAK injection PASS (REF GOOD, no host terminal, rc=1)')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('test', choices=['model', 'spike'])
    parser.add_argument('--obj', type=Path, default=ROOT / 'npc/build/obj_dir')
    parser.add_argument('--ref', type=Path, default=ROOT / 'nemu/build/riscv64-nemu-interpreter-so')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as directory:
        if args.test == 'spike':
            check_spike(Path(directory))
        else:
            check_model(Path(directory), args.obj.resolve(strict=True), args.ref.resolve(strict=True))
