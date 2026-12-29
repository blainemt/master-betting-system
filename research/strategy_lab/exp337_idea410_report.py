#!/usr/bin/env python3
import json, math, subprocess, statistics, hashlib
from pathlib import Path
H=Path('/workspace/master-betting/research/strategy_lab')
p=H/'exp337_idea410_results.json'
d=json.loads(p.read_text())
assert hashlib.sha256((H/'exp337_idea410_spec.json').read_bytes()).hexdigest()==d['spec_sha256']
c=d['cells']; ct=d['counts']
stamp=subprocess.check_output(['date','+%-I:%M %p']).decode().strip()+' PT'

def f(v,n=3):
 return 'n/a' if v is None else f'{v:.{n}f}'
def pp(v):
 return 'n/a' if v is None else f'{100*v:+.2f}'
def ci(v):
 return 'n/a' if not v else f'[{100*v[0]:+.2f}, {100*v[1]:+.2f}]'
def q(v):
 if v is None:return 'n/a'
 return f'{v:.2g}' if v<.001 else f'{v:.3f}'

L=[]
def w(s=''):L.append(s.replace('~','\x60'))
def table(names):
 w('| Cell | n | Estimate | Date 95% CI | Game 95% CI | BH q | Holm p |')
 w('|---|---:|---:|---:|---:|---:|---:|')
 for n in names:
  o=c[n]
  if '.shrunk_minus_' in n:
   est=f(o['estimate'],5)
   dc='n/a' if not o.get('date_ci') else '['+', '.join(f(x,5) for x in o['date_ci'])+']'
   gc='n/a' if not o.get('game_ci') else '['+', '.join(f(x,5) for x in o['game_ci'])+']'
  else:
   est=pp(o['estimate']);dc=ci(o.get('date_ci'));gc=ci(o.get('game_ci'))
  flag=' †' if o.get('low_information') else ''
  w(f"| {n}{flag} | {o['n']} | {est} | {dc} | {gc} | {q(o.get('bh_q'))} | {q(o.get('holm_p'))} |")
 w()

m=ct['main']; a=ct['v410a']
w('# Exp 337 — IDEA-410: Model-optimism ratio guard')
w()
w(f"Written {stamp}, Dec 26, 2026. Paper only. Spec SHA-256: ~{d['spec_sha256']}~ (locked before outcome analysis).")
w()
w('## Strongest counterargument')
w()
w('The out-of-sample forward data show that the model overstates the legs it likes most, but they do **not** show that removing those legs improves returns. In Dec 15–25, top-decile legs hit slightly **above** their ask on both sides: YES +1.66 pp and NO +0.33 pp. Removing them slightly **reduced** fee-adjusted profit per contract on both sides. The remaining legs also lost money after fees. A ratio cap could therefore discard the legs with the largest claimed upside without fixing the underlying loss. The direct ticket sample is also extremely thin: 21 tickets over two days, with heavily repeated legs, and 28 of 63 top-3 leg occurrences still unsettled.')
w()
w('## Verdict')
w()
w('**Partial support for the model-error hypothesis; no promotion and no demonstrated benefit from a selection cap.**')
w()
w('- Top-decile legs hit below ~model_p~: **high confidence**. OOS YES −18.62 pp and NO −15.05 pp; both survive BH and Holm.')
w('- Those legs are approximately priced at the ask, with no demonstrated fee-adjusted edge: **moderate confidence**.')
w('- A hard ratio cap improves results: **low confidence / not supported**. Keep any guard paper-only; prefer shrinking probabilities toward market prices.')
w('- **Winners: none.** The forward OOS slice has only 9 dates (YES 9, NO 8), below the required 14.')
w()
w('## Data and method')
w()
w(f"- Main cohort: {m['tickets']} tickets with recorded ~fair_mult_model~ (Dec 25: 1; Dec 26: 20). {m['ticket_outcomes'].get('loss',0)} lost and {m['ticket_outcomes'].get('unsettled/unfinalized',0)} is unsettled/unfinalized (D26_COS089_10).")
w(f"- Main legs: {m['all_leg_occurrences']} occurrences, {m['all_unique_legs']} unique ticker/side legs. Modeled: {m['modeled_leg_occurrences']} occurrences ({m['modeled_by_side']['yes']} YES, {m['modeled_by_side']['no']} NO), of which {sum(m['settled_by_side'].values())} settled ({m['settled_by_side']['yes']} YES, {m['settled_by_side']['no']} NO) and {m['modeled_status'].get('unsettled/unfinalized',0)} unsettled/unfinalized. Unique modeled legs: {m['modeled_unique']}; settled games: {m['settled_games']}.")
w('- Main top-3: 63 occurrences; 35 settled (YES 4 of 18, NO 31 of 45) and 28 unsettled/unfinalized. The 4 settled YES occurrences represent only 3 unique legs.')
w(f"- V-410a: {a['tickets']} filled Dec 25 tickets, including all 3 cash-outs; {a['all_leg_occurrences']} leg occurrences, {a['all_unique_legs']} unique. Modeled occurrences: {a['modeled_leg_occurrences']}; settled {sum(a['settled_by_side'].values())}; confirmed scalar {a['modeled_status'].get('void_scalar',0)}. Five games.")
for split,label in [('fw_train','Train Dec 3–14'),('fw_oos','OOS Dec 15–25')]:
 x=ct[split];t=x['total']
 w(f"- Forward {label}: {t['n']:,} legs, {t['settled']:,} settled, {t['status'].get('void_scalar',0)} confirmed finalized scalar, {len(t['dates'])} settled dates, {t['games']} games. Settled YES {x['yes']['settled']:,}; settled NO {x['no']['settled']:,}. Tickers logged on both sides: {t['opposite_side_tickers']}; sides were analyzed separately.")
