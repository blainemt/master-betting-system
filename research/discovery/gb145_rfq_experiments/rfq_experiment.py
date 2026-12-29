import sys, json, time, math, datetime as dt
sys.path.insert(0,'/workspace/master-betting')
from research.live_snipe import kq
PT=dt.timezone(dt.timedelta(hours=-8))
UID='<redacted>'
WAIT=9.0

def price(t):
    s,b=kq.req('GET',f'/trade-api/v2/markets/{t}')
    m=(b or {}).get('market') or {}
    f=lambda x: float(x) if x not in (None,'') else None
    return dict(status=m.get('status'), yes_ask=f(m.get('yes_ask_dollars')), yes_bid=f(m.get('yes_bid_dollars')),
                no_ask=f(m.get('no_ask_dollars')), no_bid=f(m.get('no_bid_dollars')),
                yes_ask_size=f(m.get('yes_ask_size_fp')), yes_bid_size=f(m.get('yes_bid_size_fp')),
                sub=m.get('yes_sub_title'), event=m.get('event_ticker'))

def run_combo(name, legs):
    rec=dict(name=name, ts_pt=dt.datetime.now(PT).isoformat(timespec='seconds'), legs=[])
    for l in legs:
        p=price(l['ticker']); p.update(l); rec['legs'].append(p)
    sel=[dict(market_ticker=l['ticker'], event_ticker=l['event_ticker'], side=l['side']) for l in legs]
    s,b=kq.req('POST','/trade-api/v2/multivariate_event_collections/KXMVECROSSCATEGORY-R', dict(selected_markets=sel, with_market_payload=False))
    rec['collection_status']=s
    if s!=200:
        rec['error']=str(b)[:400]; return rec
    mt=b['market_ticker']; rec['market_ticker']=mt
    s,b=kq.req('POST','/trade-api/v2/communications/rfqs', dict(market_ticker=mt, target_cost_centi_cents=50000, rest_remainder=False))
    rec['rfq_status']=s
    if s not in (200,201):
        rec['error']=str(b)[:400]; return rec
    rid=b['id']; rec['rfq_id']=rid
    try:
        time.sleep(WAIT)
        s,b=kq.req('GET',f'/trade-api/v2/communications/quotes?rfq_creator_user_id={UID}&rfq_id={rid}&limit=100')
        qs=(b or {}).get('quotes') or []
        time.sleep(3)
        s2,b2=kq.req('GET',f'/trade-api/v2/communications/quotes?rfq_creator_user_id={UID}&rfq_id={rid}&limit=100')
        qs2=(b2 or {}).get('quotes') or []
        if len(qs2)>len(qs): qs=qs2
        rec['quotes']=qs
    finally:
        s,b=kq.req('DELETE',f'/trade-api/v2/communications/rfqs/{rid}')
        rec['delete_status']=s
    asks=[]
    for l in rec['legs']:
        a=l['yes_ask'] if l['side']=='yes' else l['no_ask']
        asks.append(a)
    rec['posted_mult']=math.prod(1/a for a in asks if a) if all(asks) else None
    best=None; per={}
    for q in qs:
        nb=float(q.get('no_bid_dollars') or 0)
        if nb<=0: continue
        px=round(1-nb,6)
        c=q.get('creator_id')
        if c not in per or px<per[c]: per[c]=px
        if best is None or px<best: best=px
    rec['best_yes_price']=best
    rec['best_mult']=(1/best) if best else None
    rec['n_quotes']=len(qs)
    rec['per_maker_price']=per
    return rec

if __name__=='__main__':
    spec=json.load(open(sys.argv[1])); out=sys.argv[2]
    results=[]
    for c in spec:
        r=run_combo(c['name'], c['legs'])
        results.append(r)
        print(c['name'], 'legs',len(c['legs']), 'quotes',r.get('n_quotes'), 'best_px',r.get('best_yes_price'), 'best_mult', None if not r.get('best_mult') else round(r['best_mult'],3), 'posted', None if not r.get('posted_mult') else round(r['posted_mult'],3), 'del',r.get('delete_status'), r.get('error',''), flush=True)
        json.dump(results, open(out,'w'), indent=1)
        time.sleep(1.5)
