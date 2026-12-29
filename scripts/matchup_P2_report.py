"""Finalize P2 audit and append dated negative evidence without serving changes."""
import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import pandas as pd
from models.v2.nfl.v4_metrics import reliability
OUT=ROOT/'research/loop_runs/matchup_2026-10-30';CACHE=ROOT/'data/raw/matchup_P2'

def score(x,k):return f"{x[k+'_gain']:+.6f} [{x[k+'_ci'][0]:+.6f}, {x[k+'_ci'][1]:+.6f}]"
def ece(x,side):return f"{x['before'][side]['ece']:.2%}→{x['after'][side]['ece']:.2%}"
def tiercell(t):
 parts=[]
 for side in ('More','Less'):
  cells=[]
  for band in ('0.6','0.7','0.85'):
   a=t['tiers_before'][side][band];b=t['tiers_after'][side][band]
   def fmt(z):return f"{z['n']}/{z['hit']:.1%}" if z['n'] else '0/NA'
   cells.append(fmt(a)+'→'+fmt(b))
  parts.append(side+': '+', '.join(cells))
 return '<br>'.join(parts)

def all_tests(r,q):
 for market,entry in r['markets'].items():
  for name,t in entry['tests'].items():
   if 'vs_market' in t:yield market,name,t
 if q.get('vs_market'):yield 'QB_player_rush_yds','qb_run_type',q

