"""Explicit opt-in future-only paper capture; idempotent local-cache grading.

Capture: python3 research/edge_lab/r5_paper.py capture receipts.json --paper
Grade after each daily box refresh: python3 research/edge_lab/r5_paper.py grade
Input: list of player receipts, each with event_id,gid,pid,player,commence_time,
identity_source,regular_source,quotes (raw prop_lines dictionaries). Source fields
must identify saved pregame source receipts; no outcome-inferred identities.
No scheduler/live hooks, network, or changes outside this research directory.
"""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import numpy as np
from scipy.special import expit, logit

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import r5_run as r5
PAPER=HERE/'r5_paper'
COMMIT='dae5989'

def now():
    return datetime.now(timezone.utc)

def write(path, data):
    tmp=path.with_suffix(path.suffix+'.tmp')
    tmp.write_text(json.dumps(data,indent=2,allow_nan=False)+'\n')
    os.replace(tmp,path)

def read(path, default):
    return json.loads(path.read_text()) if path.exists() else default

def frozen():
    path=PAPER/'frozen_model.json'
    expected=subprocess.check_output(['git','show',f'{COMMIT}:research/edge_lab/r5_paper/frozen_model.json'],cwd=r5.ROOT)
    protocol=subprocess.check_output(['git','show',f'{COMMIT}:research/edge_lab/r5_paper/PREREG.md'],cwd=r5.ROOT)
    if (PAPER/'PREREG.md').read_bytes()!=protocol:
        raise ValueError('Frozen protocol integrity fault; stop capture/grading')
    if path.read_bytes()!=expected:
        raise ValueError('Frozen model integrity fault; stop capture/grading')
    return json.loads(expected)

def predict(fit, features, p0):
    z=np.clip((np.array(features)-fit['means'])/fit['scales'],-5,5)
    return float(np.clip(expit(logit(p0)+fit['coefficients'][0]+z@np.array(fit['coefficients'][1:])),1e-6,1-1e-6))

def modal(quotes, market, at, start):
    latest={}
    for q in quotes:
        if q['market']!=market or not r5.valid(q): continue
        stamp=r5.ev.utc(q['snapshot_ts'])
        if stamp>at or (start-stamp).total_seconds()<300: continue
        if q['book'] not in latest or q['snapshot_ts']>latest[q['book']]['snapshot_ts']:
            latest[q['book']]=q
    groups={}
    for q in latest.values(): groups.setdefault(q['line'],[]).append(q)
    if not groups: return None
    return min(groups.values(),key=lambda qs:(-len(qs),abs(np.mean([r5.ev.devig(q['over_price'],q['under_price']) for q in qs])-.5),qs[0]['line']))

