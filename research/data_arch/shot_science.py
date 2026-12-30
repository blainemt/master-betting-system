"""NBA shot-zone matchup tracker (inspired by ParlayScience 'NBA Shot Science' cards).
For each team defense: opponent FG% allowed by zone vs league average (season aggregates from sportsdataverse nba_stats_shooting).
For each player: share of attempts by zone. Matchup score = sum over zones of player attempt share * (opp FG% allowed - league FG%).
Descriptive research feature only; not validated as an edge and not wired into placement.
NOTE: current-season (2027) aggregates are season-to-date as of download and include games on/after 2026-12-28,
so they must not be used to score holdout games retroactively.
Usage: python3 research/data_arch/shot_science.py [season]  -> research/data_arch/shot_science_<season>.csv
"""
import sys, duckdb, os, shutil
season = sys.argv[1] if len(sys.argv) > 1 else '2027'
RAW = 'data/lake/_raw/nba/shooting'
LAKE = 'data/lake/sport=nba'
for k in ['team_opp_shot_locations', 'player_shot_locations', 'team_shot_locations']:
    for s in range(2014, 2028):
        src = f'{RAW}/{k}_{s}.parquet'
        if os.path.exists(src):
            d = f'{LAKE}/table={k}/season={s}'
            os.makedirs(d, exist_ok=True)
            shutil.copyfile(src, f'{d}/part.parquet')
c = duckdb.connect()
Z = ['restricted_area', 'in_the_paint_non_ra', 'mid_range', 'corner_3', 'above_the_break_3']
d = c.sql(f"select * from '{RAW}/team_opp_shot_locations_{season}.parquet' where per_mode='totals'").df()
lg = {z: d[f'{z}_opp_fgm'].sum() / d[f'{z}_opp_fga'].sum() for z in Z}
rows = []
for _, r in d.iterrows():
    rec = {'team': r['team_abbreviation'] if 'team_abbreviation' in d.columns else r['team_name']}
    for z in Z:
        rec[f'{z}_opp_fg_pct'] = round(r[f'{z}_opp_fg_pct'], 3)
        rec[f'{z}_vs_league'] = round(r[f'{z}_opp_fg_pct'] - lg[z], 3)
        rec[f'{z}_opp_fga'] = r[f'{z}_opp_fga']
    rows.append(rec)
import csv
os.makedirs('research/data_arch', exist_ok=True)
with open(f'research/data_arch/shot_science_defense_{season}.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
# weakest defenses per zone
print('league zone FG%', {z: round(v, 3) for z, v in lg.items()})
for z in Z:
    top = sorted(rows, key=lambda x: -x[f'{z}_vs_league'])[:5]
    print(z, 'worst defenses:', [(t['team'], t[f'{z}_vs_league']) for t in top])
# player x defense matchup
p = c.sql(f"select * from '{RAW}/player_shot_locations_{season}.parquet' where per_mode='totals'").df()
out = []
for _, pr in p.iterrows():
    att = {z: pr[f'{z}_fga'] or 0 for z in Z}
    tot = sum(att.values())
    if tot < 5:
        continue
    for dr in rows:
        score = sum(att[z] / tot * dr[f'{z}_vs_league'] for z in Z)
        out.append({'player': pr['player_name'], 'player_team': pr['team_abbreviation'], 'fga_pg': round(tot, 1),
                    'defense': dr['team'], 'zone_matchup_score': round(score, 4)})
out.sort(key=lambda x: -x['zone_matchup_score'])
with open(f'research/data_arch/shot_science_matchups_{season}.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(out[0].keys())); w.writeheader(); w.writerows(out)
print('matchups', len(out))
