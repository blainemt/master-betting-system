"""Run the preregistered historical-trend tests (see PREREG.md). Output: results/trend_results.csv + results/trend_results.json."""
import os, re, json, warnings, numpy as np, pandas as pd
warnings.filterwarnings('ignore'); np.seterr(all='ignore')
from math import erf, sqrt
H = os.path.dirname(os.path.abspath(__file__)); D = os.path.join(H, 'data'); R = os.path.join(H, 'results'); os.makedirs(R, exist_ok=True)
rng = np.random.default_rng(20261124)
def era(s, sport):
    if s <= 2014: return 'OLD'
    if s <= 2017: return 'BUFFER'
    if s <= 2024: return 'MODERN'
    if s == 2025: return 'HOLDOUT'
    return 'LIVE'
def key(x): return re.sub(r'[^a-z0-9]', '', str(x).lower())
NBA_TZ = {}
for tz, names in {-5: 'atlanta boston brooklyn newjersey charlotte cleveland detroit indiana miami newyork orlando philadelphia toronto washington atl bos bkn brk nj cha cle det ind mia ny nyk orl phi tor was wsh',
                  -6: 'chicago dallas houston memphis milwaukee minnesota neworleans oklahomacity sanantonio chi dal hou mem mil min no nop okc sa sas',
                  -7: 'denver phoenix utah den phx utah uta', -8: 'goldenstate laclippers lalakers portland sacramento seattle gs gsw lac lal por sac sea'}.items():
    for n in names.split(): NBA_TZ[n] = tz
def amer_p(a):
    a = np.asarray(a, float); return np.where(a < 0, -a / (-a + 100), 100 / (a + 100))
def payout(a):
    a = np.asarray(a, float); return np.where(a < 0, 100 / -a, a / 100)
def team_long(g):
    for c in ('spread', 'spread_open', 'total', 'total_open', 'hml', 'aml', 'hml_open', 'aml_open', 'over_odds', 'under_odds'):
        if c not in g: g[c] = np.nan
    h = pd.DataFrame(dict(gid=g.gid, season=g.season, date=g.date, team=g.home.map(key), opp=g.away.map(key), home=1, pf=g.hs, pa=g.as_, line=g.spread, ml=g.hml, oml=g.aml,
                          total=g.total, post=g.post, neutral=g.neutral, venue=g.home.map(key)))
    a = pd.DataFrame(dict(gid=g.gid, season=g.season, date=g.date, team=g.away.map(key), opp=g.home.map(key), home=0, pf=g.as_, pa=g.hs, line=-g.spread, ml=g.aml, oml=g.hml,
                          total=g.total, post=g.post, neutral=g.neutral, venue=g.home.map(key)))
    t = pd.concat([h, a]).sort_values(['team', 'season', 'date', 'gid']).reset_index(drop=True)
    t['margin'] = t.pf - t.pa; t['won'] = (t.margin > 0).astype(int)
    cm = t.margin + t.line; t['cover'] = np.where(t.line.isna(), np.nan, np.where(cm > 0, 1, np.where(cm < 0, 0, np.nan)))
    t['ou_diff'] = (t.pf + t.pa) - t.total
    gb = t.groupby(['team', 'season'], sort=False)
    t['gno'] = gb.cumcount() + 1
    for c in ('margin', 'won', 'cover', 'date', 'opp', 'line', 'ou_diff', 'venue', 'post'):
        t['prev_' + c] = gb[c].shift(1)
    t['rest'] = (t.date - t.prev_date).dt.days
    # streaks before the game
    def streak(col):
        out = np.zeros(len(t)); prev_key = None; run = 0
        vals = t[col].values; keys = list(zip(t.team.values, t.season.values))
        for i in range(len(t)):
            if keys[i] != prev_key: run = 0; prev_key = keys[i]
            out[i] = run
            v = vals[i]; run = run + 1 if v == 1 else 0
        return out
    t['win_streak'] = streak('won'); t['cover_streak'] = streak('cover')
    t['wins_before'] = gb.won.cumsum() - t.won; t['wpct'] = t.wins_before / (t.gno - 1).replace(0, np.nan)
    # last meeting vs same opponent this season
    t = t.sort_values(['team', 'opp', 'season', 'date']); gp = t.groupby(['team', 'opp', 'season'], sort=False)
    t['meet_no'] = gp.cumcount() + 1; t['prev_meet_won'] = gp.won.shift(1)
    t = t.sort_values(['team', 'season', 'date', 'gid']).reset_index(drop=True)
    o = t[['gid', 'team', 'wpct', 'rest']].rename(columns={'team': 'opp', 'wpct': 'owpct', 'rest': 'orest_raw'})
    t = t.merge(o, on=['gid', 'opp'], how='left').sort_values(['team', 'season', 'date', 'gid']).reset_index(drop=True)
    return t
