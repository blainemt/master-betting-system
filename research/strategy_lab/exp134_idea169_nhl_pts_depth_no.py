#!/usr/bin/env python3
"""Exp 134 (IDEA-2026-12-02-169): NHL player-points YES at asks .50-.65 — is the shortfall the 1+ rung on depth skaters
(fan YES bias), and is the NO side priced fairly?  PAPER / READ-ONLY / EXPLORATORY (exposed sample: counts as a look).
(Briefed as Exp 133; 132 was taken by another run and 133 by the fee audit, so this is 134.  Seed 133 kept as briefed.)
Data: research/mass_search/data/k_legs.parquet (same as Exp 131; saturated rows model_p_raw>=0.999 or <=0.001 removed),
      data/raw/nhl_box/*.json (NHL api-web boxscores, 326 games, Oct 16 - Dec 1 2026; Oct 7-15 games missing).
r_yes = y - ask - 0.07*ask*(1-ask);  NO rows in k_legs are the same tickers with their own NO ask (= 1 - YES bid;
y on NO rows is the NO outcome), r_no = y_no - ask_no - 0.07*ask_no*(1-ask_no).
Player tier (prior games only, box gameDate < leg day; >=3 prior games in box data else 'unknown'):
   TOI rank within team by mean prior TOI, separately for F and D:  F rank 1-6 = top, 7+ = depth;  D rank 1-4 = top, 5+ = depth.
   Secondary: prior points per game (ppg) >= 0.5 'scorer' vs < 0.5 'low'.
   Definitions fixed before any outcome split was computed.  Kalshi codes LA/NJ/SJ/TB -> LAK/NJD/SJS/TBL; player = team + sweater no.
Game-clustered bootstrap B=2000, seed 133.  Windows: PRIMARY Nov 6-27; BARRED Nov 28-29 shown apart; early Nov 6-16 / late Nov 17-27.
IDEA-56: any cell with n_days < 14 is TOO SHORT."""
import os, json, glob, numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(H, '..')); ROOT = os.path.abspath(os.path.join(R, '..'))
rng = np.random.default_rng(133); B = 2000; OUT = {'exp': 134, 'idea': 'IDEA-2026-12-02-169', 'paper': True}
K = pd.read_parquet(os.path.join(R, 'mass_search/data/k_legs.parquet'))
sat = (K.model_p_raw >= 0.999) | (K.model_p_raw <= 0.001); K = K[~sat]
N = K[(K.league == 'nhl') & (K.family == 'player_points')].copy()
N['fee'] = 0.07 * N.ask * (1 - N.ask); N['r'] = N.y - N.ask - N.fee
N['win'] = np.where(N.day.isin(['2026-11-28', '2026-11-29']), 'barred', 'primary'); N['half'] = np.where(N.day <= '2026-11-16', 'early', 'late')
# --- player key from ticker
MAP = {'LA': 'LAK', 'NJ': 'NJD', 'SJ': 'SJS', 'TB': 'TBL'}
TEAMS = ['ANA','BOS','BUF','CAR','CBJ','CGY','CHI','COL','DAL','DET','EDM','FLA','LAK','MIN','MTL','NJD','NSH','NYI','NYR','OTT','PHI','PIT','SEA','SJS','STL','TBL','TOR','UTA','VAN','VGK','WPG','WSH','LA','NJ','SJ','TB']
def parse(t):
    p = t.split('-'); code = p[1][7:]; seg = p[2]
    for a in sorted(TEAMS, key=len, reverse=True):
        if code.startswith(a) and code[len(a):] in TEAMS:
            pair = {MAP.get(a, a), MAP.get(code[len(a):], code[len(a):])}; break
    else: return None, None, None
    for tm in sorted(TEAMS, key=len, reverse=True):
        if seg.startswith(tm) and MAP.get(tm, tm) in pair:
            num = ''.join(c for c in reversed(seg) if c.isdigit())[::-1]
            # trailing digits only
            i = len(seg)
            while i > 0 and seg[i - 1].isdigit(): i -= 1
            return MAP.get(tm, tm), int(seg[i:]) if seg[i:] else None, seg
    return None, None, seg
P3 = N.ticker.map(parse); N['team'] = P3.str[0]; N['num'] = P3.str[1]; N['pseg'] = P3.str[2]
OUT['ticker_parse'] = dict(rows=int(len(N)), team_parsed=float(N.team.notna().mean()), num_parsed=float(N.num.notna().mean()))
# --- box history
rows = []
for f in glob.glob(os.path.join(ROOT, 'data/raw/nhl_box/*.json')):
    d = json.load(open(f))
    if d.get('gameState') not in ('OFF', 'FINAL'): continue
    for side in ('awayTeam', 'homeTeam'):
        tm = d[side]['abbrev']; S = d['playerByGameStats'][side]
        for grp, pos in (('forwards', 'F'), ('defense', 'D')):
            for p in S.get(grp, []):
                mm, ss = (p.get('toi') or '0:00').split(':'); rows.append((d['gameDate'], tm, p['playerId'], p.get('sweaterNumber'), pos, int(mm) + int(ss) / 60, p.get('points', 0)))
