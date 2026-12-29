#!/usr/bin/env python3
"""Placer probability policy study. Read-only, paper/diagnostic. Seed 20261202, 2000 whole-game bootstrap draws.
Reproduces Blindspots build2 gate subset of k_legs.parquet, scores model_p / cal_p (engine.alt_ladder.cal_prob, NBA cell) /
ask / ask-bias / pooled blend game-clustered, train/check/last2 split, and re-prices the 7 Dec 2 tickets."""
import sys, json, math, numpy as np, pandas as pd
ROOT = '/workspace/master-betting'; sys.path.insert(0, ROOT)
from engine import alt_ladder as AL
P = AL.load_params(); SEED = 20261202; REPS = 2000
OUT = {}
def pr(*a):
    print(*a, flush=True)

d = pd.read_parquet(f'{ROOT}/research/mass_search/data/k_legs.parquet')
nba = d[d.league == 'nba'].copy()
nba['fee'] = np.ceil(0.07 * nba.ask * (1 - nba.ask) * 100 - 1e-9) / 100
nba['cal_p'] = [AL.cal_prob(m, a, 'nba', 'PROP_player', P) for m, a in zip(nba.model_p, nba.ask)]  # cal_prob applied to EVERY leg (intended)
# pool.py line 94 actually serves: cal_prob for YES legs, RAW model_p for NO legs
nba['cal_p_pool'] = np.where(nba.side == 'yes', nba.cal_p, nba.model_p)
D0, D1 = '2026-11-06', '2026-11-29'
def gate(df, col):
    p = df[col]
    return df[(df.day >= D0) & (df.day <= D1) & (p >= 0.6) & (df.ask <= 0.94) & (p >= df.ask + df.fee + 0.01) & (p - df.ask <= 0.15)].copy()

SUB = {}
SUB['A_gate_model_p(served)'] = gate(nba, 'model_p')
SUB['B_gate_model_p_excl_saturated'] = SUB['A_gate_model_p(served)'][~SUB['A_gate_model_p(served)'].model_p_saturated]
raw = gate(nba, 'model_p_raw')
SUB['C_gate_model_p_raw(old unclamped pool)'] = raw
SUB['D_gate_model_p_raw_excl_saturated'] = raw[~raw.model_p_saturated]
for k, v in SUB.items():
    pr(f'{k}: n={len(v)} games={v.game.nunique()} days={v.day.nunique()} hit={v.y.mean():.4f} ask={v.ask.mean():.4f} model_p={v.model_p.mean():.4f} model_raw={v.model_p_raw.mean():.4f} sat_rows={int(v.model_p_saturated.sum())} NaN_model_p={int(v.model_p.isna().sum())}')
    OUT[k] = dict(n=len(v), games=int(v.game.nunique()), hit=float(v.y.mean()), ask=float(v.ask.mean()), model_p=float(v.model_p.mean()) if v.model_p.notna().any() else None,
                  model_raw=float(v.model_p_raw.mean()), sat_rows=int(v.model_p_saturated.sum()))

def boot_mean(x, games, reps=REPS, seed=SEED):
    rng = np.random.default_rng(seed); u, inv = np.unique(games, return_inverse=True)
    S = np.bincount(inv, weights=x); N = np.bincount(inv).astype(float)
    idx = rng.integers(0, len(u), size=(reps, len(u)))
    b = S[idx].sum(1) / N[idx].sum(1)
    return float(x.mean()), float(np.percentile(b, 2.5)), float(np.percentile(b, 97.5))

def fmt(t, nd=4): return f'{t[0]:+.{nd}f} [{t[1]:+.{nd}f}, {t[2]:+.{nd}f}]'

