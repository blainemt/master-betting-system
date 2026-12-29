"""Independent R5 artifact/price/gate audit, plus synthetic fit and cluster checks."""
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
    result = json.loads((OUT/'results_r5.json').read_text())
    protocol = subprocess.check_output(['git', 'show', '383a68f:research/edge_lab/HYPOTHESES_R5.md'], cwd=ROOT)
    assert hashlib.sha256(protocol).hexdigest() == result['protocol_sha256'] == run.digest(OUT/'HYPOTHESES_R5.md')
    assert run.digest(ROOT/'data/odds_hist.db') == result['source_db_sha256']
    assert run.digest(OUT/'r5_predictions.csv') == result['predictions_sha256']
    rows = list(csv.DictReader((OUT/'r5_predictions.csv').open()))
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
        for k, column in [('A','ll_gain_nv'),('B','ll_gain_base'),('C','profit')]:
            z = [r for r in cohort if k!='C' or r['selected']=='True']
            e = h['endpoints'][k]; endpoints.append(e)
            assert len(z)==e['n'] and len({r['event_id'] for r in z})==e['games']
            if z:
                assert math.isclose(sum(float(r[column]) for r in z)/len(z),e['effect'],abs_tol=1e-12)
        assert max(h['train_dates']) < min(h['test_dates'])
    # Independently calculate BH without the runtime helper.
    order = sorted(range(9),key=lambda i:endpoints[i]['p']); q = [1.]*9; last=1.
    for rank in range(9,0,-1):
        i=order[rank-1];last=min(last,endpoints[i]['p']*9/rank);q[i]=last
    assert all(math.isclose(a,b['q'],abs_tol=1e-12) for a,b in zip(q,endpoints))
    run.self_checks()
    # Synthetic uninformative identity effects must reproduce the nuisance model.
    train = [dict(features=[float(i%7)],pid='one',p0=.5,y=i%2) for i in range(140)]
    test = [dict(features=[2.],pid='unseen',p0=.5)]
    p, fit = run.fit_predict(train,test,1,True)
    assert fit['unseen_test_player_rows']==1 and 0<float(p[0])<1
    # Paper monitoring only; do not recompute tests or overwrite scorecards/ledgers.
    card = json.loads((ROOT/'data/iteration/pick_scorecard.json').read_text())
    gap = card['groups']['angle']['paper:gap_scan']['gap_review']
    dbc = sqlite3.connect(f'file:{ROOT / "data/master.db"}?mode=ro',uri=True);dbc.row_factory=sqlite3.Row
    first={}
    for row in dbc.execute("SELECT id,leg_key,venue,flags,shown_at,start_utc,close_at,close_snapshot_json,result FROM pick_log WHERE flags LIKE '%paper:gap_scan%' ORDER BY shown_at,id"):
        r=dict(row);first.setdefault((r['leg_key'],r['venue']),r)
    dbc.close()
    audits={}
    for bucket in ('[5,10)','all'):
        z=[r for r in first.values() if bucket=='all' or 'gap_bucket:'+bucket in json.loads(r['flags'])]
        audits[bucket]=dict(frozen_current=len(z), binary_settled=sum(r['result'] in ('win','loss') for r in z),
            unknown_adjusted_payout=sum('artifact:dabble-adjusted-multiplier-unknown' in json.loads(r['flags']) for r in z),
            missing_pick_log_close_snapshot=sum(not r['close_snapshot_json'] for r in z),
            stop_flags=sum(any(f.startswith('paper:stop:') for f in json.loads(r['flags'])) for r in z))
    audit=dict(checks_passed=True,artifact_rows=len(rows),source_offered_prices_verified=2*len(rows),
               tests='protocol commitment/hash, source hash, actual offered prices, pregame time, seasons, whole-game bootstrap self-checks, exact selections/returns, loss gains, nine-test BH, unseen-player synthetic fit',
               paper_scorecard_at=card['at'], paper_numeric_flags=gap,paper_provenance_audit=audits,
               paper_limitations=[
                   'Existing gap_scan.review numeric go omits the preregistered no-integrity-fault condition.',
                   'Its frozen Dabble adjusted-multiplier-unknown rows have no verified executable single-leg payout.',
                   'pick_log.close_at is not the sharp reference receipt time: gap_scan.close_details overwrites fair but leaves close_at from generic close_for.',
                   'Missing sharp-close receipt provenance prevents certifying no integrity faults; no new paper GO is certified.',
                   'Current frozen counts include new ungraded entries after the saved scorecard. Settled binary counts agree; monitoring is not a new R5 inferential test.'])
    (OUT/'r5_validation.json').write_text(json.dumps(audit,indent=2)+'\n')
    print(json.dumps({k:v for k,v in audit.items() if k not in ('paper_numeric_flags','paper_provenance_audit','paper_limitations')},indent=2))


if __name__=='__main__':
    main()