w(f"- Excluded all {ct['excluded_combo_leg_grades_rows']} ~row_type == \"leg_grades\"~ rows. Sides were lowercased before grading. Combo NO prices use ~side_ask~, falling back to 1 − YES bid; every analyzed combo leg had ~side_ask~. Forward-tracker ~ask~ is already the price of the logged side.")
w('- Settlements: 861 fresh public Kalshi GET market records (batched) plus existing caches of Kalshi public results; no conflicting binary results. Resolved ticket outcomes came from public combo markets and agree with leg-derived outcomes. Confirmed scalar legs were excluded from binary metrics. Unsettled legs remain unsettled/unfinalized.')
w('- Calibration caveat: ~pick_log~ ~cal_p~ equals raw ~model_prob~ since Nov 30; ~cal_source~ raw/none means uncalibrated. This test uses raw ~model_p~ for leg ranking. Most combo tickets do store some shrunk probability, but 19 modeled main-leg occurrences and 261 modeled V-410a occurrences have no calibration source.')
w('- ~posted_mult~ equals the inverse product of the individual leg asks on all 21 main tickets and all 25 Dec 25 tickets. It is **not** the executed combo payout. Actual fee-inclusive fill multiples are lower.')
main=d['tickets']['main']
w(f"- Main median recorded ratio {statistics.median(t['ratio'] for t in main):.3f}; median actual fill multiple / ~fair_mult_model~ {statistics.median(t['fill_multiple']/t['fair_mult_model'] for t in main):.3f}. Five of 21 main tickets filled below the model fair multiple.")
w('- CIs: 2,000-draw percentile bootstrap by date and by game. Units below are percentage points for hit rates and cents per contract for profit; ROI and Brier are identified separately. † marks low-information cells (fewer than 5 days or games, or few games with hits or misses).')
w(f"- Multiple comparisons: **N_cells = {d['N_cells']}**, all executed. BH and Holm use the larger of the date- and game-cluster p-values. {len(d['significant_bh'])} cells have BH q < .05 and {len(d['significant_holm'])} have Holm p < .05; several of these are degenerate ticket-arm cells.")
w()


w('## Main leg-level arm')
w()
w('| Side / group | Settled n | Hit rate | Mean ask | Mean model_p |')
w('|---|---:|---:|---:|---:|')
for side in ['yes','no']:
 for g in ['top3','other','unique_top3']:
  o=c[f'main.{side}.{g}.hit_minus_ask'];s=o['summary_a']
  w(f"| {side.upper()} {g} | {o['n']} | {f(s['hit_rate'])} | {f(s['mean_price'])} | {f(s['mean_model_p'])} |")
w()
table([f'main.{s}.{g}.{k}' for s in ['yes','no'] for g in ['top3','other'] for k in ['hit_minus_ask','hit_minus_model','fee_pnl']]
 +[f'main.{s}.top3_minus_other.hit_minus_ask' for s in ['yes','no']])
