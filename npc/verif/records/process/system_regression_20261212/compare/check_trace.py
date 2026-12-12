"""Replay four diagnostic logs. By default a repeated write is a real failure."""
import argparse
import gzip
import json
from pathlib import Path
import re


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def read(folder):
    path=folder/'sdram.log'
    raw=path.read_bytes() if path.is_file() else gzip.decompress((folder/'sdram.log.gz').read_bytes())
    text=re.sub(r'\x1b\[[0-9;]*m','',raw.decode())
    meta=json.loads((folder/'sdram.json').read_text())
    identity=json.loads((folder/'inputs.json').read_text())
    require(meta['rc']==3 and 'reach SIM_END' in text and text.rstrip().endswith('bye ysyx!'),
            'unexpected end')
    require(text.count('difftest: ON')==1 and text.count('difftest init end')==1 and
            not re.search('ABORT|BAD TRAP|%Error|does not match|finish requested',text),'DIFF')
    def one(expr):
        matches=re.findall(expr,text)
        require(len(matches)==1,expr)
        return tuple(map(int,matches[0]))
    aw,b,early=one(r'RTDC total_aw=(\d+) total_b=(\d+) dirty_write_without_rvalid=(\d+)')
    cycles,wb=one(r'PERF\[final\]: cycles=(\d+) retire=(\d+) ')
    rows=[(int(c),row) for c,row in re.findall(r'^RTDC c=\s*(\d+) a=30004960 (.*)$',text,re.M)]
    def where(mark):
        return [c for c,row in rows if mark in row]
    last=where("R=111")
    addr=where("AW=11:a0004160")
    response=where("B=11")
    require(len(last)==1 and len(addr)==len(response)>0 and
            all(a<s for a,s in zip(addr,response)), 'incomplete handshake evidence')
    require(aw>=len(addr) and 0<=aw-b<=1, 'unexpected outstanding writes')
    return dict(cycles=cycles,wb=wb,early=early,total_aw=aw,total_b=b,addr=addr,
                last=last[0],response=response,image=meta['image'],**identity)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path,nargs='?',default=Path(__file__).resolve().parent/'evidence')
    parser.add_argument('--reproduce',action='store_true')
    args=parser.parse_args()
    results={}
    for suffix in ('','-r45'):
        for design in ('current','gated'):
            name='watch-'+design+suffix
            item=read(args.root/name)
            results[name]=item
            print(name,*(f'{k}={v}' for k,v in item.items() if k in
                         ('cycles','wb','early','total_aw','total_b','addr','last','response')))
            require((design=='current')==(item['before']==item['during']), 'source identity')
        a,b=(results['watch-'+k+suffix] for k in ('current','gated'))
        require(a['cycles']==b['cycles'],'duration differs')
    for key in ('ref','image','before'):
        require(len({item[key] for item in results.values()})==1, 'changed '+key)
    require(results['watch-gated']['during']==results['watch-gated-r45']['during'],'different diagnostics')
    failures=set()
    for name,item in results.items():
        if item['early'] or len(item['addr'])!=1 or item['addr'][0]<=item['last']:
            failures.add(name)
    if args.reproduce:
        require(failures=={'watch-current','watch-current-r45'},'unexpected failure set')
        for suffix,n in [('',7),('-r45',9)]:
            a=results['watch-current'+suffix]
            require(len(a['addr'])==n and a['addr'][-1]<a['last'] and
                    a['response'][-1]-a['last']==(39 if suffix else 0),'unexpected timing')
        require(results['watch-current']['wb']==11551<results['watch-gated']['wb'],'progress control')
        print('Recorded failures reproduced, two temporary controls clear.')
        return 0
    return int(bool(failures))


if __name__=='__main__':
    raise SystemExit(main())
