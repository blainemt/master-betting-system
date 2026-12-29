"""Exp 195 analysis (spec exp195_SPEC_exploratory.md): IDEA-255, V-255a, IDEA-256, IDEA-257 baseline, V-250d. Read-only."""
import sys, os, json, glob, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
import exp195_lib as L
HERE = L.HERE; OUT = {}; ROOT = '/workspace/master-betting'
comp = L.settled_complete_dates(); OUT['capture_dates'] = comp
snaps = L.read_snaps(); df = L.load_legs(0.90, snaps=snaps)
# ---------------- IDEA-255 / V-255a
nb = df[(df.sport == 'NBA') & (df.mtype == 'PROP')].copy(); res = [L.p_model(r, True) for r in nb.itertuples()]; res_last = [L.p_model(r, False) for r in nb.itertuples()]
nb['p'] = [x[0] for x in res]; nb['why'] = [x[1] for x in res]; nb['p_last'] = [x[0] for x in res_last]
OUT['p_model_status_all_nba_prop_legs'] = dict(collections.Counter(nb.why)); OUT['p_model_status_wide'] = dict(collections.Counter(nb[nb.wide].why)); OUT['p_model_status_tight'] = dict(collections.Counter(nb[nb.tight].why))
def view(s, pcol='p'):
    if len(s) < 5: return dict(n_legs=int(len(s)))
    o = L.gap(s, s[pcol].values); o['gap_vs_ask_pp'] = L.gap(s, s.ask.values).get('gap_pp'); o['mean_ask'] = round(float(s.ask.mean()), 4); o['mean_bid'] = round(float(s.bid.mean()), 4); return o
for nm, m in (('wide', nb.wide), ('tight', nb.tight)):
    sel = nb[m & (nb.p >= 0.80)]; k = 'IDEA255_wide' if nm == 'wide' else 'V255a_tight'
    OUT[k] = dict(pooled_Dec2_3=view(sel), by_date={d: view(g) for d, g in sel.groupby('gdate')}, n_games=int(sel.game.nunique()))
    allp = nb[m & nb.p.notna()]; OUT[k]['all_p_levels_strict_issuance'] = view(allp)
    lk = nb[m & (nb.p_last >= 0.80)]; both = nb[m & ((nb.p >= .8) | (nb.p_last >= .8))]
    OUT[k]['leak_effect_last_issuance_p>=.80'] = dict(view=view(lk, 'p_last'), n_strict_sel=int(len(sel)), n_last_sel=int(len(lk)), n_in_last_not_strict=int(((nb.p_last >= .8) & ~(nb.p >= .8) & m).sum()), n_in_strict_not_last=int(((nb.p >= .8) & ~(nb.p_last >= .8) & m).sum()), strict_no_pre_snapshot_issuance_but_last_p_ge_80=int(((nb.why == 'no_issuance_before_snapshot') & (nb.p_last >= .8) & m).sum()))
    bins = {}
    for lo, hi in ((0.80, 0.90), (0.90, 1.01)): s2 = sel[(sel.p >= lo) & (sel.p < hi)]; bins[f'{lo}-{min(hi,1)}'] = view(s2)
    OUT[k]['by_p_band'] = bins
# ---------------- IDEA-256
pre = [r for r in snaps if r['sport'] in ('NBA', 'NHL', 'CBB')]
S = L.load_settled()
tab = collections.defaultdict(dict)
for r in pre: tab[(r['ticker'], r['side'])][int(r['hours_to_occ'])] = r
def share(bkt, sport=None, ask_min=.88):
    rows = [(k, v[bkt]) for k, v in tab.items() if bkt in v and (sport is None or v[bkt]['sport'] == sport) and v[bkt]['ask'] >= ask_min]; return rows
