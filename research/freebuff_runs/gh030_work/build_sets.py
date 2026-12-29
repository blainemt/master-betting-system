#!/usr/bin/env python3
"""Build GH-030 3-leg set tables (historical real-vig + F3 real Kalshi), compact parquet."""
import os, time, itertools
import numpy as np
import pandas as pd

ROOT=os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
FS=os.path.join(ROOT,'research/runpod_gpu/batch16_build/data/fs_parlay_legs.parquet')
PANEL=os.path.join(ROOT,'research/freebuff_runs/xres042_work/inputs/panel_entries.parquet')
WORK=os.path.join(ROOT,'research/freebuff_runs/gh030_work')
T0=time.time()
def log(*a): print(f'[{time.time()-T0:6.1f}s]',*a,flush=True)

SET_EDGES=[0.0,0.45,0.55,1.0]
SET_LABELS=['P_low','P_mid','P_high']
def set_band(meanp):
    return pd.cut(meanp, bins=SET_EDGES, labels=SET_LABELS, right=False).astype(str)
LEG_BANDS=[('L20_35',0.20,0.35),('L35_50',0.35,0.50),('L50_65',0.50,0.65),('L65_80',0.65,0.80),('L80_92',0.80,0.92)]
def leg_band(p):
    out=np.full(len(p),'',dtype=object)
    for name,lo,hi in LEG_BANDS: out[(p>=lo)&(p<hi)]=name
    return out

def finish(S, family, sport_arr, season_arr, date_arr, gid_arr, corr_arr, sidepat_arr, extra=None):
    p=np.asarray(S['p'],float); a=np.asarray(S['a'],float); y=np.asarray(S['y'],int)
    n=len(p)
    meanp=p.mean(1)
    d={'p1':p[:,0].astype('float32'),'p2':p[:,1].astype('float32'),'p3':p[:,2].astype('float32'),
       'a1':a[:,0].astype('float32'),'a2':a[:,1].astype('float32'),'a3':a[:,2].astype('float32'),
       'y1':y[:,0].astype('int8'),'y2':y[:,1].astype('int8'),'y3':y[:,2].astype('int8'),
       'family':np.full(n,family,dtype=object),
       'sport':np.asarray(sport_arr,dtype=object),
       'season':np.asarray(season_arr,dtype=object),
       'date':np.asarray(date_arr,dtype=object),
       'gid0':np.asarray(gid_arr,dtype=object),
       'corr_regime':np.asarray(corr_arr,dtype=object),
       'side_pattern':np.asarray(sidepat_arr,dtype=object),
       'price_band':set_band(meanp).to_numpy(dtype=object),
       'mean_p':meanp.astype('float32'),
       'p_range':(p.max(1)-p.min(1)).astype('float32')}
    if extra:
        for k,v in extra.items(): d[k]=np.asarray(v,dtype=object)
    return pd.DataFrame(d)

