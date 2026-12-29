"""usage: run.py <batch> [TC]  — creates RFQs for a batch spec, waits for quotes, records CSV rows, deletes the RFQs. NEVER accepts a quote."""
import sys; sys.path.insert(0,'/workspace/master-betting/research/live_snipe/rfq_ladder')
from lib import *
import statistics
NFLSER=['KXNFLGAME','KXNFLSPREAD','KXNFLTOTAL','KXNFLTEAMTOTAL','KXNFLPASSYDS','KXNFLRECYDS','KXNFLRSHYDS','KXNFLREC','KXNFLTD','KXNFLPASSTDS']
def nfl_universe():
    M=[]
    for s in NFLSER: M+=fetch_markets([s])
    return M
def nfl_slots(M,band,min_start_min=60):
    lim=now_utc()+timedelta(minutes=min_start_min); lo,hi={'mixed':(0.20,0.89),'mid':(0.80,0.95),'high':(0.90,0.985)}[band]
    G={}
    for m in M:
        if m['status']!='active': continue
        if datetime.fromisoformat(m['occurrence_datetime'].replace('Z','+00:00'))<lim: continue
        g=game_of(m['event_ticker']); ser=m['event_ticker'].split('-')[0]; last=m['ticker'].split('-')
        if ser in('KXNFLGAME','KXNFLSPREAD'): slot='result'
        elif ser=='KXNFLTOTAL': slot='total'
        elif ser=='KXNFLTEAMTOTAL': continue  # team totals + spread/total trigger implied-duplicate rejections
        else: slot='p_'+last[2]
        sides=['yes'] if band=='mixed' else ['yes','no']
        for sd in sides:
            l=leg_view(m,sd)
            if lo<=l['ask']<=hi and l['bid']>0: G.setdefault(g,{}).setdefault(slot,[]).append(l)
    return G
def nfl_legs(G,g,n,rng):
    """n legs in game g: result,total,team totals first (random subset order) then players; one candidate per slot"""
    sl=G[g]; head=[s for s in sl if not s.startswith('p_')]; pl=[s for s in sl if s.startswith('p_')]
    rng.shuffle(head); rng.shuffle(pl); order=head+pl
    return [rng.choice(sl[s]) for s in order[:n]]
def csvrow(d):
    new=not os.path.exists(CSVP)
    cols=['test','variant','rfq_id','n_legs','n_games','legs_per_game_max','allowed_leg_misses','ts','quote_best_yes_price','quote_multiple','n_quotes','product_leg_asks','product_leg_asks_after_leg_fee','combo_allin_price_per_contract','ratio_quote_over_product_raw','ratio_quote_over_product_net_of_fees','leg_ask_min','leg_ask_median','leg_ask_max','notes']
    with open(CSVP,'a',newline='') as f:
        w=csv.DictWriter(f,cols); 
        if new: w.writeheader()
        w.writerow({c:d.get(c,'') for c in cols})
def make_ticket(spec,pools_cache,rng):
    pass
def record(spec,legs,r,qs,err,tc,extra=''):
    n=len(legs); gl=[game_of(l['ev']) for l in legs]; import collections; cg=collections.Counter(gl)
    pa,pf,mn,md,mx=stats(legs); d=dict(test=spec['test'],variant=spec['variant'],rfq_id=(r or {}).get('rfq',''),n_legs=n,n_games=len(cg),legs_per_game_max=max(cg.values()),allowed_leg_misses=0,ts=(r or {}).get('ts',''),product_leg_asks='%.6g'%pa,product_leg_asks_after_leg_fee='%.6g'%pf,leg_ask_min=mn,leg_ask_median=round(md,4),leg_ask_max=mx)
    notes=[extra,'tc_cc=%s'%tc,'legs_per_game=%s'%dict(cg) if len(cg)<=6 else '']
    if err: notes.append('ERR %s'%(err,))
    if qs is not None:
        ys=sorted(1-float(q['no_bid_dollars']) for q in qs if q.get('no_bid_dollars') is not None and 0<1-float(q['no_bid_dollars'])<1)
        d['n_quotes']=len(ys)
        if ys:
            y=ys[0]; fee=fee1(y); d['quote_best_yes_price']=round(y,4); d['quote_multiple']=round(1/y,3); d['combo_allin_price_per_contract']=round(y+fee,5)
            d['ratio_quote_over_product_raw']=round(pa/y,4); d['ratio_quote_over_product_net_of_fees']=round(pf/(y+fee),4)
            notes.append('quote_yes_prices min/med/max=%.4f/%.4f/%.4f'%(ys[0],statistics.median(ys),ys[-1]))
    d['notes']='; '.join(x for x in notes if x)
    csvrow(d); return d
def run_batch(items,tc,wait=45):
    """items: list of dict(test,variant,legs). create all, wait, read, delete, record."""
    live=[]
    for it in items:
        legs=refresh_legs(it['legs'])
        if legs is None: print('skip (refresh failed/started)',it['variant']); record(it,it['legs'],None,None,'refresh failed or game started',tc); continue
        err=None
        for attempt in range(4):
            r,err=create_rfq(legs,tc,it['test']+'|'+it['variant'])
            if r: break
            if err and err[0]=='combo' and 'duplicated_legs' in err[2]:
                m=re.search(r"'details': '([^']*)'",err[2]); bad=(m.group(1).split(',')[-1] if m else '')
                legs=[l for l in legs if l['t']!=bad]
                if len(legs)<2: break
            else: break
        if r: live.append((it,legs,r)); print('created',it['variant'],len(legs),r['rfq'][:8],flush=True)
        else: print('FAIL',it['variant'],err); record(it,legs,None,None,err,tc)
    if not live: return
    t0=max(r['ts_epoch'] for _,_,r in live); time.sleep(max(0,wait-(time.time()-t0)))
    try:
        res=[]
        for it,legs,r in live:
            qs,s=read_quotes(r['rfq']); res.append((it,legs,r,qs,s))
        time.sleep(15)  # second look: keep the better of two reads
        for i,(it,legs,r,qs,s) in enumerate(res):
            qs2,s2=read_quotes(r['rfq'])
            if qs2 is not None and (qs is None or len(qs2)>=len(qs)): qs=qs2
            res[i]=(it,legs,r,qs,s)
    finally:
        for it,legs,r in live:
            for k in range(3):
                s,j=delete_rfq(r['rfq']); 
                if s in(200,204,404): break
                time.sleep(1)
            print('deleted',r['rfq'][:8],s)
    for it,legs,r,qs,s in res:
        d=record(it,legs,r,qs,None if qs is not None else 'quote read http %s'%s,tc)
        print(it['test'],it['variant'],d['n_legs'],d['n_games'],'nq',d.get('n_quotes'),'y',d.get('quote_best_yes_price'),'raw',d.get('ratio_quote_over_product_raw'),'net',d.get('ratio_quote_over_product_net_of_fees'),flush=True)
