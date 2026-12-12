"""Verify the RT-Thread capture, including rejection of both old D-cache behaviors."""
import argparse
import gzip
from hashlib import sha256
import json
import re
from pathlib import Path

from run_rt import HERE, OLD, REF, IMAGES, image_bytes, result, rt
from api_rt import api_check
from watch_rt import inspect, verdict

PREVIOUS = '176c6639cdbd0413535d4e489999891bd1956b06483ee690392a2f4ad8305531'


def load(path, digest, binary=False):
    data = path.read_bytes() if path.exists() else gzip.decompress(Path(str(path)+'.gz').read_bytes())
    rt.need(sha256(data).hexdigest() == digest, f'hash mismatch {path}')
    return data if binary else data.decode()


def receipt(folder, expected):
    meta = json.loads((folder/'result.json').read_text())
    for k, value in expected.items():
        rt.need(meta[k] == value, f'{folder} {k}')
    return meta


def sources(folder):
    src = folder/'npc'
    if src.is_dir():
        return {str(p.relative_to(src)): rt.digest(p) for p in src.rglob('*')
                if p.is_file() and '__pycache__' not in p.parts}
    rows = (folder/'source.sha256').read_text().splitlines()
    return {name: digest for digest, name in (row.split('  ', 1) for row in rows)}


def check_sources(root, images, revisions):
    old, new, final = (sources(root/p) for p in ('before', 'after', 'final/after'))
    core = 'vsrc/ysyx_22040750.v'
    vga = 'ysyxSoC/perip/vga/vga_top_apb.v'
    probe = 'verif/perf/sdramprobe.sv'
    rt.need(old[core] == revisions['before'] and new[core] == revisions['after'], 'watch source')
    rt.need(old.keys() == new.keys() == final.keys(), 'different source sets')
    rt.need({p for p in old if old[p] != new[p]} == {core, vga}, 'unexpected first change')
    rt.need({p for p in new if new[p] != final[p]} == {probe}, 'probe comparison not isolated')
    for path in (core, vga, probe):
        load(images/'prior'/Path(path).name, old[path], binary=True)
    print('source sets checked, only sdramprobe.sv changed between the two repaired builds')


def reject(fn, *args):
    try:
        fn(*args)
    except ValueError:
        return
    raise ValueError(f'false positive in {fn.__name__}')


def check_model(root, mode):
    models = set()
    for kind, digest in IMAGES.items():
        folder = root/mode/kind
        meta = receipt(folder, dict(case=kind, ref=REF, image=digest, rc=0 if kind == 'sync' else -15))
        models.add(meta['model'])
        text = load(folder/'run.log', meta['log'])
        serial, metrics = result(kind, text)
        rt.need(load(folder/'serial.txt', meta['serial']) == serial, kind+' serial')
        rt.need(all(meta[k] == v for k, v in metrics.items()), kind+' result')
        print(mode, kind, metrics)
        if kind == 'sync':
            reject(result, kind, text.replace('HIT GOOD TRAP', 'HIT BAD TRAP'))
            reject(result, kind, text.replace('RT SYNC PASS count=8', 'RT SYNC PASS count=7'))
        else:
            reject(result, kind, text[:text.rindex('msh />')] if 'msh />' in text else text[:0])
            reject(result, kind, text + '\n[SIM] reach SIM_END\n')
            reject(result, kind, text.replace('difftest init end', 'difftest disabled'))
    folder = root / ('api' if mode == 'fast' else 'api-r45')
    api = receipt(folder, dict(ref=REF, rc=0))
    models.add(api['model'])
    text = load(folder/'run.log', api['log'])
    observed = api_check(text)
    rt.need(all(api[k] == v for k, v in observed.items()), 'API observations')
    reject(api_check, text + '\nMemory block wrong:\n')
    reject(api_check, text.replace('errno=22', 'errno=0'))
    rt.need(len(models) == 1, 'changed model during suite')
    print(mode, 'API', observed)
    return models.pop(), api['image']


def check_watch(root, phase, mode):
    path = root/phase/mode
    before = phase == 'before'
    meta = receipt(path, dict(timing=mode, before=before, rc=3))
    hashes = meta['hashes']
    for key, expected in [('sdram.bin', IMAGES['sdram']), ('riscv64-nemu-interpreter-so', REF),
                          ('sdram_watch.sv', rt.digest(OLD/'sdram_watch.sv')),
                          ('replacement_check.sv', rt.digest(HERE/'replacement_check.sv'))]:
        rt.need(hashes[key] == expected, f'{path} {key} identity')
    inputs = [load(path/k, hashes[k]) for k in ('run.log', 'access', 'retire')]
    data = inspect(*inputs, mode)
    failures = verdict(data, mode, before)
    rt.need(data == meta['metrics'] and failures == meta['violations'], f'{path} counters')
    if before:
        reject(verdict, data, mode, False)
    else:
        rt.need(not data['pending'] and data['total_aw'] == data['total_b'], f'{path} incomplete window')
        reject(verdict, dict(data, writes=data['writes']*2), mode, False)
        reject(verdict, dict(data, w=data['w']-1), mode, False)
    print(phase, mode, 'AW', len(data['writes']), 'unqualified', data['early'],
          'victims', data['victims'], 'WB', data['retire'], 'rejected' if failures else 'pass')
    return hashes['ysyx_22040750.v']


