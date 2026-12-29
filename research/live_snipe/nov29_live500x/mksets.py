import json,re,math,sys; sys.path.insert(0,'/tmp'); import kq
P='/trade-api/v2'
L=json.load(open('legs_live.json')); C=json.load(open('pool.json')); E=json.load(open('espn_live.json'))
def norm(n): return re.sub(r'[^a-z ]','',n.lower().replace(' jr.','').replace(' sr.','').replace(' iii','').replace(' iv','').replace(' ii','')).strip()
IN={g:{norm(n) for n in v['players']} for g,v in E['games'].items()}
base=[c for c in L if c['player']!='SEA ML']
used={c['t'] for c in base}; up={(c['player']) for c in base}
ex=[c for c in C if c['ser']=='KXNFLREC' and c['game'] in IN and norm(c['player']) in IN[c['game']] and c['t'] not in used]
A={}
tk=[c['t'] for c in ex]+[c['t'] for c in C if c['ser']=='KXNFLGAME']
s,j=kq.req('GET',P+'/markets?limit=200&tickers='+','.join(tk)); A.update({m['ticker']:m for m in j['markets']})
for c in ex+[c for c in C if c['ser']=='KXNFLGAME']:
    m=A.get(c['t']); 
    if m: c['ask']=float(m['yes_ask_dollars']); c['bid']=float(m['yes_bid_dollars']); c['status']=m['status']
rec=[c for c in ex if c.get('status')=='active' and 0.6<=c['ask']<=0.9 and c['bid']>=c['ask']-0.08 and c['model_p']>=c['ask']-0.1]
bp={}
for c in sorted(rec,key=lambda c:-(c['model_p']-c['ask'])): bp.setdefault(c['player'],c)
rec=list(bp.values())[:4]
ne=[c for c in C if c['t']=='KXNFLGAME-26NOV29NELAC-NE'][0]
print('rec extras',[(c['player'],c['line'],c['ask'],c['model_p']) for c in rec]); print('NE ML',ne['ask'],ne['model_p'])
weak=sorted(base,key=lambda c:c['model_p']-c['ask'])[:2]
S={'A_base':base,'B_ne':base+[ne],'C_rec':base+rec,'D_all':base+rec+[ne],'E_trim':[c for c in base if c not in weak]}
for k,v in S.items(): print(k,len(v),'posted',round(1/math.prod(c['ask'] for c in v),1))
json.dump(S,open('sets.json','w'),indent=0)
