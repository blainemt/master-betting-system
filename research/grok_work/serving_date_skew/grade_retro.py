import json,math,random,pandas as pd
exec(open('/workspace/master-betting/research/grok_work/lateout_retro/analyze.py').read().split("Q=('")[0])
R=pd.read_csv('retro_rows.csv',dtype={'g':str});B={g:box(g) for g in R.g.unique()}
ys=[]
for r in R.itertuples():
    s=B[r.g].get(r.player); ys.append(None if s is None else int(s[r.market]>=math.ceil(r.line)))
R['y']=ys;R=R.dropna(subset=['y']);R['y']=R.y.astype(int)
for c in ['p_panel','p_old','p_new','m']:R['ll_'+c]=[ll(p,y) for p,y in zip(R[c],R.y)]
R['diff']=R.ll_p_new-R.ll_p_old
def boot(df,col,seed=7):
    G=df.groupby('g')[col].apply(list).to_dict();gs=list(G);random.seed(seed);bs=[]
    for _ in range(2000):
        v=[z for g in (random.choice(gs) for _ in gs) for z in G[g]];bs.append(sum(v)/len(v))
    bs.sort();return round(df[col].mean(),5),[round(bs[50],5),round(bs[1949],5)]
out={'n':len(R),'games':R.g.nunique(),'sanity_mean_abs_p_old_minus_panel':round((R.p_old-R.p_panel).abs().mean(),4),
 'pooled_LL':{c:round(R['ll_'+c].mean(),4) for c in ['p_panel','p_old','p_new','m']},'pooled_new_minus_old':boot(R,'diff'),
 'by_date':{d:dict(n=len(x),old=round(x.ll_p_old.mean(),4),new=round(x.ll_p_new.mean(),4),mkt=round(x.ll_m.mean(),4)) for d,x in R.groupby('date')}}
ch=R[R.b2b_old!=R.b2b_new];out['b2b_changed']=dict(n=len(ch),new_minus_old=boot(ch,'diff') if len(ch) else None)
wins=sum(v['new']<v['old'] for v in out['by_date'].values())
out['criterion_pass']=bool(out['pooled_new_minus_old'][1][1]<0 and wins>=3);out['dates_new_better']=wins
json.dump(out,open("retro_result.json","w"),indent=1,default=float);print(json.dumps(out,indent=1,default=float))
