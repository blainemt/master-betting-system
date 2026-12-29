import sys,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3];sys.path[:0]=[str(ROOT/'models/v2/nfl'),str(ROOT/'models/v2/market'),str(ROOT)]
from v4_replay import panel,load_spec,np,core
f=panel();f=f[f.date=='2026-10-25'].copy();archive=json.load(open(ROOT/'data/predictions/nfl_2026-10-25.json'));rows=[]
for market,v in f.groupby('market'):
 m=load_spec(market);v=v.copy();v['dome']=0;means=m.mean(v)
 for i,r in enumerate(v.itertuples()):
  p=archive['players'].get(core.norm_name(r.player_display_name),{});target=p.get('markets',{}).get(market)
  if target:
   err=abs(float(target['mean'])-float(means[i]));rows.append(dict(player=r.player_display_name,market=market,team=r.team,error=err,passed=err<1e-8))
print('roof unknown hypothesis',len(rows),sum(r['passed'] for r in rows))
(ROOT/'research/loop_runs/gap_register_2026-10-30/M_ROOF_DIAGNOSIS.json').write_text(json.dumps(rows,indent=2))
