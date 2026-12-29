"""Exp 194 Part A (IDEA-253). Spec: exp194_SPEC_exploratory.md. Read-only. Fits c on TRAIN (game date 2026-12-03), freezes it, descriptive on BACKWARD (2026-12-02). TEST (>= 2026-12-04) is not touched unless it exists (it does not at claim)."""
import sys, os, json, re, math, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, '/workspace/master-betting')
import numpy as np, pandas as pd
import exp194_lib as L
HERE = L.HERE; OUT = {}
df = L.load_legs(); OUT['complete_dates'] = L.settled_complete_dates()
prim = df[df.sport.isin(['NBA', 'NHL'])]; W = prim[prim.wide]
tr = W[W.gdate == L.TRAIN]; bk = W[W.gdate == L.BACK]; te = W[W.gdate >= L.TEST_MIN]
OUT['n_test_wide_legs_now'] = int(len(te)); OUT['n_test_days_now'] = int(te.gdate.nunique())
# ---- fit / freeze
c = L.fit_c(tr); OUT['fit'] = dict(c_pooled=round(c, 4), c_CI95=L.boot_c(tr), train=L.idea56(tr), c_NBA=round(L.fit_c(tr[tr.sport == 'NBA']), 4), n_NBA=int((tr.sport == 'NBA').sum()), c_NHL=round(L.fit_c(tr[tr.sport == 'NHL']), 4), n_NHL=int((tr.sport == 'NHL').sum()),
                                   c_refit_on_BACK_pooled=round(L.fit_c(bk), 4), c_BACK_NBA=round(L.fit_c(bk[bk.sport == 'NBA']), 4), c_BACK_NHL=round(L.fit_c(bk[bk.sport == 'NHL']), 4), n_BACK=int(len(bk)))
def views(sub):
    return {'ask': L.gap(sub, sub.ask.values), 'mid': L.gap(sub, (sub.ask + sub.bid).values / 2), 'cap(c_frozen)': L.gap(sub, L.p_cap(sub, c)), 'bid': L.gap(sub, sub.bid.values)}
OUT['TRAIN_in_sample'] = {'pooled': views(tr), 'NBA': views(tr[tr.sport == 'NBA']), 'NHL': views(tr[tr.sport == 'NHL'])}
OUT['BACKWARD_Dec2_descriptive_not_a_test_day'] = {'pooled': views(bk), 'NBA': views(bk[bk.sport == 'NBA']), 'NHL': views(bk[bk.sport == 'NHL'])}
OUT['TEST_now'] = {'status': 'NO TEST DAYS (no game dated >= 2026-12-04 in chalk_capture)', 'n_test_days': OUT['n_test_days_now'], 'n_test_wide_legs': OUT['n_test_wide_legs_now']}
json.dump(dict(spec_sha256=open(os.path.join(HERE, 'exp194_SHA256_spec.txt')).read().split()[0], c_pooled=c, c_CI95=OUT['fit']['c_CI95'], fit_rows=int(len(tr)), fit_date=L.TRAIN, fit_n_games=int(tr.game.nunique()), wide_threshold=0.05, tight_threshold=0.02, ask_min=0.90, hours_to_occ_target=5.0,
               rule='p_cap = clip(bid + c*(ask-bid), 0, 1); wide = spread>.05; PASS = held-out pooled NBA+NHL wide legs |mean(y-p_cap)| <= 3pp AND n_legs>=500 AND n_test_days>=3 (game dates >= 2026-12-04, fully settled); one look only',
               bootstrap=dict(B=L.B, seed=L.SEED)), open(os.path.join(HERE, 'exp194_FROZEN_PARAMS.json'), 'w'), indent=1)
# ---- V-253a: drop NHL wide YES
def v253a(sub, label):
    wide = sub[sub.wide & sub.sport.isin(['NBA', 'NHL'])]; drop = wide[(wide.sport == 'NHL') & (wide.side == 'yes')]; rest = wide.drop(drop.index)
    tot = float((wide.y - wide.ask).sum()); dd = float((drop.y - drop.ask).sum())
    return dict(n_wide=int(len(wide)), n_dropped_NHL_wide_YES=int(len(drop)), share_of_wide_shortfall_in_dropped=round(dd / tot, 4) if tot else None, remaining_vs_ask=L.gap(rest, rest.ask.values), remaining_vs_cap=L.gap(rest, L.p_cap(rest, c)), remaining_vs_mid=L.gap(rest, (rest.ask + rest.bid).values / 2),
                dropped_vs_ask=L.gap(drop, drop.ask.values), dropped_hit_mean_bid=[round(float(drop.y.mean()), 4) if len(drop) else None, round(float(drop.bid.mean()), 4) if len(drop) else None])