def pick(t, mask, against=False):
    """one side per game; if both teams qualify the game is dropped"""
    s = t[mask.fillna(False).astype(bool)]
    s = s[~s.gid.duplicated(keep=False)]
    if against:
        sel = dict(zip(s.gid, s.team))
        s = t[t.gid.isin(sel.keys())]
        s = s[s.team.values != s.gid.map(sel).values]
    return s
def grade_ats(s, g):
    gg = g.set_index('gid')
    price = np.full(len(s), -110.0)
    if 'hso' in gg:
        hp = gg.loc[s.gid, 'hso'].values; ap = gg.loc[s.gid, 'aso'].values
        pr = np.where(s.home.values == 1, hp, ap); price = np.where(np.isnan(pr.astype(float)), -110.0, pr)
    w = s.cover.values; prof = np.where(np.isnan(w), 0.0, np.where(w == 1, payout(price), -1.0))
    clv = np.full(len(s), np.nan)
    if 'spread_open' in gg:
        so = gg.loc[s.gid, 'spread_open'].values.astype(float); team_open = np.where(s.home.values == 1, so, -so)
        clv = team_open - s.line.values
    other = np.where(np.isnan(w), 0.0, np.where(w == 0, payout(-110.0), -1.0))
    return pd.DataFrame(dict(gid=s.gid.values, season=s.season.values, win=w, profit=prof, profit_other=other, edge_obs=np.where(np.isnan(w), np.nan, w - 0.5), clv=clv, push=np.isnan(w).astype(int)))
def grade_ml(s, g):
    ok = s.ml.notna() & s.oml.notna() & (s.ml.abs() >= 100) & (s.oml.abs() >= 100); s = s[ok]
    p1, p2 = amer_p(s.ml.values), amer_p(s.oml.values); fair = p1 / (p1 + p2)
    w = (s.margin.values > 0).astype(float); w[s.margin.values == 0] = np.nan
    prof = np.where(np.isnan(w), 0.0, np.where(w == 1, payout(s.ml.values), -1.0))
    gg = g.set_index('gid'); clv = np.full(len(s), np.nan)
    if 'hml_open' in gg:
        ho = gg.loc[s.gid, 'hml_open'].values.astype(float); ao = gg.loc[s.gid, 'aml_open'].values.astype(float)
        to, oo = np.where(s.home.values == 1, ho, ao), np.where(s.home.values == 1, ao, ho)
        q1, q2 = amer_p(to), amer_p(oo); fo = q1 / (q1 + q2); clv = fair - fo
    other = np.where(np.isnan(w), 0.0, np.where(w == 0, payout(s.oml.values), -1.0))
    return pd.DataFrame(dict(gid=s.gid.values, season=s.season.values, win=w, profit=prof, profit_other=other, edge_obs=w - fair, clv=clv, push=np.isnan(w).astype(int)))
