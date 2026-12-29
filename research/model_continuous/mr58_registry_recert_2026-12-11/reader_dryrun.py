#!/usr/bin/env python3
"""MR-58 read-only dry run of the live registry reader (no file writes outside this folder)."""
import json, copy, sys
from datetime import datetime, timezone, timedelta
sys.path.insert(0, '/workspace/master-betting')
from research.calibration_registry import registry as R
now = datetime.now(timezone.utc)
live = R.current()
fresh = copy.deepcopy(live); fresh.update(evaluation_start=(now-timedelta(hours=1)).isoformat(), valid_until=(now+timedelta(days=7)).isoformat())
cert = copy.deepcopy(fresh); cert['operational_certificates'] = [dict(scope='ncaab|spread|no|.90-.95', certified=True)]
cap = (now-timedelta(minutes=2)).isoformat()
row = dict(p=0.96, model_version='cbb_track_travel_v1', probability_source_kind='pure_model', population='exact_kalshi_contract', period='full_game',
           settlement='kalshi_gt_integer_binary', selection_policy='kalshi_selector-selected-edge-availability-line-distance-v2',
           line_distance_band='15+', availability_policy='confirmed', sport='ncaab', market='spread', side='no', venue='kalshi',
           ticker='KXNCAAMBSPREAD-26DEC11XXXYYY-YYY20', line=19.5,
           offer_evidence=dict(receipt_id='r1', receipt_sha256='x'*64, captured_at=cap, contract_rules_sha256='y'*64, origin='kalshi_public'),
           availability_evidence=dict(status='confirmed', receipt_id='a1', captured_at=cap),
           projection_at=(now-timedelta(minutes=30)).isoformat(), start_utc=(now+timedelta(hours=3)).isoformat())
out = {}
for name, reg in (('A_live_v3', None), ('B_fresh_window', fresh), ('C_fresh_plus_certificate', cert)):
    a = R.annotate(row, 'kalshi_selector', registry=reg)
    out[name] = dict(eligible=a['real_ticket_eligible'], reasons=a['registry_reasons'])
out['enabled'] = R.enabled(); out['live_version'] = live['version']; out['live_valid_until'] = live['valid_until']; out['n_certs_live'] = len(live['operational_certificates'])
json.dump(out, open('/workspace/master-betting/research/model_continuous/mr58_registry_recert_2026-12-11/reader_dryrun.json', 'w'), indent=1)
print(json.dumps(out, indent=1))
