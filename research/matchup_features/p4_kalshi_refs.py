"""NHL referee-crew index (as-of, strictly prior games) for the Kalshi-leg context test.
Source: research/context/ref_history/nhl_games_refs_asof.csv (crew_pp_opp, crew_pim, crew_ppg computed from prior games only, in gid order;
its `date` column is a 2026-12-31 placeholder for late-2026 games, so the real date/teams come from scratch_nhl_toi.csv.gz by gameId).
Output: scratch_p4_nhl_refidx.pkl keyed by gid (NHL gameId)."""
import pandas as pd
R = '/workspace/master-betting/research/context/ref_history'
D = '/workspace/master-betting/research/matchup_features'
a = pd.read_csv(f'{R}/nhl_games_refs_asof.csv', dtype={'gid': str})
t = pd.read_csv(f'{D}/scratch_nhl_toi.csv.gz', usecols=['gameId', 'gameDate', 'teamAbbrev', 'opponentTeamAbbrev', 'homeRoad'])
t['gameId'] = t.gameId.astype(str)
h = t[t.homeRoad == 'H'].drop_duplicates('gameId').rename(columns={'teamAbbrev': 'home', 'opponentTeamAbbrev': 'away'})
m = a.merge(h[['gameId', 'gameDate', 'home', 'away']], left_on='gid', right_on='gameId', how='inner')
m = m[['gid', 'gameDate', 'home', 'away', 'refs', 'crew_pp_opp', 'crew_pim', 'crew_ppg']]
m.to_pickle(f'{D}/scratch_p4_nhl_refidx.pkl')
print(len(a), 'ref rows;', len(m), 'with schedule match;', m.gameDate.min(), m.gameDate.max())
x = m[m.gameDate >= '2026-10-01']; print('2026-27:', len(x), 'crew idx non-null', x.crew_pp_opp.notna().sum(), x.gameDate.max())
