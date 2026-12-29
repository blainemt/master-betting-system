#!/usr/bin/env python3
"""Independent Decimal reconstruction of fixed source arithmetic; no network."""
import collections, datetime, decimal, hashlib, json, subprocess
from pathlib import Path
D=decimal.Decimal
R=Path('/workspace/master-betting'); H=Path(__file__).resolve().parent
source=H.parent.parent/'nba_microstructure/round_53/results.json'
data=json.loads(source.read_text()); out=json.loads((H/'results.json').read_text())
assert len(data['games'])==42 and out['source_sha256']==hashlib.sha256(source.read_bytes()).hexdigest()
for f in ('PREREG.md','COACH_PROMPTS.md'):
    p=H/f
    assert p.read_bytes()==subprocess.check_output(['git','show','608a0ef76:'+str(p.relative_to(R))],cwd=R)
counts=collections.Counter(g.get('event') for g in data['games']); groups=collections.defaultdict(list); excluded=0; checks=4
for g in data['games']:
    day=datetime.date.fromisoformat(g['date'])
    if not datetime.date(2025,10,1)<=day<=datetime.date(2026,6,30) or 'exclusion' in g:
        excluded+=1; continue
    assert counts[g['event']]==1 and g['ticker'].startswith('KXNBAGAME-') and g['result'] in ('yes','no')
    e,l=g['early'],g['late']
    for side in ('YES','NO'):
        eb=e[0] if side=='YES' else 100-e[1]; lb=l[0] if side=='YES' else 100-l[1]
        ask=e[1] if side=='YES' else 100-e[0]; direction='up' if lb>eb else 'down' if lb<eb else 'zero'
        p=D(str(lb))/100; a=D(str(ask))/100; y=D(int((g['result']=='yes')==(side=='YES')))
        f=lambda v:D('.07')*v*(1-v)
        ps=max(D(0),p-D('.01')); a2=min(D(1),a+D('.01'))
        groups[side+'_'+direction].append((p,y,p-f(p)-y,ps-f(ps)-y,a+f(a),a2+f(a2),p-f(p),g['date']))
        checks+=1
assert excluded==1 and out['n_eligible_games']==41 and sum(len(x) for x in groups.values())==82
for key,records in groups.items():
    c=out['cells'][key]; n=len(records); assert c['n_games']==n and c['n_dates']==len({x[7] for x in records})
    assert c['wins']==sum(x[1] for x in records)
    for field,idx in [('mean_bid',0),('hit_rate',1),('mean_sale_minus_hold',2),('exit_stress_difference',3)]:
        assert abs(c[field]-float(sum(x[idx] for x in records)/n))<1e-12; checks+=1
    cost=sum(x[4] for x in records); sc=sum(x[5] for x in records); sale=sum(x[6] for x in records); hold=sum(x[1] for x in records)
    for field,value in [('sale_roi',(sale-cost)/cost),('hold_roi',(hold-cost)/cost),('entry_stress_sale_roi',(sale-sc)/sc),('entry_stress_hold_roi',(hold-sc)/sc)]:
        assert abs(c[field]-float(value))<1e-12; checks+=1
    checks+=3
assert out['inferential_tests_run']==0 and out['planned_test_slots']==6
report={'checks_passed':checks+4,'status':'PASS','limitations':'Independent decimal arithmetic from the same saved source; does not authenticate source, clocks, book depth, finality, fills, settlement or bootstrap intervals.'}
(H/'verification.json').write_text(json.dumps(report,indent=2)+'\n'); print(json.dumps(report))
