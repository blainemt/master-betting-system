"""Prospective clues. Missing evidence is None, never a fabricated zero.

Builders consume verified ESPN event identities and UTC capture times. Resolved
forecast rows are deduplicated by league/event/player/market. Context-dependent
clues require timestamped prior-game context supplied by a feature panel.
"""
import sqlite3
from sqlite_support import readonly
from datetime import timedelta
from pathlib import Path
from recorder.storage import path, ROOT
from recorder.schedule import utc
MIN_N=300
REGISTRY={
 'late injury / vacated usage':('nba','nfl','nhl'),
 'line movement':('nba','nfl','nhl'),
 'goalie confirmation':('nhl',),
 'backup goalie start':('nhl',),
 'lineup changes':('nba',),
 'blowout via spread':('nba','nfl','nhl'),
}
def rows(c,table,r):
    return [dict(x) for x in c.execute(f'SELECT * FROM {table} WHERE league=? AND event_id=? ORDER BY fetched_at,id',(r['league'],str(r['event_id']))) if utc(x['fetched_at'])<utc(r['start_utc'])]

def balanced_quote(x):
    """For alternate ladders select the quote nearest 50%, not the largest strike."""
    price=x.get('price')
    if price is None or price==0:return (1.,abs(x.get('line') or 0))
    p=100/(price+100) if price>0 else -price/(-price+100)
    return (abs(p-.5),abs(x.get('line') or 0))

def build(c,name,r,final_hours=6):
    start=utc(r['start_utc'])
    if name=='line movement':
        contracts={}
        for x in rows(c,'line_snapshot',r):
            if x['market'].removeprefix('PROP:')!=r['market'].removeprefix('PROP:') or x['player']!=(r.get('player') or '') or x['line'] is None:continue
            if x['selection'] not in ('over','home'):continue
            contracts.setdefault((x['source'],x['selection']),[]).append(x)
        valid=[]
        for xs in contracts.values():
            timestamps={}
            for x in xs:timestamps.setdefault(x['fetched_at'],[]).append(x)
            if len(timestamps)>=2:valid.append([min(group,key=balanced_quote) for _,group in sorted(timestamps.items())])
        if not valid:return None
        xs=max(valid,key=lambda xs:xs[-1]['fetched_at'])
        change=xs[-1]['line']-xs[0]['line']
        return [change,abs(change)]
    if name=='blowout via spread':
        xs=[x for x in rows(c,'line_snapshot',r) if x['market']=='SPREAD' and x['line'] is not None]
        if not xs:return None
        stamp=xs[-1]['fetched_at']
        return [abs(min((x for x in xs if x['fetched_at']==stamp),key=balanced_quote)['line'])]
    if name in ('goalie confirmation','backup goalie start'):
        xs=rows(c,'goalie_snapshot',r)
        if not xs:return None
        latest={x['team']:x for x in xs}
        if r.get('opponent') in latest:latest={r['opponent']:latest[r['opponent']]}
        if name=='goalie confirmation':
            return [sum(x['status']=='confirmed' for x in latest.values())/len(latest)]
        if any(x['backup'] is None for x in latest.values()):return None
        return [float(sum(x['backup'] for x in latest.values()))]
    if name=='lineup changes':
        if not r.get('team'):return None
        xs=[x for x in rows(c,'lineup_snapshot',r) if x['team']==r['team'] and x.get('status')!='projected']
        if not xs:return None
        latest={x['player']:x['starter'] for x in xs}
        current={p for p,s in latest.items() if s}
        if len(current)!=5:return None
        prior={}
        for event in c.execute('SELECT event_id,start_utc FROM event_snapshot WHERE league=? AND event_id!=?',('nba',str(r['event_id']))):
            if utc(event['start_utc'])<start:prior[event['event_id']]=utc(event['start_utc'])
        for eid,prior_start in sorted(prior.items(),key=lambda item:item[1],reverse=True):
            old=[dict(x) for x in c.execute('SELECT * FROM lineup_snapshot WHERE league=? AND event_id=? AND team=? ORDER BY fetched_at,id',('nba',eid,r['team'])) if utc(x['fetched_at'])<prior_start and x['status']!='projected']
            previous={x['player']:x['starter'] for x in old}
            previous={p for p,s in previous.items() if s}
            if len(previous)==5:return [float(len(current-previous))]
        return None
    if name=='late injury / vacated usage':
        # usage_shares must be computed strictly from prior games, never this game's realized minutes.
        shares=r.get('usage_shares');asof=r.get('usage_asof')
        if not r.get('team') or not shares or not asof or utc(asof)>=start:return None
        xs=[dict(x) for x in c.execute('SELECT * FROM injury_snapshot WHERE league=? AND team=? ORDER BY fetched_at,id',(r['league'],r['team'])) if utc(x['fetched_at'])<start]
        by={}
        for x in xs:by.setdefault((x['source'],x['player']),[]).append(x)
        vacated={};observed=False
        for (_,player),history in by.items():
            if player==r.get('player'):continue
            before=[x for x in history if utc(x['fetched_at'])<start-timedelta(hours=final_hours)]
            after=[x for x in history if utc(x['fetched_at'])>=start-timedelta(hours=final_hours)]
            if not before or not after or player not in shares:continue
            observed=True
            if before[-1]['status'].lower() not in ('out','inactive') and after[-1]['status'].lower() in ('out','inactive'):
                vacated[player]=float(shares[player])
        return [sum(vacated.values())] if observed else None
    raise ValueError(name)

