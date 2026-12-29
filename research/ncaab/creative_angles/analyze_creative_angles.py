#!/usr/bin/env python3
"""NS-4 creative angles: physicality matchups (Angle 1) and favored-team alt-spread cushions (Angle 2).
Implements research/ncaab/creative_angles/PREREG.md (committed before this ran). Paper only; read-only inputs.
Outputs: results.json beside this file.
"""
import sys, json, glob
from pathlib import Path
import numpy as np, pandas as pd

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'research/cbb'))
from model import gt_probability

SEED, BOOT = 20261222, 2000
FEE = 0.07
SNAP = HERE / 'settled_snapshot_20261222_2150.parquet'

def fee(a):
    return FEE * a * (1 - a)

def brier(p, y):
    return (np.asarray(p, float) - np.asarray(y, float)) ** 2

def ll(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6); y = np.asarray(y, float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))

def boot_means(df, cols, seed=SEED, n=BOOT):
    """Game-clustered bootstrap of column means. Returns dict col -> draws."""
    codes, games = pd.factorize(df.game_id.values)
    G = len(games)
    rng = np.random.default_rng(seed)
    sums = {c: np.bincount(codes, weights=df[c].values.astype(float), minlength=G) for c in cols}
    cnt = np.bincount(codes, minlength=G).astype(float)
    draws = {c: np.empty(n) for c in cols}
    for i in range(n):
        w = np.bincount(rng.integers(0, G, G), minlength=G).astype(float)
        tot = w @ cnt
        for c in cols:
            draws[c][i] = (w @ sums[c]) / tot
    return draws

def ci(df, col, levels=(95,)):
    if len(df) == 0:
        return dict(mean=None, n=0)
    d = boot_means(df, [col])[col]
    out = dict(mean=float(df[col].mean()))
    for L in levels:
        a = (100 - L) / 2
        out[f'lo{L}'] = float(np.percentile(d, a)); out[f'hi{L}'] = float(np.percentile(d, 100 - a))
    return out

def ols(y, *xs):
    X = np.column_stack([np.ones(len(y))] + [np.asarray(x, float) for x in xs])
    beta, *_ = np.linalg.lstsq(X, np.asarray(y, float), rcond=None)
    return beta

def slope_ci(x, y, seed=SEED, n=BOOT):
    ok = np.isfinite(x) & np.isfinite(y)
    x, y = np.asarray(x)[ok], np.asarray(y)[ok]
    if len(x) < 10 or np.unique(x).size < 2:
        return dict(slope=None, games=int(len(x)))
    rng = np.random.default_rng(seed); bs = []
    for _ in range(n):
        p = rng.integers(0, len(x), len(x))
        if np.unique(x[p]).size > 1:
            bs.append(np.polyfit(x[p], y[p], 1)[0])
    return dict(slope=float(np.polyfit(x, y, 1)[0]), lo95=float(np.percentile(bs, 2.5)), hi95=float(np.percentile(bs, 97.5)), games=int(len(x)))

# ------------------------------------------------------------------ load
games = pd.read_parquet(ROOT / 'data/cbb/games.parquet')
gi = games.set_index('game_id')
phys = pd.read_parquet(HERE / 'phys_features.parquet')

snap = pd.read_parquet(SNAP)
for c in ['ya', 'yb', 'na', 'nb']:
    snap[c] = pd.to_numeric(snap[c], errors='coerce')
snap['start'] = pd.to_datetime(snap.game_id.map(gi.start_utc), utc=True)
snap['obs'] = pd.to_datetime(snap.observed_at, utc=True)
snap['lag_min'] = (snap.start - snap.obs).dt.total_seconds() / 60
snap['fresh'] = snap.lag_min <= 60
snap['ptdate'] = snap.start.dt.tz_convert('America/Los_Angeles').dt.date.astype(str)
snap['quote_ok'] = (snap.yb > 0) & (snap.ya < 1) & (snap.yb <= snap.ya)

# official pre-tip forecasts (last snapshot strictly before tip)
parts = [pd.read_parquet(f, columns=['game_id', 'forecast_created_at', 'mean_margin', 'sd_margin', 'mean_total', 'sd_total', 'raw_margin', 'raw_total'])
         for f in sorted(glob.glob(str(ROOT / 'research/ncaab/capture/forecasts/forecast_*.parquet')))]
