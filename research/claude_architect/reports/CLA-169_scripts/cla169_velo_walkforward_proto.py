#!/usr/bin/env python3
"""CLA-169 prototype: single-feature walk-forward for fastball velocity decline versus the pitcher's own baseline (MLB-05).

STATUS: NEVER EXECUTED. The CLA-169 session could not run Python, so this file is a specification in code.
Expect to fix small errors on the first run.

Reads only parquet/JSON files (no database, no network). Writes results beside itself. Research only.

Inputs
  CLA-166 per-start table  research/claude_architect/reports/CLA-166_scripts/starts_feat.parquet
      (19,171 starts 2023-2026 with as-of baseline features f_pk, f_pbb, exp_bf, f_ok, f_obb, home and outcomes K, OUTS)
  pitcher-game Statcast    research/freebuff_runs/fbq529_work/sc_agg/pg_{season}.parquet  (velo_fb = mean FF+SI release speed)
  real 2026 Kalshi K legs  research/claude_architect/reports/CLA-166_scripts/kalshi_k_legs_2026.parquet

Stage A  feature build (strictly earlier starts only) and noise/persistence diagnostics
Stage B  mechanism chain: next-start K per batter, batters faced and outs by velocity-change bucket
Stage C  walk-forward ladders: baseline B0 against B0 + velocity arms, lock-zone and flagged-cell tables
Stage D  real 2026 Kalshi legs: hit minus mid and hit minus ask by flag, quotes no wider than 5c

Limits of the stored column: velo_fb pools four-seamers and sinkers, so a mix shift moves it without any real change
(mean FF minus SI gap 0.60 mph on the one pitch-level day). Spin is not stored at all. Stage A2 in the report gives the
re-pull that fixes both; this script then needs only the column names changed.
"""
import json
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

ROOT = '/workspace/master-betting'
W = ROOT + '/research/freebuff_runs/fbq529_work'
C166 = ROOT + '/research/claude_architect/reports/CLA-166_scripts'
OUT = ROOT + '/research/claude_architect/reports/CLA-169_scripts'
YS = (2023, 2024, 2025, 2026)
RES = {}

# pre-registered constants (do not tune on test seasons)
BASE_MIN_STARTS = 3      # earlier starts needed in the baseline window
BASE_WINDOW = 8          # baseline = the 8 starts before the recent window
RECENT = 3               # recent window = last 3 starts
MAX_GAP_DAYS = 400       # a baseline older than this is dropped (missing stays missing)
DOWN_MPH = -1.0          # VELO_DOWN: centred recent-minus-baseline change at or below this
DOWN_LAST_MPH = -1.5     # or last start alone at or below this
UP_MPH = 1.0
Z_CUT = 2.0              # and at least this many own start-to-start SDs
CENTRE_DAYS = 21         # league drift window for calendar centring
CENTRE_SHRINK = 60.0


def save():
    json.dump(RES, open(OUT + '/results_velo.json', 'w'), indent=1, default=float)


def cl(dv, dates):
    """mean and date-clustered standard error"""
    dv = np.asarray(dv, dtype=float)
    g = pd.DataFrame({'d': dv, 'k': np.asarray(dates)}).groupby('k').d.agg(['sum', 'size'])
    n, G = len(dv), len(g)
    if n == 0:
        return float('nan'), float('nan')
    m = dv.sum() / n
    if G < 3:
        return float(m), float('nan')
    se = np.sqrt(G / (G - 1.0) * (((g['sum'] - m * g['size']) ** 2).sum())) / n
    return float(m), float(se)


# ---------------- Stage A: features
S = pd.read_parquet(C166 + '/starts_feat.parquet')
pg = pd.concat([pd.read_parquet(W + '/sc_agg/pg_%d.parquet' % y) for y in YS], ignore_index=True)
S = S.merge(pg[['game_pk', 'pitcher', 'velo_fb', 'pitches']].rename(columns={'pitches': 'sc_pitches'}),
            on=['game_pk', 'pitcher'], how='left')
