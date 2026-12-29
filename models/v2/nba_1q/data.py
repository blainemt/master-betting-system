"""ESPN play-by-play accounting and immutable local derived dataset."""
import json
from pathlib import Path
from collections import defaultdict
import pandas as pd
ROOT=Path(__file__).resolve().parents[3]
OUT=ROOT/'data/nba_1q'
def inflate(obj):
    if 'header' in obj: return obj
    gid=str(obj['id']); box=None
    for base in [ROOT/'data/raw/nba_box',ROOT/'data/raw/nba_v2/box']:
        path=base/(gid+'.json')
        if path.exists(): box=json.loads(path.read_text()); break
    if box is None: raise ValueError('Missing boxscore for slim '+gid)
    plays=[]; previous=0
    for p in obj.get('plays',[]):
        total=p.get('h',0)+p.get('a',0); delta=total-previous; previous=total
        text=p.get('x') or ''; typ=p.get('t') or ''
        # Slim removed scoring flags; recover successful shots from score changes.
        scoring=0<delta<=4 and ('makes' in text.lower() or 'goaltend' in text.lower())
        plays.append(dict(period={'number':p['p']},clock={'displayValue':p['c']},type={'text':typ},text=text,team={'id':str(p.get('tm',''))},participants=[{'athlete':{'id':str(a)}} for a in p.get('ath',[])],scoringPlay=scoring,scoreValue=delta if scoring else 0,shootingPlay=('shot' in typ.lower() or 'layup' in typ.lower() or 'dunk' in typ.lower() or 'free throw' in typ.lower())))
    return dict(header={'id':gid,'competitions':[{'date':obj['date'],'status':{'type':{'completed':True}},'competitors':obj.get('competitors',[])}]},boxscore={'players':box['players']},plays=plays)

def extract(obj):
    obj=inflate(obj)
    h=obj.get('header',{}); comp=h.get('competitions',[{}])[0]
    if not comp.get('status',{}).get('type',{}).get('completed'): return []
    date=comp.get('date','')[:10]; gid=h.get('id'); rows={}; teams={}
    for team in obj.get('boxscore',{}).get('players',[]):
        tid=team['team']['id']; teams[tid]=team['team'].get('abbreviation',tid)
        for group in team.get('statistics',[]):
            labels=group.get('labels',group.get('names',[]))
            for a in group.get('athletes',[]):
                stats=dict(zip(labels,a.get('stats',[])))
                if a.get('didNotPlay') or not stats: continue
                try:
                    mins=str(stats.get('MIN','0')); minutes=float(mins) if ':' not in mins else int(mins.split(':')[0])+int(mins.split(':')[1])/60
                    r=dict(player_id=a['athlete']['id'],player=a['athlete']['displayName'],position=a['athlete'].get('position',{}).get('abbreviation','?'),team_id=tid,team=teams[tid],date=date,game_id=gid,starter=int(a.get('starter',False)),full_points=float(stats['PTS']),full_rebounds=float(stats['REB']),full_minutes=minutes,points=0,rebounds=0,assists=0,q1_minutes=0,derived_points=0,derived_rebounds=0)
                except (ValueError,KeyError): continue
                rows[r['player_id']]=r
    floor={pid:0.0 for pid,r in rows.items() if r['starter']}; pace=defaultdict(float)
    for p in obj.get('plays',[]):
        q=p.get('period',{}).get('number',0); typ=p.get('type',{}).get('text',''); ids=[str(x.get('athlete',{}).get('id')) for x in p.get('participants',[])]; pid=ids[0] if ids else None; r=rows.get(pid); tid=str(p.get('team',{}).get('id')); text=p.get('text','').lower()
        pts=int(p.get('scoreValue',0) or 0) if p.get('scoringPlay') else 0
        reb=typ in ('Defensive Rebound','Offensive Rebound') and 'team rebound' not in text and 'deadball' not in text
        if r:
            r['derived_points']+=pts; r['derived_rebounds']+=int(reb)
            if q==1: r['points']+=pts; r['rebounds']+=int(reb)
        if q!=1: continue
        if pts and 'assists)' in text and len(ids)>1 and ids[1] in rows: rows[ids[1]]['assists']+=1
        if p.get('shootingPlay'): pace[tid]+=0.44 if 'free throw' in typ.lower() else 1
        if 'turnover' in typ.lower(): pace[tid]+=1
        if typ=='Substitution' and len(ids)>=2:
            clock=p.get('clock',{}).get('displayValue','12:00').split(':'); elapsed=12-((float(clock[0])+float(clock[1])/60) if len(clock)==2 else float(clock[0])/60)
            entering,leaving=ids[:2]
            if leaving in floor:
                if leaving in rows: rows[leaving]['q1_minutes']+=max(0,elapsed-floor[leaving])
                del floor[leaving]
            floor[entering]=elapsed
    for pid,start in floor.items():
        if pid in rows: rows[pid]['q1_minutes']+=12-start
    competitors={str(c['id']):c for c in comp.get('competitors',[])}
    for r in rows.values():
        others=[t for t in teams if t!=r['team_id']]; opp=others[0] if others else ''
        r.update(opponent=teams.get(opp,''),home=int(competitors.get(r['team_id'],{}).get('homeAway')=='home'),team_pace=pace[r['team_id']],opp_pace=pace[opp])
    return list(rows.values())

def build():
    paths={p.stem:p for p in (ROOT/'data/nba_factors/summary_slim').glob('*.json')}
    paths.update({p.stem:p for p in (ROOT/'data/raw/nba_v2/summary').glob('*.json')})
    paths.update({p.stem:p for p in (OUT/'summary').glob('*.json')})
    rows=[]; errors=[]
    for p in paths.values():
        try: rows.extend(extract(json.loads(p.read_text())))
        except Exception as ex: errors.append([str(p),str(ex)])
    df=pd.DataFrame(rows).drop_duplicates(['game_id','player_id']).sort_values(['date','game_id','player_id']).reset_index(drop=True)
    validation={'games':int(df.game_id.nunique()),'player_games':len(df),'start':df.date.min(),'end':df.date.max(),'errors':errors}
    for stat in ('points','rebounds'):
        bad=df['derived_'+stat]!=df['full_'+stat]; validation[stat+'_mismatch_rate']=float(bad.mean()); validation[stat+'_mismatches']=int(bad.sum())
    # Never silently use incomplete PBP for training, even when full-game totals happen to be zero.
    good=df.groupby('game_id').apply(lambda x: bool((x.derived_points==x.full_points).all()) and x.derived_points.sum()>0,include_groups=False)
    df['valid_game']=df.game_id.map(good)
    OUT.mkdir(parents=True,exist_ok=True); df.to_pickle(OUT/'player_q1.pkl'); (OUT/'validation.json').write_text(json.dumps(validation,indent=2)); print(json.dumps({**validation,'errors':len(errors)}))
    return df
if __name__=='__main__': build()