F = pd.concat(parts)
F['created'] = pd.to_datetime(F.forecast_created_at, utc=True)
F['start'] = pd.to_datetime(F.game_id.map(gi.start_utc), utc=True)
Fpre = F[F.created < F.start].sort_values('created')
Flast = Fpre.groupby('game_id').tail(1).set_index('game_id')
Ffirst = Fpre.groupby('game_id').head(1).set_index('game_id')

results = dict(meta=dict(snapshot=str(SNAP.relative_to(ROOT)), snapshot_rows=int(len(snap)), snapshot_games=int(snap.game_id.nunique()),
                         pt_dates=sorted(snap.ptdate.unique().tolist()), seed=SEED, boot=BOOT,
                         na_equals_1_minus_yb=float(((snap.na - (1 - snap.yb)).abs() < 1e-6).mean())))

# ================================================================== ANGLE 1
PFEATS = {  # id: (column, kind, fit seasons)
    'P1_height_diff': ('height_diff', 'margin', [2026]),
    'P2_reb_mismatch': ('reb_mismatch', 'margin', [2025, 2026]),
    'P3_oreb_mismatch': ('oreb_mismatch', 'margin', [2025, 2026]),
    'P4_ft_draw_mismatch': ('ft_draw_mismatch', 'margin', [2025, 2026]),
    'P5_interior_mismatch': ('interior_mismatch', 'margin', [2025, 2026]),
    'P6_two_share_mismatch': ('two_share_mismatch', 'margin', [2025, 2026]),
    'P7_major_vs_nonmajor_signed': ('major_vs_nonmajor_signed', 'margin', [2025, 2026]),
    'P8_major_x_height': ('major_x_height', 'margin', [2026]),
    'P9_major_x_reb': ('major_x_reb', 'margin', [2025, 2026]),
    'T1_size_sum': ('size_sum', 'total', [2026]),
    'T2_reb_sum': ('reb_sum', 'total', [2025, 2026]),
    'T3_fta_sum': ('fta_sum', 'total', [2025, 2026]),
    'T4_interior_sum': ('interior_sum', 'total', [2025, 2026]),
}

oos = pd.read_parquet(ROOT / 'data/cbb/oos_predictions.parquet', columns=['game_id', 'mean_margin', 'mean_total'])
train = phys.merge(oos, on='game_id', how='left')
train = train[train.final.astype(bool)].copy()
train['margin'] = train.home_score - train.away_score
train['total_points'] = train.home_score + train.away_score

coefs = {}
for fid, (col, kind, seasons) in PFEATS.items():
    tgt, mean = ('margin', 'mean_margin') if kind == 'margin' else ('total_points', 'mean_total')
    t = train[train.season.isin(seasons)]
    if kind == 'margin':
        t = t[t.margin != 0]
    t = t[np.isfinite(t[tgt]) & np.isfinite(t[mean]) & np.isfinite(t[col])]
    a, b, c = ols(t[tgt].values, t[mean].values, t[col].values)
    # feature-only slope and its CI for reference
    coefs[fid] = dict(feature=col, kind=kind, fit_seasons=seasons, a=float(a), b=float(b), c=float(c), n_fit=int(len(t)),
                      feature_sd_fit=float(t[col].std()))

# 2027 official means for all finals (vs-actuals test): current_predictions, filled by first pre-tip snapshot
cur = pd.read_parquet(ROOT / 'data/cbb/current_predictions.parquet', columns=['game_id', 'mean_margin', 'mean_total'])
off27 = cur.set_index('game_id')[['mean_margin', 'mean_total']].copy()
add = Ffirst.loc[~Ffirst.index.isin(off27.index), ['mean_margin', 'mean_total']]
off27 = pd.concat([off27, add])
g27 = phys[(phys.season == 2027) & phys.final.astype(bool)].copy()
g27['margin'] = g27.home_score - g27.away_score
g27['total_points'] = g27.home_score + g27.away_score
g27['off_margin'] = off27.mean_margin.reindex(g27.game_id).values
g27['off_total'] = off27.mean_total.reindex(g27.game_id).values
g27['ptdate'] = pd.to_datetime(g27.start_utc, utc=True).dt.tz_convert('America/Los_Angeles').dt.date.astype(str)

