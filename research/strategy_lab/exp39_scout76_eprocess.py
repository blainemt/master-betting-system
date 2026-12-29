#!/usr/bin/env python3
"""Exp 39 (scout-2026-11-30-76): anytime-valid e-process gate vs the fixed '>=40 games, 90% LCB>0' gate re-read every night.
PREREG (written before first run, 2026-11-30 ~16:25 PT). PAPER / RESEARCH ONLY; no gate or engine change follows automatically.
Data: research/mass_search/data/k_legs.parquet (Nov 6-28 2026, one capture per bought side, y = side settled win).
Increment: game-level x_g = mean over that game's legs in the cell of (y - ask)  (bounded in [-1,1]; within-game correlation kept).
Chronological split: TRAIN days <= 2026-11-21, HOLDOUT days >= 2026-11-22 (HOLDOUT = 7 days -> IDEA-56 flag TOO SHORT for any edge
claim; here it is only the resampling pool for the sim, the primary read). Cells for sim: league in {nba, nhl, nfl}, all legs.
SIM (part 2 of the scout test): null = cell game residuals recentred to mean 0 in that period (zero edge, real dispersion);
alt = null + delta, delta in {+1, +2, +3} pts. Each replicate is a 30-night sequence; games per night drawn from that cell/period's
empirical nightly game counts; games drawn with replacement. R = 2000 replicates, seed 76.
 Gate A (current practice): after each night, if cumulative games >= 40 and mean - 1.2816*sd/sqrt(n) > 0 (one-sided 90% LCB), promote.
   Sensitivity A2: z = 1.645. Reference A_once: one look at night 30 only.
 Gate B (primary e-process): mixture over lambda in {.02,.05,.1,.2,.4} of prod(1 + lambda*x_g), x clipped to [-1,1]; promote when E >= 10
   (alpha .10, Ville). Sensitivity B2: E >= 20.
 Outputs: P(promote within 30 nights) with replicate-bootstrap 95% CI (B = 2000), median nights to promotion under alternatives.
REPLAY (part 1, on our own data): cells = league x family x side x ask band (<.5, .5-.7, .7-.8, >=.8) with >= 40 TRAIN games.
 Run both gates night-by-night through TRAIN in true order; for each promoted cell report HOLDOUT game mean (y-ask) and 95% game-cluster
 bootstrap CI; 'survived' = HOLDOUT mean > 0.
DECISION (fixed now): SUPPORTED iff on the HOLDOUT-pool null, Gate A false-promotion >= 15% in a majority of league cells AND Gate B
 <= 10% (CI upper <= 12%) in all cells AND Gate B power at +2 pts >= 50% of Gate A power in a majority of cells. KILL iff Gate A
 false-promotion <= 12% in all cells (no problem to fix) or Gate B power at +2 pts < 50% of Gate A in all cells. Else MIXED.
Caveats fixed now: recentred-residual null assumes the market is exactly calibrated per cell in that period; i.i.d. game draws ignore
 slate-level shocks (a night-level null would raise Gate A false alarms further, so this is conservative for the claim)."""
import json, os, numpy as np, pandas as pd
SL = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(SL))
K = pd.read_parquet(os.path.join(ROOT, 'research/mass_search/data/k_legs.parquet'))
K = K[K.ask.notna() & (K.ask > 0) & (K.ask < 1)].copy()
# BUG FIX (after first run, before any decision was used): k_legs holds BOTH sides of most tickers; averaging both sides in a game makes
# x_g ~ -overround/2 (sd_game 0.007), which is degenerate. Keep ONE side per ticker = the favourite (higher ask; ties -> yes), as in the
# paper-trial Exp 10/11/35 universe. First-run output (both sides) is kept in exp39_scout76_results_bothsides_BUG.json.
K = K.sort_values(['ticker', 'ask', 'side'], ascending=[True, False, False]).drop_duplicates('ticker', keep='first').copy(); K['r'] = K.y - K.ask
K['fam'] = np.where(K.family.str.contains('game|spread|total|moneyline|winner', case=False, na=False), 'game', 'prop')
K['per'] = np.where(K.day <= '2026-11-21', 'TRAIN', 'HOLDOUT')
LAMS = np.array([.02, .05, .1, .2, .4]); H = 30; R = 2000; rng = np.random.default_rng(76)
def gm(df): return df.groupby(['day', 'game']).r.mean().reset_index()
def bootci(ind, B=2000, seed=1):
    ind = np.asarray(ind, float); r = np.random.default_rng(seed); m = ind[r.integers(0, len(ind), (B, len(ind)))].mean(1)
    return [round(float(np.quantile(m, .025)), 4), round(float(np.quantile(m, .975)), 4)]
