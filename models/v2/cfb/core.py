"""Strict PT-date lagged CFB features; no outcome rows from prediction date."""
from collections import defaultdict
import datetime as dt
import json
from pathlib import Path
import numpy as np
import pandas as pd
from models.v2.cfb.data import RAW, number

MARKETS={'player_pass_yds':224.5,'player_rush_yds':49.5,'player_reception_yds':49.5,'player_receptions':3.5,'player_pass_tds':1.5,'player_pass_completions':19.5}
FEATURES=['prior_mean','l3','l5','season_mean','form3','form5','prior_sd','appearances','role_share','role_trend','target_share','targets_missing','vacated_share','qb_change_prior','opp_allowed','opp_strength','opponent_fbs','pace','opp_pace','rest','bye','travel_km','travel_missing','home','neutral','new_team','spread','implied_total','odds_missing','weather_wind','weather_temp','weather_precip','weather_missing','indoor','roof_missing']

def load():
    def read(name):
        p=RAW/f'{name}.jsonl'
        if not p.exists():raise ValueError(f'missing CFB {name} panel at {p}; restore data/raw/cfb from the verified Drive archive, then run python3 -m models.v2.cfb.data and python3 -m models.v2.cfb.enrich_data')
        return [json.loads(s) for s in p.read_text().splitlines() if s]
    return read('games'),read('players')

def avg(x,default=0):return float(np.mean(x)) if len(x) else default

def distance(a,b):
    try:
        aa=a.get('location',a);bb=b.get('location',b)
        la,lo,lb,lp=map(float,[aa['latitude'],aa['longitude'],bb['latitude'],bb['longitude']])
        r=np.radians([la,lo,lb,lp]);d=r[2:]-r[:2]
        return 6371*2*np.arcsin(np.sqrt(np.sin(d[0]/2)**2+np.cos(r[0])*np.cos(r[2])*np.sin(d[1]/2)**2)),0
    except (KeyError,TypeError,ValueError):return 0.,1

