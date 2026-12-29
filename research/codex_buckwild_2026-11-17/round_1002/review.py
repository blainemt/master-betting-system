#!/usr/bin/env python3
"""Mechanical prior-report film index; not a scientific replication."""
import hashlib
import re
from pathlib import Path

base = Path(__file__).resolve().parent.parent
out = Path(__file__).resolve().parent
files = sorted((p for p in base.glob('round_*/REPORT.md') if re.fullmatch(r'round_\d+', p.parent.name) and int(p.parent.name[6:]) < 1002), key=lambda p:int(p.parent.name[6:]))
h = hashlib.sha256()
lines = ['# Prior reports: mechanical coaching film', '', 'Each available direct report was read. The title and keyword flags below are automatic triage, not a substantive independent scientific critique or replication. A missing report has no evidence to critique. Flags can miss context.', '']
for p in files:
    raw=p.read_bytes(); h.update(str(p.relative_to(base.parent.parent)).encode()+b'\0'+raw+b'\0')
    s=raw.decode('utf-8',errors='replace'); low=s.lower()
    title=next((line.lstrip('# ').strip() for line in s.splitlines() if line.strip()), '(empty)')
    title=re.sub(r'\s+', ' ', title)[:180].replace('|','/')
    flags=[]
    if re.search(r'\bwaiting\b|\bsealed\b|\bembargo\b',low): flags.append('check gates before scoring')
    if re.search(r'not_go|no promotion|no model promotion|no.*edge',low): flags.append('no demonstrated promotion')
    if re.search(r'no.*fill|unverified fill|not.*fill|maker.*unknown',low): flags.append('authenticate execution and payout')
    if re.search(r'historical|retrospective|exposed',low): flags.append('separate exposed history from OOS')
    if re.search(r'coverage failure|unscorable|missing|underpowered',low): flags.append('resolve coverage or power')
    if not flags: flags.append('verify evidence, original gates and market comparison')
    lines.append(f'- [{p.parent.name}](../{p.parent.name}/REPORT.md) — {title}. Drill: {"; ".join(flags)}.')
seen={int(p.parent.name[6:]) for p in files}
missing=[n for n in range(1,1002) if n not in seen]
lines += ['', f'Available reports: {len(files)}. Missing numbered reports: {len(missing)}.', 'Missing: '+', '.join(map(str,missing))+'.', f'Path/NUL/bytes/NUL SHA-256: `{h.hexdigest()}`.']
(out/'PRIOR_ROUND_REVIEW.md').write_text('\n'.join(lines)+'\n')
print(f'indexed {len(files)} reports; missing {len(missing)}; hash {h.hexdigest()}')
