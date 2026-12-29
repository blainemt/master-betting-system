"""Export actual per-player future-slate sample sizes and projected exposure."""
import csv,json
from pathlib import Path
OUT=Path(__file__).resolve().parent
unique={}
for p in sorted(OUT.glob('candidates_*.json')):
 for r in json.loads(p.read_text())['candidates']:
  sport=p.name.split('_')[1]
  key=(sport,r['pid'],r['market'])
  unique.setdefault(key,dict(sport=sport,player=r['name'],pid=r['pid'],market=r['market'],team=r['team'],date=r['date'],
    n_current=r['n_current'],n_last=r['n_last'],n_career=r['n_career'],cold_start=r['cold_start'],
    projected_exposure=r['projected_exposure'],projected_snap_share=r['projected_snap_share']))
rows=list(unique.values())
with (OUT/'SAMPLE_SIZES.csv').open('w',newline='') as f:
 writer=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');writer.writeheader();writer.writerows(rows)
summary={}
for sport in ('nhl','nfl','cfb'):
 r=[x for x in rows if x['sport']==sport]
 summary[sport]=dict(player_markets=len(r),current_at_most_six=sum(x['n_current']<=6 for x in r),
                     last_season_available=sum(x['n_last']>0 for x in r),cold_start=sum(x['cold_start'] for x in r))
(OUT/'sample_size_summary.json').write_text(json.dumps(summary,indent=2))
print(summary)