def contract_probs(d, market, mm, mt, sdm, sdt):
    if market == 'spread':
        team_mean = np.where(d.side.values == 1, mm, -np.asarray(mm))
        return gt_probability(team_mean, sdm, d.strike.values)
    if market == 'winner':
        ph = gt_probability(mm, sdm, 0, no_ties=True)
        return np.where(d.side.values == 1, ph, 1 - ph)
    if market == 'total':
        return gt_probability(mt, sdt, d.strike.values)
    raise ValueError(market)

def leg_returns(d, p, prefix):
    """Buy side favored by p vs ask after fee. Returns frame with r and chosen flag."""
    ya, na = d.ya.values, 1 - d.yb.values
    ev_yes = p - ya - fee(ya)
    ev_no = (1 - p) - na - fee(na)
    yes_ok = (ya >= 0.01) & (ya <= 0.99)
    no_ok = (na >= 0.01) & (na <= 0.99)
    pick_yes = (ev_yes > 0) & yes_ok & ((ev_yes >= ev_no) | ~(ev_no > 0) | ~no_ok)
    pick_no = (ev_no > 0) & no_ok & ~pick_yes
    y = d.outcome.values.astype(float)
    r_yes = (y - ya - fee(ya)) * 100
    r_no = ((1 - y) - na - fee(na)) * 100
    chosen = pick_yes | pick_no
    r = np.where(pick_yes, r_yes, np.where(pick_no, r_no, np.nan))
    hit = np.where(pick_yes, y, np.where(pick_no, 1 - y, np.nan))
    ask = np.where(pick_yes, ya, np.where(pick_no, na, np.nan))
    return pd.DataFrame(dict(game_id=d.game_id.values, ptdate=d.ptdate.values, chosen=chosen, r=r, hit=hit, ask=ask,
                             pick_yes=pick_yes, pick_no=pick_no))

def summarize_legs(L):
    x = L[L.chosen]
    if len(x) == 0:
        return dict(n_legs=0)
    c = ci(x, 'r', levels=(90, 95))
    nd = int(x.ptdate.nunique())
    return dict(n_legs=int(len(x)), n_games=int(x.game_id.nunique()), n_dates=nd, n_yes=int(x.pick_yes.sum()), n_no=int(x.pick_no.sum()),
                hit=float(x.hit.mean()), mean_ask=float(x.ask.mean()), r=c, too_short=nd < 14)

def score_contracts(d, market, col, coef, kind):
    mm, mt = d.mean_margin.values, d.mean_total.values
    if kind == 'margin':
        adj_m = coef['a'] + coef['b'] * mm + coef['c'] * d[col].values; adj_t = mt
    else:
        adj_t = coef['a'] + coef['b'] * mt + coef['c'] * d[col].values; adj_m = mm
    p_adj = contract_probs(d, market, adj_m, adj_t, d.sd_margin.values, d.sd_total.values)
    p_off = contract_probs(d, market, mm, mt, d.sd_margin.values, d.sd_total.values)
    y = d.outcome.values.astype(float)
    dd = pd.DataFrame(dict(game_id=d.game_id.values,
                           d_brier_ask=brier(p_adj, y) - brier(d.ya.values, y), d_ll_ask=ll(p_adj, y) - ll(d.ya.values, y),
                           d_brier_off=brier(p_adj, y) - brier(p_off, y), d_ll_off=ll(p_adj, y) - ll(p_off, y),
                           d_brier_off_vs_ask=brier(p_off, y) - brier(d.ya.values, y)))
    out = dict(contracts=int(len(d)), games=int(d.game_id.nunique()), n_dates=int(d.ptdate.nunique()))
    for c in ['d_brier_ask', 'd_ll_ask', 'd_brier_off', 'd_ll_off', 'd_brier_off_vs_ask']:
        out[c] = ci(dd, c, levels=(95,))
    out['legs_adj'] = summarize_legs(leg_returns(d, p_adj, 'adj'))
    out['legs_off'] = summarize_legs(leg_returns(d, p_off, 'off'))
    b, l = out['d_brier_ask'], out['d_ll_ask']
    if out['n_dates'] < 14: v = 'TOO SHORT'
    elif b['hi95'] < 0 and l['hi95'] < 0: v = 'PASS'
    elif b['lo95'] > 0: v = 'FAIL'
    else: v = 'OPEN'
    out['verdict'] = v
    return out

