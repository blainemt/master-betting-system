#!/usr/bin/env python3
"""Exp 32 = scout-2026-11-30-73 CBB LOW-INFO RESIDUAL VARIANCE (Colquitt, Godwin & Caudill 2001). Cycle 21, Nov 30 2026. PAPER ONLY, no network.
PREREG (written before any residual below was computed):
 Data: data/cbb/closing_lines.parquet (explicit_close, one row per game = lowest priority, as Exp 30) joined to data/cbb/games.parquet finals.
   home_spread < 0 = home favored, so expected home margin mu = -home_spread; residual r = (home - away) - mu.
 Info tier (no book-count proxy: closing_all_books has ~11 books/game in season 2024 and 1 in 2025-2027 = collection artifact, unusable):
   power conf ids (ESPN group ids, verified by team names on disk) = {2 ACC, 4 Big East, 7 Big Ten, 8 Big 12, 23 SEC} plus 21 Pac-12 for season <= 2024.
   HIGH = both teams power, MID = exactly one, LOW = neither (missing conference = non-power).
 |spread| buckets: [0,4), [4,8), [8,13), [13,inf). Pick'em (spread 0) excluded from favorite-win metrics only.
 Split (chronological): TRAIN seasons 2024+2025 (ESPN labels = 2023-24, 2024-25). HOLDOUT seasons 2026+2027 (2025-26 and 2026-27 to date).
 Sigmas fit on TRAIN only: single = RMS(r) per bucket; tier = RMS(r) per tier x bucket.
 Metrics, CI = game_day cluster bootstrap, B=2000, seed 73:
   M1 TRAIN and HOLDOUT bucket-adjusted variance ratio LOW/HIGH (mean of r^2 / sigma_bucket^2 in tier). Claim needs > 1.
   M2 HOLDOUT mean Gaussian log density gain (tier sigma minus single sigma) on margin. Claim needs CI > 0.
   M3 HOLDOUT favorite-win log loss: p_fav = Phi(|s|/sigma); gain = LL_single - LL_tier. Claim needs CI > 0.
 PASS = M1 TRAIN CI > 1 AND M2, M3 HOLDOUT CI > 0.
 Market relevance (only matters if PASS, reported regardless): HOLDOUT heavy favorites |s| >= 10 with both close MLs, hit - no-vig ML prob by tier.
   The hypothesis implies LOW-tier heavy favs hit below no-vig ML (CI < 0). No Kalshi step: data/cbb/kalshi has current-season snapshots only.
"""
import os, json, numpy as np, pandas as pd
from math import erf, sqrt
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(H, '../..'))
Phi = np.vectorize(lambda z: 0.5 * (1 + erf(z / sqrt(2))))
def cboot(v, cl, B=2000, seed=73, ratio_den=None):
    df = pd.DataFrame(dict(v=v, c=cl, d=np.ones(len(v)) if ratio_den is None else ratio_den)).groupby('c').agg(s=('v', 'sum'), n=('d', 'sum'))
    S, N = df.s.values, df.n.values; r = np.random.default_rng(seed)
    o = np.sort([(lambda i: S[i].sum() / N[i].sum())(r.integers(0, len(S), len(S))) for _ in range(B)])
    return [round(float(o[int(.025 * B)]), 4), round(float(o[int(.975 * B) - 1]), 4)]
