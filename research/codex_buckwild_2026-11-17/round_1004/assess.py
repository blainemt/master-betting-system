#!/usr/bin/env python3
"""Outcome-free R281 rule provenance assessment; reads only published audit and PDF."""
import hashlib, json, re, subprocess
from pathlib import Path
root = Path('research/codex_buckwild_2026-11-17')
pdf = root/'round_852/NBAPLAYERSTAT.pdf'
audit = json.loads((root/'round_340/terms_audit.json').read_text())['cohorts']['281']
receipts = json.loads((root/'round_340/series_receipts.json').read_text())
series = {r['series']: r for r in receipts if r['series'] in {'KXNBAPRA','KXNBAREB','KXNBAAST'}}
assert set(series) == {'KXNBAPRA','KXNBAREB','KXNBAAST'}
assert audit['selected'] == 30 and audit['outcome_queries'] == 0
assert audit['counts']['settlement_timer_seconds_differ'] == 30
assert len({r['contract_terms_url'] for r in series.values()}) == 1
info = subprocess.check_output(['pdfinfo',str(pdf)],text=True)
creation = re.search(r'^CreationDate:\s*(.*)$',info,re.M).group(1)
first = subprocess.check_output(['git','log','--reverse','--format=%h %cI %s','--',str(pdf)],text=True).splitlines()[0]
out = {'study':'R281', 'status':'WAITING', 'selected_triples':audit['selected'], 'games':audit['games'],
 'pairs_with_different_expected_expiration_metadata':audit['counts']['expected_expiration_time_differ'],
 'triples_with_different_settlement_timer':audit['counts']['settlement_timer_seconds_differ'],
 'series_receipt_times_utc':{k:v['received_utc'] for k,v in series.items()},
 'series_contract_terms_url':next(iter(series.values()))['contract_terms_url'],
 'pdf_sha256':hashlib.sha256(pdf.read_bytes()).hexdigest(), 'pdf_creation_metadata_local':creation,
 'first_git_history_found':first, 'pdf_creation_is_independent_custody':False,
 'historical_version_authenticated':False,'actual_expiration_semantics_authenticated':False,
 'independent_player_identity_authenticated':False,'outcome_queries':0,
 'note':'Expected expiry is a forecast, timer difference is not proof of conflicting settlement; post-capture series linkage and PDF creation metadata do not establish contemporaneous applicable bytes.'}
Path(root/'round_1004/assessment.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n')
print(json.dumps(out,sort_keys=True))
