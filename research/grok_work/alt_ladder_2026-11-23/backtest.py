"""Preregistered backtest (PREREG.md). TRAIN < 2026-11-09 <= TEST. Writes results.json and fitted params."""
import sys, json, math, pickle
import numpy as np, pandas as pd
sys.dont_write_bytecode = True
ROOT = '/workspace/master-betting'; sys.path.insert(0, ROOT)
from models.sport_priors.team_scores import score_samples, masses
from engine import availability as av
from engine import alt_ladder as AL
SPLIT = '2026-11-09'
rng = np.random.default_rng(20261123)
E = 1e-6
lg = lambda p: np.log(np.clip(p, E, 1 - E) / (1 - np.clip(p, E, 1 - E)))
sg = lambda z: 1 / (1 + np.exp(-z))

R = pd.read_parquet('rungs.parquet'); G = pd.read_parquet('games.parquet'); ART = pickle.load(open('artifacts.pkl', 'rb'))
AV = json.load(open(f'{ROOT}/data/engine/availability_v1.json'))
R = R[R.league.isin(['nba', 'nhl', 'nfl']) & (R.ask > 0.03) & (R.ask < 0.97)].copy()
R['family'] = np.where(R.market.str.startswith('PROP'), 'prop', 'game')
R['game'] = R.event_id
Gi = G.set_index('gid')

# ---- game-line model probabilities (base and availability-adjusted) ----
pm, pa = [], []
cache = {}
for r in R.itertuples():
    if r.family != 'game' or r.event_id not in Gi.index: pm.append(np.nan); pa.append(np.nan); continue
    g = Gi.loc[r.event_id]
    if isinstance(g, pd.DataFrame): g = g.iloc[0]
    art = ART[f'{r.league}|{g.art_week}']
    mh, ma = g.mu_home, g.mu_away
    if r.league == 'nba' and not pd.isna(g.get('L_home')) and not pd.isna(g.get('L_away')):
        ah, aa = av.nba_adjust(mh, ma, g.L_home, g.L_away, AV['nba'])
    elif r.league == 'nhl' and not pd.isna(g.get('dG_home')):
        ah, aa = av.nhl_adjust(mh, ma, g.dG_home, g.dG_away, AV['nhl'])
    else: ah, aa = mh, ma
    out = []
    for mu in ((mh, ma), (ah, aa)):
        k = (r.league, g.art_week, round(mu[0], 4), round(mu[1], 4))
        if k not in cache: cache[k] = score_samples(list(mu), art)
        s = cache[k]
        if r.market == 'TOTAL': m = masses(s, 'TOTAL', r.line, selection=r.selection)
        elif r.market == 'ML': m = masses(s, 'ML', 0., selection=r.selection)
        else: m = masses(s, 'SPREAD', r.line, selection=r.selection)
        out.append(m['win'] / (m['win'] + m['loss']))
    pm.append(out[0]); pa.append(out[1])
R['p_base'] = pm; R['p_avail'] = pa
R['p_model'] = np.where(R.family == 'game', R.p_avail, R.model_prob)
R['has_model'] = R.p_model.notna()
R['split'] = np.where(R.date < SPLIT, 'train', 'test')
R.to_parquet('rungs_scored.parquet')

def fit_logit(X, y, l2=1.0):
    w = np.zeros(X.shape[1])
    for _ in range(50):
        p = sg(X @ w); g = X.T @ (p - y) + l2 * np.r_[0, w[1:]]
        H = (X.T * (p * (1 - p))) @ X + l2 * np.diag(np.r_[0, np.ones(len(w) - 1)])
        step = np.linalg.solve(H, g); w -= step
        if np.abs(step).max() < 1e-8: break
    return w

tr = R[R.split == 'train']
P = dict(blend={}, market_only={}, rho={}, n={}, split=SPLIT, fitted_on='TRAIN slates < ' + SPLIT)
for (s, f), g in tr.groupby(['league', 'family']):
    gm = g[g.has_model]
    if len(gm) >= 100: P['blend'][f'{s}|{f}'] = fit_logit(np.column_stack([np.ones(len(gm)), lg(gm.p_model), lg(gm.ask)]), gm.y.values).tolist()
    if len(g) >= 100: P['market_only'][f'{s}|{f}'] = fit_logit(np.column_stack([np.ones(len(g)), lg(g.ask)]), g.y.values).tolist()
    P['n'][f'{s}|{f}'] = dict(all=len(g), with_model=len(gm), games=g.game.nunique())

