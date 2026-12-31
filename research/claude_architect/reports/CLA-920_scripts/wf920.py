#!/usr/bin/env python3
"""CLA-920 (pass 4): NHL penalty drawing, season walk-forward on the lake parquet tables.

Reads ONLY parquet/CSV (no SQLite, no network). Drops every row with is_holdout == 1 and every game dated
2026-12-27 or later BEFORE any statistic is computed. Writes JSON results beside this file.

Run from anywhere:  python3 -B wf920.py
"""
import os, json, sys
import numpy as np, pandas as pd
from collections import defaultdict, deque

ROOT = '/workspace/master-betting'
LAKE = ROOT + '/data/lake/sport=nhl/'
REFS = ROOT + '/research/context/ref_history/nhl_games_refs_asof.csv'
OUT = os.path.dirname(os.path.abspath(__file__)) + '/'
HOLD = 20261227
K_PEN, K_GOAL, K_PLAYER = 10.0, 15.0, 20.0
RES = {}


def to_int_date(s):
    return pd.to_datetime(s.astype(str).str[:10]).dt.strftime('%Y%m%d').astype(int)


# ----------------------------------------------------------------------------- load
def load_team():
    cols = ['team', 'gameId', 'opposingTeam', 'home_or_away', 'gameDate', 'situation', 'iceTime', 'goalsFor',
            'goalsAgainst', 'penaltiesFor', 'penaltiesAgainst', 'penalityMinutesFor', 'xGoalsFor', 'xGoalsAgainst',
            'playoffGame', 'is_holdout']
    fr = []
    for s in range(2010, 2027):
        p = f'{LAKE}table=moneypuck_games/season={s}/part.parquet'
        if not os.path.exists(p):
            continue
        d = pd.read_parquet(p, columns=cols)
        d = d[(d.is_holdout == 0) & (d.gameDate < HOLD) & (d.playoffGame == 0)]
        fr.append(d)
    d = pd.concat(fr, ignore_index=True)
    a = d[d.situation == 'all'].drop(columns=['situation', 'playoffGame', 'is_holdout'])
    f = d[d.situation == '5on5'][['gameId', 'team', 'goalsFor', 'iceTime']].rename(
        columns={'goalsFor': 'gf55', 'iceTime': 'ice55'})
    t = a.merge(f, on=['gameId', 'team'], how='left')
    t = t.drop_duplicates(['gameId', 'team'])
    cnt = t.groupby('gameId').team.transform('count')
    t = t[cnt == 2].copy()
    t['home'] = (t.home_or_away.str.upper() == 'HOME').astype(int)
    t = t.rename(columns={'gameId': 'gid', 'gameDate': 'date', 'opposingTeam': 'opp', 'goalsFor': 'gf_mp',
                          'goalsAgainst': 'ga_mp', 'penaltiesFor': 'taken', 'penaltiesAgainst': 'drawn',
                          'penalityMinutesFor': 'pim', 'xGoalsFor': 'xgf', 'xGoalsAgainst': 'xga'})
    t['season'] = t.gid // 1000000
    t['n5_sec'] = t.iceTime - t.ice55
    t['st_gf'] = t.gf_mp - t.gf55
    # schedule scores (include the shootout winner goal)
    fr = []
    sd = f'{LAKE}table=schedule/'
    for s in sorted(os.listdir(sd)):
        x = pd.read_parquet(sd + s + '/part.parquet',
                            columns=['game_id', 'game_date', 'home_score', 'away_score', 'is_holdout'])
        x = x[x.is_holdout == 0]
        x = x[to_int_date(x.game_date) < HOLD]
        fr.append(x[['game_id', 'home_score', 'away_score']])
    sc = pd.concat(fr, ignore_index=True).drop_duplicates('game_id').rename(columns={'game_id': 'gid'})
    t = t.merge(sc, on='gid', how='left')
    t['sf'] = np.where(t.home == 1, t.home_score, t.away_score)
    t['sa'] = np.where(t.home == 1, t.away_score, t.home_score)
    # official power-play opportunities 2023-24 .. 2026-27
    r = pd.read_csv(REFS, usecols=['gid', 'pp_opp_a', 'pp_opp_h', 'date'])
    r = r[to_int_date(r.date) < HOLD].drop(columns=['date']).drop_duplicates('gid')
    t = t.merge(r, on='gid', how='left')
    t['ppo'] = np.where(t.home == 1, t.pp_opp_h, t.pp_opp_a)
    t = t.drop(columns=['pp_opp_h', 'pp_opp_a', 'home_or_away', 'home_score', 'away_score'])
    return t.sort_values(['date', 'gid', 'home']).reset_index(drop=True)


