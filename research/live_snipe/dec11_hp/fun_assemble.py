import json,math,collections,sys
D=json.load(open('fun_candidates.json')); C=D['cands']
MODE=sys.argv[1] if len(sys.argv)>1 else 'high'   # high = highest ask first (user rule) ; compact = lowest ask >=0.85 first (fewest legs)
def pl(c): return c['t'].rsplit('-',2)[1]
def build(target,used,cap):
    key=(lambda c:(c['t'] in used,-c['ask_fresh'],-c['pre'])) if MODE=='high' else (lambda c:(c['t'] in used,c['ask_fresh'],-c['pre']))
    sel=[];prod=1;pg=collections.Counter();pls=set()
    for c in sorted(C,key=key):
        if pg[c['game']]>=cap or pl(c) in pls: continue
        sel.append(c);pg[c['game']]+=1;pls.add(pl(c));prod/=c['ask_fresh']
        if prod>=target: break
    return sel,prod
out={}
used=set()
for name,t in (('250x',250),('500x',500),('1000x',1000)):
    for cap in range(2,12):
        sel,prod=build(t,used,cap)
        if prod>=t: break
    ov=[c['t'] for c in sel if c['t'] in used]
    out[name]=dict(target=t,cap=cap,legs=sel,prod=prod,overlap_prior=len(ov))
    used|={c['t'] for c in sel}
    pa=math.prod(c['ask_fresh'] for c in sel); pm=math.prod(c['pre'] for c in sel)
    print(MODE,name,'legs',len(sel),'posted~%.1fx'%prod,'cap/game',cap,'joint@ask %.4f%%'%(pa*100),'joint@model %.4f%%'%(pm*100),'overlap w/ earlier',len(ov),dict(collections.Counter(c['game'] for c in sel)))
json.dump(out,open(f'fun_{MODE}_all.json','w'),indent=1)
