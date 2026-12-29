#!/usr/bin/env python3
"""Exp 57 = Ideas Bot IDEA-95: does the Kalshi combo maker charge for same-game correlation? PAPER / READ-ONLY, no network, no outcomes used.
Sources (read-only): data/real_kalshi_combos.jsonl + data/real_bets/*_legs.json (fills), research/live_snipe/*/rfqs*.json (RFQ quotes).

COUNTERARGUMENT FIRST: rho ~ 0.03 (Exp 47 TRAIN), so the copula uplift U is ~1 for most combos; log U may have almost no spread, and it rises
with the number of same-game legs, so it is collinear with n_legs. The slope may be unidentified. Prices also embed a leg-count markup
(Exp 6/19b), so n_legs must be in the model.

PREREG (declared before computing; ONE look):
 Fills (F): combos rows with a legs_file where EVERY leg has a fill-time ask in priority entry_ask > live_ask > ask > yes_ask > ask_drafted
   (Exp 19b rule; values > 1 are cents; NOT prod_ask / ask_now / market_ask / pool_ask). Price p = yes_price, else cost / contracts.
 Quotes (Q): every rfqs*.json entry with best_yes in (0,1) and every leg carrying an allowed ask (same priority); p = best_yes
   (= 1 - best maker no_bid). Exact duplicates (same sorted leg tickers and same p) are dropped.
 Leg ask q_i is the ask of the leg's chosen side. Game key = ticker segment 2. U = P_C / P_I with P_I = prod q_i and
   P_C = prod over games of E_G[prod_i Phi((Phi^-1(q_i) - sqrt(rho) G)/sqrt(1-rho))], rho = 0.0325 frozen (no refit), Gauss-Hermite 60 nodes.
 Model: log(p / P_I) = b0 + b1*log U + b2*n_legs + category dummies + quote dummy. Category = modal leg league
   (NBA/NHL/NFL/CFB/CBB/OTHER; MIX if modal share < 0.6); categories with < 5 rows merged into OTHER. OLS; 95% CI for b1 by
   cluster bootstrap over placement nights (PT date), B = 2000, seed 95. Also F-only and Q-only fits.
 Decision for b1: INCONCLUSIVE if sd(log U) < 0.02 or the 95% CI width > 2. Else: CI contains 0 and excludes 1 -> maker does NOT charge for
   correlation (same-game stacks underpriced vs the copula); CI contains 1 and excludes 0 -> maker charges for it (drop IDEA-23);
   otherwise INCONCLUSIVE. Report n, n_nights, the spread of log U, and corr(log U, n_legs).
"""
import os, json, glob, math, collections, numpy as np, pandas as pd
from scipy.stats import norm
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(H, '../..'))
RHO = 0.0325; PL = ['entry_ask', 'live_ask', 'ask', 'yes_ask', 'ask_drafted']
GX, GW = np.polynomial.hermite_e.hermegauss(60); GW = GW / GW.sum()
def legask(l):
    for k in PL:
        v = l.get(k)
        if isinstance(v, (int, float)) and v > 0: return v / 100 if v > 1 else float(v)
    return None
def tkr(l): return l.get('ticker') or l.get('kalshi_ticker') or ''
def league(t):
    for k, v in (('KXNBA', 'NBA'), ('KXNHL', 'NHL'), ('KXNFL', 'NFL'), ('KXNCAAF', 'CFB'), ('KXNCAAMB', 'CBB')):
        if t.startswith(k): return v
    return 'OTHER'
def logU(legs):
    lu = 0.0; g = collections.defaultdict(list)
    for t, q in legs: g[t.split('-')[1] if t.count('-') >= 1 else t].append(q)
    for qs in g.values():
        if len(qs) < 2: continue
        z = norm.ppf(np.clip(qs, 1e-6, 1 - 1e-6))[:, None]; P = norm.cdf((z - math.sqrt(RHO) * GX[None, :]) / math.sqrt(1 - RHO))
        lu += math.log((np.prod(P, 0) * GW).sum()) - float(np.log(qs).sum())
    return lu
def row(legs, p, night, src, ident):
    lg = collections.Counter(league(t) for t, _ in legs); top, n = lg.most_common(1)[0]
    PI = float(np.prod([q for _, q in legs]))
    return dict(src=src, id=ident, night=night, n_legs=len(legs), PI=PI, p=p, y=math.log(p / PI), logU=logU(legs), cat=top if n / len(legs) >= 0.6 else 'MIX',
                n_games=len({t.split('-')[1] for t, _ in legs if t.count('-') >= 1}))
