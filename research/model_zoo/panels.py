"""Small, read-only panels; only lagged outcomes can become predictors.

Historical ingestion timestamps are not recoverable from these caches. A two
day publication delay is a conservative research proxy, never live evidence.
"""
from collections import defaultdict
import json
from pathlib import Path
import sqlite3

import numpy as np
import pandas as pd

from research.harness.core import Feature, sha256
from research.harness.data import games_raw, props, prop_raw

ROOT = Path(__file__).resolve().parents[2]
END = '2026-11-05'
PROP_MARKETS = {'points':'player_points', 'threes':'player_threes', 'sog':'player_shots_on_goal'}
GAME_FEATURES = ['history_n','home_for','home_against','away_for','away_against',
                 'margin_mean','total_mean','team_mean','home_rest','away_rest',
                 'home_sd','away_sd','elo_diff','neutral']
PROP_FEATURES = ['history_n','mean5','mean20','std20','opportunity20','rate20','home','rest_days']


def manifest(path):
    return {'path':str(path.relative_to(ROOT)), 'bytes':path.stat().st_size, 'sha256':sha256(path)}


def read_db():
    c = sqlite3.connect((ROOT/'data/game_lines.db').as_uri()+'?mode=ro', uri=True, timeout=5)
    c.row_factory = sqlite3.Row
    c.execute('PRAGMA query_only=ON')
    return c


def decimal(x):
    if x is None or not np.isfinite(float(x)) or abs(float(x)) < 100:
        return np.nan
    x = float(x)
    return 1+x/100 if x > 0 else 1+100/(-x)


def metadata(sport, gid, day, market, line, value, *, pid='', source='fixed', **extra):
    threshold = -line if market == 'spread' else line
    push = value == threshold
    d = pd.Timestamp(day, tz='UTC')
    return dict(row_id=f'{sport}:{gid}:{pid}:{market}:{line}:{source}', sport=sport,
        event_id=gid, date=day, market=market, side='home' if market in ('moneyline','spread') else 'over',
        line=float(line), target_value=float(value), y=int(value > threshold), push=push, pid=pid,
        source=source, evidence='reconstructed_fixed_strike' if source=='fixed' else 'reconstructed_history_observed_offer',
        captured_at=day+'T12:00:00+00:00', start_at=day+'T20:00:00+00:00',
        label_end=str(d+pd.Timedelta(days=1,hours=6)), label_known_at=str(d+pd.Timedelta(days=2)),
        price_yes=np.nan, price_no=np.nan, market_p=np.nan, **extra)


