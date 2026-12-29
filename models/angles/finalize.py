"""Publish retained experiment results without repeating model evaluation."""
import json,sqlite3
from models.angles.harness import ROOT,SCHEMA

def run():
 path=ROOT/'models/angles/angles_results.json';r=json.loads(path.read_text())
 rename={'target_air_share':'target_share','snap_share_trend':'snap_share_level','minutes_role_change':'minutes_recent_level'}
 for row in r['rows']:
  name,test=row['angle'].split(':');row['angle']=(rename.get(name,name) if row['n'] else name)+':'+test
  if row['bh_pass'] and test=='incremental' and row['effect'] is not None and row['effect']<=0:
   row['verdict']='rejected';row['notes']+=' Significant worsening, not eligible for holdout promotion.'
  if name in rename and row['n']:row['notes']+=' Exact tested variable: '+rename[name]+'. No claim to test air-yards share, snap trend, or role delta.'
 r['coverage_notes']=['Target-share and recent snap-share levels are tested separately from requested air-yards share / snap trend, which remain untested.','Pace is tested as a continuous prior matchup delta, positional defense as a continuous shrunk rate, not a tier search.','No held-out market line movement history: captured quotes begin in October 2026, after CV and final seasons.','Referee assignments have no archived pregame availability evidence. Weather observations are not timestamped forecasts.','No historical teammate-out or goalie-confirmation publication timestamps: untestable under strict contract.','NBA chosen-model absence features already contain the v3 appearance-derived availability caveat; new results inherit that limitation.']
 for lg,mk in sorted({(x['league'],x['market']) for x in r['rows']}):
  for name in ['target_air_share','snap_share_trend','minutes_role_change']:
   for test in ['incremental','residual']:
    if any(x['league']==lg and x['market']==mk and x['angle']==name+':'+test for x in r['rows']):continue
    old=next(x for x in r['rows'] if x['league']==lg and x['market']==mk);row={k:None for k in old};row.update(tested_at=r['generated'],league=lg,market=mk,angle=name+':'+test,n=0,bh_pass=False,holdout_confirmed=False,verdict='untestable',notes='Exact requested variable not tested in frozen experiment; related level feature separately labelled. No post-holdout expansion of the search.');r['rows'].append(row)
 path.write_text(json.dumps(r,indent=2,allow_nan=False))
 with sqlite3.connect(ROOT/'data/master.db') as c:
  c.execute(SCHEMA)
  for row in r['rows']:
   for old,new in rename.items():
    if row['angle'].startswith(new+':'):c.execute('DELETE FROM angles WHERE league=? AND market=? AND angle=?',(row['league'],row['market'],row['angle'].replace(new,old,1)))
   keys=list(row);found=c.execute('SELECT id FROM angles WHERE league=? AND market=? AND angle=?',(row['league'],row['market'],row['angle'])).fetchone()
   if found:c.execute('UPDATE angles SET '+','.join(k+'=?' for k in keys)+' WHERE id=?',[row[k] for k in keys]+[found[0]])
   else:c.execute(f"INSERT INTO angles({','.join(keys)}) VALUES({','.join('?' for _ in keys)})",[row[k] for k in keys])
 p=ROOT/'research/NEGATIVE_RESULTS.md';text=p.read_text().split('\n<!-- Frozen angles final audit;')[0];text+='\n<!-- Frozen angles final audit; supersedes preliminary angle rows above. -->\n\n| Date | Market | Idea tested | Result | Verdict |\n|---|---|---|---|---|\n'
 kept='# Kept angles\n\nPositive CV incremental loss improvement after global BH q=.10 and frozen 2025 confirmation. The final season was previously examined in v2/v3; this is not fresh blind evidence. v4 joint corrections shipped only after a positive paired date-clustered 95% CI.\n\n| Date | League / market | Angle | Evidence |\n|---|---|---|---|\n'
 for row in r['rows']:
  tag=f"{row['league']} {row['market']} {row['angle']}";line=f"| {r['generated'][:10]} | {row['league']} {row['market']} | {tag} | n={row['n']}; p={row['p_value']}; BH={row['bh_pass']}; {row['notes']} | {row['verdict']} |\n"
  if row['verdict']=='kept':kept+=f"| {r['generated'][:10]} | {row['league']} {row['market']} | {row['angle']} | {row['notes']} |\n"
  else:text+=line
 p.write_text(text);(ROOT/'research/KEPT_ANGLES.md').write_text(kept)
if __name__=='__main__':run()
