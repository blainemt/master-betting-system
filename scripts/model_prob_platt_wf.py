"""Offline date-held-out calibration experiment. Never changes runtime weights/defaults.

Run from any directory: python3 scripts/model_prob_platt_wf.py
"""
import json
import math
import sqlite3
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.cal89_report import load, history_freezes, joint
from engine import parlay_rules
from scripts.model_reliability import calibration_curve, wilson


def L(p):
    p = min(1-1e-6, max(1e-6, p))
    return math.log(p/(1-p))


def S(x):
    return 1/(1+math.exp(-max(-35., min(35., x))))


def ll(p, y):
    p = min(1-1e-6, max(1e-6, p))
    return -(y*math.log(p)+(1-y)*math.log(1-p))


def fit(rows):
    """Ridge Platt fit, identity-centered prior; bounded Newton steps for separation."""
    a, b = 0., 1.
    for _ in range(100):
        ga, gb, haa, hab, hbb = a, b-1, 1., 0., 1.
        for x, y in rows:
            p = S(a+b*x); g = p-y; w = p*(1-p)
            ga += g; gb += g*x; haa += w; hab += w*x; hbb += w*x*x
        det = haa*hbb-hab*hab
        da, db = (hbb*ga-hab*gb)/det, (haa*gb-hab*ga)/det
        scale = max(1., abs(da), abs(db))
        a -= da/scale; b -= db/scale
        if max(abs(da), abs(db)) < 1e-8: break
    return a, b


def metrics(rows, field='p'):
    n = len(rows)
    if not n: return dict(n=0, hit_rate=None, mean_prediction=None, calibration_gap=None, brier=None, log_loss=None, wilson95=None)
    hit = sum(r['y'] for r in rows)/n
    pred = sum(r[field] for r in rows)/n
    return dict(n=n, hit_rate=hit, mean_prediction=pred, calibration_gap=pred-hit,
                brier=sum((r[field]-r['y'])**2 for r in rows)/n,
                log_loss=sum(ll(r[field], r['y']) for r in rows)/n,
                wilson95=wilson(sum(r['y'] for r in rows), n))


def walk_forward(rows, min_train=30):
    """Choose shrink on earlier dates only. Ask methods use paired priced rows only."""
    dates = sorted({r['date'] for r in rows}); folds = []
    for date in dates[1:]:
        train = [r for r in rows if r['date'] < date]
        test = [r for r in rows if r['date'] == date]
        if len(train) < min_train: continue
        a, b = fit([(L(r['p']), r['y']) for r in train])
        priced = [r for r in train if r.get('ask') is not None and 0 < r['ask'] <= 1]
        alpha = min((0., .25, .5, .75, 1.), key=lambda w: sum(ll((1-w)*r['p']+w*r['ask'], r['y']) for r in priced)) if len(priced) >= min_train else None
        methods = {}
        for method in ('platt', 'shrink_ask'):
            evaluated = []
            for r in test:
                if method == 'shrink_ask' and (alpha is None or r.get('ask') is None or not 0 < r['ask'] <= 1): continue
                pred = S(a+b*L(r['p'])) if method == 'platt' else (1-alpha)*r['p']+alpha*r['ask']
                evaluated.append(dict(r, adjusted=pred))
            raw_high = [r for r in evaluated if r['p'] >= .89]
            selected = [r for r in evaluated if r['adjusted'] >= .89]
            methods[method] = dict(n=len(evaluated), raw=metrics(evaluated), adjusted=metrics(evaluated,'adjusted'),
                raw_ge89=metrics(raw_high), same_raw_ge89_adjusted=metrics(raw_high,'adjusted'),
                adjusted_ge89=metrics(selected,'adjusted'),
                adjusted_joint_n=sum(joint(dict(r,p=r['adjusted'])) for r in evaluated),
                raw_joint_n=sum(joint(r) for r in evaluated),
                adjusted_full_admission_n=sum(parlay_rules.admit(dict(r,p=r['adjusted']))[0] for r in evaluated),
                raw_full_admission_n=sum(parlay_rules.admit(r)[0] for r in evaluated))
        folds.append(dict(train_dates=sorted({r['date'] for r in train}), test_date=date,
                          n_train=len(train), n_test=len(test), train_games=len({r['event_id'] for r in train}),
                          test_games=len({r['event_id'] for r in test}), platt=[a,b], shrink_alpha=alpha, methods=methods))
    return dict(dates=dates, folds=folds)