# ----------------------------------------------------------------------------- as-of state
def asof_team(t):
    lo_q, lg_q = deque(maxlen=600), deque(maxlen=600)
    st = {}
    ly = {}
    seas_sum = defaultdict(lambda: [0.0, 0])
    feats = []
    for date, g in t.groupby('date', sort=True):
        lo = float(np.mean(lo_q)) if len(lo_q) >= 60 else 4.0
        lg = float(np.mean(lg_q)) if len(lg_q) >= 60 else 2.9
        rows = g.to_dict('records')
        # roll seasons
        for r in rows:
            s = st.get(r['team'])
            if s is None or s['season'] != r['season']:
                if s is not None and s['n'] >= 20:
                    lsum, ln = seas_sum[s['season']]
                    lm = lsum / max(ln, 1)
                    ly[r['team']] = (s['dr'] / s['n'] / lm, s['tk'] / s['n'] / lm) if lm > 0 else (1.0, 1.0)
                elif s is None:
                    ly.setdefault(r['team'], (1.0, 1.0))
                st[r['team']] = dict(season=r['season'], n=0, dr=0.0, tk=0.0, gf=0.0, ga=0.0, xgf=0.0, xga=0.0,
                                     ew_dr=lo, ew_tk=lo, last=None)
        for r in rows:
            T, O = st[r['team']], st.get(r['opp'])
            if O is None:
                O = dict(n=0, dr=0.0, tk=0.0, gf=0.0, ga=0.0, xgf=0.0, xga=0.0, ew_dr=lo, ew_tk=lo, last=None)
            lyT, lyO = ly.get(r['team'], (1.0, 1.0)), ly.get(r['opp'], (1.0, 1.0))

            def sh(v, n, k, prior):
                return (v + k * prior) / (n + k)
            f = dict(gid=r['gid'], team=r['team'], lo=lo, lg=lg, n_T=T['n'], n_O=O['n'],
                     dr_T=sh(T['dr'], T['n'], K_PEN, lo), tk_T=sh(T['tk'], T['n'], K_PEN, lo),
                     dr_O=sh(O['dr'], O['n'], K_PEN, lo), tk_O=sh(O['tk'], O['n'], K_PEN, lo),
                     ly_dr_T=lo * lyT[0], ly_tk_T=lo * lyT[1], ly_dr_O=lo * lyO[0], ly_tk_O=lo * lyO[1],
                     ew_dr_T=T['ew_dr'], ew_tk_T=T['ew_tk'], ew_dr_O=O['ew_dr'], ew_tk_O=O['ew_tk'],
                     gfr_T=sh(T['gf'], T['n'], K_GOAL, lg), gar_T=sh(T['ga'], T['n'], K_GOAL, lg),
                     gfr_O=sh(O['gf'], O['n'], K_GOAL, lg), gar_O=sh(O['ga'], O['n'], K_GOAL, lg),
                     xgfr_T=sh(T['xgf'], T['n'], K_GOAL, lg), xgar_T=sh(T['xga'], T['n'], K_GOAL, lg),
                     xgfr_O=sh(O['xgf'], O['n'], K_GOAL, lg), xgar_O=sh(O['xga'], O['n'], K_GOAL, lg),
                     b2b_T=int(T['last'] is not None and date - T['last'] == 1))
            feats.append(f)
        for r in rows:  # update after the whole date is scored
            T = st[r['team']]
            T['n'] += 1; T['dr'] += r['drawn']; T['tk'] += r['taken']
            gf = r['sf'] if r['sf'] == r['sf'] else r['gf_mp']
            ga = r['sa'] if r['sa'] == r['sa'] else r['ga_mp']
            T['gf'] += gf; T['ga'] += ga; T['xgf'] += r['xgf']; T['xga'] += r['xga']
            T['ew_dr'] = 0.9 * T['ew_dr'] + 0.1 * r['drawn']; T['ew_tk'] = 0.9 * T['ew_tk'] + 0.1 * r['taken']
            T['last'] = date
            lo_q.append(r['drawn']); lg_q.append(gf)
            seas_sum[r['season']][0] += r['drawn']; seas_sum[r['season']][1] += 1
    F = pd.DataFrame(feats)
    t = t.merge(F, on=['gid', 'team'], how='left')
    t['xo'] = t.dr_T * t.tk_O / t.lo
    t['xk'] = t.tk_T * t.dr_O / t.lo
    return t