def cal(df):
    return np.array([AL.cal_prob(None if pd.isna(r.p_model) else r.p_model, r.ask, r.league, r.market, P) or np.nan for r in df.itertuples()])
R['cal_p'] = cal(R)
R['m3'] = R.cal_p
R['m4'] = [AL.cal_prob(None, r.ask, r.league, r.market, P) or np.nan for r in R.itertuples()]
# rho on TRAIN: same-game pairs of different market types, using cal_p residuals
def rho_fit(df):
    out = {}
    acc = {}
    for gid, g in df[df.cal_p.notna()].groupby('game'):
        g = g.sample(min(len(g), 40), random_state=1)
        rows = list(g.itertuples())
        for i in range(len(rows)):
            for j in range(i + 1, len(rows)):
                a, b = rows[i], rows[j]
                if a.market == b.market and (a.player or '') == (b.player or ''): continue
                fam = '-'.join(sorted([a.family, b.family]))
                za = (a.y - a.cal_p) / math.sqrt(a.cal_p * (1 - a.cal_p)); zb = (b.y - b.cal_p) / math.sqrt(b.cal_p * (1 - b.cal_p))
                acc.setdefault(fam, []).append(za * zb)
    return {k: dict(rho=float(np.mean(v)), n=len(v)) for k, v in acc.items()}
rf = rho_fit(R[R.split == 'train'])
P['rho'] = {k: max(-0.3, min(0.6, v['rho'])) for k, v in rf.items()}; P['rho_n'] = {k: v['n'] for k, v in rf.items()}

def brier(p, y): return float(np.mean((p - y) ** 2))
def ll(p, y): p = np.clip(p, 1e-6, 1 - 1e-6); return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))
def boot_games(df, stat, B=2000):
    games = df.game.unique(); idx = {g: np.where(df.game.values == g)[0] for g in games}; vals = []
    for _ in range(B):
        pick = rng.choice(games, len(games)); ii = np.concatenate([idx[g] for g in pick]); vals.append(stat(df.iloc[ii]))
    return np.array(vals)

res = dict(prereg='PREREG.md', split=SPLIT, params=P, cells={}, legs={}, parlays={}, walk_forward={})
te = R[R.split == 'test']
for (s, f), g in te.groupby(['league', 'family']):
    y = g.y.values; c = dict(n=len(g), games=int(g.game.nunique()), M0_ask=dict(brier=brier(g.ask.values, y), ll=ll(g.ask.values, y)))
    gm = g[g.has_model]
    if len(gm):
        c['with_model_n'] = len(gm)
        c['M1_raw'] = dict(brier=brier(gm.p_base.values if f == 'game' else gm.p_model.values, gm.y.values), ll=ll(gm.p_base.values if f == 'game' else gm.p_model.values, gm.y.values))
        if f == 'game':
            c['M2_avail'] = dict(brier=brier(gm.p_avail.values, gm.y.values), ll=ll(gm.p_avail.values, gm.y.values))
            d = gm.assign(dl=(lambda x: -(x.y * np.log(np.clip(x.p_avail, 1e-6, 1)) + (1 - x.y) * np.log(np.clip(1 - x.p_avail, 1e-6, 1))) + (x.y * np.log(np.clip(x.p_base, 1e-6, 1)) + (1 - x.y) * np.log(np.clip(1 - x.p_base, 1e-6, 1)))))
            bs = boot_games(d, lambda x: x.dl.mean(), 1000)
            c['M2_minus_M1_ll'] = dict(mean=float(d.dl.mean()), p_one_sided=float((bs >= 0).mean()))
        c['M0_ask_same_rows'] = dict(brier=brier(gm.ask.values, gm.y.values), ll=ll(gm.ask.values, gm.y.values))
    m3 = g[g.m3.notna()]
    c['M3_blend_or_M4'] = dict(n=len(m3), brier=brier(m3.m3.values, m3.y.values), ll=ll(m3.m3.values, m3.y.values), ask_brier_same=brier(m3.ask.values, m3.y.values), ask_ll_same=ll(m3.ask.values, m3.y.values))
    hi = g[g.ask >= .75]
    c['ask75'] = dict(n=len(hi), games=int(hi.game.nunique()), hit=float(hi.y.mean()) if len(hi) else None, ask=float(hi.ask.mean()) if len(hi) else None,
                     cal=float(hi.m3.mean()) if len(hi) else None, raw_model=float(hi.p_model.mean()) if hi.p_model.notna().any() else None)
    hc = g[g.m3 >= .75]
    c['cal75'] = dict(n=len(hc), hit=float(hc.y.mean()) if len(hc) else None, cal=float(hc.m3.mean()) if len(hc) else None, ask=float(hc.ask.mean()) if len(hc) else None)
    res['cells'][f'{s}|{f}'] = c

