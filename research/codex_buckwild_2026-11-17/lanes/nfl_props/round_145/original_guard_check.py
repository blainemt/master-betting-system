#!/usr/bin/env python3
"""Prove the archived schedule helper ignores timeValid using synthetic events."""
import datetime as dt
import hashlib
import importlib.util
import json
from pathlib import Path

HERE=Path(__file__).resolve().parent
source=HERE.parents[2]/'round_37/watch.py'
spec=importlib.util.spec_from_file_location('r37_watch',source)
w=importlib.util.module_from_spec(spec)
spec.loader.exec_module(w)
w.ALIASES['nfl']={'CAR':['CAR'],'PIT':['PIT']}
received=dt.datetime.fromisoformat('2026-12-01T12:30:00+00:00')
def game(flag, absent=False):
    comp={'status':{'type':{'state':'pre'}}, 'competitors':[
        {'homeAway':'away','team':{'abbreviation':'CAR'}},
        {'homeAway':'home','team':{'abbreviation':'PIT'}}]}
    if not absent:comp['timeValid']=flag
    return {'events':[{'id':'123','date':'2026-12-01T15:00:00+00:00','competitions':[comp]}]}
checks=[]
for label, flag, absent in [('false',False,False),('missing',None,True),('string false','false',False),('true',True,False)]:
    accepted,rejected=w.eligible_games(game(flag,absent),'nfl',received)
    assert len(accepted)==1 and not rejected, (label,accepted,rejected)
    checks.append({'synthetic_flag':label,'accepted_count':len(accepted),'rejected_count':len(rejected)})
out={'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'checks':checks,
     'interpretation':'The schedule helper accepts these synthetic invalid/missing timeValid cases; this does not show an actual invalid game was enrolled.'}
with (HERE/'original_guard_check.json').open('x') as f:json.dump(out,f,indent=2,sort_keys=True);f.write('\n')
print(json.dumps(out))
