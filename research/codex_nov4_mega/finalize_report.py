"""Package captured evidence and write REPORT.md after validation completes."""
from pathlib import Path
from collections import Counter
from datetime import datetime
from zoneinfo import ZoneInfo
import sys,json,gzip,hashlib
sys.dont_write_bytecode=True
ROOT=Path('/workspace/master-betting');BASE=ROOT/'research/codex_nov4_mega';PT=ZoneInfo('America/Los_Angeles')
def read(p):return json.loads(Path(p).read_text())
def main():
 s=read(BASE/'selection.json');v=read(BASE/'validation.json');limits=read(BASE/'limits.json');props=read(BASE/'prop_audit.json')
 docs={t:read(ROOT/f'research/live_snipe/nov4/chosen_{t}.json') for t in ('MEGA_A','MEGA_B')}
 names={}
 for sport in ('nba','nhl','cbb','cfb','wbb'):
  for e in read(BASE/f'capture/espn_{sport}.json')['payload'].get('events',[]):
   for c in e['competitions'][0]['competitors']:
    team=c['team'];names[team['abbreviation']]=team['displayName']
 for a,b in [('NY','NYK'),('NO','NOP'),('SA','SAS'),('GS','GSW'),('UTAH','UTA')]:
  if a in names:names[b]=names[a]
 # Preserve the captured inputs without committing many duplicate raw JSONs.
 evidence_paths=['capture/collection.json','capture/markets.json','fresh_markets.json','capture/receipts.json','refresh_receipts.json',
   'model_inputs.json','cbb_predictions.json','capture/espn_nba.json','capture/espn_nhl.json','capture/espn_cbb.json',
   'capture/espn_cfb.json','capture/espn_wbb.json','capture/espn_nfl.json','capture/injuries_nba.json','capture/injuries_nhl.json',
   'cfb_audit.json','cbb_audit.json','prop_audit.json']
 payload={p:read(BASE/p) for p in evidence_paths}
 payload['openapi.yaml']=(BASE/'capture/openapi.yaml').read_text()
 with gzip.open(BASE/'evidence_bundle.json.gz','wt',encoding='utf-8') as f:json.dump(payload,f,allow_nan=False)
 source_paths=['research/codex_nov4_safe/build_safe.py','research/codex_nov4_safe/capture_safe.py','research/codex_nov4_safe/score_safe.py',
  'research/codex_nov4_kalshi/score.py','models/sport_priors/team_scores.py','research/catchup_recovery_2026_11_03/game_models.py',
  'research/overnight_nov3/cbb_round_4/evaluation/paper_calibration.json','research/cbb/score_kalshi.py',
  'research/overnight_nov3/cbb_round_4/absence_experiment.py','research/codex_allsports_2026-11-02/cfb_game_artifacts.json',
  'research/codex_allsports_2026-11-02/candidates_cfb_2026-11-04.json']
 (BASE/'source_hashes.json').write_text(json.dumps({p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in source_paths},indent=2)+'\n')
 stamp=datetime.fromisoformat(v['validated_at']).astimezone(PT).strftime('%B %d, %Y, %I:%M:%S %p PT')
 out=['# Nov 4 MEGA feasibility and review alternatives','',f'Validated {stamp}. **The requested 60–70 / 80–100 leg, 100x+ / 300x+ builds are INFEASIBLE under the model, price and correlation rules.** The two requested filenames contain smaller review alternatives in the exact SAFE50 document shape. They are not the requested mega parlays and are not recommendations to place small bets. No p floor was relaxed to manufacture a large ticket.','',
 '| File | Legs / games | Posted | Model product hit* | Dependence scenario* | Reference MIN_MULT (70%) | $1.50 gross at posted |',
 '|---|---:|---:|---:|---:|---:|---:|']
 for t,d in docs.items():
  q=s['tickets'][t];out.append(f"| [{t}](../live_snipe/nov4/chosen_{t}.json) | {q['legs']} / {q['games']} | {q['posted_multiplier']:.4f}x | {q['independent_model_hit']:.2%} | {q['residual_copula_scenario_hit']:.2%} | {q['suggested_MIN_MULT']:.2f}x | ${q['posted_gross_payout_before_fees']:.2f} |")
 out+=['', '*These are products/scenarios built from calibrated marginal model probabilities, not independently validated ticket hit probabilities. Numerical per-leg confidence does not establish that the full ticket is “super safe.” Gross payout is before fees and includes stake. No real maker quote was requested. Posted = 1 / product(YES asks); it is not an executable combo quote. Reference MIN_MULT values are supplied only to fulfill the research comparison; both tickets miss the intended big-payout task.', '',
 f"B strictly extends A, sharing all {s['shared_legs']} A legs. A retains only p ≥90%; B admits one additional NBA leg at p ≥85%. Every CBB leg is ≥92%. Every ask is ≤p. Maximum same-game count is {max(q['max_per_game'] for q in s['tickets'].values())}; actual earliest-game buffer was {min(x['buffer_minutes'] for x in v['tickets'].values()):.1f} minutes at validation.", '',
 f"The final pool contains {s['pool_size']} qualifying exact contracts, mostly alternate rungs on the same outcomes. With one rung per exposure, no ML+spread or total+team-total nesting, |same-game binary correlation|≤0.35, at most three legs per game and one per CBB game, the exhaustive per-game enumeration permits at most **{s['largest_nonredundant_count']} nonredundant legs**. The 90% pool permits at most {s['max_count_at_90']}. Even selecting the highest posted option in every game yields only **{s['maximum_posted_under_rules']:.4f}x**; this is an upper bound under these filters, not a firm quote. The chosen pair maximizes leg count, then the number of ≥90% legs, then payout. This prioritizes the user's probability preference over using extra 85–90% rungs for a few additional x.", '',
 '## Combo leg limit', '',
 'The current KXMVECROSSCATEGORY-R collection reports size_min=2 and size_max=0. The official schema describes the field as the total maximum but does not define the zero sentinel, and selected_markets has no maxItems bound. Therefore zero alone is not proof of an absolute unlimited maximum. A GET-only public multivariate-market sample contains an existing **101-leg combo with 101 unique markets** (and 72- and 61-leg examples), proving that 100 is possible. No finite absolute API cap was established. The task is constrained by the qualifying slate rather than a demonstrated cap below 100. See [limits.json](limits.json) for exact market tickers and the public sample URL. Per-event size_max limits are separately checked.', '',
 'Primary references: [collection endpoint](https://docs.kalshi.com/api-reference/multivariate/get-multivariate-event-collection), [creation schema](https://docs.kalshi.com/api-reference/multivariate/create-market-in-multivariate-event-collection), [OpenAPI specification](https://docs.kalshi.com/openapi.yaml). No creation request was sent to test a cap.', '',
 '## Coverage and probability provenance', '',
 f"Fresh capture: 10,476 markets / 443 events across NBA, NHL, CBB, WBB and CFB, plus an NFL schedule check. The final full-event refresh repriced 8,478 exact-model markets across 246 events, including earlier value exclusions. NBA and NHL ML, alternate spreads, totals and available team totals were evaluated alongside player ladders. The explicit PMF prop audit scored {props['scored']:,} rungs (PTS, REB, AST, 3PT, PRA and supported NHL points); {props['at85']} had calibrated p≥85%, but **zero** also passed ask≤p and the role screen. Protected variants were included. Kalshi's current combo collection supplies no NHL SOG event for tonight; a non-combinable or absent SOG contract was never invented. NHL goals/assists without a supported production PMF and partial-game game lines without an exact calibrated adapter were rejected rather than using odds or scaling a full-game forecast.", '',
 'NBA/NHL player p comes from the exact production PMF tail at the market floor_strike, transformed with Nov4 model-only Platt coefficients. No ask or bookmaker probability enters p. Injury, role, sample-size and minutes gates from the existing scorer remain. The market is only a value/disagreement check. NBA Platt coefficients are intercept 0.04668519896596942 and slope 0.477620065163863; raw 85% is only about 70.6% after calibration. Protected and unprotected duplicates never count as separate independent exposures.', '',
 'NBA/NHL game p uses joint-team-scores-recovery-v1 with paired historical residuals, exact integer settlement semantics and frozen 2024-season monotone CDF calibration. No market-implied fallback or market blend is present. These game-line artifacts are research_only: calibration at historical fixed lines does not certify the currently selected Kalshi tails, and this score model does not explicitly incorporate current injuries. Their numerical probabilities are research estimates, not proven trade safety.', '',
 'CBB uses the retained round-4 paper model: equal-weight margin, 60-day-decay total and the retained absence correction, with calibration trained only on completed seasons 2024–2026 for season 2027 forecasts. Both selected legs are ≥92%, one per game. Opening-week availability is unknown and selected-market edge remains unproven; CBB is explicitly paper-only. The prior v1 and current retained model were not mixed to pick whichever probability was larger. WBB has no supported independent calibrated model in this pipeline. CFB exact spread/total residual-CDF scoring evaluated 134 available contracts; none cleared 85% with value. There are no Nov4 NFL games to add.', '',
 'The final rerun recomputed game forecasts from shared current history; these differed materially from the earlier saved SAFE forecasts and reduced the admissible pool. The earlier 24/25-leg draft was superseded. Final JSONs and this report use only the last captured model/price evidence. Forecast means, exact probabilities and model hashes are retained for audit; no optimistic earlier forecast was preserved solely to recover leg count.', '',
 '## Dependence and compatibility', '',
 'Same-game probabilities use the existing SAFE builder residual copula with marginals recalibrated to each exact p. Positive or negative binary correlation above 0.35 in magnitude is excluded. Across-game multiplication is an assumption; common model error is not captured. There is no separately validated joint ticket model.', '',
 'The chosen documents have exactly prod_ask and legs at the root and carry the fields consumed by the unchanged refresh_keep.py and place_ab.py. Their required schema and exact YES probabilities were independently checked, including event collection limits, fresh asks, start times, nested overlap and correlation. Neither execution script was run. place_ab.py defaults to an additional 80%-of-posted acceptance rule, so an input MIN_MULT near 70% does not by itself lower that existing policy.', '',
 '## Exact leg lists', '']
 for t,d in docs.items():
  q=s['tickets'][t];out += [f"### {t}: {q['posted_multiplier']:.4f}x posted",'', '| PT start | Game / teams | YES leg | Calibrated p | Ask | Ticker |','|---|---|---|---:|---:|---|']
  for r in d['legs']:
   tm=datetime.fromisoformat(r['start_utc'].replace('Z','+00:00')).astimezone(PT).strftime('%-I:%M %p')
   if r['sport']=='cbb':teams=r['away_name']+' @ '+r['home_name']
   else:teams=' @ '.join(names.get(x,x) for x in r['game'].split(' @ '))
   out.append(f"| {tm} | {teams} | {r['leg']} | {r['p']:.2%} | {r['price']:.2%} | `{r['ticker']}` |")
  out+=['',f"Within-game Fréchet range, assuming games independent: {q['within_game_lower_assuming_independent_games']:.2%}–{q['within_game_upper_assuming_independent_games']:.2%}. Global dependence-free lower bound: {q['global_dependence_free_lower']:.2%}.",'']
 out+=['## Evidence and hard-rule audit','',
 'Derived code reuses/adapts codex_nov4_safe capture writer, exact scorer and build_safe dependence/option/exposure logic, and codex_nov4_kalshi exact-strike scoring. score_reused.py changes only its output destination, allowable ask range (0<ask<1 rather than the old 10–97 cent screen) and known Kalshi/ESPN team aliases; score_mega.py adds existing PMF families. No model was fitted or tuned to reach the payout target.', '',
 '[validation.json](validation.json), [selection.json](selection.json), [source_hashes.json](source_hashes.json), [model_hashes.json](model_hashes.json), [selected_market_evidence.json](selected_market_evidence.json), and the compressed evidence_bundle.json.gz preserve the review. The bundle contains both capture stages, GET receipts, model inputs, college predictions, exact prop/college exclusion audits and the official schema.', '',
 f"Only this task's research files and two new chosen files were written. No bets, orders, RFQs, accepts, combo creations, process restarts, pushes or protected-file writes were performed. {len(v['protected_changed_during_concurrent_runs'])} protected preexisting file hashes changed while concurrent runs were active; validation records those paths without attributing their changes to this task. Only explicitly enumerated task-owned files are included in the local commit."]
 (BASE/'REPORT.md').write_text('\n'.join(out)+'\n')
 print('REPORT written last;',len(out),'lines; bundle', (BASE/'evidence_bundle.json.gz').stat().st_size,flush=True)
if __name__=='__main__':main()
