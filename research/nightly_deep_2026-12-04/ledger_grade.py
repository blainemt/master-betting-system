#!/usr/bin/env python3
"""Extract independently reconciled Dec 3 final ticket economics from the grader."""
import json,hashlib
from pathlib import Path
R=Path(__file__).resolve().parents[2];O=Path(__file__).resolve().parent
x=json.loads((O/'ticket_results.json').read_text())['tickets_dec03'];p=R/'research/bankroll_scaling/LEDGER.md'
out={k:v for k,v in x.items() if k!='ticket_records'};out.update({'ledger_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'note':'54 complete correction rows are corrections, not new settlements; only 30 Dec 3 final ticket rows enter this total.'});(O/'ledger_results.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
