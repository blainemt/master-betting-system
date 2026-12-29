#!/usr/bin/env python3
"""Freeze a prospective timing-filtered R811 derivative; no trading or outcome reads."""
import datetime as dt
import gzip
import hashlib
import json
import math
import os
import time
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / 'round_811'
PT = ZoneInfo('America/Los_Angeles')
FIRST, LAST = dt.date(2026, 12, 2), dt.date(2026, 12, 24)

def sha(raw): return hashlib.sha256(raw).hexdigest()
def write_bytes(path, raw):
    with path.open('xb') as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
def write(path, obj):
    write_bytes(path, (json.dumps(obj, sort_keys=True, indent=2, allow_nan=False)+'\n').encode())
def timestamp(value):
    if not isinstance(value, str): raise ValueError('missing quote timestamp')
    parsed = dt.datetime.fromisoformat(value.replace('Z', '+00:00'))
    if parsed.tzinfo is None or parsed.utcoffset() is None: raise ValueError('naive timestamp')
    return parsed.astimezone(dt.timezone.utc)
def margin(p, q):
    if not 0 < q < 1: raise ValueError('invalid ask')
    normal = p-q-.07*q*(1-q)
    stressed = q+.01
    return normal, None if stressed>=1 else p-stressed-.07*stressed*(1-stressed)
def transform(source, reference):
    if source.get('pilot_excluded') is not False or source.get('errors'): raise ValueError('pilot or source errors')
    source_rows=source.get('selected')
    if not isinstance(source_rows,list): raise ValueError('missing selected rows')
    if reference.tzinfo is None: raise ValueError('naive reference')
    seen=set(); selected=[]; excluded={}
    for row in source_rows:
        gid=str(row['schedule_id'])
        if gid in seen: raise ValueError('duplicate game')
        seen.add(gid)
        try:
            low, target, high = row['lower'],row['target'],row['upper']
            ages=[(reference-timestamp(x.get('quote_time'))).total_seconds() for x in (low,target,high)]
            if any(a<0 for a in ages): raise ValueError('future timestamp')
            if ages[1]<1800: raise ValueError('target not stale')
            if ages[0]>600 or ages[2]>600: raise ValueError('neighbor not fresh')
            a,k,b=map(float,(low['strike'],target['strike'],high['strike']))
            lm,hm=float(low['mid']),float(high['mid'])
            bid,ask=float(target['bid']),float(target['ask'])
            if not (a<k<b and 0<hm<=lm<1 and 0<bid<=ask<1): raise ValueError('invalid book or ladder')
            p0=(bid+ask)/2; p1=((b-k)*lm+(k-a)*hm)/(b-a)
            ym,ys=margin(p1,ask); nm,ns=margin(1-p1,1-bid)
            selected.append({'schedule_id':gid,'event_suffix':row['event_suffix'],'start':row['start'],
                'lower':low,'target':target,'upper':high,'quote_age_seconds':{'lower':ages[0],'target':ages[1],'upper':ages[2]},
                'p0_yes':p0,'p1_yes':p1,'ask_yes':ask,'ask_no':1-bid,
                'yes_margin_fee_proxy':ym,'no_margin_fee_proxy':nm,'yes_screen':ym>=.05,'no_screen':nm>=.05,
                'yes_stress':ys is not None and ys>=.05,'no_stress':ns is not None and ns>=.05})
        except (ValueError,KeyError,TypeError,OverflowError) as exc:
            key=str(exc);excluded[key]=excluded.get(key,0)+1
    return selected,excluded

def capture(day, now):
    now=now.astimezone(PT)
    if not FIRST<=day<=LAST or now.date()!=day or not dt.time(6)<=now.time()<dt.time(6,15): raise ValueError('outside collection slot')
    tag=str(day);write(HERE/f'{tag}.claim.json',{'date':tag,'claimed_at':now.isoformat()})
    try:
        marker=(SOURCE/f'slot_{tag}.json').read_bytes();mark=json.loads(marker)
        claimed=timestamp(mark['observed_at']).astimezone(PT)
        if mark['status']!='CLAIMED' or mark['date']!=tag or claimed.date()!=day or not dt.time(5,30)<=claimed.time()<dt.time(5,45): raise ValueError('bad source slot')
        raw=(SOURCE/f'cohort_{tag}.json').read_bytes(); source=json.loads(raw)
        receipt=(SOURCE/f'receipt_{tag}.json.gz').read_bytes()
        if source['date']!=tag or sha(receipt)!=source['receipt_sha256']: raise ValueError('receipt or date mismatch')
        body=json.loads(gzip.decompress(receipt)); reads=body['reads']
        if not reads or any(x.get('status')!=200 or x.get('error') for x in reads): raise ValueError('invalid reads')
        reference=timestamp(reads[-1]['start'])
        if reference.astimezone(PT).date()!=day or reference>now.astimezone(dt.timezone.utc): raise ValueError('invalid reference')
        rows,excluded=transform(source,reference);write_bytes(HERE/f'{tag}.source.json',raw)
        write(HERE/f'{tag}.cohort.json',{'date':tag,'recorded_at':dt.datetime.now(PT).isoformat(),
            'reference_utc':reference.isoformat(),'source_claim_sha256':sha(marker),'source_cohort_sha256':sha(raw),
            'source_receipt_sha256':sha(receipt),'protocol_sha256':sha((HERE/'PREREG.md').read_bytes()),
            'code_sha256':sha((HERE/'capture.py').read_bytes()),'source_count':len(source['selected']),
            'excluded':excluded,'rows':rows})
    except Exception as exc: write(HERE/f'{tag}.missing.json',{'date':tag,'reason':f'{type(exc).__name__}: {exc}'[:300]})

def worker():
    write(HERE/'worker.claim.json',{'started_at':dt.datetime.now(PT).isoformat(),'pid':os.getpid()})
    while True:
        now=dt.datetime.now(PT);day=now.date()
        for n in range((LAST-FIRST).days+1):
            d=FIRST+dt.timedelta(days=n);tag=str(d)
            if d<day and not (HERE/f'{tag}.claim.json').exists() and not (HERE/f'{tag}.missing.json').exists(): write(HERE/f'{tag}.missing.json',{'date':tag,'reason':'collection window missed; no backfill'})
        if day>LAST:return
        if FIRST<=day<=LAST and not (HERE/f'{day}.claim.json').exists() and not (HERE/f'{day}.missing.json').exists():
            if dt.time(6)<=now.time()<dt.time(6,15):capture(day,now)
            elif now.time()>=dt.time(6,15):write(HERE/f'{day}.missing.json',{'date':str(day),'reason':'collection window missed; no backfill'})
        time.sleep(30)
if __name__=='__main__':worker()
