"""QUOTE-ONLY RFQ ladder study helpers (Dec 1 2026). NEVER accepts a quote, never orders/cancels orders/moves money.
Only allowed calls: GET anything; POST multivariate_event_collections/*(create combo market); POST /communications/rfqs; DELETE /communications/rfqs/{id}."""
import json,sys,math,time,random,csv,os,re
from datetime import datetime,timezone,timedelta
from zoneinfo import ZoneInfo
sys.path.insert(0,'/workspace/master-betting/research/live_snipe'); import kq
P='/trade-api/v2'; PT=ZoneInfo('America/Los_Angeles'); UID='<redacted>'; SELF='<redacted>'
HERE=os.path.dirname(os.path.abspath(__file__))
CSVP='/workspace/master-betting/research/market_scout/RFQ_LADDER_2026-12-01.csv'
CREATED=HERE+'/rfqs_created.jsonl'
COLL='KXMVECROSSCATEGORY-R'
def req(m,path,body=None):
    if m=='GET': pass
    elif m=='POST' and (path.startswith(P+'/multivariate_event_collections/') or path==P+'/communications/rfqs'): pass
    elif m=='DELETE' and re.fullmatch(re.escape(P)+r'/communications/rfqs/[0-9a-f-]{36}',path): pass
    else: raise RuntimeError('blocked call '+m+' '+path)
    if 'quotes' in path and m!='GET': raise RuntimeError('blocked')
    return kq.req(m,path,body)
def fee1(p): return 0.07*p*(1-p)   # per-contract taker fee (unrounded)
def now_utc(): return datetime.now(timezone.utc)
SERIES=['KXNBAGAME','KXNBASPREAD','KXNBATOTAL','KXNHLGAME','KXNHLSPREAD','KXNHLTOTAL']
def fetch_markets(series=SERIES):
    M=[]
    for ser in series:
        cur=''
        while True:
            s,j=req('GET',P+f'/markets?series_ticker={ser}&status=open&limit=1000'+(('&cursor='+cur) if cur else ''))
            if s!=200: print('fetch fail',ser,s); break
            M+=j['markets']; cur=j.get('cursor')
            if not cur: break
    return M
def leg_view(m,side):
    if side=='yes': a=float(m['yes_ask_dollars']); b=float(m['yes_bid_dollars'])
    else: a=float(m['no_ask_dollars']); b=float(m['no_bid_dollars'])
    return dict(t=m['ticker'],ev=m['event_ticker'],side=side,ask=a,bid=b,sub=(m['yes_sub_title'] if side=='yes' else m.get('no_sub_title','')),strike=m.get('floor_strike'),start=m['occurrence_datetime'])
def game_of(ev): return ev.split('-')[1]
def kind_of(ev): 
    s=ev.split('-')[0]; return 'game' if s.endswith('GAME') else 'spread' if s.endswith('SPREAD') else 'total'
def build_pools(M,band,min_start_min=25):
    """per game, ordered legs list consistent (no contradictions). band='mixed'(ask .45-.88) or 'high'(ask .90-.985). returns {game:[legs]}"""
    lim=now_utc()+timedelta(minutes=min_start_min)
    by={}
    for m in M:
        if m['status']!='active': continue
        if datetime.fromisoformat(m['occurrence_datetime'].replace('Z','+00:00'))<lim: continue
        if game_of(m['event_ticker']).startswith(datetime.now(PT).strftime('%y%b%d').upper()): continue  # skip today's games (start times unreliable)
        by.setdefault(game_of(m['event_ticker']),[]).append(m)
    pools={}
    lo,hi=(0.45,0.88) if band=='mixed' else (0.90,0.985)
    for g,ms in by.items():
        kinds={kind_of(m['event_ticker']) for m in ms}
        if kinds!={'game','spread','total'}: continue
        legs={'game':[],'spread':[],'total':[]}
        # favourite = team whose game market yes ask is higher
        gm=[m for m in ms if kind_of(m['event_ticker'])=='game']
        fav=max(gm,key=lambda m:float(m['yes_ask_dollars'])); favcode=fav['ticker'].rsplit('-',1)[1]
        if band=='mixed':
            if lo<=float(fav['yes_ask_dollars'])<=hi: legs['game'].append(leg_view(fav,'yes'))
            for m in ms:
                k=kind_of(m['event_ticker'])
                if k=='spread' and m['ticker'].rsplit('-',1)[1].startswith(favcode):
                    l=leg_view(m,'yes')
                    if lo<=l['ask']<=hi and l['bid']>0: legs['spread'].append(l)
                if k=='total':
                    l=leg_view(m,'yes')
                    if lo<=l['ask']<=hi and l['bid']>0: legs['total'].append(l)
        else:
            for m in ms:
                k=kind_of(m['event_ticker'])
                if k=='spread':
                    # NO on underdog-wins-by-over-x and NO on fav-wins-by-over-big-x are consistent with each other
                    isfav=m['ticker'].rsplit('-',1)[1].startswith(favcode)
                    l=leg_view(m,'no') 
                    if lo<=l['ask']<=hi and l['bid']>0 and (not isfav or (m.get('floor_strike') or 0)>=20): legs['spread'].append(l)
                    if isfav:
                        ly=leg_view(m,'yes')
                        if lo<=ly['ask']<=hi and ly['bid']>0: legs['spread'].append(ly)
                if k=='total':
                    l=leg_view(m,'yes')
                    if lo<=l['ask']<=hi and l['bid']>0: legs['total'].append(l)
                if k=='game':
                    l=leg_view(m,'yes')
                    if lo<=l['ask']<=hi: legs['game'].append(l)
        # drop contradictory: spreads mixing fav YES with underdog NO is consistent; fav NO(big) with fav YES(small) consistent
        pools[g]={k:v for k,v in legs.items()}
    return pools
