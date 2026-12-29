"""Render C artifacts from fixed candidate results, preserving evidence and missingness."""
import sys,json,csv
from pathlib import Path
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'research/loop_runs/matchup_2026-10-30'

def pct(v):return 'NA' if v is None else f'{100*v:.2f}%'
def metric(g,k):return 'NA' if not g else f"{g[k+'_gain']:+.6f} [{g[k+'_ci'][0]:+.6f}, {g[k+'_ci'][1]:+.6f}]"
def coverage(v):return f"{v['n']}/{v['games']}/{len(v['dates'])}"
def evidence(file,needle):
 p=ROOT/file
 for i,l in enumerate(p.read_text().splitlines(),1):
  if needle in l:return f'{file}:{i}'
 raise ValueError((file,needle))


def main():
 x=json.loads((OUT/'C_RESULTS.json').read_text());venues=json.loads((OUT/'C_VENUE_COVERAGE.json').read_text());now=datetime.now(timezone.utc).isoformat()
 rel=['# Wave C saved-route reliability','', 'Historical presentation and raw panels are separate; routes overlap. Wilson95% is descriptive and ignores game correlation. These are real posted contracts, not pseudo lines. Yes/NOT require exact threshold/rules receipts; no certified DK/PP model panel is available.','', '| Route / sport | Stat | Side | Tier | n / games / PT dates | Mean saved p | Hit | Wilson95% |','|---|---|---|---|---|---|---|---|']
 dec=[]
 for panel,cells in x['reliability'].items():
  for cell,v in cells.items():
   stat,side,t=cell.split('|')
   if v['n']:
    ci=v['wilson95'];rel.append(f"| {panel.replace('|',' / ')} | {stat} | {side} | {t} | {coverage(v)} | {pct(v.get('mean_p'))} | {pct(v['hit'])} | {pct(ci[0])}–{pct(ci[1])} |")
   for b in v['reliability']:dec.append(dict(panel=panel,stat=stat,side=side,tier=t,phase='observed',**b))
 for lg in ('nba','nhl','nfl','cfb'):
  if not x['sports_coverage'][lg]['n']:rel.append(f'| none / {lg} | ALL | More/Less/Yes/NOT | all | 0/0/0 | NA | NA | NA |')
 (OUT/'C_RELIABILITY.md').write_text('\n'.join(rel)+'\n')
 for panel,v in x['candidates'].items():
  for side,sv in v['by_side'].items():
   for phase in ('before','after'):
    for b in sv[phase]['reliability']:dec.append(dict(panel=panel,stat='ALL',side=side,tier='ALL',phase=phase,**b))
 with (OUT/'C_DECILES.csv').open('w') as f:
  w=csv.DictWriter(f,fieldnames=['panel','stat','side','tier','phase','decile','n','model','hit','wilson95']);w.writeheader();w.writerows(dec)
 summ=['# Wave C — calibration and market structure','',f'Generated {now}. **NO PROMOTION. All four flags remain default OFF; incumbent probabilities and selectors unchanged.**','', 'Built nine fixed candidate families: hierarchical residual pooling, tail-only pooling, cell tail cap, monotone identity-prior beta calibration, recency pooling, exact two-sided no-vig consensus residual, sport stacking, stat-pooled stacking, and sharp/soft residual. Fits use strictly earlier PT dates and grades published before the earliest test capture. 5,000 paired whole-game draws, seed103031. Seven leakage/quote/default/bootstrap tests accompany the build.','', 'The comparable current-live incumbent remains uncertified on these archived contracts. Results below compare each saved route with its frozen historical presentation estimator, not a replay of current artifacts. NHL Oct31 split-TOI repair and NFL recipe/issuance changes prevent treating old receipts as current. No favorable diagnostic can override that blocker. H isotonic was not rerun.','', 'NBA Less85+ overconfidence is confirmed in the full saved raw panel: 93 legs /21 games /4 PT dates, mean92.73%, hit81.72%, Wilson72.66–88.26%. Saved presentation differs:78 legs, mean93.11%, hit79.49%, Wilson69.25–86.96%. These are overlapping panels. Crucially, the eligible presentation OOS tail is only26 legs /8 games /2 dates, mean92.49%, hit92.31%; correcting the full-panel overconfidence does not automatically improve this small later cohort. Beta lowers its mean to88.75% and worsens LL by.015154 (gain CI[-.047012,+.003284]). This is a reason to gather fresh receipts rather than impose a retrospective tail cap.','', 'Positive gains mean incumbent loss minus candidate loss. Every primary candidate fails at least one mandatory tier/selection gate; no candidate clears85+ support across the required cohorts. Overall gains are useful research screens, not evidence that85% legs are safe. NBA/NHL market blends show useful overall score improvements but top10 intervals admit harm. NFL has76 model-source pick contracts and no eligible100-row/10-game training fold; CFB has zero saved current-model contracts. Both remain blocked under the same standard.','', '| Item | n rows/games/PT dates | Brier gain95% CI | LL gain95% CI | ECE More before→after; Less before→after | Hit by incumbent tier60–70 /70–85 /85+, before→after (n) | Decision |','|---|---|---|---|---|---|---|']
 modes=('cell','tail','cap','beta','recency','consensus','stack','stack_stat','sharp_soft')
 for lg in ('nba','nhl','nfl','cfb'):
  for mode in modes:
   v=x['candidates'].get('pick_log|'+lg+'|'+mode)
   if not v:
    summ.append(f'| {lg} / {mode} | 0/0/0 | NA | NA | NA | NA | blocked-no-data |');continue
   ec='; '.join(s+': '+pct(v['by_side'][s]['before']['ece'])+'→'+pct(v['by_side'][s]['after']['ece']) for s in ('over','under'))
   hits='; '.join(t+': '+pct(v['tiers'][t]['before']['hit'])+'→'+pct(v['tiers'][t]['after']['hit'])+f" (n{v['tiers'][t]['before']['n']})" for t in ('60-70','70-85','85+'))
   summ.append(f"| {lg} / {mode} | {coverage(v['before'])} | {metric(v['gain'],'brier')} | {metric(v['gain'],'logloss')} | {ec} | {hits} | {'tested-failed' if v['before']['n'] else 'blocked-no-fit'}; retain incumbent |")
 summ+=['','Hit rates in the main table use the same incumbent-tier contracts: recalibration changes probabilities, not their realized results. Rebucketed candidate-tier hit rates/counts are in C_RESULTS.json → candidate_tiers. Per-stat/side/tier paired scores and More/Less before/after deciles are also retained there; C_RELIABILITY.md supplies observed Wilson tables and C_DECILES.csv supplies aggregate deciles. Raw/forecast/list routes are separate supplemental diagnostics, not extra independent trials.','', '| Candidate / sport | More top10 hit Δ95% CI | Less top10 hit Δ95% CI |','|---|---|---|']
 for lg in ('nba','nhl'):
  for mode in modes:
   v=x['candidates']['pick_log|'+lg+'|'+mode];vals=[]
   for side in ('over','under'):
    s=v['by_side'][side]['top10'];ci=s['hit_ci'];vals.append('NA' if ci is None else pct(s['hit_delta'])+f' [{pct(ci[0])}, {pct(ci[1])}]')
   summ.append(f"| {lg}/{mode} | {vals[0]} | {vals[1]} |")
 summ+=['', 'Top10 ranks exact contracts per route/sport/side/date on the same eligible graded pool. These are diagnostic ranks, not executable one-player/one-game slips or the full ungraded admission universe. Unchanged rank memberships produce zero realized-hit change; negative lower bounds fail noninferiority.','', '| Sport | Saved model rows | As-of Kalshi match | As-of Dabble match | Both | DK Predictions / PrizePicks |','|---|---|---|---|---|---|']
 for lg,v in venues['coverage'].items():summ.append(f"| {lg} | {v['model_rows']} | {v['kalshi']} | {v['dabble']} | {v['both']} | {v['dk']}/{v['prizepicks']} |")
 summ+=['','Cross-venue matches are coverage only. Kalshi bid/ask midpoint is neither executable ask nor book no-vig. Dabble fixed strikes do not imply marginal50% odds. Captures on Oct29–30 do not create fresh model/grade pairs; pick-log terminal model contracts stopOct29 at extraction, while separate forecast panels include completedOct30 games. DK/PP remain missing. No authenticated or network calls were made.','', 'C_DISAGREEMENT.md/.json reports preregistered relative agreement and a strict direction-disagreement descriptive panel by sport/side/tier, with Wilson and clustered intervals. The strict signal has only7 NBA rows total (1 More60–70,3 Less60–70,1 Less70–85,2 Less85+) and zero NHL/NFL/CFB rows. Tiny-group intervals condition on nonempty bootstrap groups; no stable sharp-soft selection effect is established. Regime-by-calendar-week diagnostics are in C_RESULTS.json. NBA/NHL saved pick panels contain only four PT dates across two calendar bins; NFL only two dates. This cannot identify a stable early-season drift process. Recency3-day versus30-day was fixed in advance, not selected by test outcomes.','', 'Verification: initial full suite1866passed,1skipped,58subtests in93.00s. Final full suite1913passed,1skipped,58subtests in140.94s (C_PYTEST_final.log). Own targeted7passed in.77s (C_PYTEST_targeted.log). Processes stayed below800MB (evaluation observed~252MB); OPENBLAS_NUM_THREADS=1.','', 'Ownership: only new C source/test/research files. No runtime hooks installed, frozen lists/real bets/database rows/routines untouched by C. Shared negative-result append text is in C_NEGATIVE_ENTRIES.txt because the C addendum permits only new files. No PROMOTED changelog entry is appropriate. C_SHARED_HOOK.diff explicitly records that no hook qualifies.','', 'Incomplete: certified current-live comparator; post-Oct30 independent graded validation; sufficient85+ cell support; executable sharp-versus-soft line study; native DK/PP joins; precise final-publication receipts. These prevent a claim of task-wide predictive closure.']
 (OUT/'C_SUMMARY.md').write_text('\n'.join(summ)+'\n')
 neg=['2026-10-30 PT — Wave C calibration/market structure: NO PROMOTION. Dated append text for research/NEGATIVE_RESULTS.md; not applied because C may create only new files.']
 for lg in ('nba','nhl','nfl'):
  for mode in modes:
   v=x['candidates']['pick_log|'+lg+'|'+mode]
   neg.append(f"2026-10-30 PT | {lg} saved presentation | {mode} | n/g/d={coverage(v['before'])}; Brier gain {metric(v['gain'],'brier')}; LL gain {metric(v['gain'],'logloss')}; 5000 game draws;85+ gate={v['tiers']['85+']['score_pass']}; current-live parity unverified | NOT PROMOTED; incumbent kept; flagsOFF.")
 neg.append('2026-10-30 PT | CFB | all nine calibration/market candidates | 0 current-model saved graded contracts,0 OOS fits | BLOCKED, no probability or selector changed.')
 (OUT/'C_NEGATIVE_ENTRIES.txt').write_text('\n'.join(neg)+'\n')
 (OUT/'C_SHARED_HOOK.diff').write_text('# No qualifying promotion: no runtime/list hook proposed or applied.\n# All C flags default OFF. Existing injury and LEG_FLOOR_GUARD remain unchanged.\n# Any future accepted transform must use slate_date>=2026-10-31, preserve model_incumbent,\n# attach fit-date/grade-cutoff/artifact receipts, and provide a default-ON kill switch.\n')
 print('C: nine candidate families; no promotion. NBA Less raw85+ rated92.73%, hit81.72% (n93). NFL/CFB current-model support insufficient. Artifacts:',OUT)

if __name__=='__main__':main()
