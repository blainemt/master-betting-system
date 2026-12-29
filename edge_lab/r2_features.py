"""Frozen R2 feature definitions, expanding earlier-season priors only."""
import math
from collections import defaultdict
from datetime import date
import numpy as np
from scipy.special import logit
from scipy.stats import nbinom
from .r2_data import prior,mean
from .context import season


def distribution(values,league,line,yards=False):
    """Return conditional over probability, push mass and discrete CRPS support."""
    v=np.asarray(values[-25:],float);a=np.asarray(league,float);n=len(v)
    if n<10 or len(a)<2:return None
    if yards:
        av,ac=np.unique(a,return_counts=True);vv,vc=np.unique(v,return_counts=True)
        support=np.union1d(vv,av);mass=np.zeros(len(support))
        mass[np.searchsorted(support,vv)]+=vc/(n+25)
        mass[np.searchsorted(support,av)]+=25*ac/(len(a)*(n+25))
    else:
        mu=(v.sum()+10*a.mean())/(n+10)
        variance=max((n*v.var(ddof=1)+25*a.var(ddof=1))/(n+25),mu+1e-6)
        if mu<=0:return None
        size=mu*mu/(variance-mu);prob=size/(size+mu)
        top=int(nbinom.ppf(1-1e-10,size,prob));support=np.arange(top+1);mass=nbinom.pmf(support,size,prob)
    over=float(mass[support>line].sum());under=float(mass[support<line].sum());push=float(mass[support==line].sum())
    if over+under<=0:return None
    return dict(p=float(np.clip(over/(over+under),1e-6,1-1e-6)),push=push,support=support,mass=mass)