S['date'] = S['date'].astype(str)
S['dt'] = pd.to_datetime(S['date'])
S = S.sort_values(['pitcher', 'dt', 'game_pk']).reset_index(drop=True)
# a start with fewer than 12 tracked pitches gives no usable fastball mean
S.loc[S.sc_pitches.fillna(0) < 12, 'velo_fb'] = np.nan
RES['coverage'] = dict(starts=int(len(S)), velo_known=int(S.velo_fb.notna().sum()),
                       by_season=dict((str(y), float(S[S.season == y].velo_fb.notna().mean())) for y in YS))

gp = S.groupby('pitcher', sort=False)
v = S.velo_fb
lag = lambda k: gp.velo_fb.shift(k)
lagd = lambda k: gp.dt.shift(k)
L = pd.concat([lag(k) for k in range(1, RECENT + BASE_WINDOW + 1)], axis=1)
L.columns = range(1, RECENT + BASE_WINDOW + 1)
# drop lags older than MAX_GAP_DAYS
for k in L.columns:
    old = (S.dt - lagd(k)).dt.days > MAX_GAP_DAYS
    L.loc[old, k] = np.nan
S['v_last'] = L[1]
S['v_l3'] = L[[1, 2, 3]].mean(axis=1, skipna=True)
S.loc[L[[1, 2, 3]].notna().sum(axis=1) < 2, 'v_l3'] = np.nan
base_l3 = L[list(range(RECENT + 1, RECENT + BASE_WINDOW + 1))]
base_last = L[list(range(2, BASE_WINDOW + 2))]
S['v_base_l3'] = base_l3.mean(axis=1, skipna=True)
S.loc[base_l3.notna().sum(axis=1) < BASE_MIN_STARTS, 'v_base_l3'] = np.nan
S['v_base_last'] = base_last.mean(axis=1, skipna=True)
S.loc[base_last.notna().sum(axis=1) < BASE_MIN_STARTS, 'v_base_last'] = np.nan
S['d_l3_raw'] = S.v_l3 - S.v_base_l3
S['d_last_raw'] = S.v_last - S.v_base_last
S['days_rest'] = (S.dt - lagd(1)).dt.days
# own start-to-start SD from earlier starts only (expanding SD of first differences / sqrt 2), shrunk to the league value
S['dv1'] = gp.velo_fb.diff()
gp = S.groupby('pitcher', sort=False)      # rebuild so the new column is visible to the grouper
S['own_sd_raw'] = gp.dv1.transform(lambda s: s.shift(1).expanding(min_periods=4).std()) / np.sqrt(2)
S['own_n'] = gp.dv1.transform(lambda s: s.shift(1).expanding(min_periods=1).count())


def centre(col):
    """subtract the league mean of the same change over starts on strictly earlier dates (trailing CENTRE_DAYS days)"""
    d = S[['dt', col]].dropna().groupby('dt')[col].agg(['sum', 'size']).sort_index()
    idx = pd.date_range(d.index.min(), d.index.max())
    d = d.reindex(idx).fillna(0.0)
    cs = d['sum'].rolling(CENTRE_DAYS, min_periods=1).sum().shift(1)
    cn = d['size'].rolling(CENTRE_DAYS, min_periods=1).sum().shift(1)
    mu = (cs / (cn + CENTRE_SHRINK)).fillna(0.0)
    return S[col] - S.dt.map(mu).fillna(0.0).values


S['d_l3'] = centre('d_l3_raw')
S['d_last'] = centre('d_last_raw')
RES['drift_by_month'] = S.assign(m=S.dt.dt.month).groupby(['season', 'm']).d_l3_raw.mean().round(3).unstack().to_dict()

