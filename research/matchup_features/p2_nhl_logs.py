"""NHL 2026-27 player-game log: public NHL stats API per-game TOI split (scratch_nhl_toi.csv.gz) joined with cached box
scores (data/raw/nhl_box, nhl_v2/box) for points/SOG. Output scratch_nhl_games.pkl (small)."""
import json, glob, os, pandas as pd
D = '/workspace/master-betting/research/matchup_features'; R = '/workspace/master-betting/data/raw'
t = pd.read_csv(f'{D}/scratch_nhl_toi.csv.gz')
box = {}
for f in glob.glob(f'{R}/nhl_box/*.json') + glob.glob(f'{R}/nhl_v2/box/*.json'):
    try: d = json.load(open(f))
    except Exception: continue
    for side in ('homeTeam', 'awayTeam'):
        for grp in ('forwards', 'defense'):
            for p in d.get('playerByGameStats', {}).get(side, {}).get(grp, []):
                box[(int(d['id']), int(p['playerId']))] = (p.get('points'), p.get('goals'), p.get('assists'), p.get('sog'), p.get('powerPlayGoals'))
b = pd.DataFrame([(k[0], k[1], *v) for k, v in box.items()], columns=['gameId', 'playerId', 'pts', 'g', 'a', 'sog', 'ppg'])
t = t.merge(b, on=['gameId', 'playerId'], how='left')
t['toi'] = t.timeOnIce / 60; t['ev'] = t.evTimeOnIce / 60; t['pp'] = t.ppTimeOnIce / 60
team_pp = t.groupby(['gameId', 'teamAbbrev']).pp.transform('max')  # top PP TOI on team ~ team PP time
t['pp_share'] = (t.pp / team_pp.where(team_pp > 0)).fillna(0)
t['fwd'] = t.positionCode.isin(['C', 'L', 'R']).astype(int)
t['ev_rank'] = t.groupby(['gameId', 'teamAbbrev', 'fwd']).ev.rank(ascending=False, method='first')
t = t.rename(columns={'gameDate': 'date', 'skaterFullName': 'name', 'teamAbbrev': 'team'})
t[['gameId', 'date', 'playerId', 'name', 'team', 'positionCode', 'fwd', 'toi', 'ev', 'pp', 'pp_share', 'ev_rank', 'pts', 'g', 'a', 'sog', 'ppg']].to_pickle(f'{D}/scratch_nhl_games.pkl')
print(len(t), t.gameId.nunique(), t.pts.notna().mean())
print(t[t.name == 'Luca Cagnoni'][['date', 'team', 'toi', 'ev', 'pp', 'pp_share', 'ev_rank', 'pts', 'sog']].tail(15).to_string())
