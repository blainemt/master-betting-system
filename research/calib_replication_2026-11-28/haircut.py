import json, numpy as np, collections
rng=np.random.default_rng(20261128)
R=json.load(open('../strategy_lab/rfq_quotes.json'))
print('total',len(R),'with date',sum(1 for r in R if r.get('date')),'with posted',sum(1 for r in R if r.get('posted')),'with ratio',sum(1 for r in R if r.get('ratio') is not None),'placed',sum(1 for r in R if r.get('placed')))
for r in R:
    if r.get('legs') and r['legs'].get('log_posted') and not r.get('posted'): r['posted']=float(np.exp(r['legs']['log_posted']))
rows=[r for r in R if r.get('date') and r.get('posted') and r.get('ratio') and r['posted']>1 and 0<r['ratio']<=1.2]
print('usable',len(rows))
rows.sort(key=lambda r:r['date']); dates=sorted({r['date'] for r in rows}); print(dates[0],dates[-1],len(dates))
x=np.array([np.log(r['posted']) for r in rows]); y=np.log(np.array([r['ratio'] for r in rows])); dt=np.array([r['date'] for r in rows])
raw=np.array([r['ratio'] for r in rows]); print('median ratio',np.median(raw), 'n',len(raw))
def fit(x,y): b=np.polyfit(x,y,1); return b
def pred(b,x): return np.exp(b[1]+b[0]*x)
b=fit(x,y); print('full slope',b[0],'x10 mult',np.exp(b[0]*np.log(10)),'icpt',b[1])
# date-cluster bootstrap
ud=sorted(set(dt)); sl=[]
for _ in range(2000):
    ids=rng.integers(0,len(ud),len(ud)); idx=np.concatenate([np.where(dt==ud[i])[0] for i in ids]); sl.append(fit(x[idx],y[idx])[0])
print('slope CI',np.percentile(sl,[2.5,97.5]),'x10',np.exp(np.percentile(sl,[2.5,97.5])*np.log(10)))
# chrono splits at several cuts
for frac in (.5,.6,.7,.8):
    cut=dates[int(len(dates)*frac)]; tr=dt<cut; te=~tr
    b=fit(x[tr],y[tr]); med=np.median(raw[tr])
    mae_fit=np.mean(np.abs(pred(b,x[te])-raw[te])); mae_med=np.mean(np.abs(med-raw[te]))
    # also bias
    print(f'frac {frac} cut {cut} ntr {tr.sum()} nte {te.sum()} slope {b[0]:.3f} mult10 {np.exp(b[0]*np.log(10)):.3f} median {med:.3f} MAE fit {mae_fit:.4f} MAE median {mae_med:.4f} bias fit {np.mean(pred(b,x[te])-raw[te]):.3f} bias med {med-np.mean(raw[te]):.3f}')
# expanding by date
res=[]
for i,d in enumerate(dates):
    if i<8: continue
    tr=dt<d; te=dt==d
    if te.sum()==0: continue
    b=fit(x[tr],y[tr]); res.append((np.abs(pred(b,x[te])-raw[te]).sum(),np.abs(np.median(raw[tr])-raw[te]).sum(),te.sum()))
r=np.array(res); print('expanding-by-date MAE fit',r[:,0].sum()/r[:,2].sum(),'median',r[:,1].sum()/r[:,2].sum(),'n',int(r[:,2].sum()))
# Tickets in high posted: realized ratio by bin
for lo,hi in ((1,20),(20,100),(100,1000),(1000,1e9)):
    m=(np.exp(x)>=lo)&(np.exp(x)<hi); print('posted',lo,hi,'n',m.sum(),'median ratio',np.round(np.median(raw[m]),3) if m.sum() else None)