def check_base_writes(text, image, final):
    # SDRAM .text VMA 0xa0000000, LMA 0x30000158. BASE W reports byte offsets.
    expected = {a: (int.from_bytes(image[0x158+a:0x15c+a], 'little'), 15, int(a % 32 == 28))
                for a in range(0, 0x4000, 4)}
    writes = re.findall(r'BASE W: addr=0x([0-9a-f]+) data=0x([0-9a-f]+) strb=([01]{4}) last=([01])', text)
    seen = {int(a, 16): (int(d, 16), int(m, 2), int(last)) for a, d, m, last in writes}
    rt.need(len(writes) == len(seen) == 4096, 'duplicate or missing BASE W records')
    rt.need(all(seen[a] == expected[a] for a in seen.keys() & expected.keys()), 'data/strobe/last mismatch')
    if final:
        rt.need(seen == expected, 'incomplete base range')
        # The D-cache monitor is capped at 20,000 beats. Compare every captured
        # 64-bit beat for this range, without claiming that it covers all 16 KiB.
        words = []
        for a, d, m, last in re.findall(r'DCW: addr=0x(\w+) data=0x(\w+) strb=(\w+) last=([01])', text):
            base = int(a, 16) - 0xa0000000
            if 0 <= base < 0x4000:
                for half in (0, 1):
                    words.append((base+4*half, ((int(d, 16) >> (32*half)) & 0xffffffff,
                                                (int(m, 16) >> (4*half)) & 15, half*int(last))))
        rt.need(len(words) == 3664 and words == list(seen.items())[:len(words)], 'D-cache vs BASE W')
    else:
        rt.need(0 not in seen and len(seen.keys()-expected.keys()) == 55, 'old range bug changed')
    return len(seen.keys() & expected.keys())


def compare_probes(root, mode, images):
    cohorts = []
    for base in (root, root/'final'):
        path = base/mode/'sdram'
        meta = receipt(path, dict(image=IMAGES['sdram'], ref=REF, rc=-15, commands=11))
        text = load(path/'run.log', meta['log'])
        serial, metrics = result('sdram', text)
        rt.need(load(path/'serial.txt', meta['serial']) == serial, 'SDRAM UART')
        rt.need(all(meta[k] == v for k, v in metrics.items()), 'recorded SDRAM metrics')
        reject(result, 'sdram', text + '\nSDRAMPROBE RD-MISMATCH\n')
        valid = check_base_writes(text, image_bytes('sdram', images), base != root)
        print(mode, base.name, 'BASE W checked', valid, 'of 4096')
        snaps = re.findall(r'PERF\[snap @ [^\n]+', text)
        cohorts.append((meta['model'], serial, snaps))
    a, b = cohorts
    rt.need(a[0] != b[0] and a[1] == b[1], 'probe comparison')
    n = min(len(a[2]), len(b[2]))
    rt.need(n >= {'fast': 7, 'r45': 35}[mode] and a[2][:n] == b[2][:n], 'counter comparison')
    rt.need(check_watch(root/'final', 'after', mode) == check_watch(root, 'after', mode),
            'different core revisions')
    old, new = [receipt(r/'after'/mode, {}) for r in (root, root/'final')]
    rt.need(old['metrics'] == new['metrics'] and
            all(old['hashes'][k] == new['hashes'][k] for k in ('access', 'retire')), 'bind mismatch')
    print(mode, n, 'common snapshots, UART and bind traces identical, no SDRAMPROBE alarms')


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--root', type=Path, default=HERE/'evidence')
    cli.add_argument('--images', type=Path, default=HERE/'evidence')
    opts = cli.parse_args()
    for name in IMAGES:
        image_bytes(name, opts.images)
    revisions = {}
    for phase in ('before', 'after'):
        hashes = {check_watch(opts.root, phase, timing) for timing in ('fast', 'r45')}
        rt.need(len(hashes) == 1, 'watch variants use different RTL revisions')
        revisions[phase] = hashes.pop()
    rt.need(revisions['before'] == PREVIOUS != revisions['after'], 'incorrect controls')
    check_sources(opts.root, opts.images, revisions)
    fast, api = check_model(opts.root, 'fast')
    delayed, api2 = check_model(opts.root, 'r45')
    rt.need(fast != delayed and api == api2, 'expected distinct models on the same API guest')
    image = opts.root/'api/rt/bsp/abstract-machine/build/rtthread-riscv64-npc.bin'
    load(image if image.exists() else opts.images/'images/api.bin', api, binary=True)
    for mode in ('fast', 'r45'):
        compare_probes(opts.root, mode, opts.images)
    print('RT checks passed including rejection of stale behavior and malformed captures')


if __name__ == '__main__':
    main()
