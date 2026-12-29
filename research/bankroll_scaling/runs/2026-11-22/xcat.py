import json,sys
sys.path.insert(0,'.')
from kenv import req
T=['KXMVECROSSCATEGORY0-S2026LSLK3ZAAFON3PE3Z-ULH7RUT6N','KXMVECROSSCATEGORY0-S2026WHOALVHSGR7KUCVE-JK3T26WY4','KXMVECROSSCATEGORY0-S2026AOJEH6CS3BYA7GQB-T7FWFBLSZ']
out={}
for t in T:
    s,m=req('GET','/trade-api/v2/markets/'+t); m=m.get('market',{})
    legs=m.get('mve_selected_legs') or []
    tk=[l.get('market_ticker') for l in legs]
    R={}
    for i in range(0,len(tk),90):
        s,j=req('GET','/trade-api/v2/markets?tickers='+','.join(tk[i:i+90])+'&limit=100')
        for x in j.get('markets',[]): R[x['ticker']]=(x.get('result'),x.get('status'),x.get('expected_expiration_time'))
    rows=[]
    for l in legs:
        r=R.get(l.get('market_ticker'),(None,None,None)); side=l.get('side')
        rows.append(dict(t=l.get('market_ticker'),side=side,res=r[0],st=r[1],exp=r[2],hit=(r[0]==side) if r[0] in('yes','no') else None))
    out[t]=dict(status=m.get('status'),title=(m.get('title') or '')[:150],legs=rows)
    print(t,m.get('status'),'legs',len(rows),'hit',sum(1 for r in rows if r['hit']),'miss',sum(1 for r in rows if r['hit'] is False),'pending',sum(1 for r in rows if r['hit'] is None))
    for r in rows:
        if r['hit'] is False: print('   MISS',r['t'],r['side'])
    print('   pending sample',[ (r['t'],r['exp']) for r in rows if r['hit'] is None][:4])
json.dump(out,open('xcat_status.json','w'),indent=1)
