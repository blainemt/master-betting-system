#!/usr/bin/env python3
"""Exp 39 step A: grade the frozen 2026-11-29 paper-trial candidates (the daily grader never wrote leg_grades for 11-29).
Same logic/fields as data/paper_trial_.../_grade_day.py leg rows; read-only Kalshi public GET /markets.
Writes ONLY to research/strategy_lab/exp39_cache/ (never to the paper-trial dir). PAPER / RESEARCH ONLY."""
import json, gzip, time, requests, collections, os
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]; DAY = '2026-11-29'
DD = ROOT / f'data/paper_trial_2026-11-06_to_2026-12-05/days/{DAY}'
OUT = Path(__file__).parent / 'exp39_cache'
cand = json.load(gzip.open(DD / 'candidates.json.gz', 'rt')); tix = json.load(open(DD / 'tickets.json'))
inc = cand['candidates_included']
tickers = sorted({c['ticker'] for c in inc} | {l['ticker'] for t in tix['tickets'] for l in t.get('legs', [])})
res = {}
for i in range(0, len(tickers), 100):
    for k in range(8):  # back off on 429 (shared IP with live daemons)
        r = requests.get('https://api.elections.kalshi.com/trade-api/v2/markets', params={'tickers': ','.join(tickers[i:i+100]), 'limit': 1000}, timeout=60)
        if r.status_code != 429: break
        time.sleep(3 * (k + 1))
    r.raise_for_status()
    for m in r.json().get('markets', []):
        res[m['ticker']] = dict(status=m.get('status'), result=m.get('result'), expiration_value=m.get('expiration_value'))
    time.sleep(1.5)
def grade(tk, side):
    m = res.get(tk)
    if not m: return 'unknown'
    if m['status'] not in ('finalized', 'settled'): return 'pending'
    if m['result'] not in ('yes', 'no'): return 'void'
    return 'win' if m['result'] == side else 'loss'
legs = [dict(ticker=c['ticker'], side=c['side'], direction=c['direction'], league=c['league'], market=c['market'], market_type=c['market_type'],
             ask=c['ask'], model_p=c['model_p'], grade=grade(c['ticker'], c['side']), actual=(res.get(c['ticker']) or {}).get('expiration_value')) for c in inc]
json.dump(legs, gzip.open(OUT / f'leg_grades_{DAY}.json.gz', 'wt'))
tk_out = []
for t in tix['tickets']:
    g = [grade(l['ticker'], l['side']) for l in t.get('legs', [])]
    tk_out.append(dict(tag=t.get('tag'), n_legs=len(g), grades=collections.Counter(g), result=('loss' if 'loss' in g else 'win' if all(x == 'win' for x in g) and g else 'open/void')))
json.dump(dict(day=DAY, n_tickers=len(tickers), n_markets_returned=len(res), grade_counts=collections.Counter(l['grade'] for l in legs),
               by_league=collections.Counter((l['league'], l['grade']) for l in legs).most_common(), tickets=tk_out), open(OUT / f'grades_summary_{DAY}.json', 'w'), indent=1, default=str)
print(open(OUT / f'grades_summary_{DAY}.json').read()[:3000])
