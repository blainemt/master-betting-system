#!/usr/bin/env python3
"""Model-feature leg-selection grid. Paper only. See PREREG.md (committed before this ran). 120 cells, Holm across all."""
import os, sys, json, math, numpy as np, pandas as pd
from statistics import NormalDist
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(H, '../..'))
sys.path.insert(0, os.path.join(R, 'experiment_batch_2026-12-02')); sys.path.insert(0, os.path.join(R, 'model_continuous'))
from common import load, holm, boot_diff
SEED, B = 20261202, 2000
SAMPLE, ROUND = 'legfeat_klegs_nov6_27', 'legfeat_20261202'
BUCKETS = [('0.10-0.50', .10, .50), ('0.50-0.70', .50, .70), ('0.70-0.85', .70, .85), ('0.85-0.99', .85, .9901)]
K = load()
K = K[K.win != 'barred'].assign(split='main').pipe(lambda d: pd.concat([d, load().query("win=='barred'").assign(split='barred')]))
K['fee'] = 0.07 * K.ask * (1 - K.ask); K['cost'] = K.ask + K.fee; K['rr'] = K.y - K.ask - K.fee
K['seg'] = K.ticker.str.split('-').str[1]; K['pcode'] = K.ticker.str.split('-').str[2]
K['away'] = K.seg.str[7:10]; K['home'] = K.seg.str[10:13]
K['gid'] = K.event_id.astype(str)
# player's team side
K['pl_side'] = [('a' if p.startswith(aw) else 'h' if p.startswith(hm) else None) if lg == 'nba' else None for p, aw, hm, lg in zip(K.pcode, K.away, K.home, K.league)]
chk = K[(K.league == 'nba') & K.is_home.notna() & K.pl_side.notna()]
consistency = float(((chk.pl_side == 'h') == (chk.is_home == 1)).mean())
# ---- features
a = pd.read_parquet(os.path.join(R, 'alt_factors_2026-11-30/amendment_1_games.parquet')); a['gid'] = a.gid.astype(str)
g = pd.read_parquet(os.path.join(R, 'alt_factors_2026-11-30/games_scored.parquet')); g['gid'] = g.gid.astype(str)
K = K.merge(a[['gid', 'pace_sum']], on='gid', how='left').merge(g[['gid', 'h_rating_against', 'a_rating_against']], on='gid', how='left')
K['opp_rating_against'] = np.where(K.pl_side == 'h', K.a_rating_against, np.where(K.pl_side == 'a', K.h_rating_against, np.nan))
nba = K.league == 'nba'
def terc_cuts(df, col, keycols):
    t = df[(df.league == 'nba') & (df.day <= '2026-11-20') & df[col].notna()].drop_duplicates(keycols)[col]
    return [float(np.percentile(t, 100 / 3)), float(np.percentile(t, 200 / 3))], int(len(t))
pc, pn = terc_cuts(K, 'pace_sum', ['gid']); K['k_opp'] = K.gid + '_' + K.pl_side.fillna('x')
oc, on = terc_cuts(K, 'opp_rating_against', ['k_opp'])
def terc(x, cuts): return np.where(x.isna(), None, np.where(x <= cuts[0], 'T1', np.where(x <= cuts[1], 'T2', 'T3')))
K['PACE'] = terc(K.pace_sum, pc); K['OPPDEF'] = terc(K.opp_rating_against, oc)
K['MINS'] = np.where(K.proj_min.isna(), None, np.where(K.proj_min < 25, '<25', np.where(K.proj_min < 31, '25-31', '>=31')))
K['HOME'] = np.where(K.is_home.isna(), None, np.where(K.is_home == 1, 'home', 'away'))
K['BLOW'] = np.where(K.blowout_high.isna(), None, np.where(K.blowout_high.astype(str) == 'True', 'True', 'False'))
FEATS = [('PACE', 'nba', ['T1', 'T2', 'T3']), ('OPPDEF', 'nba', ['T1', 'T2', 'T3']), ('MINS', 'nba', ['<25', '25-31', '>=31']), ('HOME', 'nba', ['home', 'away']), ('HOME', 'nhl', ['home', 'away']), ('BLOW', 'nba', ['True', 'False'])]
for i, f in enumerate(['T1', 'T2', 'T3']): pass
main = K[K.split == 'main']; dates = sorted(main.day.unique()); half = math.ceil(len(dates) / 2); EARLY = set(dates[:half]); LATE = set(dates[half:])
Z = NormalDist().inv_cdf
def bootstats(S):
    gg = S.groupby('game').agg(rr=('rr', 'sum'), y=('y', 'sum'), a=('ask', 'sum'), c=('cost', 'sum'), n=('rr', 'size'))
    rng = np.random.default_rng(SEED); idx = rng.integers(0, len(gg), (B, len(gg)))
    n = gg.n.values[idx].sum(1); mr = gg.rr.values[idx].sum(1) / n; ha = (gg.y.values[idx].sum(1) - gg.a.values[idx].sum(1)) / n * 100
    roi = gg.rr.values[idx].sum(1) / gg.c.values[idx].sum(1)
    pc = lambda v: [round(float(q), 4) for q in np.percentile(v, [2.5, 97.5])]
    return dict(se_r=float(mr.std(ddof=1)), ci_r=pc(mr), ci_hit_ask_pp=[round(q, 2) for q in np.percentile(ha, [2.5, 97.5])], ci_roi=pc(roi))