sat = SUB['C_gate_model_p_raw(old unclamped pool)']; sat = sat[sat.model_p_saturated]
pr(f'saturated rows in raw-gated set: n={len(sat)} hit={sat.y.mean():.3f} ask={sat.ask.mean():.3f} raw_p mean={sat.model_p_raw.mean():.3f} sides={sat.side.value_counts().to_dict()}')
OUT['saturated_in_raw_gate'] = dict(n=len(sat), hit=float(sat.y.mean()), ask=float(sat.ask.mean()))
pr('side mix in gate subset A:', A_side := SUB['A_gate_model_p(served)'].side.value_counts().to_dict())
# ---- bias + blend, fitted on TRAIN (Nov 6-20) only
TR_END, CK_END = '2026-11-20', '2026-11-27'
A = SUB['A_gate_model_p(served)']
tr = A[A.day <= TR_END]
bias_gate_train = float((tr.ask - tr.y).mean())
univ = nba[(nba.day >= D0) & (nba.day <= TR_END) & (nba.ask >= 0.5) & (nba.ask <= 0.94)]
bias_univ_train = float((univ.ask - univ.y).mean())
univ_all = nba[(nba.day >= D0) & (nba.day <= D1) & (nba.ask >= 0.5) & (nba.ask <= 0.94)]
bias_univ_all = float((univ_all.ask - univ_all.y).mean())
# OLS on train gate subset: y - ask = c + w*(model - ask)
X = np.c_[np.ones(len(tr)), (tr.model_p - tr.ask).values]; beta = np.linalg.lstsq(X, (tr.y - tr.ask).values, rcond=None)[0]
c_blend, w_blend = float(beta[0]), float(beta[1])
pr(f'\nbias (ask-hit): gate-train {bias_gate_train:+.4f} ; all NBA ask .5-.94 train {bias_univ_train:+.4f} ; all NBA ask .5-.94 Nov6-29 {bias_univ_all:+.4f}; fixed 0.015 used as the "ask-1.5pt" arm')
pr(f'pooled blend (OLS on train gate subset n={len(tr)}): p = ask + ({c_blend:+.4f}) + {w_blend:.3f}*(model-ask)')
BIAS = 0.015
OUT['params'] = dict(bias_gate_train=bias_gate_train, bias_univ_train=bias_univ_train, bias_univ_all=bias_univ_all, bias_fixed=BIAS, blend_c=c_blend, blend_w=w_blend, cal_prob_nba_w=P['leg_prob']['nba|prop']['w'])

def probs(df):
    ask = df.ask.values; m = df.model_p.values; mm = np.where(np.isnan(m), ask, m)
    return {'model_p (served/raw)': mm, 'cal_p (cal_prob NBA w=0.13)': df.cal_p.values, 'pool.py cal_p (YES cal_prob, NO raw)': df.cal_p_pool.values, 'ask': ask,
            'ask-0.015': ask - BIAS, 'pooled blend (train OLS)': ask + c_blend + w_blend * (mm - ask)}
def brier(p, y): return (p - y) ** 2
def logloss(p, y):
    p = np.clip(p, 1e-6, 1 - 1e-6); return -(y * np.log(p) + (1 - y) * np.log(1 - p))

def score(df, label):
    y = df.y.values.astype(float); g = df.game.values; Pm = probs(df); res = {}
    pr(f'\n=== {label}: n={len(df)} games={df.game.nunique()} days={df.day.nunique()}  hit={y.mean():.4f} ask={df.ask.mean():.4f} model={np.nanmean(df.model_p):.4f}')
    pr(f'  y-model {fmt(boot_mean(y-Pm["model_p (served/raw)"], g))} | y-ask {fmt(boot_mean(y-Pm["ask"], g))} | y-cal_p {fmt(boot_mean(y-Pm["cal_p (cal_prob NBA w=0.13)"], g))}')
    res['y_minus_model'] = boot_mean(y - Pm['model_p (served/raw)'], g); res['y_minus_ask'] = boot_mean(y - Pm['ask'], g); res['y_minus_cal_p'] = boot_mean(y - Pm['cal_p (cal_prob NBA w=0.13)'], g)
    res['n'] = len(df); res['games'] = int(df.game.nunique()); res['hit'] = float(y.mean())
    pr(f'  {"prob":32s} {"Brier":>8s} {"Brier-Brier(ask) [95% CI]":>34s} {"logloss":>8s} {"LL-LL(ask) [95% CI]":>34s}')
    for k, p in Pm.items():
        bb, ll = brier(p, y), logloss(p, y); ba, la = brier(Pm['ask'], y), logloss(Pm['ask'], y)
        db, dl = boot_mean(bb - ba, g), boot_mean(ll - la, g)
        pr(f'  {k:32s} {bb.mean():8.5f} {fmt(db,5):>34s} {ll.mean():8.5f} {fmt(dl,5):>34s}')
        res[k] = dict(brier=float(bb.mean()), logloss=float(ll.mean()), d_brier_vs_ask=db, d_ll_vs_ask=dl, mean_p=float(p.mean()))
    return res

