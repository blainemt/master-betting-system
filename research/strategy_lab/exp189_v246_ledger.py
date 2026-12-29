"""IDEA-246 / V-246a forward ledger (frozen rule: exp189_v246_RULE_frozen.md). Idempotent; run by the cycle routine; no daemon. Paper/read-only.
Usage: python3 exp189_v246_ledger.py [--start YYYY-MM-DD] [--ledger PATH] [--nolook]   (defaults: start 2026-12-05, real ledger/look files). --start earlier than 2026-12-05 is for self-tests only and needs --ledger to a scratch path and --nolook."""
import sys, json, os, math, time, argparse, numpy as np, pandas as pd
SD = '/workspace/master-betting/research/strategy_lab'
ap = argparse.ArgumentParser(); ap.add_argument('--start', default='2026-12-05'); ap.add_argument('--ledger', default=f'{SD}/exp189_v246_ledger.jsonl'); ap.add_argument('--nolook', action='store_true'); a_ = ap.parse_args()
if a_.start < '2026-12-05' and (not a_.nolook or a_.ledger == f'{SD}/exp189_v246_ledger.jsonl'): sys.exit('REFUSED: earlier --start is self-test only (needs --nolook and a scratch --ledger)')
LOOK = f'{SD}/exp189_v246_look.json'; NEED_N = 300; NEED_NIGHTS = 30; B = 2000; SEED = 246; LO, HI = 0.65, 0.85
src = open(f'{SD}/leg_selection_grid.py').read(); cut = src.index('# ---------------- U2: k_legs'); sys.argv = ['x']
ns = {'__name__': 'gridprefix', '__file__': f'{SD}/leg_selection_grid.py'}; exec(compile(src[:cut], 'gridprefix', 'exec'), ns)
D, _ = ns['load_u1'](); D = D[(D.lg == 'nba') & (D.fam == '1Q_TOTAL') & (D.day >= a_.start)]
excl = int((~D.binary).sum()); D = D[D.binary & (D.a >= LO) & (D.a < HI)]
led = [json.loads(l) for l in open(a_.ledger)] if os.path.exists(a_.ledger) else []; have = {(r['ticker'], r['side']) for r in led}; new = []
for r in D.itertuples():
    if (r.ticker, r.side) in have: continue
    new.append(dict(day=r.day, gm=r.gm, ticker=r.ticker, side=r.side, a=float(r.a), y=float(r.y), thr=None if pd.isna(r.thr) else float(r.thr), spread=float(r.spread), r=float((r.y - r.a - 0.07 * r.a * (1 - r.a)) * 100)))
if new:
    with open(a_.ledger, 'a') as f:
        for r in new: f.write(json.dumps(r) + '\n')
led += new; df = pd.DataFrame(led)
def boot(x, col):
    g = x.groupby('gm'); S = g[col].sum().values; N = g[col].size().values; rng = np.random.default_rng(SEED); n = len(S)
    if n < 2: return None
    o = np.empty(B)
    for i in range(B): k = rng.integers(n, size=n); o[i] = S[k].sum() / N[k].sum()
    return [round(float(np.percentile(o, 2.5)), 3), round(float(np.percentile(o, 97.5)), 3)]
def summ(x):
    if len(x) == 0: return dict(n_legs=0)
    x = x.assign(gross=(x.y - x.a) * 100)
    return dict(n_legs=int(len(x)), n_games=int(x.gm.nunique()), n_days=int(x.day.nunique()), date_min=x.day.min(), date_max=x.day.max(), mean_ask=round(float(x.a.mean()), 4), hit=round(float(x.y.mean()), 4), gross_pp=round(float(x.gross.mean()), 3), gross_CI95=boot(x, 'gross'), r_pp=round(float(x.r.mean()), 3), r_CI95=boot(x, 'r'), flag='TOO SHORT (n_days<14)' if x.day.nunique() < 14 else 'ok')
no = df[df.side == 'no'] if len(df) else df; yes = df[df.side == 'yes'] if len(df) else df
n_no = len(no); nights = int(no.day.nunique()) if n_no else 0
print(f'IDEA-246 ledger: start {a_.start}; +{len(new)} new legs ({len(led)} total: NO {n_no}, YES control {len(yes)}); NO nights {nights}; excluded non-binary rows this pass {excl}')
gate = n_no >= NEED_N or nights >= NEED_NIGHTS
if os.path.exists(LOOK) and not a_.nolook: print('LOOK ALREADY TAKEN (exp189_v246_look.json); a second look is refused.'); sys.exit(0)
if not gate: print(f'STATUS WAITING: look at n_no >= {NEED_N} or {NEED_NIGHTS} nights (now {n_no} / {nights}); no verdict before the look.'); sys.exit(0)
if a_.nolook: print('gate met, --nolook: no look written (self-test)', json.dumps(dict(NO=summ(no), YES_control=summ(yes)))[:600]); sys.exit(0)
res = dict(taken_pt=time.strftime('%Y-%m-%d %H:%M'), rule='exp189_v246_RULE_frozen.md', NO_primary=summ(no), YES_control=summ(yes))
p = res['NO_primary']; res['PASS'] = bool(p['r_pp'] >= 2.0 and p['r_CI95'] and p['r_CI95'][0] > 0)
json.dump(res, open(LOOK, 'x'), indent=1, default=str); print('LOOK TAKEN:', json.dumps(res, default=str))
