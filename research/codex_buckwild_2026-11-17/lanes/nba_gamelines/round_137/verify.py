#!/usr/bin/env python3
"""Independent saved-data arithmetic; never contacts a venue or opens results."""
import datetime as dt, hashlib, json, math
from pathlib import Path
P=Path(__file__).resolve().parent
raw=(P/'cohort.json').read_bytes(); d=json.loads(raw)
assert d['protocol_sha256']==hashlib.sha256((P/'PREREG.md').read_bytes()).hexdigest()
assert d['code_sha256']==hashlib.sha256((P/'capture.py').read_bytes()).hexdigest()
assert not d['error'] and d['counts']['selected_games']==len(d['selected'])
assert len({r['game_id'] for r in d['selected']})==len(d['selected'])
cutoff=dt.datetime.fromisoformat(d['cutoff']); summaries={}
for r in d['selected']:
    assert (dt.datetime.fromisoformat(r['start'])-cutoff).total_seconds()>=95*60
    b=r['reference']['bid'];a=r['reference']['ask'];m=(b+a)/2
    for name,z in r['scenarios'].items():
        s,side=name.split('_'); sign=int(s)
        odds=(m/(1-m))*math.exp(sign*.1*r['x']); prob=odds/(1+odds)
        if side=='NO': prob=1-prob; price=1-b
        else:price=a
        fee=.07*price*(1-price); expected=prob-price-fee
        assert abs(z['probability']-prob)<1e-12 and abs(z['ask']-price)<1e-12
        assert abs(z['hypothetical_profit']-expected)<1e-12 and z['screen']==(expected>0)
        if price+.01<1:assert abs(z['stress_profit']-(prob-(price+.01)-.07*(price+.01)*(1-price-.01)))<1e-12
        summaries.setdefault(name,[]).append(z)
res={}
for name,rows in sorted(summaries.items()):
    scr=[r for r in rows if r['screen']]
    res[name]={'n':len(rows),'mean_probability':sum(r['probability'] for r in rows)/len(rows),'mean_ask':sum(r['ask'] for r in rows)/len(rows),'screens':len(scr),'mean_screen_profit':sum(r['hypothetical_profit'] for r in scr)/len(scr) if scr else None,'mean_screen_stress_profit':sum(r['stress_profit'] for r in scr)/len(scr) if scr else None}
out={'cohort_sha256':hashlib.sha256(raw).hexdigest(),'checks':'pass','scenario_summary':res,'limits':'Checks saved-row arithmetic and custody hashes, not source identity, prior-day scheduled-game accuracy, fee/size semantics or actual execution.'}
with (P/'verification.json').open('x') as f:json.dump(out,f,indent=2,sort_keys=True,allow_nan=False);f.write('\n')
print(json.dumps(out,indent=2))