def cross(b0, b1, sport=None):
    g = collections.defaultdict(lambda: [0, 0, 0, 0]); 
    for b, ix in ((b0, 0), (b1, 2)):
        for k, r in share(b, sport): gm = r['sport'] + ':' + r['event'].split('-')[1]; g[gm][ix + 1] += 1; g[gm][ix] += int(r['spread'] <= 0.02)
    A = np.array(list(g.values()), float); n0, n1 = A[:, 1].sum(), A[:, 3].sum()
    if n0 == 0 or n1 == 0: return dict(n0=int(n0), n1=int(n1))
    pt = A[:, 2].sum() / n1 - A[:, 0].sum() / n0; rng = np.random.default_rng(L.SEED); ix = rng.integers(0, len(A), size=(L.B, len(A))); s = A[ix]; ok = (s[:, :, 1].sum(1) > 0) & (s[:, :, 3].sum(1) > 0)
    d = s[:, :, 2].sum(1)[ok] / s[:, :, 3].sum(1)[ok] - s[:, :, 0].sum(1)[ok] / s[:, :, 1].sum(1)[ok]
    return dict(n_legs_early=int(n0), n_legs_late=int(n1), n_games=len(g), share_tight_early=round(float(A[:, 0].sum() / n0), 4), share_tight_late=round(float(A[:, 2].sum() / n1), 4), rise_pp=round(pt * 100, 2), CI95=[round(float(np.percentile(d, 2.5)) * 100, 2), round(float(np.percentile(d, 97.5)) * 100, 2)], bar_met=bool(pt * 100 >= 10 and n0 >= 300 and n1 >= 300))
OUT['IDEA256_cross_sectional'] = {f'bucket5_vs_bucket{b1}{"(PREGAME)" if b1 == 3 else "(IN-GAME, secondary)"}': {sp or 'ALL': cross(5, b1, sp) for sp in (None, 'NBA', 'NHL', 'CBB')} for b1 in (3, 1)}
def paired(b0, b1):
    rows = []
    for k, v in tab.items():
        if b0 in v and v[b0]['ask'] >= .88:
            r0 = v[b0]; r1 = v.get(b1)
            rows.append(dict(ticker=k[0], side=k[1], sport=r0['sport'], mtype=r0['mtype'], game=r0['sport'] + ':' + r0['event'].split('-')[1], gdate=gdate_(r0), w0=r0['spread'] > .05, t0=r0['spread'] <= .02, present1=bool(r1 and r1['ask'] >= .88), w1=bool(r1 and r1['spread'] > .05), t1=bool(r1 and r1['spread'] <= .02), a1=(r1['ask'] if r1 else None), b1=(r1['bid'] if r1 else None), settled=k[0] in S, y=(L.yval(S[k[0]], k[1]) if k[0] in S else None)))
    return pd.DataFrame(rows)
gdate_ = lambda r: L.gdate(r['event'])
for b1, lab in ((3, 'bucket5_to_bucket3_PREGAME'), (1, 'bucket5_to_bucket1_INGAME_secondary')):
    P = paired(5, b1); o = dict(n_legs_at_bucket5=int(len(P)), n_present_late=int(P.present1.sum()), attrition_share=round(float(1 - P.present1.mean()), 4))
    Q = P[P.present1]; o['transitions'] = dict(wide_to_tight=int((Q.w0 & Q.t1).sum()), wide_to_wide=int((Q.w0 & Q.w1).sum()), wide_to_mid=int((Q.w0 & ~Q.w1 & ~Q.t1).sum()), tight_to_tight=int((Q.t0 & Q.t1).sum()), tight_to_wide=int((Q.t0 & Q.w1).sum()), mid_to_other=int((~Q.w0 & ~Q.t0).sum()))
    o['paired_share_tight_early'] = round(float(Q.t0.mean()), 4) if len(Q) else None; o['paired_share_tight_late'] = round(float(Q.t1.mean()), 4) if len(Q) else None; o['paired_rise_pp'] = round(float(Q.t1.mean() - Q.t0.mean()) * 100, 2) if len(Q) else None
    o['wide_at_5_share_tight_late'] = round(float(Q[Q.w0].t1.mean()), 4) if Q.w0.sum() else None
    for nm, m in (('wide_to_tight', Q.w0 & Q.t1), ('wide_to_wide', Q.w0 & Q.w1), ('tight_to_tight', Q.t0 & Q.t1)):
        s = Q[m & Q.settled].copy()
        if len(s) >= 10:
            s['a1'] = s.a1.astype(float); s['gd'] = s.gdate; s = s.assign(ask=s.a1, game=s.game, y=s.y.astype(float)); gp = L.gap(s.assign(sport=s.sport, gdate=s.gdate), s.ask.values); gp['bar_met'] = bool(abs(gp.get('gap_pp', 99)) <= 3 and gp['n_legs'] >= 300); o['hit_minus_late_ask_' + nm] = gp
        else: o['hit_minus_late_ask_' + nm] = dict(n_legs=int(len(s)))
    OUT['IDEA256_paired_' + lab] = o