def resolved(master=None):
    master=Path(master or ROOT/'data/master.db')
    if not master.exists():return []
    with readonly(master) as c:
        c.row_factory=sqlite3.Row
        # Only actual graded forecasts with a pregame model mean and probability.
        source=[dict(x) for x in c.execute('SELECT * FROM forecasts WHERE actual IS NOT NULL AND mean IS NOT NULL AND prob IS NOT NULL ORDER BY locked_at,id')]
    unique={}
    for r in source:
        if r.get('locked_at') and utc(r['locked_at'])<utc(r['start_utc']) and r.get('line') is not None:
            unique.setdefault((r['league'],r['event_id'],r['player'],r['market']),r)
    return list(unique.values())

def context(c,r,outcomes):
    """Attach observed roster identity and prior graded usage, never future minutes."""
    r=dict(r)
    roster=rows(c,'lineup_snapshot',r)
    teams={x['team'] for x in roster if x['player']==r.get('player')}
    if not r.get('team') and len(teams)==1:r['team']=teams.pop()
    if r.get('team') and 'usage_shares' not in r:
        players={x['player'] for x in roster if x['team']==r['team']}
        history={}
        for old in outcomes:
            if old['league']!=r['league'] or old['market']!=r['market'] or old.get('player') not in players:continue
            if not old.get('graded_at') or utc(old['graded_at'])>=utc(r['start_utc']) or utc(old['start_utc'])>=utc(r['start_utc'])-timedelta(hours=12):continue
            history.setdefault(old['player'],[]).append(old)
        # Conservative roster coverage; partial panels do not masquerade as team usage.
        if players and len(history)>=max(5,int(.8*len(players))):
            recent={p:sorted(rs,key=lambda x:x['start_utc'])[-3:] for p,rs in history.items()}
            means={p:sum(max(0,float(x['actual'])) for x in rs)/len(rs) for p,rs in recent.items()}
            total=sum(means.values())
            if total>0:
                r['usage_shares']={p:v/total for p,v in means.items()}
                r['usage_asof']=max(x['graded_at'] for rs in recent.values() for x in rs)
    return r

def candidates(snapshot_db=None, outcomes=None):
    outcomes=resolved() if outcomes is None else outcomes
    outcomes=list({(r["league"],r["event_id"],r.get("player"),r["market"]):r for r in outcomes}.values())
    p=Path(snapshot_db or path());groups={}
    for r in outcomes:
        for name,leagues in REGISTRY.items():
            if r['league'] in leagues:groups.setdefault((name,r['league'],r['market']),[])
    if not groups:
        for name,leagues in REGISTRY.items():
            for lg in leagues:groups[(name,lg,'all')]=[]
    if p.exists():
        with readonly(p) as c:
            c.row_factory=sqlite3.Row
            for original in outcomes:
                r=context(c,original,outcomes)
                for name,leagues in REGISTRY.items():
                    if r['league'] in leagues:
                        feature=build(c,name,r)
                        if feature is not None:groups[(name,r['league'],r['market'])].append(dict(r,features=feature))
    return [dict(clue=name,sport=lg,market=mk,n=len(rs),minimum_n=MIN_N,status='eligible' if len(rs)>=MIN_N else f'insufficient N: {len(rs)}/{MIN_N}',samples=rs) for (name,lg,mk),rs in groups.items()]