def desc(S):
    if len(S) == 0: return dict(n=0)
    return dict(n=int(len(S)), n_games=int(S.game.nunique()), n_days=int(S.day.nunique()), hit=round(float(S.y.mean()), 4), ask=round(float(S.ask.mean()), 4),
                hit_ask_pp=round(100 * float(S.y.mean() - S.ask.mean()), 2), mean_r=round(float(S.rr.mean()), 4), roi_per_dollar=round(float(S.rr.sum() / S.cost.sum()), 4))
rows = []
for feat, lg, levels in FEATS:
    for lv in levels:
        for side in ('yes', 'no'):
            for bn, lo, hi in BUCKETS:
                base = K[(K.league == lg) & (K.side == side) & (K.ask >= lo) & (K.ask < hi) & K[feat].notna()]
                sel = base[base[feat] == lv]; M = sel[sel.split == 'main']; comp = base[(base[feat] != lv) & (base.split == 'main')]
                cid = f'{feat}:{lg}:{lv}|{side}|{bn}'
                d = desc(M); rec = dict(cell=cid, feature=feat, league=lg, level=lv, side=side, ask_bucket=bn, **d)
                testable = d['n'] >= 30 and d.get('n_games', 0) >= 10
                rec['testable'] = bool(testable); rec['too_short_days'] = bool(d.get('n_days', 0) < 14)
                if testable:
                    bs = bootstats(M); z = d['mean_r'] / bs['se_r'] if bs['se_r'] > 0 else 0.0
                    rec.update(ci95_mean_r=bs['ci_r'], ci95_hit_ask_pp=bs['ci_hit_ask_pp'], ci95_roi=bs['ci_roi'], se_r=round(bs['se_r'], 5), z=round(z, 3), p=float(2 * (1 - NormalDist().cdf(abs(z)))))
                else: rec['p'] = 1.0
                for nm, ds in (('early', EARLY), ('late', LATE)):
                    h = desc(M[M.day.isin(ds)]); rec[f'{nm}_n'] = h['n']; rec[f'{nm}_mean_r'] = h.get('mean_r'); rec[f'{nm}_hit_ask_pp'] = h.get('hit_ask_pp'); rec[f'{nm}_days'] = h.get('n_days', 0)
                bd = desc(sel[sel.split == 'barred']); rec.update({f'barred_{k}': v for k, v in bd.items() if k in ('n', 'hit', 'ask', 'hit_ask_pp', 'mean_r')})
                if testable and len(comp) >= 30:
                    dd = boot_diff(M, comp, col='rr', B=B, seed=SEED)
                    rec.update(comp_n=int(len(comp)), comp_mean_r=round(float(comp.rr.mean()), 4), diff_vs_comp=round(dd['est'], 4), diff_ci=[round(dd['lo'], 4), round(dd['hi'], 4)])
                rows.append(rec)
R_ = pd.DataFrame(rows); R_['holm_p'] = holm(R_.p.tolist())
def sgn(x): return None if x is None or (isinstance(x, float) and math.isnan(x)) else (1 if x > 0 else -1 if x < 0 else 0)
def interesting(r):
    if not r.testable or r.holm_p >= .05 or r.early_n < 30 or r.late_n < 30: return False
    s = sgn(r.mean_r); return s != 0 and sgn(r.early_mean_r) == s and sgn(r.late_mean_r) == s
R_['interesting'] = R_.apply(interesting, axis=1)
R_['direction'] = np.where(R_.interesting, np.where(R_.mean_r > 0, 'BEATS PRICE', 'PRICED AGAINST'), '')
R_.to_csv(os.path.join(H, 'results.csv'), index=False)
meta = dict(n_cells=int(len(R_)), n_testable=int(R_.testable.sum()), n_interesting=int(R_.interesting.sum()), min_holm_p=float(R_.holm_p.min()), min_raw_p=float(R_.p.min()),
            n_raw_p_lt_05=int((R_.p < .05).sum()), expected_false_pos_at_05=round(0.05 * int(R_.testable.sum()), 1), pace_cuts=pc, pace_cut_games=pn, oppdef_cuts=oc, oppdef_cut_units=on, early_dates=sorted(EARLY), late_dates=sorted(LATE),
            player_side_consistency_with_is_home=consistency, universe_rows=int(len(K)), main_rows=int(len(main)), barred_rows=int((K.split == 'barred').sum()), seed=SEED, B=B,
            coverage={f: {lg: round(float(K[(K.league == lg) & (K.split == 'main')][f].notna().mean()), 3) for lg in ('nba', 'nhl')} for f in ('PACE', 'OPPDEF', 'MINS', 'HOME', 'BLOW')})
json.dump(meta, open(os.path.join(H, 'results_meta.json'), 'w'), indent=1)
print(json.dumps(meta, indent=1))
if '--ledger' in sys.argv:
    from look_ledger import register_look
    for _, r in R_.iterrows():
        if r.testable and r.ci95_mean_r[0] < r.mean_r < r.ci95_mean_r[1]:
            register_look(SAMPLE, ROUND, r.cell, 100 * r.mean_r, [100 * r.ci95_mean_r[0], 100 * r.ci95_mean_r[1]], int(r.n))
        else: register_look(SAMPLE, ROUND, r.cell, None, None, int(r.n))
    print('ledger registered', len(R_))