# ---------------- IDEA-257 baseline
cb = L.load_legs(0.88, snaps=snaps); cb = cb[(cb.sport == 'CBB') & cb.mtype.isin(['SPREAD', 'TOTAL'])]
OUT['IDEA257_baseline_counts_ask88'] = {d: dict(wide=int(((g.gdate == d) & g.wide).sum()), tight=int(((g.gdate == d) & g.tight).sum()), mid=int(((g.gdate == d) & ~g.wide & ~g.tight).sum())) for g in [cb] for d in sorted(cb.gdate.unique())}
cb90 = cb[cb.ask >= .90]; OUT['IDEA257_baseline_counts_ask90_report_rule'] = {d: dict(wide=int(((cb90.gdate == d) & cb90.wide).sum()), tight=int(((cb90.gdate == d) & cb90.tight).sum())) for d in sorted(cb90.gdate.unique())}
w = cb[cb.wide]; t = cb[cb.tight]
def dgap(w, t):
    gw = L.gap(w, w.ask.values); gt = L.gap(t, t.ask.values); allg = pd.concat([w.assign(g=1), t.assign(g=0)]); num = np.where(allg.g == 1, allg.y - allg.ask, 0.0); numt = np.where(allg.g == 0, allg.y - allg.ask, 0.0)
    tb = pd.DataFrame(dict(game=allg.game.values, a=num, b=numt, nw=(allg.g == 1).astype(float).values, nt=(allg.g == 0).astype(float).values)).groupby('game').sum().values
    pt = tb[:, 0].sum() / tb[:, 2].sum() - tb[:, 1].sum() / tb[:, 3].sum(); rng = np.random.default_rng(L.SEED); ix = rng.integers(0, len(tb), size=(L.B, len(tb))); s = tb[ix]; ok = (s[:, :, 2].sum(1) > 0) & (s[:, :, 3].sum(1) > 0)
    d = s[:, :, 0].sum(1)[ok] / s[:, :, 2].sum(1)[ok] - s[:, :, 1].sum(1)[ok] / s[:, :, 3].sum(1)[ok]
    return dict(wide=gw, tight=gt, D_wide_minus_tight_pp=round(pt * 100, 2), D_CI95=[round(float(np.percentile(d, 2.5)) * 100, 2), round(float(np.percentile(d, 97.5)) * 100, 2)])
OUT['IDEA257_descriptive_Dec2_3_ask88'] = dgap(w, t)
OUT['IDEA257_descriptive_by_mtype'] = {mt: dgap(w[w.mtype == mt], t[t.mtype == mt]) for mt in ('SPREAD', 'TOTAL')}
# ---------------- V-250d
os.chdir(ROOT); K = pd.read_parquet('research/mass_search/data/k_legs.parquet'); K = K[K.league.str.upper() == 'NFL'].copy(); K['side'] = K.side.astype(str).str.lower()
R = []
for f in sorted(glob.glob('data/real_bets/*.json')):
    try: d = json.load(open(f))
    except Exception: continue
    for lg in d.get('legs', []) if isinstance(d, dict) else []:
        t_ = lg.get('ticker', '')
        if t_.startswith('KXNFL') and lg.get('model_p') is not None: R.append(dict(ticker=t_, side=str(lg.get('side')).lower(), rp=float(lg['model_p'])))