c = pd.read_parquet(os.path.join(R, 'data/cbb/closing_lines.parquet'))
c = c[c.home_spread.notna()].sort_values(['game_id', 'priority']).drop_duplicates('game_id')
g = pd.read_parquet(os.path.join(R, 'data/cbb/games.parquet'))
m = c.merge(g[['game_id', 'final', 'home_score', 'away_score', 'home_conference', 'away_conference', 'game_day']], on='game_id', how='inner')
m = m[(m.final == True) & m.home_score.notna() & m.away_score.notna()].copy()
def pw(cid, s): return (cid in (2, 4, 7, 8, 23)) or (cid == 21 and s <= 2024)
m['np'] = [int(pw(h, s)) + int(pw(a, s)) for h, a, s in zip(m.home_conference, m.away_conference, m.season)]
m['tier'] = m.np.map({2: 'HIGH', 1: 'MID', 0: 'LOW'})
m['mu'] = -m.home_spread; m['margin'] = m.home_score - m.away_score; m['r'] = m.margin - m.mu; m['abs'] = m.mu.abs()
m['bk'] = pd.cut(m['abs'], [-.1, 3.99, 7.99, 12.99, 99], labels=['0-3.5', '4-7.5', '8-12.5', '13+']).astype(str)
TR, HO = m[m.season <= 2025].copy(), m[m.season >= 2026].copy()
sig1 = TR.groupby('bk').r.apply(lambda x: float(np.sqrt((x ** 2).mean()))).to_dict()
sigT = TR.groupby(['tier', 'bk']).r.apply(lambda x: float(np.sqrt((x ** 2).mean()))).to_dict()
OUT = dict(n_train=len(TR), n_holdout=len(HO), holdout_by_season=HO.season.value_counts().sort_index().to_dict(),
           tier_counts=dict(TRAIN=TR.tier.value_counts().to_dict(), HOLDOUT=HO.tier.value_counts().to_dict()),
           bias_mean_r=dict(TRAIN=round(float(TR.r.mean()), 3), HOLDOUT=round(float(HO.r.mean()), 3)),
           sigma_single_train={k: round(v, 3) for k, v in sig1.items()}, sigma_tier_train={f'{a}|{b}': round(v, 3) for (a, b), v in sigT.items()},
           counts_tier_bucket_train=TR.groupby(['tier', 'bk']).size().rename(lambda x: x).to_dict())
OUT['counts_tier_bucket_train'] = {f'{a}|{b}': int(v) for (a, b), v in TR.groupby(['tier', 'bk']).size().items()}
OUT['counts_tier_bucket_holdout'] = {f'{a}|{b}': int(v) for (a, b), v in HO.groupby(['tier', 'bk']).size().items()}
# M1
for nm, D in (('TRAIN', TR), ('HOLDOUT', HO)):
    D['z2'] = D.r ** 2 / D.bk.map(sig1) ** 2; o = {}
    for t in ('HIGH', 'MID', 'LOW'):
        x = D[D.tier == t]; o[t] = dict(n=len(x), mean_z2=round(float(x.z2.mean()), 4), ci=cboot(x.z2.values, x.game_day.values))
    # ratio LOW/HIGH via paired day bootstrap
    rng = np.random.default_rng(73); days = D.game_day.unique(); grp = {d: x for d, x in D.groupby('game_day')}; rs = []
    for _ in range(2000):
        s = pd.concat([grp[d] for d in rng.choice(days, len(days))]); a = s[s.tier == 'LOW'].z2.mean(); b = s[s.tier == 'HIGH'].z2.mean(); rs.append(a / b)
    rs = np.sort(rs); o['ratio_LOW_over_HIGH'] = dict(est=round(float(D[D.tier == 'LOW'].z2.mean() / D[D.tier == 'HIGH'].z2.mean()), 4), ci=[round(float(rs[50]), 4), round(float(rs[1949]), 4)])
    o['sd_ratio_LOW_over_HIGH'] = round(float(np.sqrt(o['ratio_LOW_over_HIGH']['est'])), 4)
    o['by_bucket'] = {f'{t}|{b}': dict(n=len(x), rms=round(float(np.sqrt((x.r ** 2).mean())), 3)) for (t, b), x in D.groupby(['tier', 'bk'])}
    OUT['M1_' + nm] = o
# M2, M3 on HOLDOUT
s1 = HO.bk.map(sig1).values; sT = np.array([sigT.get((t, b), sig1[b]) for t, b in zip(HO.tier, HO.bk)])
ld = lambda r, s: -0.5 * np.log(2 * np.pi * s ** 2) - r ** 2 / (2 * s ** 2)
g2 = ld(HO.r.values, sT) - ld(HO.r.values, s1)
OUT['M2_logdens_gain'] = dict(mean=round(float(g2.mean()), 5), ci=cboot(g2, HO.game_day.values),
                              by_tier={t: dict(n=int((HO.tier == t).sum()), mean=round(float(g2[HO.tier.values == t].mean()), 5), ci=cboot(g2[HO.tier.values == t], HO.game_day.values[HO.tier.values == t])) for t in ('HIGH', 'MID', 'LOW')})
