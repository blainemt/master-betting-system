#!/usr/bin/env python3
"""Recheck already-published artifacts; never open the live DB or ticket files."""
import csv, gzip, hashlib, json, math
from pathlib import Path

base = Path('research/model_continuous')
rows = [json.loads(line) for line in (base / 'round_225/paired.jsonl').read_text().splitlines() if line.strip()]
prior = json.loads((base / 'round_225/results.json').read_text())
def score(rs):
    return {'n':len(rs), 'hits':sum(r['hit'] for r in rs), 'brier_model_minus_ask':sum((r['p']-r['hit'])**2-(r['ask']-r['hit'])**2 for r in rs)/len(rs) if rs else None}
all_rows=score(rows)
assert all_rows['n']==prior['overall']['n'] and all_rows['hits']==prior['overall']['hits']
assert abs(all_rows['brier_model_minus_ask']-prior['overall']['brier_diff'])<1e-12
nov=score([r for r in rows if '2026-11-01' <= r['ticket_date_pt'] <= '2026-11-30'])
path=base/'round_158/corrected_rows.csv.gz'
prior_clock=json.loads((base/'round_158/corrected_results.json').read_text())
n=0; games=set(); brier=ll=0.
with gzip.open(path,'rt',newline='') as f:
    for r in csv.DictReader(f):
        y=int(r['y']); a=float(r['p_ignore']); b=float(r['p_clock'])
        assert y in (0,1) and 0 <= a <= 1 and 0 <= b <= 1
        def loss(p):
            p=max(.001,min(.999,p)); return -y*math.log(p)-(1-y)*math.log1p(-p)
        brier+=(b-y)**2-(a-y)**2; ll+=loss(b)-loss(a); games.add(r['gid']); n+=1
assert n==prior_clock['overall']['n'] and len(games)==prior_clock['overall']['games'] and prior_clock['n_ask']==0
assert abs(brier/n-prior_clock['overall']['brier_clock_minus_ignore'])<1e-10
assert abs(ll/n-prior_clock['overall']['ll_clock_minus_ignore'])<1e-10
out={'round225_all':all_rows, 'round225_nov_placed_subset':nov, 'nov_caveat':'incomplete previously selected snapshot, not the cited full November universe', 'clock':{'snapshots':n,'games':len(games),'timed_live_ask':0,'brier_clock_minus_ignore':brier/n,'ll_clock_minus_ignore':ll/n,'source_sha256':hashlib.sha256(path.read_bytes()).hexdigest()}}
(base/'round_229/verification.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out,indent=2))
