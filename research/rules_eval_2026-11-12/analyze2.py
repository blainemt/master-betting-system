"""(1) P(win) of a 100x all-in ticket (posted 100/0.914=109.4x) built only from legs of each ask bucket, using OOS (H) hit rates:
P = (1/109.4)^(ln hit_b / ln ask_b); night-cluster bootstrap. (2) Ticket-level check in H: expected wins (product of asks / model) vs actual.
(3) Cross-ticket game sharing: simulated P(>=1 win) for 3 tickets, shared vs disjoint games, with measured same-game corr."""
import json,math,random,collections
exec(open('analyze.py').read().split("res={'counts'")[0])
M=100/0.914
out={}
for lo,hi in ((.60,.70),(.70,.75),(.75,.80),(.80,.85),(.85,.90),(.90,.97),(.75,.97),(.70,.97),(.80,.97)):
    B=[x for x in H if x['a'] is not None and x['p'] is not None and lo<=min(x['p'],x['a'])<hi]
    G={};[G.setdefault(x['night'],[]).append(x) for x in B];gs=list(G)
    def pw(X):
        h=sum(x['y'] for x in X)/len(X);a=sum(x['a'] for x in X)/len(X)
        if h>=1:h=1-0.5/len(X)
        return (1/M)**(math.log(h)/math.log(a)),math.log(M)/-math.log(a)
    p0,n0=pw(B);random.seed(3);bs=[]
    for _ in range(2000):
        s=[x for g in [random.choice(gs) for _ in gs] for x in G[g]];bs.append(pw(s)[0])
    bs.sort();out[f'{lo:.2f}-{hi:.2f}']=dict(n=len(B),legs_needed=round(n0,1),p_win=round(p0*100,2),ci=[round(bs[50]*100,2),round(bs[1949]*100,2)],
        breakeven=round(100/100,2),ev_per_dollar=round(p0*100,2))
res2={'pwin_100x_allin_by_floor_pct':out,'note':'fair legs (hit=ask) give p_win=0.91% and EV 0.914/$ regardless of floor'}
# ticket level H
T=collections.defaultdict(list)
for l in json.load(open('history_legs.json'))['legs']:T[(l['date'],l['ticket'])].append(l)
tk=[];
for k,L in T.items():
    if any(l['hit'] is None for l in L) or any(l['ask'] is None for l in L):continue
    pa=math.prod(l['ask'] for l in L);pm=math.prod(l['p'] for l in L if l['p'] is not None)
    tk.append(dict(t=k,n=len(L),pa=pa,pm=pm,win=int(all(l['hit'] for l in L)),misses=sum(1-l['hit'] for l in L),exp_miss=sum(1-l['ask'] for l in L)))
res2['H_tickets']=dict(n=len(tk),wins=sum(t['win'] for t in tk),exp_wins_ask=round(sum(t['pa'] for t in tk),3),exp_wins_model=round(sum(t['pm'] for t in tk),3),
  misses=sum(t['misses'] for t in tk),exp_misses_ask=round(sum(t['exp_miss'] for t in tk),1),
  by_size={s:dict(n=len(X),wins=sum(t['win'] for t in X),exp_ask=round(sum(t['pa'] for t in X),3)) for s,X in (('<=5 legs',[t for t in tk if t['n']<=5]),('6-12',[t for t in tk if 6<=t['n']<=12]),('13+',[t for t in tk if t['n']>=13]))})
# cross-ticket sharing sim: 3 tickets x 17 legs at ask .80 hit .80, 14 games; legs in same game share a Gaussian factor with corr rho
def sim(shared,rho,R=200000,seed=5):
    random.seed(seed);n=17;q=0.8;z0=0.8416  # P(Z<0.8416)=0.8
    wins=any1=0
    for _ in range(R):
        f=[random.gauss(0,1) for _ in range(51)]
        ok=[]
        for t in range(3):
            games=[(i if shared else t*17+i) for i in range(n)]
            ok.append(all(math.sqrt(rho)*f[g]+math.sqrt(1-rho)*random.gauss(0,1)<z0 for g in games))
        wins+=sum(ok);any1+=any(ok)
    return dict(exp_wins=round(wins/R,5),p_any=round(any1/R,5))
res2['share_sim_rho0.13']=dict(shared=sim(True,0.13),disjoint=sim(False,0.13))
json.dump(res2,open('analysis2.json','w'),indent=1);print(json.dumps(res2,indent=1))