# ---- legs + parlays per slate ----
def slate_legs(df):
    rows = [dict(sport=r.league, game=r.game, market=r.market, selection=r.selection, line=r.line, ask=r.ask,
                 model_p=None if pd.isna(r.p_model) else r.p_model, player=r.player, y=r.y, date=r.date) for r in df.itertuples()]
    return AL.qualify(rows, P)
allleg = []; tickets = []
for d, g in R.groupby('date'):
    legs = slate_legs(g); allleg += legs
    for fill in (1.0, 0.9, 0.8):
        for t in AL.build(legs, P, fill=fill):
            win = all(l['y'] == 1 for l in t['legs'])
            tickets.append(dict(date=d, fill=fill, n=len(t['legs']), sports=sorted({l['sport'] for l in t['legs']}), mult=t['mult'], joint=t['joint'],
                                ask_joint=t['price'], win=int(win), profit=(t['mult'] - 1) if win else -1.0, legs_hit=sum(l['y'] for l in t['legs'])))
L = pd.DataFrame(allleg); L['split'] = np.where(L.date < SPLIT, 'train', 'test')
L['cost'] = L.ask + 0.07 * L.ask * (1 - L.ask); L['pnl'] = L.y - L.cost
for (sp, s, f), g in L.groupby(['split', 'sport', 'family']):
    roi = g.pnl.sum() / g.cost.sum()
    bs = boot_games(g, lambda x: x.pnl.sum() / x.cost.sum(), 2000) if sp == 'test' and len(g) > 1 else None
    res['legs'][f'{sp}|{s}|{f}'] = dict(n=len(g), games=int(g.game.nunique()), hit=float(g.y.mean()), cal=float(g.cal_p.mean()), ask=float(g.ask.mean()),
                                         roi=float(roi), p_roi_le_0=(float((bs <= 0).mean()) if bs is not None else None),
                                         ci90=([float(np.percentile(bs, 5)), float(np.percentile(bs, 95))] if bs is not None else None))
T = pd.DataFrame(tickets)
if len(T):
    T['split'] = np.where(T.date < SPLIT, 'train', 'test')
    for (sp, fill), g in T.groupby(['split', 'fill']):
        res['parlays'][f'{sp}|fill{fill}'] = dict(tickets=len(g), wins=int(g.win.sum()), hit=float(g.win.mean()), mean_cal_joint=float(g.joint.mean()),
                                                  mean_ask_joint=float(g.ask_joint.mean()), mean_mult=float(g.mult.mean()), roi=float(g.profit.mean()),
                                                  legs_hit=f"{int(g.legs_hit.sum())}/{int(g.n.sum())}", slates=int(g.date.nunique()))
    T.to_csv('tickets.csv', index=False)
L.drop(columns=[c for c in L.columns if c in ('player',)]).to_csv('legs.csv', index=False)
promoted = []
for s in ('nba', 'nhl', 'nfl'):
    for f in ('game', 'prop'):
        leg = res['legs'].get(f'test|{s}|{f}'); cell = res['cells'].get(f'{s}|{f}')
        ok = bool(leg and cell and leg['p_roi_le_0'] is not None and leg['roi'] > 0 and leg['p_roi_le_0'] < 0.05 / 6 and
                  cell['M3_blend_or_M4']['brier'] < cell['M3_blend_or_M4']['ask_brier_same'] and leg['games'] >= 20)
        if ok: promoted.append(f'{s}|{f}')
inj_ok = {}
for s in ('nba', 'nhl'):
    c = res['cells'].get(f'{s}|game', {}).get('M2_minus_M1_ll')
    inj_ok[s] = bool(c and c['mean'] < 0 and c['p_one_sided'] < 0.05) if c else False
res['promoted_cells'] = promoted; res['availability_promoted'] = inj_ok
P['promoted'] = promoted; P['availability_promoted'] = inj_ok
json.dump(res, open('results.json', 'w'), indent=1, default=float)
json.dump(P, open(f'{ROOT}/data/engine/alt_ladder_v1.json', 'w'), indent=1, default=float)
print(json.dumps({k: res[k] for k in ('cells', 'legs', 'parlays', 'promoted_cells', 'availability_promoted')}, indent=1, default=float))
print('rho', P['rho'], P['rho_n']); print('blend', P['blend']); print('market_only', P['market_only'])