def sim(x, nights, delta, lams=LAMS):
    x = x - x.mean() + delta; npn = rng.choice(nights, (R, H)); G = npn.sum(1).max()
    X = np.clip(rng.choice(x, (R, G)), -1, 1); idx = np.arange(G)
    ends = np.cumsum(npn, 1) - 1  # game index at end of each night
    cs = np.cumsum(X, 1); cs2 = np.cumsum(X ** 2, 1); n = idx + 1
    mean = cs / n; var = np.maximum(cs2 / n - mean ** 2, 1e-12) * n / np.maximum(n - 1, 1)
    logE = np.cumsum(np.log1p(X[:, :, None] * lams[None, None, :]), 1); E = np.exp(logE).mean(2)
    out = {}
    for lab, z in (('A', 1.2816), ('A2', 1.645)):
        ok = (n >= 40) & (mean - z * np.sqrt(var / n) > 0); hit = np.take_along_axis(ok, ends, 1); out[lab] = hit
    out['A_once'] = np.take_along_axis((mean - 1.2816 * np.sqrt(var / n) > 0) & (n >= 40), ends[:, -1:], 1)
    Ev = np.maximum.accumulate(E, 1)  # promotion if E ever crossed by night end
    out['B'] = np.take_along_axis(Ev >= 10, ends, 1); out['B2'] = np.take_along_axis(Ev >= 20, ends, 1)
    res = {}
    for lab, hit in out.items():
        anyp = hit.any(1); first = np.where(anyp, hit.argmax(1) + 1, np.nan)
        res[lab] = dict(p_promote=round(float(anyp.mean()), 4), ci=bootci(anyp), median_night=None if np.isnan(first).all() else float(np.nanmedian(first)))
    return res
out = dict(n_rows=int(len(K)), days=[K.day.min(), K.day.max()], split=dict(TRAIN=sorted(K[K.per == 'TRAIN'].day.unique().tolist())[::len(K.day.unique())], HOLDOUT_days=sorted(K[K.per == 'HOLDOUT'].day.unique().tolist())))
S = {}
for per in ('TRAIN', 'HOLDOUT'):
    for lg in ('nba', 'nhl', 'nfl'):
        g = gm(K[(K.league == lg) & (K.per == per)])
        if len(g) < 20: continue
        nights = g.groupby('day').size().values
        S[f'{per}|{lg}'] = dict(games=int(len(g)), nights=int(len(nights)), games_per_night=round(float(nights.mean()), 2), raw_mean_pts=round(float(g.r.mean() * 100), 2), sd_game=round(float(g.r.std()), 4),
                                sims={f'd{int(d*100)}': sim(g.r.values, nights, d) for d in (0, .01, .02, .03)})
out['sim'] = S
# ---- replay on our own data ----
K['band'] = pd.cut(K.ask, [0, .5, .7, .8, 1.0], right=False, labels=['<.5', '.5-.7', '.7-.8', '>=.8'])
rep = []
for key, c in K.groupby(['league', 'fam', 'side', 'band'], observed=True):
    tr = gm(c[c.per == 'TRAIN']); ho = gm(c[c.per == 'HOLDOUT'])
    if len(tr) < 40: continue
    tr = tr.sort_values('day'); x = np.clip(tr.r.values, -1, 1); days = tr.day.values
    cs = np.cumsum(x); cs2 = np.cumsum(x ** 2); n = np.arange(1, len(x) + 1); mean = cs / n; var = np.maximum(cs2 / n - mean ** 2, 1e-12) * n / np.maximum(n - 1, 1)
    E = np.exp(np.cumsum(np.log1p(x[:, None] * LAMS[None, :]), 0)).mean(1)
    endmask = np.r_[days[1:] != days[:-1], True]
    A = bool(((n >= 40) & (mean - 1.2816 * np.sqrt(var / n) > 0) & endmask).any()); B = bool((np.maximum.accumulate(E) >= 10).any())
    hci = None
    if len(ho) >= 3:
        r = np.random.default_rng(7); hm = ho.r.values; bs = hm[r.integers(0, len(hm), (2000, len(hm)))].mean(1); hci = [round(float(np.quantile(bs, .025) * 100), 2), round(float(np.quantile(bs, .975) * 100), 2)]
    rep.append(dict(cell='|'.join(map(str, key)), train_games=int(len(tr)), train_mean_pts=round(float(x.mean() * 100), 2), A=A, B=B, final_E=round(float(E[-1]), 3), maxE=round(float(E.max()), 3),
                    ho_games=int(len(ho)), ho_mean_pts=round(float(ho.r.mean() * 100), 2) if len(ho) else None, ho_ci=hci))