def order_game(pool,rng):
    """interleave kinds: game, spread, total, spread, total ... seeded random within kind"""
    q={k:list(v) for k,v in pool.items()}
    for k in q: rng.shuffle(q[k])
    out=[]; seq=['game','spread','total']
    while any(q.values()):
        for k in seq:
            if q[k]: out.append(q[k].pop())
        seq=['spread','total']
    return out
def pick_games(pools,n,rng,mincap=1):
    g=[g for g,p in pools.items() if sum(len(v) for v in p.values())>=mincap]
    rng.shuffle(g); return g[:n]
def alloc(caps,total):
    """distribute total legs over games as evenly as capacity allows; caps={game:cap}"""
    n={g:0 for g in caps}; left=total
    while left>0:
        prog=False
        for g in caps:
            if left>0 and n[g]<caps[g]: n[g]+=1; left-=1; prog=True
        if not prog: break
    return n,left
def refresh_legs(legs):
    """live re-quote asks for chosen legs; returns new legs (or None if any inactive/started)"""
    ts=sorted({l['t'] for l in legs}); A={}
    for i in range(0,len(ts),100):
        s,j=req('GET',P+'/markets?limit=200&tickers='+','.join(ts[i:i+100]))
        if s!=200: return None
        A.update({m['ticker']:m for m in j['markets']})
    out=[]; lim=now_utc()+timedelta(minutes=10)
    for l in legs:
        m=A.get(l['t'])
        if not m or m['status']!='active': return None
        if datetime.fromisoformat(m['occurrence_datetime'].replace('Z','+00:00'))<lim: return None
        v=leg_view(m,l['side']); 
        if not (0<v['ask']<1): return None
        out.append(v)
    return out
def create_rfq(legs,tc,tag,coll=COLL):
    sel=[dict(market_ticker=l['t'],event_ticker=l['ev'],side=l['side']) for l in legs]
    s,j=req('POST',P+'/multivariate_event_collections/'+coll,dict(selected_markets=sel,with_market_payload=False))
    if s!=200: return None,('combo',s,str(j)[:900])
    mt=j['market_ticker']
    s,r=req('POST',P+'/communications/rfqs',dict(market_ticker=mt,target_cost_centi_cents=tc,rest_remainder=False))
    if s not in(200,201): return None,('rfq',s,str(r)[:300],mt)
    open(CREATED,'a').write(json.dumps(dict(ts=datetime.now(PT).isoformat(timespec='seconds'),rfq=r['id'],mve=mt,tag=tag,n=len(legs)))+'\n')
    return dict(rfq=r['id'],mve=mt,ts=datetime.now(PT).isoformat(timespec='seconds'),ts_epoch=time.time()),None
def read_quotes(rid):
    s,q=req('GET',P+f'/communications/quotes?rfq_creator_user_id={UID}&rfq_id={rid}&limit=100')
    if s!=200: return None,s
    qs=[x for x in q.get('quotes') or [] if x.get('rfq_id')==rid and x.get('status')=='open' and not str(x.get('creator_id','')).startswith(SELF)]
    return qs,s
def delete_rfq(rid):
    s,j=req('DELETE',P+'/communications/rfqs/'+rid); return s,j
def stats(legs):
    a=sorted(l['ask'] for l in legs); n=len(a)
    med=a[n//2] if n%2 else (a[n//2-1]+a[n//2])/2
    pa=math.prod(a); pf=math.prod(l['ask']+fee1(l['ask']) for l in legs)
    return pa,pf,a[0],med,a[-1]
