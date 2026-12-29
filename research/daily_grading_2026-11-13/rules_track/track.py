"""Nov 12 real Kalshi tickets vs Nov 12 7:15 PM ticket rules (+ gap drop fe194743). Read-only, descriptive (tickets were built BEFORE the rules; not a test of them)."""
import json,math
from collections import defaultdict
d=json.load(open('research/postmortem_2026-11-12/legs_graded.json'))
legs=[l for l in d['legs'] if l['date']=='11-12']
T=defaultdict(list)
for l in legs:T[l['ticket']].append(l)
out=[];
for t,ls in T.items():
    g=[l for l in ls if l['hit'] in (0,1)]
    games=defaultdict(int)
    for l in ls: games['-'.join(l['ticker'].split('-')[:2])]+=1
    fails_floor=[l for l in ls if (l['ask'] or 0)<0.75 or (l['p'] is not None and l['p']<0.75)]
    gap=[l for l in ls if l['p'] is not None and l['ask'] and l['p']-l['ask']>=0.08]
    kj=math.prod(l['ask'] for l in ls if l['ask']); mj=math.prod(l['p'] for l in ls if l['p'] is not None) if all(l['p'] is not None for l in ls) else None
    out.append(dict(ticket=t,legs=len(ls),graded=len(g),hits=sum(l['hit'] for l in g),misses=[l['leg'] for l in g if l['hit']==0],
        legs_below_75=len(fails_floor),misses_below_75=sum(1 for l in fails_floor if l['hit']==0),gap_ge8=len(gap),
        kalshi_ask_joint=kj,kalshi_joint_x_fill_0914=kj*0.914 if kj else None,model_joint=mj))
allg=[l for l in legs if l['hit'] in (0,1)]
def b(lo,hi):
    s=[l for l in allg if l['ask'] and lo<=l['ask']<hi];return dict(n=len(s),hit=sum(l['hit'] for l in s)/len(s) if s else None,ask=sum(l['ask'] for l in s)/len(s) if s else None)
doc=dict(note='Nov 12 tickets placed 8:28 AM, before rules adopted 7:15 PM; descriptive tracking only (in-sample for rule choice).',tickets=out,
  ask_buckets={'<0.75':b(0,.75),'0.75-0.85':b(.75,.85),'>=0.85':b(.85,1.01)},
  expected_wins_kalshi_joint=sum(o['kalshi_ask_joint'] or 0 for o in out),actual_wins=0)
json.dump(doc,open('research/daily_grading_2026-11-13/rules_track/nov12_tickets_vs_rules.json','w'),indent=1)
print(json.dumps(doc,indent=1)[:3000])
