"""Append Wave D failures once, and emit the exact Wave D file manifest."""
from pathlib import Path
import json
ROOT=Path(__file__).resolve().parents[3];RUN=Path(__file__).resolve().parent
results=json.loads((RUN/'D_PRIMARY_RESULTS.json').read_text())
marker='## 2026-10-30 — Form audit Wave D (NFL / CFB)'
lines=['',marker,'','Fixed protocol: research/loop_runs/form_audit_2026-10-30/D_PREREG.md. All results below are NO PROMOTION. Whole-game paired percentile bootstrap: 5000 draws, seed10302026. Primary diagnostic season2025 only; positive gain improves. Reference is retained selected-family raw OOF, NOT certified current live incumbent. Exact current-incumbent historical replication is unavailable; saved archive has 120 graded pregame forecasts / 2 games / 2 dates, CFB=0. Prior 0/207 NFL situational and 0/22 round2 dead ends were not rerun; fixed model-error increments are a distinct diagnostic. Full reliability/More+Less hit-rate tables and provenance: D_SUMMARY.md / D_PRIMARY_RESULTS.json.','']
for stat,entry in results.items():
 for feature,m in entry['features'].items():
  if not m['n']:
   lines.append(f'- 2026-10-30 D NFL {stat} / {feature}: NO PROMOTION; affected n/games/dates=0/0/0. No probability changes on eligible primary contracts; loss CIs/ECE/hit comparisons unavailable, not a pass.')
   continue
  a=m['sides']['More'];b=m['sides']['Less']
  ci=lambda k:f"{a[k]:+.8f} [{a[k+'_ci'][0]:+.8f},{a[k+'_ci'][1]:+.8f}]"
  lines.append(f"- 2026-10-30 D NFL {stat} / {feature}: NO PROMOTION; n/games/dates={m['n']}/{m['games']}/{m['dates']}, {m['first_date']}..{m['last_date']}; diagnostic Brier gain {ci('brier_gain')}; LL gain {ci('logloss_gain')}; ECE {a['reliability_before']['ece']:.6f}->{a['reliability_after']['ece']:.6f}; More top20 hit {a['top20_before']:.6f}->{a['top20_after']:.6f}, changeCI={a['top20_gain_ci']}; Less top20 hit {b['top20_before']:.6f}->{b['top20_after']:.6f}, changeCI={b['top20_gain_ci']}. "+('Both diagnostic loss CIs improve, but reference lacks exact current-incumbent provenance, reused architecture holdouts, and top20 selects every available contract here; cannot authorize promotion.' if m['loss_ci_pass'] else 'Required improving paired loss CIs do not both exclude zero; reference also lacks current-incumbent provenance.'))
missing={'actual routes':'No measured route data; proxy not substituted.','injury usage bump':'No certified historical injury publication/served adjustment replay; prior factor family 0/207 survivors.','game script total/spread':'Closing game lines lack capture-time provenance; prior round2 0/22 survivors.','weather':'No issued-before-capture forecast/roof receipts. Prior realized-wind proxy +4.9% ROI on242, p=.22, 2025+ -9.4%; not repeated.','travel':'Prior 207-test factor family no survivors; clock rush +11.4% on156/56games p=.050 did not survive. Actual itinerary unavailable.','current QB change':'Actual starter in final schedule is hindsight; no pregame announcement receipts.','passing yards and TD':'No retained historical exact-contract forecast panel, no pseudo-lines used.','2026 mover context':'No 2026 historical exact-strike OOF panel; two saved games insufficient.'}
for f,reason in missing.items():lines.append(f'- 2026-10-30 D NFL {f}: NO PROMOTION / unavailable new valid cohort n/games/dates=0/0/0; Brier/LL gains/CIs, ECE/deciles and before/after hit comparisons unavailable. {reason}')
for f in ['recent form','snap/route/target share','injury usage','opponent defense','total/spread game script','weather','rest/travel','home/away','new team/transfer','QB change']:
 lines.append(f'- 2026-10-30 D CFB {f}: NO PROMOTION / unavailable n/games/dates=0/0/0. No native CFB prop model, dated daily payload or graded exact-contract prop panel; Brier/LL gains/CIs, ECE/deciles and before/after topN hit comparisons unavailable. Third-party game boards/assumed SD16 cannot validate a prop baseline.')
negative=ROOT/'research/NEGATIVE_RESULTS.md'
if marker not in negative.read_text():
 with negative.open('a') as f:f.write('\n'.join(lines)+'\n')
files=sorted([str(p.relative_to(ROOT)) for p in RUN.iterdir() if p.is_file() and (p.name.startswith('D_') or p.name in ['d_audit.py','d_inventory.py','d_report.py','d_finalize.py'])]+['research/NEGATIVE_RESULTS.md','tests/test_form_audit_d.py',str((RUN/'D_FILES_CHANGED.txt').relative_to(ROOT))])
files=sorted(set(files));(RUN/'D_FILES_CHANGED.txt').write_text('\n'.join(files)+'\n')
print('failure entries appended once; manifest',len(files),'files')