w('The YES top-3 result is 4 wins out of 4 and is not evidence of an edge. Its tiny bootstrap variance produces spuriously small p-values. With only two dates, all main date-cluster intervals are unreliable. NO top-3 legs underperformed both ask and model, but the intervals include zero.')
w()
w('## Ticket arm')
w()
w('Sums below use resolved tickets only. Cash-outs are graded on the underlying final settlement.')
w()
w('| Cohort | Ratio | Tickets | Resolved | Wins | Σ cal_joint / fallback | Σ product model_p | Σ 1/posted | Σ actual fill cost | PB p (model) | PB p (posted) |')
w('|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|')
for co in ['main','v410a']:
 for b,s in d['ticket_summary'][co].items():
  w(f"| {co} | {b} | {s['tickets']} | {s['resolved']} | {int(s['wins'])} | {s['sum_prob']:.3f} | {s['sum_prod_model']:.3f} | {s['sum_posted']:.3f} | {s['sum_actual_fill_cost']:.3f} | {q(c[f'{co}.ticket.{b}.pb_model']['p'])} | {q(c[f'{co}.ticket.{b}.pb_posted']['p'])} |")
w()
w('Zero ticket wins is compatible with both the model and the market at this sample size; no Poisson-binomial test is significant. Tickets share legs, so even these tests overstate independence. The unresolved D26_COS089_10 ticket carried a model probability of 0.527, which is why the low-ratio bucket loses much of its expected wins when it is excluded. Three Dec 25 tickets have ~cal_joint~ equal to the posted market probability (1/posted), so ~cal_joint~ is not always a model estimate.')
w()
w('Ticket game clusters were formed as connected components of tickets sharing games; most tickets connect into one component, leaving many ticket CIs unavailable. The significant-looking main low-ratio ticket P&L cell contains only losses and is degenerate.')
w()
w('## V-410a — Dec 25, including cash-outs')
w()
w('Only D25W5_90PLUS had a recorded ~fair_mult_model~; ratios for the other 24 tickets were reconstructed from leg probabilities as specified. All 25 underlying tickets ultimately lost, including the three cash-outs, which had realized +$530.80 in cash-out P&L.')
w()
table([f'v410a.{s}.{g}.{k}' for s in ['yes','no'] for g in ['top3','other'] for k in ['hit_minus_ask','hit_minus_model','fee_pnl']]
 +[f'v410a.{s}.top3_minus_other.hit_minus_ask' for s in ['yes','no']])
w('Dec 25 is mixed: top YES legs underperformed, while top NO legs beat both ask and model. No date CI exists for a single day.')
w()
w('## Walk-forward proxy')
w()
th=d['thresholds']
w(f"Frozen training 90th-percentile thresholds for log(model_p/ask): YES {th['yes']['90']:.4f} (model/ask {math.exp(th['yes']['90']):.3f}); NO {th['no']['90']:.4f} (model/ask {math.exp(th['no']['90']):.3f}). The forward tracker only logs legs with max(model_p, cal_p) ≥ 0.70, so it is a selected proxy.")
w()
w('| Split | Side | Group | n | Hit rate | Mean ask | Mean model_p | Fee-adjusted ROI |')
w('|---|---|---|---:|---:|---:|---:|---:|')
for split in ['train','oos']:
 for side in ['yes','no']:
  for g in ['top','rest']:
   o=c[f'fw.{split}.{side}.{g}.hit_minus_ask'];s=o['summary_a']
   w(f"| {split} | {side.upper()} | {g} | {o['n']} | {f(s['hit_rate'])} | {f(s['mean_price'])} | {f(s['mean_model_p'])} | {100*s['roi']:+.2f}% |")
w()
table([n for n in c if n.startswith('fw.oos.')])
w('The predeclared strict success condition for the guard required top legs to hit at or below ask. OOS top legs did not meet that point-estimate condition, although neither side was distinguishable from its ask. Training results are in the appendix.')
w()
w('## V-410b — family shrinkage')
w()
w('Weights were fitted only on Dec 3–14: ~p = ask + w × (model_p − ask)~, with w in [0, 1], by sport, market, and side. Global side weights: YES '
 +f(d['shrinkage']['global_weights']['yes'])+', NO '+f(d['shrinkage']['global_weights']['no'])+'.')
w()
w('| Cohort | Ratio definition | Median | Maximum | ≤1.5 | 1.5–3 | >3 |')
w('|---|---|---:|---:|---:|---:|---:|')
for co in ['main','v410a']:
 for k,label in [('ratio','Recorded / reconstructed'),('raw_ratio','Raw model_p'),('shrunk_ratio','Family-shrunk raw model_p')]:
  s=d['shrinkage']['tickets'][co][k];b=s['buckets']
  w(f"| {co} | {label} | {s['median']:.3f} | {s['maximum']:.3f} | {b.get('le1.5',0)} | {b.get('1.5to3',0)} | {b.get('gt3',0)} |")