# ----------------------------------------------------------------------------- stats helpers
def cl_se(v, cl):
    """Mean and cluster-robust SE of v with clusters cl."""
    v = np.asarray(v, float); m = v.mean()
    s = pd.Series(v - m).groupby(np.asarray(cl)).sum().values
    return float(m), float(np.sqrt((s ** 2).sum()) / len(v))


def fit_logit(X, y, l2=1e-3, it=30):
    n, k = X.shape; b = np.zeros(k); pen = np.r_[0.0, np.ones(k - 1)] * l2
    for _ in range(it):
        z = np.clip(X @ b, -30, 30); p = 1 / (1 + np.exp(-z)); W = p * (1 - p)
        g = X.T @ (y - p) - pen * b
        H = (X * W[:, None]).T @ X + np.diag(pen) + 1e-9 * np.eye(k)
        step = np.linalg.solve(H, g); b += step
        if np.max(np.abs(step)) < 1e-8:
            break
    return b


def design(df, cols, mu=None, sd=None):
    X = df[cols].values.astype(float)
    if mu is None:
        mu, sd = X.mean(0), X.std(0) + 1e-12
    return np.c_[np.ones(len(X)), (X - mu) / sd], mu, sd


def wf_logit(df, base, pen, ycol, first_test):
    """Season walk-forward. Train on all seasons < S, test season S. Returns test frame with p_b, p_p."""
    outs = []
    coef_last = None
    for S in sorted(df.season.unique()):
        if S < first_test:
            continue
        tr, te = df[df.season < S], df[df.season == S]
        if len(tr) < 500 or len(te) == 0:
            continue
        y = tr[ycol].values.astype(float)
        Xb, mu, sd = design(tr, base); bb = fit_logit(Xb, y)
        Xp, mu2, sd2 = design(tr, base + pen); bp = fit_logit(Xp, y)
        te = te.copy()
        te['p_b'] = 1 / (1 + np.exp(-(design(te, base, mu, sd)[0] @ bb)))
        te['p_p'] = 1 / (1 + np.exp(-(design(te, base + pen, mu2, sd2)[0] @ bp)))
        outs.append(te)
        coef_last = dict(zip(['const'] + base + pen, [round(float(c), 4) for c in bp]))
    return pd.concat(outs, ignore_index=True), coef_last


