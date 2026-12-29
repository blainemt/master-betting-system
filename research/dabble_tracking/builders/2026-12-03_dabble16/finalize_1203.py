import json,csv,collections
from datetime import datetime
from zoneinfo import ZoneInfo
PT=ZoneInfo('America/Los_Angeles'); now=datetime.now(PT)
D='/workspace/master-betting/research/dabble_tracking/'
cum=json.load(open('legtype_cum.json'))
L=list(csv.DictReader(open('grade_2026-12-02/dabble_ledger.csv')))
unres=[(r['slip_id'],r['player'],r['market'],r['reason']) for r in L if r['result'] not in('win','loss')]
print('UNRESOLVED',unres)
mine=[r for r in L if r['slip_id']=='2026-12-02_dabble16_1055']
b=collections.OrderedDict()
for r in mine:
  k=f"{r['league']} {r['market']} {r['side']} {float(r['line']):g}"; c=b.setdefault(k,dict(leg_type=k,legs=0,win=0,loss=0,unresolved=0,misses=[])); c['legs']+=1
  if r['result']=='win': c['win']+=1
  elif r['result']=='loss': c['loss']+=1; c['misses'].append(f"{r['player']} ({r['team']}) actual {float(r['actual']):g}")
  else: c['unresolved']+=1
rec=collections.Counter(r['result'] for r in mine); w,l=rec['win'],rec['loss']; u=len(mine)-w-l
lines=[f"- {o['leg_type']}: {o['win']}–{o['loss']} over {o['graded']} ({o['observed']:.1%}) vs mean est {o['mean_p_est']:.1%}, z={o['z']}, {'n>=30' if o['graded']>=30 else 'n<30'}, flagged: {'yes' if o['flagged'] else 'no'}" for o in cum]
flag=[o['leg_type'] for o in cum if o['flagged']]
ltc=dict(scope='slips 2026-11-28 final..2026-12-02',source='research/dabble_tracking/builders/2026-12-03_dabble16/grade_2026-12-02/dabble_ledger.csv',cumulative=cum,flagged=flag,caps_applied={},
  md_lines=['## Leg-type check at build (cumulative Nov 28–Dec 2 graded legs)']+lines+[('No type flagged, so no cap applied.' if not flag else 'Flagged: '+', '.join(flag)),'Today is 16/16 NHL assists less 0.5: one correlated bet on a single market type, not 16 independent legs.','',f'## Yesterday (Dec 2)',f"Lost, {w} of 16 hit. Misses: "+'; '.join(m for o in b.values() for m in o['misses'])+'.'])
json.dump(ltc,open('legtype_check.json','w'),indent=1)
# grade into prior slip
fp=D+'slips/2026-12-02_dabble16_1055.json'; s=json.load(open(fp))
s['grade']=dict(status='final' if u==0 else 'partial',recorded_at=now.isoformat(),graded_from=ltc['source'],record=dict(win=w,loss=l,unresolved=u),slip_result=f"{'lost' if l else ('won' if u==0 else 'pending')} ({w} of 16 hit)",
  miss_breakdown_by_leg_type=list(b.values()),leg_type_check=dict(rule='flag for cap only if n>=30 graded and observed more than 1.5 SE below mean p_est (SE=sqrt(p(1-p)/n))',scope=ltc['scope'],cumulative=cum,flagged=flag),
  correlation_note='Two market types (10 NBA 3-pointers made, 6 NHL assists Less 0.5); legs within each type share model risk, so misses are not independent.')
json.dump(s,open(fp,'w'),indent=1); open(fp,'a').write('\n')
M=['','## Grade',f"Lost, {w}–{l} ({'final, all 16 resolved' if u==0 else str(u)+' unresolved'}). Source: {ltc['source']}.",'','Miss breakdown by leg type:']
for o in b.values(): M.append(f"- {o['leg_type']}: {o['win']}–{o['loss']} of {o['legs']}."+(" Misses: "+', '.join(o['misses'])+'.' if o['misses'] else ''))
M+=['','Volume-adjusted leg-type check (cumulative Nov 28–Dec 2):']+lines+['Two market types on this slip; legs within a type are correlated, not independent.']
open(D+'slips/2026-12-02_dabble16_1055.md','a').write('\n'.join(M)+'\n')
print(w,l,u,flag)