base = snap[snap.quote_ok & (snap.ya > 0)].copy()
base = base.merge(Flast[['mean_margin', 'sd_margin', 'mean_total', 'sd_total']], left_on='game_id', right_index=True, how='left')
base = base.merge(phys.drop(columns=['season', 'start_utc', 'final', 'home_score', 'away_score']), on='game_id', how='left')

angle1 = dict(coefficients=coefs, features={})
for fid, (col, kind, seasons) in PFEATS.items():
    coef = coefs[fid]
    rec = dict(feature=col, kind=kind)
    # A. vs actuals on all 2027 finals
    if kind == 'margin':
        u = g27[(g27.margin != 0)]
        resid = u.margin - u.off_margin
    else:
        u = g27
        resid = u.total_points - u.off_total
    x = u[col].values.astype(float)
    ok = np.isfinite(resid.values) & np.isfinite(x)
    rec['vs_actuals'] = slope_ci(x, resid.values)
    if ok.sum() > 10:
        adj = coef['a'] + coef['b'] * (u.off_margin if kind == 'margin' else u.off_total).values + coef['c'] * x
        act = (u.margin if kind == 'margin' else u.total_points).values
        offm = (u.off_margin if kind == 'margin' else u.off_total).values
        rec['vs_actuals']['rmse_adj_minus_off'] = float(np.sqrt(np.mean((act[ok] - adj[ok]) ** 2)) - np.sqrt(np.mean((act[ok] - offm[ok]) ** 2)))
        rec['vs_actuals']['n_dates'] = int(u.ptdate[ok].nunique())
    # B/C vs asks
    markets = ['spread', 'winner'] if kind == 'margin' else ['total']
    for mk in markets:
        series = {'spread': 'KXNCAAMBSPREAD', 'winner': 'KXNCAAMBGAME', 'total': 'KXNCAAMBTOTAL'}[mk]
        d = base[(base.series == series) & base.fresh & base.mean_margin.notna() & base.sd_margin.notna() & base[col].notna()].copy()
        if mk in ('spread', 'winner'):
            d = d[d.side.isin([1.0, -1.0])]
        if mk == 'spread':
            d = d[d.strike.notna()]
        rec[mk] = score_contracts(d, mk, col, coef, kind)
        # sensitivity: no freshness rule
        d2 = base[(base.series == series) & base.mean_margin.notna() & base.sd_margin.notna() & base[col].notna()].copy()
        if mk in ('spread', 'winner'):
            d2 = d2[d2.side.isin([1.0, -1.0])]
        rec[mk + '_allquotes_sensitivity'] = score_contracts(d2, mk, col, coef, kind)
    angle1['features'][fid] = rec

# D. dedicated major vs non-major mismatch subset
sub = dict()
mm_games = set(phys[phys.one_major_mismatch.astype(bool)].game_id)
for fid in ['P1_height_diff', 'P2_reb_mismatch', 'P7_major_vs_nonmajor_signed', 'P8_major_x_height', 'P9_major_x_reb']:
    col, kind, _ = PFEATS[fid]
    d = base[(base.series == 'KXNCAAMBSPREAD') & base.fresh & base.mean_margin.notna() & base[col].notna() & base.game_id.isin(mm_games)].copy()
    d = d[d.side.isin([1.0, -1.0]) & d.strike.notna()]
    sub[fid] = score_contracts(d, 'spread', col, coefs[fid], kind) if len(d) else dict(contracts=0)
