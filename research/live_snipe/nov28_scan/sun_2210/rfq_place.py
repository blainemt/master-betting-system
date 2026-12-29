"""Nov 28 ~10:10 PM PT: Sunday Nov 29 90/90 one-per-game combo. RFQ base+3 variants, place best quoted mult x conservative joint p."""
import json,time,sys,math
from datetime import datetime,timezone
from zoneinfo import ZoneInfo
sys.path.insert(0,'/tmp'); import kq
P='/trade-api/v2'; PT=ZoneInfo('America/Los_Angeles'); uid='<redacted>'; SELF='<redacted>'
D='/workspace/master-betting/research/live_snipe/nov28_scan/sun_2210/'
PLACE='--place' in sys.argv
# ticker, side, label, game, model p, conservative p (CBB: minus holdout bucket gap; total bucket gap ~0)
L={'GSW':('KXNBATEAMTOTAL-26NOV29LACGSW-GSW91','yes','Golden State over 90.5 pts','LAC @ GSW 5:30 PM PT',0.985,0.985),
   'UTA':('KXNBATEAMTOTAL-26NOV29PHXUTA-UTA91','yes','Utah over 90.5 pts','PHX @ UTA 2:00 PM PT',0.9718,0.9718),
   'STAN':('KXNCAAMBSPREAD-26NOV29PORTSTAN-STAN34','no','NOT Stanford by over 33.5','Portland @ Stanford 1:00 PM PT',0.9698,0.9498),
   'UTSA':('KXNCAAMBSPREAD-26NOV29UTSASIUE-UTSA16','no','NOT UTSA by over 15.5','UTSA @ SIUE 1:00 PM PT',0.9702,0.9502),
   'LONG':('KXNCAAMBGAME-26NOV29UMESLONG-LONG','yes','Longwood wins','UMES @ Longwood 12:00 PM PT',0.9547,0.9387),
   'OKST':('KXNCAAMBSPREAD-26NOV29TNSTOKST-OKST41','no','NOT Oklahoma St by over 40.5','Tennessee St @ Oklahoma St 12:00 PM PT',0.958,0.938),
   'RICE':('KXNCAAMBTOTAL-26NOV29RICEARST-190','no','NOT over 189.5 total','Rice @ Arkansas St 11:00 AM PT',0.9422,0.9422)}
SETS={'base4':['GSW','UTA','STAN','UTSA'],'v5_+LONG':['GSW','UTA','STAN','UTSA','LONG'],
      'v6_+LONG+OKST':['GSW','UTA','STAN','UTSA','LONG','OKST'],'v7_+LONG+OKST+RICE':['GSW','UTA','STAN','UTSA','LONG','OKST','RICE']}
def log(rec): open(D+'log.jsonl','a').write(json.dumps(dict(ts_pt=datetime.now(PT).isoformat(),**rec),default=str)+'\n')
s,b=kq.req('GET',P+'/portfolio/balance'); bd={x['exchange_index']:x['balance'] for x in b['balance_breakdown']}; print('BAL',bd); log(dict(stage='bal',bal=bd))
if float(bd[1])<4.0: sys.exit('cash too low')
s,j=kq.req('GET',P+'/markets?tickers='+','.join(v[0] for v in L.values()))
A={}
for m in j['markets']:
    k=[k for k,v in L.items() if v[0]==m['ticker']][0]; side=L[k][1]
    a=float(m['yes_ask_dollars']) if side=='yes' else round(1-float(m['yes_bid_dollars']),4)
    A[k]=a; ok=m['status']=='active' and a>=0.90 and a+0.07*a*(1-a)<L[k][5] and L[k][4]-a<=0.08
    print(k,m['status'],'ask',a,'model',L[k][4],'cons',L[k][5],'ok',ok)
    if not ok: sys.exit('leg fails live bar: '+k)
R={}
for tag,ks in SETS.items():
    body=dict(selected_markets=[dict(market_ticker=L[k][0],event_ticker=L[k][0].rsplit('-',1)[0],side=L[k][1]) for k in ks],with_market_payload=False)
    s,j=kq.req('POST',P+'/multivariate_event_collections/KXMVECROSSCATEGORY-R',body)
    if s!=200: print(tag,'create fail',s,j); log(dict(stage='create_fail',tag=tag,s=s,j=j)); continue
    mt=j['market_ticker']; s,r=kq.req('POST',P+'/communications/rfqs',dict(market_ticker=mt,target_cost_centi_cents=10000,rest_remainder=False))
    if s not in(200,201): print(tag,'rfq fail',s,r); log(dict(stage='rfq_fail',tag=tag,s=s,r=r)); continue
    pa=math.prod(A[k] for k in ks)
    R[tag]=dict(tag=tag,legs=ks,mve=mt,rfq=r['id'],posted_mult=round(1/pa,4),mkt_joint=round(pa,4),
               model_joint=round(math.prod(L[k][4] for k in ks),4),cons_joint=round(math.prod(L[k][5] for k in ks),4))
    print(tag,R[tag])
