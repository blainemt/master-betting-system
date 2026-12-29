#!/usr/bin/env python3
"""Freeze a short-rest scenario from prior pregame schedules and R811 prices."""
import base64, collections, datetime as dt, gzip, hashlib, json, math, os, time
from pathlib import Path
from zoneinfo import ZoneInfo

HERE=Path(__file__).resolve().parent
SOURCE=HERE.parent/'round_811'
PT=ZoneInfo('America/Los_Angeles')
FIRST=dt.date(2026,12,3); LAST=dt.date(2026,12,24)
UTC=dt.timezone.utc

def sha(data):return hashlib.sha256(data).hexdigest()
def write(path,obj):
    with path.open('x') as f:
        json.dump(obj,f,sort_keys=True,indent=2,allow_nan=False);f.write('\n');f.flush();os.fsync(f.fileno())
def timestamp(x):
    t=dt.datetime.fromisoformat(x.replace('Z','+00:00'))
    if t.tzinfo is None:raise ValueError('naive timestamp')
    return t.astimezone(UTC)
def margin(p,q):
    if not 0<q<1:raise ValueError('invalid ask')
    v=p-q-.07*q*(1-q); q2=q+.01
    return v,None if q2>=1 else p-q2-.07*q2*(1-q2)
def schedule(events,reference,day):
    """Extract pregame identity only; never read outcomes, scores or results."""
    out={}
    for e in events:
        try:
            eid=str(e['id']); start=timestamp(e['date'])
            if start.astimezone(ZoneInfo('America/New_York')).date()!=day:continue
            if e['status']['type']['state']!='pre' or start<=reference:continue
            competitors=e['competitions'][0]['competitors']
            teams=[str(c['team']['id']) for c in competitors]
            if len(teams)!=2 or len(set(teams))!=2 or not all(teams):continue
            if eid in out:raise ValueError('duplicate schedule event')
            out[eid]={'start':start,'teams':set(teams)}
        except (KeyError,TypeError,IndexError):continue
    return out

def transform(source,current,previous):
    if source.get('pilot_excluded') is not False or source.get('errors'):raise ValueError('pilot or source errors')
    rows=source.get('selected')
    if not isinstance(rows,list):raise ValueError('missing selected rows')
    seen=set(); chosen=[]; excluded=collections.Counter()
    for r in rows:
        try:
            gid=str(r['schedule_id'])
            if gid in seen:raise ValueError('duplicate source game')
            seen.add(gid)
            game=current.get(gid)
            if not game:raise ValueError('missing current schedule')
            if timestamp(r['start'])!=game['start']:raise ValueError('current start mismatch')
            matches=[]
            for pid,prev in previous.items():
                hours=(game['start']-prev['start']).total_seconds()/3600
                common=game['teams']&prev['teams']
                if common and 12<=hours<=48:matches.append((pid,sorted(common),hours))
            if not matches:raise ValueError('no prior-day scheduled game')
            b=r['target']; bid=float(b['bid']); ask=float(b['ask'])
            if not 0<bid<=ask<1:raise ValueError('invalid book')
            p0=(bid+ask)/2;p1=1/(1+math.exp(-(math.log(p0/(1-p0))-.15)))
            yes,yes_stress=margin(p1,ask);no,no_stress=margin(1-p1,1-bid)
            chosen.append({'schedule_id':gid,'event_suffix':r['event_suffix'],'start':r['start'],
                'prior_games':[{'id':p,'common_team_ids':t,'hours_before':h} for p,t,h in matches],
                'target':b,'p0_yes':p0,'p1_yes':p1,'ask_yes':ask,'ask_no_inferred':1-bid,
                'yes_margin':yes,'no_margin':no,'yes_screen':yes>=.05,'no_screen':no>=.05,
                'yes_stress':yes_stress is not None and yes_stress>=.05,'no_stress':no_stress is not None and no_stress>=.05})
        except (KeyError,TypeError,ValueError,OverflowError) as e:
            if str(e)=='duplicate source game':raise
            excluded[str(e)]+=1
    return chosen,dict(excluded)

