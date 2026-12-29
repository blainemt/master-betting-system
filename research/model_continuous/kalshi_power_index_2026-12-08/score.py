"""PRE-REGISTERED scoring (see PREREG.md). Fit on seasons <=2024, score 2025 OOS, 2026 forward (descriptive)."""
import json, sys, numpy as np, pandas as pd
from lib_kpi import *
TRAIN_MAX=2024; TEST=2025; FWD=2026; B=2000; SEED=20261203
P=load_panel(); P=P[P.p_close.notna()|P.spread.notna()|P.total.notna()].copy()
ts=team_series(P)
def feats(P,var,kind,ts=ts,perm=None):
    f=[];nb=[]
    for r in P.itertuples():
        h,a=r.home_id,r.away_id
        if perm is not None: h,a=perm.get((r.season,h),h),perm.get((r.season,a),a)
        sh=state_at(ts,r.season,h,r.sbdate,var); sa=state_at(ts,r.season,a,r.sbdate,var)
        f.append(sh-sa if kind!='T' else sh+sa)
        nb.append(min(n_before(ts,r.season,r.home_id,r.sbdate),n_before(ts,r.season,r.away_id,r.sbdate)))
    return np.array(f),np.array(nb)
def targets(P):
    T={}
    a=P[P.p_close.notna()].copy(); a['y']=(a.hs>a['as']).astype(int); a['z']=logit(a.p_close.values); T['a_win']=a
    b=P[P.spread.notna()].copy(); b['mrg']=b.hs-b['as']+b.spread; b=b[b.mrg!=0]; b['y']=(b.mrg>0).astype(int); b['z']=logit(b.p_cover.fillna(.5).values); T['b_cover']=b
    c=P[P.total.notna()].copy(); c['d']=c.tot-c.total; c=c[c.d!=0]; c['y']=(c.d>0).astype(int); c['z']=logit(c.p_over.fillna(.5).values); T['c_total']=c
    return T
def run_one(df,f,sd=None):
    tr=(df.season<=TRAIN_MAX).values; te=(df.season==TEST).values; fw=(df.season==FWD).values
    sd=f[tr].std() if sd is None else sd; X=(f/sd)[:,None]; y=df.y.values.astype(float); z=df.z.values
    b,se=fit_offset(y[tr],z[tr],X[tr]); out=dict(n_tr=int(tr.sum()),b=float(b[0]),se=float(se[0]),sd=float(sd))
    pb=sig(z); pm=sig(z+X@b)
    out['train_gain_ll']=float((ll(y,pb)-ll(y,pm))[tr].mean())
    for nm,m in (('oos',te),('fwd',fw)):
        g=(ll(y,pb)-ll(y,pm))[m]; gb=(br(y,pb)-br(y,pm))[m]; cl=df.gid.values[m]
        d=boot_mean(g,cl,B,SEED); out[nm]=dict(n=int(m.sum()),gain_ll=float(g.mean()),ci=[float(np.percentile(d,2.5)),float(np.percentile(d,97.5))],
            p_one=float((1+(d<=0).sum())/(1+B)),gain_brier=float(gb.mean()),base_ll=float(ll(y,pb)[m].mean()))
    return out
