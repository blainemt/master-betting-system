"""Offline CFB rate/exposure and archetype interactions. No admitted serving hook."""
from collections import defaultdict
from datetime import date
import math
import os
import numpy as np

MARKETS = {'player_rush_yds':('carries',4.5,12.,20.),
           'player_pass_yds':('attempts',7.,28.,40.),
           'player_reception_yds':('player_receptions',11.,3.,8.)}
GROUPS = {'RATE':['rate','exposure','rate_exposure','opportunity_trend','rate_missing'],
          'ARCHETYPE':['archetype_defense','defense_exposure','qb_runner','workhorse','defense_n'],
          'STRENGTH':['elo_gap','strength_share','strength_bench','returning_share'],
          'TEMPO':['both_tempo','tempo_share','opponent_tempo','share']}
GROUPS['ALL'] = list(dict.fromkeys(c for cols in GROUPS.values() for c in cols))

def enabled(group):
    if group not in GROUPS: raise ValueError(group)
    return os.getenv('MATCHUP_Q_'+group,'0').lower() in {'1','true','on','yes'}

def implied_totals(total,home_spread):
    """Home spread -14 means home expected to score fourteen more."""
    if total is None or home_spread is None:return None
    if not all(math.isfinite(float(v)) for v in (total,home_spread)):raise ValueError('nonfinite line')
    return (float(total)-float(home_spread))/2,(float(total)+float(home_spread))/2

def days(a,b):return (date.fromisoformat(a)-date.fromisoformat(b)).days

def weights(history,asof):return np.array([2**(-days(asof,r['date'])/42) for r in history],float)

def estimate(history,asof,market,league_prior=None):
    opp,prior_rate,prior_exposure,prior_units=MARKETS[market]
    if league_prior is not None:prior_rate,prior_exposure=league_prior
    valid=[r for r in history if r.get(market) is not None and r.get(opp) is not None and r[opp]>0]
    w=weights(valid,asof)
    units=sum(v*r[opp] for v,r in zip(w,valid));yards=sum(v*r[market] for v,r in zip(w,valid))
    rate=(yards+prior_units*prior_rate)/(units+prior_units)
    exposure=(sum(v*r[opp] for v,r in zip(w,valid))+3*prior_exposure)/(sum(w)+3)
    return rate,exposure,len(valid)==0

