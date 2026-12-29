"""NS1 analysis, run only after PREREG.md (+ Addendum A) commits. python3 -m models.nba_situ.analyze"""
import json, math, sys
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.special import expit, logit
from scipy import stats as st
from odds_hist.edge_search import fit_residual
from edge_lab.stats import clustered, bh
from .panel import build, nb_over, STAT

ROOT = Path(__file__).resolve().parents[2]
RES = ROOT/'research/nba_factors'
OUT = ROOT/'data/nba_factors'
SK = {'player_points': 'pts', 'player_rebounds': 'reb', 'player_assists': 'ast', 'player_threes': 'tpm'}


def profit(actual, line, side, dec):
    if actual == line: return 0.
    return dec - 1 if (actual > line) == (side == 'over') else -1.


def bets_from(d, side):
    """d: rows; side: array/str of 'over'/'under'."""
    side = np.broadcast_to(np.asarray(side), (len(d),))
    out = []
    for r, s in zip(d.itertuples(), side):
        dec = r.over_med if s == 'over' else r.under_med; best = r.over_best if s == 'over' else r.under_best
        imp = r.market_p if s == 'over' else 1 - r.market_p
        push = r.actual == r.line
        hit = None if push else int((r.actual > r.line) == (s == 'over'))
        out.append(dict(event_id=r.event_id, season=r.season, median=profit(r.actual, r.line, s, dec), best=profit(r.actual, r.line, s, best),
                        push=push, hit=hit, implied=imp, side=s))
    return out


def summarize(bets):
    if not bets: return dict(n=0, games=0, p=1., median_roi=None, median_ci=[None, None], effect=None, roi_2025=None, n_2025=0)
    ev = [b['event_id'] for b in bets]; s = clustered([b['median'] for b in bets], ev)
    games = len(set(ev)); p = s['p'] if games >= 30 else 1.
    nz = [b for b in bets if not b['push']]
    b25 = [b for b in bets if b['season'] >= 2025]
    s25 = clustered([b['median'] for b in b25], [b['event_id'] for b in b25], reps=2000) if b25 else dict(roi=None, ci=[None, None])
    return dict(n=len(bets), games=games, pushes=len(bets)-len(nz), hit=float(np.mean([b['hit'] for b in nz])) if nz else None,
                implied=float(np.mean([b['implied'] for b in nz])) if nz else None,
                effect=float(np.mean([b['hit']-b['implied'] for b in nz])) if nz else None,
                median_roi=s['roi'], median_ci=s['ci'], best_roi=float(np.mean([b['best'] for b in bets])), p=p,
                n_2025=len(b25), roi_2025=s25['roi'], ci_2025=s25['ci'],
                by_season={int(k): float(np.mean([b['median'] for b in bets if b['season'] == k])) for k in sorted({b['season'] for b in bets})})


