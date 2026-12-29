import json,math,sys,collections
P=json.load(open('/workspace/master-betting/research/live_snipe/nov12_oneoff/pool.json'))
EXCL_GAMES={'CAR @ SEA'}
P=[c for c in P if c['game'] not in EXCL_GAMES]
def is_under(c):
    return c['side']=='no' and ('Over' in c['leg'] or ' over ' in c['leg'] or '+' in c['leg'])
GAME=collections.defaultdict(list)
for c in P:
    if c['kind']=='GAME': GAME[c['game']].append(c)
def pick_game(L,used):
    legs=[]
    for g,lst in GAME.items():
        lst=[c for c in lst if c['ticker'] not in used]
        if not lst: continue
        best=min(lst,key=lambda c:abs(c['ask_now']-L)-(0.02 if is_under(c) else 0)-0.5*min(c['gap'],0.05)*0)
        legs.append(best)
    return legs
def build(target,props,used,lo=0.55,hi=0.95):
    pp=math.prod(c['ask_now'] for c in props)
    best=None
    for i in range(81):
        L=lo+(hi-lo)*i/80
        g=pick_game(L,used)
        pa=math.prod(c['ask_now'] for c in g)*pp
        if best is None or abs(math.log(1/pa)-math.log(target))<abs(math.log(1/best[1])-math.log(target)): best=(g+props,pa,L)
    return best
T=json.load(open(sys.argv[1]))  # {"tag":{"target":x,"props":[tickers]}}
byt={c['ticker']+c['side']:c for c in P}
used=set(); out={}
for tag,spec in T.items():
    props=[c for c in P if c['kind']=='PROP' and (c['ticker']+c['side']) in spec['props']]
    legs,pa,L=build(spec['target'],props,used|set(spec.get('avoid',[])))
    used|={c['ticker'] for c in legs}
    pm=math.prod(c['p'] for c in legs)
    print(f'{tag} L={L:.3f} n={len(legs)} posted={1/pa:.0f}x mkt_joint={pa:.4%} model_joint={pm:.4%}')
    for c in sorted(legs,key=lambda c:(c['tip_pt'],c['game'])): print('  ',c['tip_pt'][11:16],c['game'],c['leg'][:58],c['side'],c['ask_now'],round(c['p'],3))
    json.dump(legs,open(f'legs_{tag}.json','w'),indent=1)
