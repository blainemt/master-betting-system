import json,math,os,sys
os.chdir('/workspace/master-betting')
exec(open('research/live_snipe/nov2/k3/place_live.py').read().split('from datetime')[0])
f=sys.argv[1];d=json.load(open(f));L=d['legs']
s,j=req('GET','/trade-api/v2/markets?tickers='+','.join(c['ticker'] for c in L)+'&limit=100');Q={m['ticker']:m for m in j['markets']}
for c in L:
    a=float(Q[c['ticker']]['yes_ask_dollars']);c['price']=c['ask_now']=a
d['prod_ask']=math.prod(c['price'] for c in L);json.dump(d,open(f,'w'),indent=1);print(len(L),round(1/d['prod_ask'],1),[ (c['ticker'],c['price'],round(c['p'],3)) for c in L if c['price']>c['p']])
