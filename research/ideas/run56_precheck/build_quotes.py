# Ideas Bot run 56 pre-check: normalize RFQ quote records from the requote log (read-only).
import json, collections
SRC='research/bankroll_scaling/safe_leg_requote_log.jsonl'
rows=[json.loads(l) for l in open(SRC)]
legs_by_rfq={}; meta={}; best={}
def legkey(L):
    if isinstance(L,str): return (L,None,None)
    t=L.get('ticker') or L.get('t'); s=L.get('side'); a=L.get('live_ask', L.get('ask', L.get('pool_ask')))
    return (t,s,a)
def addq(rfq,mult,ts):
    if mult and mult>0:
        if rfq not in best or mult>best[rfq][0]: best[rfq]=(mult,ts)
for r in rows:
    items=[r]+list(r.get('sets') or [])
    for it in items:
        if not isinstance(it,dict): continue
        rfq=it.get('rfq'); 
        if not rfq or not isinstance(rfq,str): continue
        L=it.get('legs')
        if isinstance(L,list) and L:
            legs_by_rfq[rfq]=[legkey(x) for x in L]
        if it.get('posted_mult'): meta.setdefault(rfq,{})['posted']=it['posted_mult']
        meta.setdefault(rfq,{}).setdefault('ts',it.get('ts_rfq') or r.get('ts_pt'))
        meta[rfq].setdefault('src',r['source']); meta[rfq].setdefault('tag',it.get('tag') or r.get('tag'))
        if it.get('n_legs'): meta[rfq]['n_legs']=it['n_legs']
        if it.get('quoted_mult'): addq(rfq,it['quoted_mult'],r.get('ts_pt'))
        by=it.get('best_yes', it.get('best_yes_price'))
        if isinstance(by,(int,float)) and by>0: addq(rfq,1/by,r.get('ts_pt'))
        for q in it.get('quotes') or []:
            if isinstance(q,dict) and q.get('no_bid_dollars'):
                y=1-float(q['no_bid_dollars'])
                if y>0: addq(rfq,1/y,q.get('created_ts'))
out=[]
for rfq,m in meta.items():
    out.append(dict(rfq=rfq,src=m.get('src'),tag=m.get('tag'),ts=m.get('ts'),posted=m.get('posted'),n_legs=m.get('n_legs'),
        best_mult=best.get(rfq,(None,))[0],legs=legs_by_rfq.get(rfq)))
json.dump(out,open('research/ideas/run56_precheck/quotes_norm.json','w'))
c=collections.Counter((o['legs'] is not None, o['best_mult'] is not None, o['posted'] is not None) for o in out)
print(len(out), c)
