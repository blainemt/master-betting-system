import json,time,urllib.request,os
R='/workspace/master-betting/'
res=set()
for l in open(R+'research/forward_tracker/results.jsonl'): res.add(json.loads(l)['ticker'])
out='kalshi_results_extra.jsonl'
have=set()
if os.path.exists(out):
    for l in open(out): have.add(json.loads(l)['ticker'])
rows=[json.loads(l) for l in open(R+'data/real_kalshi_combos.jsonl')]
want=set(); ev=set()
for r in rows:
    if r.get('event') in('accept_fill','accept_fill_reconstructed') and isinstance(r.get('legs'),list):
        for g in r['legs']:
            if g['ticker'] not in res:
                want.add(g['ticker']); ev.add(g['ticker'].rsplit('-',1)[0] if False else '-'.join(g['ticker'].split('-')[:2]))
print(len(want),'tickers',len(ev),'events',flush=True)
fh=open(out,'a'); done=set(have)
for e in sorted(ev):
    if any(t.startswith(e+'-') and t not in have for t in want) is False: continue
    url=f'https://api.elections.kalshi.com/trade-api/v2/markets?event_ticker={e}&limit=200'
    try:
        req=urllib.request.Request(url,headers={'Accept':'application/json','User-Agent':'Mozilla/5.0'})
        d=json.load(urllib.request.urlopen(req,timeout=30))
    except Exception as ex:
        print('warn',e,ex,flush=True); time.sleep(2); continue
    for m in d.get('markets',[]):
        if m['ticker'] in want and m['ticker'] not in done:
            fh.write(json.dumps(dict(ticker=m['ticker'],result=m.get('result'),status=m.get('status')))+'\n'); done.add(m['ticker'])
    fh.flush(); time.sleep(0.4)
print('done',len(done),flush=True)