def evaluate(te, ycol, name):
    y = te[ycol].values.astype(float); pb, pp = te.p_b.values, te.p_p.values
    d = (pp - y) ** 2 - (pb - y) ** 2
    m, se = cl_se(d, te.date.values)
    by = te.assign(d=d).groupby('season').d.mean()
    sh = pp - pb
    out = dict(leg=name, n=int(len(te)), dates=int(te.date.nunique()), hit=round(float(y.mean()), 4),
               brier_base=round(float(((pb - y) ** 2).mean()), 5), brier_pen=round(float(((pp - y) ** 2).mean()), 5),
               diff=round(m, 6), se=round(se, 6), z=round(m / se, 2) if se > 0 else None,
               seasons_improved=f'{int((by < 0).sum())}/{len(by)}',
               mean_abs_shift_pp=round(float(np.abs(sh).mean()) * 100, 2),
               p90_abs_shift_pp=round(float(np.quantile(np.abs(sh), 0.9)) * 100, 2))
    # calibration buckets
    bk = []
    for lo_, hi_ in [(0.0, 0.8), (0.8, 0.85), (0.85, 0.9), (0.9, 0.95), (0.95, 1.01)]:
        for tag, p in (('base', pb), ('pen', pp)):
            k = (p >= lo_) & (p < hi_)
            if k.sum() >= 30:
                mm, ss = cl_se(y[k] - p[k], te.date.values[k])
                bk.append(dict(model=tag, bucket=f'{lo_:.2f}-{min(hi_,1):.2f}', n=int(k.sum()),
                               mean_p=round(float(p[k].mean()), 4), hit=round(float(y[k].mean()), 4),
                               gap_pp=round(mm * 100, 2), se_pp=round(ss * 100, 2)))
    out['buckets'] = bk
    # flag cells: deciles of the penalty shift (features only, no outcome)
    q10, q90 = np.quantile(sh, [0.1, 0.9])
    cells = []
    for tag, k in (('PEN_ADVERSE_decile', sh <= q10), ('PEN_NEUTRAL_mid80', (sh > q10) & (sh < q90)),
                   ('PEN_FAVOURABLE_decile', sh >= q90)):
        mm, ss = cl_se(y[k] - pb[k], te.date.values[k])
        cells.append(dict(cell=tag, n=int(k.sum()), mean_shift_pp=round(float(sh[k].mean()) * 100, 2),
                          base_p=round(float(pb[k].mean()), 4), hit=round(float(y[k].mean()), 4),
                          resid_pp=round(mm * 100, 2), se_pp=round(ss * 100, 2)))
    out['cells'] = cells
    # 90%+ selection: does picking by p_pen beat picking by p_base? (same count of legs)
    kb = pb >= 0.90
    if kb.sum() >= 50:
        thr = np.sort(pp)[::-1][kb.sum() - 1]
        kp = pp >= thr
        out['sel90'] = dict(n=int(kb.sum()), hit_by_base=round(float(y[kb].mean()), 4),
                            hit_by_pen=round(float(y[kp].mean()), 4), overlap=round(float((kb & kp).sum() / kb.sum()), 3))
    return out