def game_panel(sport):
    sources=[]
    if sport in ('nba','nhl','ncaab'):
        path=ROOT/'research/gamelines_rebuild_2026_11_04/history_snapshot.json'
        sources.append(manifest(path))
        with path.open() as f:
            archive=json.load(f)
        rows=archive[{'ncaab':'cbb'}.get(sport,sport)]
        raw=pd.DataFrame([dict(gid=str(r['gid']),date=r['date'],home=str(r['home']),away=str(r['away']),
            hs=r['home_score'],aws=r['away_score'],neutral=int(r.get('neutral',False)),
            aliases=r.get('id_aliases',[str(r['gid'])])) for r in rows])
        del archive, rows
    elif sport=='nfl':
        path=ROOT/'data/raw/nfl_games.csv';sources.append(manifest(path))
        # Use every retained season, rather than the shared adapter's 2020 cutoff.
        raw=pd.read_csv(path,usecols=['game_id','gameday','home_team','away_team','home_score','away_score','location'])
        raw=raw.rename(columns={'game_id':'gid','gameday':'date','home_team':'home','away_team':'away','home_score':'hs','away_score':'aws'})
        raw['neutral']=raw.location.eq('Neutral').astype('int8')
        raw=raw.dropna(subset=['hs','aws','date']);raw['aliases']=[[str(g)] for g in raw.gid]
    else:
        raw,sources=games_raw(sport);raw['neutral']=0;raw['aliases']=[[str(g)] for g in raw.gid]
    raw=raw[raw.date.lt(END)].sort_values(['date','gid']).reset_index(drop=True)
    conflicts=raw.groupby(['date','home','away'])[['hs','aws']].nunique().gt(1).any(axis=1)
    if conflicts.any():raise ValueError('conflicting game finals')
    raw=raw.drop_duplicates(['date','home','away'])
    aliases={str(a):str(r.gid) for r in raw.itertuples() for a in r.aliases}
    offers=defaultdict(list)
    if sport in ('nba','nhl','nfl'):
        # Persist this SELECT's exact rows in panel provenance: the live DB can grow.
        with read_db() as c:
            quoted=[dict(r) for r in c.execute('''SELECT l.*,e.source_event_id FROM game_lines l
                JOIN game_events e USING(event_key) WHERE l.sport=? AND l.game_date<?
                AND l.closing_status='observed_pregame' AND l.price_assumed=0 ORDER BY l.fetched_at,l.book_or_source''',
                (sport.upper(),END))]
        for q in quoted:
            try:
                start=str(json.loads(q['notes'])['start_utc'])
                if pd.Timestamp(q['fetched_at']) >= pd.Timestamp(start)-pd.Timedelta(minutes=5):continue
                gid=aliases[str(q['source_event_id'])]
            except (KeyError,TypeError,ValueError):continue
            offers[gid].append(dict(q,start=start))
    else:quoted=[]
    histories=defaultdict(list);elo=defaultdict(lambda:1500.);elo_pending=[];states={};lastday=None
    default={'nba':112.,'nhl':3.1,'ncaab':72.,'nfl':23.,'cfb':28.}[sport]
    sd={'nba':16.,'nhl':2.5,'ncaab':17.,'nfl':14.,'cfb':21.}[sport]
    output=[]
    # Strict two-day history cutoff applies to ratings AND every rolling feature.
    for day,slate in raw.groupby('date',sort=True):
        cutoff=(pd.Timestamp(day)-pd.Timedelta(days=1)).strftime('%Y-%m-%d')
        if lastday is None or day[:4]!=lastday[:4]:
            # Fixed annual shrinkage; no future roster/season-end ratings.
            for t in elo:elo[t]=1500+.75*(elo[t]-1500)
        remaining=[]
        for finished,h,a,delta in elo_pending:
            if finished<cutoff:elo[h]+=delta;elo[a]-=delta
            else:remaining.append((finished,h,a,delta))
        elo_pending=remaining
        for r in slate.itertuples():
            hh=[x for x in histories[r.home] if x[0]<cutoff][-20:]
            aa=[x for x in histories[r.away] if x[0]<cutoff][-20:]
            mean=lambda h,i:float(np.mean([x[i] for x in h])) if h else default
            hf,ha,af,aa_=mean(hh,1),mean(hh,2),mean(aa,1),mean(aa,2)
            hm=(hf+aa_)/2;am=(af+ha)/2
            prev=max([x[0] for x in hh+aa],default='1900-01-01')
            f=dict(history_n=min(len(hh),len(aa)),home_for=hf,home_against=ha,away_for=af,away_against=aa_,
                margin_mean=hm-am,total_mean=hm+am,team_mean=hm,home_rest=min(60,(pd.Timestamp(day)-pd.Timestamp(hh[-1][0])).days) if hh else 60,
                away_rest=min(60,(pd.Timestamp(day)-pd.Timestamp(aa[-1][0])).days) if aa else 60,
                home_sd=float(np.std([x[1] for x in hh])) if len(hh)>1 else sd/1.4,
                away_sd=float(np.std([x[1] for x in aa])) if len(aa)>1 else sd/1.4,
                elo_diff=elo[r.home]-elo[r.away],neutral=r.neutral,
                prior_available_at=str(pd.Timestamp(prev,tz='UTC')+pd.Timedelta(days=2)),
                home_target=float(r.hs),away_target=float(r.aws),unit_id=f'{sport}:{r.gid}')
            if sport=='nhl':spreads=[-1.5,1.5]
            else:spreads=[-6.5,-.5,6.5]
            strikes={'moneyline':[0.], 'spread':spreads, 'total':[2*default-.5,2*default+sd-.5],
                     'team_total':[default-.5,default+sd/2-.5]}
            values={'moneyline':r.hs-r.aws,'spread':r.hs-r.aws,'total':r.hs+r.aws,'team_total':r.hs}
            seen=set()
            for q in offers[str(r.gid)]:
                m=q['market']
                if m not in strikes:continue
                line=float(q['line'] or 0.)
                key=(m,line)
                if key in seen:continue
                seen.add(key)
                yes,no=(q['over_price'],q['under_price']) if m=='total' else (q['home_price'],q['away_price'])
                z=metadata(sport,str(r.gid),day,m,line,values[m],source='offered',**f)
                z.update(captured_at=q['fetched_at'],start_at=q['start'],price_yes=decimal(yes),price_no=decimal(no),
                         book=q['book_or_source'],capture_source=q['source'])
                output.append(z)
            for m,ls in strikes.items():
                for line in ls:
                    output.append(metadata(sport,str(r.gid),day,m,line,values[m],**f))
            pe=1/(1+10**(-(elo[r.home]-elo[r.away]+(0 if r.neutral else 50))/400))
            elo_pending.append((day,r.home,r.away,20*((1 if r.hs>r.aws else .5 if r.hs==r.aws else 0)-pe)))
        for r in slate.itertuples():
            histories[r.home].append((day,r.hs,r.aws));histories[r.away].append((day,r.aws,r.hs))
        lastday=day
    d=pd.DataFrame(output)
    return finish(d,GAME_FEATURES),sources,{'queried_game_quotes':quoted,'raw_games':len(raw),
        'raw_date_range':[raw.date.min(),raw.date.max()], 'neutral_warning':sport=='cfb'}