# diagnostics: noise and persistence (2023-2025 only, so nothing from the last test season shapes a cut-off)
D = S[S.season < 2026]
RES['noise'] = dict(sd_start_to_start=float(np.nanstd(D.dv1) / np.sqrt(2)), sd_d_l3=float(D.d_l3.std()), sd_d_last=float(D.d_last.std()),
                    share_down_l3=float((D.d_l3 <= DOWN_MPH).mean()), share_down_last=float((D.d_last <= DOWN_LAST_MPH).mean()),
                    share_up_l3=float((D.d_l3 >= UP_MPH).mean()))
S['cur_dev'] = S.velo_fb - S.v_base_last            # this start against the same baseline (outcome side, never a feature)
RES['persistence'] = dict(r_last_to_current=float(S[['d_last_raw', 'cur_dev']].dropna().corr().iloc[0, 1]),
                          r_l3_to_current=float(S.assign(c=S.velo_fb - S.v_base_l3)[['d_l3_raw', 'c']].dropna().corr().iloc[0, 1]),
                          n=int(S[['d_last_raw', 'cur_dev']].dropna().shape[0]))
LG_SD = RES['noise']['sd_start_to_start']
S['own_sd'] = ((S.own_sd_raw.fillna(LG_SD) ** 2 * S.own_n.fillna(0) + LG_SD ** 2 * 8) / (S.own_n.fillna(0) + 8)) ** 0.5
S['z_l3'] = S.d_l3 / (S.own_sd / np.sqrt(RECENT))
S['z_last'] = S.d_last / S.own_sd
S['VELO_DOWN'] = (((S.d_l3 <= DOWN_MPH) & (S.z_l3 <= -Z_CUT)) | ((S.d_last <= DOWN_LAST_MPH) & (S.z_last <= -Z_CUT))).astype(int)
S['VELO_UP'] = ((S.d_l3 >= UP_MPH) & (S.z_l3 >= Z_CUT)).astype(int)
S['v_missing'] = S.d_l3.isna().astype(int)
S['f_vd3'] = S.d_l3.fillna(0.0).clip(-3, 3)
S['f_vd1'] = S.d_last.fillna(0.0).clip(-4, 4)
lgv = S.groupby('season').velo_fb.mean()
S['f_vlevel'] = (S.v_base_l3 - S.season.map(lambda y: lgv.get(y - 1, lgv.iloc[0]))).fillna(0.0)
save()

# ---------------- Stage B: mechanism chain (does a decline lower the next start's strikeout rate, batters faced, outs?)
S['kbf'] = S.K / S.bf.replace(0, np.nan)
S['bucket'] = pd.cut(S.d_l3, [-9, -1.5, -1.0, -0.5, 0.5, 1.0, 9], labels=['<=-1.5', '-1.5..-1', '-1..-0.5', 'flat', '0.5..1', '>=1'])
mech = []
for y in (2024, 2025, 2026, 0):
    Z = S[(S.season == y) | (y == 0)]
    Z = Z[Z.season >= 2024]
    for b, g in Z.groupby('bucket', observed=True):
        base_k = 1 / (1 + np.exp(-(g.f_pk + np.log(0.225 / 0.775))))      # as-of strikeout rate implied by f_pk (logit deviation)
        r_k, se_k = cl((g.kbf - base_k).fillna(0).values, g.date.values)
        r_bf, se_bf = cl((g.bf - g.exp_bf).values, g.date.values)
        mech.append(dict(season=y, bucket=str(b), n=int(len(g)), k_per_bf=float(g.K.sum() / g.bf.sum()), k_resid=r_k, k_resid_se=se_k,
                         bf_resid=r_bf, bf_resid_se=se_bf, outs=float(g.OUTS.mean()), p_outs_lt12=float((g.OUTS < 12).mean()),
                         p_outs_lt15=float((g.OUTS < 15).mean()), p_k_lt2=float((g.K < 2).mean()), p_k_lt3=float((g.K < 3).mean())))
RES['mechanism'] = mech
save()

