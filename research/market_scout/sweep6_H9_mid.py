
import json,csv,urllib.request,time,statistics as st
B='https://api.elections.kalshi.com/trade-api/v2'
def get(u):
    for i in range(4):
        try: return json.load(urllib.request.urlopen(u,timeout=20))
        except Exception as e: time.sleep(1.5)
    return None
rows={r['rfq_id']:r for r in csv.DictReader(open('/workspace/master-betting/research/market_scout/RFQ_LADDER_2026-12-01.csv')) if r['rfq_id']}
cr=[json.loads(l) for l in open('/workspace/master-betting/research/live_snipe/rfq_ladder/rfqs_created.jsonl')]
out=[];cache={}
for c in cr:
    r=rows.get(c['rfq'])
    if not r: continue
    band='high' if float(r['leg_ask_min'])>=0.895 else ('mid' if float(r['leg_ask_min'])>=0.79 else 'mixed')
    if band=='mixed': continue
    m=get(B+'/markets/'+c['mve'])['market']; cs=m['custom_strike']
    mk=cs['Associated Markets'].split(','); sd=cs['Associated Market Sides'].split(',')
    fm=1.0; fa=1.0; drop=None; types={}
    for t,s in zip(mk,sd):
        if t not in cache:
            cache[t]=get(B+'/markets/'+t)['market']; time.sleep(0.05)
        x=cache[t]; yb=float(x.get('yes_bid_dollars') or 0); ya=float(x.get('yes_ask_dollars') or 0)
        if x.get('status') not in ('active','open') or yb<=0 or ya<=0 or ya>=1: drop=t; break
        ym=(yb+ya)/2; mid= ym if s=='yes' else 1-ym; ask= ya if s=='yes' else 1-yb
        fm*=mid; fa*=ask; k=t.split('-')[0]+':'+s; types[k]=types.get(k,0)+1
    q=float(r['quote_best_yes_price']); cost=q+0.07*q*(1-q)
    out.append(dict(tag=c['tag'],band=band,n=len(mk),q=q,R_mid=None if drop else fm/cost,R_asknow=None if drop else fa/cost,drop=drop,types=types))
json.dump(out,open('/workspace/master-betting/research/market_scout/sweep6_H9_results.json','w'),indent=1)
for band in ('high','mid'):
    o=[x for x in out if x['band']==band]; v=[x['R_mid'] for x in o if x['R_mid']]
    print(band,'n',len(o),'dropped',sum(1 for x in o if x['drop']),'median R_mid',round(st.median(v),3) if v else None,'share>1',sum(1 for z in v if z>1),'/',len(v),'min/max',round(min(v),3) if v else None,round(max(v),3) if v else None)
    for x in o: print('  ',x['tag'][:40],x['n'],x['q'],x['R_mid'] and round(x['R_mid'],3),x['R_asknow'] and round(x['R_asknow'],3),x['drop'] or '')
agg={}
for x in out:
    if x['band']=='high':
        for k,v in x['types'].items(): agg[k]=agg.get(k,0)+v
print(sorted(agg.items(),key=lambda z:-z[1])[:12])