def grade_ou(g, mask, side):
    s = g[mask.fillna(False).astype(bool) & g.total.notna() & (g.total < 400) & (g.total > 0)]
    tot = s.hs + s.as_; diff = tot - s.total
    w = np.where(diff == 0, np.nan, ((diff > 0) if side == 'over' else (diff < 0)).astype(float))
    pr = (s.over_odds if side == 'over' else s.under_odds) if 'over_odds' in s else pd.Series(np.nan, index=s.index)
    pr = pr.astype(float); pr = np.where(pd.isna(pr) | (np.abs(pr) < 100) | (pr < -200) | (pr > 200), -110.0, pr)
    prof = np.where(np.isnan(w), 0.0, np.where(w == 1, payout(pr), -1.0))
    clv = np.full(len(s), np.nan)
    if 'total_open' in s: clv = ((s.total_open - s.total) if side == 'under' else (s.total - s.total_open)).values
    other = np.where(np.isnan(w), 0.0, np.where(w == 0, payout(-110.0), -1.0))
    return pd.DataFrame(dict(gid=s.gid.values, season=s.season.values, win=w, profit=prof, profit_other=other, edge_obs=np.where(np.isnan(w), np.nan, w - 0.5), clv=clv, push=np.isnan(w).astype(int)))
def pval(z): return 2 * (1 - 0.5 * (1 + erf(abs(z) / sqrt(2))))
def summarize(b):
    if 'clv' in b and b.clv.abs().max() > 1: b = b.assign(clv=b.clv.where(b.clv.abs() <= 7))  # points markets: drop parse-error moves > 7 pts
    e = b.edge_obs.dropna(); n = len(e)
    if n < 20: return dict(n=n)
    m = e.mean(); se = e.std(ddof=1) / sqrt(n); z = m / se if se > 0 else 0
    pr = b.profit.values; boots = [pr[rng.integers(0, len(pr), len(pr))].mean() for _ in range(500)]
    return dict(n=n, wins=int((b.win == 1).sum()), losses=int((b.win == 0).sum()), pushes=int(b.push.sum()), win_rate=float(b.win.dropna().mean()),
                edge=float(m), se=float(se), z=float(z), p=float(pval(z)), roi=float(pr.mean()), roi_lo=float(np.percentile(boots, 2.5)), roi_hi=float(np.percentile(boots, 97.5)),
                roi_other=float(b.profit_other.mean()), clv=float(b.clv.dropna().mean()) if b.clv.notna().sum() >= 20 else None, clv_n=int(b.clv.notna().sum()))

