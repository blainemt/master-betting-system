"""Round 2: fetch settled results (public Kalshi GET, paced) for tracker + real-ticket legs not yet graded. Appends to kalshi_results_extra.jsonl"""
import json,time,urllib.request,os,datetime,re
R='/workspace/master-betting/'
have=set()
for l in open(R+'research/forward_tracker/results.jsonl'): have.add(json.loads(l)['ticker'])
out='kalshi_results_extra.jsonl'
if os.path.exists(out):
    for l in open(out):
        d=json.loads(l)
        if d.get('status') in('finalized','settled','determined'): have.add(d['ticker'])
now=datetime.datetime.now(datetime.timezone.utc)
want=set()
for l in open(R+'research/forward_tracker/log.jsonl'):
    d=json.loads(l)
    if d['ticker'] in have: continue
    if d['tip']<now.astimezone().isoformat(): want.add(d['ticker'])
for l in open(R+'data/real_kalshi_combos.jsonl'):
    r=json.loads(l)
    if r.get('event') in('accept_fill','accept_fill_reconstructed') and isinstance(r.get('legs'),list):
        for g in r['legs']:
            if g['ticker'] not in have: want.add(g['ticker'])
ev={'-'.join(t.split('-')[:2]) for t in want}
print(len(want),'tickers',len(ev),'events',flush=True)
fh=open(out,'a'); done=set()
for e in sorted(ev):
    url=f'https://api.elections.kalshi.com/trade-api/v2/markets?event_ticker={e}&limit=200'
    try:
        req=urllib.request.Request(url,headers={'Accept':'application/json','User-Agent':'Mozilla/5.0'})
        d=json.load(urllib.request.urlopen(req,timeout=30))
    except Exception as ex:
        print('warn',e,ex,flush=True); time.sleep(2); continue
    for m in d.get('markets',[]):
        if m['ticker'] in want and m['ticker'] not in done and m.get('status') in('finalized','settled','determined'):
            fh.write(json.dumps(dict(ticker=m['ticker'],result=m.get('result'),status=m.get('status')))+'\n'); done.add(m['ticker'])
    fh.flush(); time.sleep(0.35)
print('done newly graded',len(done),flush=True)