WIN = {'ALL Nov6-29': lambda x: x, 'TRAIN Nov6-20 (blend fit here: in-sample)': lambda x: x[x.day <= TR_END],
       'CHECK Nov21-27': lambda x: x[(x.day > TR_END) & (x.day <= CK_END)], 'LAST2 Nov28-29': lambda x: x[x.day > CK_END],
       'OOS (check+last2) Nov21-29': lambda x: x[x.day > TR_END]}
OUT['scores'] = {}
for sk in ['A_gate_model_p(served)', 'B_gate_model_p_excl_saturated', 'C_gate_model_p_raw(old unclamped pool)', 'D_gate_model_p_raw_excl_saturated']:
    for wk, f in WIN.items():
        if sk[0] in 'BC' and wk not in ('ALL Nov6-29',): continue
        if sk[0] == 'D' and wk not in ('ALL Nov6-29', 'OOS (check+last2) Nov21-29'): continue
        df = f(SUB[sk])
        if len(df) < 20: pr(f'\n=== {sk} / {wk}: n={len(df)} too small'); continue
        if sk[0] in 'CD':
            # model_p served is NaN on saturated rows; for raw-gated variants score the raw p as "model_p"
            df = df.copy(); df['model_p'] = df.model_p_raw
            df['cal_p'] = [AL.cal_prob(m, a, 'nba', 'PROP_player', P) for m, a in zip(df.model_p, df.ask)]
            df['cal_p_pool'] = np.where(df.side == 'yes', df.cal_p, df.model_p)
        OUT['scores'][f'{sk} | {wk}'] = score(df, f'{sk} | {wk}')

# ---- tickets
pr('\n\n######## TICKET RE-PRICING (7 placed Dec 2 tickets) ########')
L = [json.loads(l) for l in open(f'{ROOT}/data/real_kalshi_combos.jsonl')][-7:]
assert [r['tag'] for r in L] == ['Ma', 'Sa', 'Ta', 'Va', 'Xa', 'Ya', 'Za']
rows = []
for r in L:
    legs = r['legs']; mult = r['filled_allin_mult']
    ask_j = math.prod(l['ask'] for l in legs)
    assert abs(ask_j - r['ask_joint']) < 1e-9, (r['tag'], ask_j, r['ask_joint'])
    def prod_(f): return math.prod(f(l) for l in legs)
    nb = lambda l: l['sport'] == 'nba'
    mp = lambda l: l['model_p']
    cal_re = lambda l: AL.cal_prob(l['model_p'], l['ask'], 'nba', 'PROP_player', P)
    choices = {
        'logged cal_use (raw NBA model_p; CBB p_cal)': prod_(lambda l: l['cal_use']),
        'raw model_p on all legs (CBB model_p)': prod_(mp),
        'stored leg cal_p (pool.py: NO legs = raw), CBB stored cal_use': prod_(lambda l: l['cal_p']),
        'cal_prob recomputed NBA, CBB at stored cal_use': prod_(lambda l: cal_re(l) if nb(l) else l['cal_use']),
        'cal_prob recomputed NBA, CBB at ask': prod_(lambda l: cal_re(l) if nb(l) else l['ask']),
        'ask product (posted)': ask_j,
        'ask-0.015 NBA, CBB at ask': prod_(lambda l: l['ask'] - BIAS if nb(l) else l['ask']),
        'ask-0.015 all legs': prod_(lambda l: l['ask'] - BIAS),
        'pooled blend NBA, CBB at ask': prod_(lambda l: (l['ask'] + c_blend + w_blend * (l['model_p'] - l['ask'])) if nb(l) else l['ask']),
        'Blindspots hist offset 0.973*ask NBA, CBB at ask': prod_(lambda l: 0.973 * l['ask'] if nb(l) else l['ask']),
    }
    rows.append(dict(tag=r['tag'], n=len(legs), n_nba=sum(nb(l) for l in legs), mult=mult, stake=r['stake_allin'], logged_cal_EV=r['cal_EV_filled'], ev={k: v * mult for k, v in choices.items()}, joint=choices))