def entry(receipt, model, at):
    start=r5.ev.utc(receipt['commence_time'])
    gid=str(receipt['gid']); pid=str(receipt['pid'])
    if (start<=at or start<=r5.ev.utc(model['frozen_at']) or str(start.date())<model['earliest_game_date']):
        raise ValueError('Future-only cutoff violated')
    # Official regular NHL game id, and explicit saved pregame identity/status provenance.
    if len(gid)!=10 or gid[4:6]!='02' or not pid.isdigit():
        raise ValueError('Missing certified regular-game/player identity')
    for key in ('identity_source','regular_source'):
        src=Path(receipt[key]).resolve()
        if not src.is_relative_to(r5.ROOT/'data/raw') or not src.is_file():
            raise ValueError('Source receipt must be an existing data/raw file')
    schedule=json.loads(Path(receipt['regular_source']).read_text())
    games=[g for day in schedule.get('gameWeek',[]) for g in day.get('games',[]) if str(g.get('id'))==gid]
    if len(games)!=1 or games[0].get('gameType')!=2 or r5.ev.utc(games[0]['startTimeUTC'])!=start:
        raise ValueError('Official pregame schedule does not certify game/start')
    game=games[0]
    roster_path=Path(receipt['identity_source'])
    roster=json.loads(roster_path.read_text())
    players=[p for group in ('forwards','defense') for p in roster.get(group,[]) if str(p.get('id'))==pid]
    if len(players)!=1 or r5.ev.norm(players[0]['firstName']['default']+' '+players[0]['lastName']['default'])!=r5.ev.norm(receipt['player']):
        raise ValueError('Roster does not certify player identity')
    if roster_path.name.split('_')[0] not in {game[k]['abbrev'] for k in ('homeTeam','awayTeam')}:
        raise ValueError('Roster team is absent from game')
    qs=receipt['quotes']
    for side in ('home','away'):
        team=game[side+'Team']
        official=r5.ev.norm(team['placeName']['default']+' '+team['commonName']['default'])
        if any(r5.ev.norm(q[side+'_team'])!=official for q in qs):
            raise ValueError('Odds event does not match official teams')
    for q in qs:
        if (q['event_id']!=receipt['event_id'] or r5.ev.norm(q['player'])!=r5.ev.norm(receipt['player'])
            or r5.ev.utc(q['commence_time'])!=start or q['sport']!='icehockey_nhl'):
            raise ValueError('Quote identity mismatch')
    tq=modal(qs,'player_points',at,start); aq=modal(qs,'player_shots_on_goal',at,start)
    if not tq or not aq or not r5.half(tq[0]['line']): return None
    by={q['book']:q for q in aq}
    tq=[q for q in tq if q['book'] in by and q['snapshot_ts']==by[q['book']]['snapshot_ts']]
    if len(tq)<2: return None
    aq=[by[q['book']] for q in tq]
    if (at-max(r5.ev.utc(q['snapshot_ts']) for q in tq)).total_seconds()>300: return None
    p0=float(np.median([r5.ev.devig(q['over_price'],q['under_price']) for q in tq]))
    ap=float(np.median([r5.ev.devig(q['over_price'],q['under_price']) for q in aq]))
    line=tq[0]['line']; aux=aq[0]['line']
    features=[math.log(line+.5),math.log((aux+.5)/(line+.5)),float(logit(ap))]
    cand=predict(model['candidatefit'],features,p0); base=predict(model['basefit'],features[:1],p0)
    od,ob,ot=r5.observed_median(tq,'over'); ud,ub,ut=r5.observed_median(tq,'under')
    oe=cand*od-1; ue=(1-cand)*ud-1
    side='over' if oe>=ue else 'under'
    selected=side=='under' and max(oe,ue)>=.03 and abs(cand-p0)>=.03
    sources={key:dict(path=receipt[key],sha256=r5.digest(Path(receipt[key]))) for key in ('identity_source','regular_source')}
    # Keep the full source bytes before external caches can be replaced.
    sources={key:dict(value,contents=Path(value['path']).read_text()) for key,value in sources.items()}
    return dict(key=receipt['event_id']+':'+pid,event_id=receipt['event_id'],gid=gid,pid=pid,
                player=receipt['player'],commence_time=receipt['commence_time'],captured_at=at.isoformat(),
                date=str(start.date()),line=line,aux_line=aux,p0=p0,base=base,candidate=cand,
                selected=selected,selected_side='under' if selected else None,
                over_decimal=od,over_book=ob,over_snapshot=ot,under_decimal=ud,under_book=ub,under_snapshot=ut,
                quotes=tq,aux_quotes=aq,identity_receipts=sources,
                receipt_sha256=hashlib.sha256(json.dumps(receipt,sort_keys=True).encode()).hexdigest())

def capture(path, enabled=False):
    if not enabled: return dict(status='DISABLED',added=0)
    model=frozen()
    if (PAPER/'review.json').exists(): return dict(status='PAUSED_AFTER_REVIEW',added=0)
    ledger=read(PAPER/'ledger.json',[]); keys={r['key'] for r in ledger}; at=now(); added=[]
    receipts=json.loads(path.read_text())
    # Validate entire batch before any mutation.
    for receipt in receipts:
        r=entry(receipt,model,at)
        if r and r['key'] not in keys:
            keys.add(r['key']); added.append(r)
    if added: write(PAPER/'ledger.json',ledger+added)
    return dict(status='PAPER_ONLY',added=len(added),selected=sum(r['selected'] for r in added))