# ---------------- Stage C: walk-forward ladders
B0 = ['f_pk', 'f_pbb', 'exp_bf', 'f_ok', 'f_obb', 'home']
ARMS = {'B0': B0, 'B0_VL': B0 + ['f_vlevel'], 'B0_VD': B0 + ['f_vd3', 'f_vd1', 'v_missing'],
        'B0_VL_VD': B0 + ['f_vlevel', 'f_vd3', 'f_vd1', 'v_missing'], 'B0_FLAG': B0 + ['VELO_DOWN', 'VELO_UP', 'v_missing']}
MK = {'K': list(range(2, 13)), 'OUTS': [9, 12, 15, 18, 21]}
rows, coefs = [], []
for test in (2024, 2025, 2026):
    tr, te = S[S.season < test], S[S.season == test]
    for mk, rg in MK.items():
        for rr in rg:
            ytr, yte = (tr[mk] >= rr).astype(int).values, (te[mk] >= rr).astype(int).values
            if ytr.min() == ytr.max():
                continue
            fr = dict(market=mk, rung=rr, season=test, date=te.date.values, game_pk=te.game_pk.values, pitcher=te.pitcher.values, y=yte,
                      down=te.VELO_DOWN.values, up=te.VELO_UP.values, miss=te.v_missing.values, d_l3=te.d_l3.values)
            for a, f in ARMS.items():
                mu, sd = tr[f].mean(), tr[f].std().replace(0, 1)
                mdl = LogisticRegression(C=50, max_iter=400).fit(((tr[f] - mu) / sd).values, ytr)
                fr[a] = mdl.predict_proba(((te[f] - mu) / sd).values)[:, 1]
                if a != 'B0':
                    coefs.append(dict(test=test, market=mk, rung=rr, arm=a, **dict((k, float(c)) for k, c in zip(f, mdl.coef_[0]) if k not in B0)))
            rows.append(pd.DataFrame(fr))
R = pd.concat(rows, ignore_index=True)
R.to_parquet(OUT + '/wf_rows_velo.parquet', index=False)
pd.DataFrame(coefs).to_json(OUT + '/wf_coefs_velo.jsonl', orient='records', lines=True)


def score(Z, a):
    p = Z[a].clip(1e-6, 1 - 1e-6).values
    return (p - Z.y.values) ** 2, -(Z.y.values * np.log(p) + (1 - Z.y.values) * np.log(1 - p))


out = {}
for mk in MK:
    for scope, Z in (('all_2025_2026', R[(R.market == mk) & (R.season >= 2025)]), ('2024', R[(R.market == mk) & (R.season == 2024)]),
                     ('2025', R[(R.market == mk) & (R.season == 2025)]), ('2026', R[(R.market == mk) & (R.season == 2026)])):
        b0, l0 = score(Z, 'B0')
        o = dict(n=int(len(Z)), brier_B0=float(b0.mean()), logloss_B0=float(l0.mean()))
        for a in ARMS:
            if a == 'B0':
                continue
            b, l = score(Z, a)
            db, sb = cl(b - b0, Z.date.values)
            dl, sl = cl(l - l0, Z.date.values)
            o[a] = dict(d_brier=db, se_brier=sb, d_logloss=dl, se_logloss=sl)
        # lock zone defined on the baseline so every arm is judged on the same legs
        for name, m in (('floor', Z.B0 >= 0.90), ('ceiling', Z.B0 <= 0.10)):
            ZL = Z[m]
            yy = ZL.y.values if name == 'floor' else 1 - ZL.y.values
            lock = dict(n=int(len(ZL)), hit=float(yy.mean()) if len(ZL) else None)
            for a in ARMS:
                pa = ZL[a].values if name == 'floor' else 1 - ZL[a].values
                r_, s_ = cl(yy - pa, ZL.date.values)
                lock[a] = dict(pred=float(pa.mean()) if len(ZL) else None, resid=r_, se=s_, brier=float(((pa - yy) ** 2).mean()) if len(ZL) else None)
                # equal-count: the same number of legs chosen by each arm's own ranking
                pz = Z[a].values if name == 'floor' else 1 - Z[a].values
                yz = Z.y.values if name == 'floor' else 1 - Z.y.values
                top = np.argsort(-pz)[:len(ZL)]
                lock[a]['equal_count_hit'] = float(yz[top].mean()) if len(ZL) else None
            # flagged cells against the baseline probability (the veto test)
            for flag in ('down', 'up', 'miss'):
                F = ZL[ZL[flag] == 1]
                yf = F.y.values if name == 'floor' else 1 - F.y.values
                pf = F.B0.values if name == 'floor' else 1 - F.B0.values
                r_, s_ = cl(yf - pf, F.date.values)
                lock['flag_' + flag] = dict(n=int(len(F)), starts=int(F.drop_duplicates(['game_pk', 'pitcher']).shape[0]),
                                            hit=float(yf.mean()) if len(F) else None, pred_B0=float(pf.mean()) if len(F) else None, resid=r_, se=s_)
            o[name] = lock
        out[mk + '_' + scope] = o
