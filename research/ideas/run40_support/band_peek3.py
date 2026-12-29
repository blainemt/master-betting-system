exec(open('band_peek.py').read().split("edges=")[0])
edges=[0.0,0.05,0.10,0.20,0.35,0.50,0.65,0.80,0.87,0.93,0.99,1.0]
D['band']=pd.cut(D.a,edges,right=False)
rng=np.random.default_rng(7)
res=[]
def cell(x):
    g=x.groupby('gm')[['y','a']].sum().values; n=len(g)
    h=g[:,0].sum()/g[:,1].sum()
    bs=np.array([ (lambda i: g[i,0].sum()/g[i,1].sum())(rng.integers(0,n,n)) for _ in range(2000)])
    lna=np.log(x.a).mean()
    nlegs=math.log(107)/(-lna)
    ev=lambda hh: math.exp(nlegs*math.log(hh))/1.07
    lo,hi=np.percentile(bs,[2.5,97.5])
    return dict(n=len(x),games=n,ask=round(x.a.mean(),3),h=round(h,4),h_ci=[round(lo,4),round(hi,4)],legs_for_100x=round(nlegs,1),ev100=round(ev(h),3),ev100_ci=[round(ev(lo),3),round(ev(min(hi,1.0)),3)],burn_per_leg_pct_of_payout_gain=round(100*(-math.log(h))/(-math.log(x.a.mean())),1))
for b,x in D.groupby('band',observed=True):
    print(b,cell(x))
print('--- NBA only'); 
for b,x in D[D.lg=='nba'].groupby('band',observed=True): print(b,cell(x))
print('--- NHL only');
for b,x in D[D.lg=='nhl'].groupby('band',observed=True): print(b,cell(x))
