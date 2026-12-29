exec(open('/tmp/kq.py').read().split('import sys')[0])
import sys as _sys; _sys.path.insert(0,'/workspace/master-betting'); from research.live_snipe import quote_accept as qa  # 2026-10-29 gate
import json,time,sys
LOG='/workspace/master-betting/data/live_snipe/combos_2026-10-21.jsonl'
b=json.load(open('/tmp/b8.json'))
def j(s,*a):
    try: return req(*a)
    except Exception as e: return ('empty',None)
for k,v in b.items():
    if not all(l['ok'] and 0.55<=l['ask']<=0.90 for l in v['legs']): print(k,'leg rule fail'); v['bad']=1
t_start=time.time(); deadline=time.time()+max(45,qa.MAX_COLLECT_S+15)
while time.time()<deadline:
    best=None
    for k,v in b.items():
        if v.get('bad') or not v.get('rfq'): continue
        s,q=req('GET',f"/trade-api/v2/communications/quotes?rfq_creator_user_id=<redacted>&market_ticker={v['market']}")
        for x in q.get('quotes') or []:
            if x['rfq_id']!=v['rfq'] or x['status']!='open': continue
            y=1-float(x['no_bid_dollars'])
            if qa.acceptable(y,v['prod_ask']) and v['target_cost']/y>=float(sys.argv[1]) and (best is None or y<best[0]): best=(y,k,x['id'],v)
    if best and time.time()-t_start<qa.MIN_COLLECT_S: best=None   # collect quotes first
    if best:
        y,k,Q,v=best; MT=v['market']
        s,p=req('GET',f'/trade-api/v2/portfolio/positions?ticker={MT}')
        if p.get('market_positions'): print('already pos'); break
        t0=time.time(); r=j(0,'PUT',f"/trade-api/v2/communications/rfqs/{v['rfq']}/quotes/{Q}/accept",{"accepted_side":"no"})
        print('accept',k,Q,round(y,4),r)
        open(LOG,'a').write(json.dumps(dict(stage='accept_sent',tag='bet8_'+k,ts=t0,rfq=v['rfq'],quote=Q,market=MT,yes=y,resp=str(r)))+'\n')
        time.sleep(4)
        s,qq=req('GET',f'/trade-api/v2/communications/quotes/{Q}'); qq=qq.get('quote',qq)
        s,p=req('GET',f'/trade-api/v2/portfolio/positions?ticker={MT}')
        print('post',qq.get('status'),qq.get('executed_ts'),p.get('market_positions'))
        if p.get('market_positions') or qq.get('executed_ts'): print('FILLED',k); json.dump(dict(k=k,Q=Q,y=y),open('/tmp/b8_fill.json','w')); break
    time.sleep(3)
for k,v in b.items():
    if v.get('rfq'): j(0,'DELETE',f"/trade-api/v2/communications/rfqs/{v['rfq']}")
print('done')
