# leg hit = market result == leg side (NOT/Less legs are side 'no')
import json,glob,collections
G=json.load(open('graded_nov21_22.json'))
out=[]
for o in G:
    L=json.load(open(f"legs_{o['id']}.json"))
    hits=[];miss=[];pend=0
    for l in L:
        side=l.get('side','yes'); r=l.get('result')
        a=l.get('market_ask',l.get('price',l.get('ask_now'))); p=l.get('model_p',l.get('p'))
        if r not in ('yes','no'): pend+=1; 
        if r in('yes','no') and r==side: hits.append(l)
        elif r in ('yes','no'): miss.append(dict(leg=l['leg'],game=l.get('game_short') or l.get('game'),ask=a,model=p,res=r))
        l['hit']= (r==side) if r in('yes','no') else None
    o.update(nlegs=len(L),hits=len(hits),misses=miss,pending_legs=pend)
    asks=[l.get('market_ask',l.get('price',l.get('ask_now'))) for l in L]; 
    o['avg_ask']=sum(a for a in asks if a)/max(1,len([a for a in asks if a]))
    sp=collections.Counter((l.get('ticker','').split('-')[0][2:5]) for l in L); o['sports']=dict(sp)
    out.append(o)
    print(o['id'],o['result'],o['revenue'],f"{o['hits']}/{o['nlegs']} pend={pend} avgask={o['avg_ask']:.3f}",o['sports'])
    for m in miss: print('   MISS',m)
json.dump(out,open('graded_nov21_22_v2.json','w'),indent=1)
# pooled leg stats Nov21
allL=[];seen=set()
for o in out:
    if 'nov21' not in o['id']: continue
    for l in json.load(open(f"legs_{o['id']}.json")):
        if l['ticker']+l.get('side','') in seen: continue
        seen.add(l['ticker']+l.get('side',''))
        r=l.get('result'); 
        if r not in('yes','no'): continue
        a=l.get('market_ask',l.get('price',l.get('ask_now'))) or 0
        allL.append((l['ticker'][:8],l.get('side','yes'),r==l.get('side','yes'),a))
by=collections.defaultdict(list)
for t,s,h,a in allL: by[(t,s)].append((h,a))
print('unique legs',len(allL),'hit',sum(x[2] for x in allL),'avg ask',sum(x[3] for x in allL)/len(allL))
for k,v in sorted(by.items()): print(k,len(v),'hit%.3f'%(sum(h for h,a in v)/len(v)),'ask%.3f'%(sum(a for h,a in v)/len(v)))