R = pd.DataFrame(R).groupby(['ticker', 'side'], as_index=False).rp.mean()
Kp = K[K.model_p.notna() & K.y.notna()].groupby(['ticker', 'side'], as_index=False).agg(kp=('model_p', 'first'), y=('y', 'first'), game=('game', 'first'), day=('day', 'first'))
M = R.merge(Kp, on=['ticker', 'side'], how='inner'); M['dd'] = M.rp - M.kp; M['barred'] = M.ticker.str.contains('26NOV29|26NOV28')
def llo(p, y): p = np.clip(p, .001, .999); return -(y * np.log(p) + (1 - y) * np.log(1 - p))
def prm(m):
    if len(m) < 5: return dict(n_legs=int(len(m)))
    o = dict(n_legs=int(len(m)), n_games=int(m.game.nunique()), n_days=int(m.day.astype(str).nunique()), date_min=str(m.day.min())[:10], date_max=str(m.day.max())[:10], hit=round(float(m.y.mean()), 4), flag='TOO SHORT (n_days<14)')
    for nm, c in (('receipt', 'rp'), ('k_legs', 'kp')):
        p = m[c].values; y = m.y.values.astype(float); o[nm] = dict(mean_p=round(float(p.mean()), 4), brier=round(float(((p - y) ** 2).mean()), 4), logloss=round(float(llo(p, y).mean()), 4))
        t_ = m.assign(sport='NFL', gdate=m.day.astype(str).str[:10], y=y); gp = L.gap(t_, p); o[nm]['gap_pp'] = gp.get('gap_pp'); o[nm]['gap_CI95'] = gp.get('CI95')
    y = m.y.values.astype(float)
    for nm, f in (('brier', lambda p: (p - y) ** 2), ('logloss', lambda p: llo(p, y))):
        diff = f(m.rp.values) - f(m.kp.values); pt, lo, hi = L.boot_ratio(m, diff); o['paired_' + nm + '_receipt_minus_kleg'] = dict(mean=round(pt, 4), CI95=[round(lo, 4), round(hi, 4)])
    return o
OUT['V250d'] = dict(all_matched=prm(M), barred_Nov29=prm(M[M.barred]), other=prm(M[~M.barred]))
for nm, m in (('abs_diff_gt_.10', M[M.dd.abs() > .10]), ('abs_diff_le_.10', M[M.dd.abs() <= .10])):
    OUT['V250d'][nm] = prm(m)
    if len(m): OUT['V250d'][nm]['mean_receipt_minus_kleg'] = round(float(m.dd.mean()), 4); OUT['V250d'][nm]['receipt_higher_share'] = round(float((m.dd > 0).mean()), 4)
big = M[M.dd.abs() > .10]; sm = M[M.dd.abs() <= .10]
if len(big) > 2 and len(sm) > 2:
    t2 = pd.concat([big.assign(gg=1), sm.assign(gg=0)]); tb = pd.DataFrame(dict(game=t2.game.values, a=np.where(t2.gg == 1, t2.y, 0.), nb=(t2.gg == 1).astype(float).values, c=np.where(t2.gg == 0, t2.y, 0.), nc=(t2.gg == 0).astype(float).values)).groupby('game').sum().values
    pt = tb[:, 0].sum() / tb[:, 1].sum() - tb[:, 2].sum() / tb[:, 3].sum(); rng = np.random.default_rng(L.SEED); ix = rng.integers(0, len(tb), size=(L.B, len(tb))); s = tb[ix]; ok = (s[:, :, 1].sum(1) > 0) & (s[:, :, 3].sum(1) > 0); d = s[:, :, 0].sum(1)[ok] / s[:, :, 1].sum(1)[ok] - s[:, :, 2].sum(1)[ok] / s[:, :, 3].sum(1)[ok]
    OUT['V250d']['hit_big_minus_small_disagreement_pp'] = dict(diff=round(pt * 100, 2), CI95=[round(float(np.percentile(d, 2.5)) * 100, 2), round(float(np.percentile(d, 97.5)) * 100, 2)], n_big=int(len(big)), n_small=int(len(sm)))
os.chdir(HERE); json.dump(OUT, open('exp195_analysis_results.json', 'w'), indent=1, default=str)
for k, v in OUT.items(): print('=====', k); print(json.dumps(v, default=str)[:2800])
