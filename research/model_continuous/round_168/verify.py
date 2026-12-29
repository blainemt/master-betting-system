#!/usr/bin/env python3
import csv, json, math
from collections import defaultdict
from pathlib import Path
import pandas as pd
r=Path('/workspace/master-betting/research/model_continuous/round_168')
with (r/'cohort.csv').open() as f: rows=list(csv.DictReader(f))
j=json.loads((r/'results.json').read_text())
assert len(rows)==j['exposed_n']==1165
assert len({x['game_id'] for x in rows})==len(rows)
assert all(x['candle_end_utc'] < x['scheduled_start_utc'] for x in rows)
assert all(x['width_bin']==('<=1c' if float(x['yes_ask'])-float(x['yes_bid'])<=.01000001 else '>1-3c' if float(x['yes_ask'])-float(x['yes_bid'])<=.03000001 else '>3c') for x in rows)
def check(s,a,b,expected):
    assert len(s)==expected['n']
    if not s: return
    assert len({x['date_pt'] for x in s})==expected['dates']
    assert sum(int(x['y']) for x in s)==expected['hits']
    def ll(p,y):
        p=max(.001,min(.999,p)); return -y*math.log(p)-(1-y)*math.log(1-p)
    vals=[]
    for x in s:
        p=float(x[a]); q=float(x[b]); y=int(x['y']); vals.append(((p-y)**2-(q-y)**2,ll(p,y)-ll(q,y)))
    for i,k in enumerate(('brier_diff','ll_diff')):
        assert abs(sum(v[i] for v in vals)/len(vals)-expected[k])<1e-12
check(rows,'mid','yes_ask',j['mid_minus_ask']['all'])
for k in ('<=1c','>1-3c','>3c'): check([x for x in rows if x['width_bin']==k],'mid','yes_ask',j['mid_minus_ask'][k])
check([x for x in rows if x['last'] and 0<float(x['last'])<1],'last','mid',j['last_minus_mid_same_rows'])
source=pd.read_parquet('/workspace/master-betting/research/college_pregame_2026-11-28/kalshi_pregame_prices.parquet',columns=['ticker','game_id','yes_bid','yes_ask','result','last'])
for x in rows:
    m=source[source.ticker==x['ticker']]
    # Tickers may have other horizons; match the specified quote and settlement.
    assert any(str(v.game_id)==x['game_id'] and abs(v.yes_bid-float(x['yes_bid']))<1e-12 and abs(v.yes_ask-float(x['yes_ask']))<1e-12 and int(v.result=='yes')==int(x['y']) for v in m.itertuples())
print('PASS: unique games, time ordering, width groups, paired scores, source quote and outcome checks')