# ------------------------------------------------------------------ rule tests
def rules(c):
    und = (c.t_net_rtg - c.ot_net_rtg) <= -5
    prev_tz = c.prev_city.map(lambda x: {'Inglewood': -8, 'Los Angeles': -8, 'Sacramento': -8, 'San Francisco': -8, 'Portland': -8, 'Las Vegas': -8,
                                         'Denver': -7, 'Salt Lake City': -7, 'Phoenix': -7}.get(x, 0))
    m = c.min_ewm10
    R = {
        'S01': ('player_points', 'under', (c.four_in_six == 1) & (c.min_last7 >= 100) & (m >= 30)),
        'S02': ('player_points', 'under', (c.altitude_second_night == 1) & (m >= 24)),
        'S03': ('player_points', 'under', (c.trip_game_no >= 4) & (m >= 24)),
        'S04': ('player_points', 'under', (c.day_after_ot == 1) & (m >= 28)),
        'S05': ('player_points', 'over', (c.opp_b2b == 1) & (c.rest_days >= 1) & (m >= 24)),
        'S06': ('player_points', 'under', (c.first_back == 1) & (m >= 20)),
        'S07': ('player_rebounds', 'over', c.posg.isin(['F', 'C']) & (c.height_delta_pos >= 2.0)),
        'S08': ('player_rebounds', 'under', c.posg.isin(['F', 'C']) & (c.height_delta_pos <= -2.0)),
        'S09': ('player_points', 'under', (c.arch == 'big') & (c.ot_blk_rate >= .0643)),
        'S10': ('player_threes', 'over', (c.arch == 'shooter') & (c.ot_opp3pa_rate >= 36.63)),
        'S11': ('player_points', 'under', (c.blowout_sens <= -8) & ((c.t_net_rtg - c.ot_net_rtg).abs() >= 8) & (((c.t_garbage_game + c.ot_garbage_game)/2) >= .2745)),
        'S12': ('player_points', 'over', und & (c.t_comeback >= .2882) & (m >= 28)),
        'S13': ('player_points', 'under', und & (c.t_pull_when_trailing >= 20.16) & (m >= 28)),
        'S14': ('player_points', 'over', (c.vacated_min >= 20) & (c.t_bench_pm48 <= -4.13) & (m >= 28)),
        'S15': ('player_threes', 'under', (c.three_luck >= .08) & c.three_vol_ratio.between(.85, 1.15)),
        'S16': ('player_threes', 'over', (c.three_luck <= -.08) & c.three_vol_ratio.between(.85, 1.15)),
        'S17': ('player_points', 'over', (c.national == 1) & (m >= 32)),
        'S18': ('player_points', 'over', (c.revenge == 1) & (m >= 20)),
        'S19': ('player_rebounds', 'under', (c.p_pf36 >= 4.0) & (c.ot_fta_drawn >= 23.42)),
        'S20': ('player_points', 'under', (c.home_after_trip_len >= 4) & (m >= 24)),
        'S21': ('player_points', 'under', (c.early_tip == 1) & (c.home == 0) & (prev_tz <= -7) & (m >= 24)),
        'S22': ('player_assists', 'over', (c.arch == 'creator') & (c.ot_opp_ast_per_fgm >= .6499)),
        'S24': ('player_points', 'under', (c.b2b == 1) & (c.split_b2b_pts <= -.08)),
        'X1': ('player_points', 'over', (c.p_fta_rate >= .35) & (c.crew_z >= 1)),
        'X2': ('player_points', 'under', (c.p_fta_rate >= .35) & (c.crew_z <= -1)),
        'X3': ('player_rebounds', 'under', (c.p_pf36 >= 4.0) & (c.crew_z >= 1)),
    }
    out = {}
    for k, (mk, side, mask) in R.items():
        d = c[(c.market == mk) & mask.fillna(False)]
        out[k] = dict(market=mk, side=side, bets=bets_from(d, side))
    # S23 two-sided
    d = c[c.market == 'player_points']
    sp = d.split_home_pts; h = d.home == 1
    over = (h & (sp >= .08)) | (~h & (sp <= -.08)); under = (~h & (sp >= .08)) | (h & (sp <= -.08))
    out['S23'] = dict(market='player_points', side='mixed', bets=bets_from(d[over.fillna(False)], 'over') + bets_from(d[under.fillna(False)], 'under'))
    return out


# ------------------------------------------------------------------ combined model
BASE = ['rest_days', 'b2b', 'three_in_four', 'four_in_six', 'games_last7', 'travel_miles', 'tz_shift', 'altitude_visitor', 'altitude_second_night', 'day_after_ot',
        'trip_game_no', 'home_after_trip_len', 'home', 'early_tip', 'national', 'opp_rest_days', 'opp_b2b', 'rest_adv', 'min_last7', 'prev_min', 'first_back',
        'missed_before', 'blowout_sens', 'revenge', 'age', 'height_delta_pos', 'team_height_delta', 'ot_pace', 'ot_def_rtg', 'ot_opp3pa_rate', 'ot_blk_rate',
        'ot_dreb_pct', 'ot_opp_ast_per_fgm', 'ot_tov_forced', 'ot_fta_allowed', 't_bench_share', 't_bench_pm48', 't_rot10', 't_top8share', 't_comeback',
        't_blown_lead', 't_pull_when_trailing', 't_pull_when_leading', 'garbage_mean', 'net_gap', 'net_gap_abs', 'three_luck', 'three_vol_ratio', 'p_pf36',
        'split_home_signed', 'split_b2b_x', 'line', 'log_line', 'vacated_min', 'opp_vacated_min', 'starter_now',
        'crew_z', 'crew_x_fta', 'arena_ast_index', 'reb_channel_ratio', 'dvp_posg', 'dvp_arch']
