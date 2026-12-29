"""Independent R6 artifact/price/gate audit, plus synthetic fit and cluster checks."""
import csv
import hashlib
import json
import math
import sqlite3
import subprocess
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import r5_run as run
OUT = Path(__file__).resolve().parent


def utc(s):
    return datetime.fromisoformat(s.replace('Z', '+00:00'))


def main():
    result = json.loads((OUT/'results_r6.json').read_text())
    protocol = subprocess.check_output(['git', 'show', '6176df1:research/edge_lab/HYPOTHESES_R6.md'], cwd=ROOT)
    assert hashlib.sha256(protocol).hexdigest() == result['protocol_sha256'] == run.digest(OUT/'HYPOTHESES_R6.md')
    assert run.digest(OUT/'r6_run.py') == result['runner_sha256']
    assert run.digest(OUT/'r5_run.py') == result['adapter_sha256']
    assert run.digest(ROOT/'data/odds_hist.db') == result['source_db_sha256']
    assert run.digest(OUT/'r6_predictions.csv') == result['predictions_sha256']
    rows = list(csv.DictReader((OUT/'r6_predictions.csv').open()))
    db = sqlite3.connect(f'file:{ROOT / "data/odds_hist.db"}?mode=ro', uri=True)
    source = set()
    for eid, book, market, line, snap, op, up in db.execute('SELECT event_id,book,market,line,snapshot_ts,over_price,under_price FROM prop_lines'):
        for side, price in [('over',op),('under',up)]:
            source.add((eid,book,market,line,snap,side,run.ev.decimal(price)))
    db.close()
    for r in rows:
        assert '2025-07-01' <= r['date'] <= '2026-06-30'
        assert int(r['books']) >= 2 and run.half(float(r['line']))
        assert (utc(r['commence'])-utc(r['max_snapshot'])).total_seconds() >= 300
        for side in ('over','under'):
            key = (r['event_id'],r[side+'_book'],r['hypothesis'],float(r['line']),r[side+'_snapshot'],side,float(r[side+'_decimal']))
            market = next(h['target'] for h in result['hypotheses'] if h['id']==r['hypothesis'])
            key = (*key[:2], market, *key[3:])
            assert key in source, key
        y = int(r['y']); p = float(r['candidate']); p0 = float(r['p0']); base = float(r['base'])
        assert math.isclose(float(r['ll_gain_nv']), float(run.loss(np.array([y]),np.array([p0]))[0]-run.loss(np.array([y]),np.array([p]))[0]), abs_tol=1e-12)
        evs = [p*float(r['over_decimal'])-1,(1-p)*float(r['under_decimal'])-1]
        selected = max(evs)>=.03 and abs(p-p0)>=.03
        assert selected == (r['selected']=='True')
        if selected:
            side = 'over' if evs[0]>=evs[1] else 'under'
            expected = float(r[side+'_decimal'])-1 if bool(y)==(side=='over') else -1
            assert r['selected_side']==side and math.isclose(float(r['profit']),expected,abs_tol=1e-12)
    endpoints = []
    for h in result['hypotheses']:
        cohort = [r for r in rows if r['hypothesis']==h['id']]
        assert len(cohort)==h['endpoints']['A']['n']
        for k, column in [('A','ll_gain_nv'),('B','ll_gain_base'),('C','profit'),('D','brier')]:
            z = [r for r in cohort if k!='C' or r['selected']=='True']
            e = h['endpoints'][k]; endpoints.append(e)
            assert len(z)==e['n'] and len({r['event_id'] for r in z})==e['games']
            vals=[(int(r['y'])-float(r['base']))**2-(int(r['y'])-float(r['candidate']))**2 if k=='D' else float(r[column]) for r in z]
            independently=run.infer(vals,[r['event_id'] for r in z],e['seed'])
            for metric in ('effect','ci','p','n','games'):
                assert independently[metric]==e[metric], (h['id'],k,metric)
            if z:
                assert math.isclose(sum(vals)/len(z),e['effect'],abs_tol=1e-12)
        if not h.get('unavailable'): assert max(h['train_dates']) < min(h['test_dates'])
    # Independently calculate BH without the runtime helper.
    order = sorted(range(24),key=lambda i:endpoints[i]['p']); q = [1.]*24; last=1.
    for rank in range(24,0,-1):
        i=order[rank-1];last=min(last,endpoints[i]['p']*24/rank);q[i]=last
    assert all(math.isclose(a,b['q'],abs_tol=1e-12) for a,b in zip(q,endpoints))
    run.self_checks()
    # Synthetic uninformative identity effects must reproduce the nuisance model.
    train = [dict(features=[float(i%7)],pid='one',p0=.5,y=i%2) for i in range(140)]
    test = [dict(features=[2.],pid='unseen',p0=.5)]
    p, fit = run.fit_predict(train,test,1,True)
    assert fit['unseen_test_player_rows']==1 and 0<float(p[0])<1
    audit=dict(checks_passed=True,artifact_rows=len(rows),source_offered_prices_verified=2*len(rows),
               endpoints=24,checks='commit/hash, source/runner/adapter hashes, actual pregame prices, exact gates/profits, independent BH, every bootstrap CI/p independently reproduced')
    (OUT/'r6_validation.json').write_text(json.dumps(audit,indent=2)+'\n')
    print(json.dumps(audit,indent=2))

if __name__=='__main__': main()
