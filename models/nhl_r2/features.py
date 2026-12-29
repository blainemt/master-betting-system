"""Strictly earlier performance features; only schedule, ESPN odds and assumed
confirmed goalie identities may reference the target game (preregistered).
"""
import gzip
import json
from collections import defaultdict, deque
import numpy as np
import pandas as pd
from odds_hist.eval import devig, norm
from models.projection_v4.panels import ROOT, raw, minutes
from .pbp import load_game


def block(date):
    year=int(str(date)[:4])-(int(str(date)[5:7])<7)
    return {2023:'training',2024:'selection',2025:'confirmatory',2026:'holdout'}.get(year,'outside')


def allowed(date, dev):
    return block(date) in (('training','selection') if dev else ('training','selection','confirmatory','holdout')) and (block(date)!='holdout' or str(date)<'2026-11-01')


def load_inputs(dev=False):
    panel=raw('nhl');panel=panel[panel.date.map(lambda x:allowed(x,dev))].copy()
    games={}
    for folder in ('nhl_v2/box','nhl_box'):
        for path in sorted((ROOT/'data/raw'/folder).glob('*.json')):
            d=json.loads(path.read_text());gid=str(d['id'])
            if gid in games or not allowed(d.get('gameDate','1900-01-01'),dev) or gid not in set_ids(panel):continue
            g=dict(gid=gid,date=d['gameDate'],start=pd.Timestamp(d['startTimeUTC']),goalies={},goalie_stats={})
            for side in ('homeTeam','awayTeam'):
                t=d[side];abbr=t['abbrev'];g[side]=abbr
                g[side+'_name']=' '.join(t.get(k,{}).get('default','') for k in ('placeName','commonName')).strip()
                goalies=d.get('playerByGameStats',{}).get(side,{}).get('goalies',[])
                if goalies:
                    starter=max(goalies,key=lambda p:minutes(p.get('toi',0)))
                    g['goalies'][abbr]=str(starter['playerId'])
                for p in goalies:
                    sa=p.get('shotsAgainst',0);sv=p.get('saves',0)
                    if isinstance(p.get('saveShotsAgainst'),str):
                        sv,sa=map(float,p['saveShotsAgainst'].split('/'))
                    g['goalie_stats'][str(p['playerId'])]=(float(sv or 0),float(sa or 0),abbr)
            games[gid]=g
    return panel,games


def set_ids(panel):
    # Cached on this frame to avoid rebuilding the set for each raw file.
    if '_ids' not in panel.attrs:panel.attrs['_ids']=set(panel.gid)
    return panel.attrs['_ids']


def espn_odds(games):
    index=defaultdict(list)
    for p in sorted((ROOT/'data/raw/nhl_espn').glob('*.json.gz')):
        with gzip.open(p,'rt') as f:d=json.load(f)
        for e in d.get('events',[]):
            teams=e.get('teams',{})
            key=tuple(norm(teams.get(s,{}).get('name','')) for s in ('home','away'))
            index[key].append(e)
    result={}
    for gid,g in games.items():
        key=(norm(g['homeTeam_name']),norm(g['awayTeam_name']))
        matches=[e for e in index[key] if abs((pd.Timestamp(e['date'])-g['start']).total_seconds())<=86400]
        if len(matches)!=1:continue
        probs={};totals={}
        for o in matches[0].get('odds',[]):
            # Post-hoc fix (2026-10-21): ESPN "... - Live Odds" providers carry in-game/settled
            # moneylines for completed games (outcome leakage); drop them and any |price|>600.
            if 'live' in str(o.get('provider',{}).get('name','')).lower():continue
            ident=str(o.get('provider',{}).get('id',o.get('provider',{}).get('name','unknown')))
            prices=[]
            for side in ('homeTeamOdds','awayTeamOdds'):
                v=o.get(side,{})
                price=None
                for when in ('close','current'):
                    z=v.get(when,{}).get('moneyLine',{})
                    if isinstance(z,dict):z=z.get('american',z.get('alternateDisplayValue'))
                    try:price=float(z)
                    except (TypeError,ValueError):pass
                    if price:break
                if not price:
                    try:price=float(v.get('moneyLine'))
                    except (TypeError,ValueError):pass
                prices.append(price)
            if all(prices) and max(abs(x) for x in prices)<=600:probs[ident]=devig(*prices)
            try:totals[ident]=float(o['overUnder'])
            except (KeyError,ValueError,TypeError):pass
        result[gid]=(float(np.median(list(probs.values()))) if probs else np.nan,float(np.median(list(totals.values()))) if totals else np.nan)
    return result


class History:
    def __init__(self):
        self.ew={};self.n=0;self.last=None;self.recent=deque(maxlen=5)
    def update(self,r,start):
        w=1-2**(-1/5)
        for k,v in r.items():
            if isinstance(v,(int,float,np.number)) and np.isfinite(v):self.ew[k]=v if k not in self.ew else (1-w)*self.ew[k]+w*v
        self.n+=1;self.last=start;self.recent.append(r)


