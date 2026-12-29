"""Independent sampled-manifest and player-file integrity checks (not source authentication)."""
import csv, gzip, json, collections
from pathlib import Path
P=Path(__file__).resolve().parent
manifest=collections.defaultdict(dict)
with gzip.open(P.parent/'round_4/nhl_2021_2025_slice.csv.gz','rt',newline='') as f:
 for row in csv.DictReader(f):
  y=int(row['season']);g=row['gid']
  if 2021<=y<=2025 and len(g)==10 and g.startswith(f'{y}02'):manifest[y][g]=row['game_date']
chosen=set()
for y, d in manifest.items():
 seq=sorted(d,key=lambda g:(d[g],g)); n=len(seq)
 old=set(seq if n<120 else (seq[i*(n-1)//119] for i in range(120))); remaining=[g for g in seq if g not in old]; chosen.update(remaining[i*(len(remaining)-1)//59] for i in range(60))
rows=[]
with gzip.open(P/'extra_players.csv.gz','rt',newline='') as f:
 rows=list(csv.DictReader(f))
seen=set();games=collections.defaultdict(list);duplicates=0;bad=[]
for r in rows:
 key=(r['game_id'],r['player_id']);duplicates+=key in seen;seen.add(key);games[r['game_id']].append(r)
 if r['game_id'] not in chosen or r['date']!=manifest[int(r['season'])].get(r['game_id']) or int(r['sog'])<0:bad.append(key)
issues=[]
for game,players in games.items():
 if set(x['home'] for x in players)!={'0','1'} or len(set(x['team_id'] for x in players))!=2:issues.append(game)
status=json.loads((P/'extra_collection.json').read_text());failure_ids={e['game'] for e in status['errors']}
out={'manifest_chosen':len(chosen),'valid_games':len(games),'rows':len(rows),'duplicate_game_player':duplicates,'bad_identity_rows':len(bad),'bad_team_games':len(issues),'zero_shot_skaters':sum(r['role'] in ('forwards','defense') and int(r['sog'])==0 for r in rows),'expected_games_match':set(games)==chosen-failure_ids,'counts_match_collection':len(games)==status['valid'] and len(rows)==status['rows'],'by_season':dict(collections.Counter(g[:4] for g in games)),'limitations':'Checks the retained extract and manifest only; it does not independently authenticate NHL responses, reconcile play-by-play, or rederive model and confidence intervals.'}
(P/'verification.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
assert not duplicates and not bad and not issues and out['expected_games_match'] and out['counts_match_collection']
