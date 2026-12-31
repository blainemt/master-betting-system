import importlib.util, json, glob
spec=importlib.util.spec_from_file_location('kq','/tmp/kq.py'); kq=importlib.util.module_from_spec(spec); spec.loader.exec_module(kq)
out={}
for f in sorted(glob.glob('/workspace/master-betting/data/real_bets/2026-12-30_*.json')):
    d=json.load(open(f))
    res=[]
    for l in d.get('legs') or []:
        t=l.get('market_ticker') or l.get('ticker')
        st,b=kq.req('GET','/trade-api/v2/markets/'+t); m=(b or {}).get('market',b) or {}
        res.append({"side": str(l.get('side')).lower(), "status": m.get('status'), "result": m.get('result'), "title": (l.get('title') or '')[:50], "ticker": t})
    openl=[x for x in res if x["result"] not in ('yes','no')]
    lost=[x for x in res if x["result"] in ('yes','no') and x["side"]!=x["result"]]
    hold = "lost" if lost else ("won" if not openl else "unsettled")
    out[d['ticket']]={"hold": hold, "payout": d.get('payout'), "contracts": d.get('contracts'), "lost": lost, "open": openl}
    print(d['ticket'], hold, 'legs', len(res), 'unsettled', len(openl), 'lost', len(lost), 'payout', d.get('payout'))
    for x in lost+openl: print('    ', x["side"], x["status"], x["result"], x["title"], x["ticker"])
json.dump(out, open('/workspace/master-betting/research/cashout_thesis/hold_from_legs.json','w'), indent=1)
