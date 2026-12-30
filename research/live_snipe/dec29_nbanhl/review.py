import json,collections,glob
d=json.load(open('candidates.json'));o=json.load(open('../dec29_pm/candidates.json'))
a=d['injuries']['NHL'];b=o['injuries']['NHL']
for n in set(a)|set(b):
 if n not in a or n not in b or a[n]['status']!=b[n]['status']:print('NHL change',n,b.get(n),a.get(n))
pm=set()
for f in glob.glob('/workspace/master-betting/data/real_bets/2026-12-29_D29_PM_*X.json'):
 for l in json.load(open(f))['legs']:pm.add((l['ticker'],l['side']))
ls=[l for l in d['legs'] if l['start_utc']>'2026-12-30T00:30']
print('later legs',len(ls),'overlap pm',sum((l['ticker'],l['side']) in pm for l in ls))
g=collections.defaultdict(list)
for l in ls:g[l['game']].append(l)
for k,v in g.items():
 print(k,len(v),collections.Counter((l['series'],l['side']) for l in v))
pool=json.load(open('pool_markets.json'))
for s in ['KXNBAPRAPROT','KXNBA2DPROT','KXNBASTLPROT']:
 m=pool[s][0];print(s,m.get('title'),m.get('rules_primary'))
print('goalies',[(t,v['goalie'],v['status']) for t,v in json.load(open('goalies_parsed.json')).items()])
