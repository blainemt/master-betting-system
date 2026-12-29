"""Exp 164: NHL points-NO game factor vs total goals (a) and quote/product ratio (b). Prereg exp164_PREREG_nhl_no_game_factor.md (SHA in exp164_PREREG_SHA256.txt)."""
import json, os, glob, math, sqlite3, importlib.util, collections, numpy as np, pandas as pd
from scipy.stats import norm
R = '/workspace/master-betting'; SD = f'{R}/research/strategy_lab'; B = 4000; SEED = 164
EDG = [0, .70, .80, .85, .90, 1.01]
out = {'prereg_sha256': open(f'{SD}/exp164_PREREG_SHA256.txt').read().split()[0]}
# ---------- (a) ----------
K = pd.read_parquet(f'{R}/research/mass_search/data/k_legs.parquet')
k = K[(K.league == 'nhl') & (K.side == 'no') & (K.family == 'player_points') & (K.model_p >= .8) & K.y.isin([0, 1]) & (K.day >= '2026-11-06') & (K.day <= '2026-11-27')].copy()
k['pl'] = k.ticker.str.split('-').str[2]
k = k.sort_values('ask').groupby(['game', 'pl']).tail(1).sort_values(['game', 'pl']).reset_index(drop=True)
k['b'] = np.digitize(k.ask, EDG) - 1
games = sorted(k.game.unique()); gi = {g: i for i, g in enumerate(games)}; k['gi'] = k.game.map(gi); G = len(games)
NB = 5; cnt = np.zeros((G, NB)); np.add.at(cnt, (k.gi.values, k.b.values), 1)
def loo_h(y):
    sg = np.zeros((G, NB)); np.add.at(sg, (k.gi.values, k.b.values), y)
    N = cnt.sum(0); S = sg.sum(0)
    n = N[k.b.values] - cnt[k.gi.values, k.b.values]; s = S[k.b.values] - sg[k.gi.values, k.b.values]
    return s / n
def per_game(y, h):
    E = np.bincount(k.gi.values, y - h, G); V = np.bincount(k.gi.values, h * (1 - h), G); return E, V
y0 = k.y.values.astype(float); h0 = loo_h(y0); E0, V0 = per_game(y0, h0); n_g = np.bincount(k.gi.values, minlength=G)
elig = n_g >= 4
# in-sample h dispersion
hin = k.b.map(k.groupby('b').y.mean()).values; Ei, Vi = per_game(y0, hin); D_in = float(np.mean(Ei[elig] ** 2 / Vi[elig]))
# totals
con = sqlite3.connect(f'file:{R}/data/game_lines.db?mode=ro', uri=True)
ev = pd.read_sql("select e.event_key, e.source_event_id eid, e.game_date, r.home_score hs, r.away_score aws, r.ot from game_events e left join game_results r on r.event_key=e.event_key where e.sport='NHL'", con)
ev['eid'] = ev.eid.astype(str); gk = k.drop_duplicates('game')[['game', 'event_id', 'day']].copy(); gk['eid'] = gk.event_id.astype(str).str.replace(r'\.0$', '', regex=True)
gk = gk.merge(ev, on='eid', how='left'); src = []
for i, r in gk.iterrows():
    if pd.isna(r.hs):
        d = json.load(open(f'{SD}/exp164_cache/espn_{r.eid}.json')); c = d['header']['competitions'][0]['competitors']
        sc = {t['homeAway']: float(t['score']) for t in c}; gk.loc[i, 'hs'] = sc['home']; gk.loc[i, 'aws'] = sc['away']; gk.loc[i, 'ot'] = np.nan; src.append(r.eid)
gk['T'] = gk.hs + gk.aws
# pregame total line
ln = pd.read_sql("select event_key, line, fetched_at, notes from game_lines where sport='NHL' and market='total' and closing_status in ('observed_pregame','last_observed_pregame_within_15m') and line is not null", con)
ln['start'] = ln.notes.map(lambda x: (json.loads(x) if x else {}).get('start_utc'))
ln = ln[ln.start.notna()]; ln = ln[pd.to_datetime(ln.fetched_at, utc=True, format='ISO8601') < pd.to_datetime(ln.start, utc=True, format='ISO8601')]
ln = ln.sort_values('fetched_at').groupby('event_key').tail(1)[['event_key', 'line']].rename(columns={'line': 'pre'})
gk = gk.merge(ln, on='event_key', how='left'); gk = gk.set_index('game').loc[games]
T = gk['T'].values.astype(float); OT = gk.ot.values; PRE = gk.pre.values.astype(float); DAY = gk.day.values
def ols(x, y, w=None):
    w = np.ones_like(x) if w is None else w; xm = (w * x).sum() / w.sum(); ym = (w * y).sum() / w.sum()
    b = (w * (x - xm) * (y - ym)).sum() / (w * (x - xm) ** 2).sum(); return b, ym - b * xm
