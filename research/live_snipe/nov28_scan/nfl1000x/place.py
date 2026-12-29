"""ONE-TIME Blaine 850-1000x NFL attempt (Nov 29 ~1 AM PT). ALL LEGS UNCALIBRATED / NOT 90/90. $1 all-in tickets.
usage: python3 place.py TAG [TAG_FALLBACK...]  -> places at most one ticket (first tag whose live quote qualifies)"""
import json,time,sys,math,re,urllib.request
from datetime import datetime
from zoneinfo import ZoneInfo
sys.path.insert(0,'/tmp'); import kq
P='/trade-api/v2'; PT=ZoneInfo('America/Los_Angeles'); uid='<redacted>'; SELF='<redacted>'
LOG='/workspace/master-betting/research/bankroll_scaling/safe_leg_requote_log.jsonl'
D='/workspace/master-betting/research/live_snipe/nov28_scan/nfl1000x/'
S=json.load(open(D+'sets_all.json')); POOL={c['t']:c for c in json.load(open(D+'pool.json'))}
MIN_ALLIN=845.0; MIN_PCT=0.40; FLOOR=3.50; TC=10600
def now(): return datetime.now(PT).isoformat(timespec='seconds')
def bal():
    for i in range(5):
        s,b=kq.req('GET',P+'/portfolio/balance')
        if 'balance_breakdown' in b: break
        time.sleep(3)
    return {x['exchange_index']:float(x['balance']) for x in b['balance_breakdown']}
# fresh ESPN injuries + Sleeper (second source)
def norm(n): return re.sub(r'[^a-z ]','',n.lower().replace(' jr.','').replace(' sr.','').replace(' iii','').replace(' ii','')).strip()
ua={'User-Agent':'Mozilla/5.0'}
E=json.load(urllib.request.urlopen(urllib.request.Request('https://site.api.espn.com/apis/site/v2/sports/football/nfl/injuries',headers=ua),timeout=30)); te=now()
EI={norm(x['athlete']['displayName']):x.get('status') for t in E.get('injuries',[]) for x in t.get('injuries',[])}
SL=json.load(urllib.request.urlopen(urllib.request.Request('https://api.sleeper.app/v1/players/nfl',headers=ua),timeout=60)); ts=now()
SI={}
for v in SL.values():
    if v.get('full_name') and v.get('team'): SI.setdefault(norm(v['full_name']),[]).append(v)
TEAMS={'ATLMIN':('ATL','MIN'),'BALHOU':('BAL','HOU'),'LVCLE':('LV','CLE'),'NELAC':('NE','LAC'),'NOCIN':('NO','CIN'),'NYGIND':('NYG','IND'),'NYJMIA':('NYJ','MIA'),'SEASF':('SEA','SF'),'TENJAC':('TEN','JAX'),'WASARI':('WAS','ARI','WSH')}
def inj(c):
    e=EI.get(norm(c['player']),'not listed'); m=[v for v in SI.get(norm(c['player']),[]) if v['team'] in TEAMS[c['game']] or (c['game']=='WASARI' and v['team']=='WAS')]
    s=(m[0].get('injury_status'),m[0].get('status')) if len(m)==1 else ('nomatch',None)
    ok=e in('Active','not listed') and s[0] is None and s[1]=='Active'
    return dict(espn=e,espn_checked_pt=te,sleeper=s[0] or 'no designation',sleeper_roster=s[1],sleeper_checked_pt=ts,ok=ok)
def quotes(rid):
    s,q=kq.req('GET',P+f'/communications/quotes?rfq_creator_user_id={uid}&rfq_id={rid}&limit=100')
    return [x for x in q.get('quotes') or [] if x.get('rfq_id')==rid and x.get('status')=='open' and not str(x.get('creator_id','')).startswith(SELF) and x.get('no_bid_dollars') is not None and 0<1-float(x['no_bid_dollars'])<1]