CAPS = {'rest_days': 3, 'opp_rest_days': 3, 'trip_game_no': 6, 'home_after_trip_len': 6, 'missed_before': 10}


def design(d, mk, med=None):
    s = SK[mk]
    x = pd.DataFrame(index=d.index)
    for f in BASE:
        if f == 'garbage_mean': v = (d.t_garbage_game + d.ot_garbage_game)/2
        elif f == 'net_gap': v = d.t_net_rtg - d.ot_net_rtg
        elif f == 'net_gap_abs': v = (d.t_net_rtg - d.ot_net_rtg).abs()
        elif f == 'split_home_signed': v = d[f'split_home_{s}']*(2*d.home - 1)
        elif f == 'split_b2b_x': v = d[f'split_b2b_{s}']*d.b2b
        elif f == 'log_line': v = np.log(d.line.clip(lower=.5))
        elif f == 'dvp_posg': v = d[f'dvp_posg_{s}']
        elif f == 'dvp_arch': v = d[f'dvp_arch_{s}']
        else: v = d[f]
        v = pd.to_numeric(v, errors='coerce').astype(float)
        if f in CAPS: v = v.clip(upper=CAPS[f])
        x[f] = v
    miss = x.isna()
    if med is None: med = x.median()
    x = x.fillna(med).fillna(0)
    for f in ('height_delta_pos', 'three_luck', 'crew_z', 'age'):
        x[f + '_na'] = miss[f].astype(float)
    return x, med


def zv4(d):
    return np.clip(logit(d.p_v4.clip(1e-4, 1-1e-4)) - logit(d.market_p.clip(1e-4, 1-1e-4)), -3, 3).fillna(0)


def combined(c):
    import xgboost as xgb
    preds = []; imp = {}
    for mk in STAT:
        d = c[(c.market == mk) & c.p_v4.notna()].copy()
        d['zv4'] = zv4(d)
        for test in (2024, 2025):
            tr = d[(d.season < test) & (d.actual != d.line)]; te = d[d.season == test].copy()
            if len(tr) < 500 or te.empty: continue
            xtr, med = design(tr, mk); xte, _ = design(te, mk, med)
            xtr['zv4'] = tr.zv4; xte['zv4'] = te.zv4
            te['p_b1'] = fit_residual(tr[['zv4']].values, tr.y.values, tr.market_p.values, te[['zv4']].values, te.market_p.values)
            te['p_r'] = fit_residual(xtr.values, tr.y.values, tr.market_p.values, xte.values, te.market_p.values)
            dtr = xgb.DMatrix(xtr.values, label=tr.y.values, base_margin=logit(tr.market_p.clip(1e-4, 1-1e-4)).values, feature_names=list(xtr.columns))
            dte = xgb.DMatrix(xte.values, base_margin=logit(te.market_p.clip(1e-4, 1-1e-4)).values, feature_names=list(xte.columns))
            bst = xgb.train(dict(objective='binary:logistic', max_depth=3, eta=.03, subsample=.8, colsample_bytree=.8, min_child_weight=50, reg_lambda=10, seed=21021, nthread=2), dtr, 300)
            te['p_g'] = bst.predict(dte, output_margin=False)
            if test == 2025:
                g = bst.get_score(importance_type='gain'); imp[mk] = dict(sorted(g.items(), key=lambda kv: -kv[1])[:15])
            preds.append(te)
    return pd.concat(preds), imp


def ll(y, p):
    p = np.clip(p, 1e-6, 1-1e-6); return -(y*np.log(p) + (1-y)*np.log(1-p))


