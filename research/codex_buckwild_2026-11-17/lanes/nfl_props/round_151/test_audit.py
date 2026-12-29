#!/usr/bin/env python3
import gzip, json, subprocess, sys
from pathlib import Path
from receipt_gap_audit import audit_data
p=Path(__file__).resolve().parent
find=[]
for name in ('missing_from_final','both_present_final','newest_outside_band'):
    receipts=[]
    for f in sorted((p/'synthetic_only'/name).glob('*.json.gz')):
        with gzip.open(f,'rt',encoding='utf8') as handle: receipts.append(json.load(handle))
    r=audit_data(receipts); find.append([name,r['status'],r['ticker_disappearances']])
assert find == [['missing_from_final','REVIEW_REQUIRED',1],['both_present_final','NO_DISAPPEARANCE_DETECTED',0],['newest_outside_band','NO_DISAPPEARANCE_DETECTED',0]]
x=subprocess.run([sys.executable,'-B',str(p/'receipt_gap_audit.py'),'/no/such/synthetic/path'],capture_output=True,text=True)
assert x.returncode != 0 and 'SEALED' in x.stderr and 'no receipt directory accessed' in x.stderr
out={'synthetic_cases':find,'pre_release_cli_refusal':True}
dest=p/'audit_test_results.json'
if dest.exists(): assert json.loads(dest.read_text()) == out
else:
    with dest.open('x',encoding='utf8') as f: json.dump(out,f,indent=2); f.write('\n')
print(json.dumps(out,indent=2))