rows, cov = [], collections.Counter()
for r in (json.loads(l) for l in open(os.path.join(R, 'data/real_kalshi_combos.jsonl')) if l.strip()):
    if not r.get('legs_file'): continue
    cov['F_rows_with_legs_file'] += 1
    L = json.load(open(os.path.join(R, r['legs_file'])))
    if isinstance(L, dict): L = L.get('legs') or L.get('selected') or list(L.values())[0]
    legs = [(tkr(l), legask(l)) for l in L if isinstance(l, dict)]
    if not legs or any(q is None or not t for t, q in legs): cov['F_drop_missing_leg_ask'] += 1; continue
    p = r.get('yes_price') or ((r.get('cost') / r.get('contracts')) if r.get('cost') and r.get('contracts') else None)
    if not p or not (0 < p < 1): cov['F_drop_no_price'] += 1; continue
    rows.append(row(legs, float(p), str(r.get('placed_at', ''))[:10], 'fill', r.get('id')))
seen = set()
for f in sorted(glob.glob(os.path.join(R, 'research/live_snipe/*/rfqs*.json'))):
    for k, v in json.load(open(f)).items():
        if not isinstance(v, dict) or 'legs' not in v: continue
        cov['Q_entries'] += 1; p = v.get('best_yes')
        if not isinstance(p, (int, float)) or not (0 < p < 1): cov['Q_drop_no_quote'] += 1; continue
        legs = [(tkr(l), legask(l)) for l in v['legs']]
        if any(q is None or not t for t, q in legs): cov['Q_drop_missing_leg_ask'] += 1; continue
        key = (tuple(sorted(t for t, _ in legs)), round(p, 4))
        if key in seen: cov['Q_drop_duplicate'] += 1; continue
        seen.add(key); rows.append(row(legs, float(p), str(v.get('ts_rfq', ''))[:10], 'quote', f'{os.path.relpath(f, R)}:{k}'))
D = pd.DataFrame(rows); cnt = D.cat.value_counts(); D['cat2'] = D.cat.where(D.cat.map(cnt) >= 5, 'OTHER')
def fit(x):
    cats = sorted(c for c in x.cat2.unique() if c != x.cat2.mode()[0]); X = [np.ones(len(x)), x.logU.values, x.n_legs.values]
    X += [(x.cat2 == c).astype(float).values for c in cats]
    if x.src.nunique() > 1: X.append((x.src == 'quote').astype(float).values)
    X = np.column_stack(X); b, *_ = np.linalg.lstsq(X, x.y.values, rcond=None); return b
def run(x, seed=95):
    if len(x) < 8: return dict(n=len(x), note='too few rows')
    b = fit(x); nights = x.night.unique(); rng = np.random.default_rng(seed); bs = []
    for _ in range(2000):
        s = pd.concat([x[x.night == n] for n in rng.choice(nights, len(nights))])
        try: bs.append(fit(s)[1])
        except Exception: pass
    lo, hi = np.percentile(bs, [2.5, 97.5]); sd = float(x.logU.std())
    if sd < 0.02 or hi - lo > 2: v = 'INCONCLUSIVE'
    elif lo <= 0 <= hi and not (lo <= 1 <= hi): v = 'maker does NOT charge for correlation (stacks underpriced vs copula)'
    elif lo <= 1 <= hi and not (lo <= 0 <= hi): v = 'maker charges for correlation (drop IDEA-23)'
    else: v = 'INCONCLUSIVE'
    return dict(n=len(x), n_nights=len(nights), date_min=x.night.min(), date_max=x.night.max(), b_logU=round(float(b[1]), 3), ci95=[round(float(lo), 3), round(float(hi), 3)],
                b_nlegs=round(float(b[2]), 4), sd_logU=round(sd, 4), logU_pcts=[round(float(q), 4) for q in np.percentile(x.logU, [5, 25, 50, 75, 95])],
                corr_logU_nlegs=round(float(np.corrcoef(x.logU, x.n_legs)[0, 1]), 3), median_markup=round(float(np.exp(x.y.median())), 3), verdict=v)
OUT = dict(coverage=dict(cov), categories=D.cat2.value_counts().to_dict(), pooled=run(D), fills=run(D[D.src == 'fill']), quotes=run(D[D.src == 'quote']))
json.dump(OUT, open(os.path.join(H, 'exp57_idea95_results.json'), 'w'), indent=1, default=str); print(json.dumps(OUT, indent=1, default=str))
