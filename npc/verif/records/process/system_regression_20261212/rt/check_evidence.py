"""Audit this RT capture offline. Reproducing a failure is not a passing RT run."""
import argparse
import gzip
from hashlib import sha256
import json
import re

from rt_regress import HERE, CMDS, ERR, check, need, ordered, serial_view

ROOT = HERE / 'evidence'


def read(name):
    path = ROOT / name
    if name.endswith('.gz'):
        return gzip.decompress(path.read_bytes()).decode()
    return path.read_bytes().decode()


def meta(name):
    return json.loads(read(name + '.json'))


def check_guests():
    for kind in ('sync', 'clock', 'apps'):
        check(kind, read(kind + '.log'))
        check(kind, read('cli-' + kind + '.log'))
        receipt = meta('cli-' + kind)
        need(receipt['current']['rc'] == 0 and receipt['current']['stop'] == 'natural', kind)
        need(receipt['sha256'] == meta('objects')['cli-' + kind + '.bin'], kind + ' image')
        print(kind, 'two GOOD runs')


def check_boot():
    for label in ('psram-new', 'psram-base', 'psram-final', 'sdram-retry'):
        serial = check(label.split('-')[0], read(label + '.log.gz'))
        need(serial == read(label + '.serial'), label + ' UART capture')
        result = meta(label)
        if label == 'psram-new':
            need(result['rc'] == 124, 'original R45 sampling limit')
        else:
            need(result['rc'] == -15 and result['stop'] == 'after-am_hello-prompt', label)
            captured = serial
            if label == 'sdram-retry':
                captured = read(label + '.original.serial')
                need(captured.replace('main\n\n[0xa2041b98', 'main\n[0xa2041b98') == serial,
                     'SDRAM text vs byte decoding')
            need(sha256(captured.encode()).hexdigest() == result['serial_sha256'], label + ' digest')
        if label.startswith('psram'):
            need(serial == read('psram-new.serial'), 'PSRAM UART mismatch')
        print(label, '11 commands and final prompt')
    short = read('sdram-new.log.gz')
    need(meta('sdram-new')['rc'] == 124 and not ERR.search(short), 'SDRAM first sample')
    ordered(serial_view(short), ['msh />' + name for name in CMDS[:-1]])
    need('Hello, AbstractMachine!' not in short, 'SDRAM first sample must remain partial')
    for kind, pc in [('psram', '8002053c'), ('sdram', 'a002053c')]:
        data = read(kind + '-old.log.gz')
        need('DIFF ABORT' in data and ('at pc = 0x' + pc) in data and
             'reg a0 does not match! ref: a00000088, dut: a00001888' in data and
             meta(kind + '-old')['rc'] == 0, 'obsolete binary ' + kind)
    print('obsolete backup', 'two DIFF failures with rc=0')


def check_stall():
    access = read('probe.final.cache.gz')
    need(len(access.splitlines()) == 18476 and access == read('probe.base.cache.gz'), 'cache trace')
    need(access.endswith('R 30004960\n'), 'final read')
    wb = read('probe.final.wb.gz')
    need(len(wb.splitlines()) == 11551 and wb.endswith('F 30000070\n'), 'last WB')
    for tag, rc in [('base', 0), ('final', 3)]:
        log = read(f'probe.{tag}.log.gz')
        need(int(read(f'probe.{tag}.rc.gz')) == rc and 't=12000000 reach SIM_END' in log and
             'difftest init end' in log and not ERR.search(log), 'short window ' + tag)
        snaps = re.findall(r'cycles=(\d+).*?retire=(\d+)', read('sdram-' + tag + '.log.gz'))
        need(len(snaps) >= 20 and all(n == '11551' for _, n in snaps), 'long window ' + tag)
        print('direct SDRAM', tag, 'retire=11551 through cycle', snaps[-1][0])
    old, new = [read(f'probe.{tag}.csv.gz').splitlines()[1:] for tag in ('base', 'final')]
    need(len(new) == len(old) == 59, 'counter sample length')
    for a, b in zip(old, new):
        c0, *s0 = a.split(',')
        c1, *s1 = b.split(',')
        need(int(c0) + 1 == int(c1) and s0 == s1, 'counter mismatch')
    need(len({row.split(',', 1)[1] for row in new[7:]}) == 1, 'expected a flat counter trace')
    trace = read('current-bind.watch.log.gz')
    need(trace == read('base-bind.watch.log.gz'), 'old vs current handshake log')
    print('matched handshakes', sha256(trace.encode()).hexdigest())
    for tag, count, cycle_r, cycle_b, early in [('current', 7, 764692, 764692, 3575),
                                               ('r45', 9, 5283048, 5283087, 5187)]:
        obs = read(tag + '-bind.watch.log.gz')
        rows = {int(n): signals for n, signals in re.findall(r'^RTDC c= *(\d+) a=30004960 (.*)', obs, re.M)}
        aw = [k for k, row in rows.items() if 'AW=11:a0004160' in row]
        need(len(aw) == count and all(k < cycle_r and 'R=011' in rows[k] for k in aw), tag + ' AW')
        need('done=1' in rows[cycle_r] and 'R=111' in rows[cycle_r], tag + ' R')
        need('B=11' in rows[cycle_b] and 'pend=0' in rows[cycle_b+1], tag + ' B')
        need(f'dirty_write_without_rvalid={early}' in obs, tag + ' early write count')
        if tag == 'current':
            need('st=0010 awst=1 wst=1' in rows[max(rows)] and 'pend=0' in rows[max(rows)], 'stuck RD_WB')
        else:
            need('st=0020' in rows[cycle_b+1], 'R45 allocate')
        print(tag, f'{count} early AW to 0xa0004160, R at {cycle_r}, last B at {cycle_b}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reproduce', action='store_true', help='check this snapshot including known failures')
    args = parser.parse_args()
    check_guests()
    check_boot()
    check_stall()
    print('Known failures reproduced (direct SDRAM stall and duplicate writebacks in both timings)')
    raise SystemExit(0 if args.reproduce else 1)
