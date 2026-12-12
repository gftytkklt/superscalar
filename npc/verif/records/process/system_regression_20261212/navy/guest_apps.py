"""Exercise actual NTerm dispatch on a fresh disposable NEMU disk."""
from pathlib import Path
import json, re, subprocess, sys, time, shutil
import os
from fixture import NEMU, DISK, GUEST, NV, env, sha

if not __debug__:
    raise SystemExit("requires Python without -O")
if len(sys.argv) not in (2,3) or (len(sys.argv)==3 and sys.argv[2] not in
        ['switch','exec-test','exec-relative','timer-test','bmp-test','file-mutation','audio-disk']):
    raise SystemExit("usage: guest_apps.py NEW_DIR [switch|exec-test|exec-relative|timer-test|bmp-test|file-mutation|audio-disk]")
p = Path(sys.argv[1]).resolve()
GUEST = Path(os.environ.get('NANOS_IMAGE', GUEST)).resolve()
p.mkdir()
disk = p/'navy-apps/build/ramdisk.img'
disk.parent.mkdir(parents=True)
shutil.copyfile(DISK,disk)
numbers = list(range(1001,1501)) + list(range(501,1001))
if sys.argv[2:]==['file-mutation']:
    # The existing disk already contains the expected final state. Reset
    # the disposable copy only, to observe a real change on the guest disk.
    table = (NV/'build/ramdisk.h').read_text()
    offset = int(re.search(r'"/share/files/num", 5000, (\d+)', table)[1])
    def packed(values):
        return ''.join(f'{n:4d}\n' for n in values).encode('ascii')
    with disk.open('r+b') as f:
        f.seek(offset)
        assert f.read(5000)==packed(numbers)
        f.seek(offset)
        f.write(packed(range(1,1001)))
disk_input = sha(disk)
watch = Path(__file__).with_name('observe_sdl.c')
subprocess.run(['gcc','-shared','-fPIC',watch,'-o',p/'observe_sdl.so','-ldl','-pthread'],check=True)
control = p/'control'
control.touch()
log = p/'apps.log'
params = dict(env(p), LD_PRELOAD=str(p/'observe_sdl.so'),CRP_CONTROL=str(control),CRP_OBSERVE=str(p))
if sys.argv[2:]==['audio-disk']:
    params.update(SDL_AUDIODRIVER='disk', SDL_DISKAUDIOFILE=str(p/'output.pcm'))
with log.open('wb') as stream:
    proc = subprocess.Popen([NEMU,'-b',GUEST], cwd=p, env=params, stdout=stream, stderr=subprocess.STDOUT)
start = time.monotonic()

def read():
    s = log.read_text(errors='replace')
    assert proc.poll() is None and not re.search('BAD TRAP|ABORT|Assertion.*failed|[Pp]anic|Segmentation',s),s[-600:]
    return s

def wait_for(fn, secs=40):
    deadline=time.monotonic()+secs
    while not fn(read()):
        assert time.monotonic()<deadline, read()[-600:]
        time.sleep(.2)

def key(value,cmd='key'):
    with control.open('a') as f:
        f.write(cmd+' '+value+'\n')
    time.sleep(.25)

def snap(name):
    key(name,'capture')
    frame=p/(name+'.bmp')
    wait_for(lambda _:frame.exists() and frame.stat().st_size==1920122,8)
    return sha(frame)

def enter(line):
    for k in line:
        key('Space' if k==' ' else k.upper())
    key('Return')