def boot_slope(x, y, w=None, seed=SEED):
    rng = np.random.default_rng(seed); n = len(x); i = rng.integers(0, n, (B, n)); X = x[i]; Y = y[i]; W = np.ones_like(X) if w is None else w[i]
    xm = (W * X).sum(1, keepdims=True) / W.sum(1, keepdims=True); ym = (W * Y).sum(1, keepdims=True) / W.sum(1, keepdims=True)
    bs = (W * (X - xm) * (Y - ym)).sum(1) / (W * (X - xm) ** 2).sum(1)
    return [round(float(np.percentile(bs, 2.5)), 4), round(float(np.percentile(bs, 97.5)), 4)]
def slope(mask, x=T, y=E0, w=None, seed=SEED):
    m = mask & np.isfinite(x); b, a = ols(x[m], y[m], None if w is None else w[m]); ci = boot_slope(x[m], y[m], None if w is None else w[m], seed)
    lab = 'NEGATIVE-SIG' if ci[1] < 0 else 'POSITIVE-SIG' if ci[0] > 0 else 'FLAT'
    days = sorted(set(DAY[m])); return dict(b=round(float(b), 4), ci=ci, a=round(float(a), 3), n_games=int(m.sum()), date_min=days[0], date_max=days[-1], n_days=len(days), sd_x=round(float(np.std(x[m])), 3), b_times_sd=round(float(b * np.std(x[m])), 3), label=lab)
early = DAY <= '2026-11-16'; late = DAY >= '2026-11-17'
A = dict(n_legs=len(k), n_games_total=G, n_games_eligible=int(elig.sum()), legs_per_game_elig=round(float(n_g[elig].mean()), 2), espn_fetched_events=src, n_missing_T=int(np.isnan(T).sum()), mean_T=round(float(np.nanmean(T)), 3), sd_T=round(float(np.nanstd(T)), 3))
A['primary'] = slope(elig); A['early'] = slope(elig & early, seed=SEED + 1); A['late'] = slope(elig & late, seed=SEED + 2)
A['prediction_pass'] = bool(A['primary']['label'] == 'NEGATIVE-SIG' and A['early']['b'] < 0 and A['late']['b'] < 0)
A['wls_per_leg'] = slope(elig, y=E0 / np.maximum(n_g, 1), w=n_g.astype(float))
okOT = elig & (np.nan_to_num(OT, nan=0) == 0); A['excl_ot_games'] = slope(okOT)
A['pregame_total_line'] = {'all': slope(elig, x=PRE), 'early': slope(elig & early, x=PRE, seed=SEED + 1), 'late': slope(elig & late, x=PRE, seed=SEED + 2), 'corr_pre_vs_final_T': round(float(np.corrcoef(PRE[elig & np.isfinite(PRE)], T[elig & np.isfinite(PRE)])[0, 1]), 3), 'n_with_line': int((elig & np.isfinite(PRE)).sum())}
# overdispersion
def disp(E, V, m): return float(np.mean(E[m] ** 2 / V[m]))
def adj(E, V, m, x):
    b, a = ols(x[m], E[m]); return disp(E - (a + b * x), V, m)
D = disp(E0, V0, elig); Dp = adj(E0, V0, elig, T)
rng = np.random.default_rng(SEED); nD, nDp = [], []; bidx = [np.where(k.b.values == b)[0] for b in range(NB)]
for _ in range(2000):
    y = y0.copy()
    for ix in bidx: y[ix] = rng.permutation(y0[ix])
    E, V = per_game(y, loo_h(y)); nD.append(disp(E, V, elig)); nDp.append(adj(E, V, elig, T))
