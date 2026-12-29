#!/usr/bin/env python3
"""Bounded generations of a public-only paper watch. No network calls here."""
import argparse, datetime as dt, fcntl, json, os, pathlib, subprocess, sys, time, uuid
from zoneinfo import ZoneInfo

HERE=pathlib.Path(__file__).resolve().parent
PT=ZoneInfo('America/Los_Angeles')
FIRST=dt.date(2026,11,25); LAST=dt.date(2026,12,22)
BLOCK=100*60; CYCLE=300; QUOTA=160*1024*1024
RUNTIME=('forecasts.jsonl','grades.jsonl','grade_attempts.jsonl','score_receipts.jsonl',
         'coverage_receipts.jsonl','schedule_receipts.jsonl','runs.jsonl','terms_receipts.jsonl',
         'launcher_receipts.jsonl','launcher.out')

def timestamp(): return dt.datetime.now(dt.timezone.utc).isoformat()
def event(state, **kwargs):
    row={'at':timestamp(),'state':state,'pid':os.getpid(),**kwargs}
    with (HERE/'launcher_receipts.jsonl').open('a',encoding='utf8') as f:
        f.write(json.dumps(row,separators=(',',':'))+'\n'); f.flush()
def usage(): return sum((HERE/name).stat().st_size for name in RUNTIME if (HERE/name).exists())
def identity(pid):
    try:
        # comm may contain spaces or parentheses; parse fields after the last ')'.
        stat=pathlib.Path(f'/proc/{pid}/stat').read_text(); fields=stat[stat.rfind(')')+2:].split()
        if fields[0]=='Z': return None
        return {'boot':pathlib.Path('/proc/sys/kernel/random/boot_id').read_text().strip(),'start_ticks':fields[19]}
    except (OSError,IndexError): return None

def status():
    p=HERE/'launcher_receipts.jsonl'
    if not p.exists(): return {'health':'missing','reason':'no launcher receipts'}
    lines=p.read_text(encoding='utf8').splitlines()
    if not lines: return {'health':'missing','reason':'empty launcher receipts'}
    row=json.loads(lines[-1]); age=(dt.datetime.now(dt.timezone.utc)-dt.datetime.fromisoformat(row['at'])).total_seconds()
    live=identity(row['pid']); same=live is not None and live==row.get('identity')
    state=row['state']; health='healthy' if same and age<900 and state in ('start','heartbeat','child_end','child_start') else 'alert'
    latest={}
    for line in reversed(lines):
        item=json.loads(line)
        if item.get('state')=='child_end' and item.get('mode') not in latest: latest[item['mode']]=item
        if len(latest)==2: break
    if any(item.get('returncode')!=0 for item in latest.values()): health='alert'
    if latest and dt.datetime.now(PT).date()>=FIRST and len(latest)<2: health='alert'
    return {'health':health,'last':row,'age_seconds':round(age,1),'same_process':same,'bytes':usage(),'latest_child_results':latest,
            'notice':'Local audit only; no external notification or reboot persistence.'}

def run(block=BLOCK,cycle=CYCLE):
    token=uuid.uuid4().hex; myid=identity(os.getpid()); lock=(HERE/'.launcher.lock').open('a')
    # A successor retries the old generation's lock while it exits.
    for _ in range(40):
        try: fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB); break
        except BlockingIOError: time.sleep(.25)
    else:
        event('lock_collision',identity=myid,token=token);return 2
    deadline=time.monotonic()+block
    event('start',identity=myid,token=token,max_seconds=block)
    while time.monotonic()<deadline:
        day=dt.datetime.now(PT).date()
        if day>LAST:
            event('finished_window',identity=myid,token=token);return 0
        if usage()>=QUOTA:
            event('quota_stop',identity=myid,token=token,bytes=usage());return 3
        began=time.monotonic()
        event('heartbeat',identity=myid,token=token,day_pt=str(day),bytes=usage())
        if day>=FIRST:
            for mode,limit in [('capture',120),('grade',150)]:
                if time.monotonic()+limit+5>=deadline: break
                if usage()>=QUOTA:
                    event('quota_stop',identity=myid,token=token,bytes=usage());return 3
                event('child_start',identity=myid,token=token,mode=mode)
                env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1')
                try:
                    proc=subprocess.run([sys.executable,str(HERE/'watch.py'),mode],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=limit,env=env,check=False)
                    event('child_end',identity=myid,token=token,mode=mode,returncode=proc.returncode)
                except subprocess.TimeoutExpired:
                    event('child_end',identity=myid,token=token,mode=mode,returncode=None,error='timeout')
        remaining=deadline-time.monotonic()
        if remaining<=0: break
        time.sleep(min(max(0,cycle-(time.monotonic()-began)),remaining))
    if dt.datetime.now(PT).date()>LAST:
        event('finished_window',identity=myid,token=token);return 0
    # Pass no lock descriptor to successor. It waits to acquire the lock after this process exits.
    out=(HERE/'launcher.out').open('ab',buffering=0)
    try:
        p=subprocess.Popen([sys.executable,str(HERE/'launcher.py'),'run'],stdin=subprocess.DEVNULL,stdout=out,stderr=out,start_new_session=True,close_fds=True,env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1'))
        event('handoff',identity=myid,token=token,successor_pid=p.pid)
    except OSError as exc:
        event('handoff_failed',identity=myid,token=token,error=type(exc).__name__);return 4
    finally: out.close()
    return 0

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('command',choices=('run','status'));args=ap.parse_args()
    if args.command=='status':
        result=status();print(json.dumps(result,indent=2));raise SystemExit(0 if result['health']=='healthy' else 1)
    raise SystemExit(run())