OUT['V253a'] = {'TRAIN': v253a(prim[prim.gdate == L.TRAIN], 'train'), 'BACKWARD_Dec2': v253a(prim[prim.gdate == L.BACK], 'back'), 'BOTH_days_pooled': v253a(prim[prim.gdate <= L.TRAIN], 'both')}
# ---- V-253b: CBB wide
cb = df[(df.sport == 'CBB') & df.wide]
OUT['V253b_CBB_wide'] = {nm: {'ask': L.gap(s, s.ask.values), 'mid': L.gap(s, (s.ask + s.bid).values / 2), 'cap(c_frozen)': L.gap(s, L.p_cap(s, c))} for nm, s in (('Dec3', cb[cb.gdate == L.TRAIN]), ('Dec2', cb[cb.gdate == L.BACK]), ('Dec2+3', cb))}
OUT['V253b_CBB_by_mtype_Dec2_3'] = {mt: L.gap(s, L.p_cap(s, c)) | dict(mean_bid=round(float(s.bid.mean()), 3), mean_ask=round(float(s.ask.mean()), 3)) for mt, s in cb.groupby('mtype')}
# ---- model p + rung distance (PROP, NBA/NHL)
from models.v2 import runtime as R
from models.harness import norm_name
MK = {'KXNBAPTS': 'player_points', 'KXNBAREB': 'player_rebounds', 'KXNBAAST': 'player_assists', 'KXNBA3PT': 'player_threes', 'KXNBAPRA': 'player_points_rebounds_assists', 'KXNHLPTS': 'player_points'}
LG = {'NBA': 'nba', 'NHL': 'nhl'}
pr = prim[(prim.mtype == 'PROP') & (prim.gdate <= L.TRAIN)].copy()
pm = []; dd = []
for r in pr.itertuples():
    p = None; d = None; mk = MK.get(r.series)
    if mk and r.strike is not None and not (isinstance(r.strike, float) and math.isnan(r.strike)):
        name = str(r.title).rsplit(':', 1)[0].strip()
        try:
            res = R.probabilities(LG[r.sport], r.gdate, name, mk, float(r.strike))
            if res and not res.get('rejected') and res.get('over') is not None:
                p = res['over'] if r.side == 'yes' else 1 - res['over']
                pl = R.players(LG[r.sport], r.gdate).get(norm_name(name)); m = pl['markets'][mk]
                if m.get('predictive_sd'): d = abs(float(r.strike) - float(m['mean'])) / float(m['predictive_sd'])
        except Exception as e: p = None
    pm.append(p); dd.append(d)
pr['pmodel'] = pm; pr['dmodel'] = dd
# ladder distance (Kalshi-only), computed over ALL captured prop legs of the day set (any spread)
pr['pl'] = pr.ticker.str.split('-').str[2]; pr['thr'] = pr.ticker.str.split('-').str[-1].astype(float)
def ladd(g):
    u = np.sort(g.thr.unique()); step = np.median(np.diff(u)) if len(u) > 1 else 1.0; med = g.thr.median()
    return pd.Series(np.round(np.abs(g.thr - med) / step), index=g.index)
pr['dlad'] = pr.groupby(['series', 'gdate', 'pl'], group_keys=False).apply(ladd)
OUT['model_p_coverage'] = {sp: dict(prop_legs=int(((pr.sport == sp)).sum()), with_model_p=int(((pr.sport == sp) & pr.pmodel.notna()).sum())) for sp in ('NBA', 'NHL')}
def mview(sub):
    s = sub[sub.pmodel.notna()]
    if len(s) < 30: return dict(n_legs=int(len(s)), note='fewer than 30')
    o = L.gap(s, s.pmodel.values); o.update(mean_ask=round(float(s.ask.mean()), 4), mean_bid=round(float(s.bid.mean()), 4), corr_p_ask=round(float(np.corrcoef(s.pmodel, s.ask)[0, 1]), 3), corr_p_bid=round(float(np.corrcoef(s.pmodel, s.bid)[0, 1]), 3), mean_abs_p_minus_ask=round(float((s.pmodel - s.ask).abs().mean()), 4), mean_abs_p_minus_bid=round(float((s.pmodel - s.bid).abs().mean()), 4),
                                         gap_vs_ask_pp=L.gap(s, s.ask.values).get('gap_pp'))
    o['inherits_dead_ask_rule_met'] = bool(abs(s.pmodel - s.ask).mean() < abs(s.pmodel.mean() - s.y.mean()) and o['corr_p_ask'] > o['corr_p_bid']) if s.wide.all() else None
    return o
