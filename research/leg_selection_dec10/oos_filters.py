import json,re,random,statistics as st,collections,math
Y=json.load(open('ft_all_nba_prop.json'))
def fee(a): return 0.07*a*(1-a)
for r in Y: r['date']=r['tip'][:10]; r['game']=re.match(r'^KX\w+?-(\w+?)-',r['ticker']).group(1)
def rep(rs,label):
    if len(rs)<8: print(f'{label:52s} n={len(rs)} (too few)'); return
    a=st.mean(r['ask'] for r in rs);h=st.mean(r['hit'] for r in rs);f=st.mean(fee(r['ask']) for r in rs)
    print(f'{label:52s} n={len(rs):4d} hit {h:.3f} ask {a:.3f} hit-ask {h-a:+.3f} EV/$ {h/(a+f)-1:+.3f}')
def boot(rs,B=1000):
    random.seed(11); g=collections.defaultdict(list)
    for r in rs: g[(r['date'],r['game'])].append(r)
    ks=list(g); o=[]
    for _ in range(B):
        s=[]
        for k in (random.choice(ks) for _ in ks): s+=g[k]
        o.append(st.mean(x['hit']-x['ask'] for x in s))
    o.sort(); return round(o[int(.025*B)],3),round(o[int(.975*B)],3)
yes=[r for r in Y if r['side']=='yes' and 0.80<=r['ask']<0.96 and r.get('proj_min') is not None]
print('NBA YES props ask .80-.96 with proj_min:',len(yes),sorted({r['date'] for r in yes}))
for X in (22,26,30):
    print('=== filter: drop YES NBA prop legs with proj_min <',X)
    for name,sel in [('ALL (Dec3-10)',lambda r:True),('TRAIN Dec3-6',lambda r:r['date']<='2026-12-06'),('TEST Dec7-10',lambda r:r['date']>='2026-12-07'),('Dec10 only',lambda r:r['date']=='2026-12-10')]:
        S=[r for r in yes if sel(r)]
        rm=[r for r in S if r['proj_min']<X]; kp=[r for r in S if r['proj_min']>=X]
        rep(rm,f'  {name}: removed'); rep(kp,f'  {name}: kept')
        if len(rm)>=30: print('      removed hit-ask CI (game-cluster boot):',boot(rm))
# low-rung YES only
low=[r for r in yes if (r['market']=='player_threes' and r['thr']<=1) or (r['market'] in('player_rebounds','player_assists') and r['thr']<=2)]
print('=== low-rung YES only, proj_min<26')
for name,sel in [('TRAIN',lambda r:r['date']<='2026-12-06'),('TEST',lambda r:r['date']>='2026-12-07')]:
    S=[r for r in low if sel(r)]
    rep([r for r in S if r['proj_min']<26],f'  {name} removed'); rep([r for r in S if r['proj_min']>=26],f'  {name} kept')
# NO legs: same minutes filter? (low minutes help NO)
no=[r for r in Y if r['side']=='no' and 0.80<=r['ask']<0.96 and r.get('proj_min') is not None]
print('=== NO props by proj_min')
for lo,hi in [(0,22),(22,28),(28,32),(32,60)]:
    rep([r for r in no if lo<=r['proj_min']<hi],f'  NO proj_min [{lo},{hi})')