PAC = {'sea', 'sf', 'la', 'lar', 'lac', 'sd', 'oak', 'lv'}
EAST = {'ne', 'nyj', 'nyg', 'buf', 'mia', 'phi', 'pit', 'bal', 'was', 'cle', 'cin', 'det', 'atl', 'car', 'jax', 'tb', 'ind'}
def define(sport, g, t):
    """returns list of (trend_id, market, bets_df); claimed direction is the bet described"""
    out = []; reg = t.post == 0
    A = lambda tid, mask, against=False: out.append((tid, 'ats', grade_ats(pick(t, mask, against), g)))
    M = lambda tid, mask, against=False: out.append((tid, 'ml', grade_ml(pick(t, mask, against), g)))
    O = lambda tid, mask, side: out.append((tid, side, grade_ou(g, mask, side)))
    bigloss = {'nfl': 20, 'nba': 20, 'cfb': 28, 'cbb': 20, 'nhl': 4, 'mlb': 7}[sport]
    if sport == 'nfl':
        gx = g.set_index('gid'); wk = t.gid.map(gx.week); div = t.gid.map(gx.div_game); wd = t.gid.map(gx.weekday); gt = t.gid.map(gx.gametime)
        rest = np.where(t.home == 1, t.gid.map(gx.home_rest), t.gid.map(gx.away_rest)); orest = np.where(t.home == 1, t.gid.map(gx.away_rest), t.gid.map(gx.home_rest))
        thu_night = (g.weekday == 'Thursday') & (g.gametime >= '19:00') & ~((g.date.dt.month == 11) & (g.date.dt.day >= 22) & (g.date.dt.day <= 28))
        thu_t = t.gid.map(dict(zip(g.gid, thu_night)))
        A('NFL01', (t.home == 1) & (t.line > 0) & (t.neutral == 0))
        A('NFL02', (t.home == 1) & (t.line >= 7) & (t.neutral == 0))
        A('NFL03', (div == 1) & (t.line > 0))
        A('NFL04', reg & (pd.Series(rest) >= 13) & (pd.Series(orest) <= 8))
        A('NFL05', reg & ((pd.Series(rest) - pd.Series(orest)) >= 3))
        A('NFL06', reg & (thu_t == True) & (t.home == 1))
        outdoor = g.roof.isin(['outdoors', 'open'])
        O('NFL07', thu_night & (g.post == 0), 'under')
        A('NFL08', reg & (wd == 'Monday') & (t.home == 1))
        O('NFL09', outdoor & (g.wind >= 10), 'under')
        O('NFL10', outdoor & (g.wind >= 15), 'under')
        O('NFL11', outdoor & (g.week >= 13) & (g.post == 0) & (g.temp <= 40), 'under')
        A('NFL12', (t.prev_margin <= -bigloss))
        A('NFL13', (t.home == 0) & t.team.isin(PAC) & t.opp.isin(EAST) & (gt <= '13:05') & (t.neutral == 0), against=True)
        A('NFL14', reg & (t.home == 0) & (pd.Series(rest) <= 4), against=True)
        A('NFL15', reg & (t.meet_no == 2) & (t.prev_meet_won == 0))
        A('NFL16', (t.prev_won == 1) & (t.prev_line >= 7), against=True)
        A('NFL17', t.cover_streak >= 4, against=True)
        M('NFL19a', (t.ml >= 250))
        M('NFL19b', (t.ml <= -250))
        A('NFL20', reg & (wk >= 14) & (t.wpct <= 0.333) & (t.owpct >= 0.6), against=True)
        A('NFL21', (t.home == 1) & (t.neutral == 0))
        prev_div = t.assign(dv=div).groupby(['team', 'season']).dv.shift(1)
        A('NFL22', reg & (pd.Series(rest) >= 13) & (t.prev_won == 0) & (prev_div == 1), against=True)
        A('NFL25', (t.season.between(2007, 2021)) & ((t.gid.map(gx.spread_open) - t.gid.map(gx.spread)).abs() >= 2) &
          (np.where(t.home == 1, t.gid.map(gx.spread_open) - t.gid.map(gx.spread), t.gid.map(gx.spread) - t.gid.map(gx.spread_open)) >= 2))
    if sport in ('nba', 'nhl'):
        tz = t.venue.map(NBA_TZ); ptz = t.prev_venue.map(NBA_TZ)
        trest = t.rest.clip(upper=4)
        opp_rest = t.merge(t[['gid', 'team', 'rest']].rename(columns={'team': 'opp', 'rest': 'orest'}), on=['gid', 'opp'], how='left').orest.clip(upper=4).values
        t = t.assign(orest=opp_rest, trest=trest)
        # playoffs: ESPN post flag, else team game number > regular-season length (min team count) and previous game vs same opponent
        N = t.groupby('season').apply(lambda x: x.groupby('team').gno.max().mode().iloc[0])  # every non-playoff team plays exactly N
        post = (t.post == 1) | ((t.gno > t.season.map(N)) & (t.season != 2019))
        zig = post & (t.prev_opp == t.opp) & (t.prev_won == 0)
        P = 'NBA' if sport == 'nba' else 'NHL'
        if sport == 'nba':
            A('NBA01', ~post & (t.home == 1) & (t.line > 0) & (t.neutral == 0))
            A('NBA02', ~post & (t.home == 1) & (t.orest == 1) & (t.trest >= 2))
            A('NBA03', ~post & ((t.trest - t.orest) >= 2))
            A('NBA04', ~post & (t.home == 1) & t.team.isin(['denver', 'utah', 'den', 'uta']))
            A('NBA04b', ~post & (t.home == 1) & t.team.isin(['denver', 'utah', 'den', 'uta']) & (t.orest == 1))
            A('NBA05', (t.prev_margin <= -bigloss))
            A('NBA06', zig)
            A('NBA07', ~post & (t.meet_no >= 2) & (t.prev_meet_won == 0))
            A('NBA08', t.win_streak >= 8, against=True)
            A('NBA09', t.cover_streak >= 5, against=True)
            hi = t.groupby('gid').prev_ou_diff.min() >= 15
            O('NBA10', g.gid.map(hi).fillna(False) & (g.post == 0), 'under')
            O('NBA11', (g.date.dt.month.isin([3, 4])) & (g.post == 0), 'under')
            first = g.groupby('season').date.transform('min')
            O('NBA12', ((g.date - first).dt.days <= 30), 'under')
            M('NBA13a', ~post & (t.ml >= 300)); M('NBA13b', ~post & (t.ml <= -300))
            A('NBA14', t.win_streak >= 4, against=True)
            A('NBA15', t.line >= 10)
            A('NBA16', ~post & (t.home == 0) & (t.prev_venue.notna()) & ((tz - ptz) >= 2), against=True)
        else:
            M('NHL01', ~post & (t.home == 1) & (t.ml > 100))
            M('NHL02', ~post & (t.home == 1) & (t.orest == 1) & (t.trest >= 2))
            M('NHL03', zig)
            M('NHL04a', ~post & (t.ml >= 170)); M('NHL04b', ~post & (t.ml <= -200))
            M('NHL05', t.prev_margin <= -bigloss)
            M('NHL06', t.win_streak >= 5, against=True)
            b2b = t[t.trest == 1].gid.unique()
            O('NHL07', g.gid.isin(b2b), 'over')
    if sport == 'mlb':
        M('MLB01', (t.home == 1) & (t.ml > 100))
        M('MLB02a', t.ml >= 160); M('MLB02b', t.ml <= -200)
        M('MLB03', (t.home == 0) & (t.ml > 100) & (t.prev_won == 0))
        M('MLB04', t.win_streak >= 6, against=True)
        M('MLB05', t.prev_margin <= -bigloss)
        O('MLB07', g.total.notna(), 'under')
    if sport == 'cfb':
        A('CFB01', (t.home == 1) & (t.line > 0) & (t.neutral == 0))
        A('CFB02', t.line >= 21)
        A('CFB03', (t.prev_won == 1) & (t.prev_line >= 7), against=True)
        A('CFB04', t.prev_margin <= -bigloss)
        O('CFB05', g.date.dt.month == 11, 'under')
    if sport == 'cbb':
        A('CBB01', (t.home == 1) & (t.line > 0) & (t.neutral == 0))
        A('CBB02', t.line >= 15)
        O('CBB03', (g.neutral == 1) & (g.date.dt.month == 3), 'under')
        A('CBB04', t.prev_margin <= -bigloss)
        O('CBB05', g.date.dt.month == 12, 'under')
        A('CBB06', t.cover_streak >= 5, against=True)
    return out, t

