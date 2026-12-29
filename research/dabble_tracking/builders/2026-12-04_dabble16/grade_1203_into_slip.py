import json,csv,collections
from datetime import datetime
from zoneinfo import ZoneInfo
now=datetime.now(ZoneInfo('America/Los_Angeles'))
D='/workspace/master-betting/research/dabble_tracking/'
SID='2026-12-03_dabble16_1453_v6'
cum=json.load(open('legtype_cum.json'))
L=list(csv.DictReader(open('grade_2026-12-03/dabble_ledger.csv')))
mine=[r for r in L if r['slip_id']==SID]
b=collections.OrderedDict()
for r in mine:
  k=f"{r['league']} {r['market']} {r['side']} {float(r['line']):g}"; c=b.setdefault(k,dict(leg_type=k,legs=0,win=0,loss=0,unresolved=0,misses=[])); c['legs']+=1
  if r['result']=='win': c['win']+=1
  elif r['result']=='loss': c['loss']+=1; c['misses'].append(f"{r['player']} ({r['team']}) actual {float(r['actual']):g}")
  else: c['unresolved']+=1
rec=collections.Counter(r['result'] for r in mine); w,l=rec['win'],rec['loss']; u=len(mine)-w-l
flag=[o['leg_type'] for o in cum if o['flagged']]
src='research/dabble_tracking/builders/2026-12-04_dabble16/grade_2026-12-03/dabble_ledger.csv'
fp=D+'slips/'+SID+'.json'; s=json.load(open(fp))
s['grade']=dict(status='final' if u==0 else 'partial',recorded_at=now.isoformat(),graded_from=src,record=dict(win=w,loss=l,unresolved=u),slip_result=f"{'lost' if l else 'won'} ({w} of 16 hit)",
  miss_breakdown_by_leg_type=list(b.values()),leg_type_check=dict(rule='flag for cap only if n>=30 graded and observed more than 1.5 SE below mean p_est (SE=sqrt(p(1-p)/n))',scope='slips 2026-11-28 final..2026-12-03 v6',cumulative=cum,flagged=flag),
  correlation_note='Mixed NBA/NHL legs; legs of the same market type share model risk, so misses are not independent.')
json.dump(s,open(fp,'w'),indent=1); open(fp,'a').write('\n')
M=['','## Grade',f"{'Lost' if l else 'Won'}, {w}–{l} ({'final, all 16 resolved' if u==0 else str(u)+' unresolved'}). Source: {src}.",'','Miss breakdown by leg type:']
for o in b.values(): M.append(f"- {o['leg_type']}: {o['win']}–{o['loss']} of {o['legs']}."+(" Misses: "+', '.join(o['misses'])+'.' if o['misses'] else ''))
M+=['','Volume-adjusted leg-type check (cumulative Nov 28–Dec 3):']+[f"- {o['leg_type']}: {o['win']}–{o['loss']} over {o['graded']} ({o['observed']:.1%}) vs mean est {o['mean_p_est']:.1%}, z={o['z']}, {'n>=30' if o['graded']>=30 else 'n<30'}, flagged: {'yes' if o['flagged'] else 'no'}" for o in cum]
open(D+'slips/'+SID+'.md','a').write('\n'.join(M)+'\n')
print(w,l,u,flag); [print(o) for o in b.values()]
