"""MR-37 Fix 2 (b): forward-tracker NBA points legs, role by model-mean proxy. (c) receipts handled in autopsy.py. Read-only."""
import sys, json, glob, datetime, collections, importlib.util, unicodedata
import numpy as np, pandas as pd
R0='/workspace/master-betting/'; B=2000; SEED=20261203
spec=importlib.util.spec_from_file_location('e202',R0+'research/strategy_lab/exp202_tilt.py'); e202=importlib.util.module_from_spec(spec); spec.loader.exec_module(e202)
rep,G,_=e202.build('report_2026-12-08.json'); G=[r for r in G if r['sport']=='nba' and r['market']=='player_points' and not r['seed']]
print('tracker nba points legs graded non-seed',len(G))
def nm(s): return ' '.join(unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode().lower().replace('.','').replace("'",'').split())
# role proxy: median over all prediction snapshots of model mean points, keyed (event_id, name)
means=collections.defaultdict(list)
for f in sorted(glob.glob(R0+'data/predictions/nba_2026-12-0*.json')):
    try: d=json.load(open(f))
    except Exception: continue
    for k,v in d['players'].items():
        m=v.get('markets',{}).get('player_points')
        if m and m.get('mean') is not None: means[(str(v['event_id']),nm(v.get('display',k)))].append(m['mean'])
proxy={k:float(np.median(v)) for k,v in means.items()}
# validation against legs26 book main line on overlapping (event_id,player)
N=R0+'research/model_continuous/nba_highp_recal_2026-12-04/'
S=pd.read_pickle(N+'legs26.pkl'); S=S[S.market=='player_points'].drop_duplicates(['event_id','player'])
S['key']=list(zip(S.event_id.astype(str),S.player.map(nm))); S['px']=S.key.map(proxy)
V=S.dropna(subset=['px']); conc=float(((V.px<15)==(V.line<15)).mean()); print('proxy validation: overlap',len(V),'of',len(S),'concordance',conc)
valid=dict(overlap=int(len(V)),legs26_rows=int(len(S)),concordance=conc,corr=float(np.corrcoef(V.px,V.line)[0,1]),mean_px_minus_line=float((V.px-V.line).mean()))
# tracker legs
rows=[]
for r in G:
    px=proxy.get((str(r['game_id']),nm(r['player'])));
    rows.append(dict(leg=r['leg'],gid=r['gkey'],player=r['player'],thr=r['threshold'],side=r['side'],cal=r['cal_p'],mp=r['model_p'],ask=r['ask'],y=r['y'],px=px,day=datetime.datetime.fromisoformat(r['tip']).astimezone(datetime.timezone(datetime.timedelta(hours=-8))).date().isoformat()))
T=pd.DataFrame(rows); print('tracker rows',len(T),'with proxy',T.px.notna().sum(), T.side.value_counts().to_dict())
out=dict(proxy_validation=valid,n_tracker=int(len(T)),n_proxy=int(T.px.notna().sum()))
if conc<.90: out['status']='proxy concordance < .90: tracker role test dropped (unscored)'
def ll(p,y): p=np.clip(p,.01,.99); return -(y*np.log(p)+(1-y)*np.log(1-p))
def boot(stat,df,key='gid'):
    rng=np.random.default_rng(SEED); g,inv=np.unique(df[key].values,return_inverse=True); idx=[np.where(inv==i)[0] for i in range(len(g))]
    pt=stat(df); o=np.empty(B)
    for b in range(B):
        s=rng.integers(0,len(g),len(g)); o[b]=stat(df.iloc[np.concatenate([idx[i] for i in s])])
    return [round(float(pt),5),round(float(np.percentile(o,2.5)),5),round(float(np.percentile(o,97.5)),5)],o
fit=json.load(open('results_fix2a.json'))['fit']['FINAL_2023-25']; d80=fit['delta80']
if conc>=.90:
    T=T.dropna(subset=['px']).copy(); T['role']=T.px<15
    for sidef in ['yes','all']:
        U=T[(T.cal>=.75)&(T.side=='yes' if sidef=='yes' else True)]
        out[f'universe_{sidef}']=dict(n=int(len(U)),role=int(U.role.sum()),star=int((~U.role).sum()),days=U.day.value_counts().to_dict())
        for src,lab in [('cal','served cal_p'),('mp','model_p')]:
            for grp,gm in [('role',U.role),('star',~U.role)]:
                for lo,hi,bn in [(.75,.80,'.75-.80'),(.80,1.01,'>=.80')]:
                    X=U[gm&(U[src]>=lo)&(U[src]<hi)]
                    if len(X)<10: out[f'{sidef}|{src}|{grp}|{bn}']=dict(n=int(len(X))); continue
                    gap,_=boot(lambda d:(d.y-d[src]).mean()*100,X); out[f'{sidef}|{src}|{grp}|{bn}']=dict(n=int(len(X)),games=int(X.gid.nunique()),hit=float(X.y.mean()),p=float(X[src].mean()),gap_pp=gap)
        # cut effect on served p (role, >=.80), cut applied to the p being scored
        ps=[]
        for src in ['cal','mp']:
            X=U[U.role&(U[src]>=.80)].copy(); 
            if len(X)<20: continue
            X['pp']=X[src]+d80
            dll,o=boot(lambda d:(ll(d[src].values,d.y.values)-ll(d.pp.values,d.y.values)).mean(),X)
            sv=X[X.pp>=.80]; dr=X[X.pp<.80]
            out[f'cut_{sidef}_{src}']=dict(n=int(len(X)),games=int(X.gid.nunique()),dLL=dll,p=float((np.sum(o<=0)+1)/(len(o)+1)),dropped=int(len(dr)),dropped_hit=float(dr.y.mean()) if len(dr) else None,survivor_n=int(len(sv)),survivor_hit=float(sv.y.mean()),pre_hit=float(X.y.mean()),pre_gap_pp=float((X.y-X[src]).mean()*100),post_survivor_gap_pp=float((sv.y-sv.pp).mean()*100))
json.dump(out,open('results_fix2b.json','w'),indent=1,default=float)
print(json.dumps(out,indent=1,default=float))
