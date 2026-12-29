"""Dec 2 slate bankroll-builder (Daily slate routine): pick 2 legs/game from pool.json, base ticket + strict-superset variant, create combos + OWN RFQs.
usage: rfq.py '<json spec>' [--dry]   spec={"games":[...base games...],"extra_games":[...],"excl":[tickers]}"""
import json,sys,math
from datetime import datetime
from zoneinfo import ZoneInfo
sys.path.insert(0,'/workspace/master-betting'); sys.path.insert(0,'/tmp'); import kq
P='/trade-api/v2'; PT=ZoneInfo('America/Los_Angeles'); TC=10300
LOG='/workspace/master-betting/research/bankroll_scaling/safe_leg_requote_log.jsonl'
D=json.load(open('pool.json')); C=[c for c in D['legs'] if 0.85<=c['ask']<=0.95 and c['ask']-c['bid']<=0.03 and c['model_p']>=0.85 and c['model_p']>=c['ask']]
for c in C: c['m']=c['cal_use']-c['ask']-c['fee']
SPEC=json.loads(sys.argv[1]); DRY='--dry' in sys.argv; EXCL=set(SPEC.get('excl',[]))
def pick(g,n=2):
    L=sorted([c for c in C if c['game']==g and c['t'] not in EXCL],key=lambda c:(-c['m'],-c['cal_use'],c['ask']-c['bid']))
    out=[]
    for c in L:
        if c['player'] in {x['player'] for x in out}: continue
        out.append(c)
        if len(out)==n: break
    return out
base=[c for g in SPEC['games'] for c in pick(g)]
ext=base+[c for g in SPEC.get('extra_games',[]) for c in pick(g)]
VAR={'S1':base}
if len(ext)>len(base): VAR['S1x']=ext
try: R=json.load(open('rfqs.json'))
except Exception: R={}
s,j=kq.req('GET',P+'/markets?limit=200&tickers='+','.join(sorted({c['t'] for c in ext}))); A={m['ticker']:m for m in j['markets']}
for tag,legs in VAR.items():
    lg=[]
    for c in legs:
        m=A[c['t']]
        lg.append(dict(ticker=c['t'],ev=c['ev'],leg=c['player'],team=c['team'],sport=c['lg'],game=c['game'],tip=c['tip'],market=c['ser'],line=f"{c['k']}+",side='yes',live_ask=float(m['yes_ask_dollars']),live_bid=float(m['yes_bid_dollars'] or 0),model_p=c['model_p'],cal_p=c['cal_p'],cal_use=c['cal_use'],status=m['status'],inj_age_min_at_tip=c.get('inj_age_min_at_tip')))
    pa=math.prod(l['live_ask'] for l in lg); cj=math.prod(l['cal_use'] for l in lg); mj=math.prod(l['model_p'] for l in lg)
    print(tag,len(lg),'posted',round(1/pa,3),'cal_joint',round(cj,4),'model_joint',round(mj,4),'cal/ask',round(cj/pa,4))
    for l in lg: print('   ',l['game'],l['leg'],l['market'],l['line'],'ask',l['live_ask'],'bid',l['live_bid'],'model',round(l['model_p'],3),'cal',round(l['cal_use'],3),'age',l['inj_age_min_at_tip'])
    if DRY: continue
    if any(l['status']!='active' for l in lg): print(tag,'inactive'); continue
    s,j=kq.req('POST',P+'/multivariate_event_collections/KXMVECROSSCATEGORY-R',dict(selected_markets=[dict(market_ticker=l['ticker'],event_ticker=l['ev'],side='yes') for l in lg],with_market_payload=False))
    if s!=200: print(tag,'create fail',s,str(j)[:300]); continue
    mt=j['market_ticker']; s,r=kq.req('POST',P+'/communications/rfqs',dict(market_ticker=mt,target_cost_centi_cents=TC,rest_remainder=False))
    if s not in(200,201): print(tag,'rfq fail',s,r); continue
    R[tag]=dict(tag=tag,base_tag='S1',n_legs=len(lg),games=sorted({l['game'] for l in lg}),legs=lg,mve=mt,rfq=r['id'],tc=TC,posted_mult=round(1/pa,3),ask_joint=pa,cal_joint=cj,model_joint=mj,exp_miss=round(sum(1-l['model_p'] for l in lg),3),ts_rfq=datetime.now(PT).isoformat(timespec='seconds'),label='forced attempt')
    open(LOG,'a').write(json.dumps(dict(ts_pt=R[tag]['ts_rfq'],source='dec02_slate_forced',event='rfq_variant',tag=tag,base_tag='S1',mve=mt,rfq=r['id'],tc=TC,n_legs=len(lg),posted_mult=R[tag]['posted_mult'],cal_joint=cj,legs=[dict(ticker=l['ticker'],bid=l['live_bid'],ask=l['live_ask']) for l in lg],label='forced attempt'))+'\n')
    print(tag,'RFQ',r['id'],mt,flush=True)
json.dump(R,open('rfqs.json','w'),default=str)