# descriptive: major team margin vs official expected margin in mismatch games
u = g27[g27.one_major_mismatch.astype(bool) & g27.off_margin.notna()].copy()
sgn = u.major_vs_nonmajor_signed.values
u['major_margin'] = sgn * u.margin
u['major_off_margin'] = sgn * u.off_margin
u['major_resid'] = u.major_margin - u.major_off_margin
u['major_height_edge'] = sgn * u.height_diff
desc = dict(games=int(len(u)), n_dates=int(u.ptdate.nunique()),
            major_win_rate=float((u.major_margin > 0).mean()),
            major_margin_mean=float(u.major_margin.mean()), major_off_margin_mean=float(u.major_off_margin.mean()),
            major_resid=ci(u, 'major_resid', levels=(95,)))
for lab, m in [('major_taller', u.major_height_edge > 0), ('major_not_taller', u.major_height_edge <= 0)]:
    x = u[m & u.major_height_edge.notna()]
    desc[lab] = dict(games=int(len(x)), major_resid=ci(x, 'major_resid', levels=(95,)) if len(x) else None,
                     major_margin_mean=float(x.major_margin.mean()) if len(x) else None)
# Kalshi moneyline: major team YES legs in mismatch games
ml = snap[(snap.series == 'KXNCAAMBGAME') & snap.quote_ok].merge(phys[['game_id', 'major_vs_nonmajor_signed', 'one_major_mismatch', 'height_diff']], on='game_id')
ml = ml[ml.one_major_mismatch.astype(bool)].copy()
ml['is_major_side'] = ml.side == ml.major_vs_nonmajor_signed
mj = ml[ml.is_major_side & (ml.ya >= 0.01) & (ml.ya <= 0.99)].copy()
mj['r'] = (mj.outcome - mj.ya - fee(mj.ya)) * 100
mn = ml[~ml.is_major_side].copy()
mn['no_ask'] = 1 - mn.yb  # NO on the non-major side == major wins
mn['r'] = (mn.outcome * 0 + (1 - mn.outcome) - mn.no_ask - fee(mn.no_ask)) * 100
mn['hit'] = 1 - mn.outcome
desc['kalshi_major_ml_yes'] = dict(n=int(len(mj)), hit=float(mj.outcome.mean()), mean_ask=float(mj.ya.mean()), r=ci(mj, 'r', (90, 95)), n_dates=int(mj.ptdate.nunique()))
desc['kalshi_nonmajor_ml_no'] = dict(n=int(len(mn)), hit=float(mn.hit.mean()), mean_ask=float(mn.no_ask.mean()), r=ci(mn, 'r', (90, 95)), n_dates=int(mn.ptdate.nunique()))
# spread contracts: MAJOR team covering (YES on major-listed) and NO on non-major-listed
sp = snap[(snap.series == 'KXNCAAMBSPREAD') & snap.quote_ok & snap.strike.notna()].merge(phys[['game_id', 'major_vs_nonmajor_signed', 'one_major_mismatch']], on='game_id')
sp = sp[sp.one_major_mismatch.astype(bool)].copy()
a1 = sp[sp.side == sp.major_vs_nonmajor_signed].copy()
a1['r'] = (a1.outcome - a1.ya - fee(a1.ya)) * 100; a1['hit'] = a1.outcome; a1['ask'] = a1.ya
a2 = sp[sp.side == -sp.major_vs_nonmajor_signed].copy()
a2['hit'] = 1 - a2.outcome; a2['ask'] = 1 - a2.yb; a2['r'] = (a2.hit - a2.ask - fee(a2.ask)) * 100
maj_cover = pd.concat([a1[['game_id', 'ptdate', 'strike', 'hit', 'ask', 'r']], a2[['game_id', 'ptdate', 'strike', 'hit', 'ask', 'r']]])
maj_cover = maj_cover[(maj_cover.ask >= 0.01) & (maj_cover.ask <= 0.99)]
desc['kalshi_major_spread_sides_all_strikes'] = dict(n=int(len(maj_cover)), games=int(maj_cover.game_id.nunique()), n_dates=int(maj_cover.ptdate.nunique()),
                                                     hit=float(maj_cover.hit.mean()), mean_ask=float(maj_cover.ask.mean()), r=ci(maj_cover, 'r', (90, 95)))
sub['descriptive'] = desc
angle1['major_vs_nonmajor_subset'] = sub
results['angle1'] = angle1

