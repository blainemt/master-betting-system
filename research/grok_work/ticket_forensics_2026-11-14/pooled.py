"""Pool Nov 10 / Nov 12 / Nov 13 Kalshi-settled rule-eligible legs; break down by market type and side.
Game clusters are day-qualified. Exploratory (not pre-registered) -> any finding becomes a Nov 14-16 prereg."""
import json, sys, collections
sys.path.insert(0, '.')
import analyze_lib as A
rows = []
for D in ('nov10', 'nov12_oneoff'):
    for r in json.load(open(f'rep_{D}.json'))['rows']: r['game'] = D + '|' + r['game']; r['day'] = D; rows.append(r)
# rebuild Nov 13 rule rows the same way replicate.py does
import subprocess
subprocess.run(['python3', 'replicate.py', 'nov13_oneoff'], check=True, capture_output=True)
for r in json.load(open('rep_nov13_oneoff.json'))['rows']: r['game'] = 'nov13|' + r['game']; r['day'] = 'nov13'; rows.append(r)
out = {'all': A.summ(rows)}
for mk in ('SPREAD', 'TOTAL', 'TEAM_TOTAL'):
    sub = [r for r in rows if r['market'] == mk]
    out[mk] = A.summ(sub)
    out[mk + '_by_side'] = {s: A.summ([r for r in sub if r['side'] == s]) for s in ('yes', 'no')}
    out[mk + '_by_day'] = {d: A.summ([r for r in sub if r['day'] == d]) for d in ('nov10', 'nov12_oneoff', 'nov13')}
out['PROP'] = A.summ([r for r in rows if r['kind'] == 'PROP'])
out['GAME_exSPREAD'] = A.summ([r for r in rows if r['kind'] == 'GAME' and r['market'] != 'SPREAD'])
json.dump(out, open('pooled.json', 'w'), indent=1)
for k, v in out.items(): print(k, json.dumps(v)[:600])