# ---------------- historical ----------------
def build_hist():
    cols=['season','sport','date','gid','price_source','market','player_key','line','side','fair','ask','hit']
    d=pd.read_parquet(FS, columns=cols, filters=[('price_source','!=','translated_main_fair')])
    log('hist real-vig rows',len(d))
    for c in ['season','sport','date','gid','market','player_key','side']: d[c]=d[c].astype(str)
    d['p']=d['fair'].astype(float); d['a']=d['ask'].astype(float); d['y']=d['hit'].astype(int)
    d=d[(d.p>0)&(d.p<1)&(d.a>0)&(d.a<1)&np.isfinite(d.p)&np.isfinite(d.a)].reset_index(drop=True)
    frames=[]

    # 1 NCAAB same-game cross-market
    nc=d[d.sport=='NCAAB'].copy()
    def mk(m):
        t=nc[nc.market==m][['season','date','gid','side','p','a','y']].copy()
        return t.rename(columns={c:f'{c}_{m}' for c in ['side','p','a','y']})
    ml=mk('moneyline'); sp=mk('spread'); tot=mk('total')
    t=ml.merge(sp,on=['season','date','gid']).merge(tot,on=['season','date','gid'])
    p=np.stack([t.p_moneyline,t.p_spread,t.p_total],1); a=np.stack([t.a_moneyline,t.a_spread,t.a_total],1); y=np.stack([t.y_moneyline,t.y_spread,t.y_total],1)
    s_ml=t.side_moneyline.str[0]; s_sp=t.side_spread.str[0]; s_tot=t.side_total.str[0]
    sidepat=(s_ml+s_sp+s_tot).to_numpy()
    corr=np.where(s_ml.to_numpy()==s_sp.to_numpy(),'ml_sp_aligned','ml_sp_opposed')
    frames.append(finish({'p':p,'a':a,'y':y},'ncaab_same_game_markets',np.full(len(t),'NCAAB'),t.season.to_numpy(),t.date.to_numpy(),t.gid.to_numpy(),corr,sidepat))
    log('built ncaab_same_game_markets',len(t))

    # 2 NBA same-player cross-market canonical top-3 priority markets
    nba=d[d.sport=='NBA'].copy()
    prio={'pts':0,'reb':1,'ast':2,'tpm':3}
    nba['pr']=nba.market.map(prio)
    pg=nba[['season','date','gid','player_key','market','pr']].drop_duplicates()
    pg=pg.sort_values(['season','date','gid','player_key','pr','market'])
    pg['rk']=pg.groupby(['season','date','gid','player_key'],observed=True).cumcount()+1
    sel=pg[pg.rk<=3]
    m=nba.merge(sel[['season','date','gid','player_key','market','rk']],on=['season','date','gid','player_key','market'],how='inner')
    parts=[]
    for r in [1,2,3]:
        q=m[m.rk==r][['season','date','gid','player_key','side','p','a','y']].rename(columns={c:f'{c}_{r}' for c in ['side','p','a','y']})
        parts.append(q)
    q=parts[0].merge(parts[1],on=['season','date','gid','player_key']).merge(parts[2],on=['season','date','gid','player_key'])
    p=np.stack([q.p_1,q.p_2,q.p_3],1); a=np.stack([q.a_1,q.a_2,q.a_3],1); y=np.stack([q.y_1,q.y_2,q.y_3],1)
    s1=q.side_1.str[0].to_numpy(); s2=q.side_2.str[0].to_numpy(); s3=q.side_3.str[0].to_numpy()
    sidepat=np.array([a_+b_+c_ for a_,b_,c_ in zip(s1,s2,s3)])
    corr=np.where(sidepat=='YYY','all_yes',np.where(sidepat=='NNN','all_no','mixed_direction'))
    frames.append(finish({'p':p,'a':a,'y':y},'nba_same_player_multi',np.full(len(q),'NBA'),q.season.to_numpy(),q.date.to_numpy(),q.gid.to_numpy(),corr,sidepat))
    log('built nba_same_player_multi',len(q))

    # helper same-game diff players
    def diff(sp):
        x=d[d.sport==sp].sort_values(['season','date','gid','market','side','p','player_key','line']).copy()
        keys=['season','date','gid','market','side']
        x['pos']=x.groupby(keys,observed=True).cumcount(); x['chunk']=x['pos']//3; x['cpos']=x['pos']%3
        x['csize']=x.groupby(keys+['chunk'],observed=True)['p'].transform('size')
        x=x[x.csize==3].copy(); x['set_id']=x.groupby(keys+['chunk'],observed=True).ngroup()
        x=x.sort_values(['set_id','cpos']); n=len(x)//3
        p=x.p.to_numpy().reshape(n,3); a=x.a.to_numpy().reshape(n,3); y=x.y.to_numpy().reshape(n,3)
        f=x.iloc[0::3].reset_index(drop=True)
        sp_side=f.side.str[0].to_numpy()
        corr=np.where(sp_side=='Y','all_yes','all_no'); sidepat=np.array([s_*3 for s_ in sp_side],dtype=object)
        df=finish({'p':p,'a':a,'y':y},f'{sp.lower()}_same_game_diff_players',np.full(n,sp),f.season.to_numpy(),f.date.to_numpy(),f.gid.to_numpy(),corr,sidepat)
        log(f'built {sp.lower()}_same_game_diff_players',n); return df
    for sp in ['NBA','NFL','NHL']: frames.append(diff(sp))

    # helper cross-game same date
    def cross(sp):
        x=d[d.sport==sp].copy(); x['legb']=leg_band(x.p.to_numpy()); x=x[x.legb!='']
        keys=['season','date','market','side','legb']
        x=x.sort_values(keys+['gid','p','player_key','ticker' if 'ticker' in x else 'gid','line'])
        x=x.drop_duplicates(keys+['gid'],keep='first').copy()
        x=x.sort_values(keys+['gid'])
        x['pos']=x.groupby(keys,observed=True).cumcount(); x['chunk']=x['pos']//3; x['cpos']=x['pos']%3
        x['csize']=x.groupby(keys+['chunk'],observed=True)['p'].transform('size')
        x=x[x.csize==3].copy(); x['set_id']=x.groupby(keys+['chunk'],observed=True).ngroup()
        x=x.sort_values(['set_id','cpos']); n=len(x)//3
        p=x.p.to_numpy().reshape(n,3); a=x.a.to_numpy().reshape(n,3); y=x.y.to_numpy().reshape(n,3)
        f=x.iloc[0::3].reset_index(drop=True)
        side=f.side.str[0].to_numpy(); sidepat=np.array([s_*3 for s_ in side],dtype=object)
        df=finish({'p':p,'a':a,'y':y},f'{sp.lower()}_cross_game',np.full(n,sp),f.season.to_numpy(),f.date.to_numpy(),f.gid.to_numpy(),np.full(n,'indep'),sidepat)
        log(f'built {sp.lower()}_cross_game',n); return df
    for sp in ['NBA','NFL','NCAAB']: frames.append(cross(sp))

    # mixed-sport triples: one leg from each of 3 sports, same individual leg band/side/date
    x=d.copy(); x['legb']=leg_band(x.p.to_numpy()); x=x[x.legb!='']
    # representative top K legs per (season,date,sport,side,legb) sorted by p/player/gid; K=2
    x=x.sort_values(['season','date','sport','side','legb','p','gid','player_key','line'])
    x['kidx']=x.groupby(['season','date','sport','side','legb'],observed=True).cumcount()
    x['kcount']=x.groupby(['season','date','sport','side','legb'],observed=True)['p'].transform('size')
    K=2
    x=x[x.kidx<K].copy()
    # keep up to K per sport
    sport_order=['NBA','NFL','NHL','NCAAB']
    parts={}
    for sp in sport_order:
        q=x[x.sport==sp][['season','date','side','legb','kidx','p','a','y']].rename(columns={c:f'{c}_{sp}' for c in ['p','a','y']})
        q=q.rename(columns={'kidx':f'k_{sp}'})
        parts[sp]=q
    mx=[]
    for combo in itertools.combinations(sport_order,3):
        merged=None
        for sp in combo:
            q=parts[sp]
            if merged is None: merged=q
            else: merged=merged.merge(q,on=['season','date','side','legb'])
        if len(merged)==0: continue
        p=np.stack([merged[f'p_{sp}'] for sp in combo],1); a=np.stack([merged[f'a_{sp}'] for sp in combo],1); y=np.stack([merged[f'y_{sp}'] for sp in combo],1)
        n=len(merged); side=merged.side.str[0].to_numpy()
        df=finish({'p':p,'a':a,'y':y},'mixed_sport',np.full(n,'MIXED'),merged.season.to_numpy(),merged.date.to_numpy(),merged.season.to_numpy()+'|'+merged.date.to_numpy(),np.full(n,'indep'),np.array([s_.upper()*3 for s_ in side],dtype=object),{'leg_band':merged.legb.to_numpy(),'sport_combo':np.array(['+'.join(combo)]*n,dtype=object)})
        mx.append(df)
        log('built mixed_sport',combo,n)
    if mx: frames.append(pd.concat(mx,ignore_index=True))

    out=pd.concat(frames,ignore_index=True)
    log('TOTAL hist sets',len(out))
    return out

