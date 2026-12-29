import csv, hashlib, json
from pathlib import Path
base=Path('research/model_continuous')
freeze=base/'freeze_2026-12-02/freeze.csv'; protocol=freeze.parent/'FREEZE.md'; gate=base/'round_433/gate.json'
hashfile=lambda x:hashlib.sha256(x.read_bytes()).hexdigest()
assert hashfile(freeze)=='5c09f3b86d5469a071484c9ac8755d55dc57fd17bd91132fe48589e93141e1ce'
assert hashfile(protocol)=='edbcad8fe7b51ef17004d02b677a3b13e51dd90b15bd19b8ba1086a838bda177'
g=json.loads(gate.read_text());rows=[r for r in csv.DictReader(freeze.open()) if r['status']=='INCLUDED'];priced={r['game_id'] for r in rows if r['ask']}; assert len(priced)==sum(bool(r['ask']) for r in rows)
a=set(g['prior_scored_ids']);b=set(g['prior_guard_excluded_ids']);later={r['game_id'] for r in g['status_checked']}
accepted={'401921878','401918058','401919008','401911460','401921066','401921879'}
rejected={'401924955','401925822','401928469','401906763','401917955','401906795','401920811','401917556'}
assert not (a&b or a&later or b&later);assert later==accepted|rejected and not accepted&rejected
assert a|b|later==priced
out={'freeze_sha256':hashfile(freeze),'protocol_sha256':hashfile(protocol),'gate_sha256':hashfile(gate),'included':len(rows),'priced':len(priced),'previously_scored':len(a|accepted),'previously_rejected':len(b|rejected),'remaining_priced_ids':sorted(priced-(a|b|accepted|rejected)),'prior_scored_ids':sorted(a|accepted),'prior_rejected_ids':sorted(b|rejected),'handoffs':['research/model_continuous/round_433/REPORT.md','research/codex_buckwild_2026-11-17/round_1287/REPORT.md','research/codex_buckwild_2026-11-17/round_1290/REPORT.md','research/codex_buckwild_2026-11-17/round_1293/REPORT.md','research/codex_buckwild_2026-11-17/round_1306/REPORT.md']}
Path(__file__).with_name('reconciliation.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