nD, nDp = np.array(nD), np.array(nDp)
A['dispersion'] = dict(D_loo=round(D, 4), D_insample_h=round(D_in, 4), D_after_total_goals=round(Dp, 4), null_D_mean=round(float(nD.mean()), 4), null_Dprime_mean=round(float(nDp.mean()), 4),
                       p_D=round(float((np.sum(nD >= D) + 1) / 2001), 4), p_Dprime=round(float((np.sum(nDp >= Dp) + 1) / 2001), 4), share_removed=round((D - Dp) / (D - float(nD.mean())), 3),
                       removes_overdispersion=bool(((np.sum(nDp >= Dp) + 1) / 2001) > .05 and (D - Dp) / (D - float(nD.mean())) >= .5),
                       implied_rho_D=round((D - 1) / (float(n_g[elig].mean()) - 1), 4), implied_rho_Dprime=round((Dp - 1) / (float(n_g[elig].mean()) - 1), 4))
# adjusted by pregame line, descriptive
mP = elig & np.isfinite(PRE); A['dispersion']['D_after_pregame_line'] = round(adj(E0, V0, mP, PRE), 4); A['dispersion']['D_same_games_no_adj'] = round(disp(E0, V0, mP), 4)
out['a'] = A
# ---------- beta-binomial context ----------
def bb(p, rho, kk):
    s = 1 / rho - 1; a, b_ = p * s, (1 - p) * s; return float(np.prod([(a + i) / (a + b_ + i) for i in range(kk)]) / p ** kk)
ex163 = json.load(open(f'{SD}/exp163_samegame_ksubset_results.json'))['nhl']['k']
out['bb_context'] = dict(p=.857, table={str(kk): {str(r): round(bb(.857, r, kk), 3) for r in (.02, .038, .06)} for kk in (2, 4, 6, 10, 15)},
                         observed_exp163_R_h={kk: dict(R_h=ex163[kk]['primary']['R_h'], ci=ex163[kk]['primary']['R_h_ci'], n_games=ex163[kk]['primary']['n_games']) for kk in ('4', '6')})
# ---------- (b) ----------
spec = importlib.util.spec_from_file_location('v2', f'{SD}/exp157_floor_tier_score_v2.py'); v2 = importlib.util.module_from_spec(spec); spec.loader.exec_module(v2)
def num(v):
    return float(v) / 100 if isinstance(v, (int, float)) and v > 1 else float(v) if isinstance(v, (int, float)) and v > 0 else None
def leg_ask(l):
    side = str(l.get('side') or '').lower()
    if side == 'no':
        if num(l.get('side_ask')) is not None: return num(l['side_ask'])
        if isinstance(l.get('bid_at_place'), (int, float)) and 0 < l['bid_at_place'] < 1: return 1 - l['bid_at_place']
        for kk in ('ask', 'live_ask', 'no_ask', 'price', 'ask_now', 'market_ask'):
            if num(l.get(kk)) is not None: return num(l[kk])
        return None
    if side == 'yes':
        for kk in ('side_ask', 'ask_at_place', 'live_ask', 'ask', 'yes_ask', 'price', 'ask_now', 'market_ask'):
            if num(l.get(kk)) is not None: return num(l[kk])
    return None
GX, GW = np.polynomial.hermite_e.hermegauss(60); GW = GW / GW.sum(); RHO = .038
def logU(qs_by_game):
    lu = 0.0
    for qs in qs_by_game.values():
        if len(qs) < 2: continue
        z = norm.ppf(np.clip(qs, 1e-6, 1 - 1e-6))[:, None]; P = norm.cdf((z - math.sqrt(RHO) * GX[None, :]) / math.sqrt(1 - RHO))
        lu += math.log((np.prod(P, 0) * GW).sum()) - float(np.log(qs).sum())
    return lu
cov = collections.Counter(); rows = []; seenf = set()
combos = [json.loads(l) for l in open(f'{R}/data/real_kalshi_combos.jsonl') if l.strip()]
cands = []
for r in combos:
    f = r.get('legs_file')
    if not f: continue
    p = r.get('yes_price') or ((r['cost'] / r['contracts']) if r.get('cost') and r.get('contracts') else None) or r.get('fill_yes_price')
    cands.append((str(r.get('placed_at') or ''), f, p, r))
cands.sort(key=lambda x: x[0])
def add_row(tag, legs, p, night, kind):
    nn = [l for l in legs if 'KXNHLPTS' in l['ticker'] and str(l.get('side')).lower() == 'no']
    qs = [leg_ask(l) for l in legs]
    if any(q is None for q in qs): cov['drop_missing_leg_ask'] += 1; return
    g = collections.defaultdict(list)
    for l in nn: g[l['ticker'].split('-')[1]].append(leg_ask(l))
    PI = float(np.prod(qs)); m1 = max([len(v) for v in g.values()] + [0])
    rows.append(dict(tag=tag, kind=kind, night=night, n=len(legs), n_nhlno=len(nn), share=len(nn) / len(legs), m1=m1, n_games_nhl=len(g), PI=PI, p=float(p), r=float(p) / PI, y=math.log(float(p) / PI), logU=logU({a: np.array(b) for a, b in g.items()})))
