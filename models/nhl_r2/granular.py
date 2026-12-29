"""R2b granular per-game NHL stats (Addendum A2) and strictly-prior feature builder.

Public helpers (reusable by research/nhl_factors and the MODEL_V2 engine):
  game_stats(gid)          -> per-player DataFrame for one game (OZ starts, score-state
                              on-ice seconds and attempts, shift TOI, PP share, on-ice 5v5 CA)
  all_game_stats(gids)     -> concatenated, cached (data/projection_cache/nhl_r2/granular.pkl)
  prior_features(d, G)     -> adds R2b columns to a features.build() frame; every value uses
                              games strictly before the target start.
"""
import gzip
import json
import hashlib
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
import numpy as np
import pandas as pd
from models.projection_v4.panels import ROOT
from .pbp import seconds, strength, five, CACHE

R2B_COLS=['oz_start_share','icf_trail_60','icf_lead_60','icf_tied_60','icf_state_exp','opp_dpair_ca_60','opp_fwd_ca_60',
          'pp_share_delta','toi_last3','toi_trend','travel_km','tz_shift','opp_travel_km','opp_tz_shift']
VERSION='r2b-1'


def _load(gid):
    root=ROOT/'data/raw'
    p=root/f'nhl_pbp/{gid}.json.gz';s=root/f'nhl_shifts/{gid}.json.gz'
    if not p.exists():return None,[]
    with gzip.open(p,'rt') as f:g=json.load(f)
    sh=[]
    if s.exists():
        with gzip.open(s,'rt') as f:sh=json.load(f)
    return g,sh


def parse_granular(game,shifts):
    gid=str(game['id']);home=str(game['homeTeam']['id']);away=str(game['awayTeam']['id'])
    roster={str(p['playerId']):p for p in game.get('rosterSpots',[]) if p.get('positionCode')!='G'}
    stat=defaultdict(lambda:defaultdict(float))
    intervals=defaultdict(list)
    for s in shifts:
        p=str(s['playerId'])
        if s.get('typeCode')!=517 or p not in roster or int(s['period'])>4:continue
        a,b=seconds(s['startTime']),seconds(s['endTime'])
        if b>a:intervals[int(s['period'])].append((a,b,p))
    plays=[e for e in game.get('plays',[]) if (e.get('periodDescriptor') or {}).get('number',0) and (e.get('periodDescriptor') or {}).get('number',0)<=4 and (e.get('periodDescriptor') or {}).get('periodType')!='SO']
    # score timeline: (period, t, home_goals, away_goals) after each goal
    goals=[];hs=as_=0
    for e in sorted(plays,key=lambda e:(e['periodDescriptor']['number'],seconds(e['timeInPeriod']),e.get('sortOrder') or 0)):
        if e.get('typeDescKey')=='goal':
            d=e.get('details') or {}
            if 'homeScore' in d:hs,as_=d['homeScore'],d['awayScore']
            else:
                if str(d.get('eventOwnerTeamId'))==home:hs+=1
                else:as_+=1
            goals.append((e['periodDescriptor']['number'],seconds(e['timeInPeriod']),hs,as_))
    def score_at(per,t):
        h=a=0
        for gp,gt,gh,ga in goals:
            if (gp,gt)<(per,t):h,a=gh,ga
            else:break
        return h,a
    def state(team,per,t):
        h,a=score_at(per,t);diff=(h-a) if team==home else (a-h)
        return 'lead' if diff>0 else ('trail' if diff<0 else 'tied')
    for per,iv in intervals.items():
        cuts=sorted({gt for gp,gt,_,_ in goals if gp==per})
        for a,b,p in iv:
            t=str(roster[p]['teamId']);stat[p]['shift_seconds']+=b-a
            edges=[a]+[c for c in cuts if a<c<b]+[b]
            for lo,hi in zip(edges,edges[1:]):stat[p][state(t,per,(lo+hi)/2)+'_seconds']+=hi-lo
    # OZ starts: shifts beginning within 2 s of a faceoff while 5v5
    fos=defaultdict(list)
    for e in plays:
        if e.get('typeDescKey')=='faceoff' and five(e.get('situationCode')):
            d=e.get('details') or {};fos[e['periodDescriptor']['number']].append((seconds(e['timeInPeriod']),str(d.get('eventOwnerTeamId')),d.get('zoneCode')))
    for per,iv in intervals.items():
        F=fos.get(per,[])
        if not F:continue
        for a,b,p in iv:
            match=[f for f in F if 0<=f[0]-a<=2]
            if not match:continue
            ft,owner,zone=match[0];t=str(roster[p]['teamId'])
            z=zone if owner==t else {'O':'D','D':'O'}.get(zone,zone)
            stat[p]['fo_starts']+=1
            if z=='O':stat[p]['oz_starts']+=1
            if z=='D':stat[p]['dz_starts']+=1
    for e in plays:
        typ=e.get('typeDescKey')
        if typ not in ('shot-on-goal','missed-shot','blocked-shot','goal'):continue
        d=e.get('details') or {};p=str(d.get('scoringPlayerId') if typ=='goal' else d.get('shootingPlayerId'))
        if p not in roster:continue
        t=str(roster[p]['teamId']);st=state(t,e['periodDescriptor']['number'],seconds(e['timeInPeriod'])-(0.01 if typ=='goal' else 0))
        stat[p]['icf_'+st]+=1
    rows=[]
    for p,r in roster.items():
        x={k:float(stat[p].get(k,0.)) for k in ('shift_seconds','lead_seconds','trail_seconds','tied_seconds','fo_starts','oz_starts','dz_starts','icf_lead','icf_trail','icf_tied')}
        x.update(gid=gid,pid=p,team_id=str(r['teamId']),has_shifts=bool(intervals))
        rows.append(x)
    return pd.DataFrame(rows)


