import json, re, sys
sys.path.insert(0,'/workspace/master-betting')
from research.codex_nov5_spec_alts.score_spec import key as K
P=json.load(open('pool.json')); M=json.load(open('live_markets.json')); inj=json.load(open('espn_injuries_nba.json'))
ST={}
for t in inj.get('injuries') or []:
    for i in t.get('injuries') or []:
        n=(i.get('athlete') or {}).get('displayName') or ''
        if n: ST[K(n)]=(i.get('status') or '', (i.get('shortComment') or '')[:120])
out=[]
for r in P:
    m=M.get(r['kalshi_ticker'])
    if not m: continue
    ya=float(m.get('yes_ask_dollars') or 0); yb=float(m.get('yes_bid_dollars') or 0)
    st=ST.get(K(r['player']),('',''))[0] if r['player'] else ''
    out.append(dict(r, ask=ya, bid=yb, status=m.get('status'), event=m.get('event_ticker'), inj=st, gap=r['hit_prob']-ya))
json.dump(out,open('cands.json','w'),default=str)
ok=[c for c in out if c['ask']>=0.75 and c['hit_prob']>=0.80 and c['gap']<0.08 and c['ask']-c['bid']<=0.06 and c['status']=='active']
print(len(out),len(ok))
for c in sorted(ok,key=lambda c:(c['start_utc'],c['game'],-c['hit_prob'])):
    print(f"{c['start_pt']:9} {c['game'][:30]:30} {str(c['who'])[:22]:22} {c['strike'][:22]:22} ask={c['ask']:.2f} bid={c['bid']:.2f} m={c['hit_prob']:.3f} raw={c['raw_p']:.3f} gap={c['gap']:+.3f} core={c['core']} bl={c['blowout_high']} inj={c['inj']} unc={c['uncalibrated']}")