for placed, f, p, r in cands:
    cov['rows_with_legs_file'] += 1
    f = f if os.path.isabs(f) else os.path.join(R, f)
    if not os.path.exists(f): cov['drop_missing_file'] += 1; continue
    if f in seenf: cov['drop_duplicate_legs_file'] += 1; continue
    seenf.add(f); d = json.load(open(f)); L = d if isinstance(d, list) else (d.get('legs') or [])
    L = [l for l in L if isinstance(l, dict) and l.get('ticker')]; ded = {}
    for l in L: ded.setdefault(l['ticker'], l)
    L = list(ded.values())
    if not any('KXNHLPTS' in l['ticker'] and str(l.get('side')).lower() == 'no' for l in L): cov['no_nhl_no_leg'] += 1; continue
    if placed[:10] < '2026-11-21': cov['excluded_pre_nov21_ask_side_ambiguous'] += 1; continue
    if not p or not (0 < p < 1): cov['drop_no_price'] += 1; continue
    add_row(os.path.basename(f).replace('_legs.json', ''), L, p, placed[:10], 'fill')
# Dec 2 receipts with >= 10 NHL NO legs from one game (LLa)
for f in sorted(glob.glob(f'{R}/research/live_snipe/dec02_hp/placed_*.json')):
    d = json.load(open(f)); L = [dict(l) for l in d['legs']]
    nn = collections.Counter(l['game'] for l in L if l.get('sport') == 'nhl' and l['side'] == 'no')
    if not nn or max(nn.values()) < 3: continue
    for l in L:
        l['ask_v2'] = v2.ask_of(l); l['side_ask'] = l['ask_v2']
    p = d.get('fill_yes_price')
    if p: add_row('dec02_' + d['tag'], L, p, '2026-12-02', 'fill')
D_ = pd.DataFrame(rows); out['b_coverage'] = dict(cov)
def gm_ci(x, rng):
    lx = np.log(x); i = rng.integers(0, len(lx), (B, len(lx))); bs = np.exp(lx[i].mean(1)); return round(float(np.exp(lx.mean())), 3), [round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)]
def cells(D, col, bins, labels):
    res = {}; rng = np.random.default_rng(SEED)
    for lab, (lo, hi) in zip(labels, bins):
        x = D[(D[col] >= lo) & (D[col] <= hi)]
        if len(x) == 0: res[lab] = dict(n=0); continue
        gm, ci = gm_ci(x.r.values, rng); res[lab] = dict(n_tickets=len(x), n_nights=int(x.night.nunique()), geo_mean_r=gm, ci=ci, min=round(float(x.r.min()), 3), max=round(float(x.r.max()), 3))
    return res
def reg(D, seed=SEED):
    def fit(x):
        X = np.column_stack([np.ones(len(x)), x.n.values, x.logU.values]); return np.linalg.lstsq(X, x.y.values, rcond=None)[0]
    b = fit(D); rng = np.random.default_rng(seed); bt = []; bn = []
    for _ in range(B):
        s = D.iloc[rng.integers(0, len(D), len(D))]
        try: bt.append(fit(s)[2])
        except Exception: pass
    nights = D.night.unique()
    for _ in range(B):
        s = pd.concat([D[D.night == n] for n in rng.choice(nights, len(nights))])
        try: bn.append(fit(s)[2])
        except Exception: pass
    ci = lambda a: [round(float(np.percentile(a, 2.5)), 3), round(float(np.percentile(a, 97.5)), 3)]
    cit = ci(bt); sd = float(D.logU.std())
    thin = len(D) < 20 or D.night.nunique() < 8 or sd < .02
    if cit[0] <= 1 <= cit[1] and not (cit[0] <= 0 <= cit[1]): v = 'CHARGED'
    elif cit[0] <= 0 <= cit[1] and not (cit[0] <= 1 <= cit[1]): v = 'NOT-CHARGED'
    else: v = 'INCONCLUSIVE'
    return dict(n_tickets=len(D), n_nights=int(D.night.nunique()), date_min=D.night.min(), date_max=D.night.max(), b0=round(float(b[0]), 3), b_nlegs=round(float(b[1]), 4), b2_logU=round(float(b[2]), 3), ci_ticket=cit, ci_night=ci(bn),
                sd_logU=round(sd, 4), logU_pcts=[round(float(q), 3) for q in np.percentile(D.logU, [5, 25, 50, 75, 95])], corr_logU_nlegs=round(float(np.corrcoef(D.logU, D.n)[0, 1]), 3), too_thin=bool(thin), verdict=('TOO THIN; raw label ' + v) if thin else v)