# ================================================================== ANGLE 2
# settlement semantics verification
sem = {}
gs = games.set_index('game_id')
mlall = snap[snap.series == 'KXNCAAMBGAME'].copy()
mlall['mid'] = (mlall.ya + mlall.yb) / 2
fav = mlall.sort_values('mid').groupby('game_id').tail(1)[['game_id', 'side', 'ya', 'yb', 'mid', 'outcome', 'fresh', 'quote_ok', 'ptdate']].rename(
    columns={'side': 'fav_side', 'ya': 'fav_ml_ask', 'yb': 'fav_ml_bid', 'mid': 'fav_ml_mid', 'outcome': 'fav_won', 'fresh': 'ml_fresh', 'quote_ok': 'ml_ok'})
# ties in mid -> skip
cnt = mlall.groupby('game_id').mid.nunique()
tied = set(cnt[cnt < 2].index)
fav = fav[~fav.game_id.isin(tied)]
for s, hcol, acol in [('KXNCAAMBSPREAD', 'home_score', 'away_score'), ('KXNCAAMB1HSPREAD', 'home_h1', 'away_h1')]:
    x = snap[snap.series == s].merge(games[['game_id', hcol, acol]], on='game_id').merge(fav[['game_id', 'fav_side']], on='game_id', how='left')
    m = (x[hcol] - x[acol]) * x.side
    yes_rule = float(((m > x.strike).astype(int) == x.outcome).mean())
    dog = x[x.side == -x.fav_side]
    fm = (dog[hcol] - dog[acol]) * dog.fav_side
    dog_no = float(((1 - dog.outcome) == (fm > -dog.strike).astype(int)).mean())
    fv = x[x.side == x.fav_side]
    fm2 = (fv[hcol] - fv[acol]) * fv.fav_side
    fav_no = float(((1 - fv.outcome) == (fm2 < fv.strike).astype(int)).mean())
    sem[s] = dict(rows=int(len(x)), min_strike=float(x.strike.min()), strikes_all_positive=bool((x.strike > 0).all()),
                  yes_rule_match=yes_rule, underdog_listed_rows=int(len(dog)), underdog_NO_equals_fav_plus_cushion=dog_no,
                  favorite_listed_rows=int(len(fv)), favorite_NO_equals_underdog_plus_cushion=fav_no,
                  games=int(x.game_id.nunique()), games_with_underdog_listed=int(dog.game_id.nunique()))
results['angle2_semantics'] = sem
results['angle2_semantics']['ml_mid_ties_skipped'] = len(tied)

# market spread: largest favorite-listed strike with mid >= 0.5
def market_spread(series):
    x = snap[(snap.series == series) & snap.quote_ok].merge(fav[['game_id', 'fav_side']], on='game_id')
    x = x[x.side == x.fav_side].copy()
    x['mid'] = (x.ya + x.yb) / 2
    lad = x[x.mid >= 0.5].groupby('game_id').strike.max()
    has = x.groupby('game_id').size()
    out = pd.Series(np.where(has.index.isin(lad.index), lad.reindex(has.index).values, 0.5), index=has.index)  # 0.5 => favorite wins-by-over-1.5 below 50%
    return out

CBANDS = [('+1.5..+3.5', 1.5, 3.5), ('+4.5..+7.5', 4.5, 7.5), ('+8.5..+12.5', 8.5, 12.5), ('+13.5+', 13.5, 999)]
ABANDS = [('[0.80,0.85)', 0.80, 0.85), ('[0.85,0.90)', 0.85, 0.90), ('[0.90,0.95)', 0.90, 0.95), ('[0.95,0.99]', 0.95, 0.9901)]
FAVDEFS = [('ML>=0.75', 'ml', 0.75), ('ML>=0.80', 'ml', 0.80), ('ML>=0.85', 'ml', 0.85), ('ML>=0.90', 'ml', 0.90),
           ('MKTSPR>=7.5', 'spr', 7.5), ('MKTSPR>=10.5', 'spr', 10.5), ('MKTSPR>=13.5', 'spr', 13.5)]

