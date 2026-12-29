import json,re,math,sys; sys.path.insert(0,'/tmp'); import kq
P='/trade-api/v2'
C=json.load(open('pool.json')); E=json.load(open('espn_live.json'))
def norm(n): return re.sub(r'[^a-z ]','',n.lower().replace(' jr.','').replace(' sr.','').replace(' iii','').replace(' iv','').replace(' ii','')).strip()
IN={g:{norm(n) for n in v['players']} for g,v in E['games'].items()}
C=[c for c in C if c['ser']!='KXNFLPASSYDS' and (c['ser']=='KXNFLGAME' or norm(c['player']) in IN[c['game']])]
A={}
tk=[c['t'] for c in C]
for i in range(0,len(tk),100):
    s,j=kq.req('GET',P+'/markets?limit=200&tickers='+','.join(tk[i:i+100])); A.update({m['ticker']:m for m in j['markets']})
for c in C:
    m=A[c['t']]; c['ask']=float(m['yes_ask_dollars']); c['bid']=float(m['yes_bid_dollars']); c['status']=m['status']
C=[c for c in C if c['status']=='active' and 0.45<=c['ask']<=0.93 and c['bid']>=c['ask']-0.10 and c['model_p']>=c['ask']-0.15]
best={}
for c in sorted(C,key=lambda c:-(c['model_p']-c['ask'])):
    k=(c['player'],c['ser'])
    if c['player'] not in {b['player'] for b in best.values()} : best[k]=c
L=sorted(best.values(),key=lambda c:-(c['model_p']-c['ask']))
for c in L: print(c['game'],c['player'],c['ser'][5:],c['line'],c['ask'],c['bid'],c['model_p'])
json.dump(L,open('legs_live.json','w'),indent=0)
print('n',len(L),'prod all',1/math.prod(c['ask'] for c in L))