F = HO[HO['abs'] > 0].copy(); s1f = F.bk.map(sig1).values; sTf = np.array([sigT.get((t, b), sig1[b]) for t, b in zip(F.tier, F.bk)])
y = ((F.margin * np.sign(F.mu)) > 0).astype(float).values
def ll(p): p = np.clip(p, 1e-6, 1 - 1e-6); return -(y * np.log(p) + (1 - y) * np.log(1 - p))
p1, pT = Phi(F['abs'].values / s1f), Phi(F['abs'].values / sTf); g3 = ll(p1) - ll(pT)
OUT['M3_favwin_ll_gain'] = dict(n=len(F), mean=round(float(g3.mean()), 6), ci=cboot(g3, F.game_day.values),
                                by_tier={t: dict(n=int((F.tier == t).sum()), mean=round(float(g3[F.tier.values == t].mean()), 6)) for t in ('HIGH', 'MID', 'LOW')})
OUT['PASS'] = bool(OUT['M1_TRAIN']['ratio_LOW_over_HIGH']['ci'][0] > 1 and OUT['M2_logdens_gain']['ci'][0] > 0 and OUT['M3_favwin_ll_gain']['ci'][0] > 0)
# market relevance
def imp(a): a = np.asarray(a, float); return np.where(a < 0, -a / (-a + 100), 100 / (a + 100))
Q = F[(F['abs'] >= 10) & F.home_ml.notna() & F.away_ml.notna()].copy()
ph, pa = imp(Q.home_ml), imp(Q.away_ml); pfav = np.where(Q.mu > 0, ph, pa) / (ph + pa)
Q['pfav'] = pfav; Q['y'] = ((Q.margin * np.sign(Q.mu)) > 0).astype(float); Q['d'] = Q.y - Q.pfav
Q['pT'] = Phi(Q['abs'].values / np.array([sigT.get((t, b), sig1[b]) for t, b in zip(Q.tier, Q.bk)]))
OUT['market_heavyfav_holdout'] = {t: dict(n=len(x), hit=round(float(x.y.mean()), 4), novig=round(float(x.pfav.mean()), 4), tier_model_p=round(float(x.pT.mean()), 4),
                                          hit_minus_novig_pts=round(float(x.d.mean() * 100), 2), ci_pts=[v * 100 for v in cboot(x.d.values, x.game_day.values)]) for t, x in Q.groupby('tier')}
# POSTHOC (added after seeing the holdout market table; a lead, not a test): same heavy-fav hit - no-vig on TRAIN seasons.
FT = TR[(TR['abs'] >= 10) & TR.home_ml.notna() & TR.away_ml.notna()].copy()
ph, pa = imp(FT.home_ml), imp(FT.away_ml); FT['pfav'] = np.where(FT.mu > 0, ph, pa) / (ph + pa); FT['y'] = ((FT.margin * np.sign(FT.mu)) > 0).astype(float); FT['d'] = FT.y - FT.pfav
OUT['POSTHOC_market_heavyfav_train'] = {t: dict(n=len(x), hit=round(float(x.y.mean()), 4), novig=round(float(x.pfav.mean()), 4), hit_minus_novig_pts=round(float(x.d.mean() * 100), 2),
                                        ci_pts=[v * 100 for v in cboot(x.d.values, x.game_day.values)]) for t, x in FT.groupby('tier')}
OUT['POSTHOC_train_ml_coverage'] = dict(n_heavy=len(FT), seasons=FT.season.value_counts().sort_index().to_dict())
json.dump(OUT, open(os.path.join(H, 'exp32_scout73_results.json'), 'w'), indent=1, default=str)
print(json.dumps(OUT, indent=1, default=str))