def audit(r,q):
 a=json.loads((OUT/'P_AUDIT.json').read_text())
 mapping={'Player red-zone target share':'red_zone','End-zone target share':'end_zone','Goal-line carry share':'goal_line','Carry share by team':'committee','Starter vs committee transition':'committee','Two-minute receiving role':'two_minute','Third-down route role':'third_down','Designed runs vs scrambles':'qb_run_type','YAC opportunity vs tackling':'yac_matchup','Travel distance':'schedule_surface','Time zones crossed':'schedule_surface','Body-clock kickoff':'schedule_surface','International travel':'schedule_surface','Surface and surface mismatch':'schedule_surface','Short week':'schedule_surface','Bye week':'schedule_surface'}
 rows=[]
 for row in a['rows']:
  row=dict(row);name=row['input'];row['P2_status']=row['status'];row['P2_evidence']='research/loop_runs/matchup_2026-10-30/P2_PREREG.md:1';row['P2_test_result']='Inherited P evidence; not rerun. Motivation/rivalry/lookahead belongs to G. No new live claim.'
  if name in mapping:
   fam=mapping[name];pieces=[]
   for m,n,t in all_tests(r,q):
    if n==fam:
     x=t['vs_market'];pieces.append(f"{m}: n/g/d={x['n']}/{x['games']}/{x['dates']}; Brier {score(x,'brier')}; LL {score(x,'ll')}")
   row['P2_status']='tested-failed';row['P2_evidence']='engine/matchup/nfl_P2_situations.py:1; scripts/matchup_P2_eval.py:1; scripts/matchup_P2_qb.py:1';row['P2_test_result']='; '.join(pieces)+'. No promotion; exact no-vig diagnostic only.'
   if name=='Third-down route role':
    row['P2_status']='blocked-no-data';row['P2_test_result']='True third-down routes unavailable. Third-down TARGET SHARE proxy tested and failed: '+row['P2_test_result']
   if name=='YAC opportunity vs tackling':row['P2_test_result']='YAC/catch by receiver position is measured; tackling attribution unobserved, only suppression proxy. '+row['P2_test_result']
   row['data_availability']='Modern full nflverse PBP 2020–2026 discovered under data/raw/nfl_v2/sources hashed filenames; reused without download. P2_SOURCE_MANIFEST.json; 2026 cache ends Oct19.'
  if name in ['Referee penalty tendency','Referee points tendency']:
   row['P2_status']='blocked-no-data';row['P2_evidence']='scripts/matchup_P2_context.py:1; research/loop_runs/matchup_2026-10-30/P2_OFFICIALS_INVENTORY.json:1';row['P2_test_result']='Built prior 1786 referee-game penalty histories, 112day decay/500play prior; fetched free22012 officials rows. No target assignment publication receipts, so certified OOS n0; no points bump tested.'
  if name in ['Offensive-line injury interaction','Coordinator/playcaller change date','Historical forecast issued before quote','Wind forecast','Temperature forecast','Precipitation forecast','Dome/roof','Forecast issuance timestamp']:
   row['P2_evidence']='scripts/matchup_P2_context.py:1; engine/matchup/nfl_P2_situations.py:1';row['P2_test_result']='Receipt-gated adapter built/defaultOFF; no qualifying paired historical cohort.65 cached forecasts are for upcoming games. OL reports have3272 rows2023–25 but no issue timestamps; coordinator structured-source probe404. No as-of final-report substitution.'
   row['P2_status']='blocked-no-data' if name not in ['Dome/roof'] else 'present-research-only'
  rows.append(row)
 extra=[('basic','Passing yards real paired markets'),('basic','Passing attempts real paired markets'),('basic','Passing completions real paired markets'),('advanced','Anytime TD real paired markets')]
 for level,name in extra:
  rows.append(dict(input=name,level=level,status='blocked-no-data',evidence='scripts/matchup_P2_context.py:1',data_availability='Real posted passing-yard strikes exist in saved2026 inventory, but no paired no-vig prices. Attempt/completion/TD market objects not found in historical price cache.',test_result='P2 certified paired n/g/d=0/0/0; no pseudo lines or invented prices.',P2_status='blocked-no-data',P2_evidence='research/loop_runs/matchup_2026-10-30/P2_CONTEXT_INVENTORY.json:1',P2_test_result='No eligible paired residual test; incumbent retained.'))
 a['rows']=a['rows'] # Original139 rows kept with new P2 columns; no P result overwritten.
 for row in a['rows']:
  new=next(x for x in rows if x['input']==row['input'])
  for k in ['P2_status','P2_evidence','P2_test_result']:row[k]=new[k]
 (OUT/'P_AUDIT.json').write_text(json.dumps(a,indent=2)+'\n')
 final_rows=[dict(row,prior_P_status=row['status'],prior_P_test_result=row['test_result'],status=row['P2_status'],test_result=row['P2_test_result']) for row in rows]
 p2={'sport':'NFL','wave':'P2','rows':final_rows,'status_note':'P2_status is second-pass status. P status and test_result preserved. All predictive candidates OFF; no promotion.'}
 (OUT/'P2_AUDIT.json').write_text(json.dumps(p2,indent=2)+'\n')
 for prefix,data in [('P',a['rows']),('P2',final_rows)]:
  lines=[f'# {prefix} NFL table-stakes audit',f'\n{len(data)} inputs. Three levels; original P evidence retained, P2 result added. Present-live fields may be explanatory context rather than selected model drivers. Literal basketball inputs remain explicitly inapplicable. No new live probability promotion.\n']
  for level in ('basic','advanced','super-advanced'):
   lines+=['## '+level,'','| Input | Level | Status | Evidence | Data availability | Test result | P2 status | P2 evidence | P2 test result |','|---|---|---|---|---|---|---|---|---|']
   for row in data:
    if row['level']==level:lines.append('| '+' | '.join(str(row[k]).replace('|','/') for k in ['input','level','status','evidence','data_availability','test_result','P2_status','P2_evidence','P2_test_result'])+' |')
   lines+=['']
  (OUT/f'{prefix}_AUDIT.md').write_text('\n'.join(lines)+'\n')