def paired(df, a, b, reps=2000, seed=7):
    """mean(loss_b - loss_a) i.e. positive favours a; game-clustered bootstrap."""
    z = df[df.actual != df.line]
    diff = ll(z.y, z[b]) - ll(z.y, z[a]); bri = (z.y - z[b])**2 - (z.y - z[a])**2
    g = z.event_id.values; u, ix = np.unique(g, return_inverse=True)
    s1 = np.bincount(ix, diff); s2 = np.bincount(ix, bri); n = np.bincount(ix)
    rng = np.random.default_rng(seed); bs = []
    for _ in range(reps):
        k = rng.integers(0, len(u), len(u)); bs.append(s1[k].sum()/n[k].sum())
    return dict(n=len(z), dll=float(diff.mean()), ci=np.quantile(bs, [.025, .975]).tolist(), dbrier=float(bri.mean()))


def side_rows(df, col):
    over = df[col] >= df.market_p
    p_side = np.where(over, df[col], 1 - df[col]); imp = np.where(over, df.market_p, 1 - df.market_p)
    dec = np.where(over, df.over_med, df.under_med)
    return over, p_side, imp, dec


def model_tests(pr):
    out = {}
    for code, col in (('R', 'p_r'), ('G', 'p_g')):
        for mk in STAT:
            d = pr[pr.market == mk]
            over, ps, imp, dec = side_rows(d, col)
            sel = (np.abs(d[col] - d.market_p) >= .03) & (ps*dec - 1 > 0)
            dd = d[sel]; sides = np.where(over[sel], 'over', 'under')
            out[f'M-{code}-{mk.split("_")[1]}'] = dict(market=mk, side='model', bets=bets_from(dd, sides))
        bets = []
        for season in (2024, 2025):
            d = pr[pr.season == season]
            over, ps, imp, dec = side_rows(d, col); gap = ps - imp
            cut = np.quantile(gap, .9); sel = gap >= cut
            bets += bets_from(d[sel], np.where(over[sel], 'over', 'under'))
        out[f'TOP-{code}'] = dict(market='all', side='model', bets=bets)
    return out


# ------------------------------------------------------------------ alt strikes
def anchored_mu(alpha, line, p0):
    lo = np.full(len(p0), 1e-3); hi = np.full(len(p0), 120.)
    for _ in range(60):
        mid = (lo + hi)/2; p = nb_over(mid, alpha, line)
        lo = np.where(p < p0, mid, lo); hi = np.where(p < p0, hi, mid)
    return (lo + hi)/2


def alt_test():
    rows = []
    for mk, stat in STAT.items():
        s = pd.read_pickle(ROOT/f'data/projection_cache/nba_{stat}_scored.pkl')
        s = s[s.mu.notna()].copy(); s['market'] = mk
        rows.append(s[['event_id', 'market', 'gid', 'pid', 'line', 'actual', 'y', 'market_p', 'over_decimal', 'under_decimal', 'modal', 'mu', 'alpha', 'date', 'books']])
    s = pd.concat(rows); s['season'] = s.date.map(lambda x: int(x[:4]) - int(int(x[5:7]) < 7))
    modal = s[s.modal].drop_duplicates(['event_id', 'market', 'pid'])
    alt = s[~s.modal].merge(modal[['event_id', 'market', 'pid', 'line', 'market_p']].rename(columns={'line': 'mline', 'market_p': 'mp'}), on=['event_id', 'market', 'pid'])
    alt = alt[(alt.line - alt.mline).abs() >= 1]
    mus = anchored_mu(alt.alpha.values, alt.mline.values, alt.mp.clip(.02, .98).values)
    alt['p_alt'] = nb_over(mus, alt.alpha.values, alt.line.values)
    over = alt.p_alt >= alt.market_p
    ps = np.where(over, alt.p_alt, 1 - alt.p_alt); imp = np.where(over, alt.market_p, 1 - alt.market_p); dec = np.where(over, alt.over_decimal, alt.under_decimal)
    sel = (ps - imp >= .05) & (ps*dec - 1 > 0)
    d = alt[sel].rename(columns={'over_decimal': 'over_med', 'under_decimal': 'under_med'}).copy()
    d['over_best'] = d.over_med; d['under_best'] = d.under_med
    desc = dict(n_alt_contracts=int(len(alt)), mean_abs_gap=float(np.mean(np.abs(alt.p_alt - alt.market_p))),
                calib=[dict(bin=f'{lo:.1f}', n=int(((alt.p_alt >= lo) & (alt.p_alt < lo+.1)).sum()),
                            model=float(alt.p_alt[(alt.p_alt >= lo) & (alt.p_alt < lo+.1)].mean()) if ((alt.p_alt >= lo) & (alt.p_alt < lo+.1)).any() else None,
                            market=float(alt.market_p[(alt.p_alt >= lo) & (alt.p_alt < lo+.1)].mean()) if ((alt.p_alt >= lo) & (alt.p_alt < lo+.1)).any() else None,
                            hit=float(alt.y[(alt.p_alt >= lo) & (alt.p_alt < lo+.1) & (alt.actual != alt.line)].mean()) if ((alt.p_alt >= lo) & (alt.p_alt < lo+.1)).any() else None)
                       for lo in np.arange(0, 1, .1)])
    return dict(market='alt', side='model', bets=bets_from(d, np.where(over[sel], 'over', 'under'))), desc, s