def leg_cell(L, label):
    if len(L) == 0:
        return dict(cell=label, n_legs=0)
    nd = int(L.ptdate.nunique())
    dates = sorted(L.ptdate.unique())
    med = sorted(snap.ptdate.unique())  # dataset median over all snapshot PT dates
    all_dates = sorted(L.attrs.get('dataset_dates', dates))
    mdate = all_dates[len(all_dates) // 2] if len(all_dates) % 2 == 1 else all_dates[len(all_dates) // 2 - 1]
    early, late = L[L.ptdate <= mdate], L[L.ptdate > mdate]
    fr = L[L.fresh]
    c = ci(L, 'r', (90, 95))
    out = dict(cell=label, n_legs=int(len(L)), n_games=int(L.game_id.nunique()), n_dates=nd,
               hit=float(L.y.mean()), mean_ask=float(L.a.mean()), r=c,
               fresh=dict(n_legs=int(len(fr)), n_dates=int(fr.ptdate.nunique()), hit=float(fr.y.mean()) if len(fr) else None,
                          r=ci(fr, 'r', (90, 95)) if len(fr) else None),
               early=dict(n_legs=int(len(early)), hit=float(early.y.mean()) if len(early) else None, r_mean=float(early.r.mean()) if len(early) else None),
               late=dict(n_legs=int(len(late)), hit=float(late.y.mean()) if len(late) else None, r_mean=float(late.r.mean()) if len(late) else None),
               split_date=mdate, too_short=nd < 14)
    out['hit90'] = out['hit'] >= 0.90; out['hit95'] = out['hit'] >= 0.95
    e, l_ = out['early']['r_mean'], out['late']['r_mean']
    out['candidate'] = bool(out['hit90'] and (not out['too_short']) and c.get('lo90') is not None and c['lo90'] > 0
                            and e is not None and l_ is not None and e > 0 and l_ > 0)
    return out

angle2 = dict(cells=[], floors=[], cushions_availability={})
cells_tried = 0
for series in ['KXNCAAMBSPREAD', 'KXNCAAMB1HSPREAD']:
    ms = market_spread('KXNCAAMBSPREAD')  # full-game market spread as the strength signal for both
    fv = fav.copy()
    fv['mkt_spread'] = ms.reindex(fv.game_id).values
    x = snap[(snap.series == series) & snap.quote_ok & snap.strike.notna()].merge(
        fv[['game_id', 'fav_side', 'fav_ml_ask', 'mkt_spread']], on='game_id', how='inner')
    ds_dates = sorted(x.ptdate.unique())
    dog = x[x.side == -x.fav_side].copy()
    dog['a'] = 1 - dog.yb; dog['y'] = 1 - dog.outcome
    dog = dog[(dog.a >= 0.01) & (dog.a <= 0.99)]
    dog['r'] = (dog.y - dog.a - fee(dog.a)) * 100
    # contrast: NO on favorite-listed = underdog +X.5
    fno = x[x.side == x.fav_side].copy()
    fno['a'] = 1 - fno.yb; fno['y'] = 1 - fno.outcome
    fno = fno[(fno.a >= 0.01) & (fno.a <= 0.99)]
    fno['r'] = (fno.y - fno.a - fee(fno.a)) * 100
    angle2['cushions_availability'][series] = dict(games=int(x.game_id.nunique()), games_with_cushion_legs=int(dog.game_id.nunique()),
                                                   cushion_legs=int(len(dog)), pt_dates=len(ds_dates))
    for fname, ftype, thr in FAVDEFS:
        sel = (dog.fav_ml_ask >= thr) if ftype == 'ml' else (dog.mkt_spread >= thr)
        D = dog[sel].copy(); D.attrs['dataset_dates'] = ds_dates
        base_lab = f'{series.replace("KXNCAAMB", "")}|{fname}'
        c = leg_cell(D, base_lab + '|cushion_all'); c['series'] = series; c['group'] = 'cushion_all'; angle2['cells'].append(c); cells_tried += 1
        for bn, lo, hi in CBANDS:
            B = D[(D.strike >= lo) & (D.strike <= hi)].copy(); B.attrs['dataset_dates'] = ds_dates
            c = leg_cell(B, base_lab + f'|cushion_{bn}'); c['series'] = series; c['group'] = 'cushion_band'; angle2['cells'].append(c); cells_tried += 1
        for bn, lo, hi in ABANDS:
            B = D[(D.a >= lo) & (D.a < hi)].copy(); B.attrs['dataset_dates'] = ds_dates
            c = leg_cell(B, base_lab + f'|ask_{bn}'); c['series'] = series; c['group'] = 'ask_band'; angle2['cells'].append(c); cells_tried += 1
        # contrast: underdog cushions bought via NO on favorite-listed contracts (underdog +X.5), ask band >= 0.80
        selF = (fno.fav_ml_ask >= thr) if ftype == 'ml' else (fno.mkt_spread >= thr)
        Cn = fno[selF & (fno.a >= 0.80)].copy(); Cn.attrs['dataset_dates'] = ds_dates
        c = leg_cell(Cn, base_lab + '|CONTRAST_underdog_cushion_NO_on_fav_listed|ask>=0.80'); c['series'] = series; c['group'] = 'contrast'; angle2['cells'].append(c); cells_tried += 1

# floors: heavy favorite moneyline YES and favorite -1.5 YES
mlf = fav[fav.ml_ok].copy()
mlf['a'] = mlf.fav_ml_ask; mlf['y'] = mlf.fav_won.astype(float)
mlf = mlf[(mlf.a >= 0.01) & (mlf.a <= 0.99)]
mlf['r'] = (mlf.y - mlf.a - fee(mlf.a)) * 100
mlf['fresh'] = mlf.ml_fresh
ms = market_spread('KXNCAAMBSPREAD'); mlf['mkt_spread'] = ms.reindex(mlf.game_id).values
ds_dates = sorted(mlf.ptdate.unique())
spx = snap[(snap.series == 'KXNCAAMBSPREAD') & snap.quote_ok & (snap.strike == 1.5)].merge(
    mlf[['game_id', 'fav_side', 'fav_ml_ask', 'mkt_spread']], on='game_id')
f15 = spx[spx.side == spx.fav_side].copy(); f15['a'] = f15.ya; f15['y'] = f15.outcome.astype(float)
f15 = f15[(f15.a >= 0.01) & (f15.a <= 0.99)]
f15['r'] = (f15.y - f15.a - fee(f15.a)) * 100
for fname, ftype, thr in FAVDEFS:
    for lab, L0 in [('ML_YES', mlf), ('FAV_minus1.5_YES', f15)]:
        sel = (L0.fav_ml_ask >= thr) if ftype == 'ml' else (L0.mkt_spread >= thr)
        L = L0[sel].copy(); L.attrs['dataset_dates'] = ds_dates
        c = leg_cell(L, f'FLOOR|{lab}|{fname}'); c['group'] = 'floor'; angle2['floors'].append(c); cells_tried += 1
# all cushion legs pooled by ask band regardless of favorite threshold (favorite = ML favorite, any strength)
for series in ['KXNCAAMBSPREAD', 'KXNCAAMB1HSPREAD']:
    x = snap[(snap.series == series) & snap.quote_ok & snap.strike.notna()].merge(fav[['game_id', 'fav_side']], on='game_id')
    dog = x[x.side == -x.fav_side].copy(); dog['a'] = 1 - dog.yb; dog['y'] = 1 - dog.outcome
    dog = dog[(dog.a >= 0.01) & (dog.a <= 0.99)]
    dog['r'] = (dog.y - dog.a - fee(dog.a)) * 100
    ds_dates = sorted(x.ptdate.unique())
    for bn, lo, hi in ABANDS:
        B = dog[(dog.a >= lo) & (dog.a < hi)].copy(); B.attrs['dataset_dates'] = ds_dates
        c = leg_cell(B, f'{series.replace("KXNCAAMB", "")}|ANY_ML_FAV|ask_{bn}'); c['series'] = series; c['group'] = 'any_fav_ask_band'
        angle2['cells'].append(c); cells_tried += 1
angle2['cells_tried'] = cells_tried
results['angle2'] = angle2

(HERE / 'results.json').write_text(json.dumps(results, indent=1, default=str))
print('written results.json; angle2 cells tried', cells_tried)
