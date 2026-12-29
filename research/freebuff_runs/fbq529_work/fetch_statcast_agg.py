import requests, time, io, os, sys, glob
import pandas as pd, numpy as np
from concurrent.futures import ThreadPoolExecutor
OUT='research/freebuff_runs/fbq529_work'
SDIR=f'{OUT}/sc_agg'; os.makedirs(SDIR,exist_ok=True)
URL=('https://baseballsavant.mlb.com/statcast_search/csv?all=true&hfPT=&hfAB=&hfBBT=&hfPR=&hfZ=&stadium=&hfBBL=&hfNewZones='
     '&hfGT=R%7C&hfC=&hfSea={y}%7C&hfSit=&player_type=pitcher&hfOuts=&opponent=&pitcher_throws=&batter_stands=&hfSA='
     '&game_date_gt={d}&game_date_lt={d}&hfInfield=&team=&position=&hfOutfield=&hfRO=&home_road=&hfFlag=&hfPull=&metric_1=&hfInn='
     '&min_pitches=0&min_results=0&group_by=name&sort_col=pitches&player_event_sort=h_launch_speed&sort_order=desc&min_abs=0&type=details')
COLS=['game_pk','game_date','pitcher','batter','p_throws','stand','pitch_type','description','events','type','zone',
      'release_speed','launch_speed','launch_speed_angle','estimated_woba_using_speedangle','woba_value','woba_denom','umpire']
WH={'swinging_strike','swinging_strike_blocked','foul_tip','missed_bunt'}
SW=WH|{'foul','foul_bunt','hit_into_play','bunt_foul_tip'}
def fetch_day(args):
    y,d=args
    u=URL.format(y=y,d=d)
    for i in range(5):
        try:
            r=requests.get(u,timeout=120,headers={'User-Agent':'Mozilla/5.0 (research; fbq529)'})
            if r.status_code==200: return y,d,r.text
            if r.status_code==429: time.sleep(8*(i+1)); continue
            time.sleep(2*(i+1))
        except Exception: time.sleep(2*(i+1))
    return y,d,None
def agg_day(y,d,txt):
    if txt is None or len(txt)<200: return None
    df=pd.read_csv(io.StringIO(txt),dtype=str,low_memory=False)
    for c in ['game_pk','pitcher','batter','zone','release_speed','launch_speed','launch_speed_angle','estimated_woba_using_speedangle','woba_value','woba_denom']:
        if c in df.columns: df[c]=pd.to_numeric(df[c],errors='coerce')
    if 'game_pk' not in df.columns or df.game_pk.notna().sum()==0: return None
    df=df[df.game_pk.notna()]
    desc=df.description.fillna(''); ev=df.events.fillna('')
    df['whiff']=desc.isin(WH).astype('int8'); df['swing']=desc.isin(SW).astype('int8')
    df['called']=(desc=='called_strike').astype('int8')
    df['inzone']=df.zone.between(1,9).astype('int8')
    df['oz']=1-df.inzone
    df['oz_called']=((df.zone.notna()) & (df.inzone==0) & (df.called==1)).astype('int8')
    df['oz_pitch']=(df.zone.notna() & (df.inzone==0)).astype('int8')
    df['iz_pitch']=(df.zone.notna() & (df.inzone==1)).astype('int8')
    df['iz_called']=((df.inzone==1)&(df.called==1)).astype('int8')
    df['pa']=(ev!='').astype('int8')
    df['k']=ev.isin(['strikeout','strikeout_double_play']).astype('int8')
    df['bb']=ev.isin(['walk','intent_walk']).astype('int8')
    df['hbp']=(ev=='hit_by_pitch').astype('int8')
    df['bbe']=((df.type=='X') & df.launch_speed.notna()).astype('int8')
    df['hard']=((df.bbe==1)&(df.launch_speed>=95)).astype('int8')
    df['barrel']=((df.bbe==1)&(df.launch_speed_angle==6)).astype('int8')
    df['xwoba']=np.where(df.pa==1, np.where(df.bbe==1, df.estimated_woba_using_speedangle.fillna(df.woba_value), df.woba_value), 0.0)
    df['wden']=np.where(df.pa==1, df.woba_denom.fillna(0), 0.0)
    df['ff_velo']=np.where(df.pitch_type.fillna('').isin(['FF','SI']), df.release_speed, np.nan)
    key=['game_pk','pitcher']
    pg=df.groupby(key).agg(p_throws=('p_throws','first'), pitches=('whiff','size'), velo_fb=('ff_velo','mean'),
        whiff=('whiff','sum'), swing=('swing','sum'), called=('called','sum'), inzone=('inzone','sum'),
        oz_called=('oz_called','sum'), oz_pitch=('oz_pitch','sum'), iz_pitch=('iz_pitch','sum'), iz_called=('iz_called','sum'),
        pa=('pa','sum'), k=('k','sum'), bb=('bb','sum'), hbp=('hbp','sum'), bbe=('bbe','sum'), hard=('hard','sum'),
        barrel=('barrel','sum'), xwoba=('xwoba','sum'), wden=('wden','sum'), game_date=('game_date','first')).reset_index()
    bg=df.groupby(['game_pk','batter','p_throws']).agg(stand=('stand','first'), pitches=('whiff','size'),
        pa=('pa','sum'), k=('k','sum'), whiff=('whiff','sum'), swing=('swing','sum'), game_date=('game_date','first')).reset_index()
    ug=df.groupby('game_pk').agg(umpire=('umpire','first'), pitches=('whiff','size'), called=('called','sum'),
        oz_called=('oz_called','sum'), oz_pitch=('oz_pitch','sum'), iz_pitch=('iz_pitch','sum'), iz_called=('iz_called','sum'),
        pa=('pa','sum'), k=('k','sum'), bb=('bb','sum'), game_date=('game_date','first')).reset_index()
    return pg,bg,ug
for season in [2023,2024,2025,2026]:
    out=f'{SDIR}/pg_{season}.parquet'
    if os.path.exists(out): print(season,'exists',flush=True); continue
    g=pd.read_parquet(f'{OUT}/games_{season}.parquet')
    dates=sorted(g.official_date.unique().tolist())
    # include a couple days around for postponed makeup
    t0=time.time(); pgs=[]; bgs=[]; ugs=[]
    with ThreadPoolExecutor(8) as ex:
        for n,(y,d,txt) in enumerate(ex.map(fetch_day,[(season,d) for d in dates]),1):
            res=agg_day(y,d,txt)
            if res:
                pgs.append(res[0]); bgs.append(res[1]); ugs.append(res[2])
            if n%40==0: print(season,'days',n,'/',len(dates),round(time.time()-t0),'s',flush=True)
    if pgs:
        pd.concat(pgs,ignore_index=True).drop_duplicates(['game_pk','pitcher']).to_parquet(f'{SDIR}/pg_{season}.parquet',compression='zstd',index=False)
        pd.concat(bgs,ignore_index=True).drop_duplicates(['game_pk','batter','p_throws']).to_parquet(f'{SDIR}/bg_{season}.parquet',compression='zstd',index=False)
        pd.concat(ugs,ignore_index=True).drop_duplicates('game_pk').to_parquet(f'{SDIR}/ug_{season}.parquet',compression='zstd',index=False)
    print(season,'DONE days',len(dates),'pg',sum(len(x) for x in pgs),'sec',round(time.time()-t0),flush=True)