def game_stats(gid):
    g,sh=_load(gid)
    if g is None:return pd.DataFrame()
    return parse_granular(g,sh)


def _safe(gid):
    try:return game_stats(gid)
    except Exception as ex:return pd.DataFrame([{'gid':str(gid),'error':str(ex)}])


def all_game_stats(gids,procs=6):
    gids=sorted(set(map(str,gids)))
    sig=hashlib.sha256((VERSION+open(__file__).read()+repr([(g,(ROOT/f'data/raw/nhl_pbp/{g}.json.gz').exists(),(ROOT/f'data/raw/nhl_shifts/{g}.json.gz').exists()) for g in gids])).encode()).hexdigest()
    CACHE.mkdir(parents=True,exist_ok=True);dest=CACHE/'granular.pkl'
    if dest.exists():
        st=pd.read_pickle(dest)
        if st.get('sig')==sig:return st['frame']
    with ProcessPoolExecutor(procs) as ex:parts=list(ex.map(_safe,gids,chunksize=20))
    frame=pd.concat([p for p in parts if not p.empty],ignore_index=True)
    pd.to_pickle({'sig':sig,'frame':frame},dest)
    return frame


def _ew(series_by_player,halflife=5):
    return series_by_player.transform(lambda s:s.ewm(halflife=halflife,adjust=True).mean())