# ----------------------------------------------------------------------------- Test A
def test_a(t):
    e = t[(t.season >= 2011)].copy()
    e['sd_T'] = e.gfr_T - e.gar_T; e['sd_O'] = e.gfr_O - e.gar_O
    cols = ['dr_T', 'tk_O', 'tk_T', 'dr_O', 'home', 'lo', 'ly_dr_T', 'ly_tk_O', 'ew_dr_T', 'ew_tk_O', 'sd_T', 'sd_O',
            'b2b_T']
    e['m2'] = np.nan
    coef = None
    for S in range(2013, 2027):
        tr = e[(e.season < S)]; te = e[e.season == S]
        if len(te) == 0:
            continue
        X, mu, sd = design(tr, cols); b = np.linalg.solve(X.T @ X + 1e-6 * np.eye(X.shape[1]), X.T @ tr.drawn.values)
        e.loc[te.index, 'm2'] = design(te, cols, mu, sd)[0] @ b
        coef = dict(zip(['const'] + cols, [round(float(c), 4) for c in b]))
    v = e[(e.season >= 2013) & (e.n_T >= 8) & (e.n_O >= 8)].copy()

    def blk(x, ycol):
        x = x[x[ycol].notna()]
        y = x[ycol].values
        o = dict(n=int(len(x)), mean_y=round(float(y.mean()), 3), sd_y=round(float(y.std()), 3))
        for m in ('xo', 'm2'):
            p = x[m].values
            # rescale forecast level to the target when the target is official chances
            sc = y.mean() / p.mean() if ycol != 'drawn' else 1.0
            o['r_' + m] = round(float(np.corrcoef(p, y)[0, 1]), 4)
            o['skill_' + m] = round(float(1 - ((p * sc - y) ** 2).mean() / ((x.lo.values * (y.mean() / x.lo.values.mean() if ycol != 'drawn' else 1.0) - y) ** 2).mean()), 4)
            o['sd_' + m] = round(float(p.std()), 3)
        return o
    A = dict(pooled_drawn=blk(v, 'drawn'), official_ppo_2023_26=blk(v, 'ppo'), coef_last_fold=coef)
    A['by_era'] = {k: blk(v[(v.season >= a) & (v.season <= b)], 'drawn') for k, (a, b) in
                   {'2013-16': (2013, 2016), '2017-20': (2017, 2020), '2021-23': (2021, 2023), '2024-25': (2024, 2025),
                    '2026': (2026, 2026)}.items()}
    A['by_season_r'] = {int(s): [round(float(np.corrcoef(x.xo, x.drawn)[0, 1]), 3),
                                 round(float(np.corrcoef(x.m2, x.drawn)[0, 1]), 3), int(len(x))]
                        for s, x in v.groupby('season')}
    # terciles of m2 within season (features only)
    v['ter'] = v.groupby('season').m2.transform(lambda s: pd.qcut(s, 3, labels=False, duplicates='drop'))
    A['m2_terciles'] = [dict(ter=int(k), n=int(len(x)), m2=round(float(x.m2.mean()), 3), drawn=round(float(x.drawn.mean()), 3),
                             ppo=round(float(x.ppo.mean()), 3) if x.ppo.notna().any() else None,
                             n5_sec=round(float(x.n5_sec.mean()), 1), st_gf=round(float(x.st_gf.mean()), 3),
                             sf=round(float(x.sf.mean()), 3)) for k, x in v.groupby('ter')]
    # proxy quality + reliability
    o = t[t.ppo.notna()]
    A['proxy'] = dict(n=int(len(o)), r_drawn_ppo=round(float(np.corrcoef(o.drawn, o.ppo)[0, 1]), 3),
                      r_taken_ppo=round(float(np.corrcoef(o.taken, o.ppo)[0, 1]), 3),
                      mean_drawn=round(float(o.drawn.mean()), 3), mean_ppo=round(float(o.ppo.mean()), 3))
    # realised chance -> goals mechanism (descriptive, after the fact)
    w = t[t.sf.notna()]
    A['mechanism'] = dict(n=int(len(w)), slope_sf_on_drawn=round(float(np.polyfit(w.drawn, w.sf, 1)[0]), 4),
                          slope_stgf_on_drawn=round(float(np.polyfit(w.drawn, w.st_gf, 1)[0]), 4),
                          r_drawn_taken_same_game=round(float(np.corrcoef(w.drawn, w.taken)[0, 1]), 3))
    # split-half reliability by team-season
    g = t[t.season >= 2011].copy(); g['odd'] = g.groupby(['team', 'season']).cumcount() % 2
    hh = g.groupby(['team', 'season', 'odd']).agg(dr=('drawn', 'mean'), tk=('taken', 'mean'), n=('drawn', 'size')).unstack('odd')
    hh = hh[(hh[('n', 0)] >= 30) & (hh[('n', 1)] >= 30)]
    lm = g.groupby('season').drawn.mean()
    rel = hh.copy()
    A['reliability'] = dict(team_seasons=int(len(hh)),
                            r_draw_odd_even=round(float(np.corrcoef(hh[('dr', 0)] - lm.reindex(hh.index.get_level_values('season')).values,
                                                                    hh[('dr', 1)] - lm.reindex(hh.index.get_level_values('season')).values)[0, 1]), 3),
                            r_take_odd_even=round(float(np.corrcoef(hh[('tk', 0)] - lm.reindex(hh.index.get_level_values('season')).values,
                                                                    hh[('tk', 1)] - lm.reindex(hh.index.get_level_values('season')).values)[0, 1]), 3))
    ts = g.groupby(['team', 'season']).agg(dr=('drawn', 'mean'), tk=('taken', 'mean'), n=('drawn', 'size')).reset_index()
    ts = ts[ts.n >= 40]; ts['drr'] = ts.dr / ts.season.map(lm); ts['tkr'] = ts.tk / ts.season.map(lm)
    nx = ts.assign(season=ts.season + 1).merge(ts, on=['team', 'season'], suffixes=('_prev', ''))
    A['reliability']['yoy_pairs'] = int(len(nx))
    A['reliability']['r_draw_yoy'] = round(float(np.corrcoef(nx.drr_prev, nx.drr)[0, 1]), 3)
    A['reliability']['r_take_yoy'] = round(float(np.corrcoef(nx.tkr_prev, nx.tkr)[0, 1]), 3)
    return A, e[['gid', 'team', 'm2']]