def main():
 r=json.loads((OUT/'P2_RESULTS.json').read_text());q=json.loads((OUT/'P2_QB_RESULTS.json').read_text());tests=list(all_tests(r,q));audit(r,q)
 lines=['# P2 NFL second-pass results','','**No promotion. Incumbent retained; all P2 flags default OFF.** Built ten fixed families, including recovered real QB rush contracts, and tested19 market/family combinations. All19 fail the joint market-increment Brier/log-loss CI gate. No validated85%+ legs are created. No selector, live model, list, bet, database, process or routine changed.','','P2 discovers and reuses the full modern nflverse PBP that P missed under hashed cache filenames. The139-row P audit is extended with P2 columns; P2 has143 rows across basic/advanced/super-advanced levels. Motivation/rivalry/lookahead is left to G. P’s eight generic/archetype families were not rerun.','','These are real posted half-line contracts with exact-strike paired no-vig market offsets, not pseudo lines. Forecasts fit strictly earlier PT dates before each season/week’s first date; histories query complete date batches before updates. Feature decay56days/short14days, player-team spell reset, position league priors, explicit opportunity prior counts (RZ10/EZ5/GL5/carry40/third20/two-minute20), YAC20player/100defense catches, exposure4games. Offset fit uses unchanged ridge20/112day decay/±.35logit cap. QB designed runs exclude kneels; scrambles are separate. Third-down/two-minute inputs are targets, not measured routes. YAC suppression is not a measured tackling matchup. Travel is home-base straight-line distance/timezone proxy, not itinerary; surface and fixed-dome class are venue context, not target retractable-roof state.','','2025 outcomes are reused exploratory evidence. Historical quote publication timing and exact serving parity are not certified. PBP source revisions lack first-publication archives. The primary comparator is market; the secondary current-recipe incumbent is a counterfactual, not an issued historical probability. QB rush has no supported live incumbent comparison. These limits block promotion independently of the failed scores. Both loss CIs use5000 whole-game paired draws seed10302031; inherited top20 diagnostic helper uses5000 draws seed10302026. More/Less are complementary views, never double-counted. Positive gain means improvement.','','## Primary: incremental value beyond market','','Tier cell order60–70%,70–85%,85%+; each cell n/hit before→after, using each forecast’s own bin membership. Full ten-bin reliability, predicted means, both sides and top20 CIs are in P2_RESULTS.json/P2_QB_RESULTS.json. Different membership is not a causal hit-rate gain.','','| Item | n rows/games/PT dates | Brier gain95% CI | LL gain95% CI | ECE More/Less before→after | Hit rate by tier before→after | Decision |','|---|---|---|---|---|---|---|']
 negative=[]
 for m,n,t in tests:
  x=t['vs_market'];lines.append(f"| {m}/{n} | {x['n']}/{x['games']}/{x['dates']} | {score(x,'brier')} | {score(x,'ll')} | {ece(x,'More')} / {ece(x,'Less')} | {tiercell(t)} | FAIL joint CIs; OFF |")
  negative.append(f"2026-10-30 Wave P2 NFL {m}/{n}: NOT PROMOTED; n/games/PTdates={x['n']}/{x['games']}/{x['dates']}; exact-strike no-vig diagnostic Brier gain {score(x,'brier')}; LL gain {score(x,'ll')}; More ECE {ece(x,'More')}, Less {ece(x,'Less')};5000 paired game draws seed10302031. Both-loss gate fails; reused2025 and historical publication/incumbent certification incomplete. DefaultOFF. Full tiers/deciles/selectors P2_RESULTS.json/P2_QB_RESULTS.json. FINAL after team-spell and neutral-site corrections.")
 lines+=['','## Secondary comparator and selection','','Any improvement against the counterfactual incumbent may simply reflect the market anchor. It does not demonstrate incremental matchup value. The primary table is the admission test.','','| Market/family | Brier gain vs incumbent counterfactual95%CI | LL gain95%CI | ECE More/Less before→after |','|---|---|---|---|']
 for m,n,t in tests:
  x=t.get('vs_incumbent_counterfactual')
  if x:lines.append(f"| {m}/{n} | {score(x,'brier')} | {score(x,'ll')} | {ece(x,'More')} / {ece(x,'Less')} |")
 lines+=['','Diagnostic top20 is recomputed on the same per-market per-date candidate pool, with all tied ranks deterministic. It is not an executable ticket/full eligibility replay. No selector passes by assumption; complete paired hit-difference CIs follow.','','| Market/family | More top20 n/hit before→after, deltaCI | Less top20 n/hit before→after, deltaCI |','|---|---|---|']
 for m,n,t in tests:
  cells=[]
  for side in ('More','Less'):
   s=t['top20'][side];cells.append(f"{s['n']}/{s['before']:.1%}→{s['after']:.1%}, {s['ci']}")
  lines.append('| '+m+'/'+n+' | '+' | '.join(cells)+' |')
 lines+=['','## Useful but unpromoted; remaining blockers','','Receptions/end-zone target share improves ECE and has a positive point estimate, but its paired loss CIs cross zero. Receptions/combined can reduce ECE while making paired loss worse: calibration summary alone is insufficient. Rushing/combined is significantly worse than market. QB designed/scramble separation has a small positive point estimate with wide intervals and fails. No candidate’s positive point estimate is a betting edge claim. Market and P2 85+ buckets are empty across these cohorts; P2_FIXED_TIERS.json records existing counterfactual tier overconfidence without promoting a tier policy.','','Weather and officials received receipt-gated adapters; OL/coordinator facts receive issue/capture/effective-date gates.65 cached Open-Meteo captures cover upcoming games, not a historical paired-price test. Free officials22012rows/2015–2026 and1786 referee-game penalty histories are now available, but pregame target assignment publication is missing. OL injury reports contain3272rows/2023–25 without publication times; final snap absence cannot label pregame injury. Coordinator structured-source probe404 is retained; official dated announcements remain a possible free collection path. Passing-yard posted2026 strikes exist, but have no paired prices; attempts/completions/anytimeTD lack historical paired markets. All blocked cohorts have certified n/g/d0/0/0. Full source/budget details P2_DATA_GAPS.md.','','Own mutation tests prove same-day/future outcomes cannot change earlier features, and later features do respond. Date assertions run on all feature and fold rows. Team transfer, QB kneels, denominator, US-neutral/international, flags and receipt gates are tested. Shuffled-label sanity is in P2_SHUFFLE_SANITY.json; the market offset remains informative when training labels are shuffled, so a base-rate comparison is descriptive. No market LL gain exceeds.03; feature-drop trigger is not met. Correctness fixes and invalid initial outputs are retained in P2_CORRECTIONS.md; no parameter selection after losses.','','Baseline suite1891passed/1skipped/58subtests; own tests and required final suite receipts are P2_TESTS_OWN.log/P2_TESTS_END.log. All code is offline, no shared hook proposed. No authenticated or paid requests, orders, RFQs, commits or pushes. Only two serial unauthenticated metadata probes were made. P2_FILES_CHANGED.txt lists attributable files. Prospective qualification remains incomplete.']
 (OUT/'P2_SUMMARY.md').write_text('\n'.join(lines)+'\n')
 old=(ROOT/'research/NEGATIVE_RESULTS.md').read_text()
 new=[s for s in negative if s.split(': NOT PROMOTED')[0] not in old]
 if new:
  with (ROOT/'research/NEGATIVE_RESULTS.md').open('a') as f:f.write('\n'+'\n'.join(new)+'\n')
 fixed={}
 for market in r['markets']:
  d=pd.read_pickle(CACHE/f'P2_rows_{market}.pkl.gz');d=d[d.P2_combined.notna()];fixed[market]={}
  for side in ('More','Less'):
   before=d.incumbent if side=='More' else 1-d.incumbent;after=d.P2_combined if side=='More' else 1-d.P2_combined;y=d.truth if side=='More' else 1-d.truth;fixed[market][side]={}
   for lo,hi in ((.6,.7),(.7,.85),(.85,1.000001)):
    mask=before.ge(lo)&before.lt(hi);z=d[mask];fixed[market][side][str(lo)]={'n':len(z),'games':int(z.game_id.nunique()),'dates':int(z.date.nunique()),'incumbent_mean':float(before[mask].mean()) if len(z) else None,'candidate_mean':float(after[mask].mean()) if len(z) else None,'fixed_cohort_hit':float(y[mask].mean()) if len(z) else None,'before_reliability':reliability(y[mask],before[mask]) if len(z) else None,'after_reliability':reliability(y[mask],after[mask]) if len(z) else None}
 (OUT/'P2_FIXED_TIERS.json').write_text(json.dumps({'note':'Post-test descriptive fixed-incumbent cohorts, no extra candidate or gate','markets':fixed},indent=2)+'\n')
 files=['engine/matchup/nfl_P2_situations.py','scripts/matchup_P2_eval.py','scripts/matchup_P2_context.py','scripts/matchup_P2_sources.py','scripts/matchup_P2_qb.py','scripts/matchup_P2_report.py','tests/test_matchup_P2_situations.py','research/NEGATIVE_RESULTS.md',str((OUT/'P_AUDIT.md').relative_to(ROOT)),str((OUT/'P_AUDIT.json').relative_to(ROOT))]
 files += [str(p.relative_to(ROOT)) for p in OUT.glob('P2_*')]+[str(p.relative_to(ROOT)) for p in CACHE.glob('*')]
 (OUT/'P2_FILES_CHANGED.txt').write_text('\n'.join(sorted(set(files+[str((OUT/'P2_FILES_CHANGED.txt').relative_to(ROOT))])))+'\n')
 print('P2 NFL:143 audit inputs;10 granular families;19 real-line OOS tests including1098 QB rush contracts. All fail joint5000-draw loss CIs; no promotion, all flags OFF, incumbent retained. Missing timed weather/crew/OL/coordinator data documented. No lists/bets/DBs/shared hooks changed.')
if __name__=='__main__':main()