w()
sh=d['shrinkage']['tickets']['main']
w(f"The ratio **does not fully collapse** under the predeclared criterion. On main tickets, shrinkage reduced the median log-ratio by {100*sh['median_log_reduction_vs_raw']:.1f}% relative to raw model probabilities. The recorded ~fair_mult_model~ already uses shrunk probabilities, and the newly shrunk median ({sh['shrunk_ratio']['median']:.3f}) is higher than the recorded median ({sh['ratio']['median']:.3f}). D26_80_1000X falls from recorded 7.539 (raw 10.246) to 4.457; D26_80_500X falls from 5.854 (raw 7.553) to 3.779.")
w()
w('| OOS side | Raw model Brier | Ask Brier | Shrunk Brier |')
w('|---|---:|---:|---:|')
for side in ['yes','no']:
 x=ct['fw_oos'][side]
 w(f"| {side.upper()} | {x['brier_raw']:.5f} | {x['brier_ask']:.5f} | {x['brier_shrunk']:.5f} |")
w()
table([n for n in c if n.startswith('v410b.')])
w('Brier rows are raw Brier-score differences, not percentage points. Shrinkage improves on the raw model but does not improve on the ask itself.')
w()
w('## V-308a-style specification curve')
w()
w('Triggered by positive fee-adjusted P&L in main YES top-3 legs and OOS YES top-decile legs. **Failed:** 2 of 12 specifications had positive ROI, and 0 of 12 had a date-clustered CI above zero. Required: at least 75% positive and at least 25% with CI above zero.')
w()
table([n for n in c if n.startswith('curve.')])
w('Curve values are ROI percentages.')
w()
w('## Overlap with prior gap-veto tests')
w()
w('This test largely repeats earlier gap tests. IDEA-305 (Exp 233) flags ~model_p − ask ≥ 3 pp~; IDEA-333 (Exp 279) flags CBB model minus ladder probability ≥ 3 pp; V-333a (Exp 286) flags NBA-prop model minus ladder probability ≥ 6 pp; IDEA-369 (Exp 305) Arm A flags modeled legs with ~p_cal ≥ side_ask~. Prior logs already found IDEA-333 and IDEA-305 highly correlated (Exp 279: 0.969).')
w()
w('Overlap uses unique legs, including unsettled ones. Saved prior ledgers are joined on ticker and side. V-333a uses the Exp 293 forward ledger implementing Exp 286; original Exp 286 leg rows were not saved. Reconstructed rules apply the earlier definition to current data.')
w()
w('| Cohort | Prior rule | Joined n | Current flags | Prior flags | Both | Phi | Jaccard |')
w('|---|---|---:|---:|---:|---:|---:|---:|')
for co,oo in d['overlaps'].items():
 for k,o in oo.items():
  if not o.get('n'):
   w(f'| {co} | {k} | 0 | n/a | n/a | n/a | n/a | n/a |')
  else:
   w(f"| {co} | {k} | {o['n']} | {o['current']} | {o['prior']} | {o['both']} | {f(o['phi'])} | {f(o['jaccard'])} |")
w()
w('Every OOS top-decile leg on both sides is also flagged by IDEA-305. Correlation between log(model_p/ask) and model_p − ask is '
 +f(d['overlaps']['fw.oos.yes']['IDEA-305_Exp233']['continuous_corr'])+' for OOS YES and '
 +f(d['overlaps']['fw.oos.no']['IDEA-305_Exp233']['continuous_corr'])+' for OOS NO. Do not count IDEA-410 as independent confirmation.')
w()
w('## Appendix — all predeclared cells')
w()
w('Brier-difference rows are in raw Brier units; curve rows are ROI percentages; other rows are percentage points or cents.')
w()
table(list(c))
(H/'exp337_idea410_REPORT.md').write_text('\n'.join(L)+'\n')
d['verdict']=dict(
 summary='Partial support: top-optimism legs hit below model_p out of sample, but OOS they hit slightly above ask; no demonstrated benefit from a ratio cap.',
 confidence_model_overestimate='high',confidence_no_fee_adjusted_edge='moderate',confidence_guard_benefit='low',
 winner=False,report_written=stamp)
p.write_text(json.dumps(d,indent=1,allow_nan=False)+'\n')
print(stamp)