nb = [(0, 20), (21, 30), (31, 45), (46, 999)]; nl = ['n<=20', 'n21-30', 'n31-45', 'n>45']; mb = [(1, 2), (3, 6), (7, 10), (11, 99)]; ml = ['m1 1-2', 'm1 3-6', 'm1 7-10', 'm1 >=11']
heavy = D_[(D_.share >= .5) & (D_.kind == 'fill')]
out['b'] = dict(n_all_nhlno_tickets=len(D_), n_heavy=len(heavy), heavy_tickets=heavy[['tag', 'night', 'n', 'n_nhlno', 'm1', 'p', 'PI', 'r', 'logU']].round(5).to_dict('records'),
                by_nlegs=cells(heavy, 'n', nb, nl), by_m1=cells(heavy, 'm1', mb, ml), regression=reg(heavy))
sens = D_[(D_.share >= .25) & (D_.kind == 'fill')]
out['b']['sensitivity_share_ge_25pct'] = dict(n=len(sens), regression=reg(sens), by_m1=cells(sens, 'm1', mb, ml))
out['b']['lla_like_m1_ge_10'] = D_[(D_.m1 >= 10)][['tag', 'night', 'n', 'n_nhlno', 'm1', 'p', 'PI', 'r', 'logU', 'share']].round(5).to_dict('records')
out['b']['all_nhlno_tickets_table'] = D_[['tag', 'night', 'n', 'n_nhlno', 'share', 'm1', 'p', 'PI', 'r']].round(4).to_dict('records')
# Dec 2 rfqs quotes
qd = []
rf = json.load(open(f'{R}/research/live_snipe/dec02_hp/rfqs.json'))
for kk, v in rf.items():
    if not isinstance(v, dict) or 'legs' not in v: continue
    L = [dict(l) for l in v['legs'] if isinstance(l, dict)]; nn = sum(1 for l in L if 'KXNHLPTS' in str(l.get('ticker')) and l.get('side') == 'no')
    if nn < 3: continue
    for l in L: l['side_ask'] = v2.ask_of(l)
    qs = [leg_ask(l) for l in L]; yb = v.get('best_yes')
    if yb is None and isinstance(v.get('chosen_quote'), dict) and v['chosen_quote'].get('no_bid_dollars'): yb = 1 - float(v['chosen_quote']['no_bid_dollars'])
    if yb is None or any(q is None for q in qs): qd.append(dict(key=kk, n=len(L), note='no quote or missing ask')); continue
    PI = float(np.prod(qs)); qd.append(dict(key=kk, tag=v.get('tag'), n=len(L), n_nhlno=nn, best_yes=round(float(yb), 5), PI=round(PI, 6), r=round(float(yb) / PI, 3)))
out['b']['dec02_rfq_quotes'] = qd
# LLa context
lla = json.load(open(f'{R}/research/live_snipe/dec02_hp/placed_LLa.json'))
nq = [v2.ask_of(l) for l in lla['legs'] if l.get('sport') == 'nhl' and l['side'] == 'no']; pi = float(np.prod(nq)); pm = float(np.mean(nq))
out['lla_wpg_uta'] = dict(n_legs=len(nq), product_v2_asks=round(pi, 4), mean_ask=round(pm, 4), bb_multiplier={str(r): round(bb(pm, r, len(nq)), 3) for r in (.02, .038, .06)},
                          bb_adjusted_joint={str(r): round(pi * bb(pm, r, len(nq)), 4) for r in (.02, .038, .06)}, realized=dict(hits=13, misses=2, total_goals_espn=11, score='UTA 6 - WPG 5 (SO)', note='ESPN total includes the shootout goal; 10 goals through overtime'))
json.dump(out, open(f'{SD}/exp164_nhl_game_factor_results.json', 'w'), indent=1, default=str)
print('done')
