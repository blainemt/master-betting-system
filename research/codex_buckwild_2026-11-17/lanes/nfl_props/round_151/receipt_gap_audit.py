#!/usr/bin/env python3
"""Post-embargo R119 receipt ticker continuity check; no outcome or network access.

This is an audit aid, not a grade, schedule certification, cohort modification,
or proof that any previously seen price was executable. Never edit frozen receipts.
"""
import argparse
import datetime as dt
import gzip
import json
from collections import defaultdict
from pathlib import Path
from zoneinfo import ZoneInfo

RELEASE = dt.datetime(2026, 12, 22, 8, tzinfo=ZoneInfo('America/Los_Angeles'))

def audit_data(receipts):
    games=defaultdict(list)
    for r in receipts:
        if r.get('protocol') != 'R119-LIT-NO': raise ValueError('wrong receipt protocol')
        t=dt.datetime.fromisoformat(r['observed_at'].replace('Z','+00:00'))
        if t.tzinfo is None: raise ValueError('naive observation time')
        quotes=r['quotes']; tickers=[x['ticker'] for x in quotes]
        if any(not isinstance(x,str) or not x for x in tickers) or len(tickers)!=len(set(tickers)):
            raise ValueError('invalid or duplicate ticker in receipt')
        games[str(r['game'])].append((t,set(tickers)))
    findings=[]
    for game, versions in sorted(games.items()):
        versions.sort(key=lambda x:x[0])
        if len({t for t,_ in versions})!=len(versions): raise ValueError('tied receipt time; audit manually')
        seen=set().union(*(x for _,x in versions)); final=versions[-1][1]
        missing=sorted(seen-final)
        if missing: findings.append({'game':game,'missing_from_final_tickers':missing})
    return {'games_with_receipts':len(games),'games_with_earlier_tickers_absent_from_final':len(findings),
            'ticker_disappearances':sum(len(x['missing_from_final_tickers']) for x in findings),
            'findings':findings,
            'status':'REVIEW_REQUIRED' if findings else 'NO_DISAPPEARANCE_DETECTED',
            'limitations':'Continuity only; no independent schedule, eligible universe, current quote, execution or settlement verified.'}

def main():
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument('receipt_dir'); args=ap.parse_args()
    # This guard runs before target directory resolution, enumeration or reads.
    if dt.datetime.now(dt.timezone.utc) < RELEASE.astimezone(dt.timezone.utc):
        raise SystemExit('SEALED until Dec 22 08:00 PT; no receipt directory accessed')
    files=sorted(Path(args.receipt_dir).glob('*.json.gz'))
    if not files: raise SystemExit('BLOCKED: no receipts')
    receipts=[]
    for p in files:
        with gzip.open(p,'rt',encoding='utf8') as f: receipts.append(json.load(f))
    print(json.dumps(audit_data(receipts),indent=2,sort_keys=True))
if __name__=='__main__': main()
