"""Nov 22 big-ticket builder. Usage: build_big.py TAG target_posted [cap_per_game] [pool]
One leg per slot (game total / spread / team-total per team / player), each player once,
round-robin across games (spread across many games, few per game), legs scored as build13 (price near .82, small gap)."""
import json,math,sys,collections,os
TAG=sys.argv[1]; T=float(sys.argv[2]); CAP=int(sys.argv[3]) if len(sys.argv)>3 else 99
P=json.load(open(sys.argv[4] if len(sys.argv)>4 else 'pool_f.json'))
MAXASK=float(os.environ.get('MAXASK','0.95'))
def slot(c):
    s=c['series']
    if c['kind']=='GAME':
        if s.endswith('TEAMTOTAL'): return ('TT',c['game'],c['team'])
        return (s,c['game'])
    return ('PL',c['game'],c.get('player'))
import glob
OLD=set()
for f in glob.glob('../nov22_nfl/legs_T[123].json'): OLD|={(x['ticker'],x.get('side','yes')) for x in json.load(open(f))}
def score(c):
    a=c['ask_now']; g=c['gap']; return (0.5 if (c['ticker'],c['side']) in OLD else 0)+abs(a-0.82)+1.0*max(0,-g-0.03)+0.5*max(0,g)+(0.03 if c['kind']=='PROP' and a>=0.85 else 0)
C=sorted([c for c in P if c['ask_now']<=MAXASK],key=score)
if os.environ.get('AVOID'):  # prefer legs not on an earlier ticket (alt rung in same slot) when available
    AV={(x['ticker'],x['side']) for f in os.environ['AVOID'].split(',') for x in json.load(open(f))}
    C=sorted(C,key=lambda c:score(c)+(0.06 if (c['ticker'],c['side']) in AV else 0))
if os.environ.get('MAXMULT')=='1': C=sorted(C,key=lambda c:c['ask_now']-c['gap']*0.5)  # T6: lowest-ask rung per slot (still 75/75, gap<8)
byg=collections.defaultdict(list)
for c in C: byg[c['game']].append(c)
order=sorted(byg,key=lambda g:-len(byg[g]))
legs=[];used=set();prod=1.0;cnt=collections.Counter()
while prod>1/T:
    added=False
    for g in sorted(order,key=lambda g:cnt[g]):
        if prod<=1/T: break
        if cnt[g]>=CAP: continue
        for c in byg[g]:
            if slot(c) in used: continue
            legs.append(c); used.add(slot(c)); prod*=c['ask_now']; cnt[g]+=1; added=True; break
    if not added: break
pm=math.prod(c['p'] for c in legs)
print(f'{TAG} n={len(legs)} posted={1/prod:.1f}x model_joint={pm:.5%} reached={prod<=1/T} games={len(cnt)}')
print(dict(cnt))
for c in sorted(legs,key=lambda c:(c['tip_pt'],c['game'])): print('  ',c['tip_pt'][11:16],c['game'],c['series'],c['leg'][:58],c['side'],c['ask_now'],round(c['p'],3),round(c['gap'],3))
json.dump([dict(c,price=c['ask_now']) for c in legs],open(f'legs_{TAG}.json','w'),indent=1)
