#!/usr/bin/env python3
"""Extract unique Kalshi rules_primary text per series from cached market metadata."""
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
            'research/codex_nov4_mega/*.json', 'research/codex_nov5_spec_alts/*.json',
            'research/nba_specialist/*.md', 'research/nhl/*.md']:
    cands.extend(glob.glob(str(ROOT / pat), recursive=True))
cands = [c for c in cands if os.path.getsize(c) < 25_000_000]
rules = {}   # series -> dict(text -> count)
examples = {}


def harvest(obj):
    if isinstance(obj, dict):
        rp = obj.get('rules_primary')
        if isinstance(rp, str) and len(rp) > 20:
            tk = str(obj.get('ticker') or '')
            ser = str(obj.get('series') or '')
            if not ser:
                m = re.match(r'^(KX[A-Z0-9]+)', tk)
                ser = m.group(1) if m else ''
            if ser.startswith('KX') and 'rules_primary' not in ser:
                d = rules.setdefault(ser, {})
                key = re.sub(r'\s+', ' ', rp).strip()
                d[key] = d.get(key, 0) + 1
                examples.setdefault(ser, tk)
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
        with open(f, 'r', errors='ignore') as fh:
            head = fh.read(4000)
        if 'rules_primary' not in head and os.path.getsize(f) > 100_000:
            continue
        with open(f, 'rb') as fh:
            raw = fh.read()
        if b'rules_primary' not in raw:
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

summary = {s: [{'count': c, 'text': t} for t, c in sorted(v.items(), key=lambda x: -x[1])[:6]]
           for s, v in rules.items()}
with open(OUT / 'series_rules.json', 'w') as fh:
    json.dump({'n_files_scanned': n_files, 'series': summary, 'examples': examples}, fh, indent=2)
print('files', n_files, 'series', len(rules))
for s in sorted(rules):
    top = max(rules[s].items(), key=lambda x: x[1])
    print(s, rules[s].__len__(), sum(rules[s].values()), '|', top[0][:180])