# ----------------------------------------------------------------------------- Test B
def test_b(t):
    t = t[t.sf.notna() & (t.season >= 2011)].copy()
    for c in ('dr_T', 'tk_O', 'tk_T', 'dr_O', 'xo', 'xk'):
        t[c + '_i'] = t[c] / t.lo
    h = t[t.home == 1]; a = t[t.home == 0]
    g = h.merge(a[['gid', 'n_T']].rename(columns={'n_T': 'n_A'}), on='gid')
    g = g[(g.n_T >= 10) & (g.n_A >= 10)].copy()
    g['tot'] = g.sf + g.sa; g['mar'] = g.sf - g.sa
    base = ['gfr_T', 'gar_T', 'gfr_O', 'gar_O', 'xgfr_T', 'xgar_T', 'xgfr_O', 'xgar_O', 'lg']
    pen = ['dr_T_i', 'tk_O_i', 'tk_T_i', 'dr_O_i']
    legs = {'NO Over 9.5 (total<=9)': g.tot <= 9, 'NO Over 8.5 (total<=8)': g.tot <= 8,
            'YES Over 2.5 (total>=3)': g.tot >= 3, 'YES Over 3.5 (total>=4)': g.tot >= 4,
            'NO Under 3.5-mirror: total<=4 (YES Under 4.5)': g.tot <= 4,
            'NO home wins by 3+': g.mar <= 2, 'NO home wins by 4+': g.mar <= 3,
            'NO away wins by 3+': g.mar >= -2, 'NO away wins by 4+': g.mar >= -3}
    out = []
    for name, y in legs.items():
        g['y'] = y.astype(int)
        te, coef = wf_logit(g, base, pen, 'y', 2014)
        r = evaluate(te, 'y', name); r['coef_last_fold_pen'] = {k: coef[k] for k in pen}
        out.append(r)
    # team-game legs
    tt = t[(t.n_T >= 10) & (t.n_O >= 10)].copy()
    baset = ['gfr_T', 'gar_O', 'gfr_O', 'gar_T', 'xgfr_T', 'xgar_O', 'home', 'lg']
    for name, y in {'YES team over 1.5 (2+ goals)': tt.sf >= 2, 'NO team over 4.5 (<=4)': tt.sf <= 4,
                    'NO team over 5.5 (<=5)': tt.sf <= 5, 'YES team over 0.5 (1+ goal)': tt.sf >= 1}.items():
        tt['y'] = y.astype(int)
        te, coef = wf_logit(tt, baset, pen, 'y', 2014)
        r = evaluate(te, 'y', name); r['coef_last_fold_pen'] = {k: coef[k] for k in pen}
        out.append(r)
    return out