def bh(p):
    p = np.asarray(p, float); n = len(p); o = np.argsort(p); q = np.empty(n)
    r = p[o] * n / (np.arange(n) + 1); q[o] = np.minimum.accumulate(r[::-1])[::-1]; return np.minimum(q, 1)
def by(p):
    n = len(p); return np.minimum(bh(p) * sum(1 / np.arange(1, n + 1)), 1)
def run(sports):
    rows = []
    for sp in sports:
        fn = os.path.join(D, f'games_{sp}.parquet')
        if not os.path.exists(fn): print('missing', sp); continue
        g = pd.read_parquet(fn)
        if sp in ('nba', 'nhl', 'mlb'):  # drop all-star / exhibition teams (< 20 games in a season, except the in-progress LIVE season)
            cnt = pd.concat([g[['season', 'home']].rename(columns={'home': 'tm'}), g[['season', 'away']].rename(columns={'away': 'tm'})]).value_counts()
            bad = {k for k, v in cnt.items() if v < 20 and k[0] < 2026}
            g = g[~g.apply(lambda r: (r.season, r.home) in bad or (r.season, r.away) in bad, axis=1)]
        t = team_long(g)
        defs, t = define(sp, g, t)
        for tid, mkt, b in defs:
            b = b.assign(era=b.season.map(lambda s: era(s, sp)))
            r = dict(trend_id=tid, sport=sp.upper(), market=mkt, seasons=f'{int(b.season.min()) if len(b) else ""}-{int(b.season.max()) if len(b) else ""}')
            for e in ('OLD', 'BUFFER', 'MODERN', 'HOLDOUT', 'LIVE'):
                for k, v in summarize(b[b.era == e]).items(): r[f'{e}_{k}'] = v
            if sp == 'nfl' and mkt == 'ml':  # ML from 2006 only
                pass
            rows.append(r); print(sp, tid, mkt, {e: r.get(f'{e}_n') for e in ('OLD', 'MODERN', 'HOLDOUT')}, flush=True)
    df = pd.DataFrame(rows)
    return df