OUT['model_p_on_wide'] = {'pooled': mview(pr[pr.wide]), 'NBA': mview(pr[pr.wide & (pr.sport == 'NBA')]), 'NHL': mview(pr[pr.wide & (pr.sport == 'NHL')])}
OUT['model_p_on_tight'] = {'pooled': mview(pr[pr.tight]), 'NBA': mview(pr[pr.tight & (pr.sport == 'NBA')]), 'NHL': mview(pr[pr.tight & (pr.sport == 'NHL')])}
OUT['model_p_on_wide_vs_cap_same_legs'] = (lambda s: dict(n=int(len(s)), model=L.gap(s, s.pmodel.values), cap=L.gap(s, L.p_cap(s, c)), mid=L.gap(s, (s.ask + s.bid).values / 2)) if len(s) >= 30 else dict(n=int(len(s))))(pr[pr.wide & pr.pmodel.notna()])
# ---- wide-minus-tight within rung bins
def contrast(sub, col, bins, labels):
    s = sub[(sub.wide | sub.tight) & sub[col].notna()].copy(); s['bin'] = pd.cut(s[col], bins, labels=labels, right=False); s['d'] = s.y - s.ask; out = {}
    G = s.groupby(['game', 'bin', 'wide'], observed=True)['d'].agg(['sum', 'count']).reset_index()
    def calc(Gx):
        res = {}; num = 0.0; wsum = 0.0
        for b in labels:
            a = Gx[(Gx.bin == b) & (Gx.wide)]; t = Gx[(Gx.bin == b) & (~Gx.wide)]
            if a['count'].sum() == 0 or t['count'].sum() == 0: continue
            dlt = a['sum'].sum() / a['count'].sum() - t['sum'].sum() / t['count'].sum(); res[b] = (dlt, a['count'].sum(), t['count'].sum()); num += dlt * a['count'].sum(); wsum += a['count'].sum()
        return res, (num / wsum if wsum else None)
    res, avg = calc(G); games = G.game.unique(); rng = np.random.default_rng(L.SEED); idx = {g: G[G.game == g] for g in games}; bs = {b: [] for b in labels}; bavg = []
    for _ in range(500):
        ch = rng.choice(games, size=len(games)); Gx = pd.concat([idx[g] for g in ch]); rb, ab = calc(Gx); bavg.append(ab)
        for b in rb: bs[b].append(rb[b][0])
    ci = lambda v: [round(float(np.percentile(v, 2.5)) * 100, 2), round(float(np.percentile(v, 97.5)) * 100, 2)] if len(v) > 20 else None
    return dict(bins={b: dict(diff_wide_minus_tight_pp=round(res[b][0] * 100, 2), CI95=ci(bs[b]), n_wide=int(res[b][1]), n_tight=int(res[b][2])) for b in res}, weighted_avg_diff_pp=round(avg * 100, 2) if avg is not None else None, weighted_avg_CI95=ci([x for x in bavg if x is not None]), n_games=int(len(games)), date_min=sorted(s.gdate.unique())[0], date_max=sorted(s.gdate.unique())[-1], n_days=int(s.gdate.nunique()), flag='TOO SHORT (n_days<14)')
OUT['rung_view_A_model_distance'] = {'pooled': contrast(pr, 'dmodel', [0, .5, 1, 1.5, 99], ['<.5', '.5-1', '1-1.5', '>=1.5']), 'coverage_wide_with_d': int((pr.wide & pr.dmodel.notna()).sum()), 'coverage_tight_with_d': int((pr.tight & pr.dmodel.notna()).sum())}
OUT['rung_view_B_ladder_steps'] = {sp: contrast(pr[pr.sport == sp], 'dlad', [0, 1, 2, 999], ['0', '1', '2+']) for sp in ('NBA', 'NHL')}
OUT['rung_view_B_ladder_steps']['pooled'] = contrast(pr, 'dlad', [0, 1, 2, 999], ['0', '1', '2+'])
json.dump(OUT, open(os.path.join(HERE, 'exp194_partA_results.json'), 'w'), indent=1, default=str)
for k, v in OUT.items(): print('=====', k); print(json.dumps(v, default=str)[:3500])