out['replay'] = rep
summ = {}
for lab in ('A', 'B'):
    pr = [c for c in rep if c[lab]]
    summ[lab] = dict(n_cells=len(rep), promoted=len(pr), survived_mean_gt0=sum(1 for c in pr if (c['ho_mean_pts'] or -1) > 0), survived_ci_gt0=sum(1 for c in pr if c['ho_ci'] and c['ho_ci'][0] > 0), cells=[c['cell'] for c in pr])
out['replay_summary'] = summ
# ---- decision ----
ho = {k.split('|')[1]: v['sims'] for k, v in S.items() if k.startswith('HOLDOUT')}
fa_A = {lg: s['d0']['A']['p_promote'] for lg, s in ho.items()}; fa_B = {lg: (s['d0']['B']['p_promote'], s['d0']['B']['ci'][1]) for lg, s in ho.items()}
pw = {lg: (s['d2']['B']['p_promote'], s['d2']['A']['p_promote']) for lg, s in ho.items()}
maj = lambda b: sum(b) > len(b) / 2
c1 = maj([v >= .15 for v in fa_A.values()]); c2 = all(p <= .10 and u <= .12 for p, u in fa_B.values()); c3 = maj([b >= .5 * a for b, a in pw.values()])
kill = all(v <= .12 for v in fa_A.values()) or all(b < .5 * a for b, a in pw.values())
out['decision'] = dict(falseA=fa_A, falseB=fa_B, power_d2_B_vs_A=pw, c1_A_false_ge15_majority=c1, c2_B_false_le10_all=c2, c3_B_power_ge_half_A_majority=c3,
                       verdict='SUPPORTED' if (c1 and c2 and c3) else ('KILL' if kill else 'MIXED'))
json.dump(out, open(os.path.join(SL, 'exp39_scout76_results.json'), 'w'), indent=1, default=str)
# POST-HOC sensitivity (NOT in prereg, written after seeing B power = 0): the prereg lambda grid (<= .4) is far below the growth-optimal
# lambda ~ mu/sd^2 for game-mean increments (sd_game .03-.06). Max valid lambda for x in [-1,1] is 1 (clip x to -.99). Grid {.25,.5,.75,1}.
LS = np.array([.25, .5, .75, 1.0]); post = {}
for per in ('TRAIN', 'HOLDOUT'):
    for lg in ('nba', 'nhl'):
        g = gm(K[(K.league == lg) & (K.per == per)]); nights = g.groupby('day').size().values; x = np.clip(g.r.values, -.99, 1)
        post[f'{per}|{lg}'] = {f'd{int(d*100)}': {k: v for k, v in sim(x, nights, d, LS).items() if k in ('A', 'A_once', 'B', 'B2')} for d in (0, .01, .02, .03)}
out['posthoc_wide_lambda'] = post
json.dump(out, open(os.path.join(SL, 'exp39_scout76_results.json'), 'w'), indent=1, default=str)
print(json.dumps(dict(sim={k: dict(games=v['games'], nights=v['nights'], gpn=v['games_per_night'], raw=v['raw_mean_pts'], sd=v['sd_game'],
                    **{d: {g: (s[g]['p_promote'], s[g]['ci'], s[g]['median_night']) for g in s} for d, s in v['sims'].items()}) for k, v in S.items()},
                 replay_summary=summ, decision=out['decision']), indent=1, default=str))
