"""Families 2 and 3 (strictly pre-game).
Family 2: blowout-spread minutes truncation. Pregame spread/total from ESPN core odds (free, cache/espn.jsonl):
  median across pregame sportsbook providers (excludes '- Live Odds' feeds and model providers id>=1000).
Family 3: defender/scheme/shot-profile + referee foul rates. Opponent allowed rates are rolling over the
  opponent's previous 15 games in the same season (shift 1, shrunk to league with k=8 pseudo-games);
  player shot profile over his previous 15 appearances; referee crew foul rate = mean over the crew of each ref's
  prior-game average (fouls+FTA, games strictly before the target date, shrunk k=15).
Output: cache/f23_player_game.parquet keyed by (gid, pid) and cache/game_lines.parquet.
"""
import pandas as pd, numpy as np, os, json
H = os.path.dirname(os.path.abspath(__file__)); C = os.path.join(H, 'cache')
def lines():
    rows = []
    for l in open(os.path.join(C, 'espn.jsonl')):
        r = json.loads(l); od = [o for o in r.get('odds', []) if o.get('prov') and 'live' not in o['prov'].lower()
                                 and str(o.get('pid', '0')).isdigit() and int(o['pid']) < 1000]
        sp = [o['spread'] for o in od if isinstance(o.get('spread'), (int, float))]
        to = [o['total'] for o in od if isinstance(o.get('total'), (int, float)) and o['total'] > 150]
        rows.append(dict(gid=r['gid'], home=r.get('home'), spread_home=np.median(sp) if sp else np.nan,
                         total=np.median(to) if to else np.nan, n_prov=len(od)))
    return pd.DataFrame(rows)
def roll(df, key, cols, n=15, k=8, season='season'):
    df = df.sort_values([key, 'date', 'gid']).copy()
    out = {}
    for c in cols:
        s = df.groupby([key, season])[c].transform(lambda x: x.shift(1).rolling(n, min_periods=1).sum())
        out[c] = s
    cnt = df.groupby([key, season])[cols[0]].transform(lambda x: x.shift(1).rolling(n, min_periods=1).count())
    return df, pd.DataFrame(out), cnt.fillna(0)
