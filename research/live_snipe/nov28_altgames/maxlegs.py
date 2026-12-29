import json, math, collections, sys
exec(open('sameday.py').read().split("if __name__")[0])
PMIN=float(sys.argv[1]); PER=int(sys.argv[2]); TAG=sys.argv[3]
by=collections.defaultdict(list)
for c in ALL:
    if c['p']>=PMIN: by[c['game']].append(c)
legs=[]
for g,v in by.items():
    best={}
    for c in v:
        s=slot(c)
        if s not in best or c['ask_now']<best[s]['ask_now']: best[s]=c
    v=list(best.values())
    # game lines: at most one spread, one total-or-team-total
    gl=[];seen=set()
    for c in sorted([c for c in v if c['kind']=='GAME'],key=lambda c:-c['p']):
        mk='SP' if c['market']=='SPREAD' else 'TT'
        if mk in seen: continue
        gl.append(c); seen.add(mk)
    pr=sorted([c for c in v if c['kind']=='PROP'],key=lambda c:-c['p'])
    legs+=(gl+pr)[:PER]
print(TAG,summ(legs),collections.Counter((c['sport'],c['kind']) for c in legs))
json.dump(legs,open(f'legs_{TAG}.json','w'),indent=1,default=str)
