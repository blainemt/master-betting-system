"""Rebuild goalie_features_cache/goalie_games_<season>.json from api-web boxscores (stats REST is HTTP 400 since Dec 17 2026).
Used 2026-12-30 after the 2024-25/2025-26 season files went missing from the git-ignored cache and the 2026-27 file was re-seeded with only the refresh window.
  python3 research/nhl/rebuild_goalie_season.py <season> <start YYYY-MM-DD> <end YYYY-MM-DD>
Completed regular-season games only (refresh_forward.completed_games + box_rows); merges with any existing rows by (gameId, playerId); atomic write."""
import sys,json,datetime
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import refresh_forward as R
season,a,b=sys.argv[1],datetime.date.fromisoformat(sys.argv[2]),datetime.date.fromisoformat(sys.argv[3])
comp={k:v for k,v in R.completed_games(a,b).items() if str(k)[:4]==season[:4]}
G,_=R.box_rows(comp)
f=R.C/f'goalie_games_{season}.json';old=json.load(open(f)) if f.exists() else []
m={R.key(r):r for r in old}
for r in G:m[R.key(r)]=r
rows=sorted(m.values(),key=lambda r:(int(r['gameId']),int(r['playerId'])))
R.atomic_json(rows,f)
print(season,'games',len(comp),'rows',len(rows),'max',max(r['gameDate'] for r in rows))
