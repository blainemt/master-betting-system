"""Descriptive market disagreement by tier; observational, never a selector promotion."""
import sys,json,math
from pathlib import Path
from collections import defaultdict
import numpy as np
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'scripts'))
from engine.matchup.calib_cells import consensus,tier
from matchup_C_report import pct,coverage
from matchup_C_evaluate import descriptive
OUT=ROOT/'research/loop_runs/matchup_2026-10-30'

def clustered_difference(a,b):
 games=sorted({(r['league'],r['event_id']) for r in a+b})
 if not a or not b:return None
 index={g:i for i,g in enumerate(games)};z=np.zeros((len(games),4))
 for offset,rs in [(0,a),(2,b)]:
  for r in rs:z[index[(r['league'],r['event_id'])],offset:offset+2]+=[r['y'],1]
 draw=np.random.default_rng(103031).integers(0,len(games),(5000,len(games)));tot=z[draw].sum(axis=1);ok=(tot[:,1]>0)&(tot[:,3]>0)
 samples=tot[ok,0]/tot[ok,1]-tot[ok,2]/tot[ok,3]
 return dict(delta=sum(r['y'] for r in a)/len(a)-sum(r['y'] for r in b)/len(b),ci95=np.quantile(samples,[.025,.975]).tolist() if len(samples) else None,draws=5000,valid_draws=int(ok.sum()),games=len(games))

def main():
 rows=[r for r in json.loads((OUT/'C_ROWS.json').read_text()) if r['route']=='pick_log']
 eligible=[]
 for r in rows:
  try:qs=json.loads(r.get('book_prices') or '[]')
  except (TypeError,ValueError):qs=[]
  r.update(consensus(qs,r));r.pop('book_prices',None)
  if r['sharp'] is not None and r['soft'] is not None:eligible.append(r)
 results={};md=['# C sharp/soft disagreement diagnostics','', 'Observational full-panel diagnostics on historical saved model contracts; no fitted/causal edge or current-live certification. Sharp=Pinnacle/FanDuel labels only; soft=median of>=2 other two-sided books at the same half strike and matching timestamps<=capture, <=6h old. Distinct labels are not proof of independent price discovery.','', 'Signal A is the preregistered relative proxy: (p−.5)×(sharp−soft)>0. Signal B strictly requires selected-side model>.5, sharp>.5 and soft<.5; it directly tests the proposed direction disagreement with the soft no-vig reference. Dabble fixed payout is not a .5 probability: the soft book reference is not Dabble/PrizePicks. These full-panel hit comparisons are descriptive extensions, not a prospective selector test.','', '| Sport / side / tier / signal | Signal n/games/dates | Model / hit / Wilson95% | Other n/games/dates | Other model / hit | Hit difference game95% CI |','|---|---|---|---|---|---|']
 for lg in ('nba','nhl','nfl','cfb'):
  for side in ('over','under'):
   for t in ('60-70','70-85','85+'):
    rs=[r for r in eligible if r['league']==lg and r['side']==side and tier(r['p'])==t]
    for signal in ('relative','strict'):
     def yes(r):return (r['p']-.5)*(r['sharp']-r['soft'])>0 if signal=='relative' else r['p']>.5 and r['sharp']>.5 and r['soft']<.5
     a=[r for r in rs if yes(r)];b=[r for r in rs if not yes(r)];sa=descriptive(a);sb=descriptive(b);diff=clustered_difference(a,b)
     key='|'.join((lg,side,t,signal));results[key]=dict(signal=sa,other=sb,hit_difference=diff)
     ci=sa['wilson95'];a_text=pct(sa.get('mean_p'))+' / '+pct(sa['hit'])+(' / '+pct(ci[0])+'–'+pct(ci[1]) if ci else '')
     d='NA' if diff is None or diff['ci95'] is None else pct(diff['delta'])+' ['+', '.join(pct(v) for v in diff['ci95'])+']'
     md.append(f"| {key.replace('|',' / ')} | {coverage(sa)} | {a_text} | {coverage(sb)} | {pct(sb.get('mean_p'))} / {pct(sb['hit'])} | {d} |")
 (OUT/'C_DISAGREEMENT.json').write_text(json.dumps(results,indent=2,allow_nan=False)+'\n')
 (OUT/'C_DISAGREEMENT.md').write_text('\n'.join(md)+'\n')
 print('C disagreement diagnostic cells',len(results),'; no selector claim')
if __name__=='__main__':main()
