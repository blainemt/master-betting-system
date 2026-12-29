#!/usr/bin/env python3
"""Freeze pre-outcome derivatives of the R811 forward cohort, paper only."""
import datetime as dt, hashlib, json, math, os, time
from pathlib import Path
from zoneinfo import ZoneInfo
HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / 'round_811'
PT = ZoneInfo('America/Los_Angeles')
FIRST, LAST = dt.date(2026, 12, 2), dt.date(2026, 12, 24)
def sha(b): return hashlib.sha256(b).hexdigest()
def once(path, raw):
    with path.open('xb') as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
def write(path, obj):
    once(path, (json.dumps(obj, sort_keys=True, indent=2, allow_nan=False)+'\n').encode())
def margin(p, q):
    if not 0 < q < 1: raise ValueError('invalid price')
    v = p-q-.07*q*(1-q)
    s = q+.01
    return v, None if s >= 1 else p-s-.07*s*(1-s)
def transform(source):
    if source.get('pilot_excluded') is not False or source.get('errors'): raise ValueError('pilot or source errors')
    rows = source.get('selected')
    if not isinstance(rows, list): raise ValueError('missing selected list')
    seen, result = set(), []
    for row in rows:
        gid = str(row['schedule_id'])
        if gid in seen: raise ValueError('duplicate game')
        seen.add(gid)
        target, lo, hi = row['target'], row['lower'], row['upper']
        bid, ask = float(target['bid']), float(target['ask'])
        a,b,c = float(lo['strike']), float(target['strike']), float(hi['strike'])
        x,z = float(lo['mid']), float(hi['mid'])
        if not (0 < bid <= ask < 1 and a < b < c and 0 < x < 1 and 0 < z < 1): raise ValueError('invalid ladder')
        w = (b-a)/(c-a)
        pl = (1-w)*x+w*z
        p0 = (bid+ask)/2
        p1 = (p0+pl)/2
        ym,ys = margin(p1,ask); nm,ns = margin(1-p1,1-bid)
        result.append({'schedule_id':gid,'start':row['start'],'ticker':target['ticker'],
            'lower':lo,'target':target,'upper':hi,'p0_yes':p0,'neighbor_linear_yes':pl,'p1_yes':p1,
            'ask_yes':ask,'ask_no':1-bid,'yes_margin_fee_proxy':ym,'no_margin_fee_proxy':nm,
            'yes_screen':ym>=.05,'no_screen':nm>=.05,
            'yes_stress':ys is not None and ys>=.05,'no_stress':ns is not None and ns>=.05})
    return result
def capture(day, now):
    now=now.astimezone(PT)
    if not FIRST<=day<=LAST or now.date()!=day or not dt.time(6)<=now.time()<dt.time(6,15): raise ValueError('outside collection slot')
    tag=str(day); write(HERE/f'{tag}.claim.json',{'date':tag,'claimed_at':now.isoformat()})
    try:
        marker=(SOURCE/f'slot_{tag}.json').read_bytes(); mark=json.loads(marker)
        claimed=dt.datetime.fromisoformat(mark['observed_at']).astimezone(PT)
        if mark['status']!='CLAIMED' or mark['date']!=tag or claimed.date()!=day or not dt.time(5,30)<=claimed.time()<dt.time(5,45): raise ValueError('source claim outside slot')
        raw=(SOURCE/f'cohort_{tag}.json').read_bytes(); source=json.loads(raw)
        receipt=(SOURCE/f'receipt_{tag}.json.gz').read_bytes()
        if source['date']!=tag or sha(receipt)!=source['receipt_sha256']: raise ValueError('source date or receipt mismatch')
        rows=transform(source); once(HERE/f'{tag}.source.json',raw)
        write(HERE/f'{tag}.cohort.json',{'date':tag,'recorded_at':dt.datetime.now(PT).isoformat(),
            'source_claim_sha256':sha(marker),'source_cohort_sha256':sha(raw),'source_receipt_sha256':sha(receipt),
            'protocol_sha256':sha((HERE/'PREREG.md').read_bytes()),'code_sha256':sha((HERE/'capture.py').read_bytes()),
            'source_counts':source.get('counts'),'rows':rows})
    except Exception as exc: write(HERE/f'{tag}.missing.json',{'date':tag,'reason':f'{type(exc).__name__}: {exc}'[:300]})
def worker():
    write(HERE/'worker.claim.json',{'started_at':dt.datetime.now(PT).isoformat(),'pid':os.getpid()})
    while True:
        now=dt.datetime.now(PT); day=now.date()
        for n in range((LAST-FIRST).days+1):
            d=FIRST+dt.timedelta(days=n); tag=str(d)
            if d<day and not (HERE/f'{tag}.claim.json').exists() and not (HERE/f'{tag}.missing.json').exists(): write(HERE/f'{tag}.missing.json',{'date':tag,'reason':'collection window missed; no backfill'})
        if day>LAST: return
        if FIRST<=day<=LAST and not (HERE/f'{day}.claim.json').exists() and not (HERE/f'{day}.missing.json').exists():
            if dt.time(6)<=now.time()<dt.time(6,15): capture(day,now)
            elif now.time()>=dt.time(6,15): write(HERE/f'{day}.missing.json',{'date':str(day),'reason':'collection window missed; no backfill'})
        time.sleep(30)
if __name__=='__main__': worker()