# ----------------------------------------------------------------------------- Test C
def player_frame(t):
    cols = ['home_away', 'player_id', 'position', 'goals', 'assists', 'points', 'pim', 'power_play_goals',
            'shots_on_goal', 'toi', 'game_id', 'game_date', 'is_holdout']
    fr = []
    pdir = f'{LAKE}table=player_box/'
    for s in sorted(os.listdir(pdir)):
        x = pd.read_parquet(pdir + s + '/part.parquet', columns=cols)
        x = x[(x.is_holdout == 0)]
        x = x[to_int_date(x.game_date) < HOLD]
        x = x[((x.game_id // 10000) % 100 == 2) & (x.position != 'G') & x.toi.notna()]
        fr.append(x.drop(columns=['is_holdout']))
    p = pd.concat(fr, ignore_index=True).drop_duplicates(['game_id', 'player_id'])
    del fr
    if p.toi.astype(str).str.contains(':').any():
        sp = p.toi.astype(str).str.split(':', expand=True)
        p['toi_m'] = pd.to_numeric(sp[0], errors='coerce') + pd.to_numeric(sp[1], errors='coerce') / 60.0
    else:
        p['toi_m'] = p.toi.astype(float)
    p = p[p.toi_m > 0].copy()
    p['season'] = p.game_id // 1000000
    p['date'] = to_int_date(p.game_date)
    p['home'] = p.home_away.astype(str).str.lower().str[0].eq('h').astype(int)
    p = p.rename(columns={'game_id': 'gid', 'shots_on_goal': 'sog', 'power_play_goals': 'ppg'})
    p = p.sort_values(['player_id', 'date', 'gid']).reset_index(drop=True)
    grp = p.groupby(['player_id', 'season'])
    p['n_s'] = grp.cumcount()
    stats = ['points', 'goals', 'sog', 'ppg', 'pim', 'toi_m']
    for c in stats:
        p['c_' + c] = grp[c].cumsum() - p[c]
    ps = p.groupby(['player_id', 'season'])[stats].agg(['sum']).droplevel(1, axis=1)
    ps['gp'] = p.groupby(['player_id', 'season']).size()
    ps = ps.reset_index().sort_values(['player_id', 'season'])
    for c in stats:
        ps['ly_' + c] = ps.groupby('player_id')[c].shift(1) / ps.groupby('player_id').gp.shift(1)
    ps['ly_gp'] = ps.groupby('player_id').gp.shift(1).fillna(0)
    lg = p.groupby('season')[stats].mean()
    lgp = lg.shift(1)
    p = p.merge(ps[['player_id', 'season', 'ly_gp'] + ['ly_' + c for c in stats]], on=['player_id', 'season'], how='left')
    for c in stats:
        prior = np.where(p.ly_gp >= 20, p['ly_' + c], p.season.map(lgp[c]))
        p[c + '_r'] = (p['c_' + c] + K_PLAYER * prior) / (p.n_s + K_PLAYER)
    p = p[(p.season >= 2012) & ((p.n_s + p.ly_gp) >= 20)]
    keep = ['gid', 'season', 'date', 'home', 'points', 'goals', 'sog'] + [c + '_r' for c in stats]
    p = p[keep].copy()
    for c in keep[4:]:
        p[c] = p[c].astype('float32')
    tm = t[['gid', 'home', 'date', 'lo', 'dr_T', 'tk_O', 'tk_T', 'dr_O', 'gfr_T', 'gar_O', 'n_T', 'n_O', 'drawn']].copy()
    for c in ('dr_T', 'tk_O', 'tk_T', 'dr_O'):
        tm[c + '_i'] = tm[c] / tm.lo
    p = p.merge(tm.drop(columns=['date']), on=['gid', 'home'], how='inner')
    p = p[(p.n_T >= 10) & (p.n_O >= 10)].copy()
    ppn = p.ppg_r / p.ppg_r.mean()
    p['ix_tkO_pp'] = (p.tk_O_i - 1) * ppn
    p['ix_drT_pp'] = (p.dr_T_i - 1) * ppn
    return p


PBASE = ['points_r', 'goals_r', 'sog_r', 'ppg_r', 'toi_m_r', 'pim_r', 'home', 'gfr_T', 'gar_O']
PPEN = ['dr_T_i', 'tk_O_i', 'tk_T_i', 'dr_O_i', 'ix_tkO_pp', 'ix_drT_pp']


def player_classes(p):
    return {
        'YES 1+ point, stars (as-of pts/gm >= 0.85)': (p.points_r >= 0.85, p.points >= 1),
        'YES 1+ point, mid (0.50-0.85) [Dabble analog]': ((p.points_r >= 0.5) & (p.points_r < 0.85), p.points >= 1),
        'NO 2+ points, depth (pts/gm <= 0.55)': (p.points_r <= 0.55, p.points <= 1),
        'NO 2+ points, stars (>= 0.85) [ceiling trap class]': (p.points_r >= 0.85, p.points <= 1),
        'NO 3+ points, stars (>= 0.85)': (p.points_r >= 0.85, p.points <= 2),
        'YES 2+ SOG, shooters (as-of SOG/gm >= 2.8)': (p.sog_r >= 2.8, p.sog >= 2),
        'YES 1+ SOG, shooters (as-of SOG/gm >= 2.0)': (p.sog_r >= 2.0, p.sog >= 1),
        'NO 1+ goal, low scorers (goals/gm <= 0.20)': (p.goals_r <= 0.20, p.goals == 0),
        'NO 2+ goals, stars (goals/gm >= 0.35)': (p.goals_r >= 0.35, p.goals <= 1),
    }


def test_c(t):
    p = player_frame(t)
    base, pen = PBASE, PPEN
    classes = player_classes(p)
    out = []
    for name, (sel, y) in classes.items():
        d = p[sel].copy(); d['y'] = y[sel].astype(int)
        te, coef = wf_logit(d, base, pen, 'y', 2015)
        r = evaluate(te, 'y', name); r['coef_last_fold_pen'] = {k: coef[k] for k in pen}
        # realised (after the fact) own-team drawn penalties: descriptive cost per extra chance
        hi, lo_ = te[te.drawn >= 5], te[te.drawn <= 2]
        r['posthoc_realised'] = dict(n_hi=int(len(hi)), hit_hi=round(float(hi.y.mean()), 4), base_hi=round(float(hi.p_b.mean()), 4),
                                     n_lo=int(len(lo_)), hit_lo=round(float(lo_.y.mean()), 4), base_lo=round(float(lo_.p_b.mean()), 4))
        out.append(r)
    meta = dict(skater_games=int(len(p)), seasons=[int(p.season.min()), int(p.season.max())],
                dates=int(p.date.nunique()), max_date=int(p.date.max()))
    return out, meta


if __name__ == '__main__':
    t = load_team()
    assert t.date.max() < HOLD
    RES['meta'] = dict(team_games=int(len(t)), games=int(t.gid.nunique()), seasons=[int(t.season.min()), int(t.season.max())],
                       max_date=int(t.date.max()), with_score=int(t.sf.notna().sum()), with_official_ppo=int(t.ppo.notna().sum()),
                       so_check_mean_score_minus_mp=round(float((t.sf - t.gf_mp).mean()), 4))
    t = asof_team(t)
    A, m2 = test_a(t)
    RES['A_forecast'] = A
    t[['gid', 'date', 'season', 'team', 'opp', 'home', 'lo', 'dr_T', 'tk_O', 'tk_T', 'dr_O', 'xo', 'xk', 'n_T', 'n_O',
       'drawn', 'taken', 'ppo', 'sf', 'sa']].merge(m2, on=['gid', 'team'], how='left').to_parquet(OUT + 'team_asof920.parquet', index=False)
    json.dump(RES, open(OUT + 'res920_A.json', 'w'), indent=1)
    print(json.dumps(RES, indent=1)[:6000])
    B = test_b(t); json.dump(B, open(OUT + 'res920_B.json', 'w'), indent=1)
    for r in B:
        print({k: r[k] for k in ('leg', 'n', 'hit', 'brier_base', 'brier_pen', 'diff', 'se', 'z', 'seasons_improved', 'mean_abs_shift_pp')})
    C, cm = test_c(t); json.dump(dict(meta=cm, legs=C), open(OUT + 'res920_C.json', 'w'), indent=1)
    print(cm)
    for r in C:
        print({k: r[k] for k in ('leg', 'n', 'hit', 'brier_base', 'brier_pen', 'diff', 'se', 'z', 'seasons_improved', 'mean_abs_shift_pp')})
