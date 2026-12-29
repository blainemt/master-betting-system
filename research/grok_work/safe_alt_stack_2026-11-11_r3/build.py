import json,math,re,sys,collections
C=json.load(open('/workspace/master-betting/research/live_snipe/nov11_alt/r3/cands.json'))
def slot(c):
    m=c['market']; s=c['side']
    if c['kind']=='PROP': return 'prop:'+c.get('player','')
    if m=='TOTAL': return 'total_'+s
    if m=='TEAM_TOTAL': return 'tt_'+s+':'+c['team']
    if m=='SPREAD':
        t=c['leg'].replace('NOT: ','').split(' wins by')[0]
        return 'spr_'+s+':'+t
    return m
for c in C: c['slot']=slot(c)
G=collections.defaultdict(lambda: collections.defaultdict(list))
for c in C: G[c['game']][c['slot']].append(c)
def pick(lst,L,used):
    lst=[c for c in lst if c['ticker'] not in used and c['p']>=c['ask_now']-0.05]
    if not lst: return None
    return min(lst,key=lambda c:(abs(c['ask_now']-L), -c['gap']))
def build(plan,L,used):
    legs=[]
    for g,slots in G.items():
        nhl = any(c['sport']=='nhl' for v in slots.values() for c in v)
        taken=set()
        for want in plan['nhl' if nhl else 'nba']:
            cands=[k for k in slots if re.fullmatch(want,k) and k not in taken]
            best=None
            for k in cands:
                p=pick(slots[k],L,used|{x['ticker'] for x in legs})
                if p and (best is None or abs(p['ask_now']-L)<abs(best['ask_now']-L)): best=p
            if best: legs.append(best); taken.add(best['slot'])
    return legs
plan=json.loads(sys.argv[1]); L=float(sys.argv[2]); out=sys.argv[3]
used=set(json.load(open(sys.argv[4]))) if len(sys.argv)>4 else set()
legs=build(plan,L,used)
pa=math.prod(c['ask_now'] for c in legs); pm=math.prod(c['p'] for c in legs)
print(f'n={len(legs)} posted={1/pa:.0f}x mkt={pa:.4%} model={pm:.4%}')
for c in sorted(legs,key=lambda c:(c['tip_pt'],c['game'])): print(' ',c['tip_pt'][11:16],c['game'],c['leg'][:55],c['side'],c['ask_now'],round(c['p'],3))
json.dump(legs,open(out,'w'),indent=1)
