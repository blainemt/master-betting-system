#!/usr/bin/env python3
"""Read prior published reports; produce transparent mechanical film triage."""
from pathlib import Path
import hashlib,re
base=Path(__file__).resolve().parent.parent
lines=['# Prior-round film index — R815','', 'Every available prior main-loop REPORT.md was read in full and hashed. The per-round note below extracts its heading and final recorded verdict; the drill is mechanical evidence triage, not a substantive independent audit or replication. Missing reports are unreviewable. A WAITING verdict is not an edge, a retrospective result is not new OOS, and a price indication is not a fill.','']
missing=[]; count=0
for n in range(1,815):
 p=base/f'round_{n}'/'REPORT.md'
 if not p.is_file(): missing.append(n);continue
 raw=p.read_bytes(); t=raw.decode('utf-8',errors='replace');count+=1
 heading=next((x.strip('# ').strip() for x in t.splitlines() if x.startswith('# ')),'Untitled')
 verdicts=[x.strip() for x in t.splitlines() if x.strip().startswith('VERDICT_SUMMARY:')]
 verdict=verdicts[-1] if verdicts else 'No machine-readable verdict; inspect report for its actual evidence and outcome.'
 heading=re.sub(r'\s+',' ',heading)[:170]; verdict=re.sub(r'\s+',' ',verdict)[:350]
 lines.append(f'- [R{n}](../round_{n}/REPORT.md) `{hashlib.sha256(raw).hexdigest()[:12]}` — {heading}. Drill: verify the cohort, prices, settlement and promotion gates. {verdict}')
lines += ['',f'Available reports read: **{count}**. Missing R1–R814 reports: **{len(missing)}**.', 'Missing round numbers: '+', '.join(map(str,missing))+'.','']
(base/'round_815'/'PRIOR_ROUND_REVIEW.md').write_text('\n'.join(lines))
print('reports',count,'missing',len(missing),'bytes',sum((base/f'round_{i}'/'REPORT.md').stat().st_size for i in range(1,815) if (base/f'round_{i}'/'REPORT.md').is_file()))
