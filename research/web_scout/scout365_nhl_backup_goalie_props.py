# scout365: NHL props vs opposing backup goalie (first on-disk test of #127's goalie gap at the props level). Read-only, exploratory.
import math, numpy as np, pandas as pd
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
tg=pd.read_pickle('data/projection_cache/nhl_situ/team_games.pkl')
tg['date']=pd.to_datetime(tg['date']); tg=tg.sort_values(['team','season','date'])
# season-to-date start share of tonight's goalie (prior games only); starter = goalie with toi>=1800 recorded as 'goalie'
lab=[]
for (t,s),g in tg.groupby(['team','season']):
    cnt={}; n=0
    for _,r in g.iterrows():
        sh=cnt.get(r.goalie,0)/n if n>0 else np.nan
        lab.append((r.gid,t,n,sh, r.goalie_sa, r.ga))
        cnt[r.goalie]=cnt.get(r.goalie,0)+1; n+=1
L=pd.DataFrame(lab,columns=['gid','team','prior_n','share','g_sa','g_ga'])
tg=tg.merge(L[['gid','team','prior_n','share']],on=['gid','team'])
tg['backup']=np.where(tg.prior_n>=10, tg.share<0.35, np.nan)
P('team-games with >=10 prior games',int((tg.prior_n>=10).sum()),'backup starts',int((tg.backup==1).sum()))
# goalie outcome sanity: GA by backup vs starter
x=tg[tg.prior_n>=10]
P('GA/game allowed: backup %.2f (n%d) vs starter-ish %.2f (n%d)'%(x[x.backup==1].ga.mean(),(x.backup==1).sum(),x[x.backup==0].ga.mean(),(x.backup==0).sum()))
opp=tg[['gid','home','backup','share','prior_n']].copy(); opp['home']=~opp['home'].astype(bool)  # row describes the goalie the *other* team faces
opp=opp.rename(columns={'backup':'opp_backup','share':'opp_share','prior_n':'opp_prior_n'})
for mk in ['points','sog']:
    pr=pd.read_pickle(f'data/projection_cache/nhl_{mk}_scored.pkl')
    pr['home']=pr['home'].astype(bool)
    m=pr.merge(opp,on=['gid','home'],how='inner')
    if 'modal' in m: m=m[m.modal==True]
    m=m[m.opp_backup.notna()]
    m['d']=m.y-m.market_p
    P(f'\n== nhl {mk} props (modal lines) joined with opponent goalie label: n={len(m)} games={m.gid.nunique()} seasons {sorted(pd.to_datetime(m.date).dt.year.unique())}')
    def show(lab,h):
        gs=h.groupby('gid')['d'].sum(); se=math.sqrt(len(gs)*gs.var(ddof=0))/len(h)
        P(f'{lab:34s} n={len(h):5d} games={h.gid.nunique():4d} over hit {h.y.mean():.3f} mkt {h.market_p.mean():.3f} y-mkt {h.d.mean():+.4f} (cl se {se:.4f})')
    show('vs regular starter',m[m.opp_backup==0]); show('vs backup (share<0.35)',m[m.opp_backup==1])
    show('vs rare goalie (share<0.15)',m[m.opp_share<0.15])
    for ln in sorted(m.line.unique()):
        h=m[m.line==ln]
        if len(h)>300: show(f' line {ln} vs starter',h[h.opp_backup==0]); show(f' line {ln} vs backup',h[h.opp_backup==1])
    m['yr']=pd.to_datetime(m.date).dt.year
    for s,h in m.groupby(m.yr.where(pd.to_datetime(m.date).dt.month>=9, m.yr-1)):
        b=h[h.opp_backup==1]; st=h[h.opp_backup==0]
        if len(b)>50: P(f'  season {s}: backup-starter gap {b.d.mean()-st.d.mean():+.4f} (n backup {len(b)})')
    # high-p under side (>=0.70 under) vs backup
    u=m[(1-m.market_p)>=0.70]
    if len(u)>200:
        for lab_,h in [('under>=0.70 vs starter',u[u.opp_backup==0]),('under>=0.70 vs backup',u[u.opp_backup==1])]:
            P(f'{lab_:34s} n={len(h)} under hit {(1-h.y).mean():.3f} vs no-vig {(1-h.market_p).mean():.3f} gap {(1-h.y).mean()-(1-h.market_p).mean():+.4f}')
open('research/web_scout/scout365_nhl_backup_goalie_props.out.txt','w').write('\n'.join(out)+'\n')