BX = pd.DataFrame(rows, columns=['date', 'team', 'pid', 'num', 'pos', 'toi', 'pts'])
OUT['box'] = dict(games=int(BX.groupby(['date', 'team']).ngroups // 2), skater_games=int(len(BX)), date_min=BX.date.min(), date_max=BX.date.max(), note='Oct 7-15 2026 games absent; tiers use Oct 16+ only')
def tiers(day):
    h = BX[BX.date < day]; g = h.groupby(['team', 'pid', 'pos']).agg(gp=('toi', 'size'), toi=('toi', 'mean'), ppg=('pts', 'mean'), num=('num', 'last')).reset_index()
    g = g[g.gp >= 3].copy()
    # current roster = played for team in its last 5 box games before day
    g['rk'] = g.groupby(['team', 'pos']).toi.rank(ascending=False, method='first')
    g['tier'] = np.where(((g.pos == 'F') & (g.rk <= 6)) | ((g.pos == 'D') & (g.rk <= 4)), 'top', 'depth')
    return g
tcache = {d: tiers(d) for d in sorted(N.day.unique())}
def look(r):
    g = tcache[r.day]; m = g[(g.team == r.team) & (g.num == r.num)]
    if len(m) == 0: return pd.Series(dict(tier='unknown', ppg=np.nan, toi=np.nan, pos=None))
    m = m.sort_values('gp').iloc[-1]; return pd.Series(dict(tier=m.tier, ppg=m.ppg, toi=m.toi, pos=m.pos))
keys = N[['day', 'team', 'num']].drop_duplicates()
keys = pd.concat([keys.reset_index(drop=True), keys.apply(look, axis=1).reset_index(drop=True)], axis=1)
N = N.merge(keys, on=['day', 'team', 'num'], how='left')
N['scorer'] = np.where(N.ppg.isna(), 'unknown', np.where(N.ppg >= 0.5, 'scorer_ppg>=.5', 'low_ppg<.5'))
N['rung'] = np.where(N.threshold == 1, '1+', '2+')
# --- stats
def stat(S, col='r'):
    if len(S) == 0: return None
    g = S.groupby('game').agg(s=(col, 'sum'), n=(col, 'size'), a=('ask', 'sum'), f=('fee', 'sum')); s, n = g.s.values, g.n.values
    idx = rng.integers(0, len(g), (B, len(g))); bm = s[idx].sum(1) / n[idx].sum(1); m = s.sum() / n.sum()
    nd = int(S.day.nunique())
    return dict(n=int(len(S)), n_games=int(len(g)), n_days=nd, mean_ask=round(float(S.ask.mean()), 4), hit=round(float(S.y.mean()), 4), mean_r=round(float(m), 4),
                ci95=[round(float(x), 4) for x in np.percentile(bm, [2.5, 97.5])], roi=round(float(s.sum() / (g.a.sum() + g.f.sum())), 4),
                share_of_total_shortfall=None, idea56='TOO SHORT' if nd < 14 else 'ok')
Y = N[(N.side == 'yes') & (N.ask >= 0.50) & (N.ask < 0.65)].copy()
OUT['repro_exp131_primary_yes_.50-.65'] = stat(Y[Y.win == 'primary'])
OUT['tier_coverage_yes_band_primary'] = Y[Y.win == 'primary'].groupby(['rung', 'tier']).size().unstack(fill_value=0).to_dict()
OUT['all_nhl_pts_yes_primary_ask_by_rung_tier'] = N[(N.side == 'yes') & (N.win == 'primary')].groupby(['rung', 'tier']).ask.agg(['size', 'mean']).round(3).reset_index().to_dict('records')
res = {}
tot = Y[Y.win == 'primary'].r.sum()
for dim in [['rung'], ['tier'], ['scorer'], ['rung', 'tier'], ['rung', 'scorer']]:
    for k, S0 in Y.groupby(dim):
        k = '|'.join(map(str, k if isinstance(k, tuple) else (k,)))
        d = {}
        for w, sel in (('primary', S0.win == 'primary'), ('early', (S0.win == 'primary') & (S0.half == 'early')), ('late', (S0.win == 'primary') & (S0.half == 'late')), ('barred_nov28_29', S0.win == 'barred')):
            s = stat(S0[sel]); 
            if s and w == 'primary': s['share_of_total_shortfall'] = round(float(S0[sel].r.sum() / tot), 3)
            d[w] = s
        res['/'.join(dim) + ':' + k] = d
OUT['yes_.50-.65_splits'] = res
# --- NO side on the same tickets (NO ask = 1 - YES bid)
NO = N[N.side == 'no'][['ticker', 'ask', 'y', 'fee', 'r']].rename(columns={'ask': 'ask_no', 'y': 'y_no', 'fee': 'fee_no', 'r': 'r_no'})
YN = Y.merge(NO, on='ticker', how='inner')
YN['spread'] = YN.ask + YN.ask_no - 1
OUT['no_side_coverage'] = dict(yes_legs=int(len(Y)), with_no_row=int(len(YN)), primary_with_no=int((YN.win == 'primary').sum()))
def stat_no(S):
    T = S.assign(r=S.r_no, ask=S.ask_no, y=S.y_no, fee=S.fee_no); s = stat(T)
    if s: s['mean_spread_yes_plus_no_minus_1'] = round(float(S.spread.mean()), 4); s['mean_r_yes_same_legs'] = round(float(S.r.mean()), 4)
    return s
nores = {}
for dim in [None, ['rung'], ['tier'], ['rung', 'tier']]:
    groups = [('all', YN)] if dim is None else [('|'.join(map(str, k if isinstance(k, tuple) else (k,))), S) for k, S in YN.groupby(dim)]
    for k, S0 in groups:
        nores[('all' if dim is None else '/'.join(dim)) + ':' + k] = {w: stat_no(S0[sel]) for w, sel in (('primary', S0.win == 'primary'), ('early', (S0.win == 'primary') & (S0.half == 'early')),
                                                                     ('late', (S0.win == 'primary') & (S0.half == 'late')), ('barred_nov28_29', S0.win == 'barred'))}
OUT['no_side_same_tickets'] = nores
# --- difference 1+ depth minus 1+ top (game-clustered, paired by resampling games)
def diff(A, Bm):
    S = pd.concat([A.assign(g='a'), Bm.assign(g='b')]); games = S.game.unique()
    ga = A.groupby('game').r.agg(['sum', 'size']).reindex(games, fill_value=0); gb = Bm.groupby('game').r.agg(['sum', 'size']).reindex(games, fill_value=0)
    idx = rng.integers(0, len(games), (B, len(games)))
    d = ga['sum'].values[idx].sum(1) / ga['size'].values[idx].sum(1) - gb['sum'].values[idx].sum(1) / gb['size'].values[idx].sum(1)
    return dict(point=round(float(A.r.mean() - Bm.r.mean()), 4), ci95=[round(float(x), 4) for x in np.nanpercentile(d, [2.5, 97.5])])
Pm = Y[Y.win == 'primary']
OUT['diff_primary'] = {'1+ minus 2+': diff(Pm[Pm.rung == '1+'], Pm[Pm.rung == '2+']), 'depth minus top (all rungs)': diff(Pm[Pm.tier == 'depth'], Pm[Pm.tier == 'top']),
                       '1+depth minus 1+top': diff(Pm[(Pm.rung == '1+') & (Pm.tier == 'depth')], Pm[(Pm.rung == '1+') & (Pm.tier == 'top')])}
OUT['multiplicity_note'] = 'cells examined: rung(2) + tier(3) + scorer(3) + rung x tier(6) + rung x scorer(6) + NO-side cells; no correction applied; post-hoc winners are leads only'
json.dump(OUT, open(os.path.join(H, 'exp134_idea169_nhl_pts_depth_no_results.json'), 'w'), indent=1, default=str)
def ln(k, s):
    if not s: return f'{k:<44} n=0'
    return f"{k:<44} n={s['n']:>4} g={s['n_games']:>3} d={s['n_days']:>2} ask={s['mean_ask']:.3f} hit={s['hit']:.3f} r={s['mean_r']:+.4f} {s['ci95']} roi={s['roi']:+.3f} share={s.get('share_of_total_shortfall')} {s['idea56']}" + (f" spread={s['mean_spread_yes_plus_no_minus_1']} r_yes_same={s['mean_r_yes_same_legs']}" if 'mean_spread_yes_plus_no_minus_1' in s else '')
print(json.dumps({k: OUT[k] for k in ['ticker_parse', 'box', 'tier_coverage_yes_band_primary', 'no_side_coverage', 'diff_primary']}, default=str))
print(ln('repro', OUT['repro_exp131_primary_yes_.50-.65']))
for k, d in res.items():
    for w, s in d.items(): print(ln(f'YES {k} {w}', s))
for k, d in nores.items():
    for w, s in d.items(): print(ln(f'NO {k} {w}', s))
print(OUT['all_nhl_pts_yes_primary_ask_by_rung_tier'])
