#!/usr/bin/env python3
"""Synthetic-only R119 grader challenge. No real schedules, receipts, or outcomes."""
from pathlib import Path
import datetime as dt
import gzip
import importlib.util
import json
import sys
import urllib.request

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SYN = HERE / 'synthetic_only'
ORIGINAL = ROOT / 'round_119'
assert ORIGINAL.resolve() == Path('/workspace/master-betting/research/codex_buckwild_2026-11-17/round_119')
sys.path.insert(0, str(ORIGINAL))
spec = importlib.util.spec_from_file_location('r119_synthetic_target', ORIGINAL / 'grade.py')
grade = importlib.util.module_from_spec(spec)
spec.loader.exec_module(grade)

def forbidden_network(*args, **kwargs):
    raise AssertionError('Network access forbidden in synthetic challenge')
urllib.request.urlopen = forbidden_network

# Only synthetic, explicitly labeled paths below are passed to original functions.
start = '2026-12-03T21:00:00+00:00'
game = 'SYNTHETIC_GAME'
schedule = {'independent_verified': True, 'source': 'SYNTHETIC FIXTURE ONLY: not an actual schedule audit',
            'audit_note': 'Synthetic dummy field required by records(); no real schedule has been audited',
            'games': [{'event_id': game, 'start_utc': start}]}

def row(ticker, fetched, ask):
    return {'league':'nfl', 'event_id':game, 'start_utc':start, 'ticker':ticker,
            'kalshi_event':'SYNTHETIC_EVENT', 'market':'PROP:player_receptions',
            'player':ticker, 'line':4, 'yes_ask':0.65, 'no_ask':ask,
            'yes_ask_size':5, 'no_ask_size':5, 'fetched_at':fetched}

def receipt(observed, rows):
    return {'protocol':'R119-LIT-NO','observed_at':observed,'game':game,'start_utc':start,
            'bad_tickers':[], 'quotes':rows}

A = row('SYNTHETIC_A','2026-12-03T20:00:00+00:00',0.40)
B = row('SYNTHETIC_B','2026-12-03T20:00:00+00:00',0.40)
B2 = row('SYNTHETIC_B','2026-12-03T20:30:00+00:00',0.40)
A_OUT = row('SYNTHETIC_A','2026-12-03T20:30:00+00:00',0.70)
cases = {
    'missing_from_final': [[A,B],[B2]],
    'both_present_final': [[A,B],[A,B2]],
    'newest_outside_band': [[A,B],[A_OUT,B2]],
}

def materialize(case, batches):
    d = SYN / case
    d.mkdir(parents=True, exist_ok=True)
    sp = d / 'synthetic_schedule.json'
    if sp.exists():
        assert json.loads(sp.read_text()) == schedule
    else:
        with sp.open('x', encoding='utf8') as f: json.dump(schedule,f,sort_keys=True)
    for i,rows in enumerate(batches):
        observed = ['2026-12-03T20:10:00+00:00','2026-12-03T20:40:00+00:00'][i]
        dest=d / ('synthetic_receipt_%d.json.gz' % i)
        if dest.exists():
            with gzip.open(dest,'rt',encoding='utf8') as f: assert json.load(f) == receipt(observed,rows)
        else:
            with gzip.open(dest,'xt',encoding='utf8') as f: json.dump(receipt(observed,rows),f,sort_keys=True)
    assert sp.resolve().is_relative_to(SYN.resolve()) and d.resolve().is_relative_to(SYN.resolve())
    return sp,d

out={}
paths={}
for case,batches in cases.items():
    sp,d=materialize(case,batches); paths[case]=(sp,d)
    selected,_,_ = grade.records(sp,d)
    out[case]={'selected':sorted(selected)}
assert out['missing_from_final']['selected']==['SYNTHETIC_B']
assert out['both_present_final']['selected']==['SYNTHETIC_A','SYNTHETIC_B']
assert out['newest_outside_band']['selected']==['SYNTHETIC_B']

# All outcomes are fabricated and the supplied post-embargo clock applies only
# to this synthetic fixture. Never use it on actual frozen paths.
def synthetic_unresolved(_event):
    return {'SYNTHETIC_A':('settled','no'), 'SYNTHETIC_B':('open',None)}
sp,d=paths['both_present_final']
try:
    grade.grade(sp,d,now=grade.c.GRADE_AFTER+dt.timedelta(seconds=1),fetch=synthetic_unresolved)
except RuntimeError as e:
    assert 'unresolved settlements; no aggregates' in str(e)
    out['unresolved_settlement']={'blocked':True,'reason':str(e)}
else: raise AssertionError('Synthetic unresolved settlement did not block')
try:
    grade.grade(SYN/'nonexistent', SYN/'nonexistent', now=grade.c.GRADE_AFTER-dt.timedelta(seconds=1),fetch=forbidden_network)
except RuntimeError as e:
    assert 'sealed' in str(e)
    out['early_clock_guard']={'blocked':True,'reason':str(e)}
else: raise AssertionError('Early clock did not block')
out['interpretation']='Synthetic only: one missing ticker can be silently omitted if absent from the final game receipt; this does not establish real-world occurrence or quote executability.'
dest=HERE/'synthetic_results.json'
if dest.exists(): assert json.loads(dest.read_text()) == out
else:
    with dest.open('x', encoding='utf8') as f:
        json.dump(out,f,indent=2,sort_keys=True); f.write('\n')
print(json.dumps(out,indent=2,sort_keys=True))
