"""Nov 29 ~1 AM PT one-time Blaine 850-1000x NFL attempt. Quote-only RFQ collector. Legs UNCALIBRATED / NOT 90/90.
usage: python3 rfq.py sets.json [wait_s] [--keep TAG,...]"""
import json,time,sys,math
from datetime import datetime
from zoneinfo import ZoneInfo
sys.path.insert(0,'/tmp'); import kq
P='/trade-api/v2'; PT=ZoneInfo('America/Los_Angeles'); uid='<redacted>'; SELF='<redacted>'
LOG='/workspace/master-betting/research/bankroll_scaling/safe_leg_requote_log.jsonl'
D='/workspace/master-betting/research/live_snipe/nov28_scan/nfl1000x/'
SETS=json.load(open(sys.argv[1])); WAIT=int(sys.argv[2]) if len(sys.argv)>2 and sys.argv[2].isdigit() else 30
KEEP=set(sys.argv[sys.argv.index('--keep')+1].split(',')) if '--keep' in sys.argv else set()
POOL={c['t']:c for c in json.load(open(D+'pool.json'))}
allt=sorted({l[0] for s in SETS.values() for l in s})
A={}
for i in range(0,len(allt),50):
    s,j=kq.req('GET',P+'/markets?tickers='+','.join(allt[i:i+50]))
    for m in j['markets']: A[m['ticker']]=m
R={}
for tag,legs in SETS.items():
    lg=[]
    for t,side in legs:
        m=A[t]; c=POOL[t]; ask=float(m['yes_ask_dollars']) if side=='yes' else float(m['no_ask_dollars'])
        mp=c['model_yes']; mps=None if mp is None else (mp if side=='yes' else 1-mp)
        lg.append(dict(ticker=t,player=c['player'],game=c['game'],kickoff=c['kickoff_pt'],market=c['ser'],line=c['line'],side=side,ask=ask,status=m['status'],
            paper_model_p=None if mps is None else round(mps,3),injury=dict(espn=c['inj'],sleeper=c['sleeper'][0] or 'no designation',ok=c['inj_ok']),calibration='UNCALIBRATED / NOT 90/90'))
    bad=[l for l in lg if l['status']!='active' or not l['injury']['ok']]
    if bad: print(tag,'SKIP bad legs',bad); continue
    pa=math.prod(l['ask'] for l in lg)
    body=dict(selected_markets=[dict(market_ticker=t,event_ticker=POOL[t]['ev'],side=side) for t,side in legs],with_market_payload=False)
    s,j=kq.req('POST',P+'/multivariate_event_collections/KXMVECROSSCATEGORY-R',body)
    if s!=200: print(tag,'create fail',s,j); R[tag]=dict(tag=tag,legs=lg,err=('create',s,j)); continue
    mt=j['market_ticker']; s,r=kq.req('POST',P+'/communications/rfqs',dict(market_ticker=mt,target_cost_centi_cents=10000,rest_remainder=False))
    if s not in(200,201): print(tag,'rfq fail',s,r); R[tag]=dict(tag=tag,legs=lg,mve=mt,err=('rfq',s,r)); continue
    R[tag]=dict(tag=tag,n_legs=len(lg),games=len({l['game'] for l in lg}),legs=lg,mve=mt,rfq=r['id'],posted_mult=round(1/pa,2),ask_joint=pa,
                paper_joint=(math.prod(l['paper_model_p'] for l in lg) if all(l['paper_model_p'] is not None for l in lg) else None))
    print(tag,len(lg),'legs posted',R[tag]['posted_mult'])
def quotes(rid):
    s,q=kq.req('GET',P+f'/communications/quotes?rfq_creator_user_id={uid}&rfq_id={rid}&limit=100')
    return [x for x in q.get('quotes') or [] if x.get('rfq_id')==rid and x.get('status')=='open' and not str(x.get('creator_id','')).startswith(SELF) and x.get('no_bid_dollars') is not None and 0<1-float(x['no_bid_dollars'])<1]
time.sleep(WAIT)
for tag,r in R.items():
    if 'rfq' not in r: continue
    qs=quotes(r['rfq']); ys=sorted(1-float(x['no_bid_dollars']) for x in qs)
    r['n_quotes']=len(qs); r['yes_quotes']=ys[:5]
    if ys:
        y=ys[0]; r['best_yes']=y; r['quoted_mult']=round(1/y,2); r['allin_mult']=round(1/(y*(1+0.07*(1-y))),2); r['pct_of_posted']=round(r['quoted_mult']/r['posted_mult'],4)
    print(tag,{k:r.get(k) for k in('n_legs','games','n_quotes','posted_mult','quoted_mult','allin_mult','pct_of_posted','paper_joint')})
for tag,r in R.items():
    if 'rfq' in r and tag not in KEEP:
        s2,_=kq.req('DELETE',P+f"/communications/rfqs/{r['rfq']}"); r['rfq_deleted']=s2
now=datetime.now(PT).isoformat()
with open(LOG,'a') as f:
    for tag,r in R.items():
        f.write(json.dumps(dict(ts_pt=now,source='nov29_0100_nfl_850_1000x_blaine_onetime',date_games='2026-11-29',stake_cc=10000,calibration='ALL LEGS UNCALIBRATED / NOT 90/90 (experiment log, not a safety claim)',
            chosen=False,reason='quote collection',note='quoted_mult=1/(1-no_bid) best open quote pre-fee; allin incl 7% fee formula',**r),default=str)+'\n')
json.dump(R,open(D+'q_'+datetime.now(PT).strftime('%H%M%S')+'.json','w'),indent=1,default=str)