def grade(folder=None, ledger=None, verify=None):
    folder = PAPER if folder is None else folder
    (frozen if verify is None else verify)()
    ledger=read(folder/'ledger.json',[]) if ledger is None else ledger
    grades=read(folder/'grades.json',{})
    if not ledger: return dict(status='WAITING_FUTURE_CAPTURES',settled=0,new_grades=0)
    outcomes={(r['gid'],r['pid']):r for r in r5.safe_outcomes(r5.ROOT/'data','nhl')}
    new=0
    for r in ledger:
        if r['key'] in grades: continue
        o=outcomes.get((r['gid'],r['pid']))
        if not o: continue # absent/DNP/error never graded as zero
        assert r5.ev.utc(r['captured_at'])<r5.ev.utc(r['commence_time'])<=now()
        y=int(o['points']>r['line'])
        grades[r['key']]=dict(y=y,actual=o['points'],graded_at=now().isoformat(),
                             profit=((r['under_decimal']-1) if y==0 else -1) if r['selected'] else None)
        new+=1
    if new: write(folder/'grades.json',grades)
    settled=[r for r in ledger if r['selected'] and r['key'] in grades]
    games=len({r['event_id'] for r in settled})
    summary=dict(status='PAPER_MONITORING',settled=len(settled),games=games,new_grades=new,
                 pending=sum(r['key'] not in grades for r in ledger),last_graded_dates=sorted({r['date'] for r in ledger if r['key'] in grades}))
    # One analysis at a preregistered stopping point, never sequential significance fishing.
    if len(settled)>=200 and games>=100 and not (folder/'review.json').exists():
        allrows=[r for r in ledger if r['key'] in grades]
        yy=np.array([grades[r['key']]['y'] for r in allrows]); pp=np.array([r['candidate'] for r in allrows]); bb=np.array([r['base'] for r in allrows])
        roi=r5.infer([grades[r['key']]['profit'] for r in settled],[r['event_id'] for r in settled],20261030)
        ll=r5.infer(r5.loss(yy,bb)-r5.loss(yy,pp),[r['event_id'] for r in allrows],20261031)
        br=r5.infer((yy-bb)**2-(yy-pp)**2,[r['event_id'] for r in allrows],20261032)
        write(folder/'review.json',dict(roi=roi,ll_gain_calibration=ll,brier_gain_calibration=br,
              paper_go=all(e['ci'][0] is not None and e['ci'][0]>0 for e in (roi,ll,br)),
              live_promotion=False,reviewed_at=now().isoformat()))
    if (folder/'review.json').exists(): summary['status']='PAUSED_AFTER_REVIEW'
    write(folder/'grade_status.json',summary)
    return summary

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=['capture','grade']); p.add_argument('receipts',nargs='?',type=Path); p.add_argument('--paper',action='store_true')
    p.add_argument('--family', choices=['r5', 'r7'], default='r5')
    a=p.parse_args()
    if a.family == 'r7':
        if a.action != 'grade': p.error('R7 capture uses forward_capture.py')
        import forward_capture as forward
        forward.PAPER.mkdir(exist_ok=True)
        with (forward.PAPER/'ledger.lock').open('a') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX)
            result=grade(folder=forward.PAPER, ledger=forward.read_ledger(forward.PAPER/'ledger.jsonl'), verify=forward.frozen)
        print(json.dumps(result,indent=2))
        return
    with (PAPER/'ledger.lock').open('w') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        if a.action=='capture' and a.paper and a.receipts is None: p.error('capture --paper requires receipts JSON')
        result=capture(a.receipts,a.paper) if a.action=='capture' else grade()
    print(json.dumps(result,indent=2))

if __name__=='__main__': main()