def build(games,players,emit_events=None):
    """Date-batched updates: current/future outcomes cannot alter a row's features.

    Only identity/event/team from the current box selects rows. Thus replay remains
    participation-conditioned; this function does not claim DNP/announced-QB knowledge.
    """
    events=defaultdict(list); dates=defaultdict(list)
    for r in players:events[str(r['event'])].append(r)
    for g in games:
        if g['completed']:dates[g['date']].append(g)
    hist=defaultdict(list);teamhist=defaultdict(list);defense=defaultdict(list)
    ratings=defaultdict(lambda:1500.);out=[];latest=None
    league_stats={m:np.zeros(3) for m in MARKETS}
    for day,gs in sorted(dates.items()):
        pending=[]
        if latest:
            decay=2**(-days(day,latest)/42)
            for m in league_stats:league_stats[m]*=decay
        league_prior={m:((league_stats[m][0]+u*pr)/(league_stats[m][1]+u),(league_stats[m][1]+3*pe)/(league_stats[m][2]+3)) for m,(o,pr,pe,u) in MARKETS.items()}
        for g in sorted(gs,key=lambda x:str(x['event'])):
            rows=events[str(g['event'])];teams={t['id']:t for t in g['teams']}
            for r in rows:
                if emit_events is not None and str(g['event']) not in emit_events:continue
                if r['team'] not in teams:continue
                tid=r['team'];opid=teams[tid]['opponent'];h=hist[r['player_id']][-30:]
                for market,(opportunity,pr,pe,pu) in MARKETS.items():
                    if r.get(market) is None:continue
                    rate,exposure,missing=estimate(h,day,market,league_prior[market])
                    # Prior-only passer participation determines QB archetype.
                    qb=any((z.get('attempts') or 0)>=5 for z in h[-5:])
                    recent=[z for z in h[-5:] if z.get(opportunity) is not None]
                    share=(sum(z.get('_share',{}).get(opportunity,0) for z in recent)+2*.2)/(len(recent)+2)
                    archetype='qb' if qb else ('workhorse' if share>=.45 else 'committee')
                    dh=defense[(opid,market,archetype)][-100:];dw=weights(dh,day)
                    # Prior is zero rate residual, 50 opportunity units.
                    dn=sum(w*z['units'] for w,z in zip(dw,dh))
                    dr=sum(w*z['residual'] for w,z in zip(dw,dh))/(dn+50)
                    th=teamhist[tid][-10:];oh=teamhist[opid][-10:]
                    def tempo(hs):
                        w=weights(hs,day);return (sum(v*z['plays'] for v,z in zip(w,hs))+3*65)/(sum(w)+3)
                    tp,ot=tempo(th),tempo(oh);gap=(ratings[tid]-ratings[opid])/400
                    previous_ids=set(th[-1]['participants']) if th else set()
                    # Returning offensive share, not returning-production recruitment rating.
                    returning=(sum(th[-1]['shares'].get(pid,0) for pid in previous_ids & set(th[-2]['participants'])) if len(th)>1 else .5)
                    trend=(sum(z[opportunity] for z in recent[-2:])/max(len(recent[-2:]),1)-exposure) if recent else 0
                    out.append(dict(event=str(g['event']),player_id=str(r['player_id']),market=market,date=day,feature_max_date=latest,
                        rate=rate,exposure=exposure,rate_exposure=rate*exposure,opportunity_trend=trend,rate_missing=int(missing),
                        archetype_defense=dr,defense_exposure=dr*exposure,qb_runner=int(qb),workhorse=int(archetype=='workhorse'),defense_n=dn,
                        elo_gap=gap,strength_share=gap*share,strength_bench=gap*(1-share),returning_share=returning,
                        both_tempo=(tp+ot)/2,tempo_share=(tp+ot)/2*share,opponent_tempo=ot,share=share))
            pending.append((g,rows))
        for g,rows in pending:
            teams={t['id']:t for t in g['teams']}
            totals={tid:{o:sum((r.get(o) or 0) for r in rows if r['team']==tid) for o in ['attempts','carries','player_receptions']} for tid in teams}
            for r in rows:
                if r['team'] not in teams:continue
                tid=r['team'];opid=teams[tid]['opponent'];h=hist[r['player_id']][-30:]
                qb=any((z.get('attempts') or 0)>=5 for z in h[-5:])
                for market,(opp,pr,pe,pu) in MARKETS.items():
                    if r.get(market) is None or not r.get(opp) or r[opp]<=0:continue
                    rate,_,_=estimate(h,day,market,league_prior[market])
                    recent=[z for z in h[-5:] if z.get(opp) is not None]
                    share=(sum(z.get('_share',{}).get(opp,0) for z in recent)+.4)/(len(recent)+2)
                    archetype='qb' if qb else ('workhorse' if share>=.45 else 'committee')
                    defense[(opid,market,archetype)].append(dict(date=day,units=r[opp],residual=r[market]-rate*r[opp]))
                    league_stats[market]+=np.array([r[market],r[opp],1.])
                z=dict(r);z['_share']={o:(r.get(o) or 0)/max(totals[tid][o],1) for o in totals[tid]};hist[r['player_id']].append(z)
            updates={}
            for tid,t in teams.items():
                op=teams[t['opponent']]
                plays=totals[tid]['attempts']+totals[tid]['carries']
                teamhist[tid].append(dict(date=day,plays=plays,participants=[r['player_id'] for r in rows if r['team']==tid],shares={r['player_id']:(r.get('carries') or 0)/max(totals[tid]['carries'],1) for r in rows if r['team']==tid}))
                if t.get('score') is not None and op.get('score') is not None:
                    expected=1/(1+10**((ratings[op['id']]-ratings[tid])/400))
                    outcome=1 if t['score']>op['score'] else 0 if t['score']<op['score'] else .5
                    updates[tid]=24*(outcome-expected)
            for tid,delta in updates.items():ratings[tid]+=delta
        latest=day
    return out
