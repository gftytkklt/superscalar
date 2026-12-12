"""Check what the shipped BSP exposes at runtime. Work in a fresh guest copy."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess

from run_rt import HERE, REF, rt


def api_check(raw):
    clean = re.sub(r'\x1b\[[0-9;]*m', '', raw)
    serial = rt.serial_view(raw)
    rt.need(not rt.ERR.search(clean) and 'reach SIM_END' not in clean and 'SDRAMPROBE ' not in clean and
            'Memory block wrong:' not in serial, 'guest error')
    rt.ordered(clean, ['difftest: ON', 'init difftest at port 0', 'difftest init end'])
    rt.ordered(serial, ['total utest testcase num: (0)', 'msh />apiproof', 'Cannot find a RTC device!',
                        'RTAPI uart=1 rtc=0 gettimeofday=-1 errno=22 timestamp=0',
                        'RTAPI root=0 dev=1 open_root=-2 utest_bytes=0 heap_ok=1'])
    rt.need(sorted(re.findall(r'^PERF-CHECK OK (\w+)', clean, re.M)) == ['cat_sum', 'fetch', 'pipeline'],
            'performance checks')
    matches = [int(x, 16) for x in re.findall(r'HIT GOOD TRAP at pc = (0x\w+)', clean)]
    rt.need(len(matches) == 2 and matches[0] == matches[1] and 'nemu: HIT GOOD TRAP' in clean and
            re.search(r'^\d+: HIT GOOD TRAP', clean, re.M), 'terminal PC')
    return dict(pc=hex(matches[0]), observations=re.findall(r'^RTAPI .*', serial, re.M))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('model', type=Path)
    parser.add_argument('work', type=Path)
    parser.add_argument('--image', type=Path, help='reuse a previously built API image')
    a = parser.parse_args()
    model, work = a.model.resolve(), a.work.resolve()
    work.mkdir(parents=True)
    image = a.image.resolve() if a.image else build(work)
    run(model, work, image)


def build(work):
    image = rt.build('psram', work)
    bsp = work/'rt/bsp/abstract-machine'
    uart = bsp/'src/uart.c'
    source = uart.read_text()
    line, = [s for s in source.splitlines() if 'static const char *p =' in s]
    uart.write_text(source.replace(line, '  static const char *p = "apiproof\\n";'))
    shutil.copyfile(HERE/'check_api.c', bsp/'src/check_api.c')
    env = dict(os.environ, AM_HOME=str(work/'abstract-machine'), NEMU_HOME=str(work/'nemu'),
               NPC_HOME=str(work/'npc'), CCACHE_DISABLE='1', BOOT_S='riscv/npc/start_fsbl.S',
               LDS=str(work/'abstract-machine/scripts/linker-psram-ssbl.ld'))
    with (work/'api-build.log').open('xb') as f:
        subprocess.run(['make', '-j4', 'ARCH=riscv64-npc', 'WITH_SDL=0', 'git_commit=', 'image'],
                       stdout=f, stderr=subprocess.STDOUT, cwd=bsp, env=env, check=True, timeout=180)
    return image


def run(model, work, image):
    rt.need(rt.digest(rt.REF) == REF, 'REF')
    logfile = work/'run.log'
    with logfile.open('xb') as f:
        run = subprocess.run([model, image, rt.REF], cwd=work, env=dict(os.environ, SIM_END='700000000'),
                             stdout=f, stderr=subprocess.STDOUT, timeout=2400)
    rt.need(run.returncode == 0, f'API guest rc={run.returncode}')
    data = api_check(logfile.read_bytes().decode())
    data.update(image=rt.digest(image), model=rt.digest(model), ref=REF,
                log=rt.digest(logfile), rc=run.returncode)
    print(data)
    (work/'result.json').write_text(json.dumps(data, indent=2)+'\n')


if __name__ == '__main__':
    main()
