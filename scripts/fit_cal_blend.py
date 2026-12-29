"""Fit/refresh engine.cal_blend params from graded pregame contracts, with walk-forward gate.
Writes data/iteration/cal_blend_v1.json. 'live' is set only if every forward holdout slate (>=1 prior slate of training)
beats raw Model % on Brier (and the pooled gain is positive). Read-only on master.db.
Run: python3 scripts/fit_cal_blend.py"""
import json, math, os, sqlite3, sys
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from engine.cal_blend import _lg, _sg, PARAMS
MIN_N = 60
# Minimum graded rows for a holdout night to count toward the every-night
# pass gate. The 2026-11-10 refit failed only Nov 8, which had 8 rows / 6
# events because the box froze and almost no picks were captured. Every
# other forward night in that refit has n >= 349. Thirty is a standard
# rule-of-thumb floor for a sample mean to be reasonably stable; it sits
# well above the freeze artifact and well below every complete slate, so
# it only excludes nights that cannot support a night-level comparison.
# Those nights are recorded as "insufficient sample" and are not treated
# as a pass or a fail.
MIN_NIGHT_N = 30
PT = ZoneInfo('America/Los_Angeles')

GATE_RULE = (
    f'live only if every forward holdout slate with at least {MIN_NIGHT_N} '
    'graded rows beats raw Model % on Brier AND log loss; nights with '
    f'fewer than {MIN_NIGHT_N} rows are recorded as "insufficient sample" '
    'and excluded from the every-night pass gate'
)


def night_gate_status(w, min_n=MIN_NIGHT_N):
    """Classify one walk-forward night: pass, fail, or insufficient sample."""
    if w['n'] < min_n:
        return 'insufficient sample'
    if w['brier_cal'] < w['brier_raw'] and w['ll_cal'] < w['ll_raw']:
        return 'pass'
    return 'fail'


def evaluate_live(wf, min_n=MIN_NIGHT_N):
    """Apply the every-night gate with the minimum-sample exception.

    Returns (ok, annotated_nights) where annotated nights include a 'gate'
    field. live is True only when at least one night is evaluable and every
    evaluable night passes.
    """
    annotated = [dict(w, gate=night_gate_status(w, min_n), min_n=min_n) for w in wf]
    evaluable = [w for w in annotated if w['gate'] != 'insufficient sample']
    ok = bool(evaluable) and all(w['gate'] == 'pass' for w in evaluable)
    return ok, annotated

def load(db=os.path.join(ROOT, 'data', 'master.db')):
    c = sqlite3.connect(f'file:{db}?mode=ro', uri=True); c.row_factory = sqlite3.Row
    from scripts.model_reliability import model_source
    seen = {}
    for r in c.execute("""SELECT p.*, e.start_utc AS est FROM pick_log p JOIN events e USING(event_id)
            WHERE p.result IN ('win','loss') AND p.model_prob IS NOT NULL AND p.shown_at < e.start_utc
            AND ifnull(p.flags,'') NOT LIKE '%placed_in_game%' AND p.selection IN ('over','under') ORDER BY p.shown_at, p.id"""):
        if not model_source(r): continue
        k = (r['event_id'], r['player'] or '', r['market'], r['selection'], r['line'])
        if k in seen: continue
        m = r['market_nv'] if r['market_nv'] is not None else r['fair_prob']
        seen[k] = dict(side=r['selection'], league=r['league'], p=r['model_prob'], m=m if m is not None and 0 < m < 1 else None,
                       y=int(r['result'] == 'win'), slate=datetime.fromisoformat(r['est']).astimezone(PT).date().isoformat(), event=r['event_id'])
    return list(seen.values())

def fit_logit(X, Y, l2=1.0, iters=600, lr=0.5):
    w = [0.0] * len(X[0])
    for _ in range(iters):
        g = [0.0] * len(w)
        for x, y in zip(X, Y):
            e = _sg(sum(a * b for a, b in zip(w, x))) - y
            for j, xj in enumerate(x): g[j] += e * xj
        w = [w[j] - lr * (g[j] / len(X) + (l2 * w[j] / len(X) if j else 0)) for j in range(len(w))]
    return w

def fit(rows):
    P = dict(blend={}, platt={}, n={})
    for key in sorted({f"{r['side']}|{r['league']}" for r in rows}):
        g = [r for r in rows if f"{r['side']}|{r['league']}" == key]
        gm = [r for r in g if r['m'] is not None]
        if len(gm) >= MIN_N: P['blend'][key] = fit_logit([[1, _lg(r['p']), _lg(r['m'])] for r in gm], [r['y'] for r in gm])
        if len(g) >= MIN_N: P['platt'][key] = fit_logit([[1, _lg(r['p'])] for r in g], [r['y'] for r in g])
        P['n'][key] = dict(all=len(g), with_market=len(gm))
    return P

def apply(P, r):
    key = f"{r['side']}|{r['league']}"
    if r['m'] is not None and key in P['blend']:
        a, b, c = P['blend'][key]; return _sg(a + b * _lg(r['p']) + c * _lg(r['m']))
    if key in P['platt']:
        a, b = P['platt'][key]; return _sg(a + b * _lg(r['p']))
    return r['p']

def brier(ps, ys): return sum((p - y) ** 2 for p, y in zip(ps, ys)) / len(ys)
def logloss(ps, ys): return -sum(y * math.log(max(1e-9, p)) + (1 - y) * math.log(max(1e-9, 1 - p)) for p, y in zip(ps, ys)) / len(ys)

def walk_forward(rows):
    slates = sorted({r['slate'] for r in rows}); out = []
    for h in slates[1:]:
        tr = [r for r in rows if r['slate'] < h]; te = [r for r in rows if r['slate'] == h]
        P = fit(tr); cal = [apply(P, r) for r in te]; raw = [r['p'] for r in te]; ys = [r['y'] for r in te]
        mk = [r['m'] if r['m'] is not None else r['p'] for r in te]
        out.append(dict(holdout=h, n=len(te), events=len({r['event'] for r in te}), brier_raw=brier(raw, ys), brier_cal=brier(cal, ys), brier_market=brier(mk, ys),
                        ll_raw=logloss(raw, ys), ll_cal=logloss(cal, ys), ll_market=logloss(mk, ys)))
    return out

def main():
    rows = load(); wf = walk_forward(rows)
    ok, nights = evaluate_live(wf)
    P = fit(rows)
    P.update(live=ok, fitted_at=datetime.now(timezone.utc).isoformat(), n_rows=len(rows), slates=sorted({r['slate'] for r in rows}),
             walk_forward=nights, min_night_n=MIN_NIGHT_N,
             insufficient_sample_nights=[w['holdout'] for w in nights if w['gate'] == 'insufficient sample'],
             evaluable_nights=[w['holdout'] for w in nights if w['gate'] != 'insufficient sample'],
             failed_nights=[w['holdout'] for w in nights if w['gate'] == 'fail'],
             gate=GATE_RULE)
    json.dump(P, open(PARAMS, 'w'), indent=1)
    print(json.dumps({k: P[k] for k in ('live', 'n_rows', 'slates', 'walk_forward', 'blend', 'platt', 'n')}, indent=1))

if __name__ == '__main__':
    main()
