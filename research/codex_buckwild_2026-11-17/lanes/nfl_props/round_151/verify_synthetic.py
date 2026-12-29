#!/usr/bin/env python3
"""Independent checks on round 151's synthetic-only receipts; no real data."""
from pathlib import Path
import datetime as dt
import gzip, importlib.util, json, sys, urllib.request
HERE=Path(__file__).resolve().parent
ORIGINAL=HERE.parents[2]/'round_119'
sys.path.insert(0,str(ORIGINAL))
spec=importlib.util.spec_from_file_location('r119_verify_target',ORIGINAL/'grade.py')
grade=importlib.util.module_from_spec(spec); spec.loader.exec_module(grade)
def forbidden(*args,**kwargs): raise AssertionError('network is forbidden')
urllib.request.urlopen=forbidden
case=HERE/'synthetic_only'/'missing_from_final'
assert case.resolve().is_relative_to((HERE/'synthetic_only').resolve())
receipts=[]
for p in sorted(case.glob('*.json.gz')):
    with gzip.open(p,'rt',encoding='utf8') as f: receipts.append(json.load(f))
assert [sorted(x['ticker'] for x in r['quotes']) for r in receipts]==[['SYNTHETIC_A','SYNTHETIC_B'],['SYNTHETIC_B']]
def fake_event(event):
    assert event=='SYNTHETIC_EVENT'
    return {'SYNTHETIC_A':('settled','no'),'SYNTHETIC_B':('settled','no')}
result=grade.grade(case/'synthetic_schedule.json',case,now=grade.c.GRADE_AFTER+dt.timedelta(seconds=1),fetch=fake_event)
assert result['status']=='COMPLETE_PENDING_INDEPENDENT_AUDIT'
assert sum(x['n'] for x in result['cells'])==1
out={'synthetic_only':True,'earlier_tickers':['SYNTHETIC_A','SYNTHETIC_B'],
     'last_receipt_tickers':['SYNTHETIC_B'],'returned_status':result['status'],
     'number_of_artificial_rows_reported':sum(x['n'] for x in result['cells']),
     'interpretation':'The selected-row completeness check does not detect an omitted earlier ticker; this does not establish that any real ticker disappeared or that an old quote was executable.'}
dest=HERE/'synthetic_verification.json'
if dest.exists(): assert json.loads(dest.read_text()) == out
else:
    with dest.open('x',encoding='utf8') as f:
        json.dump(out,f,indent=2,sort_keys=True);f.write('\n')
print(json.dumps(out,indent=2,sort_keys=True))
