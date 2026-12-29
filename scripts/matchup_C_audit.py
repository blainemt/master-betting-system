"""Sport-equal calibration/market input audit; each evidence pointer is resolved from source."""
import sys,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'research/loop_runs/matchup_2026-10-30'
sys.path.insert(0,str(ROOT/'scripts'))
from matchup_C_report import evidence

def main():
 x=json.loads((OUT/'C_RESULTS.json').read_text());rows=[]
 # Every sport receives every calibration/market row; status describes serving, not feature usefulness.
 specs=[
 ('Exact selected outcome probability / More-Less orientation','basic','live','engine/leg_floor.py','def probability','Model fields only; price never substituted.'),
 ('Source-model versus market-proxy provenance','basic','live','scripts/model_reliability.py','def model_source','Only certified model-source rows retained.'),
 ('Event identity and scheduled pregame cutoff','basic','research','scripts/matchup_C_collect.py','if not start or not capture','Pregame capture<start; missing start rejected.'),
 ('PT slate date rather than UTC date','basic','research','scripts/matchup_C_collect.py','astimezone(PT)','PT game date used for every fit.'),
 ('Binary grade, void and push exclusion','basic','research','scripts/matchup_C_collect.py','rows=[r for r in unique.values()','Terminal binary contracts only; not all captured rows qualify.'),
 ('Snapshot void correction by row key','basic','research','scripts/matchup_C_collect.py','voids=','Read-only list_row_voids row-key exclusions; no snapshot rewritten.'),
 ('Earliest exact contract deduplication','basic','research','scripts/matchup_C_collect.py','unique={}','Route/player/event/stat/strike/side dedup; distinct routes overlap.'),
 ('Current-live historical probability parity','basic','blocked','research/loop_runs/gap_register_2026-10-30/H_SUMMARY.md','Current-live identity','Saved estimator is not certified current-live; mandatory promotion blocker.'),
 ('Raw / calibrated presentation separation','basic','live','engine/cal_blend.py','Raw stored model_prob','No pooling raw and presentation panels.'),
 ('Strict integer Under / push treatment','basic','live','models/registry.py','def prop_side_prob','Existing Oct31 correctness fix; C does not alter.'),
 ('Injury and participation gates','basic','live','engine/tail_runtime.py','def play_prob','Existing live gate; C does not change injury availability.'),
 ('Platform-specific leg floor','basic','live','engine/leg_floor.py','def leg_floor','Existing LEG_FLOOR_GUARD remains on; calibrated85% is not established by a floor.'),
 ('Model version / transformation receipt','advanced','live','models/v2/runtime.py','model_incumbent','Additive H/M receipts exist prospectively; historical coverage incomplete.'),
 ('Exact strike two-sided no-vig normalization','advanced','research','engine/matchup/calib_cells.py','def consensus','American odds normalized within book; half strikes only, matching timestamps.'),
 ('Multi-book consensus and residual edge','advanced','consensus','engine/matchup/calib_cells.py','def blend_predict','Actual distinct book labels; median; earlier-date convex residual weight. No independent ownership claim.'),
 ('Same-line stale/future quote rejection','advanced','research','engine/matchup/calib_cells.py','age=','Quotes<=capture and<=6h old; no later books joined.'),
 ('Source sharpness versus assumed book label','advanced','blocked','research/loop_runs/matchup_2026-10-30/C_PREREG.md','sharp proxy','Pinnacle/FanDuel is preregistered proxy, not empirically proven sharpness.'),
 ('Sharp-soft agreement interaction','advanced','sharp_soft','scripts/matchup_C_evaluate.py','def agree','Earlier residual by agreement; labels kept honest.'),
 ('Dabble exact fixed line / side availability','advanced','research','scripts/matchup_C_venues.py','bysoft=','PT date/player/line/stat join rejects ambiguous games; does not infer odds from payout.'),
 ('Kalshi exact Yes N+ / NOT threshold bridge','advanced','research','scripts/matchup_C_venues.py',"q['line']!=q['threshold']-.5",'Requires retained explicit threshold and start; strict >half maps to >=integer.'),
 ('Kalshi bid/ask versus midpoint versus executable price','advanced','research','scripts/matchup_C_venues.py',"b,a=q['yes_bid']",'Midpoint diagnostic only; no fills, fee or liquidity assumption.'),
 ('DK Predictions native Yes-only rules and grades','advanced','blocked','research/loop_runs/gap_register_2026-10-30/R_SUMMARY.md','DK Predictions','No retained native current-model/grade/rules join; sportsbook DK is not Predictions.'),
 ('PrizePicks native variants / allowed sides / multipliers','advanced','blocked','research/loop_runs/gap_register_2026-10-30/K_SUMMARY.md','PrizePicks projections','No retained native current-model/grade join; fixed payouts not marginal odds.'),
 ('Line movement / steam as-of history','advanced','blocked','research/loop_runs/gap_register_2026-10-30/K_SUMMARY.md','Closing observations','Capture exists, but no C certified same-model full movement residual panel; future close cannot be pregame feature.'),
 ('Closing line value / raw no-vig reference','advanced','research','data/iteration/CHANGELOG.md','Corrected CLV','Prior correction separates raw market_nv from shrunk references; C does not reuse close as predictive input.'),
 ('Platform break-even / fees and joint payout','advanced','research','research/loop_runs/gap_register_2026-10-30/I_SUMMARY.md','exact paper payout','Prior exact paper payout; no executable entry EV validation; Hedge16 marginal threshold insufficient.'),
 ('Unconditional versus participation-conditional probability','advanced','live','engine/tail_runtime.py','def adjust','Existing participation transform; saved routes can differ; receipt parity required.'),
 ('Stat x side x tier calibration','super-advanced','research','scripts/matchup_C_evaluate.py','reliability[label]','Wilson tables, deciles,60-70/70-85/85+; sparse cells explicit.'),
 ('Partial pooling sport -> stat -> side -> tier','super-advanced','cell','engine/matchup/calib_cells.py','def pooled_residual','Explicit priors200/100/75/50,30-day half-life, bounded residual.'),
 ('Tail-only hierarchical shrink70+','super-advanced','tail','engine/matchup/calib_cells.py',"mode == 'tail'",'Keeps lower forecasts unchanged; affected-tier gate remains required.'),
 ('Cell-specific85+ cap','super-advanced','cap','engine/matchup/calib_cells.py',"mode == 'cap'",'Earlier-date shrunk tier-hit cap; no universal85% certainty claim.'),
 ('Monotone identity-prior beta calibration','super-advanced','beta','engine/matchup/calib_cells.py','def beta_fit','Ridge50 identity prior, nonnegative slopes, stat/side shrink100.'),
 ('Isotonic monotone pooling, prior H evidence','super-advanced','prior_failed','research/loop_runs/gap_register_2026-10-30/H_SUMMARY.md','isotonic','Prior pooled isotonic failed; not repeated or promoted.'),
 ('Rolling-origin fit and grade embargo','super-advanced','research','engine/matchup/calib_cells.py','def earlier','Training PT date strictly earlier and grade timestamp<test capture; tested against future-label mutations.'),
 ('Grade publication versus final-event publication','super-advanced','blocked','scripts/matchup_C_collect.py','game_complete=','Final completion checked at extraction; historical completed-at publication receipts not fully retained. No executable-forward claim.'),
 ('Time decay / effective sample size prior','super-advanced','research','engine/matchup/calib_cells.py','def decay','Fixed30-day half-life; effective weight drives shrinkage.'),
 ('Recency3-day regime recalibration','super-advanced','recency','engine/matchup/calib_cells.py',"3 if mode == 'recency'",'Calendar-week diagnostics cannot identify early-season causality.'),
 ('Week-of-season drift / regime detection','super-advanced','research','scripts/matchup_C_evaluate.py','anchors=','Calendar proxy anchors; few weeks, no verified opener adjustment.'),
 ('Sport-level OOS convex stacking','super-advanced','stack','engine/matchup/calib_cells.py','def blend_predict','Saved presentation/raw/market reference on same row; fallback fair_prob is not certified no-vig.'),
 ('Stat-partial-pooling convex stacking','super-advanced','stack_stat','engine/matchup/calib_cells.py','def stat_blend_predict','Earlier sport/stat grid,100-weight prior toward sport weights; exposed extension, no fresh blind holdout.'),
 ('Current tail-runtime component issuance history','super-advanced','blocked','engine/tail_runtime.py','def calibrate_over','Current map cannot be applied retrospectively without original fit/issue receipts.'),
 ('Game-cluster paired Brier AND log-loss intervals','super-advanced','research','research/loop_runs/gap_register_2026-10-30/h_calibration.py','def paired','5000 whole-game draws; fixed C seed103031; clusters include all correlated contract rows.'),
 ('More/Less ECE and decile reliability','super-advanced','research','scripts/matchup_C_report.py','C_DECILES.csv','Before/after deciles retained; ECE not a proper score or promotion substitute.'),
 ('85+ and70-85 affected cohort gates','super-advanced','research','scripts/matchup_C_evaluate.py',"result['gate_pass']",'Both proper-score lower bounds>0 in each required tier; empty tier fails.'),
 ('Top-N realized hit noninferiority','super-advanced','research','research/loop_runs/gap_register_2026-10-30/h_calibration.py','def selection','Top10 per sport/side/route/date; CI admits harm for many transforms. Not executable slip construction.'),
 ('Same-game dependence and cross-side duplicate accounting','super-advanced','research','research/loop_runs/gap_register_2026-10-30/H_SUMMARY.md','Same-game handoff','Prior dependence diagnostic, not joint pricing; routes and nested ladder strikes not independent.'),
 ('Venue disagreement on actual soft-platform line','super-advanced','blocked','scripts/matchup_C_venues.py','Cross-venue coverage' if False else 'Read-only exact-contract','Coverage matched, but no preregistered powered executable sharp-soft selector trial; actual DK/PP absent.'),
 ('Frozen prospectively unseen current-incumbent holdout','super-advanced','blocked','research/loop_runs/matchup_2026-10-30/C_PREREG.md','exposed historical','Prior outcomes exposed; newly built candidates remain research.'),
 ('Default-off candidate flags and future-only hook','super-advanced','research','engine/matchup/calib_cells.py','FLAGS =','All four flagsOFF; no hook promoted or list regenerated.'),
 ('Kill-switch / model_incumbent preservation on promotion','super-advanced','blocked','research/loop_runs/matchup_2026-10-30/C_SHARED_HOOK.diff','No qualifying promotion','No qualifying promotion; exact hook deliberately absent. Future boundary>=Oct31 required.'),
 ]
 for lg in ('nba','nhl','nfl','cfb'):
  for name,level,kind,file,needle,note in specs:
   status={'live':'present-live','research':'present-research-only','blocked':'blocked-no-data','prior_failed':'tested-failed'}.get(kind)
   result=note
   if kind in ('cell','tail','cap','beta','recency','consensus','stack','stack_stat','sharp_soft'):
    v=x['candidates'].get(f'pick_log|{lg}|{kind}')
    status='tested-failed' if v and v['before']['n'] else 'blocked-no-data'
    result+=f" OOS n={v['before']['n'] if v else 0}; NO PROMOTION. See C_RESULTS.json pick_log/{lg}/{kind}."
   if lg=='cfb' and kind=='live':status='absent';result+=' No current CFB model-serving path certified; general engine capability is not sport coverage.'
   if lg in ('nfl','cfb') and kind=='research':result+=' Sparse/absent graded model cohort; capability does not constitute sport validation.'
   rows.append(dict(sport=lg,input=name,level=level,status=status,evidence=evidence(file,needle),test_result=result,data_availability='Cached local source/DB only; zero network calls. Missing as-of/native/graded coverage stays blocked.'))
 (OUT/'C_AUDIT.json').write_text(json.dumps(dict(scope='Calibration and market structure wave C; sport matchup covariates belong to N/O/P/Q/E/G and are not silently certified here.',rows=rows),indent=2)+'\n')
 lines=['# Wave C calibration and market-structure audit','',f'{len(rows)} rows, {len(specs)} identical input checks per sport. Status describes serving or evidence availability, not proven betting value. This wave owns calibration/market structure; granular matchup covariates remain with N/O/P/Q/E/G. No earlier generic form/opponent recipe repeated. All cited file:line pointers resolved from actual files.','']
 for lg in ('nba','nhl','nfl','cfb'):
  lines+=['## '+lg.upper(),'', '| Input | Level | Status | File:line evidence | Test result |','|---|---|---|---|---|']
  for r in rows:
   if r['sport']==lg:lines.append('| '+' | '.join(str(r[k]).replace('|','/') for k in ('input','level','status','evidence','test_result'))+' |')
  lines.append('')
 (OUT/'C_AUDIT.md').write_text('\n'.join(lines)+'\n')
 print('C audit:',len(rows),'rows')
if __name__=='__main__':main()
