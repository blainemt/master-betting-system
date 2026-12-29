import gzip,json,random,math,collections,sys
D=sys.argv[1] if len(sys.argv)>1 else '/workspace/master-betting/research/live_game/forward/2026-12-08/'
rows=[json.loads(l) for l in gzip.open(D+'v1_forward_rows.jsonl.gz','rt')]
def ll(p,y):
    p=min(max(p,1e-6),1-1e-6); return -(y*math.log(p)+(1-y)*math.log(1-p))
def tb(r):
    if r['in_ot']: return 'OT'
    s=r['sec_rem']
    if s>=2160: return 'Q1'
    if s>=1440: return 'Q2'
    if s>=720: return 'Q3'
    if s>=360: return 'Q4_12_6'
    if s>=180: return 'Q4_6_3'
    if s>=60: return 'Q4_3_1'
    return 'Q4_1_0'
random.seed(7)
def boot(sub,f,B=2000):
    g=collections.defaultdict(list)
    for r in sub: g[r['event_id']].append(f(r))
    keys=list(g); out=[]
    for _ in range(B):
        s=n=0
        for k in random.choices(keys,k=len(keys)): s+=sum(g[k]); n+=len(g[k])
        out.append(s/n)
    out.sort(); return out[int(.05*B)],out[int(.95*B)]
def rep(name,sub):
    if not sub: print(name,'n=0'); return
    n=len(sub); G=len({r['event_id'] for r in sub})
    hit=sum(r['result'] for r in sub)/n; mp=sum(r['model'] for r in sub)/n; ma=sum(r['ask'] for r in sub)/n
    db=lambda r:(r['model']-r['result'])**2-(r['ask']-r['result'])**2
    dl=lambda r:ll(r['model'],r['result'])-ll(r['ask'],r['result'])
    bd=sum(map(db,sub))/n; ld=sum(map(dl,sub))/n
    bi=boot(sub,db); li=boot(sub,dl)
    print(f"{name}: n={n} games={G} hit={hit:.3f} mean_model={mp:.3f} mean_ask={ma:.3f} dBrier={bd:+.4f} [{bi[0]:+.4f},{bi[1]:+.4f}] dLogLoss={ld:+.4f} [{li[0]:+.4f},{li[1]:+.4f}]")
rep('ALL',rows)
for m in ['SPREAD','TOTAL','ML']: rep(m,[r for r in rows if r['market']==m])
rep('ask>=0.75',[r for r in rows if r['ask']>=0.75])
for b in ['Q1','Q2','Q3','Q4_12_6','Q4_6_3','Q4_3_1','Q4_1_0','OT']: rep('time '+b,[r for r in rows if tb(r)==b])
pk=[r for r in rows if r['model']>=r['ask']+0.03]
if pk:
    pl=lambda r:r['result']-r['ask']
    n=len(pk); print(f"PAPER YES (model>=ask+0.03): n={n} games={len({r['event_id'] for r in pk})} hit={sum(r['result'] for r in pk)/n:.3f} mean_ask={sum(r['ask'] for r in pk)/n:.3f} mean_model={sum(r['model'] for r in pk)/n:.3f} pre-fee P/L per $1-payout contract={sum(map(pl,pk))/n:+.4f} 90%CI={boot(pk,pl)}")
    for m in ['SPREAD','TOTAL','ML']:
        s=[r for r in pk if r['market']==m]
        if s: print(f"  {m}: n={len(s)} hit={sum(r['result'] for r in s)/len(s):.3f} mean_ask={sum(r['ask'] for r in s)/len(s):.3f} P/L={sum(map(pl,s))/len(s):+.4f}")
print('games', len({r['event_id'] for r in rows}), 'max_ts', max(r['timestamp'] for r in rows))
