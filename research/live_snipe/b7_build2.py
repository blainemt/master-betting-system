exec(open('/tmp/kq.py').read().split('import sys')[0])
import json,time,math
from statistics import NormalDist
N=NormalDist()
LOG='/workspace/master-betting/data/live_snipe/combos_2026-10-21.jsonl'
rows=[json.loads(l) for l in open('/workspace/master-betting/data/live_snipe/scans_2026-10-21.jsonl')]
ts=max(r['scan_ts'] for r in rows); S={r['ticker']:r for r in rows if r['scan_ts']>=ts-60}
AR8='KXNBAREB-26OCT21SACLAC-SACPACHIUWA9-8';ZL3='KXNBA3PT-26OCT21SACLAC-SACZLAVINE8-4';BL8='KXNBAREB-26OCT21SACLAC-LACBLOPEZ11-8';AP15='KXNBAPTS-26OCT21SACLAC-SACPACHIUWA9-15'
U='KXNBATOTAL-26OCT21GSWLAL-'
OPT={'D1':[AR8,ZL3,AP15,(U+'228','no')],'D2':[AR8,BL8,AP15,(U+'224','no')],'D4':[AR8,ZL3,BL8,AP15,(U+'230','no')],'D5':[ZL3,BL8,AP15,(U+'224','no')],'D6':[AR8,BL8,AP15,(U+'228','no')]}
s,b=req('GET','/trade-api/v2/portfolio/balance'); bal=b['balance']/100; print('bal',bal)
tgt=int(min(9.2,(min(10,bal))/1.075)*10000)
out={}
for k,L in OPT.items():
    legs=[];pa=ps=1;sel=[]
    for t in L:
        t,side=(t if isinstance(t,tuple) else (t,'yes'))
        s,j=req('GET',f'/trade-api/v2/markets/{t}'); m=j['market']; ya=float(m['yes_ask_dollars']); yb=float(m['yes_bid_dollars'])
        r=S[t]; e=r['est']; mid=(ya+yb)/2
        if r.get('kind')=='game_line':
            if r['stat']=='KXNBATOTAL':
                mu=r['cur']+r['pre_total']*r['rem_game']/48; sd=(19*math.sqrt(r['rem_game']/48)+2)*1.2; e=1-N.cdf((r['strike']-mu)/sd)
            w=0.75
        else: w=0.6
        if side=='no': a=1-yb; sh=w*(1-mid)+(1-w)*(1-e); bd=1-ya
        else: a=ya; sh=w*mid+(1-w)*e; bd=yb
        legs.append(dict(ticker=t,side=side,who=r['who'],stat=r['stat'],strike=r['strike'],game=r['game'],cur=r['cur'],mins=r.get('mins'),fouls=r.get('fouls'),period=r['period'],clock=r['clock'],margin=r['margin'],est_yes=round(e,4),ask=a,bid=bd,shrunk=round(sh,4),ok=sh>=a,status=m['status']))
        pa*=a;ps*=sh; sel.append(dict(market_ticker=t,event_ticker='-'.join(t.split('-')[:2]),side=side))
    s,j=req('POST','/trade-api/v2/multivariate_event_collections/KXMVESPORTSMULTIGAMEEXTENDED-R',dict(selected_markets=sel,with_market_payload=True))
    if s!=200: print(k,'create fail',s,j); continue
    mt=j['market_ticker']
    s,r=req('POST','/trade-api/v2/communications/rfqs',dict(market_ticker=mt,target_cost_centi_cents=tgt,rest_remainder=False))
    print(k,mt,'rfq',s,r,'prod_ask',round(pa,5),'shrunk',round(ps,5),'ratio',round(ps/pa,3))
    for x in legs: print('  ',x['who'],x['stat'],x['strike'],x['side'],x['cur'],x['ask'],x['bid'],x['shrunk'],x['ok'])
    out[k]=dict(legs=legs,market=mt,rfq=r.get('id') if isinstance(r,dict) else None,prod_ask=pa,joint_blend=ps,joint_shrunk=ps,balance=bal,target_cost=tgt/10000)
    open(LOG,'a').write(json.dumps(dict(stage='candidate',tag='bet7_'+k,ts=time.time(),**out[k]),default=str)+'\n')
json.dump(out,open('/tmp/b7.json','w'),default=str)