def prop_panel(sport,stat):
    d,_,sources=props(sport,stat)
    raw,_=prop_raw(sport,stat)
    labels=raw[['gid','pid',stat]].rename(columns={'gid':'event_id',stat:'target_value'})
    d=d.merge(labels,on=['event_id','pid'],validate='many_to_one')
    d['source']='fixed';d['push']=False;d['price_yes']=np.nan;d['price_no']=np.nan;d['market_p']=np.nan
    d['unit_id']=sport+':'+d.event_id+':'+d.pid
    path=ROOT/f'data/engine/quotes_{sport}.pkl';sources.append(manifest(path))
    q=pd.read_pickle(path)
    q=q[q.market.eq(PROP_MARKETS[stat])].copy();q['gid']=q.gid.astype(str);q['pid']=q.pid.astype(str)
    q=q[pd.to_datetime(q.snapshot_ts,utc=True) < pd.to_datetime(q.commence,utc=True)-pd.Timedelta(minutes=5)]
    # These caches retain each book's LAST eligible snapshot. Choose the earliest
    # among those retained snapshots; do not claim it is the book's opening quote.
    q=q.sort_values(['snapshot_ts','book']).drop_duplicates(['gid','pid','line'])
    base=d.drop_duplicates('unit_id').drop(columns=['line','row_id','y','captured_at','start_at','source','push','price_yes','price_no','market_p'])
    keep=['gid','pid','line','actual','snapshot_ts','commence','over_dec','under_dec','p_over_nv','book','player']
    q=q[keep].rename(columns={'gid':'event_id'}).merge(base,on=['event_id','pid'],validate='many_to_one')
    disagreement=int(q.actual.ne(q.target_value).sum())
    q=q[q.actual.eq(q.target_value)].copy()
    q['source']='offered';q['captured_at']=q.snapshot_ts;q['start_at']=q.commence
    q['y']=(q.target_value>q.line).astype('int8');q['push']=q.target_value.eq(q.line)
    q['price_yes']=q.over_dec;q['price_no']=q.under_dec;q['market_p']=q.p_over_nv
    q['row_id']=sport+':'+q.event_id+':'+q.pid+':'+stat+':'+q.line.astype(str)+':offered'
    q['evidence']='reconstructed_participant_conditional_observed_offer'
    d=pd.concat([d,q],ignore_index=True)
    return finish(d,PROP_FEATURES),sources,{'quote_label_disagreements_excluded':disagreement,
        'raw_player_games':len(raw),'raw_date_range':[raw.date.min(),raw.date.max()],
        'participation_warning':'Only actual appearances; no pregame DNP/lineup evidence.'}


def finish(d,base_features):
    # Keep offers only if all conservative history timestamps preceded capture.
    d=d[pd.to_datetime(d.prior_available_at,utc=True)<pd.to_datetime(d.captured_at,utc=True)].copy()
    d=d.drop_duplicates('row_id').sort_values(['captured_at','row_id']).reset_index(drop=True)
    good=(d.price_yes>1)&(d.price_no>1)
    d.loc[good,'market_p']=(1/d.loc[good,'price_yes'])/(1/d.loc[good,'price_yes']+1/d.loc[good,'price_no'])
    features=[Feature(c,'prior_outcome_history','prior_available_at','strict_prior: two-day publication proxy; no target-game statistics') for c in base_features]
    features.append(Feature('line','contract_strike','captured_at','contract: fixed diagnostic or exact offered strike'))
    for c in base_features+['line']:
        d[c]=d[c].astype('float32')
    return d,features


def build(sport,market):
    if market=='games':return game_panel(sport)
    return prop_panel(sport,market)