def main():
    tg = pd.read_pickle('/workspace/master-betting/data/nba_factors/team_games.pkl')
    tg = tg[tg.season.isin([2023, 2024, 2025])].copy(); tg['gid'] = tg.gid.astype(str)
    pf = pd.read_pickle('/workspace/master-betting/data/nba_factors/player_features.pkl')
    pf = pf[pf.season.isin([2023, 2024, 2025])].copy(); pf['gid'] = pf.gid.astype(str); pf['pid'] = pf.pid.astype(str)
    L = lines(); L.to_parquet(os.path.join(C, 'game_lines.parquet'))
    # shots per team-game and player-game
    T = []; P = []; F = []
    for l in open(os.path.join(C, 'espn.jsonl')):
        r = json.loads(l)
        for ab, z in (r.get('team') or {}).items(): T.append(dict(gid=r['gid'], team=ab, **z))
        for aid, z in (r.get('player') or {}).items(): P.append(dict(gid=r['gid'], pid=aid, **{k: v for k, v in z.items() if k != 'team'}))
        for kk, v in (r.get('fouls') or {}).items():
            ab, per = kk.split('|'); F.append(dict(gid=r['gid'], team=ab, fouls_pbp=v))
    T = pd.DataFrame(T).fillna(0); P = pd.DataFrame(P).fillna(0)
    F = pd.DataFrame(F).groupby(['gid', 'team'], as_index=False).fouls_pbp.sum()
    zc = [c for c in T.columns if c.endswith('_a') or c.endswith('_m')]
    tg = tg.merge(T, on=['gid', 'team'], how='left')
    print('team shot coverage', tg.rim_a.notna().mean())
    # what the opponent of team X did = allowed by X. Build 'allowed' rows: for team X game g, stats of opponent.
    opp = tg[['gid', 'team'] + zc + ['fga', 'fgm', 'tpa', 'tpm', 'fta', 'oreb', 'dreb', 'pf', 'ast', 'poss']].rename(columns=lambda c: c if c in ('gid',) else 'a_' + c)
    A = tg[['gid', 'team', 'date', 'season', 'opp', 'oreb', 'dreb', 'fga', 'fgm', 'pf', 'fta']].merge(opp, left_on=['gid', 'opp'], right_on=['gid', 'a_team'])
    A['a_miss'] = A.a_fga - A.a_fgm
    A['own_miss'] = A.fga - A.fgm
    cols = ['a_rim_a', 'a_rim_m', 'a_z3_a', 'a_z3_m', 'a_fga', 'a_fta', 'a_oreb', 'a_dreb', 'a_ast', 'a_fgm', 'a_poss', 'pf', 'fta', 'dreb', 'oreb', 'a_miss', 'own_miss', 'a_s2_a', 'a_l2_a']
    for c in cols:
        if c not in A: A[c] = 0.0
    A, S, cnt = roll(A, 'team', cols)
    lg = A.groupby('season')[cols].transform('mean')  # league per-game mean by season (level only; used as shrink target)
    k = 8.0
    sm = {c: (S[c] + k * lg[c]) / (cnt + k) for c in cols}
    D = A[['gid', 'team', 'season', 'date']].copy()
    D['def_rim_rate'] = sm['a_rim_a'] / sm['a_fga']; D['def_rim_fg'] = sm['a_rim_m'] / sm['a_rim_a']
    D['def_3pa_rate'] = sm['a_z3_a'] / sm['a_fga']; D['def_3p_fg'] = sm['a_z3_m'] / sm['a_z3_a']
    D['def_mid_rate'] = (sm['a_s2_a'] + sm['a_l2_a']) / sm['a_fga']
    D['def_fta_rate'] = sm['a_fta'] / sm['a_fga']; D['def_pf_pg'] = sm['pf']
    D['def_dreb_pct'] = sm['dreb'] / (sm['dreb'] + sm['a_oreb'])   # how well this team secures its defensive boards
    D['def_oreb_pct'] = sm['oreb'] / (sm['oreb'] + sm['a_dreb'])   # this team's own offensive rebounding
    D['def_ast_per_fgm'] = sm['a_ast'] / sm['a_fgm']
    D['off_miss_pg'] = sm['own_miss']                               # misses this team generates (rebound chances for opponent)
    D['def_poss'] = sm['a_poss']
    # season-to-date league means for de-meaning (strictly prior: expanding mean over all teams' earlier dates)
    feat = [c for c in D.columns if c.startswith('def_') or c == 'off_miss_pg']
    D = D.sort_values('date')
    for c in feat:
        dm = D.groupby(['season', 'date'])[c].mean()
        prior = dm.groupby(level=0).transform(lambda s: s.shift(1).expanding().mean())
        D = D.merge(prior.rename(c + '_lg').reset_index(), on=['season', 'date'], how='left')
        D[c + '_dev'] = D[c] - D[c + '_lg']
    # referee crew
    of = pd.read_pickle('/workspace/master-betting/data/nba_factors/officials.pkl'); of['gid'] = of.gid.astype(str)
    gt = tg.groupby('gid').agg(date=('date', 'first'), season=('season', 'first'), g_pf=('pf', 'sum'), g_fta=('fta', 'sum')).reset_index()
    R = of.explode('officials').rename(columns={'officials': 'ref'}).merge(gt, on='gid')
    R = R.sort_values(['ref', 'date'])
    for c in ('g_pf', 'g_fta'):
        R[c + '_s'] = R.groupby('ref')[c].transform(lambda x: x.shift(1).cumsum()).fillna(0)
    R['n_s'] = R.groupby('ref').cumcount()
    # shrink toward expanding league mean as of date
    lgm = gt.sort_values('date').set_index('date')[['g_pf', 'g_fta']].expanding().mean().groupby(level=0).last().shift(1)
    R = R.merge(lgm.rename(columns={'g_pf': 'lg_pf', 'g_fta': 'lg_fta'}).reset_index(), on='date', how='left')
    kk = 15.0
    R['ref_pf'] = (R.g_pf_s + kk * R.lg_pf) / (R.n_s + kk) - R.lg_pf
    R['ref_fta'] = (R.g_fta_s + kk * R.lg_fta) / (R.n_s + kk) - R.lg_fta
    RC = R.groupby('gid')[['ref_pf', 'ref_fta']].mean().reset_index()
    # player shot profile, prior 15 appearances (all seasons; profile is player-level)
    pz = pf[['gid', 'pid', 'date', 'season', 'team', 'fga', 'fta', 'tpa', 'oreb', 'dreb', 'reb', 'ast', 'min', 'starter']].merge(P, on=['gid', 'pid'], how='left')
    pz = pz.sort_values(['pid', 'date'])
    for c in ['rim_a', 'z3_a', 'fga', 'fta', 'tpa', 'oreb', 'dreb', 'min', 'starter']:
        if c not in pz: pz[c] = 0.0
        pz['p15_' + c] = pz.groupby('pid')[c].transform(lambda x: x.shift(1).rolling(15, min_periods=3).sum())
    pz['starter_rate10'] = pz.groupby('pid')['starter'].transform(lambda x: x.shift(1).rolling(10, min_periods=3).mean())
    pz['p_rim_share'] = pz.p15_rim_a / pz.p15_fga.replace(0, np.nan)
    pz['p_3pa_share'] = pz.p15_tpa / pz.p15_fga.replace(0, np.nan)
    pz['p_fta_rate'] = pz.p15_fta / pz.p15_fga.replace(0, np.nan)
    pz['p_oreb_pm'] = pz.p15_oreb / pz.p15_min.replace(0, np.nan)
    pz['p_dreb_pm'] = pz.p15_dreb / pz.p15_min.replace(0, np.nan)
    X = pz[['gid', 'pid', 'team', 'starter_rate10', 'p_rim_share', 'p_3pa_share', 'p_fta_rate', 'p_oreb_pm', 'p_dreb_pm']]
    X = X.merge(tg[['gid', 'team', 'opp', 'home']], on=['gid', 'team'], how='left')
    Dd = D[['gid', 'team'] + [c + '_dev' for c in feat]]
    X = X.merge(Dd.rename(columns={'team': 'opp'}), on=['gid', 'opp'], how='left')  # opponent's defensive profile
    own = D[['gid', 'team', 'def_oreb_pct_dev', 'off_miss_pg_dev']].rename(columns={'def_oreb_pct_dev': 'own_oreb_pct_dev', 'off_miss_pg_dev': 'own_miss_pg_dev'})
    X = X.merge(own, on=['gid', 'team'], how='left')
    X = X.merge(RC, on='gid', how='left')
    X = X.merge(L[['gid', 'home', 'spread_home', 'total']].rename(columns={'home': 'home_abbr'}), on='gid', how='left')
    X['team_spread'] = np.where(X.team == X.home_abbr, X.spread_home, -X.spread_home)
    X.to_parquet(os.path.join(C, 'f23_player_game.parquet'))
    print(X.shape); print(X.describe().T[['count', 'mean', 'std']].to_string())
if __name__ == '__main__': main()
