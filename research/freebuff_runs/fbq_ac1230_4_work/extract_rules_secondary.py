#!/usr/bin/env python3
"""Extract canonical Kalshi rules_primary/rules_secondary text per series from cached metadata."""
import glob
import json
import os
import re
from pathlib import Path

ROOT = Path('/workspace/master-betting')
OUT = ROOT / 'research/freebuff_runs/fbq_ac1230_4_work'
cands = []
for pat in ['research/live_snipe/**/*.json', 'research/grok_work/**/*.json',
            'research/catchup_recovery_2026_11_03/**/*.json',
            'research/results_grading/leg_grades_market_cache/*.json',
            'research/codex_nov4_mega/*.json', 'research/codex_nov5_spec_alts/*.json']:
    cands.extend(glob.glob(str(ROOT / pat), recursive=True))
cands = [c for c in cands if os.path.getsize(c) < 25_000_000]

rules = {}


def harvest(obj):
    if isinstance(obj, dict):
        rs = obj.get('rules_secondary')
        rp = obj.get('rules_primary')
        if isinstance(rs, str) and len(rs) > 40:
            tk = str(obj.get('ticker') or '')
            ser = str(obj.get('series') or '')
            if not ser:
                m = re.match(r'^(KX[A-Z0-9]+)', tk)
                ser = m.group(1) if m else ''
            if ser.startswith('KX') and rs.startswith('Note:'):
                # strip disclaimer tail
                body = rs.split('Kalshi is not affiliated')[0].strip()
                d = rules.setdefault(ser, {})
                d[body] = d.get(body, 0) + 1
        for v in obj.values():
            if isinstance(v, (dict, list)):
                harvest(v)
    elif isinstance(obj, list):
        for v in obj:
            if isinstance(v, (dict, list)):
                harvest(v)


n_files = 0
for f in sorted(set(cands)):
    try:
        raw = open(f, 'rb').read()
        if b'rules_secondary' not in raw:
            continue
        n_files += 1
        text = raw.decode('utf-8', errors='ignore')
        try:
            harvest(json.loads(text))
        except Exception:
            for line in text.splitlines():
                line = line.strip()
                if not line.startswith('{'):
                    continue
                try:
                    harvest(json.loads(line))
                except Exception:
                    continue
    except Exception:
        continue

summary = {s: [{'count': c, 'text': t} for t, c in sorted(v.items(), key=lambda x: -x[1])[:5]]
           for s, v in rules.items()}
with open(OUT / 'series_rules_secondary.json', 'w') as fh:
    json.dump({'n_files_scanned': n_files, 'series': summary}, fh, indent=2)
print('files', n_files, 'series', len(rules))
for s in sorted(rules):
    v = rules[s]
    tot = sum(v.values())
    top = max(v.items(), key=lambda x: x[1])
    print('===', s, 'variants', len(v), 'n', tot)
    for t, c in sorted(v.items(), key=lambda x: -x[1])[:2]:
        print('  ', c, '|', re.sub(r'\s+', ' ', t)[:500])