body = []
try:
    wait_for(lambda s:s.count('Hello World from Navy-apps')>=5,100)
    time.sleep(6)
    switch = sys.argv[2:] == ['switch']
    if switch:
        def stage(name):
            frame = snap(name)
            body.append(dict(name=name, sha256=frame, hello=read().count('Hello World from Navy-apps')))
            return frame
        stage('pal-initial')
    key('F2')
    time.sleep(6)
    initial=snap('shell')
    # Blink changes exactly one 7x13 character cell. Both accepted frames
    # were observed on this frozen single-hart image.
    prompt={'15a664127cb38b036cb176aa81f619ee737f93619b4d0f74352cdbfd26172e79',
            '8cca0e67692a5e6ec35d5955433ac74a96ae3dc74aef86bf3fe6d185d4aa5016'}
    assert initial in prompt,initial
    if switch:
        body.append(dict(name='shell', sha256=initial, hello=read().count('Hello World from Navy-apps')))
        enter('qzx')
        time.sleep(3)
        assert stage('nterm-command') not in prompt
        key('F3')
        time.sleep(6)
        zero=stage('slide-0')
        key('Down')
        time.sleep(4)
        one=stage('slide-1')
        key('Up')
        time.sleep(4)
        assert zero != one and stage('slide-0-return')==zero
        key('F1')
        time.sleep(6)
        assert stage('pal-return') != zero
        key('Return')
        time.sleep(6)
        stage('pal-enter')
        assert body[-1]['hello'] > body[0]['hello']
        print(body,flush=True)
    elif len(sys.argv)==3:
        cmd=sys.argv[2]
        pos=len(read())
        enter({'exec-test':'/bin/exec-test','exec-relative':'exec-test','file-mutation':'file-test','audio-disk':'audiotest'}.get(cmd,cmd))
        if cmd=='audio-disk':
            wait_for(lambda s:'audiotest: done' in s[pos:] and 'Jump to entry = 0x40011994' in s[pos:])
            assert len(re.findall('audiotest: t=',read()[pos:])) == 10
            body.append(dict(cmd=cmd, capture='SDL disk'))
        if cmd=='file-mutation':
            wait_for(lambda s:'PASS!!!' in s[pos:] and 'Jump to entry = 0x40011994' in s[pos:])
            assert disk_input != sha(DISK) and sha(disk)==sha(DISK)
            body.append(dict(cmd=cmd, file_offset=offset, input_changed=True, output_matches_original=True))
        if cmd=='exec-relative':
            wait_for(lambda s:'exec-test: execl failed' in s[pos:] and 'Jump to entry = 0x40011994' in s[pos:])
            body.append(dict(cmd=cmd, observed='relative execl failed and NTerm restarted'))
        if cmd=='exec-test':
            wait_for(lambda s:'argv[1] = 4' in s[pos:],30)
            values=re.findall(r'argv\[1\] = (\d+)',read()[pos:])
            assert values[:4]==['1','2','3','4']
            body.append(dict(cmd=cmd,initial_values=values[:4]))
        if cmd=='timer-test':
            def values(s):
                return list(map(int, re.findall(r'(\d+) ms',s[pos:])))
            wait_for(lambda s:len(values(s))>=4 and values(s)[-1]-values(s)[0]>=1500,30)
            times=values(read())
            assert all(t>=(i+1)*500 for i,t in enumerate(times)) and times==sorted(times)
            body.append(dict(cmd=cmd, ticks=times))
        if cmd=='bmp-test':
            wait_for(lambda s:'Test ends! Spinning...' in s[pos:])
            time.sleep(2)
            before=snap('bmp')
            assert before not in prompt
            # Input and SDL frame both store scanlines bottom-up. Compare
            # packed BGR against the center canvas, ignoring only alpha.
            src=(NV/'fsimg/share/pictures/projectn.bmp').read_bytes()
            dest=(p/'bmp.bmp').read_bytes()
            assert len(src)==49290 and int.from_bytes(src[10:14],'little')==138
            assert len(dest)==1920122 and int.from_bytes(dest[10:14],'little')==122
            for i in range(128*128):
                j=122+((i//128+236)*800+336+i%128)*4
                assert src[138+3*i:141+3*i]==dest[j:j+3],i
            body.append(dict(cmd=cmd, sha256=before))
        print(body[-1],flush=True)
    else:
        for i, (cmd, expect) in enumerate([
            ('echo rrtest','rrtest'),
            ('cpp-test','Hello world!'),
            ('execvp-test','[execvp-test]'),
            ('busybox-test','busybox-test: exec busybox cat num'),
            ('file-test','PASS!!!'),
            ('audiotest','audiotest: done'),
        ]):
            pos=len(read())
            enter(cmd)
            wait_for(lambda s:expect in s[pos:] and 'Jump to entry = 0x40011994' in s[pos:],40)
            time.sleep(1.5)
            output=read()[pos:]
            if cmd in ('execvp-test','busybox-test'):
                assert 'execvp failed' not in output and 'exec busybox failed' not in output
                assert list(map(int,re.findall(r'(?m)^ *([0-9]+)$',output)))==numbers
            if cmd=='cpp-test':
                assert 'Hello, Project-N!' in output and 'Goodbye, Project-N!' in output
            # The original terminal is redrawn by a newly exec'ed /bin/nterm.
            frame=snap('after-'+cmd.split()[0])
            if cmd=='audiotest':
                assert 'audio opened' in output and len(re.findall('audiotest: t=', output))==10
            item = dict(cmd=cmd, seconds=round(time.monotonic()-start,2), prompt_ok=frame in prompt,
                        entries=re.findall('Jump to entry = (0x[0-9a-f]+)',output),sha256=frame)
            body.append(item)
            print(item,flush=True)
        assert all(x['prompt_ok'] for x in body), body
        pos=len(read())
        enter('event-test')
        wait_for(lambda s:'Jump to entry =' in s[pos:])
        time.sleep(2)
        key('G')
        wait_for(lambda s:'receive event: kd G' in s[pos:] and 'receive event: ku G' in s[pos:],10)
        body.append(dict(cmd='event-test', observed='G down and up via NDL'))
        print(body[-1],flush=True)
    events=(p/'observe.log').read_text().splitlines()
    for event in events:
        if event.startswith('key '):
            assert 'down=1 up=1' in event and 'code=0 ' not in event,event
        else:
            assert event.startswith('capture ') and 'rc=0' in event,event
finally:
    if proc.poll() is None:
        proc.terminate()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()
    if body and body[-1].get('cmd')=='audio-disk':
        from check import inspect_audio
        body[-1].update(inspect_audio(p/'output.pcm'))
    (p/'results.json').write_text(json.dumps(dict(steps=body,exit=proc.returncode,
        guest=sha(GUEST),nemu=sha(NEMU),disk_input=disk_input,disk_after=sha(disk),initial=initial if 'initial' in globals() else None,
        note='external stop after finite observations'),indent=2)+'\n')
