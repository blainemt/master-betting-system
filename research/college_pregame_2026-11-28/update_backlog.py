#!/usr/bin/env python3
"""Append this round's tested cells and update the two requested status lines."""
import json,os
from pathlib import Path
H=Path(__file__).resolve().parent;ROOT=H.parents[1];base=ROOT/'research/codex_buckwild_2026-11-17';marker='COLLEGE-2026-11-28'
r=json.loads((H/'replay_2026_results.json').read_text());ec=json.loads((H/'espn_context_3_seasons.json').read_text());cf=json.loads((H/'cfb_context.json').read_text());rv=json.loads((H/'rivalry_ablation.json').read_text());claim=json.loads((H/'form_age_claim.json').read_text());log=base/'FEATURE_LOG.md'
lines=[]
for sport,markets in r['markets'].items():
 for market,x in markets.items():
  s=x['scores'];b=s['blend'];blend='unavailable' if b is None else format(b['brier'],'.5f')+' Brier, '+format(b['logloss'],'.5f')+' LL';lines.append(f"- {marker} {sport.upper()} {market} Kalshi replay: {x['games']} games, model/mid Brier {s['model']['brier']:.5f}/{s['mid']['brier']:.5f}, LL {s['model']['logloss']:.5f}/{s['mid']['logloss']:.5f}; blend {blend}; exposed, NOT_GO. [Report](../college_pregame_2026-11-28/REPORT.md).")
for market,x in ec.items():lines.append(f"- {marker} CBB {market} form/rest/home residual bundle: {x['games']} ESPN-context games, v1/v2/no-vig Brier {x['scores']['v1']['brier']:.5f}/{x['scores']['v2']['brier']:.5f}/{x['scores']['espn_novig']['brier']:.5f}; grouped feature test, no promotion. [Report](../college_pregame_2026-11-28/REPORT.md).")
for market,x in cf.items():lines.append(f"- {marker} CFB {market} opponent-adjusted PPP/form/rest bundle: {x['games']} historical games, v1/v2 Brier {x['v1']['brier']:.5f}/{x['v2']['brier']:.5f}; no priced market comparator, no promotion. [Report](../college_pregame_2026-11-28/REPORT.md).")
for market,x in rv.items():lines.append(f"- {marker} CFB {market} rivalry ablation: {x['games']} rivalry games, without-minus-with Brier {x['brier']['ablation_minus_full']['estimate']:+.5f}, Bonferroni p {x['brier']['p_bonferroni_6']:.3f}; no promotion. [Report](../college_pregame_2026-11-28/REPORT.md).")
lines.append(f"- {marker} CBB total early-form-age interaction: {claim['eligible_unique_games']} games, early-minus-regular Brier-gap {claim['contrast']:+.5f}, p {claim['p_two_sided_welch']:.3f}; OPEN discovery, not a confirmed claim. [Protocol](../college_pregame_2026-11-28/PLAYBOOK_CLAIM.md).")
existing=log.read_text()
if marker not in existing:
 payload=('\n'+'\n'.join(lines)+'\n').encode();fd=os.open(log,os.O_WRONLY|os.O_APPEND);os.write(fd,payload);os.close(fd)
p=base/'BLAINE_IDEA_BACKLOG.md';text=p.read_text();old07='**partial** — some game-line work; “our model has no NFL spreads/totals yet” was the Nov 22 gap; not a certified Kalshi mix';new07='**partial, college v2 SHADOW / NOT_GO** — 2026 retrospective CFB/CBB Kalshi replay did not pass the market and custody gates; archive coverage is incomplete; NFL and the broader certified mix remain open ([report](../college_pregame_2026-11-28/REPORT.md))'
old08='**partial** — inventory/data started; not at NBA/NFL standard';new08='**partial, college v2 SHADOW / NOT_GO** — CBB efficiency/form and CFB opponent-adjusted points/play are built and compared with native prices; no sealed college edge or live promotion; roster/travel and full history remain open ([report](../college_pregame_2026-11-28/REPORT.md))'
if (old07 not in text and new07 not in text) or (old08 not in text and new08 not in text):raise SystemExit('backlog status changed; inspect manually rather than overwrite')
updated=text.replace(old07,new07,1).replace(old08,new08,1)
if updated!=text:
 tmp=H/'backlog_updated.tmp';tmp.write_text(updated);os.chmod(tmp,p.stat().st_mode & 0o777);os.replace(tmp,p)
print(f'Appended {len(lines)} one-line results and updated B-DAT-07/08')
