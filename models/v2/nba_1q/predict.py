"""Explicit research opt-in: NBA_1Q_MODEL=1 python3 -m models.v2.nba_1q.predict --date DATE."""
import argparse,json,os,pickle,unicodedata,re
from datetime import datetime
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd
from .data import OUT
from .features import make_features,FEATURES
from .train import raw_prob

def norm(name):
    name=unicodedata.normalize('NFKD',name).encode('ascii','ignore').decode().lower()
    return ' '.join(re.sub(r'\b(jr|sr|ii|iii|iv)\b','',re.sub(r'[^a-z0-9 ]','',name)).split())
def probabilities(date,lines):
    history=pd.read_pickle(OUT/'player_q1.pkl'); history=history[(history.date<date)&history.valid_game].copy()
    latest=history.sort_values('date').groupby('player_id').tail(1); lookup={norm(r['player']):r for r in latest.to_dict('records')}; targets=[]; keys={}
    for line in lines:
        key=(line.get('fixture_id','adhoc'),norm(line['player']))
        if key in keys or key[1] not in lookup: continue
        r=dict(lookup[key[1]]); r.update(date=date,game_id='forecast:'+str(key[0]));
        game=line.get('game',''); parts=game.split(' @ ')
        if len(parts)==2:
            # Prefer explicit current fixture team membership over historical roster.
            board=OUT/('scoreboard_'+date+'.json')
            if board.exists():
                sb=json.loads(board.read_text())
                def team_key(v): return norm(v).replace('los angeles','la')
                for event in sb.get('events',[]):
                    competitors=event.get('competitions',[{}])[0].get('competitors',[])
                    away=next((c for c in competitors if c.get('homeAway')=='away'),None); home=next((c for c in competitors if c.get('homeAway')=='home'),None)
                    if not away or not home: continue
                    if team_key(parts[0])!=team_key(away['team']['displayName']) or team_key(parts[1])!=team_key(home['team']['displayName']): continue
                    for own,opp,is_home in [(away,home,0),(home,away,1)]:
                        if r['team_id']==str(own['team']['id']): r.update(team=own['team']['abbreviation'],opponent=opp['team']['abbreviation'],home=is_home)
        # Dabble matchup names may use full team names; retain most recent team/opponent
        # as a documented fallback rather than infer a current roster from a final boxscore.
        keys[key]=r['player_id']; targets.append(r)
    if not targets: return [dict(r,status='unmatched_player') for r in lines]
    features=make_features(pd.concat([history,pd.DataFrame(targets)],ignore_index=True)); features=features[features.date==date]
    with (OUT/'artifacts/model.pkl').open('rb') as f: artifacts=pickle.load(f)
    output=[]
    for r in lines:
        key=(r.get('fixture_id','adhoc'),norm(r['player'])); stat=r['stat']; match=features[features.player_id==keys.get(key)]
        if stat not in artifacts or match.empty: output.append(dict(r,status='unmatched_or_unsupported')); continue
        a=artifacts[stat]; x=match[FEATURES].iloc[:1]; raw=float(raw_prob(a['artifact'],x,np.array([r['line']]),np.array([0]))[0]); over=float(a['calibrator'].predict([raw])[0]); side=r.get('side','over')
        output.append(dict(r,more_probability=over,less_probability=1-over,probability=over if side in ('over','More') else 1-over,raw_more_probability=raw,status='research',features_asof=match.feature_max_date.iloc[0],context='latest-known team/opponent; unverified current roster'))
    return output

def event_date_pt(row):
    """Event slate date, independently of the capture-file partition date."""
    try:
        start = datetime.fromisoformat(str(row['start_utc']).replace('Z', '+00:00'))
        if start.tzinfo is None:
            return None
        return start.astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat()
    except (KeyError, TypeError, ValueError):
        return None

def predict_1q(date):
    if os.environ.get('NBA_1Q_MODEL')!='1': raise RuntimeError('Research model disabled; explicitly set NBA_1Q_MODEL=1')
    from scripts.dabble_1q_capture import last_pregame
    path=OUT/'lines'/(date+'.jsonl')
    captured=[json.loads(s) for s in path.read_text().splitlines()]
    matched=[r for r in captured if event_date_pt(r)==date]
    rows=last_pregame(matched)
    out=dict(date=date,decision='RESEARCH',capture_rows=len(captured),event_date_rows=len(matched),rejected_event_date_rows=len(captured)-len(matched),rows=probabilities(date,rows)); dest=OUT/'predictions'; dest.mkdir(exist_ok=True); (dest/(date+'.json')).write_text(json.dumps(out,indent=2)); return out
if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--date',required=True); a=p.parse_args(); print(json.dumps({'date':a.date,'rows':len(predict_1q(a.date)['rows'])}))