def main():
    with sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro',uri=True) as c:
        c.row_factory=sqlite3.Row; c.execute('BEGIN')
        rows, conflicts=load(c); history=history_freezes(c)
    for r in rows:
        r['date']=datetime.fromisoformat(r['start_utc'].replace('Z','+00:00')).astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat()
    cohorts = {}
    for source in sorted({r['source'] for r in rows}):
        for league in sorted({r['league'] for r in rows if r['source']==source}):
            rs=[r for r in rows if r['source']==source and r['league']==league]
            cohorts[f'{source}/{league}']=dict(n=len(rs), curve=calibration_curve(rs), ge89=metrics([r for r in rs if r['p']>=.89]), walk_forward=walk_forward(rs))
    report=dict(status='NOT-READY', history_status='NOT-YET', conflicting_contracts=conflicts,
        methodology='Retrospective expanding-window evaluation by PT event-start slate date, separately by source/league. Earliest contract capture precedes threshold and grade filtering. Source cohorts overlap; never pool. Minimum 30 earlier-date train rows (diagnostic only). Ridge Platt prior centered on identity. Shrink alpha in {0,.25,.5,.75,1} chosen by earlier-date log loss; real Kalshi asks only, no imputed Dabble asks. Compare raw/adjusted on identical eligible rows and identical raw >=.89 rows; adjusted >=.89 is a different selected cohort. Historical grade availability timestamps are not reconstructed; this is date-held-out retrospective evidence, not an executable forward replay. Official-list hit_prob may include existing market_blend calibration; no new market probability is presented as a raw model estimate. Wilson intervals are descriptive and ignore game correlation. No prospective locked OOS pass; no default/weight/order changes.',
        cohorts=cohorts,history=history)
    dest=ROOT/'research/cal89'; dest.mkdir(exist_ok=True)
    (dest/'w6_calibration_2026-10-28.json').write_text(json.dumps(report,indent=2)+'\n')
    (ROOT/'data/iteration/model_prob_platt_wf.json').write_text(json.dumps(report,indent=2)+'\n')
    lines=['# W6 calibration / shrink — NOT-READY','',report['methodology'],'',
        '| Cohort | Model bucket | N | Mean model | Hit | Wilson 95% |','|---|---|---:|---:|---:|---|']
    pc=lambda x:'—' if x is None else f'{x:.1%}'
    for name,co in cohorts.items():
        for b in co['curve']:
            ci=b['wilson95']; lines.append(f"| {name} | {b['bucket']} | {b['n']} | {pc(b['mean_model'])} | {pc(b['hit_rate'])} | {pc(ci[0])+'–'+pc(ci[1]) if ci else '—'} |")
    lines+=['','## Held-out slate dates','', '| Cohort | Test date | Train/test | Method | Parameter | Raw ≥89 n | Raw mean / hit | Adjusted mean (same rows) | Raw / adjusted log loss (same ≥89) | Adjusted ≥89 n / hit | Joint raw / adjusted |', '|---|---|---|---|---|---:|---|---|---|---|---|']
    for name,co in cohorts.items():
        for f in co['walk_forward']['folds']:
            for method,m in f['methods'].items():
                raw,adj,sel=m['raw_ge89'],m['same_raw_ge89_adjusted'],m['adjusted_ge89']
                lines.append(f"| {name} | {f['test_date']} | {f['n_train']}/{f['n_test']} | {method} | {f['platt'] if method=='platt' else f['shrink_alpha']} | {raw['n']} | {pc(raw['mean_prediction'])} / {pc(raw['hit_rate'])} | {pc(adj['mean_prediction'])} | {raw['log_loss']} / {adj['log_loss']} | {sel['n']} / {pc(sel['hit_rate'])} | {m['raw_joint_n']} / {m['adjusted_joint_n']} |")
    lines+=['','## history_n: NOT-YET','',json.dumps(history,indent=2),'',
        'Grades are joined across exact contracts and freeze versions; only metadata captured before start is used. Unknown history is not zero history or rookie status. No causal shrink comparison can be inferred from descriptive strata.', '',
        '## Recommendation without relaxing 89/90','',
        'Prioritize better supported alternative strikes with captured calibrated model ≥.89 and executable ask ≤.90, model–ask gap ≤.15, plus pregame confirmed starter/in-lineup evidence for props. Main lines near 50–60 cents paired with ≥89 model estimates are disagreement, not validated value. Game lines avoid player-role gates but still need independent calibration and current prices. Live-only is not justified by the one-night replay: freeze live probabilities, bid/ask, time, state and outcomes on multiple future dates, then evaluate first admission per contract and independent games. Do not use repeated scans as independent trials.', '',
        'A readiness pass requires a locked method evaluated on multiple later slate dates, adequate distinct games and ≥89 selected legs, paired log-loss/Brier and calibration improvement, game/date clustered uncertainty, and actual surviving joint-filter legs. A downward recalibration can improve calibration while producing zero ≥89 legs. No promotion, orders, production flag or default change is warranted.']
    (dest/'W6_CALIBRATION_2026-10-28.md').write_text('\n'.join(lines)+'\n')
    print(json.dumps({k:dict(n=v['n'],ge89=v['ge89'],folds=len(v['walk_forward']['folds'])) for k,v in cohorts.items()},indent=2))


if __name__=='__main__': main()