def quotes(rid):
    s,q=kq.req('GET',P+f'/communications/quotes?rfq_creator_user_id={uid}&rfq_id={rid}&limit=100')
    return [x for x in q.get('quotes') or [] if x.get('rfq_id')==rid and x.get('status')=='open' and not str(x.get('creator_id','')).startswith(SELF) and x.get('no_bid_dollars') is not None and 0<1-float(x['no_bid_dollars'])<1]
time.sleep(25)
for tag,r in R.items():
    qs=quotes(r['rfq']); ys=sorted(1-float(x['no_bid_dollars']) for x in qs)
    r['n_quotes']=len(qs); r['best_yes']=ys[0] if ys else None
    if ys:
        y=ys[0]; r['quoted_mult']=round(1/y,4); r['allin_mult']=round(1/(y*(1+0.07*(1-y))),4)
        r['ratio_to_posted']=round(r['posted_mult'] and (1/y)/r['posted_mult'],4)
        r['cons_ev_allin']=round(r['allin_mult']*r['cons_joint'],4); r['model_ev_allin']=round(r['allin_mult']*r['model_joint'],4)
    print(tag,{k:r.get(k) for k in('n_quotes','posted_mult','quoted_mult','allin_mult','ratio_to_posted','model_joint','cons_joint','cons_ev_allin')})
ok=[r for r in R.values() if r.get('best_yes') and r['ratio_to_posted']>=0.40 and r['cons_ev_allin']>1.0]
best=max(ok,key=lambda r:r['cons_ev_allin']) if ok else None
log(dict(stage='quotes',sets=R,chosen=best and best['tag'],place=PLACE))
json.dump(dict(sets=R,chosen=best and best['tag'],legs={k:dict(zip(('ticker','side','label','game','model_p','cons_p'),v),ask=A[k]) for k,v in L.items()}),open(D+'quotes.json','w'),indent=1)
fill=None
if best and PLACE:
    qs=sorted(quotes(best['rfq']),key=lambda x:1-float(x['no_bid_dollars']))
    if qs:
        x=qs[0]; y=1-float(x['no_bid_dollars'])
        if (1/y)/best['posted_mult']>=0.40:
            r2=kq.req('PUT',P+f"/communications/rfqs/{best['rfq']}/quotes/{x['id']}/accept",{'accepted_side':'no'}); print('ACCEPT',r2); log(dict(stage='accept',tag=best['tag'],quote=x['id'],yes=y,resp=r2))
            for i in range(10):
                time.sleep(5); s,f=kq.req('GET',P+f"/portfolio/fills?ticker={best['mve']}&limit=50")
                F=[z for z in f.get('fills') or [] if z.get('market_ticker')==best['mve']]
                if F: fill=F; break
for tag,r in R.items():
    if not (fill and tag==best['tag']):
        s2,_=kq.req('DELETE',P+f"/communications/rfqs/{r['rfq']}"); r['rfq_deleted']=s2
if fill:
    cnt=sum(float(z['count_fp']) for z in fill); yp=float(fill[0]['yes_price_dollars']); fee=sum(float(z['fee_cost']) for z in fill)
    s,b=kq.req('GET',P+'/portfolio/balance')
    rec=dict(tag=best['tag'],order_id=fill[0]['order_id'],market=best['mve'],contracts=cnt,yes_price=yp,fees=fee,stake=round(cnt*yp+fee,4),payout_if_win=cnt,
             filled_mult_allin=round(cnt/(cnt*yp+fee),4),posted_mult=best['posted_mult'],fill_pct_of_posted=round(best['mkt_joint']/yp,4) if yp else None,
             model_joint=best['model_joint'],cons_joint=best['cons_joint'],payout_implied_p=round((cnt*yp+fee)/cnt,4),fill_time=fill[0]['created_time'],
             balance_after=b.get('balance_breakdown'))
    print('FILLED',json.dumps(rec)); log(dict(stage='filled',**rec)); json.dump(rec,open(D+'fill.json','w'),indent=1)
elif best and PLACE: print('NO FILL seen'); log(dict(stage='nofill',tag=best['tag']))
else: print('not placing; chosen=',best and best['tag'])
json.dump(R,open(D+'sets_final.json','w'),indent=1)
