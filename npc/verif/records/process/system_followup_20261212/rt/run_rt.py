"""Run the archived RT-Thread images on one model or replay captured results."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import gzip
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
OLD = HERE.parent.parent / 'system_regression_20261212' / 'rt'
sys.path.insert(0, str(OLD))
import rt_regress as rt

IMAGES = {
    'psram': 'cffb9fa1d07314f9a2c26d14133e8aa866d12db913b9e20e76a1e926cc63988e',
    'sdram': 'f1444c11eaec3fdda0259bea7b93b7ef3f6dbf6a7d84a6d5b8738c78d8bec5c6',
    'sync': 'ec4e61a040caf55f94162b5d80f429bc05b355f5746eb3be1ea4129e61437f23',
}
UART = {
    'psram': 'a9a9bfadf70b9f7558d024d20c1cc2f90ccae65c03fa78a3ace026f9bec77bf1',
    'sdram': '50ca24404ec36ec14b435c6896cf31b1282f4dd4905b0fd6a0e05f6be3b220ec',
}
REF = 'e43d0863c43980ec1dcdeabfbee193aa97f575b747af452d8c30b80ecf74c972'
SNAP = re.compile(r'PERF\[snap [^\n]*?\]: cycles=(\d+).*? retire=(\d+)')
PROMPT = re.compile(r"mainargs = ''\.\s*msh />")
LIMIT = 1500000000


def image_bytes(kind, folder):
    data = gzip.decompress((folder / 'images' / (kind+'.bin.gz')).read_bytes())
    rt.need(sha256(data).hexdigest() == IMAGES[kind], kind+' image identity')
    return data


def result(kind, raw):
    rt.need('SDRAMPROBE ' not in raw, 'SDRAM protocol probe failure')
    output = rt.check(kind, raw)
    rt.need('Memory block wrong:' not in output, 'memcheck reported a bad block')
    if kind == 'sync':
        count = re.findall(r'PERF\[ebreak\]: cycles=(\d+) retire=(\d+)', raw)
        rt.need(len(count) == 1 and 'bye ysyx!' in raw, 'missing ebreak or finalization')
        cycles, wb = map(int, count[0])
        clean = re.sub(r'\x1b\[[0-9;]*m', '', raw)
        pc = re.findall(r'HIT GOOD TRAP at pc = (0x[0-9a-fA-F]+)', clean)
        rt.need(len(pc) == 2 and all(int(a, 16) == 0x800200a4 for a in pc), 'sync exit PC')
        return output, dict(ebreak_cycle=cycles, wb=wb, pc=hex(int(pc[0], 16)))
    rt.need(PROMPT.search(output), 'no return to msh')
    rt.need(re.findall(r'msh />([a-z_]+)\n', output) == list(rt.CMDS), 'wrong command list')
    rt.ordered(output, ['total utest testcase num: (0)', 'msh />date', 'Cannot find a RTC device!',
                        'msh />pwd\n/\n', 'msh />ls\nNo such directory\n', 'msh />memcheck',
                        'msh />utest_list', 'msh />am_hello', 'Hello, AbstractMachine!'])
    rt.need(sha256(output.encode()).hexdigest() == UART[kind], kind+' UART differs from original')
    snaps = SNAP.findall(raw)
    rt.need(snaps, 'missing performance snapshots')
    cycles, wb = map(int, snaps[-1])
    return output, dict(last_snap_cycle=cycles, last_snap_wb=wb, commands=len(rt.CMDS))


def run_case(kind, out, exe, images, timeout):
    out.mkdir(parents=True)
    image = out / (kind+'.bin')
    image.write_bytes(image_bytes(kind, images))
    meta = dict(case=kind, model=rt.digest(exe), image=rt.digest(image), ref=rt.digest(rt.REF),
                timeout=timeout, limit=LIMIT)
    rt.need(meta['ref'] == REF, 'REF identity')
    env = dict(os.environ, SIM_END=str(LIMIT), WAVE_ON='0')
    for key in ('CACHESIM_TRACE', 'PERF_CTR_TRACE', 'RETIRE_TRACE'):
        env.pop(key, None)
    log = out / 'run.log'
    print('start', out, meta, flush=True)
    start = time.monotonic()
    with log.open('xb') as f:
        proc = subprocess.Popen([exe, image, rt.REF], cwd=out, env=env,
                                stdout=f, stderr=subprocess.STDOUT)
        try:
            size = -1
            reached_prompt = False
            while proc.poll() is None:
                if time.monotonic() - start > timeout:
                    raise TimeoutError(log)
                # Probe bursts can exceed 64 KiB and interrupt even a CR/LF pair.
                # Recheck the complete capture whenever it grows, without newline translation.
                if log.stat().st_size != size:
                    data = log.read_bytes()
                    size = len(data)
                    raw = data.decode(errors='replace')
                    rt.need(not rt.ERR.search(raw), f'simulator failure in {log}')
                    snaps = SNAP.findall(raw)
                    if len(snaps) >= 3 and snaps[-1][1] == snaps[-3][1]:
                        raise ValueError(f'no retirement in {snaps[-3:]}')
                    if kind != 'sync' and PROMPT.search(rt.serial_view(raw)):
                        rt.check(kind, raw)
                        reached_prompt = True
                        proc.terminate()
                        break
                time.sleep(2)
            rc = proc.wait(timeout=15)
            rt.need(kind == 'sync' or reached_prompt, 'unexpected shell exit')
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
    meta.update(rc=rc, seconds=round(time.monotonic()-start, 2))
    rt.need(rc == (0 if kind == 'sync' else -signal.SIGTERM), f'unexpected stop {rc}')
    raw = log.read_bytes()
    output, metrics = result(kind, raw.decode(errors='replace'))
    (out / 'serial.txt').write_text(output)
    rt.need(meta['model'] == rt.digest(exe), 'model changed during run')
    meta.update(metrics, serial=sha256(output.encode()).hexdigest(), log=sha256(raw).hexdigest())
    (out / 'result.json').write_text(json.dumps(meta, indent=2)+'\n')
    print('done', out, meta, flush=True)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('model', type=Path)
    cli.add_argument('dest', type=Path)
    cli.add_argument('--images', type=Path, default=HERE/'evidence')
    cli.add_argument('--timeout', type=int, default=5400)
    cli.add_argument('--cases', choices=list(IMAGES), nargs='+', default=['sdram', 'psram', 'sync'])
    a = cli.parse_args()
    with ThreadPoolExecutor(max_workers=3) as pool:
        tasks = [pool.submit(run_case, c, a.dest.resolve()/c, a.model.resolve(), a.images, a.timeout)
                 for c in a.cases]
        for task in tasks:
            task.result()


if __name__ == '__main__':
    main()
