# FBQ-887 work builder: master NHL games table with starters, as-of goalie share,
# quality, team form features. Strict as-of (state updated after each game).
import json, numpy as np, pandas as pd

B = 'research/runpod_gpu/batch19_build/data/'
OUT = 'research/freebuff_runs/fbq887_work/'

# ---- nhl_games ----
g = pd.read_parquet(B + 'nhl_games.parquet')
g['gid'] = g['gid'].astype(str)
g['season'] = g['gid'].str[:4].astype(int)
g['total'] = g['away_score'] + g['home_score']
g['date'] = g['date'].astype(str)
box_pre = pd.read_pickle(OUT + 'box_dec.pkl')
have = set(g['gid'])
extra = []
for _, r in box_pre.iterrows():
    if str(r['gid']) not in have:
        extra.append({'sport': 'NHL', 'gid': str(r['gid']), 'date': r['date'], 'start_utc': r['start'],
                      'away': r['awayTeam_team'], 'home': r['homeTeam_team'],
                      'away_score': r['awayTeam_score'], 'home_score': r['homeTeam_score'],
                      'src': 'box_2026', 'state': 'FINAL'})
if extra:
    g = pd.concat([g, pd.DataFrame(extra)], ignore_index=True)
    g['season'] = g['gid'].str[:4].astype(int)
    g['total'] = g['away_score'] + g['home_score']
    g['date'] = g['date'].astype(str)
g = g.sort_values(['date', 'gid']).reset_index(drop=True)

# ---- goalie_games starters ----
gg = pd.DataFrame([json.loads(l) for l in open('research/claude_architect/reports/CLA-060_scripts/goalie_games.jsonl')])
gg['gid'] = gg['gid'].astype(str)
st = gg[gg['gs'] == 1][['s', 'gid', 'd', 'id', 'n', 't', 'ga', 'sa']].rename(
    columns={'s': 'season', 'd': 'date', 't': 'team'}).copy()
st['date'] = st['date'].astype(str)

# extend 2026 season with Dec 23-27 box starters (scores available in box)
box = pd.read_pickle(OUT + 'box_dec.pkl')
ext = []
for _, r in box.iterrows():
    for side in ['awayTeam', 'homeTeam']:
        ext.append({'season': 2026, 'gid': str(r['gid']), 'date': r['date'], 'id': r[side + '_pid'],
                    'n': r[side + '_goalie'], 'team': r[side + '_team'], 'ga': r[side + '_ga'], 'sa': r[side + '_sa']})
st = pd.concat([st, pd.DataFrame(ext)], ignore_index=True).drop_duplicates(['gid', 'team'])
st['id'] = pd.to_numeric(st['id'], errors='coerce').astype('Int64')
st = st.merge(g[['gid', 'away', 'home', 'away_score', 'home_score', 'total', 'start_utc', 'date']].rename(
    columns={'date': 'gdate'}), on='gid', how='left')
st['opp'] = np.where(st['team'] == st['away'], st['home'], st['away'])
st['gf'] = np.where(st['team'] == st['away'], st['away_score'], st['home_score'])
st['ga_g'] = np.where(st['team'] == st['away'], st['home_score'], st['away_score'])
st['side'] = np.where(st['team'] == st['away'], 'away', 'home')

# state
prior_starts = {}   # (season, team) -> {pid: starts}
last_start = {}     # (season, team) -> {pid: order_index}
goalie_sa = {}      # pid -> total sa over prior rows in log
goalie_ga = {}
league = {'sa': 0.0, 'ga': 0.0}
team_hist = {}      # (season, team) -> list of dicts
team_order = {}
team_game_sa = st.groupby('gid')['sa'].sum()  # fallback

