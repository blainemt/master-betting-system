#!/usr/bin/env python3
"""Derive a preregistered future cohort from R223; never reads outcomes."""
import datetime as dt, hashlib, json, math, os, time
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / 'round_223'
PT = ZoneInfo('America/Los_Angeles')
FIRST, LAST = dt.date(2026, 12, 2), dt.date(2026, 12, 9)

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def transform(source):
    if source.get('errors') or source.get('pilot') is not False:
        raise ValueError('source error or pilot')
    selected = source.get('selected')
    if not isinstance(selected, list):
        raise ValueError('missing selection')
    seen, result = set(), []
    for row in selected:
        game = str(row['schedule_id'])
        if game in seen:
            raise ValueError('duplicate game')
        seen.add(game)
        half, full = row['first_half'], row['full_game']
        hb, ha, fb, fa = map(float, (half['bid'], half['ask'], full['bid'], full['ask']))
        if not (0 < hb <= ha < 1 and 0 < fb <= fa < 1):
            raise ValueError('invalid book')
        h, f = (hb + ha) / 2, (fb + fa) / 2
        logit = lambda p: math.log(p / (1-p))
        z = logit(f) + .25 * (logit(h) - logit(f))
        p1 = 1 / (1 + math.exp(-z))
        qy, qn = fa, 1-fb
        margin_y = p1-qy-.07*qy*(1-qy)
        margin_n = 1-p1-qn-.07*qn*(1-qn)
        result.append({'schedule_id':game, 'scheduled_start':row['scheduled_start'],
          'half_ticker':half['ticker'], 'full_ticker':full['ticker'], 'half_mid':h,
          'full_mid_p0':f, 'full_p1':p1, 'yes_ask':qy, 'no_ask':qn,
          'yes_margin_fee_proxy':margin_y, 'no_margin_fee_proxy':margin_n,
          'yes_screen':margin_y>=.05, 'no_screen':margin_n>=.05,
          'yes_screen_plus_cent':margin_y>=.06, 'no_screen_plus_cent':margin_n>=.06})
    return result

def once(path, obj):
    data=(json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    with path.open('xb') as out:
        out.write(data);out.flush();os.fsync(out.fileno())

def capture(day, now):
    now=now.astimezone(PT)
    if not FIRST<=day<=LAST or now.date()!=day or not dt.time(5,50)<=now.time()<dt.time(6,0):
        raise ValueError('outside source collection window')
    tag=str(day); claim=SOURCE/(tag+'.claimed.json'); cohort=SOURCE/(tag+'.cohort.json'); receipt=SOURCE/(tag+'.receipt.json.gz')
    # One attempt only: claim this derived date before checking whether the source exists.
    once(HERE/(tag+'.claimed.json'), {'observed_at':now.isoformat()})
    try:
        claim_bytes=claim.read_bytes(); raw=cohort.read_bytes(); receipt_bytes=receipt.read_bytes()
        marker=json.loads(claim_bytes); source=json.loads(raw)
        t=dt.datetime.fromisoformat(marker['claimed_at']).astimezone(PT)
        if t.date()!=day or not dt.time(5,30)<=t.time()<dt.time(5,45) or marker['target']!=tag:
            raise ValueError('source claim outside slot')
        if source['target_date']!=tag or digest(receipt_bytes)!=source['receipt_sha256']:
            raise ValueError('source date or receipt hash mismatch')
        rows=transform(source)
        # Keep the exact source selection without modifying the original cohort.
        with (HERE/(tag+'.source.json')).open('xb') as out:
            out.write(raw);out.flush();os.fsync(out.fileno())
        once(HERE/(tag+'.json'), {'target_date':tag,'recorded_at':dt.datetime.now(PT).isoformat(),
          'source_cohort_sha256':digest(raw), 'source_claim_sha256':digest(claim_bytes),
          'source_receipt_sha256':digest(receipt_bytes), 'protocol_sha256':digest((HERE/'PREREG.md').read_bytes()),
          'code_sha256':digest((HERE/'capture.py').read_bytes()), 'source_counts':source.get('counts'), 'rows':rows})
    except Exception as e:
        once(HERE/(tag+'.missing.json'), {'date':tag,'observed_at':now.isoformat(),'reason':str(e)[:300]})

def worker(resume=False):
    if resume and not (HERE/'worker.claimed.json').exists():
        raise ValueError('cannot resume without original claim')
    marker = 'worker.resumed.json' if resume else 'worker.claimed.json'
    once(HERE/marker, {'started_at':dt.datetime.now(PT).isoformat(),'pid':os.getpid()})
    while True:
        now=dt.datetime.now(PT); day=now.date()
        for n in range((LAST-FIRST).days+1):
            d=FIRST+dt.timedelta(days=n);tag=str(d)
            if d<day and not (HERE/(tag+'.claimed.json')).exists() and not (HERE/(tag+'.missing.json')).exists():
                once(HERE/(tag+'.missing.json'), {'date':tag,'observed_at':now.isoformat(),'reason':'collection window missed; no backfill'})
        if day>LAST:return
        if FIRST<=day<=LAST and not (HERE/(str(day)+'.claimed.json')).exists() and not (HERE/(str(day)+'.missing.json')).exists():
            if dt.time(5,50)<=now.time()<dt.time(6,0):capture(day,now)
            elif now.time()>=dt.time(6,0):once(HERE/(str(day)+'.missing.json'),{'date':str(day),'observed_at':now.isoformat(),'reason':'collection window missed; no backfill'})
        time.sleep(30)

if __name__=='__main__':
    import sys
    if len(sys.argv)>2 or (len(sys.argv)==2 and sys.argv[1]!='resume'):
        raise SystemExit('usage: capture.py [resume]')
    worker(resume=len(sys.argv)==2)
