import json,sys
pool=json.load(open('data/prewarm_pool/all_rungs/pool_20261230T0434.json'))
legs=pool['legs'] if isinstance(pool,dict) and 'legs' in pool else (pool.get('pool') if isinstance(pool,dict) else pool)
idx={}
for l in legs: idx[(l['ticker'].split('-')[-1] if l['ticker'].split('-')[-2].startswith('26DEC30') else l['ticker'], l['side'])]=l
byt={l['ticker']:l for l in legs}
def find(suffix, game):
    c=[l for l in legs if l['ticker'].endswith('-'+suffix) and game in l['ticker']]
    assert c, (suffix,game)
    return c[0]
fixed=[('ARMY24','ARMYHC'),('BUCK18','COLGBUCK'),('OAK15','GBOAK'),('LAF21','LAFNAVY'),('STET14','STETUALR'),('188','TOLMICH'),('PHI16','PHIPHX'),('PHX98','PHIPHX'),('PSU10','PSUUK'),('NYK133','NYKUTA')]
prop=[l for l in legs if 'NOPJFEARS0-2' in l['ticker']][0]
alts=[ # spreadBOS, ttBOS, GSW, LOUAUB, NHCNEB, NYKspread, UK
 ('BOS30','BOS133','GSW95','AUB46','171','NYK21','UK18'),
 ('BOS32','CHI94','GSW93','AUB49','171','NYK23','UK17'),
 ('BOS30','BOS135','GSW93','AUB49','171','NYK23','UK18'),
 ('BOS32','BOS133','GSW95','AUB49','171','NYK21','UK17'),
 ('BOS30','CHI94','GSW95','AUB46','171','NYK23','UK18')]
games=['BOSCHI','BOSCHI','HOUGSW','LOUAUB','NHCNEB','NYKUTA','PSUUK']
for mult,a in zip([50,100,250,500,1000],alts):
    r=[find(s,g) for s,g in fixed]+[find(s,g) for s,g in zip(a,games)]+[prop]
    json.dump(r,open('/tmp/d30am_r%d.json'%mult,'w'))
    print(mult,len(r),len({l['ticker'] for l in r}))