def load_source(day,now):
    tag=str(day);claim=(SOURCE/f'slot_{tag}.json').read_bytes();m=json.loads(claim)
    ct=timestamp(m['observed_at']).astimezone(PT)
    if m.get('status')!='CLAIMED' or m.get('date')!=tag or ct.date()!=day or not dt.time(5,30)<=ct.time()<dt.time(5,45):raise ValueError('invalid source claim')
    raw=(SOURCE/f'cohort_{tag}.json').read_bytes();source=json.loads(raw)
    receipt=(SOURCE/f'receipt_{tag}.json.gz').read_bytes()
    if source.get('date')!=tag or source.get('pilot_excluded') is not False or source.get('errors') or sha(receipt)!=source.get('receipt_sha256'):raise ValueError('invalid source cohort')
    reads=json.loads(gzip.decompress(receipt))['reads']
    if not reads or any(x.get('status')!=200 or x.get('error') for x in reads):raise ValueError('source GET error')
    request=reads[0];ref=timestamp(request['end'])
    if ref>now.astimezone(UTC) or ref.astimezone(PT).date()!=day:raise ValueError('invalid receipt timing')
    if 'espn.com/' not in request.get('url','') or f'dates={day:%Y%m%d}' not in request['url']:raise ValueError('unexpected schedule')
    decoded=base64.b64decode(request['body_b64'],validate=True)
    if sha(decoded)!=request['sha256']:raise ValueError('bad schedule hash')
    events=json.loads(decoded).get('events')
    if not isinstance(events,list):raise ValueError('no schedule')
    return source,raw,schedule(events,ref,day),{'claim':sha(claim),'receipt':sha(receipt),'cohort':sha(raw),'schedule_reference_utc':ref.isoformat()}

def capture(day,now):
    now=now.astimezone(PT)
    if not FIRST<=day<=LAST or now.date()!=day or not dt.time(6)<=now.time()<dt.time(6,15):raise ValueError('outside slot')
    tag=str(day);write(HERE/f'{tag}.claim.json',{'date':tag,'at':now.isoformat()})
    try:
        source,raw,current,ch=load_source(day,now)
        _,_,previous,ph=load_source(day-dt.timedelta(days=1),now)
        rows,excluded=transform(source,current,previous)
        with (HERE/f'{tag}.source.json').open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
        write(HERE/f'{tag}.cohort.json',{'date':tag,'recorded_at':dt.datetime.now(PT).isoformat(),
            'protocol_sha256':sha((HERE/'PREREG.md').read_bytes()),'code_sha256':sha((HERE/'capture.py').read_bytes()),
            'source_current':ch,'source_previous':ph,'source_count':len(source['selected']),
            'excluded':excluded,'rows':rows})
    except Exception as e:write(HERE/f'{tag}.missing.json',{'date':tag,'reason':f'{type(e).__name__}: {e}'[:300]})

def worker():
    write(HERE/'worker.claim.json',{'started_at':dt.datetime.now(PT).isoformat(),'pid':os.getpid()})
    while True:
        now=dt.datetime.now(PT);day=now.date()
        for n in range((LAST-FIRST).days+1):
            d=FIRST+dt.timedelta(days=n);tag=str(d)
            if d<day and not (HERE/f'{tag}.claim.json').exists() and not (HERE/f'{tag}.missing.json').exists():write(HERE/f'{tag}.missing.json',{'date':tag,'reason':'missed window; no backfill'})
        if day>LAST:return
        if FIRST<=day<=LAST and not (HERE/f'{day}.claim.json').exists() and not (HERE/f'{day}.missing.json').exists():
            if dt.time(6)<=now.time()<dt.time(6,15):capture(day,now)
            elif now.time()>=dt.time(6,15):write(HERE/f'{day}.missing.json',{'date':str(day),'reason':'missed window; no backfill'})
        time.sleep(30)
if __name__=='__main__':worker()
