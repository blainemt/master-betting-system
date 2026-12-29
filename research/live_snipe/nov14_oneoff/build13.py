"""Nov 13 ticket builder (Blaine t1019u). Usage: build13.py TAG target_posted 'G1|G2|..' [maxask] [exclude_tickers_csv]
Constraints: legs from listed games only; one leg per size_max=1 event (spread/total/game), one team-total leg per team,
one prop leg per player; pool.json already enforces model>=.75, ask>=.75, model-ask<.08, spread<=6c, no injury/minutes flags.
Leg preference: price near 0.82 (OOS: 0.70-0.85 legs priced fairest; >=0.85 props worse, H-CEIL prereg), small |gap|."""
import json,math,sys,collections
TAG=sys.argv[1]; T=float(sys.argv[2]); GAMES=set(sys.argv[3].split('|'))
MAXASK=float(sys.argv[4]) if len(sys.argv)>4 else 0.93
EXCL=set((sys.argv[5].split(',') if len(sys.argv)>5 and sys.argv[5] else []))
XSER=set((sys.argv[6].split(',') if len(sys.argv)>6 and sys.argv[6] else []))
P=json.load(open('pool.json'))
seen=set(); C=[]
for c in P:
    k=c['ticker']+c['side']
    if k in seen or c['series'] in XSER or c['game'] not in GAMES or c['ticker'] in EXCL or c['ask_now']>MAXASK: continue
    seen.add(k); C.append(c)
def slot(c):
    s=c['series']
    if c['kind']=='GAME':
        if s.endswith('TEAMTOTAL'): return ('TT',c['game'],c['team'])
        return (s,c['game'])
    return ('PL',c['game'],c.get('player'),c['series'] if __import__('os').environ.get('MULTI')=='1' else '')
def score(c):
    a=c['ask_now']; g=c['gap']; return abs(a-0.82)+1.0*max(0,-g-0.03)+0.5*max(0,g)+(0.03 if c['kind']=='PROP' and a>=0.85 else 0)
C.sort(key=score)
legs=[];used=set();prod=1.0
# round-robin across games so legs are spread evenly
byg=collections.defaultdict(list)
for c in C: byg[c['game']].append(c)
order=sorted(byg, key=lambda g: byg[g][0]['tip_pt'])
while prod>1/T:
    added=False
    for g in order:
        if prod<=1/T: break
        for c in byg[g]:
            if slot(c) in used: continue
            legs.append(c); used.add(slot(c)); prod*=c['ask_now']; added=True; break
    if not added: break
pm=math.prod(c['p'] for c in legs)
print(f'{TAG} n={len(legs)} posted={1/prod:.1f}x mkt_joint={prod:.4%} model_joint={pm:.4%} reached={prod<=1/T}')
for c in sorted(legs,key=lambda c:(c['tip_pt'],c['game'])): print('  ',c['tip_pt'][11:16],c['game'],c['series'],c['leg'][:58],c['side'],c['ask_now'],round(c['p'],3),round(c['gap'],3))
print(collections.Counter(c['game'] for c in legs))
json.dump(legs,open(f'legs_{TAG}.json','w'),indent=1)
