from pathlib import Path
import json
from fit_calibration import lookup,MAP
D=Path(__file__).resolve().parent;tab=json.loads((D/'calibration_table.json').read_text()); rows=json.loads((D/'ticket_fixture.json').read_text());dry=json.loads((D/'dry_comparison.json').read_text())
def vals(l):
 if l['sport']=='cbb':
  a,p=l['ask'],l['cal_p']; return (min(a,p)-(.02 if l['market'] in ('KXNCAAMBSPREAD','KXNCAAMBTOTAL') else 0),min(a-(.02 if l['market'] in ('KXNCAAMBSPREAD','KXNCAAMBTOTAL') else 0),p))
 return l['p_adj'],lookup(tab,l['sport'],MAP[l['market']],l['side'],l['ask'])
lines=['# Impact','', 'Option A is exploratory. Candidate counts include all other builder filters and used/pending exclusions, before rung selection; ticket figures below treat each historical leg independently, with no cancellations or rebuilding. The recorded p_cal and ask fields are used for CBB; the current HEAD uses min(ask,p_cal)-0.02 for spreads/totals.','', '| Floor | A pool candidates HEAD → A | Removed / added | Historical eligible slots HEAD → A | Historical removed / added | Tickets with removed leg |', '|---|---:|---:|---:|---:|---:|']
for f in [.70,.75,.80,.85]:
 h=n=rm=ad=affected=0
 for r in rows:
  flag=False
  for l in r['legs']:
   old,new=vals(l);o=old>=f;z=new>=f;h+=o;n+=z;rm+=o and not z;ad+=z and not o;flag |= o and not z
  affected+=flag
 x=dry[f'{f:.2f}-50']['a_diff'];lines.append(f"| {f:.2f} | {x['candidates_head']} → {x['candidates_new']} | {x['candidates_removed']} / {x['candidates_added']} | {h} → {n} | {rm} / {ad} | {affected}/15 |")
lines+=['','Historical tickets evaluated at their actual recorded floors:']
rm=ad=aff=0
for r in rows:
 drops=sum(vals(l)[0]>=r['floor'] and vals(l)[1]<r['floor'] for l in r['legs']);adds=sum(vals(l)[0]<r['floor'] and vals(l)[1]>=r['floor'] for l in r['legs']);rm+=drops;ad+=adds;aff+=drops>0
lines.append(f'{rm} slots removed, {ad} added, {aff}/15 tickets have at least one removed slot (counterfactual, no reconstruction).')
lines+=['','Sandbox runs used a 3:00 PM PT frozen clock on Dec 3, MINLEAD=0, default cuts, no reuse, copied pending/placed exclusions, targets 50 and 100. Dry guards skip fresh injury pulls; no placement. Exact selected tickers and all per-leg comparison counts are in dry_comparison.json. Posted is 1/product(ask), cal_joint is product(cal_use).','', '| Floor/target | Option | Candidates removed/added | Selected removed/added | Common selected cal changed | Legs HEAD → new | Posted HEAD → new | cal_joint HEAD → new | Exits HEAD/new |','|---|---|---:|---:|---:|---:|---:|---:|---:|']
for key,v in dry.items():
 for op in ['a','b']:
  x=v[op+'_diff'];h=x['head'];n=x['new'];fmt=lambda z:'—' if z is None else f'{z:.5g}'
  lines.append(f"| {key} | {op.upper()} | {x['candidates_removed']}/{x['candidates_added']} | {len(x['selected_removed'])}/{len(x['selected_added'])} | {x['selected_cal_changed']} | {h['n']} → {n['n']} | {fmt(h['posted'])} → {fmt(n['posted'])} | {fmt(h['cal_joint'])} → {fmt(n['cal_joint'])} | {x['exit_head']}/{x['exit_new']} |")
(D/'IMPACT.md').write_text('\n'.join(lines)+'\n')