for tag in sys.argv[1:]:
    legs=S[tag]; b0=bal(); print(tag,'BAL before',b0)
    if b0[1]-1.20<FLOOR: sys.exit('cash would drop under floor; stop')
    tick=[t for t,_ in legs]; A={}
    for i in range(0,len(tick),50):
        s,j=kq.req('GET',P+'/markets?tickers='+','.join(tick[i:i+50])); A.update({m['ticker']:m for m in j['markets']})
    if any(A[t]['occurrence_datetime'][:10]!='2026-11-29' and A[t]['occurrence_datetime'][:10]!='2026-11-30' for t in tick): sys.exit('date check')
    lg=[]
    for t,side in legs:
        c=POOL[t]; m=A[t]; ask=float(m['yes_ask_dollars']) if side=='yes' else float(m['no_ask_dollars'])
        mp=c['model_yes']; mps=None if mp is None else round(mp if side=='yes' else 1-mp,3)
        lg.append(dict(ticker=t,player=c['player'],game=c['game'],kickoff=c['kickoff_pt'],market=c['ser'],line=c['line'],side=side.upper(),live_ask=ask,
                       paper_model_p=mps,injury=inj(c),market_status=m['status'],calibration='UNCALIBRATED / NOT 90/90'))
    bad=[l for l in lg if l['market_status']!='active' or not l['injury']['ok']]
    if bad: print(tag,'bad legs, skip',[(l['player'],l['injury'],l['market_status']) for l in bad]); continue
    pa=math.prod(l['live_ask'] for l in lg); posted=1/pa
    body=dict(selected_markets=[dict(market_ticker=t,event_ticker=POOL[t]['ev'],side=side) for t,side in legs],with_market_payload=False)
    s,j=kq.req('POST',P+'/multivariate_event_collections/KXMVECROSSCATEGORY-R',body); mt=j['market_ticker']
    s,r=kq.req('POST',P+'/communications/rfqs',dict(market_ticker=mt,target_cost_centi_cents=TC,rest_remainder=False))
    if s not in(200,201): print('rfq fail',s,r); continue
    rid=r['id']; time.sleep(45)
    qs=sorted(quotes(rid),key=lambda x:1-float(x['no_bid_dollars']))
    rec=dict(ts_pt=now(),source='nov29_0100_nfl_850_1000x_blaine_onetime_PLACE',tag=tag,mve=mt,rfq=rid,n_legs=len(lg),games=len({l['game'] for l in lg}),posted_mult=round(posted,2),ask_joint=pa,
             legs=lg,n_quotes=len(qs),calibration='ALL LEGS UNCALIBRATED / NOT 90/90; one-time Blaine 850-1000x attempt; not safe')
    placed=False
    if qs:
        x=qs[0]; y=1-float(x['no_bid_dollars']); allin=1/(y*(1+0.07*(1-y))); pct=(1/y)/posted
        rec.update(best_yes=y,quoted_mult=round(1/y,2),allin_mult_est=round(allin,2),pct_of_posted=round(pct,4),quote_obj={k:v for k,v in x.items() if k not in('creator_id',)})
        print(tag,'posted',round(posted,1),'quoted',round(1/y,1),'allin',round(allin,1),'pct',round(pct,3)); print('QUOTE',{k:v for k,v in x.items() if k!='creator_id'})
        b1=bal()
        if allin>=MIN_ALLIN and pct>=MIN_PCT and b1[1]-1.20>=FLOOR:
            st,resp=kq.req('PUT',P+f"/communications/rfqs/{rid}/quotes/{x['id']}/accept",{'accepted_side':'no'}); print('ACCEPT',st,resp); rec['accept']=(st,resp)
            F=[]
            for i in range(12):
                time.sleep(5); s,f=kq.req('GET',P+f"/portfolio/fills?ticker={mt}&limit=50")
                F=[z for z in f.get('fills') or [] if z.get('market_ticker')==mt]
                if F: break
            if F:
                cnt=sum(float(z['count_fp']) for z in F); yp=float(F[0]['yes_price_dollars']); fee=sum(float(z['fee_cost']) for z in F)
                s,o=kq.req('GET',P+f"/portfolio/orders/{F[0]['order_id']}"); b2=bal()
                rec.update(placed=True,order_id=F[0]['order_id'],order_status=(o.get('order') or {}).get('status'),contracts=cnt,fill_yes_price=yp,fee=fee,stake_allin=round(cnt*yp+fee,4),
                           payout_if_win=cnt,filled_allin_mult=round(cnt/(cnt*yp+fee),2),filled_pct_of_posted=round((1/yp)/posted,4),implied_joint_allin=round((cnt*yp+fee)/cnt,6),
                           fill_time=F[0]['created_time'],cash_before=b1,cash_after=b2,order=o.get('order'))
                placed=True; print('FILLED',{k:rec[k] for k in('order_id','order_status','contracts','fill_yes_price','fee','stake_allin','payout_if_win','filled_allin_mult','filled_pct_of_posted','cash_after')})
            else: rec['placed']=False; rec['reason']='accepted but no fill seen'; print('NO FILL SEEN')
        else: rec.update(placed=False,reason=f'not taken: allin {allin:.1f} pct {pct:.3f} cash {b1[1]}')
    else: rec.update(placed=False,reason='no quotes')
    if not placed:
        s2,_=kq.req('DELETE',P+f"/communications/rfqs/{rid}"); rec['rfq_deleted']=s2
    rec['chosen']=placed
    open(LOG,'a').write(json.dumps(rec,default=str)+'\n')
    json.dump(rec,open(D+f'place_{tag}.json','w'),indent=1,default=str)
    if placed: break