CLAIM_SIGN = {'NFL19a': -1, 'NBA13a': -1, 'NHL04a': -1, 'MLB02a': -1}
def classify(df):
    df = df.copy()
    sg = df.trend_id.map(lambda x: CLAIM_SIGN.get(x, 1))
    df['claim_sign'] = sg
    m = df.MODERN_p.notna(); df.loc[m, 'MODERN_q'] = bh(df.loc[m, 'MODERN_p']); df.loc[m, 'MODERN_qBY'] = by(df.loc[m, 'MODERN_p'])
    o = df.OLD_p.notna(); df.loc[o, 'OLD_q'] = bh(df.loc[o, 'OLD_p'])
    d = m & o
    dz = (df.MODERN_edge - df.OLD_edge) / np.sqrt(df.MODERN_se ** 2 + df.OLD_se ** 2)
    df.loc[d, 'change_z'] = dz[d]; df.loc[d, 'change_p'] = [pval(z) for z in dz[d]]; df.loc[d, 'change_q'] = bh(df.loc[d, 'change_p'])
    def v(r):
        if pd.isna(r.get('MODERN_p')): return 'UNTESTABLE (no modern data)'
        if pd.isna(r.get('OLD_p')):
            base = 'MODERN-ONLY'
        else: base = None
        me, oe = r.MODERN_edge * r.claim_sign, r.get('OLD_edge', np.nan) * r.claim_sign
        if r.MODERN_q < 0.10: return ('PERSISTED' if me > 0 else 'REVERSED') + ('' if base is None and r.get('OLD_p', 1) < 0.05 and np.sign(oe) == np.sign(me) else ' (emerged)' if base is None else ' (modern-only)')
        if base: return 'NULL (modern-only data)'
        if r.OLD_p < 0.05 and oe > 0: return 'DECAYED'
        if r.OLD_p < 0.05 and oe < 0: return 'NULL (old era ran opposite to the claim; now ~0)'
        return 'NULL'
    df['verdict'] = df.apply(v, axis=1)
    def ho(r):
        if pd.isna(r.get('HOLDOUT_edge')) or pd.isna(r.get('MODERN_edge')): return ''
        return 'pass' if (np.sign(r.HOLDOUT_edge) == np.sign(r.MODERN_edge) and ((r.HOLDOUT_roi > 0) if r.MODERN_edge > 0 else (r.HOLDOUT_roi_other > 0))) else 'fail'
    df['holdout'] = df.apply(ho, axis=1)
    return df
if __name__ == '__main__':
    import sys
    sp = sys.argv[1:] or ['nfl', 'nba', 'nhl', 'mlb', 'cfb', 'cbb']
    df = classify(run(sp)); df.to_csv(os.path.join(R, 'trend_results.csv'), index=False)
    print(df.reindex(columns=['trend_id', 'OLD_n', 'OLD_win_rate', 'OLD_roi', 'MODERN_n', 'MODERN_win_rate', 'MODERN_roi', 'MODERN_q', 'HOLDOUT_n', 'HOLDOUT_roi', 'verdict', 'holdout']).to_string())