# ------------------------------------------------------------------ descriptive
def cluster_mean_ci(v, g, reps=2000, seed=3):
    v = np.asarray(v, float); u, ix = np.unique(g, return_inverse=True)
    if len(u) < 2: return [None, None]
    s = np.bincount(ix, v); n = np.bincount(ix); rng = np.random.default_rng(seed); bs = []
    for _ in range(reps):
        k = rng.integers(0, len(u), len(u)); bs.append(s[k].sum()/n[k].sum())
    return np.quantile(bs, [.025, .975]).tolist()


def gap_buckets(pr):
    out = {}
    pr = pr.copy(); pr['p_v4raw'] = pr.p_v4
    for name, col in (('v4_raw', 'p_v4raw'), ('B1_v4_calibrated', 'p_b1'), ('R_ridge', 'p_r'), ('G_xgb', 'p_g')):
        over, ps, imp, dec = side_rows(pr, col); gap = ps - imp
        y_side = np.where(over, pr.y, 1 - pr.y); push = (pr.actual == pr.line).values
        prof = np.where(push, 0, np.where(y_side == 1, dec - 1, -1))
        rows = []
        for lo, hi in ((0, .05), (.05, .10), (.10, .20), (.20, 1.01)):
            m = (gap >= lo) & (gap < hi); mn = m & ~push
            for season in ('all', 2025):
                mm = mn & ((pr.season == season).values if season != 'all' else True)
                if mm.sum() == 0: rows.append(dict(bucket=f'{int(lo*100)}-{int(hi*100) if hi < 1 else "+"}', season=season, n=0)); continue
                rows.append(dict(bucket=f'{int(lo*100)}-{int(hi*100) if hi < 1 else "+"}', season=season, n=int(mm.sum()), model_p=float(ps[mm].mean()), implied=float(imp[mm].mean()),
                                 hit=float(y_side[mm].mean()), hit_ci=cluster_mean_ci(y_side[mm], pr.event_id.values[mm]),
                                 roi=float(prof[mm].mean()), roi_ci=cluster_mean_ci(prof[mm], pr.event_id.values[mm])))
        out[name] = rows
    return out


def high_prob(pr):
    out = {}
    for name, col in (('B1', 'p_b1'), ('R', 'p_r'), ('G', 'p_g'), ('v4_raw', 'p_v4'), ('market', 'market_p')):
        over, ps, imp, dec = side_rows(pr, col) if name != 'market' else (pr.market_p >= .5, np.maximum(pr.market_p, 1 - pr.market_p), np.maximum(pr.market_p, 1 - pr.market_p), None)
        y_side = np.where(over, pr.y, 1 - pr.y); push = (pr.actual == pr.line).values
        rows = []
        for t in (.55, .60, .65, .70, .80):
            m = (ps >= t) & ~push
            rows.append(dict(threshold=t, n=int(m.sum()), model_p=float(ps[m].mean()) if m.any() else None, implied=float(imp[m].mean()) if m.any() else None,
                             hit=float(y_side[m].mean()) if m.any() else None, hit_ci=cluster_mean_ci(y_side[m], pr.event_id.values[m]) if m.sum() > 1 else [None, None]))
        out[name] = rows
    return out