def features(rows,lg,records,history,tg,games):
    """Attach features to modal contracts, never using target-box metadata."""
    seasons=sorted({r['season'] for r in rows});priors={};league_cache={};player_previous={};rink_cache={}
    for yr in seasons:
        old=[a for a in records if a['season']<yr]
        oldgames=[g for gg in tg.values() for g in gg if g['season']<yr and g['complete']]
        priors[yr]=(old,oldgames)
        stats=set(k for k in old[0] if k in ('points','rebounds','assists','threes','receptions','receiving_yards','rushing_yards','sog')) if old else set()
        for stat in stats:
            league_cache[yr,stat,None]=np.array([z[stat] for z in old],float)
            for pos in ('WR','TE','RB','QB'):league_cache[yr,stat,pos]=np.array([z[stat] for z in old if z['pos']==pos],float)
        bypid=defaultdict(list)
        for z in old:
            if z['season']==yr-1:bypid[z['pid']].append(z)
        for pid,hh in bypid.items():
            for stat in stats:player_previous[yr,pid,stat]=[z[stat] for z in hh]
        if lg=='nhl':
            rink_cache[yr,'rate']=sum(z['sog'] for z in old)/sum(z['exposure'] for z in old) if old else None
    lines=defaultdict(list)
    for r in rows:lines[r['pid'],r['market'],r['season']].append(r['line'])
    for idx,r in enumerate(rows):
        if idx%10000==0:print('features',lg,idx,flush=True)
        cutoff=min(q['snapshot_ts'][:10] for q in r['quotes']);h=prior(history[r['pid']],cutoff)
        r['features']={};r['feature_cutoff']=cutoff
        if not h:continue
        last=h[-1];team=last['team'];g=games.get(r['gid'])
        # Prior membership must agree with independently cached schedule identity.
        if not g or team not in g['teams'] or len(g['teams'])!=2:continue
        opp=next(t for t in g['teams'] if t!=team);r['team']=team;r['home']=float(team==g.get('home'));r['prior_position']=last['pos']
        a=prior(tg[team],cutoff);b=prior(tg[opp],cutoff);old,oldgames=priors[r['season']]
        if lg=='nhl':
            arena=g.get('arena');arenagames={z['gid']:z for z in oldgames if z.get('arena')==arena and arena is not None}
            arenagames={k:z for k,z in arenagames.items() if z.get('duration') is not None}
            lgames={z['gid']:z for z in oldgames if z.get('duration') is not None}
            def combined(z):
                return sum(x['totals']['sog'] for gg in tg.values() for x in gg if x['gid']==z['gid'])
            # Precomputed per-game combined totals avoid quadratic scans.
            if len(arenagames)>=20 and lgames:
                if not hasattr(features,'_rink'):features._rink={}
                key=id(tg)
                if key not in features._rink:
                    totals=defaultdict(float)
                    for gg in tg.values():
                        for x in gg:
                            if x.get('duration') is not None:totals[x['gid']]+=x['totals']['sog']*60/x['duration'] if x['complete'] else 0
                    features._rink[key]=totals
                totals=features._rink[key];center=np.mean([totals[k] for k in lgames]);effect=(sum(totals[k] for k in arenagames)+20*center)/(len(arenagames)+20)-center
                r['features']['R-RINK']=[float(effect),r['home'],float(effect)*r['home']]
        if lg=='nfl' and len(h)>=8:
            s3=mean(h,'exposure',3);s8=mean(h,'exposure',8);ts3=mean(h,'target',3);ts8=mean(h,'target',8)
            carry=[z['carries']/z['team_carries'] if z.get('carries') is not None and z['team_carries']>0 else None for z in h[-8:]]
            rest=min(21,(date.fromisoformat(r['date'])-date.fromisoformat(h[-1]['date'])).days)
            if all(z is not None for z in (s3,s8,ts3,ts8)) and all(z is not None for z in carry):r['features']['R-NFL']=[s3,s8,s3-s8,ts3,ts8,ts3-ts8,float(np.mean(carry)),rest,r['home']]
        if len(h)<10:continue
        stat={'player_points':'points','player_rebounds':'rebounds','player_assists':'assists','player_threes':'threes','player_receptions':'receptions','player_reception_yds':'receiving_yards','player_rush_yds':'rushing_yards','player_shots_on_goal':'sog'}[r['market']]
        pos=last['pos'];lp=[] if lg=='nfl' and stat.endswith('yards') and pos is None else league_cache.get((r['season'],stat,pos if lg=='nfl' and stat.endswith('yards') else None),[])
        dist=distribution([z[stat] for z in h[-25:]],lp,r['line'],lg=='nfl' and stat.endswith('yards')) if old else None
        if dist:
            r['features']['R-DIST']=[float(logit(dist['p'])-logit(r['market_p']))]
            # Discrete CRPS integral, retaining negative yardage atoms.
            support=dist['support'];cdf=np.cumsum(dist['mass']);y=r['actual'] if r.get('graded',True) else 0
            grid=np.unique(np.r_[support,y]); ix=np.searchsorted(support,grid[:-1],side='right')-1
            f=np.where(ix>=0,cdf[np.maximum(ix,0)],0)
            r['distribution_crps']=float(np.sum((f-(grid[:-1]>=y))**2*np.diff(grid)))
            r['distribution_p']=dist['p']
        # Position-defense shrinkage uses only complete historical boxes.
        bb=b[-20:];league=[z for z in oldgames if z['pace'] is not None] if lg=='nba' else oldgames
        dvp=None
        if pos and len(bb)>=10 and all(z['complete'] for z in bb) and league:
            def den(z):return z['pace'] if lg=='nba' else 1
            if all(den(z) is not None and den(z)>0 for z in bb):
                ld=sum(den(z) for z in league);ldrate=sum(z['allowed'][pos,stat] for z in league)/ld
                shrink=20*ld/len(league);dvp=(sum(z['allowed'][pos,stat] for z in bb)+shrink*ldrate)/(sum(den(z) for z in bb)+shrink)-ldrate
                if lg=='nba':dvp*=100
                r['features']['R-DVP']=[dvp]
        exposure=[z.get('exposure') for z in h[-10:]]
        if any(x is None or not math.isfinite(x) for x in exposure):continue
        m10=float(np.mean(exposure));m3=float(np.mean(exposure[-3:]));sd=float(np.std(exposure,ddof=1))
        if m10<=0:continue
        cv=sd/m10;r['exposure_mean']=m10;r['cv']=cv;r['trend']=m3/m10-1
        r['features']['R-VOL']=[cv,(m10-float(np.median(exposure)))/m10]
        ref=lines.get((r['pid'],r['market'],r['season']-1),[])
        prev=player_previous.get((r['season'],r['pid'],stat),[])
        if len(ref)>=10 and len(prev)>=2:r['features']['R-STALE']=[(float(np.median(ref))-r['line'])/max(1,float(np.std(prev,ddof=1))),(float(np.median(ref))-r['line'])/max(1,float(np.std(prev,ddof=1)))*r['trend']]
        rate3=sum(z[stat] for z in h[-3:])/sum(exposure[-3:]) if m3>0 else float('nan');rate10=sum(z[stat] for z in h[-10:])/sum(exposure)
        role=[r['trend'],(rate3-rate10)/max(rate10,.01)]
        if lg=='nba':
            def usage(n):
                hh=h[-n:]
                if any(z.get('team_usage') is None for z in hh):return None
                den=sum(z['team_usage'] for z in hh)
                return (sum(z['usage'] for z in hh)+15)/(den+150)
            u3=usage(3);u10=usage(10)
            if u3 is not None and u10 is not None:role.append(u3-u10);r['features']['R-ROLE']=role
        elif lg=='nhl':
            pp3=mean(h,'pp',3);pp10=mean(h,'pp',10)
            if pp3 is not None and pp10 is not None:
                role.append(pp3/m3-pp10/m10);r['features']['R-ROLE']=role
        else:
            ts3=mean(h,'target',3);ts8=mean(h,'target',8)
            if ts3 is not None and ts8 is not None:role.append(ts3-ts8);r['features']['R-ROLE']=role
        rest=min(21 if lg=='nfl' else 14,(date.fromisoformat(r['date'])-date.fromisoformat(h[-1]['date'])).days)
        if lg=='nba':
            pa=mean(a,'pace',10);pb=mean(b,'pace',10)
            lpaces=[z['pace'] for z in oldgames if z['pace'] is not None]
            if pa is not None and pb is not None and lpaces and usage(25) is not None:
                pace=(pa+pb)/2-float(np.mean(lpaces));r['features']['R-PACE']=[pace,pace*usage(25)]
                if dvp is not None :r['features']['R-NBA']=[m3,m10,m3-m10,sd,mean(h,'starter',10),usage(25),dvp+100*ldrate,pa,pb,rest,float(rest==1)]
            if len(a)>=10 and len(b)>=10 and len(h)>=20:
                margins=[mean(x,'margin',min(20,len(x))) for x in (a,b)]
                if all(x is not None for x in margins):
                    blow=abs(margins[0]-margins[1])/10
                    low=np.mean([h[j]['exposure']<.75*np.mean([z['exposure'] for z in h[j-10:j]]) for j in range(len(h)-10,len(h))])
                    r['features']['R-BLOW']=[blow,blow*m10/48,float(low)]
        elif lg=='nfl':
            s8=mean(h,'exposure',8);s3=mean(h,'exposure',3);ts3=mean(h,'target',3);ts8=mean(h,'target',8)
            carry=[z['carries']/z['team_carries'] if z.get('carries') is not None and z['team_carries']>0 else None for z in h[-8:]]
            if ts3 is not None and ts8 is not None and all(z is not None for z in carry):r['features']['R-NFL']=[s3,s8,s3-s8,ts3,ts8,ts3-ts8,float(np.mean(carry)),rest,r['home']]
        else:
            pp3=mean(h,'pp',3);pp10=mean(h,'pp',10);hh=h[-25:];sog_prior=rink_cache[r['season'],'rate']
            team_pp=[z.get('team_pp') for z in h[-10:]]
            if pp3 is not None and pp10 is not None and all(z is not None for z in team_pp) and sum(team_pp)>0 and dvp is not None and sog_prior is not None and a and b:
                tr=min(14,(date.fromisoformat(r['date'])-date.fromisoformat(a[-1]['date'])).days);orr=min(14,(date.fromisoformat(r['date'])-date.fromisoformat(b[-1]['date'])).days)
                r['features']['R-NHL']=[m3,m10,m3-m10,sd,pp3,pp10,sum(z['pp'] for z in h[-10:])/sum(team_pp),(sum(z['sog'] for z in hh)+100*sog_prior)/(sum(z['exposure'] for z in hh)+100),dvp+ldrate,tr,float(tr==1),float(orr==1)]
        r['features']={f:x for f,x in r['features'].items() if all(v is not None and math.isfinite(v) for v in x)}
    return rows
