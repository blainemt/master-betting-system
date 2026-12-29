#!/usr/bin/env python3
"""Guarded, public-GET-only observer for R137. No accounts, orders or RFQs."""
import argparse, datetime as dt, gzip, hashlib, json, re, subprocess, time, urllib.parse
from pathlib import Path
import discover

ROOT=Path(__file__).resolve().parent
REL='research/codex_buckwild_2026-11-17/lanes/nba_cashout/round_137/'
SLOTS={'NBA':'2026-12-02T03:00:00+00:00','NFL':'2026-12-07T00:30:00+00:00'}
TICKER=re.compile(r'^[A-Z0-9-]{1,150}$')
COMMIT=re.compile(r'^[0-9a-f]{40}$')
def utc(s):
    d=dt.datetime.fromisoformat(s.replace('Z','+00:00'))
    if d.tzinfo is None: raise ValueError('timezone required')
    return d.astimezone(dt.timezone.utc)
def now(): return dt.datetime.now(dt.timezone.utc)
def gitfile(commit,name):
    if not COMMIT.fullmatch(commit): raise ValueError('full commit hash required')
    return subprocess.check_output(['git','show',commit+':'+REL+name],cwd=ROOT,stderr=subprocess.DEVNULL)
def capture(commit,sport):
    slot=utc(SLOTS[sport]); current=now()
    if current<slot: raise ValueError('before slot: no network requests')
    dest=ROOT/('receipt_'+sport.lower()+'.json.gz')
    if dest.exists(): raise ValueError('receipt already exists; no overwrite')
    # A late run records a miss, and never fetches any markets.
    if current>slot+dt.timedelta(seconds=10):
        envelope={'sport':sport,'slot':slot.isoformat(),'started_utc':current.isoformat(),'status':'missed','reads':[]}
    else:
        raw=gitfile(commit,'forward_roster.json'); plan=json.loads(raw)
        candidates=json.loads(gitfile(commit,'candidate_roster.json'))
        prereg=gitfile(commit,'PREREG.md')
        stamp=subprocess.check_output(['git','show','-s','--format=%cI',commit],cwd=ROOT,text=True).strip()
        committed=utc(stamp); roster=plan.get(sport,[])
        if not isinstance(roster,list) or not 1<=len(roster)<=5: raise ValueError('no eligible committed roster')
        sample={x['ticker']:x for x in candidates['candidates'][sport]}
        ids=[]; tickers=set()
        for item in roster:
            c=sample.get(item.get('ticker'))
            if not c or item.get('legs')!=c['legs'] or item.get('ticker') in ids: raise ValueError('candidate identity mismatch')
            ids.append(item['ticker']); tickers.add(item['ticker'])
            starts=item.get('leg_start_utc')
            if not isinstance(starts,dict) or set(starts)!={x['ticker'] for x in c['legs']}: raise ValueError('missing leg start')
            if not item.get('official_schedule_receipt_sha256') or len(item['official_schedule_receipt_sha256'])!=64: raise ValueError('missing official schedule receipt hash')
            if any(utc(v)<=committed for v in starts.values()): raise ValueError('roster not committed before all starts')
            tickers.update(starts)
        if len(tickers)>80 or any(not TICKER.fullmatch(t) for t in tickers): raise ValueError('unsafe ticker set')
        envelope={'sport':sport,'slot':slot.isoformat(),'started_utc':current.isoformat(),'status':'captured',
                  'roster_commit':commit,'roster_sha256':hashlib.sha256(raw).hexdigest(),
                  'prereg_sha256':hashlib.sha256(prereg).hexdigest(),'reads':[],
                  'qualification':'Unverified assertions: schedule hash, independent clock, finality, rule semantics, conditional forecast, executable fill and 10s whole-set skew require separate review.'}
        if now()>slot+dt.timedelta(seconds=10): raise ValueError('slot expired during validation; no network requests')
        begun=time.monotonic()
        for ticker in sorted(tickers):
            for suffix in ('','/orderbook'):
                if time.monotonic()-begun>=10:
                    envelope['reads'].append({'ticker':ticker,'endpoint':suffix or 'market','error':'time_budget'}); continue
                r,_=discover.fetch(discover.BASE+'/'+urllib.parse.quote(ticker,safe='')+suffix)
                envelope['reads'].append({'ticker':ticker,'endpoint':suffix or 'market','response':r})
        envelope['duration_seconds']=time.monotonic()-begun
    envelope['completed_utc']=now().isoformat()
    with dest.open('xb') as f:
        with gzip.GzipFile(fileobj=f,mode='wb',mtime=0) as z: z.write(json.dumps(envelope,sort_keys=True,separators=(',',':')).encode())
    print(json.dumps({'sport':sport,'status':envelope['status'],'reads':len(envelope['reads']),'receipt':str(dest)}))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--roster-commit',required=True);p.add_argument('--sport',required=True,choices=list(SLOTS));a=p.parse_args()
    capture(a.roster_commit,a.sport)