def pseudo_ladder(s):
    """Box-outcome ladder on modal player-games, test seasons. Raw v4 NB vs market-anchored NB."""
    m = s[s.modal & s.season.isin([2024, 2025])].drop_duplicates(['event_id', 'market', 'pid']).copy()
    m['mu_anchor'] = anchored_mu(m.alpha.values, m.line.values, m.market_p.clip(.02, .98).values)
    out = {}
    for name, mucol in (('v4_raw', 'mu'), ('market_anchored', 'mu_anchor')):
        recs = []
        for mk in STAT:
            z = m[m.market == mk]
            for k in range(1, 61):
                p = nb_over(z[mucol].values, z.alpha.values, np.full(len(z), k - .5))      # P(X >= k)
                keep = (p >= .70) & (p <= .95)
                if keep.any():
                    recs.append(pd.DataFrame(dict(market=mk, p=p[keep], hit=(z.actual.values[keep] >= k).astype(float), g=z.event_id.values[keep], k=k)))
        r = pd.concat(recs)
        rows = []
        for lo in np.arange(.70, .95, .05):
            q = r[(r.p >= lo) & (r.p < lo + .05)]
            rows.append(dict(bin=f'{lo:.2f}-{lo+.05:.2f}', n=int(len(q)), model_p=float(q.p.mean()), hit=float(q.hit.mean()), hit_ci=cluster_mean_ci(q.hit.values, q.g.values)))
        bym = {mk: dict(n=int((r.market == mk).sum()), model_p=float(r[r.market == mk].p.mean()), hit=float(r[r.market == mk].hit.mean())) for mk in STAT}
        out[name] = dict(bins=rows, by_market=bym)
    return out


def main():
    c = build()
    c.to_pickle(OUT/'panel_ns1.pkl')
    tests = {}
    tests.update(rules(c))
    pr, imp = combined(c)
    pr.to_pickle(OUT/'predictions_ns1.pkl')
    tests.update(model_tests(pr))
    alt, altdesc, scored = alt_test()
    tests['ALT1'] = alt
    order = [k for k in tests]
    summ = {k: dict(market=tests[k]['market'], side=tests[k]['side'], **summarize(tests[k]['bets'])) for k in order}
    qs = bh([summ[k]['p'] for k in order])
    for k, q in zip(order, qs):
        s = summ[k]; s['q'] = q
        s['survivor'] = bool(q <= .10 and s['n'] >= 300 and s['games'] >= 30 and s['n_2025'] >= 1 and (s['roi_2025'] or -1) > 0)
    scores = {}
    for mk in list(STAT) + ['all']:
        for season in (2024, 2025):
            d = pr[(pr.season == season) & ((pr.market == mk) if mk != 'all' else True)]
            scores[f'{mk}:{season}'] = {f'{a}_vs_{b}': paired(d, a, b) for a, b in (('p_b1', 'market_p'), ('p_r', 'market_p'), ('p_g', 'market_p'), ('p_r', 'p_b1'), ('p_g', 'p_b1'))}
    res = dict(n_tests=len(order), tests=summ, scores=scores, gap_buckets=gap_buckets(pr), high_prob=high_prob(pr), pseudo_ladder=pseudo_ladder(scored),
               alt_desc=altdesc, xgb_gain_2025=imp,
               coverage=dict(contracts=int(len(c)), with_v4=int(c.p_v4.notna().sum()), crew=c.groupby('season').crew_z.apply(lambda x: int(x.notna().sum())).to_dict(),
                             height=c.groupby('season').height_delta_pos.apply(lambda x: int(x.notna().sum())).to_dict(),
                             pbp_2025=int(c[c.season == 2025].t_garbage_game.notna().sum())))
    (RES/'results.json').write_text(json.dumps(res, indent=1, default=lambda o: o if not isinstance(o, (np.integer, np.floating)) else o.item()))
    print(json.dumps({k: {kk: summ[k][kk] for kk in ('n', 'games', 'effect', 'median_roi', 'median_ci', 'roi_2025', 'p', 'q', 'survivor')} for k in order}, indent=0, default=float))


if __name__ == '__main__':
    main()
