import json,math,os
os.chdir('/workspace/master-betting')
exec(open('research/live_snipe/nov2/k3/place_live.py').read().split('from datetime')[0])
f='research/live_snipe/nov3/chosen_LARGE_live.json';d=json.load(open(f));L=d['legs']
s,j=req('GET','/trade-api/v2/markets?tickers='+','.join(c['ticker'] for c in L)+'&limit=100');Q={m['ticker']:m for m in j['markets']}
keep=[]
for c in L:
    a=float(Q.get(c['ticker'],{}).get('yes_ask_dollars') or 0)
    if Q.get(c['ticker'],{}).get('status')!='active' or not 0.80<=a<=0.95: continue
    c['price']=c['ask_now']=a;c['p']=max(c['p'],a);keep.append(c)
pa=math.prod(c['price'] for c in keep);json.dump(dict(prod_ask=pa,legs=keep),open(f,'w'),indent=1);print(len(keep),round(1/pa,1))