def build(games,players,future_date=None,output_start=None):
    byevent=defaultdict(list)
    for r in players:byevent[r['event']].append(r)
    ph=defaultdict(list);th=defaultdict(list);defense=defaultdict(list);league=defaultdict(list)
    output=[]; dates=defaultdict(list)
    for g in games:
        if g['completed'] or g['date']==future_date:dates[g['date']].append(g)
    for date in sorted(dates):
        pending=[]
        for game in sorted(dates[date],key=lambda g:g['event']):
            if not game['completed']:
                # Last known team roster is a plausibility proxy, not availability confirmation.
                rows=[]
                for t in game['teams']:
                    roster=t.get('roster')
                    ids=[str(a['id']) for a in roster] if roster is not None else [pid for pid,h in ph.items() if h[-1]['team']==t['id']]
                    for pid in ids:
                        h=ph.get(pid,[])
                        if not h:continue
                        days=(dt.date.fromisoformat(date)-dt.date.fromisoformat(h[-1]['date'])).days
                        if days<=(365 if roster is not None else 60):
                            r=dict(h[-1]);r.update(event=game['event'],date=date,season=game['season'],team=t['id']);rows.append(r)
            else:rows=byevent[game['event']]
            totals={t['id']:{m:sum((r.get(m) or 0) for r in rows if r['team']==t['id']) for m in [*MARKETS,'attempts','carries','targets']} for t in game['teams']}
            # Daily callers need only the target-date feature rows; historical
            # games still update all histories below, without materializing a
            # full training panel on every forecast.
            for row in rows if (future_date is None or date == future_date) and (output_start is None or date >= output_start) else []:
                tid=row['team'];team=next((t for t in game['teams'] if t['id']==tid),None)
                if team is None:continue
                opp=team['opponent'];hist=ph[row['player_id']];teamhist=th[tid];opphist=th[opp]
                position=hist[-1]['position'] if hist else 'UNK'
                for market in MARKETS:
                    if game['completed'] and row.get(market) is None:continue
                    h=[r for r in hist if r.get(market) is not None]
                    if len(h)<3:continue
                    h=h[-20:];v=[r[market] for r in h];new=int(h[-1]['team']!=tid)
                    weights=np.array([.5 if r['team']!=tid else 1 for r in h[-10:]])
                    prior=float(np.average(v[-10:],weights=weights))
                    season=[r[market] for r in h if r['season']==game['season'] and r['team']==tid]
                    seasonmean=(sum(season)+3*prior)/(len(season)+3)
                    n=len(season);l3=avg(v[-3:]);l5=avg(v[-5:]);shrink=n/(n+5)
                    opportunity='attempts' if 'pass_' in market else ('carries' if 'rush_' in market else 'player_receptions')
                    shares=[r.get('_share',{}).get(opportunity,0) for r in h]
                    role=avg(shares[-5:]);trend=(avg(shares[-3:])-avg(shares))*shrink
                    ds=defense[(opp,position,market)]
                    lg=league[(position,market)]
                    allowed=prior+sum(ds)/(len(ds)+50)
                    rest=(dt.date.fromisoformat(date)-dt.date.fromisoformat(teamhist[-1]['date'])).days if teamhist else 7
                    travel,missing=distance(teamhist[-1]['venue'] if teamhist else {},game['venue'])
                    latest=teamhist[-1] if teamhist else {};previous=teamhist[-2] if len(teamhist)>1 else {}
                    vacated=0.
                    if previous:
                        leader=previous.get('leaders',{}).get(opportunity)
                        if leader and leader not in latest.get('participants',[]):vacated=previous.get('leader_shares',{}).get(opportunity,0)
                    qbchange=int(bool(previous) and previous.get('leaders',{}).get('attempts')!=latest.get('leaders',{}).get('attempts'))
                    # Untimestamped historical odds/weather cannot enter predictive features.
                    x=dict(prior_mean=prior,l3=l3,l5=l5,season_mean=seasonmean,form3=(l3-seasonmean)*shrink,form5=(l5-seasonmean)*shrink,prior_sd=float(np.std(v)),appearances=len(h),role_share=role,role_trend=trend,target_share=avg([r.get('_share',{}).get('targets',0) for r in h[-5:]]),targets_missing=int(not any(r.get('targets') is not None for r in h)),vacated_share=vacated,qb_change_prior=qbchange,opp_allowed=allowed,opp_strength=avg([t['score'] for t in opphist[-8:]],28),opponent_fbs=next((int(t['fbs']) if t.get('fbs') is not None else -1 for t in game['teams'] if t['id']==opp),-1),pace=avg([t['plays'] for t in teamhist[-5:]],65),opp_pace=avg([t['plays'] for t in opphist[-5:]],65),rest=min(rest,60),bye=int(rest>=12),travel_km=travel,travel_missing=missing,home=int(team['home']),neutral=int(game['neutral']),new_team=new,spread=0,implied_total=0,odds_missing=1,weather_wind=0,weather_temp=0,weather_precip=0,weather_missing=1,indoor=int(bool(game['indoor'])),roof_missing=int(game['indoor'] is None))
                    maxdate=max(r['date'] for r in h)
                    assert maxdate<date
                    output.append(dict(event=game['event'],date=date,season=game['season'],team=tid,team_abbr=team['abbr'],position=position,baseline_exposure=float(weights.sum()),player_id=row['player_id'],display=row['display'],market=market,y=row.get(market) if game['completed'] else None,features_asof=maxdate,**x))
            if game['completed']:pending.append((game,rows,totals))
        # Commit all outcomes only after every event on the date has been featurized.
        for game,rows,totals in pending:
            for r in rows:
                r=dict(r);r['_share']={m:(r.get(m) or 0)/max(totals[r['team']][m],1) for m in ['attempts','carries','player_receptions','targets']}
                ph[r['player_id']].append(r)
                opponent=next(t['opponent'] for t in game['teams'] if t['id']==r['team'])
                for m in MARKETS:
                    if r.get(m) is not None:
                        prior_values=[z[m] for z in ph[r['player_id']][:-1] if z.get(m) is not None and z['date']<game['date']][-10:]
                        expected=avg(prior_values,avg(league[(r['position'],m)],r[m]))
                        defense[(opponent,r['position'],m)].append(r[m]-expected)
                        league[(r['position'],m)].append(r[m])
            for t in game['teams']:
                trs=[r for r in rows if r['team']==t['id']];leaders={};ls={}
                for m in ['attempts','carries','player_receptions','targets']:
                    lead=max(trs,key=lambda r:r.get(m) or 0,default={})
                    leaders[m]=lead.get('player_id');ls[m]=(lead.get(m) or 0)/max(totals[t['id']][m],1)
                plays=sum((r.get('attempts') or 0)+(r.get('carries') or 0) for r in trs)
                th[t['id']].append(dict(date=game['date'],score=t['score'] or 0,plays=plays,venue=game['venue'],leaders=leaders,leader_shares=ls,participants=[r['player_id'] for r in trs]))
    return pd.DataFrame(output)