names = list(rows[0]['ev'].keys())
pr('EV per $1 staked (= joint p x filled all-in multiple; same-game dependence ignored, Strategy Lab Exp132 says ratio ~1.05-1.2 at 15-40 legs)')
pr(f'{"tag":3s} {"legs":>4s} {"nba":>3s} {"mult":>7s} {"loggedEV":>8s} ' + ' '.join(f'[{i}]' .rjust(6) for i in range(len(names))))
for i, n_ in enumerate(names): pr(f'   [{i}] {n_}')
for r in rows:
    pr(f'{r["tag"]:3s} {r["n"]:4d} {r["n_nba"]:3d} {r["mult"]:7.1f} {r["logged_cal_EV"]:8.3f} ' + ' '.join(f'{r["ev"][n_]:6.3f}' for n_ in names))
tot_stake = sum(r['stake'] for r in rows)
pr(f'total all-in stake ${tot_stake:.4f}')
pr('expected payout $ by choice (EV x stake) and expected P&L:')
for i, n_ in enumerate(names):
    ep = sum(r['ev'][n_] * r['stake'] for r in rows); pr(f'  [{i}] payout ${ep:7.3f}  P&L ${ep-tot_stake:+7.3f}  EV/$ {ep/tot_stake:.3f}')
OUT['tickets'] = dict(rows=[dict(tag=r['tag'], n=r['n'], n_nba=r['n_nba'], mult=r['mult'], stake=r['stake'], logged_cal_EV=r['logged_cal_EV'], ev=r['ev']) for r in rows], total_stake=tot_stake,
                      expected_payout={n_: sum(r['ev'][n_] * r['stake'] for r in rows) for n_ in names})
# stored-cal_p check: pool's cal_p vs recomputed
cr = lambda l: AL.cal_prob(l['model_p'], l['ask'], 'nba', 'PROP_player', P)
nbl = [l for r in L for l in r['legs'] if l['sport'] == 'nba']
no = [l for l in nbl if l['side'] == 'no']; yes = [l for l in nbl if l['side'] == 'yes']
pr(f'\nNBA legs in the 7 tickets: {len(nbl)} (YES {len(yes)}, NO {len(no)}); CBB legs {sum(len(r["legs"]) for r in L)-len(nbl)}')
pr('NO legs: stored cal_p == model_p exactly in %d/%d; stored cal_use == model_p in %d/%d' % (sum(abs(l['cal_p']-l['model_p'])<1e-12 for l in no), len(no), sum(abs(l['cal_use']-l['model_p'])<1e-12 for l in no), len(no)))
pr('YES legs: stored cal_p vs cal_prob recomputed max abs diff %.5f ; stored cal_use == model_p in %d/%d' % (max(abs(l['cal_p']-cr(l)) for l in yes), sum(abs(l['cal_use']-l['model_p'])<1e-12 for l in yes), len(yes)))
pr('mean over NBA legs: ask %.4f model_p %.4f cal_prob %.4f' % (np.mean([l['ask'] for l in nbl]), np.mean([l['model_p'] for l in nbl]), np.mean([cr(l) for l in nbl])))
OUT['ticket_leg_audit'] = dict(nba=len(nbl), yes=len(yes), no=len(no))
json.dump(OUT, open('results.json', 'w'), indent=1, default=float)
