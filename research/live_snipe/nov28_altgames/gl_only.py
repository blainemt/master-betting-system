import json, math, collections, sys
exec(open('sameday.py').read().split("def slot")[0])
PMIN=float(sys.argv[1]) if len(sys.argv)>1 else 0.80
G=[c for c in ALL if c['kind']=='GAME' and c['p']>=PMIN]
slots=collections.defaultdict(list)
for c in G: slots[(c['game'],c['market'],c['team'] if c['market']=='TEAM_TOTAL' else '')].append(c)
best={s:min(v,key=lambda c:(c['ask_now'],-c['p'])) for s,v in slots.items()}
byg=collections.defaultdict(list)
for s,c in best.items(): byg[c['game']].append(c)
legs=[]
for g,v in byg.items():
    sp=[c for c in v if c['market']=='SPREAD']; oth=sorted([c for c in v if c['market']!='SPREAD'],key=lambda c:c['ask_now'])
    legs+= (sp[:1]+oth[:1]) if sp else oth[:2]
pa=math.prod(c['ask_now'] for c in legs); mj=math.prod(c['p'] for c in legs)
print(PMIN,'n',len(legs),'games',len(byg),'posted',round(1/pa,1),'model hit',f'{mj:.3%}','minp',round(min(c['p'] for c in legs),3))
for c in sorted(legs,key=lambda c:c['tip_pt']): print(' ',c['tip_pt'][11:16],c['game'],c['leg'],c['ask_now'],round(c['p'],3))
json.dump(legs,open(f'legs_GL{int(PMIN*100)}.json','w'),indent=1,default=str)
