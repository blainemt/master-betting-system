"""Offline historical measurement. No target-game PBP enters pregame features."""
from collections import defaultdict
import math
import re


def actor_ids(play):
    return [str(p.get('athlete',{}).get('id')) for p in play.get('participants',[]) if p.get('athlete',{}).get('id') is not None]


def shot_location(play):
    if not play.get('shootingPlay') or play.get('pointsAttempted') not in (2,3):
        return None
    if play['pointsAttempted']==3:
        return 'three'
    text=play.get('text','').lower()
    distance=re.search(r'(\d+)-foot',text)
    if distance:
        return 'rim' if int(distance[1])<=4 else 'two_other'
    if any(word in text for word in ('layup','dunk','tip shot','tip-in')):
        return 'rim'
    return 'unknown_two'


def shot_counts(summary):
    counts=defaultdict(lambda:defaultdict(float))
    for play in summary.get('plays',[]):
        ids=actor_ids(play);bucket=shot_location(play)
        if bucket is None or not ids:
            continue
        counts[ids[0]][bucket+'_a']+=1
        counts[ids[0]][bucket+'_m']+=int(bool(play.get('scoringPlay')))
    return {pid:dict(v) for pid,v in counts.items()}


def q1_stints(summary,rows):
    """Fail closed on lineup/actor contradictions; no period-break inference."""
    players={r['pid']:r for r in rows};teams=sorted({r['team'] for r in rows})
    if len(teams)!=2:return dict(valid=False,reason='teams')
    lineup={t:{r['pid'] for r in rows if r['team']==t and r['starter']} for t in teams}
    if any(len(v)!=5 for v in lineup.values()):return dict(valid=False,reason='starters_not_five')
    exposure=defaultdict(float);stats=defaultdict(lambda:[0.,0.,0.,0.]);clock=0.;q1plays=0;points=defaultdict(float)
    active=lambda:set.union(*lineup.values())
    for play in summary.get('plays',[]):
        period=play.get('period',{}).get('number')
        if period!=1:continue
        try:
            display=play['clock']['displayValue']
            if ':' in display:
                mins,secs=display.split(':');elapsed=720-60*float(mins)-float(secs)
            else:
                elapsed=720-float(display)
        except (KeyError,ValueError):return dict(valid=False,reason='clock')
        if elapsed<clock-1e-6:return dict(valid=False,reason='nonmonotone_clock')
        q1plays+=1;duration=(elapsed-clock)/60
        for t in teams:
            roster=[r['pid'] for r in rows if r['team']==t]
            for pid in lineup[t]:
                for teammate in roster:
                    if pid!=teammate:exposure[(pid,teammate,teammate in lineup[t])]+=duration
        clock=elapsed;ids=actor_ids(play);kind=play.get('type',{}).get('text','').lower()
        if 'substitution' in kind:
            if len(ids)<2 or ids[0] not in players or ids[1] not in players:return dict(valid=False,reason='unknown_sub')
            team=players[ids[0]]['team']
            if players[ids[1]]['team']!=team or ids[1] not in lineup[team] or ids[0] in lineup[team]:return dict(valid=False,reason='sub_lineup_conflict')
            lineup[team].remove(ids[1]);lineup[team].add(ids[0]);continue
        # Every credited player must be on court. Team-only plays carry no actor.
        credit=[]
        if play.get('scoringPlay') and ids:
            credit.append((ids[0],0,float(play.get('scoreValue',0))))
            if play.get('pointsAttempted')==3:credit.append((ids[0],3,1.))
            if len(ids)>1 and 'assists' in play.get('text','').lower():credit.append((ids[1],2,1.))
        if 'rebound' in kind and ids:credit.append((ids[0],1,1.))
        for pid,j,value in credit:
            if pid not in active():return dict(valid=False,reason='stat_actor_not_on_court')
            team=players[pid]['team']
            if j==0:points[team]+=value
            for teammate,r in players.items():
                if teammate!=pid and r['team']==team:stats[(pid,teammate,teammate in lineup[team])][j]+=value
    if not q1plays or clock<710:return dict(valid=False,reason='incomplete_q1')
    # End-of-period endpoint, even if final logged event occurred at .2 seconds.
    duration=(720-clock)/60
    for t in teams:
        for pid in lineup[t]:
            for teammate,r in players.items():
                if teammate!=pid and r['team']==t:exposure[(pid,teammate,teammate in lineup[t])]+=duration
    pairs=[dict(pid=k[0],teammate=k[1],on=k[2],minutes=v,stats=stats[k]) for k,v in exposure.items() if v>0]
    # Independent quarter scoreboard check when supplied. Synthetic unit fixtures
    # may omit it; acquisition rejects/records actual source omissions separately.
    competitions=summary.get('header',{}).get('competitions',[])
    checked=0
    if competitions:
        for competitor in competitions[0].get('competitors',[]):
            team=competitor.get('team',{}).get('displayName');lines=competitor.get('linescores',[])
            if team not in teams or not lines:continue
            try:expected=float(lines[0]['displayValue'])
            except (KeyError,TypeError,ValueError):continue
            checked+=1
            if abs(points[team]-expected)>1e-6:return dict(valid=False,reason='q1_scoreboard_mismatch')
    return dict(valid=True,reason=None,pairs=pairs,plays=q1plays,scoreboard_checks=checked,points=dict(points))