def main():
    res={'games':{}, 'legs':{}}
    T=targets(P)
    for tn,df in T.items():
        vs=VARS_T if tn=='c_total' else VARS_WM
        for v,(k,h) in vs.items():
            f,nb=feats(df,v,k); df[f'f_{v}']=f; df['nb']=nb
            res['games'][f'{tn}|{v}']=run_one(df,f)
        print(tn,'done',flush=True)
    # secondary descriptives (NOT in Holm): min-10-games subset, DK-only baseline, two-coefficient model, placebo
    a=T['a_win']; sec={}
    for v in ('W_U','W_D10'):
        f=a[f'f_{v}'].values; m10=(a.nb>=10).values
        sub=a[m10].copy(); sec[f'min10|{v}']=run_one(sub,f[m10])
        d=a[a.sb_p.notna()].copy(); d['z']=logit(d.sb_p.values); sec[f'sbbase|{v}']=run_one(d,d[f'f_{v}'].values)
    res['secondary']=sec
    # placebo: permute team labels within season (index detached from the team that actually played), 100 shuffles, W_U and W_D10, target a
    rng=np.random.default_rng(SEED); pl={}
    teams=sorted(set(P.home_id)|set(P.away_id))
    for v in ('W_U','W_D10'):
        g=[]
        for it in range(100):
            perm={}
            for s in sorted(P.season.unique()):
                ids=sorted(set(P[P.season==s].home_id)|set(P[P.season==s].away_id)); sh=list(rng.permutation(ids))
                for i,t in enumerate(ids): perm[(s,t)]=sh[i]
            f,_=feats(a,v,'W',perm=perm); o=run_one(a.assign(),f); g.append(o['oos']['gain_ll'])
        pl[v]=dict(mean=float(np.mean(g)),p05=float(np.percentile(g,5)),p95=float(np.percentile(g,95)),max=float(np.max(g)))
        print('placebo',v,pl[v],flush=True)
    res['placebo_a']=pl
    # (d) player legs
    res['legs']=score_legs()
    # Holm over all primary tests using OOS one-sided p
    ps={k:v['oos']['p_one'] for k,v in res['games'].items()}; ps.update({'d_legs|'+k:v['oos']['p_one'] for k,v in res['legs'].items()})
    adj=holm(ps); res['holm_adj']=adj
    json.dump(res,open(f'{D}/results.json','w'),indent=1)
    rows=[]
    for k,v in list(res['games'].items())+[('d_legs|'+k,v) for k,v in res['legs'].items()]:
        rows.append(dict(test=k,b_std=round(v['b'],4),z=round(v['b']/v['se'],2),n_oos=v['oos']['n'],oos_gain_ll_e4=round(1e4*v['oos']['gain_ll'],2),
            ci_e4=[round(1e4*x,2) for x in v['oos']['ci']],p_one=round(v['oos']['p_one'],4),holm=round(adj[k],3),oos_gain_brier_e4=round(1e4*v['oos']['gain_brier'],2),
            n_fwd=v['fwd']['n'],fwd_gain_ll_e4=round(1e4*v['fwd']['gain_ll'],2)))
    t=pd.DataFrame(rows); t.to_csv(f'{D}/results_table.csv',index=False); print(t.to_string())
def score_legs():
    H=pd.read_pickle(f'{R}/research/model_continuous/nba_highp_recal_2026-12-04/hist_legs.pkl'); H=H[H.p_tc>=.8].copy(); H['gid']=H.gid.astype(str); H['pid']=H.pid.astype(str)
    L=pd.read_pickle(f'{R}/research/model_continuous/nba_highp_recal_2026-12-04/legs26.pkl'); L=L[(L.p_tc>=.8)&(L.astat=='ok')].copy(); L['gid']=L.gid.astype(str)
    L['y']=(L.y_val>=L.thr).astype(int); L['season']=2026
    pt=pd.read_csv(f'{DT}/player_team.tsv',sep='\t',dtype=str)
    H=H.merge(pt[['gid','pid','team_id']].drop_duplicates(['gid','pid']),on=['gid','pid'],how='inner')
    import unicodedata,re
    nm=lambda s:re.sub(r'[^a-z ]','',unicodedata.normalize('NFKD',str(s)).encode('ascii','ignore').decode().lower()).strip()
    pt['k']=pt.name.map(nm); L['k']=L.player.map(nm)
    L=L.merge(pt[['gid','k','team_id']].drop_duplicates(['gid','k']),on=['gid','k'],how='inner')
    cols=['gid','season','p_tc','y','team_id']; D_=pd.concat([H[cols],L[cols]],ignore_index=True)
    G=P.drop_duplicates('gid').set_index('gid')
    D_=D_[D_.gid.isin(G.index)].copy()
    D_['sbdate']=D_.gid.map(G.sbdate); D_['hid']=D_.gid.map(G.home_id); D_['aid']=D_.gid.map(G.away_id); D_['season']=D_.gid.map(G.season)
    D_=D_[(D_.team_id==D_.hid)|(D_.team_id==D_.aid)].copy(); D_['opp']=np.where(D_.team_id==D_.hid,D_.aid,D_.hid)
    D_['z']=logit(D_.p_tc.values); out={}
    for v,(k,h) in VARS_WM.items():
        f=np.array([state_at(ts,r.season,r.team_id,r.sbdate,v)-state_at(ts,r.season,r.opp,r.sbdate,v) for r in D_.itertuples()])
        o=run_one(D_,f); o['n_games_oos']=int(D_[D_.season==TEST].gid.nunique()); out[v]=o
    print('legs',len(D_),D_.groupby('season').size().to_dict(),flush=True); return out
if __name__=='__main__': main()