def prior_features(d,G):
    """d: features.build() frame (one row per player-game, incl. team, start, home, defense,
    pp-related & toi columns). G: all_game_stats. Returns d with R2B_COLS added."""
    from models.nhl_situ import geo
    d=d.copy();d['gid']=d.gid.astype(str);d['pid']=d.pid.astype(str)
    G=G[[c for c in G.columns if c!='error']].dropna(subset=['pid']).copy();G['gid']=G.gid.astype(str);G['pid']=G.pid.astype(str)
    base=d[['gid','pid','team','start','date','home','defense']].merge(G,on=['gid','pid'],how='left')
    # also need realised per-game values from the build frame for toi/pp/on-ice
    from .pbp import load_game  # cached per game
    base=base.sort_values(['pid','start']).reset_index(drop=True)
    ok=base.has_shifts.fillna(False).astype(bool)
    gp=base.groupby('pid',sort=False)
    for c in ('shift_seconds','lead_seconds','trail_seconds','tied_seconds','fo_starts','oz_starts','icf_lead','icf_trail','icf_tied'):
        base['m_'+c]=base[c].where(ok)
        base['p_'+c]=base.groupby('pid',sort=False)['m_'+c].transform(lambda s:s.ewm(halflife=5,ignore_na=True).mean().shift(1))
    k_fo=10.;base['oz_start_share']=(base.p_oz_starts.fillna(0)*5+k_fo/3)/(base.p_fo_starts.fillna(0)*5+k_fo)
    # pooled position prior from strictly earlier dates
    for st in ('lead','trail','tied'):
        daily=base[ok].groupby(['defense','date'])[['icf_'+st,st+'_seconds']].sum().groupby(level=0).cumsum()
        daily=daily.groupby(level=0).shift(1).fillna(0)
        rate=(daily['icf_'+st]/daily[st+'_seconds'].clip(lower=1)).where(daily[st+'_seconds']>0,.2/60)
        lookup=rate.to_dict();dates=sorted(base.date.unique())
        prior=[]
        for dfl,dt in zip(base.defense,base.date):
            v=lookup.get((dfl,dt))
            prior.append(v if v is not None else .2/60)
        base['prior_'+st]=prior
        base[f'icf_{st}_60']=3600*(5*base['p_icf_'+st].fillna(0)+1800*base['prior_'+st])/(5*base['p_'+st+'_seconds'].fillna(0)+1800)
    base=base.sort_values(['pid','start'])
    d=d.merge(base[['gid','pid','oz_start_share','icf_lead_60','icf_trail_60','icf_tied_60']],on=['gid','pid'],how='left')
    wp=d.win_prob.fillna(.5)
    d['icf_state_exp']=.35*d.icf_tied_60+.65*(wp*d.icf_lead_60+(1-wp)*d.icf_trail_60)
    # realised per-game usage from the parsed PBP/shift cache (already used by features.build)
    real=[]
    for gid in d.gid.unique():
        p=load_game(gid)
        if p['players'].empty:continue
        q=p['players'][['pid','five_seconds','on_ca','pp_share']].copy();q['gid']=gid;q['has_sh']=p['has_shifts'];real.append(q)
    R=pd.concat(real,ignore_index=True);R['pid']=R.pid.astype(str)
    u=d[['gid','pid','team','start','defense']].merge(R,on=['gid','pid'],how='left').merge(base[['gid','pid','shift_seconds']],on=['gid','pid'],how='left')
    u=u.sort_values(['pid','start']);g2=u.groupby('pid',sort=False)
    ok=u.has_sh.fillna(False).astype(bool)
    u['five_ok']=u.five_seconds.where(ok);u['ca_ok']=u.on_ca.where(ok)
    # post-game ewm state (includes this game) -> used only for later games' opponents
    u['post_five']=g2.five_ok.transform(lambda s:s.ewm(halflife=5,ignore_na=True).mean())
    u['post_ca']=g2.ca_ok.transform(lambda s:s.ewm(halflife=5,ignore_na=True).mean())
    u['ca60_post']=3600*(5*u.post_ca.fillna(0)+ 3600*(1/60*0.9))/(5*u.post_five.fillna(0)+3600)
    # team-game ordering
    tg=d[['gid','team','start']].drop_duplicates().sort_values('start')
    tg['prev_gid']=tg.groupby('team').gid.shift(1)
    opp_map=d[['gid','team']].drop_duplicates().merge(d[['gid','team']].drop_duplicates(),on='gid',suffixes=('','_opp'))
    opp_map=opp_map[opp_map.team!=opp_map.team_opp]
    prevs=tg.set_index(['gid','team']).prev_gid.to_dict()
    dp={};fw={}
    byg={k:v for k,v in u.groupby(['gid','team'])}
    for (gid,team),pg in prevs.items():
        if pg is None or (isinstance(pg,float) and np.isnan(pg)) or (pg,team) not in byg:continue
        v=byg[(pg,team)]
        for flag,store,n in ((True,dp,4),(False,fw,6)):
            w=v[v.defense.astype(bool)==flag].sort_values('post_five',ascending=False).head(n)
            if len(w) and w.post_five.sum()>0:store[(gid,team)]=float(np.average(w.ca60_post,weights=w.post_five.fillna(0)+1e-9))
    om=opp_map.set_index(['gid','team']).team_opp.to_dict()
    keys=list(zip(d.gid,d.team))
    d['opp_dpair_ca_60']=[dp.get((g,om.get((g,t)))) for g,t in keys]
    d['opp_fwd_ca_60']=[fw.get((g,om.get((g,t)))) for g,t in keys]
    d[['opp_dpair_ca_60','opp_fwd_ca_60']]=d[['opp_dpair_ca_60','opp_fwd_ca_60']].astype(float)
    # PP share delta (last 2 team games vs last 5), strictly prior; absent games count 0
    team_games=tg.groupby('team').gid.apply(list).to_dict();pos_in={}
    for t,gl in team_games.items():
        for i,g in enumerate(gl):pos_in[(g,t)]=i
    pps=R.set_index(['gid','pid']).pp_share.to_dict()
    vals=[]
    for g,p,t in zip(d.gid,d.pid,d.team):
        i=pos_in.get((g,t));gl=team_games.get(t,[])
        if i is None or i<2:vals.append(np.nan);continue
        l2=[pps.get((x,p),0.) for x in gl[max(0,i-2):i]];l5=[pps.get((x,p),0.) for x in gl[max(0,i-5):i]]
        vals.append(float(np.mean(l2)-np.mean(l5)))
    d['pp_share_delta']=vals
    u['toi_min']=u.shift_seconds.where(ok)/60
    u['toi_last3']=g2.toi_min.transform(lambda s:s.rolling(3,min_periods=1).mean().shift(1))
    d=d.merge(u[['gid','pid','toi_last3']],on=['gid','pid'],how='left');d['toi_trend']=d.toi_last3-d.toi
    # travel / timezone shift from previous game venue (home team of the previous game)
    venue={g:h for g,h in zip(d[d.home.astype(bool)].gid,d[d.home.astype(bool)].team)}
    tg['venue']=tg.gid.map(venue);tg['prev_venue']=tg.groupby('team').venue.shift(1)
    def km(a,b):
        try:return geo.km(a,b)
        except Exception:return np.nan
    def tzs(a,b):
        try:return geo.tz(a)-geo.tz(b)
        except Exception:return np.nan
    tg['travel_km']=[km(a,b) if isinstance(b,str) and isinstance(a,str) else np.nan for a,b in zip(tg.venue,tg.prev_venue)]
    tg['tz_shift']=[tzs(a,b) if isinstance(b,str) and isinstance(a,str) else np.nan for a,b in zip(tg.venue,tg.prev_venue)]
    T=tg.set_index(['gid','team'])[['travel_km','tz_shift']]
    d=d.merge(T,left_on=['gid','team'],right_index=True,how='left')
    d['_opp']=[om.get(k) for k in zip(d.gid,d.team)]
    d=d.merge(T.rename(columns={'travel_km':'opp_travel_km','tz_shift':'opp_tz_shift'}),left_on=['gid','_opp'],right_index=True,how='left').drop(columns=['_opp'])
    return d
