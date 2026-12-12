"""Recheck the saved NVBoard terminal, SDL and framebuffer observations."""
import argparse
import json
from pathlib import Path
import tempfile
import boot_rt
import shutil
from run_board import HERE, LIMITS, SMALL, check, sha, ensure


def check_saved(folder, reproduce):
    expected = {'board-'+name: (name, limit) for name,limit in LIMITS.items()}
    expected.update({'short-'+case:(case,SMALL[case]) for case in ('h','k','v')})
    expected.update({'old-'+case:(case,SMALL[case]) for case in ('fill','k')})
    expected['receiver-control']=('fill',SMALL['fill'])
    items=json.loads((folder/'results.json').read_text())
    ensure(len(items)==len(expected) and set(x['test'] for x in items)==set(expected),'incomplete results')
    by_name={x['test']:x for x in items}
    ensure(len(set(by_name[t]['image'] for t in ('board-fill','old-fill','receiver-control')))==1,
           'control payload changed')
    ensure(by_name['board-fill']['frame_sha256']==by_name['old-fill']['frame_sha256'],'old/new pixels changed')
    ensure(by_name['board-shell']['image']==by_name['board-rt']['image'],'RT payload changed')
    ensure(by_name['old-k']['image']==by_name['short-k']['image'],'keyboard payload changed')
    ensure(len(set(x['ref'] for x in items))==1,'reference changed')
    failed=[]
    for name,(case,limit) in expected.items():
        d=folder/name
        item=by_name[name]
        ensure(sha(d/'run.log')==item['run_log'] and sha(d/'events.log')==item['events'],
               'log hash mismatch '+name)
        if case=='fill':
            ensure(sha(d/'frame.raw')==item['frame_sha256'],'frame hash mismatch')
        ensure(item['case']==case and item['limit']==limit and int((d/'rc').read_text())==item['rc'],name)
        status='PASS' if case=='h' else 'OBSERVED'
        try:
            detail=check(d,case,limit,name.startswith('old-'),name=='receiver-control')
        except ValueError as exc:
            status='FAIL'
            detail=str(exc)
            failed.append(name)
        ensure(item['outcome']==status and item['detail']==detail,'verdict changed '+name)
        print(name,status,detail)

    # Original RT command list, distinct from the two interactive test images above.
    boot=folder.parent/'boot'
    boot_images=[]
    for kind,version,limit in [('psram','current',160000000),
                               ('sdram','current',40000000),('sdram','old',40000000)]:
        d=boot/kind/version
        hashes=[line.split()[0] for line in (d/'inputs').read_text().splitlines()]
        ensure(hashes[2]==items[0]['ref'],'boot reference changed')
        if kind=='sdram':
            boot_images.append(hashes[1])
        if not boot_rt.check(d,kind,limit,version=='old'):
            failed.append(kind+'-'+version)
    ensure(len(set(boot_images))==1,'SDRAM boot image changed')

    # These errors must be detected by the semantic checks even without hashes.
    for name,file,old,new in [
        ('board-k','term.txt','(43) UP','(43) DOWN'),
        ('board-k','events.log','type=771','type=700'),
        ('board-v','term.txt','FPS =','lost'),
        ('board-gpio','events.log','in=8001','in=0001'),
        ('board-h','run.log','bye ysyx!','DIFF ABORT\nbye ysyx!'),
        ('board-shell','term.txt','msh />version','msh />'),
        ('board-rt','term.txt','Press Q to Exit',''),
        ('board-k','rc','3','0')]:
        with tempfile.TemporaryDirectory() as tmp:
            dest=Path(tmp)/'copy'
            shutil.copytree(folder/name,dest)
            p=dest/file
            data=p.read_text()
            ensure(old in data,'missing negative control text')
            p.write_text(data.replace(old,new))
            try:
                check(dest,*expected[name])
            except ValueError:
                continue
            raise ValueError(f'negative control escaped: {name}, {old}')
    print('Rejected 8 semantic negative controls.')
    if reproduce:
        ensure(set(failed)=={'board-fill','old-fill','sdram-current','sdram-old'},'historical failure set changed')
        for name in ('board-fill','old-fill'):
            ensure(by_name[name]['detail']=='307200/307200 wrong RGB positions, 0 wrong at offset +10',
                   'unexpected VGA failure')
        print('Snapshot reproduced with two VGA failures and two SDRAM stalls.')
        return 0
    return int(bool(failed))


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--evidence',type=Path,default=HERE/'evidence')
    ap.add_argument('--reproduce',action='store_true',help='match the recorded failure set')
    args=ap.parse_args()
    raise SystemExit(check_saved(args.evidence,args.reproduce))