recs = []
order = 0
for gid, sub in st.groupby('gid', sort=False):
    # sub has both team starters for the game
    if len(sub) < 2:
        continue
    # capture pre-game state for both sides
    info = []
    for _, r in sub.iterrows():
        key = (r['season'], r['team'])
        cnt = prior_starts.get(key, {})
        n_team = sum(cnt.values())
        pid = r['id']
        s_prior = cnt.get(pid, 0)
        mx = max(cnt.values()) if cnt else 0
        n1 = None
        if cnt:
            lst = last_start.get(key, {})
            top = mx
            cands = [p for p, c in cnt.items() if c == top]
            n1 = max(cands, key=lambda p: lst.get(p, -1))
        lg = league['ga'] / league['sa'] if league['sa'] > 0 else 0.10
        psa = goalie_sa.get(pid, 0.0); pga = goalie_ga.get(pid, 0.0)
        q = (pga + 600 * lg) / (psa + 600) if (psa + pga) > 0 else lg
        share_tg = s_prior / n_team if n_team > 0 else np.nan
        share_mx = s_prior / mx if mx > 0 else np.nan
        isn1 = (1 if (n1 is not None and pid == n1) else (0 if n1 is not None else np.nan))
        hist = team_hist.get(key, [])
        l5 = hist[-5:]
        opp = r['opp']
        # shots: own goalie sa (shots against); team shots for = opp goalie sa in game (not previous)
        sf5 = np.mean([h['sf'] for h in l5]) if l5 else np.nan
        sa5 = np.mean([h['sa'] for h in l5]) if l5 else np.nan
        gf5 = np.mean([h['gf'] for h in l5]) if l5 else np.nan
        ga5 = np.mean([h['ga'] for h in l5]) if l5 else np.nan
        rest = (pd.Timestamp(r['date']) - pd.Timestamp(hist[-1]['date'])).days if hist else np.nan
        b2b = 1 if (hist and rest == 1) else 0
        info.append(dict(gid=gid, season=r['season'], date=r['date'], team=r['team'], opp=opp, side=r['side'],
                         pid=pid, goalie=r['n'], s_prior=s_prior, team_games_prior=n_team,
                         share_teamgames=share_tg, share_max=share_mx, isn1=isn1, q=q,
                         gf5=gf5, ga5=ga5, sf5=sf5, sa5=sa5, rest=rest, b2b=b2b,
                         own_sa=r['sa'], own_ga=r['ga'], gf=r['gf'], ga_g=r['ga_g']))
    # shots for in game = opponent goalie's shots against (sa); shots against = own goalie sa
    # (goalie_games has starter sa; relief goalie shots not included)
    info[0]['game_sf'] = info[1]['own_sa']
    info[1]['game_sf'] = info[0]['own_sa']
    info[0]['game_sa'] = info[0]['own_sa']
    info[1]['game_sa'] = info[1]['own_sa']
    for rec in info:
        recs.append(rec)
    # update state after game
    order += 1
    for rec in info:
        key = (rec['season'], rec['team'])
        cnt = prior_starts.setdefault(key, {})
        cnt[rec['pid']] = cnt.get(rec['pid'], 0) + 1
        last_start.setdefault(key, {})[rec['pid']] = order
        if not pd.isna(rec['own_sa']):
            goalie_sa[rec['pid']] = goalie_sa.get(rec['pid'], 0.0) + float(rec['own_sa'])
            goalie_ga[rec['pid']] = goalie_ga.get(rec['pid'], 0.0) + float(rec['own_ga'])
            league['sa'] += float(rec['own_sa'])
            league['ga'] += float(rec['own_ga'])
        team_hist.setdefault(key, []).append(dict(date=rec['date'], gf=rec['gf'], ga=rec['ga_g'],
                                                  sf=rec['game_sf'], sa=rec['game_sa']))

ss = pd.DataFrame(recs)
# one row per game: side split
away = ss[ss['side'] == 'away']
home = ss[ss['side'] == 'home']
pref = ['goalie', 'share_teamgames', 'share_max', 'isn1', 'q', 'gf5', 'ga5', 'sf5', 'sa5', 'rest',
        'b2b', 'team_games_prior', 's_prior', 'pid']
def sides(df, p):
    d = df[['gid', 'team'] + pref].copy()
    d.columns = ['gid'] + [p + c for c in ['team'] + pref]
    return d
a = sides(away, 'a_'); h = sides(home, 'h_')
m = g.merge(a, on='gid', how='left').merge(h, on='gid', how='left')
for s in ['a_', 'h_']:
    m[s + 'backup_sharemax'] = (m[s + 'share_max'] < 0.5) & (m[s + 'team_games_prior'] >= 5)
    m[s + 'backup_tg'] = (m[s + 'share_teamgames'] < 0.5) & (m[s + 'team_games_prior'] >= 5)
    m[s + 'isn1_clean'] = (m[s + 'isn1'] == 1)
m['n_backup_sharemax'] = m['a_backup_sharemax'].astype(int) + m['h_backup_sharemax'].astype(int)
m['n_backup_tg'] = m['a_backup_tg'].astype(int) + m['h_backup_tg'].astype(int)
m['n_notn1'] = (1 - m['a_isn1_clean'].astype(int)) + (1 - m['h_isn1_clean'].astype(int))
m['b2b_any'] = np.nanmax(np.vstack([m['a_b2b'].fillna(0), m['h_b2b'].fillna(0)]), axis=0)
m['rest_diff'] = m['h_rest'] - m['a_rest']
m['pace5'] = (m['a_sf5'] + m['a_sa5'] + m['h_sf5'] + m['h_sa5']) / 2.0
m['goals5'] = m['a_gf5'] + m['a_ga5'] + m['h_gf5'] + m['h_ga5']
m['qsum'] = m['a_q'] + m['h_q']
m['shots5_sum'] = m['a_sf5'] + m['a_sa5'] + m['h_sf5'] + m['h_sa5']
# hidden-luck residual: prior-5 goals minus league-rate * prior-5 shots (both teams summed)
m['luck5'] = m['goals5'] - 0.098 * m['shots5_sum']
m.to_pickle(OUT + 'master_games.pkl')
print('master games', m.shape)
print(m['season'].value_counts().to_dict())
print('n_backup_sharemax', m['n_backup_sharemax'].value_counts().to_dict())
print('n_backup_tg', m['n_backup_tg'].value_counts().to_dict())
print('n_notn1', m['n_notn1'].value_counts().to_dict())
print('missing goalie (2026-12)', m[(m['date'] >= '2026-12-01') & (m['date'] <= '2026-12-27')]['a_goalie'].isna().sum())
print('backup sharemax by season', m.groupby('season')['n_backup_sharemax'].value_counts().to_dict())