RES['walk_forward'] = out
save()

# ---------------- Stage D: real 2026 Kalshi strikeout legs
try:
    KQ = pd.read_parquet(C166 + '/kalshi_k_legs_2026.parquet')
    KQ = KQ.merge(S[['game_pk', 'pitcher', 'VELO_DOWN', 'VELO_UP', 'v_missing', 'd_l3']], on=['game_pk', 'pitcher'], how='left')
    KQ['width'] = KQ.yes_ask_pre - KQ.yes_bid_pre
    KQ = KQ[KQ.width <= 0.05]
    kal = {}
    for name, m, yy, ask in (('yes_floor_ask90', KQ.yes_ask_pre >= 0.90, KQ.y, KQ.yes_ask_pre),
                             ('no_ceiling_ask90', (1 - KQ.yes_bid_pre) >= 0.90, 1 - KQ.y, 1 - KQ.yes_bid_pre),
                             ('yes_floor_ask80', KQ.yes_ask_pre >= 0.80, KQ.y, KQ.yes_ask_pre)):
        Z = KQ[m].assign(yy=yy[m], ask=ask[m])
        Z['fair'] = np.where(name.startswith('no'), 1 - Z.mid, Z.mid)
        for flag in ('VELO_DOWN', 'VELO_UP', 'v_missing', 'none'):
            F = Z[(Z[flag] == 1)] if flag != 'none' else Z[(Z.VELO_DOWN == 0) & (Z.VELO_UP == 0) & (Z.v_missing == 0)]
            r_a, s_a = cl((F.yy - F.ask).values, F.date.values)
            r_m, s_m = cl((F.yy - F.fair).values, F.date.values)
            kal[name + '_' + flag] = dict(n=int(len(F)), hit=float(F.yy.mean()) if len(F) else None, ask=float(F.ask.mean()) if len(F) else None,
                                          hit_minus_ask=r_a, se_ask=s_a, hit_minus_mid=r_m, se_mid=s_m,
                                          brier_mid=float(((F.fair - F.yy) ** 2).mean()) if len(F) else None)
    RES['kalshi_2026'] = kal
except Exception as e:  # noqa: BLE001
    RES['kalshi_2026'] = dict(error=str(e))
save()

# ---------------- shadow rows (one per start) in the report's section 10 schema
SH = S[['date', 'game_pk', 'pitcher', 'season', 'v_last', 'v_l3', 'v_base_l3', 'd_l3_raw', 'd_l3', 'd_last', 'own_sd', 'z_l3', 'z_last',
        'VELO_DOWN', 'VELO_UP', 'v_missing', 'days_rest']]
SH.to_json(OUT + '/shadow_rows_backfill.jsonl', orient='records', lines=True)
print(json.dumps(dict(coverage=RES['coverage'], noise=RES['noise'], persistence=RES['persistence']), default=float))