def build(panel,games,parsed=None,odds=None):
    """Batch equal start times before updating any history; return X + outcomes.

    asof is the latest performance source timestamp used, independently of the
    explicit target-game goalie identity/odds assumptions. Missing source counts
    remain missing, rather than fabricated zeros.
    """
    parsed=parsed or {};odds=odds if odds is not None else espn_odds(games)
    players=defaultdict(History);teams=defaultdict(list);team_ew=defaultdict(History);goalies=defaultdict(History)
    prior=defaultdict(lambda:defaultdict(float));rink=defaultdict(lambda:defaultdict(float));team_rinks=defaultdict(lambda:defaultdict(lambda:[0.,0.]));rink_clubs=defaultdict(lambda:defaultdict(int))
    rows=[];last_global=None
    groups={gid:g for gid,g in panel.groupby('gid',sort=False)}
    schedule=defaultdict(list)
    for gid,g in games.items():schedule[g['start']].append(gid)
    for start in sorted(schedule):
        updates=[]
        for gid in schedule[start]:
            g=games[gid];p=parsed.get(gid)
            if p is None:p=load_game(gid)
            stats=p['players'].set_index('pid').to_dict('index') if not p['players'].empty else {}
            ts=p['teams'].set_index('team').to_dict('index') if not p['teams'].empty else {}
            partners=p['partners'].to_dict('records') if not p['partners'].empty else []
            current=[]
            for r in groups[gid].to_dict('records'):
                pid=r['pid'];t=r['team'];opp=g['awayTeam'] if t==g['homeTeam'] else g['homeTeam'];h=players[pid];position='D' if r['defense'] else 'F';pr=prior[position]
                x={k:r[k] for k in ('gid','pid','date','team','home','points','sog','defense')}
                x.update(start=start,block=block(r['date']),fold=r['date'][:7]+'-01',asof=last_global,has_pbp=p['has_pbp'],has_shifts=p['has_shifts'],goalie_start_assumption=1.)
                x['toi']=h.ew.get('opportunity',18.)
                for st in ('ev','pp','sh'):
                    x[st+'_toi']=h.ew.get(st+'_seconds',np.nan)/60
                    for stat in ('icf','iff'):
                        prior_rate=pr.get(stat+'_'+st,0)/max(pr.get(st+'_seconds',0),1)
                        x[stat+'_'+st+'_60']=3600*(5*h.ew.get(stat+'_'+st,0)+3600*prior_rate)/(5*h.ew.get(st+'_seconds',0)+3600)
                conv_prior=pr.get('pbp_sog',0)/max(pr.get('icf',0),1) if pr.get('icf',0) else .55
                x['conversion']=(5*h.ew.get('pbp_sog',0)+30*conv_prior)/(5*h.ew.get('icf',0)+30)
                total_prior=pr.get('icf',0)/max(pr.get('pbp_minutes',0),1) if pr.get('pbp_minutes',0) else .2
                x['icf_60']=60*(5*h.ew.get('icf',0)+90*total_prior)/(5*h.ew.get('pbp_minutes',0)+90)
                x['points_60']=60*(5*h.ew.get('points',0)+90*(pr.get('points',0)/max(pr.get('opportunity',0),1)))/(5*h.ew.get('opportunity',0)+90)
                for stat,den in [('on_gf','five_seconds'),('primary_assists','pbp_minutes'),('secondary_assists','pbp_minutes')]:
                    scale=3600 if den=='five_seconds' else 60
                    x[stat+'_60']=scale*(5*h.ew.get(stat,0)+60*pr.get(stat,0)/max(pr.get(den,0),1))/(5*h.ew.get(den,0)+60)
                recent=teams[t][-5:];shares=[v.get('stats',{}).get(pid,{}) for v in recent]
                x['pp_share5']=sum(v.get('pp_unit_seconds',0) for v in shares)/max(sum(v.get('team_pp_seconds',0) for v in recent),1)
                x['pp1']=float(x['pp_share5']>=.5)
                co=defaultdict(float)
                for v in recent[-3:]:
                    for v2 in v['partners']:
                        if v2['pid']==pid:co[v2['partner']]+=v2['seconds']
                for partner_pos in ('F','D'):
                    candidates=[q for q in co if players[q].ew.get('defense',0)==(partner_pos=='D')]
                    top=sorted(candidates,key=lambda q:co[q],reverse=True)[:(2 if partner_pos=='F' else 1)]
                    weights=sum(co[q] for q in top)
                    for name,num,den,scale in [('attempts','icf','pbp_minutes',60),('finishing','goals','pbp_sog',1)]:
                        x[f'linemate_{partner_pos}_{name}']=sum(co[q]*players[q].ew.get(num,0)/max(players[q].ew.get(den,0),1)*scale for q in top)/max(weights,1)
                for phase,den in [('ev','ev_seconds'),('pk','pk_seconds')]:
                    eh=team_ew[opp].ew
                    for stat in ('ca','soga'):
                        key=f'{phase}_{stat}_{position}';n=5*eh.get(key,0);d=5*eh.get(den,0)
                        # Pooled strictly-prior position-specific allowed rate.
                        prt=prior['allowed'];base=prt.get(key,0)/max(prt.get(den,0),1)
                        x['opp_'+key]=3600*(n+3600*base)/(d+3600)
                wp,total=odds.get(gid,(np.nan,np.nan));x['win_prob']=wp if r['home'] else 1-wp;x['total']=total
                for label,club in [('opp_goalie',opp),('own_goalie',t)]:
                    goalie=g['goalies'].get(club);gh=goalies[goalie];sv=gh.ew.get('saves',0);sa=gh.ew.get('shots',0)
                    x[label+'_save']=(5*sv+90*.9)/(5*sa+90)
                    x[label+'_shots']=sa
                    x[label+'_starter']=float(sum(v.get('starter')==goalie for v in teams[club][-5:])>len(teams[club][-5:])/2) if teams[club] else np.nan
                home=g['homeTeam'];nr=rink[home]['n'];num=rink[home]['shots'];expected=0.
                for club,n_at_rink in rink_clubs[home].items():
                    outside=[v for venue,v in team_rinks[club].items() if venue!=home];n=sum(v[1] for v in outside)
                    expected+=n_at_rink*(sum(v[0] for v in outside)/n if n else 30.)
                x['rink_factor']=(num+600)/(expected+600) if nr else 1.
                for label,club in [('',t),('opp_',opp)]:
                    history=list(teams[club]);last=history[-1] if history else None
                    rest=(pd.Timestamp(g['date'])-pd.Timestamp(last['date'])).days if last else np.nan
                    x[label+'rest']=rest;x[label+'b2b']=float(rest==1) if last else np.nan
                trip=0
                for v in reversed(teams[t]):
                    if v['home']:break
                    trip+=1
                x['road_trip']=0 if r['home'] else trip+1
                rows.append(x)
                obs=dict(r)
                # Box opportunity/outcomes are always usable historical observations.
                if pid in stats:
                    obs.update({k:v for k,v in stats[pid].items() if isinstance(v,(float,int)) and k not in ('sog',)})
                    obs['pbp_sog']=stats[pid]['sog'];obs['pbp_minutes']=r['opportunity']
                    if not p['has_shifts']:
                        for k in list(obs):
                            if k.endswith('_seconds') or k.startswith('on_') or k.endswith(('_ev','_pp','_sh')):obs.pop(k,None)
                current.append((pid,position,obs))
            updates.append((g,p,stats,ts,partners,current))
        # No observation at the same timestamp can enter another game's features.
        for g,p,stats,ts,partners,current in updates:
            for pid,position,obs in current:
                players[pid].update(obs,start)
                for k,v in obs.items():
                    if isinstance(v,(int,float)) and np.isfinite(v):prior[position][k]+=v
            for club in (g['homeTeam'],g['awayTeam']):
                valid_ts=ts.get(club,{}) if p['has_shifts'] else {}
                teams[club].append(dict(start=start,date=g['date'],home=club==g['homeTeam'],stats=stats if p['has_shifts'] else {},team_stats=valid_ts,partners=partners,team_pp_seconds=valid_ts.get('pp_unit_seconds',0),starter=g['goalies'].get(club)))
                team_ew[club].update(valid_ts,start)
                for k,v in valid_ts.items():
                    if isinstance(v,(float,int)):prior['allowed'][k]+=v
            for pid,(sv,sa,club) in g['goalie_stats'].items():
                if sa>0:goalies[pid].update(dict(saves=sv,shots=sa),start)
            club_rows=[obs for _,_,obs in current];home=g['homeTeam']
            sums={club:sum(v['sog'] for v in club_rows if v['team']==club) for club in (g['homeTeam'],g['awayTeam'])}
            rink[home]['shots']+=sum(sums.values());rink[home]['n']+=1
            for club,s in sums.items():
                team_rinks[club][home][0]+=s;team_rinks[club][home][1]+=1;rink_clubs[home][club]+=1
        last_global=start
    d=pd.DataFrame(rows)
    if d.empty:return d,[]
    excluded={'gid','pid','date','team','points','sog','start','block','fold','asof','has_pbp','has_shifts','goalie_start_assumption'}
    cols=[c for c in d if c not in excluded]
    assert (d["asof"].isna() | (d["asof"]<d.start)).all()
    return d,cols