# ---------------- F3 ----------------
def build_f3():
    cols=['ticker','side','gid','slate_et','sport','series','market_type','line','model_p','horizon_min','ask','bid','mid','hit','minutes_to_tip','ts_entry']
    df=pd.read_parquet(PANEL,columns=cols)
    h=df[df.horizon_min==60].copy()
    cnt=h.groupby('ticker').size(); paired=cnt[cnt==2].index
    n_one=int((cnt==1).sum()); h=h[h.ticker.isin(paired)].copy()
    for c in ['ticker','side','gid','slate_et','sport','series','market_type']: h[c]=h[c].astype(str)
    h['p']=h['mid'].astype(float); h['a']=h['ask'].astype(float); h['y']=h['hit'].astype(int)
    h=h[(h.p>0)&(h.p<1)&(h.a>0)&(h.a<1)&np.isfinite(h.p)&np.isfinite(h.a)].reset_index(drop=True)
    log('F3 paired rows',len(h),'contracts',h.ticker.nunique(),'one-sided tickers excluded',n_one)
    frames=[]

    # F3 NBA same-player multi-market (main ticker per player/series closest mid 0.5; top3 series priority)
    nba=h[h.sport=='NBA'].copy(); nba['ptok']=nba.ticker.str.split('-').str[-2]
    ny=nba[nba.side=='yes'][['ticker','gid','slate_et','series','line','ptok','p','a','y','mid']].copy()
    ny['dist']=np.abs(ny.p-0.5)
    ny=ny.sort_values(['slate_et','gid','series','ptok','dist','ticker'])
    main=ny.drop_duplicates(['slate_et','gid','series','ptok'],keep='first')
    prio={'KXNBAPTS':0,'KXNBAREB':1,'KXNBAAST':2,'KXNBA3PT':3}
    main['pr']=main.series.map(prio); main=main[main.pr.notna()].copy()
    main['rk']=main.sort_values(['slate_et','gid','ptok','pr']).groupby(['slate_et','gid','ptok']).cumcount()+1
    sel=main[main.rk<=3]
    m=nba.merge(sel[['ticker','rk']],on='ticker',how='inner')
    parts=[]
    for r in [1,2,3]:
        q=m[m.rk==r][['slate_et','gid','series','ptok','side','p','a','y']].rename(columns={c:f'{c}_{r}' for c in ['series','side','p','a','y']})
        parts.append(q)
    q=parts[0].merge(parts[1],on=['slate_et','gid','ptok']).merge(parts[2],on=['slate_et','gid','ptok'])
    p=np.stack([q.p_1,q.p_2,q.p_3],1); a=np.stack([q.a_1,q.a_2,q.a_3],1); y=np.stack([q.y_1,q.y_2,q.y_3],1)
    sidepat=np.array([(a_+b_+c_).upper() for a_,b_,c_ in zip(q.side_1.str[0],q.side_2.str[0],q.side_3.str[0])])
    corr=np.where(sidepat=='YYY','all_yes',np.where(sidepat=='NNN','all_no','mixed_direction'))
    frames.append(finish({'p':p,'a':a,'y':y},'nba_same_player_multi',np.full(len(q),'NBA'),np.full(len(q),'2026-27-F3'),q.slate_et.to_numpy(),q.gid.to_numpy(),corr,sidepat))
    log('built F3 nba_same_player_multi',len(q))

    # F3 same-game diff players NBA/NHL
    def f3_diff(sp):
        x=h[h.sport==sp].copy(); x['ptok']=x.ticker.str.split('-').str[-2]
        x['legb']=leg_band(x.p.to_numpy()); x=x[x.legb!='']
        keys=['slate_et','gid','series','side','legb']
        x=x.sort_values(keys+['ptok','p','ticker']).drop_duplicates(keys+['ptok'],keep='first')
        x=x.sort_values(keys+['p','ptok']).copy()
        x['pos']=x.groupby(keys,observed=True).cumcount(); x['chunk']=x['pos']//3; x['cpos']=x['pos']%3
        x['csize']=x.groupby(keys+['chunk'],observed=True)['p'].transform('size')
        x=x[x.csize==3].copy(); x['set_id']=x.groupby(keys+['chunk'],observed=True).ngroup()
        x=x.sort_values(['set_id','cpos']); n=len(x)//3
        p=x.p.to_numpy().reshape(n,3); a=x.a.to_numpy().reshape(n,3); y=x.y.to_numpy().reshape(n,3)
        f=x.iloc[0::3].reset_index(drop=True); side=f.side.str[0].str.upper().to_numpy()
        corr=np.where(side=='Y','all_yes','all_no'); sidepat=np.array([s_*3 for s_ in side],dtype=object)
        df=finish({'p':p,'a':a,'y':y},f'{sp.lower()}_same_game_diff_players',np.full(n,sp),np.full(n,'2026-27-F3'),f.slate_et.to_numpy(),f.gid.to_numpy(),corr,sidepat)
        log(f'built F3 {sp.lower()}_same_game_diff_players',n); return df
    for sp in ['NBA','NHL']: frames.append(f3_diff(sp))

    # F3 cross-game
    def f3_cross(sp):
        x=h[h.sport==sp].copy(); x['legb']=leg_band(x.p.to_numpy()); x=x[x.legb!='']
        keys=['slate_et','series','side','legb']
        x=x.sort_values(keys+['gid','p','ticker']).drop_duplicates(keys+['gid'],keep='first')
        x=x.sort_values(keys+['gid']).copy()
        x['pos']=x.groupby(keys,observed=True).cumcount(); x['chunk']=x['pos']//3; x['cpos']=x['pos']%3
        x['csize']=x.groupby(keys+['chunk'],observed=True)['p'].transform('size')
        x=x[x.csize==3].copy(); x['set_id']=x.groupby(keys+['chunk'],observed=True).ngroup()
        x=x.sort_values(['set_id','cpos']); n=len(x)//3
        p=x.p.to_numpy().reshape(n,3); a=x.a.to_numpy().reshape(n,3); y=x.y.to_numpy().reshape(n,3)
        f=x.iloc[0::3].reset_index(drop=True); side=f.side.str[0].str.upper().to_numpy()
        df=finish({'p':p,'a':a,'y':y},f'{sp.lower()}_cross_game',np.full(n,sp),np.full(n,'2026-27-F3'),f.slate_et.to_numpy(),f.gid.to_numpy(),np.full(n,'indep'),np.array([s_*3 for s_ in side],dtype=object))
        log(f'built F3 {sp.lower()}_cross_game',n); return df
    for sp in ['NBA','NHL','NCAAB']: frames.append(f3_cross(sp))

    # F3 mixed-sport: top K=3 representative legs per sport/date/side/legb; cross combos of 3 sports
    x=h.copy(); x['legb']=leg_band(x.p.to_numpy()); x=x[x.legb!='']
    x=x.sort_values(['slate_et','sport','side','legb','p','ticker'])
    x['kidx']=x.groupby(['slate_et','sport','side','legb'],observed=True).cumcount()
    K=3; x=x[x.kidx<K].copy()
    sports=['NBA','NHL','NCAAB']; parts={}
    for sp in sports:
        q=x[x.sport==sp][['slate_et','side','legb','kidx','p','a','y']].rename(columns={c:f'{c}_{sp}' for c in ['p','a','y']}).rename(columns={'kidx':f'k_{sp}'})
        parts[sp]=q
    mx=[]
    for combo in itertools.combinations(sports,3):
        merged=None
        for sp in combo:
            q=parts[sp]
            merged=q if merged is None else merged.merge(q,on=['slate_et','side','legb'])
        if len(merged)==0: continue
        p=np.stack([merged[f'p_{sp}'] for sp in combo],1); a=np.stack([merged[f'a_{sp}'] for sp in combo],1); y=np.stack([merged[f'y_{sp}'] for sp in combo],1)
        n=len(merged); side=merged.side.str[0].str.upper().to_numpy()
        df=finish({'p':p,'a':a,'y':y},'mixed_sport',np.full(n,'MIXED'),np.full(n,'2026-27-F3'),merged.slate_et.to_numpy(),merged.slate_et.to_numpy(),np.full(n,'indep'),np.array([s_.upper()*3 for s_ in side],dtype=object),{'leg_band':merged.legb.to_numpy(),'sport_combo':np.array(['+'.join(combo)]*n,dtype=object)})
        mx.append(df); log('built F3 mixed_sport',combo,n)
    if mx: frames.append(pd.concat(mx,ignore_index=True))

    # F3 nested alt lines (exploratory; no historical train): NBA/NHL props and NCAAB totals, central 3 lines
    def nested_sub(dfx, group_cols, label):
        # contract ticker-level yes/no rows paired; each ticker has side rows; pick one row per side
        y=dfx[dfx.side=='yes'][group_cols+['ticker','line','p','a','y']].rename(columns={'p':'p_y','a':'a_y','y':'y_y'})
        n=dfx[dfx.side=='no'][group_cols+['ticker','line','p','a','y']].rename(columns={'p':'p_n','a':'a_n','y':'y_n'})
        c=y.merge(n,on=group_cols+['ticker','line'])
        c=c.sort_values(group_cols+['line','ticker'])
        c['rank']=c.groupby(group_cols,observed=True).cumcount(); c['nlines']=c.groupby(group_cols,observed=True)['line'].transform('nunique')
        # ensure distinct lines (there should be one ticker per line per group); dedup line if multiple
        c=c.drop_duplicates(group_cols+['line'],keep='first')
        c['rank']=c.groupby(group_cols,observed=True).cumcount(); c['nlines']=c.groupby(group_cols,observed=True)['line'].transform('size')
        c=c[c.nlines>=3].copy()
        # central 3 lines start = (nlines-3)//2
        c['start']=(c.nlines-3)//2
        c=c[(c['rank']>=c['start'])&(c['rank']<c['start']+3)].copy()
        c['pos']=c['rank']-c['start']
        c['set_id']=c.groupby(group_cols,observed=True).ngroup()
        c=c.sort_values(['set_id','pos'])
        nset=len(c)//3
        if nset==0: return None
        rows=[]
        for side_choice in ['yes','no']:
            if side_choice=='yes':
                p=c[['p_y']].to_numpy().reshape(nset,3); a=c[['a_y']].to_numpy().reshape(nset,3); yy=c[['y_y']].to_numpy().reshape(nset,3)
            else:
                p=c[['p_n']].to_numpy().reshape(nset,3); a=c[['a_n']].to_numpy().reshape(nset,3); yy=c[['y_n']].to_numpy().reshape(nset,3)
            f=c.iloc[0::3].reset_index(drop=True)
            dfs=finish({'p':p,'a':a,'y':yy},'nested_lines',np.full(nset,label),np.full(nset,'2026-27-F3'),f.slate_et.to_numpy(),f.gid.to_numpy(),np.full(nset,'nested_same_direction'),np.full(nset,('Y' if side_choice=='yes' else 'N')*3),{'series':f.series.to_numpy()})
            rows.append(dfs); log(f'built F3 nested_lines {label} {side_choice}',nset)
        return pd.concat(rows,ignore_index=True) if rows else None
    # NBA/NHL props: group by slate,gid,series,ptok; ensure tickers unique lines
    for sp in ['NBA','NHL']:
        x=h[h.sport==sp].copy(); x['ptok']=x.ticker.str.split('-').str[-2]
        x['gid']=x['gid'].astype(str); x['series']=x['series'].astype(str)
        x=x.sort_values(['slate_et','gid','series','ptok','line','ticker'])
        nf=nested_sub(x,['slate_et','gid','series','ptok'],sp)
        if nf is not None: frames.append(nf)
    # NCAAB totals group by slate,gid,series (no player)
    x=h[(h.sport=='NCAAB')&(h.series=='KXNCAAMBTOTAL')].copy()
    x=x.sort_values(['slate_et','gid','line','ticker'])
    nf=nested_sub(x,['slate_et','gid','series'],'NCAAB')
    if nf is not None: frames.append(nf)

    out=pd.concat(frames,ignore_index=True)
    log('TOTAL F3 sets',len(out))
    return out

def main():
    hist=build_hist(); f3=build_f3()
    hp=os.path.join(WORK,'sets_hist.parquet'); fp=os.path.join(WORK,'sets_f3.parquet')
    hist.to_parquet(hp,index=False); f3.to_parquet(fp,index=False)
    log('saved',hp,os.path.getsize(hp)/1e6,'MB',fp,os.path.getsize(fp)/1e6,'MB')
    for name,df in [('hist',hist),('f3',f3)]:
        print('\n===',name,'cells by family/corr/band ===')
        g=df.groupby(['family','sport','corr_regime','price_band'],observed=True).agg(n=('p1','size'),pmean=('mean_p','mean'),ask_mean=('a1','mean'))
        print(g.to_string())
if __name__=='__main__': main()