def status():
    """Constant-size daily health query; detailed N-gating is evaluated by the lab."""
    p=path()
    if not p.exists():return 'Snapshots: no database yet; lab requires 300 resolved rows per market/clue'
    with readonly(p) as c:
        counts={table:c.execute(f'SELECT count(*) FROM {table}').fetchone()[0] for table in ('line_snapshot','injury_snapshot','goalie_snapshot','lineup_snapshot')}
        errors=c.execute("SELECT count(*) FROM snapshot_run WHERE status='error'").fetchone()[0]
    return 'Snapshots: '+', '.join(f'{table.removesuffix("_snapshot")}={n}' for table,n in counts.items())+f'; source errors={errors}; lab minimum N={MIN_N}/market/clue'

def evaluate():
    """Expanding date folds; same correction/metrics and global BH family as lab.run.

    Prospective forecasts preserve their locked base predictions; chronological
    early folds discover, final 25% confirm. No automatic runtime promotion.
    """
    import numpy as np
    from scipy.stats import ttest_1samp, norm
    from models.lab.run import correction,metrics
    out=[];pending=[]
    for candidate in candidates():
        samples=candidate.pop('samples')
        if candidate['n']<MIN_N:pending.append(candidate);continue
        samples.sort(key=lambda r:r['start_utc']);dates=sorted({r['start_utc'][:10] for r in samples})
        if len(dates)<8:
            candidate['status']='insufficient chronological dates';pending.append(candidate);continue
        boundaries=[dates[int(len(dates)*f)] for f in (.4,.55,.7,.85)]+['9999']
        phases=[[],[]];effects=[]
        for i in range(4):
            tr=[r for r in samples if r['start_utc'][:10]<boundaries[i]]
            va=[r for r in samples if boundaries[i]<=r['start_utc'][:10]<boundaries[i+1]]
            if not tr or not va:continue
            ty=np.array([r['actual'] for r in tr]);tm=np.array([r['mean'] for r in tr]);tx=np.array([r['features'] for r in tr])
            vx=np.array([r['features'] for r in va]);delta,b=correction(tx,ty-tm,vx);effects.append(float(b[1]))
            sd=max(float(np.std(ty-tm)),.1)
            for r,d in zip(va,delta):phases[int(i==3)].append(dict(r,after=r['mean']+float(d),sd=sd))
        def score(rs):
            y=np.array([r['actual'] for r in rs]);mu=np.array([r['mean'] for r in rs]);line=np.array([r['line'] for r in rs]);sd=np.array([r['sd'] for r in rs]);after=np.array([r['after'] for r in rs])
            # Use a common training-residual Gaussian calibration for both comparisons.
            before,bl=metrics(y,mu,line,sd);result,al=metrics(y,after,line,sd)
            daily={}
            for r,lift in zip(rs,bl-al):daily.setdefault(r['start_utc'][:10],[]).append(float(lift))
            means=np.array([np.mean(v) for v in daily.values()]);pv=float(ttest_1samp(means,0,alternative='greater').pvalue) if len(means)>1 and np.std(means)>0 else 1.
            return before,result,pv,len(daily)
        if not all(phases):candidate['status']='insufficient folds';pending.append(candidate);continue
        before,after,pv,clusters=score(phases[0]);cb,ca,_,_=score(phases[1])
        candidate.update(baseline='locked prospective mean; train-residual Gaussian calibration',effect_size=float(np.mean(effects)),before=before,after=after,oos_lift={k:before[k]-after[k] for k in ('mae','rmse','logloss','brier')},p_value=pv,clusters=clusters,confidence='low',snapshot_clue=True,confirmation=dict(before=cb,after=ca),status='pending')
        out.append(candidate)
    return out,pending
