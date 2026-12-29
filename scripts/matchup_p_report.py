"""Finish P research reports and append dated negative results; no serving writes."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'research/loop_runs/matchup_2026-10-30';r=json.loads((OUT/'P_RESULTS.json').read_text())
def num(v):return 'NA' if v is None else f'{v:+.6f}'
def score(x,key):return f"{num(x[key+'_gain'])} [{num(x[key+'_ci'][0])}, {num(x[key+'_ci'][1])}]" if x.get(key+'_ci') else 'NA'
def ece(t,side):return f"{t['before'][side]['ece']:.2%}→{t['after'][side]['ece']:.2%}"
def tiers(t):
 out=[]
 for side in ('More','Less'):
  parts=[]
  for k in ('0.6','0.7','0.85'):
   a=t['tiers_before'][side][k];b=t['tiers_after'][side][k]
   fmt=lambda z:f"{z['n']}/{z['hit']:.1%}" if z['n'] else '0/NA'
   parts.append(fmt(a)+'→'+fmt(b))
  out.append(side+': '+', '.join(parts))
 return '<br>'.join(out)
lines=['# P NFL granular matchup results','','**No promotion. Live incumbent retained.** Built eight fixed granular residual families across receiving yards, receptions and rushing yards. All eight flags default OFF. This is chronological diagnostic evidence on real posted half-lines, added on top of exact-strike no-vig market probability. It is not a certified current-live replay; archived parity failed before P, historical quote publication timing remains unverified, and2025 has already been examined. No2026 paired no-vig prices exist in this archive.','','Opportunity volume and efficiency are separate. Prior player rates classify deep/intermediate/short WRs, TEs, lead/complement RBs and QBs; opponent rates are pooled within these prior archetypes, not assigned from same-game production. These are statistical roles, not actual defender/coverage labels. Defensive efficiency gets100 opportunity priors and volume12 player-game priors; player rates20/4. Histories decay with56-day half-life; residual fit112-day half-life, fixed ridge20 and ±.35 logit cap. Classification itself uses prior-year aDOT/carries, not an announced role. Volume denominators are player-games, not measured team snaps/routes. No generic form/opponent/injury bump was rerun.','','Every fold fits strictly earlier PT dates before the earliest game date in that season/week. Same-day observations are batched after queries. Assertions and future/same-day outcome mutation tests pass. Earlier2025 weeks may enter later2025 fits;2023/24 price history trains initial folds. No untouched holdout is claimed. All evaluated primary rows are affected (zero unchanged probabilities per candidate); full and affected-cohort metrics coincide, verified in P_REPLAY_VALIDATION.json. P_PT_DATE_CHECK.json verifies1965 cached schedule dates equal PT dates. Every bootstrap uses5000 paired whole-game draws. Gains are before loss minus candidate loss. More/Less are complementary views of one contract, never two independent observations.','','## Primary: incremental value beyond market','','Tier cell order is60–70%,70–85%,85%+; each cell gives n/hit before→after using that version’s own bin membership. Full predicted means, More/Less deciles, ECE, secondary comparator and selector CIs are in P_RESULTS.json. A changed tier cohort is not a causal fixed-cohort hit gain.','','| Item | n rows/games/PT dates | Brier gain95% CI | LL gain95% CI | ECE More / Less before→after | Hit rate by tier before→after (n/hit) | Decision |','|---|---|---|---|---|---|---|']
negative=[]
for market,entry in r['markets'].items():
 for name,t in entry['tests'].items():
  x=t['vs_market'];gate=x['loss_gate'];sel=all(v['ci'] is not None and v['ci'][0]>=0 for v in t['top20'].values())
  decision='NO PROMOTION: '+('loss CIs fail' if not gate else 'diagnostic score pass; provenance/fresh gate blocked')+(' / top20 fails' if not sel else ' / top20 noninferior')
  lines.append(f"| {market}/{name} | {x['n']}/{x['games']}/{x['dates']} | {score(x,'brier')} | {score(x,'ll')} | {ece(x,'More')} / {ece(x,'Less')} | {tiers(t)} | {decision} |")
  negative.append(f"- 2026-10-30 Wave P NFL granular {market}/{name}: NO PROMOTION; real posted diagnostic {x['n']}/{x['games']}/{x['dates']} rows/games/PTdates; vs no-vig Brier gain {score(x,'brier')}; LL gain {score(x,'ll')}; More ECE {ece(x,'More')}, Less {ece(x,'Less')};5000 paired game draws. {decision}. Current-live serving parity and historical publication receipts not certified; no paired2026 no-vig cohort. Flags defaultOFF; incumbent retained. Full side tiers/deciles/top20: research/loop_runs/matchup_2026-10-30/P_RESULTS.json.")
lines+=['','## Secondary: incumbent selected-recipe counterfactual','','This comparator is the retained N replay, not an issued historical serving probability. It cannot certify promotion even if a CI improves. The new residual is anchored to market, so improvement here can simply reflect market superiority.','','| Item | n/games/dates | Brier gain95% CI | LL gain95% CI | ECE More / Less before→after |','|---|---|---|---|---|']
for market,entry in r['markets'].items():
 for name,t in entry['tests'].items():
  x=t['vs_incumbent'];lines.append(f"| {market}/{name} | {x['n']}/{x['games']}/{x['dates']} | {score(x,'brier')} | {score(x,'ll')} | {ece(x,'More')} / {ece(x,'Less')} |")
lines+=['','## Tail evidence and selection','','| Market / version / side |60–70 n/mean/hit|70–85 n/mean/hit|85+ n/mean/hit|','|---|---|---|---|']
for market,entry in r['markets'].items():
 t=entry['tests']['combined']
 for label,key in [('market','tiers_before'),('incumbent counterfactual','tiers_incumbent'),('combined','tiers_after')]:
  for side in ('More','Less'):
   cells=[]
   for k in ('0.6','0.7','0.85'):
    z=t[key][side][k];cells.append(f"{z['n']}/{z['predicted']:.1%}/{z['hit']:.1%}" if z['n'] else '0/NA/NA')
   lines.append('| '+market+'/'+label+'/'+side+' | '+' | '.join(cells)+' |')
tails=json.loads((OUT/'P_TAILS.json').read_text())
lines+=['','Post-test fixed incumbent85+ cohort diagnostic (descriptive, not an additional preregistered candidate):','','| Market/side | n/games/dates | Incumbent mean → combined mean | Actual hit | Brier gain95% CI vs incumbent | LL gain95% CI | Still85+ |','|---|---|---|---|---|---|---|']
for market,sides in tails.items():
 for side,t in sides.items():
  x=t['scores']
  if not x['n']:continue
  lines.append(f"| {market}/{side} | {x['n']}/{x['games']}/{x['dates']} | {t['incumbent_mean']:.1%}→{t['candidate_mean']:.1%} | {t['hit']:.1%} | {score(x,'brier')} | {score(x,'ll')} | {t['candidate_still85']} |")
lines+=['','Useful but unpromoted: the market anchor removes many unsupported85+ labels in this reused counterfactual cohort. It creates no validated85+ legs; its own85+ cohorts are empty. This does not establish a successful tier-based betting rule. The granular additions fail the market increment gate, so neither this descriptive reduction in confidence nor improvement versus an inferior incumbent authorizes promotion.']
lines+=['','Top20 is recomputed per PT date/market/side using the same available real-contract pool; clustered paired CIs in P_RESULTS.json. No ranking or selector changed. These are diagnostic top20 legs, not executable tickets or a full-board eligibility replay. No claim that market-anchored prices qualify as Model probabilities.','','## Tests, scope and remaining gaps','','Baseline:1803 passed,1 skipped,58 subtests (113.27s). New tests cover same-day exclusion, future-label mutation, flags defaultOFF, role thresholds, forbidden training overlap and constant-feature market invariance. Final suite:1852 passed,1 skipped,58 subtests (210.14s), no failures; receipt P_TESTS_END.log. Own tests:7 passed. Shuffled-label sanity passes all3 markets (LL .69185/.70041/.69260 versus prior-base-rate .69363/.69157/.69212); P_SHUFFLE_SANITY.json. No candidate gains more than.03 LL versus market, so suspicious-gain feature-drop trigger is not met. No requests to platform endpoints, no paid API, no database writes, no serving model/artifact or shared file edits, no frozen list or bet writes, no process/routine changes, no commit/push. P owns only NFL; other waves cover their sports independently.','','Missing measured routes/coverage, official timestamped starter/inactive and OL injury history, historical pre-quote weather/lines, red-zone/goal-line detail and fresh issued incumbent receipts are documented in P_DATA_GAPS.md. Passing yards/TD/targets residual tests are blocked without paired no-vig rows. Literal NBA-specific opportunity checks are marked inapplicable in the139-row NFL audit; NFL analogues are enumerated. No P shared hook is needed or proposed.','','Completed offline builds; prospective collection and certified promotion remain incomplete. The wall-clock hard stop does not waive those gates.']
(OUT/'P_SUMMARY.md').write_text('\n'.join(lines)+'\n')
# Append-only once for this exact run identifier.
p=ROOT/'research/NEGATIVE_RESULTS.md';old=p.read_text();new=[line for line in negative if line.split(': NO PROMOTION')[0] not in old]
if new:
 with p.open('a') as f:f.write('\n'+'\n'.join(new)+'\n')
# Fill newly tested rows with concrete result summary rather than a build promise.
p=OUT/'P_AUDIT.json';a=json.loads(p.read_text())
for row in a['rows']:
 if 'engine/matchup/nfl_granular.py:11' in row['evidence']:
  row['status']='tested-failed';row['test_result']='P completed24 market/candidate tests; no promotion. '+ '; '.join(f"{m} combined n/games/dates={e['tests']['combined']['vs_market']['n']}/{e['tests']['combined']['vs_market']['games']}/{e['tests']['combined']['vs_market']['dates']}, Brier {score(e['tests']['combined']['vs_market'],'brier')}, LL {score(e['tests']['combined']['vs_market'],'ll')}" for m,e in r['markets'].items())+'; full per-candidate metrics P_RESULTS.json; provenance/fresh2026 gate blocked.'
p.write_text(json.dumps(a,indent=2)+'\n')
md=['# P NFL table-stakes audit','','139 inputs; present-live may be explanatory context, not a selected mean driver. No current-live parity or predictive promotion claimed. The super-advanced rows tested here retain failed admission status even if a diagnostic score CI passes.','']
for level in ('basic','advanced','super-advanced'):
 md+=['## '+level,'','| Input | Level | Status | File:line evidence | Data availability | Test result |','|---|---|---|---|---|---|']
 for row in a['rows']:
  if row['level']==level:md.append('| '+' | '.join(str(row[k]).replace('|','/') for k in ('input','level','status','evidence','data_availability','test_result'))+' |')
 md+=['']
(OUT/'P_AUDIT.md').write_text('\n'.join(md)+'\n')
files=['engine/matchup/nfl_granular.py','scripts/matchup_p_audit.py','scripts/matchup_p_eval.py','scripts/matchup_p_report.py','scripts/matchup_p_tail.py','scripts/matchup_p_sanity.py','tests/test_matchup_p_granular.py','research/NEGATIVE_RESULTS.md']+[str(x.relative_to(ROOT)) for x in sorted(OUT.glob('P_*'))]+[str(x.relative_to(ROOT)) for x in sorted((ROOT/'data/raw/matchup_P').glob('*'))]
(OUT/'P_FILES_CHANGED.txt').write_text('\n'.join(sorted(set(files+['research/loop_runs/matchup_2026-10-30/P_FILES_CHANGED.txt'])))+'\n')
print('P NFL:139 audit rows;8 candidate families x3 markets;real posted weekly chronological diagnostics;no promotion. All flags defaultOFF; incumbent and frozen lists retained. P_SUMMARY.md and P_RESULTS.json contain5000-draw CIs,More/Less ECE/deciles,tiers and top20 results.')
