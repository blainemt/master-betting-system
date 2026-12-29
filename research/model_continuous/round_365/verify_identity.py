#!/usr/bin/env python3
"""Reconcile the saved test decisions and protected source fingerprints."""
import collections
import hashlib
import json
from pathlib import Path

here=Path(__file__).resolve().parent
result=json.loads((here/'identity_results.json').read_text())
source=here.parent/'round_353/identity_results.json'
assert result['source_sha256']==hashlib.sha256(source.read_bytes()).hexdigest()
assert result['guard_sha256']==hashlib.sha256((here/'identity_guard.py').read_bytes()).hexdigest()
rows=result['records']
assert len(rows)==63 and len({(r['game_id'],r['variant']) for r in rows})==63
expected={'original':5,'opponent':5,'home_in_matchup':5,'selection':5,'rule_date':5,
          'resolution':5,'extra_condition':5,'extra_opponent':5,'market_ticker':5,
          'frozen_ticker':5,'tip_date':5,'naive_tip':5,'synthetic_original':1,
          'synthetic_reversed_order':1,'synthetic_ambiguous_team':1}
assert collections.Counter(r['variant'] for r in rows)==expected
accept={'original','synthetic_original','synthetic_reversed_order'}
assert all((r['reason'] is None)==(r['variant'] in accept) for r in rows)
assert sum(r['reason'] is None for r in rows)==7
assert sum(r['reason'] is not None for r in rows)==56
print('Verified 63 recorded decisions: 7 expected accepts and 56 expected rejections; fingerprints match.')
