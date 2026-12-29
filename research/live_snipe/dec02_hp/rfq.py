"""Build Dec 2 high-payout forced-attempt tickets from pool.json (DP: min -ln(cal) s.t. posted mult >= target; <=2 legs/game; distinct players) and post OWN RFQs.
usage: rfq.py '<json spec>'   spec={"tag":{"games":[...],"posted":[v1,v2],"excl":[tags to avoid legs of]}}"""
import json,sys,math,itertools
from datetime import datetime
from zoneinfo import ZoneInfo
sys.path.insert(0,'/workspace/master-betting'); sys.path.insert(0,'/tmp'); import kq
P='/trade-api/v2'; PT=ZoneInfo('America/Los_Angeles'); TC=10600
LOG='/workspace/master-betting/research/bankroll_scaling/safe_leg_requote_log.jsonl'
D=json.load(open('pool.json')); C=D['legs']
for c in C: c['r']=c['p_hist']/(c['ask']+c['fee'])
SPEC=json.loads(sys.argv[1]); DRY='--dry' in sys.argv
try: R=json.load(open('rfqs.json'))
except Exception: R={}
STEP=0.02
def choose(games,M,used):
    lnM=math.log(M); NB=int(lnM/STEP)+40
    INF=1e9; dp={0:(0.0,[])}
    for g in games:
        L=[c for c in C if c['game']==g and c['t'] not in used]
        L=sorted(L,key=lambda c:-c['r'])[:14]
        opts=[(0,0.0,[])]
        for c in L: opts.append((-math.log(c['ask']),-math.log(c['p_hist']),[c]))
        for a,b in itertools.combinations(L,2):
            if a['player']==b['player']: continue
            opts.append((-math.log(a['ask'])-math.log(b['ask']),-math.log(a['p_hist'])-math.log(b['p_hist']),[a,b]))
        nd={}
        for k,(cost,ch) in dp.items():
            for gain,cc,legs in opts:
                kk=min(NB,k+int(round(gain/STEP)))
                if kk not in nd or cost+cc<nd[kk][0]: nd[kk]=(cost+cc,ch+legs)
        dp=nd
    kmin=int(math.ceil(lnM/STEP))
    ok=[(v[0],k,v[1]) for k,v in dp.items() if k>=kmin]
    if not ok: return None
    return min(ok,key=lambda x:x[0])[2]
for tag,sp in SPEC.items():
    used=set()
    for t in sp.get('excl',[]):
        used|={l['ticker'] for r in R.values() if r.get('tag','').startswith(t) for l in r['legs']}
    for vi,M in enumerate(sp['posted']):
        vt=f'{tag}{"abcdef"[vi]}'
        legs=choose(sp['games'],M,used)
        if not legs: print(vt,'no feasible set'); continue
        lg=[]
        for c in legs:
            lg.append(dict(ticker=c['t'],leg=c['player'],team=c['team'],game=c['game'],tip=c['tip'],market=c['ser'],line=f"{c['k']}+",side=c.get('side','yes'),live_ask=c['ask'],live_bid=c['bid'],model_p=c['model_p'],cal_p=c['cal_p'],cal_use=c['cal_use'],p_hist=c['p_hist'],fam_off=c['fam_off'],status=c['status'],ev=c['ev'],
              espn_status=c['espn_status'],off_status=c['off_status'],snap_status=c['snap_status'],fc_status=c['fc_status'],inj_age_min_at_tip=c['inj_age_min_at_tip'],fc_injury_fetched_at=c['fc_injury_fetched_at'],sport=c['lg']))
        pa=math.prod(l['live_ask'] for l in lg); cj=math.prod(l['cal_use'] for l in lg); mj=math.prod(l['model_p'] for l in lg); hj=math.prod(l['p_hist'] for l in lg)
        info=dict(tag=vt,base=tag,n_legs=len(lg),games=sorted({l['game'] for l in lg}),posted_mult=round(1/pa,2),ask_joint=pa,cal_joint=cj,model_joint=mj,hist_joint=hj,exp_miss=round(sum(1-l['model_p'] for l in lg),3))
        print(vt,len(lg),info['games'],'posted',info['posted_mult'],'cal_joint',f'{cj:.5f}','model_joint',f'{mj:.5f}','expmiss',info['exp_miss'],'hist_joint',f'{hj:.5f}')
        for l in lg: print('    ',l['game'],l['leg'],l['market'],l['line'],l['live_ask'],round(l['model_p'],3),round(l['cal_use'],3))
        import guards
        try: lg,_gr,_gp=guards.run_pre_rfq(lg,DRY)
        except guards.GuardError as _e: print(vt,'GUARD refuse:',_e); continue
        print(vt,'GUARDS price_dropped',len(_gr['price_dropped']),'inj_dropped',_gr['inj_dropped'],'overlap',_gr['overlap'])
        if DRY: continue
        s,j=kq.req('POST',P+'/multivariate_event_collections/KXMVECROSSCATEGORY-R',dict(selected_markets=[dict(market_ticker=l['ticker'],event_ticker=l['ev'],side='yes') for l in lg],with_market_payload=False))
        if s!=200: print(vt,'create fail',s,str(j)[:300]); continue
        mt=j['market_ticker']; s,r=kq.req('POST',P+'/communications/rfqs',dict(market_ticker=mt,target_cost_centi_cents=TC,rest_remainder=False))
        if s not in(200,201): print(vt,'rfq fail',s,r); continue
        R[vt]=dict(info,legs=lg,mve=mt,rfq=r['id'],tc=TC,ts_rfq=datetime.now(PT).isoformat(timespec='seconds'),inj_base=(_gp['status'] if _gp else {}),leg_set_hash=guards.leg_set_hash(lg),label='forced attempt/high-payout',pool_built=D['built_pt'],official_pdf=D['rep'],snap=D['snap'])
        json.dump(R,open('rfqs.json','w'),default=str)
        open(LOG,'a').write(json.dumps(dict(ts_pt=R[vt]['ts_rfq'],source='dec02_hp_forced',event='rfq_variant',tag=vt,mve=mt,ticker=mt,rfq=r['id'],tc=TC,n_legs=len(lg),posted_mult=info['posted_mult'],cal_joint=cj,legs=[dict(t=l['ticker'],bid=l['live_bid'],ask=l['live_ask'],model_p=l['model_p']) for l in lg]),default=str)+'\n')
