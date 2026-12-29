"""Render N evidence, complete NBA table-stakes audit, reliability and decision report."""
import json
import os
import re
from pathlib import Path
from collections import Counter

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'research/loop_runs/matchup_2026-10-30'


def evidence(path,needle):
    lines=(ROOT/path).read_text().splitlines()
    for i,line in enumerate(lines,1):
        if needle in line:return f'{path}:{i}'
    raise ValueError((path,needle))


def fmt(x):return 'NA' if x is None else f'{x:.6f}'


def ci(p,metric):
    interval=p.get(metric+'_ci')
    return f"{p[metric+'_gain']:+.6f} ["+', '.join(f'{v:+.6f}' for v in interval)+']' if interval else f"{p.get(metric+'_gain',0):+.6f} [CI not estimable]"


def tiers(panel):
    if not panel:return 'NA'
    out=[]
    for name in ('60_70','70_85','85_plus'):
        a=panel['before']['tiers'][name];b=panel['after']['tiers'][name]
        out.append(f"{name}: {a['n']}/{fmt(a['hit'])} → {b['n']}/{fmt(b['hit'])}")
    return '; '.join(out)


def audit(results):
    feature=evidence('models/v2/nba/features.py','f=dict(history_n')
    minutes=evidence('models/v2/nba/features.py','for size in (3,5,10,25)')
    rate=evidence('models/v2/nba/features.py',"usage=sum(r['fga']")
    dvp=evidence('models/v2/nba/features.py',"defense=self.defense")
    v3=evidence('models/v2/nba/v3_features.py',"f['travel_km']")
    selected=evidence('models/v2/nba/predict_daily.py','means=predict')
    injury=evidence('engine/injury_gate.py','fresh = bool')
    bench=evidence('models/v2/nba/v3_features.py',"role=int(f['starter_rate']")
    out=evidence('models/v2/nba/v3_features.py',"missing=candidates")
    blow=evidence('engine/blowout.py','MINUTES_ADJUSTMENT_ENABLED = False')
    live=evidence('models/v2/nba/predict_daily.py',"prepare_daily('nba'")
    vac=evidence('models/lab/vacated.py','def runtime_block')
    new='engine/matchup/nba_granular.py'
    core=evidence(new,'class State:')
    source=evidence('scripts/matchup_N_sources.py',"robots='https://official")
    rows=[]
    def add(name,level,status,ev,data,note,group=None):
        test='Not independently tested in N; '+note
        if group:
            p=results[group]['panels'].get('pick_log_raw/recipe/all',{})
            test=(f"N {group}: {p.get('n',0)} rows/{p.get('games',0)} games/{len(p.get('dates',[]))} PT dates; Brier {ci(p,'brier')}; LL {ci(p,'logloss')}; NOT PROMOTED. "+note) if p else 'N test unavailable; '+note
        rows.append(dict(input=name,level=level,status=status,evidence=ev,data_availability=data,test_result=test,candidate=group))
    cached='Cached ESPN regular-season box/schedule; free public endpoint; no paid call.'
    absent='No verified selected live feature; new timestamped collection needed. Public availability does not imply cached historical coverage.'
    blocked='Not retained with verified pregame publication time; cannot use final target-game box/PBP.'
    prior='Prior B/H failure retained; no generic recipe repeated.'
    # BASIC: ordinary information a bettor needs before thinking about an edge.
    for name,ev,note in [
        ('Event/player identity, team and scheduled opponent',feature,'Latest prior team required; first-game trades remain excluded.'),
        ('Home/away and regular-season/exhibition identity',feature,'Canonical franchise1–30 and Cup-championship guards used.'),
        ('Prior appearances and small-sample history count',feature,'Historical count is not current participation confirmation.'),
        ('Season and recent PTS/REB/AST/3PM production',minutes,'Present for four single-stat artifacts; not a new form bump.'),
        ('Recent minutes trend L3/L5/L10/L25',minutes,'Selected four-stat GLMs use these columns.'),
        ('Prior starter/bench role and role changes',feature,'Historical role only; current lineup uncertainty remains.'),
        ('Own team pace',feature,'Selected four-stat features; PRA chain has no independent pace feature.'),
        ('Opponent pace',feature,'Both team paces present in single-stat GLMs.'),
        ('Home/away context',feature,'Home advantage selected for single stats.'),
        ('Rest days and back-to-back',feature,'Player-appearance rest can differ from team schedule rest.'),
        ('Broad opponent defense by G/F/C',dvp,'Selected four-stat GLMs; PRA selected chain does not use DvP.'),
        ('Historical player usage share',rate,'Box FGA+.44FTA+TO denominator; not actual possession tracking.'),
        ('Conditional count distribution/dispersion',selected,'Native NB or empirical residual; PRA uses joint sum.'),
    ]:add(name,'basic','present-live',ev,cached,note)
    add('Current injury availability gate','basic','present-live',injury,'Current status snapshots/public official reports; freshness gate.','Gate unchanged; unknown status semantics remain route-specific.')
    add('Confirmed starting lineup / pregame starter filter','basic','present-live',evidence('engine/parlay_rules.py',"starter=1"),'Cached lineup_snapshot has timestamps; only selected routes enforce.','Filter is not a full minutes redistribution model.')
    add('Market spread and total as pregame context','basic','present-live',evidence('engine/blowout.py','def cached'),'snapshots.db pregame game lines, read-only; free cached data.','Live risk annotation exists; it does not enter all selected prop means.')
    add('Implied team total feeding the prop mean','basic','tested-failed',evidence('research/loop_runs/form_audit_2026-10-30/b_features.py',"lines['total']-spread"),'Game lines only October2026; earlier fitted-line coverage sparse.',prior+' B daily-line points loss improvement did not pass ranking gate.')
    add('Home spread sign in implied totals','basic','present-research-only',evidence(new,'def implied_total'),cached,'N tests verify home -8/230 gives119, away111. No implied-total coefficient shipped.')
    add('Blowout risk annotation','basic','present-live',evidence('engine/blowout.py','def risk'),cached,'Spread/total-based risk gate present; not validated minute-tail model.')
    add('Blowout-specific minute reduction and garbage-time gain','basic','tested-failed',blow,blocked,prior+' MINUTES_ADJUSTMENT_ENABLED remains False.')
    add('Exact strike/More/Less/integer push semantics','basic','present-live',evidence('models/v2/runtime.py','def probabilities'),'Posted contracts in pick_log/list rows/captures.','N conditions integer push in both arms; grade conflicts excluded.')
    add('Actual venue payout and fee rules','basic','present-live',evidence('engine/leg_floor.py','def leg_floor'),'Dabble/DK/Kalshi/PP math paths; actual adjusted-entry terms sometimes absent.','Guard unchanged. Marginal probability does not establish ticket EV.')
    add('Opponent H2H player history','basic','present-research-only',evidence(new,'self.matchups ='),'Historical box identities cached; raw H2H confounded/sparse.','N uses earlier opponent archetypes, not a noisy unconditional H2H bump.','archetype_history')
    add('Minutes restriction after injury return','basic','blocked-no-data',injury,blocked,'Availability is not a numeric cap; no declared cap archive.')
    add('Load management / planned rest announcements','basic','blocked-no-data',injury,blocked,'Historical absence patterns do not prove a future rest decision.')
    add('Travel distance / previous venue','basic','present-live',v3,cached,'Existing v3 city-distance feature; N adds schedule interaction.','schedule_interaction')
    add('Eastward time-zone crossings','basic','present-live',v3,cached,'Existing standard-offset map; N longitude proxy labelled, not exact DST zones.','schedule_interaction')
    add('3-in-4 team schedule density','basic','present-live',v3,cached,'Existing v3 visit history; N uses prior team games.','schedule_interaction')
    add('4-in-6 team schedule density','basic','tested-failed',evidence(new,'dense4 ='),cached,'New N feature stays OFF.','schedule_interaction')
    add('Altitude DEN/UTA and arrival acclimation','basic','tested-failed',evidence(new,'altitude ='),cached,'N altitude-arrival indicator; no claimed oxygen/arrival-time measurements.','schedule_interaction')
    # ADVANCED: exposures, opportunities and actual matchup mechanisms.
    for stat in ('PTS','REB','AST','3PM','PRA'):
        add(f'Opponent {stat} allowed by prior position × starter × offensive role','advanced','tested-failed',evidence(new,'broad = self.defense'),cached,'No invented PG/SG labels where source supplies only G/F/C.','role_defense')
        statkey={'PTS':'points','REB':'rebounds','AST':'assists','3PM':'threes','PRA':'pra'}[stat]
        sp=results['role_defense']['panels'].get('pick_log_raw/recipe/'+statkey)
        if sp:rows[-1]['test_result']+=f" Actual {stat} affected panel: {sp['n']} rows/{sp['games']} games/{len(sp['dates'])} dates; Brier {ci(sp,'brier')}; LL {ci(sp,'logloss')}."
    add('PG/SG/SF/PF/C exact defensive splits','advanced','blocked-no-data',evidence('scripts/matchup_N_run.py',"source_position=pos"),'Mixed source positions; most historical rows are only G/F/C.','Need timestamped player role mapping; do not silently manufacture five positions.')
    add('Defense adjusted for faced-player offensive talent','advanced','tested-failed',evidence(new,'expected=(p['),cached,'Observed production divided by prior rate × historical exposure.','role_defense')
    add('Decayed defensive sample and explicit hierarchical shrinkage','advanced','tested-failed',evidence(new,'b = (broad'),cached,'Half-life45 days,2400-minute parent/role priors.','role_defense')
    add('Player versus pace/3PA/FT/block archetype','advanced','tested-failed',evidence(new,'arch ='),cached,'Joint archetypes defined before historical matchup.','archetype_history')
    add('Rim protector interaction via opponent blocks proxy','advanced','tested-failed',evidence(new,"float(p['role']=='interior')"),cached,'Block rate is a proxy; not actual rim contests.','style_interaction')
    add('Switch-heavy/drop/zone defensive scheme','advanced','blocked-no-data',core,'No verified cached scheme labels. Public film/manual tags possible; specialist data may be paid.','Box blocks cannot establish scheme coverage.')
    add('Primary defender quality, assignment and size mismatch','advanced','blocked-no-data',core,absent,'Need pregame assignment probability plus historical defended possessions; team DvP is not a substitute.')
    add('FT attempt rate versus opponent FT allowance','advanced','tested-failed',evidence(new,'ft_mix ='),cached,'Rate interaction, not generic team scoring bump.','style_interaction')
    add('3PA volume versus opponent allowed 3PA','advanced','tested-failed',evidence(new,'three_mix ='),cached,'Three mix uses prior player attempts.','style_interaction')
    add('Rebound opportunity: opponent FG misses per possession','advanced','tested-failed',evidence(new,'rebound ='),cached,'Miss opportunities × own prior rebound-rate proxy.','opportunity')
    add('Team rebound share and positional competition','advanced','present-research-only',evidence(new,'rebound ='),cached,'Prior rate proxy available; exact contested rebound chances absent.','opportunity')
    add('Assist opportunity: teammate/team shooting','advanced','tested-failed',evidence(new,'assist ='),cached,'Own team prior FG% proxy; no invented potential-assist counts.','opportunity')
    add('Both-team pace × player opportunity interaction','advanced','tested-failed',evidence(new,"pace = (own['pace']"),cached,'Pace is integrated with rate and opportunity.','opportunity')
    add('Potential assists / passes / touches / time of possession','advanced','blocked-no-data',core,'nba_tracking has nine dated partial Passing/Possessions/Rebounding files plus unavailable receipts; not dense game-level as-of data.','W56 failure/availability evidence retained; no aggregate-to-game leakage.')
    add('Rebound chances / contested and uncontested boards','advanced','blocked-no-data',core,'Partial tracking snapshots; no complete prior-game panel.','Do not substitute realized target rebounds.')
    add('Foul frequency and opponent FT pressure','advanced','tested-failed',evidence(new,"p['foul']/.075"),cached,'Short minutes are labelled a proxy, not attributed automatically to foul trouble.','foul_exposure')
    add('Conditional starter/bench minutes distribution','advanced','tested-failed',evidence(new,'cond = []'),cached,'Ten-game conditional-minute prior; explicit short-minute mixture.','rotation_distribution')
    add('Minutes variance and short-exposure tail','advanced','tested-failed',evidence(new,"short = (sum"),cached,'Tail integral tested separately; no point estimate-only claim.','minutes_mixture')
    add('Return gap × exposure variance','advanced','tested-failed',evidence(new,"min(1,p['gap']/14)"),cached,'Calendar gap proxy includes offseason; not confirmed injury restriction.','rotation_distribution')
    add('Confirmed teammate OUT redistribution','advanced','tested-failed',vac,'Archived injury reports available in October; prior generic B injury feature failed.','Live v3 SENSITIVE features not in selected columns; runtime vacated policy can block. No target DNP substitution.')
    add('Same-role/creator/interior-specific teammate OUT interactions','advanced','tested-failed',evidence('engine/matchup/nba_rotation.py','labels='),'39512 publication-time prior injury rows plus current snapshots; exact report-asof join.','Explicit creator/interior/same-role context, not target DNP.','announced_role_out')
    add('Trade/new-team rotation reset','advanced','tested-failed',evidence('research/loop_runs/form_audit_2026-10-30/b_features.py',"old_fraction="),cached,prior+' New first-game team membership unavailable from prior boxes alone.')
    add('Coach substitution/closing-rotation patterns','advanced','blocked-no-data',evidence('engine/matchup/nba_pbp.py','def q1_stints'),'Cached PBP supports partial historical reconstruction; no validated full-period lineup state or coach-change archive.','1Q reconstruction is not full-game rotation forecasting.')
    add('Referee crew assignments before tip','advanced','blocked-no-data',source,'Official robots allowed; assignment page cached free; final ESPN crews cached. Historical pregame publication receipts absent.','Postgame crew names excluded from as-of tests.')
    add('Referee foul/FT tendency conditioned on teams','advanced','blocked-no-data',source,'Historical crew outcomes public; no historical as-of target assignment join.','Need shrunk crew effects beyond team matchup, not raw foul ranks.')
    add('Line movement / steam as independent signal','advanced','tested-failed',evidence('engine/line_shift.py','LIVE_VALIDATED'),'Cached timestamped same-strike quotes; W37/W42/X-series negatives.','No authenticated/paid data fetched; closing movement unavailable pregame at earlier decision.')
    add('CLV as retrospective evaluation','advanced','present-research-only',evidence('research/NEGATIVE_RESULTS.md','same-book'),'Existing timestamped quote archive; closes must be later than capture and prestart.','Not a capture-time feature; no new CLV promotion.')
    add('Revenge / rivalry motivation','advanced','absent',core,absent,'No causal bump; subjective narratives need fixed earlier tags and testing.')
    add('Standings/playoff urgency/tanking/rest incentive','advanced','absent',core,'Public schedules/standings; historical decision-time snapshots not joined.','No motivational increment guessed.')
    add('Lookahead / next opponent / road-trip position','advanced','absent',v3,'Schedules cached; next-game context can be constructed without outcomes.','N tests recent density/travel; future opponent quality term not built.')
    add('Coaching change / new system','advanced','blocked-no-data',core,absent,'Need announcement timestamps and role/system evidence.')
    add('Contract year / incentives / new contract','advanced','blocked-no-data',core,'Contract dates may be public; incentive terms and historical as-of join absent.','No contract-year narrative multiplier.')
    # SUPER-ADVANCED: genuinely granular measurements, not relabelled team totals.
    for name,group,needle,note in [
        ('Player rim share × opponent rim allowance','rim_matchup',"p['rim_share']*(opp['rim_share']",'Explicit feet/dunk/layup descriptions; unknown2 remains unknown.'),
        ('Rim finishing × opponent rim conversion','rim_matchup',"p['rim_share']*(opp['rim_eff']",'150-minute/1000-FGA shrinkage, >=3 measured prior games.'),
        ('3PA shot mix × opponent perimeter allowance','perimeter_matchup',"p['three_share']*(opp['three_share']",'Public shot attempts; not defender tracking.'),
        ('3PT shooting × opponent allowed conversion','perimeter_matchup',"p['three_share']*(opp['three_eff']",'No postgame target shot locations in features.'),
        ('Joint rim/perimeter shot-location interaction','shot_location_combined','shot_terms=','Extension preregistered after initial nine outcomes; exploratory.'),
    ]:add(name,'super-advanced','tested-failed',evidence(new,needle),'2500 cached ESPN summary PBP + new completed Oct29–30 summaries; free public.',note,group)
    add('Midrange/pullup/catch-and-shoot distinction','super-advanced','present-research-only',evidence('engine/matchup/nba_pbp.py','def shot_location'),'PBP describes distances; true dribble/touch classification incomplete.','Parser retains long2/unknown2; no invented pullup label.')
    add('Corner3 versus above-break3 shot geometry','super-advanced','blocked-no-data',evidence('engine/matchup/nba_pbp.py','def shot_location'),'Coordinates exist but origins/direction semantics not verified.','No coordinate threshold used without validation.')
    add('True rim contest and defender distance','super-advanced','blocked-no-data',core,'No dense public cached SportVU/Second Spectrum contested-shot panel. Specialist licensed feeds may be paid.','Block rate and rim allowance are explicitly separate proxies.')
    add('Pick-and-roll handler/roller, isolation/post-up matchup','super-advanced','blocked-no-data',core,'No timestamped possession play-type/coverage panel. Public manual film coding possible.','Requires play-type × scheme interactions and shrinkage.')
    add('Historical 1Q lineup-stint validation','super-advanced','present-research-only',evidence('engine/matchup/nba_pbp.py','def q1_stints'),'Cached PBP starters/substitutions; contradictions excluded.','N_Q1_STINTS.jsonl measurement only; no 1Q serving hook.')
    add('Historical teammate on/off rate × exposure','super-advanced','tested-failed',evidence('engine/matchup/nba_rotation.py','onrate='),'Only validated 1Q stints; full-game period-boundary lineups unresolved.','Current announced OUT selects named prior split. Full-game residual transfer is a tested hypothesis, not measured causal effect.','q1_onoff_out')
    add('Joint announced-OUT role × named teammate on/off interaction','super-advanced','tested-failed',evidence('engine/matchup/nba_rotation.py',"GROUPS="),'Prior reports plus Q1 pair exposure;450-minute shrinkage.','Separate extension preregistration and unchanged frozen baseline.','rotation_interactions')
    add('Five-man lineup net rating and replacement-unit usage','super-advanced','blocked-no-data',evidence('engine/matchup/nba_pbp.py','Fail closed'),'Need validated full-game lineups including period-start changes.','Do not carry end-Q1 lineup across period breaks.')
    add('Usage versus defender quality with on/off interactions','super-advanced','blocked-no-data',core,'No reliable possession defender or matchup assignments.','Team-level proxies do not close this gap.')
    add('Minutes mixture linked to spread and game-state trajectories','super-advanced','blocked-no-data',blow,'Prior spread receipts October only; historical garbage-time state/PBP available partially.','N prior-only mixture test does not claim conditional blowout mixture validation.')
    add('OT probability and extended-minute tail','super-advanced','absent',core,'OT outcomes cached; historical as-of close-game probability not integrated.','Unconditional box variance is not an explicit OT model.')
    add('Rotation sensitivity to player foul trouble','super-advanced','present-research-only',evidence(new,"p['foul']*p['variance']"),cached,'N foul/variance proxy tested; explicit two-early-fouls decision model absent.','foul_exposure')
    add('Opponent-adjusted schedule strength and role residuals','super-advanced','tested-failed',evidence(new,'Observed totals vs opponents'),cached,'Expected faced-player talent used; no simple ranks-only multiplier.','role_defense')
    add('Player × joint opponent archetype residual history','super-advanced','tested-failed',evidence(new,'ar = (ah'),cached,'90-day decay450-minute shrink; sparse cells remain near zero.','archetype_history')
    add('PRA joint stat covariance','super-advanced','present-live',evidence('models/v2/market/p0.py','PRA residuals are fitted'),'Observed P+R+A training sum, native empirical distribution.','Do not sum marginal tail probabilities; N evaluates actual PRA strikes separately.')
    add('More/Less reliability by 60–70/70–85/85+ tier','super-advanced','present-research-only',evidence('scripts/matchup_N_run.py','def reliability'),'Real posted-line cohorts; n/games/dates explicit.','N_RELIABILITY.md and N_RESULTS.json show before/after plus fixed incumbent-tier outcomes.')
    add('85%+ Less overconfidence correction certified to current route','super-advanced','tested-failed',evidence('scripts/matchup_N_run.py','current_incumbent_certified=False'),'Saved raw/reconstructed recipe available; exact historical current artifact not certified.','No promise of85% actual leg hit rate or many independent85% legs.')
    add('Selection topN and game-clustered noninferiority','super-advanced','present-research-only',evidence('scripts/matchup_N_run.py','def top10'),'Outcome-joined candidate pools available; not all historical route admission receipts.','5000 game draws; potential ranking harm blocks promotion.')
    add('Cross-leg same-player/team/game dependence','super-advanced','tested-failed',evidence('research/loop_runs/gap_register_2026-10-30/I_SUMMARY.md','Combo Gaussian copula'),'Earlier paired real legs sparse; prior failure retained.','No independent product claim for Hedge16. Existing guards unchanged.')
    add('Exact forecast/probability-transform/version receipts','super-advanced','present-live',evidence('top_lists.py','probability_provenance'),'Future list receipts exist; historical coverage incomplete.','model_incumbent preserved in research. Historical raw/recipe/list panels never pooled.')
    add('Strict as-of PT fits and feature cutoff proof','super-advanced','present-research-only',evidence('scripts/matchup_N_run.py','fold_time='),'Source date+four-hour proxy embargo; historical correction timestamps unknown.','N tests and N_VALIDATION.json; no current-game minutes/starter/location.')
    # Explicit within-sport market exceptions prevent overstating table-stakes parity.
    add('PRA-specific DvP/pace/rest/home/travel adjustment','advanced','absent',evidence('models/v2/market/p0.py','def nba_features'),'Selected PRA artifact has cols=[]; chain pra_p0_rate150.','Presence in four single-stat artifacts does not imply PRA coverage.')
    add('1Q-specific usage, starter stint and substitution distribution','advanced','present-research-only',evidence('engine/matchup/nba_pbp.py','def q1_stints'),'Independent Q1 research and cached PBP; no certified graded current 1Q receipt panel in N.','Do not scale full-game probability or extrapolate full-game findings to Q1.')
    add('FT% × FT attempt opportunity decomposition','advanced','absent',rate,cached,'Points history includes made FTs; no separately selected FT% × FTA forecast. N tests FT pressure interactions only.')
    add('Offensive versus defensive rebound split','advanced','present-research-only',rate,cached,'Historical offensive boards inform possession estimates; explicit OREB/DREB forecast interaction not independently tested.')
    add('Opponent injury/return impact on defensive matchups','advanced','blocked-no-data',injury,'Current opponent reports available; historical defensive lineup/on-off not validated.','Team DvP averages cannot substitute for announced rim-protector/POA absence.')
    add('Offensive spacing and teammate shooting gravity','super-advanced','blocked-no-data',core,'Shot attempts public; true spacing/defender attention tracking unavailable.','Own team FG% proxy is not teammate gravity.')
    add('Age/experience and injury history durability','advanced','absent',core,'Public player bio and historical reports possible; no timestamped return/reinjury model joined.','Do not infer health from a prior box appearance.')
    add('Early-tip/body-clock and matinee adjustment','advanced','absent',v3,'Scheduled start times cached; travel/standard zone context present.','No independently validated local/body-clock interaction.')
    add('Season phase/playoffs and competitive-rotation tightening','basic','absent',feature,'N cohort and selected artifacts are regular season.','Do not extend regular-season results to playoffs/exhibitions.')
    add('OT-normalized pace and exposure','advanced','present-research-only',evidence(new,"totals['minutes']/240"),cached,'N pace denominator uses actual prior team minutes; explicit future OT probability remains absent.')
    add('DNP/void probability versus conditional-on-playing tail','basic','present-live',evidence('engine/tail_runtime.py','play_prob * p_if_plays'),'Published participation calibration plus route injury metadata.','N binary played-only cohort does not validate DNP probability or venue void EV.')
    add('Line-staleness and projection/event consistency','basic','present-live',evidence('engine/projection_guard.py','LIVE_FROM ='),'Future provenance guard applies>=Oct31; past rows may lack complete freshness receipts.','No existing list rewritten; current-cached-file identity does not prove historical issued state.')
    add('Official final state versus local completion/grade ingestion lag','basic','present-research-only',evidence('scripts/matchup_N_late.py','def validate_final_identity'),'Two additional Oct30 public finals still had completed=0 locally at late check.','N late cohort verifies native ID/start/home/away and both public final flags, grades only research copies, and never writes event/grade DB rows. Two unfinished games remain excluded at frozen late check.')
    statuses=Counter(r['status'] for r in rows)
    (OUT/'N_AUDIT.json').write_text(json.dumps(dict(sport='NBA',scope='Full game; explicit 1Q exceptions',status_counts=statuses,rows=rows),indent=2))
    text='# N — NBA table-stakes audit\n\n'
    text+=f"{len(rows)} rows. Status counts: {dict(statuses)}. `present-live` means verified code/selected feature coverage on the named route, not independently proven incremental value. PRA exceptions and legacy fallbacks are explicit. `tested-failed` includes gates/provenance failures; useful diagnostics are not promotions. Negative searches mean no verified selected feature, not proof no similarly named research file exists.\n\n"
    text+='Selected artifact column lists, families, training dates and hashes are retained in N_SELECTED_ARTIFACTS.json. Two newly completed games are a separate fixed-hypothesis late cohort under N_LATE; their results do not replace the original test cells.\n\n'
    for level in ('basic','advanced','super-advanced'):
        text+='## '+level+'\n\n| Input | Level | Status | File:line evidence | Cached/free/paywall availability | Test result |\n|---|---|---|---|---|---|\n'
        for r in rows:
            if r['level']==level:text+='| '+' | '.join(str(r[k]).replace('|','/') for k in ('input','level','status','evidence','data_availability','test_result'))+' |\n'
        text+='\n'
    (OUT/'N_AUDIT.md').write_text(text)
    return rows


def report(results,inv):
    text=f'# N — NBA granular matchup results\n\nNo predictive change promoted. {len(results)} candidates were built and tested; all `NBA_MATCHUP_N_*` switches default OFF and no production hook imports them. Existing injury and leg-floor guards stay on.\n\n'
    endlog=(OUT/'N_PYTEST_END.log').read_text() if (OUT/'N_PYTEST_END.log').exists() else ''
    endlines=[s for s in endlog.splitlines() if re.search(r'\d+ passed',s)]
    endstatus=endlines[-1] if endlines else 'pending; see N_PYTEST_END.log'
    ownlog=(OUT/'N_PYTEST_OWN.log').read_text() if (OUT/'N_PYTEST_OWN.log').exists() else ''
    ownlines=[s for s in ownlog.splitlines() if re.search(r'\d+ passed',s)]
    ownstatus=ownlines[-1] if ownlines else 'see N_PYTEST_OWN.log'
    text+='The baseline suite passed1803 tests,1 skipped,58 subtests. Final required suite: '+endstatus+'; own focused tests: '+ownstatus+'. See N_PYTEST_START.log and N_PYTEST_END.log. The original nine results are preserved under N_STAGE1. Shot-location extension and completed Oct29–30 refresh were preregistered in N_PREREG_EXTENSION.md after the first results; this is repeated-look exploratory chronological evidence, not a new blind trial. No parameter was selected from refreshed outcomes.\n\n'
    text+=f"History: {inv['n_box_rows']} positive-minute rows/{inv['n_boxes']} completed regular-season games, {inv['raw_first']} through {inv['raw_last']}; {inv['n_train']} prior-feature training rows. Primary and secondary forecast/list panels overlap and must not be added. Extraction {inv['extracted_at']}.\n\n"
    platform=OUT/'N_PLATFORM_COVERAGE.json'
    if platform.exists():
        vv=json.loads(platform.read_text());text+='Venue coverage (canonical earliest contracts, not repeated snapshots):\n\n| Venue/route | n/contracts | Games | PT dates |\n|---|---|---|---|\n'
        for key,v in vv['cohorts'].items():text+=f"| {key} | {v['n']} | {v['games']} | {len(v['dates'])} |\n"
        text+='\nNo DK Predictions or PrizePicks executable-contract calibration cohort was found in this frozen model-receipt panel. N_PLATFORM_COVERAGE.json preserves side/market counts; captured quotes without issued model probabilities cannot certify those platforms.\n\n'
    text+='Built talent-adjusted position/role defensive residuals, player/opponent archetype histories, FT/3PA and opportunity interactions, foul/exposure interactions, conditional starter/bench minutes mixtures, schedule/travel/altitude interactions and PBP-derived rim/perimeter matchups. All use earlier PT dates, explicit neutral priors and decay. Exact PG/SG splits, true switch/defender tags, announced minute caps and full-game on/off remain missing; proxies are labelled.\n\n'
    rotation=OUT/'N_ROTATION_COVERAGE.json'
    if rotation.exists():text+='The separately preregistered rotation extension tests explicit announced creator/interior/same-role OUT contexts and named teammate on/off rates from validated1Q stints. It reuses the frozen primary baseline with numeric max difference '+str(json.loads(rotation.read_text()).get('recipe_baseline_max_abs_difference'))+'. Coverage: '+str(json.loads(rotation.read_text()))+'. It never treats a missing target participant as a pregame OUT.\n\n'
    timing=OUT/'N_ROTATION_TIMING.json'
    if timing.exists():text+='Announced-OUT publication audit: '+str(json.loads(timing.read_text()))+'.\n\n'
    contracts=json.loads((OUT/'N_CONTRACTS.json').read_text())
    tail=[r for r in contracts['allrows'] if r['route']=='pick_log_raw' and r['side']=='under' and r['p']>=.85 and r['y'] is not None]
    if tail:text+=f"**Original full saved terminal NBA Less85+ defect remains:** n={len(tail)}, {len(set(r['event_id'] for r in tail))} games, mean Model{sum(r['p'] for r in tail)/len(tail):.4%}, actual hit{sum(r['y'] for r in tail)/len(tail):.4%}. The feature-matched cohort below excludes unavailable prior-history/identity rows and adds completed Oct30 contracts, so its different hit rate does not repair or refute that93-contract failure. No filtering success claim.\n\n"
    text+='The main table compares the same reconstructed current cal_blend algorithm in both arms, fit only on earlier graded dates. This is **not certified current-live incumbent identity**. Saved raw probabilities and each saved list/forecast route are separately reported in N_RESULTS.json. Native serving shapes are not replaced; fixed NB tails supply research log-odds increments. Bootstrap5000 whole games, seed103031; positive gains mean lower loss.\n\n'
    parity=OUT/'N_CURRENT_DAILY_PARITY.json'
    if parity.exists():
        pp=json.loads(parity.read_text());text+='Read-only current daily-route numeric check: '+str(pp['routes'].get('pick_log_raw'))+'. List-route checks: '+str({k:v for k,v in pp['routes'].items() if k.startswith('list:')})+'. Matching a raw daily mass is not matching each tail/cal_blend/book transform. The feature-date exclusion is a conservative earlier-capture-PT-date test, not proof that every excluded current forecast leaked. No outcome-based matching subset was promoted. N_CURRENT_DAILY_PARITY.json retains payload hashes and differences.\n\n'
    text+='| Item | n rows/games/PT dates | Brier gain95% CI | LL gain95% CI | ECE More before→after; Less before→after | Hit rate tiers before→after (n/hit) | Decision |\n|---|---|---|---|---|---|---|\n'
    for group,res in results.items():
        panels=res['panels'];p=panels.get('pick_log_raw/recipe/all');more=panels.get('pick_log_raw/recipe/over');less=panels.get('pick_log_raw/recipe/under')
        if not p:continue
        e='; '.join((side+': '+fmt(q['before']['ece'])+'→'+fmt(q['after']['ece'])) if q else side+': NA' for side,q in [('More',more),('Less',less)])
        decisions='Useful pooled loss-screen pass; unpromoted' if res['joint_loss_gate'] else 'FAIL joint loss gate; OFF'
        text+=f"| {group} | {p['n']}/{p['games']}/{len(p['dates'])} | {ci(p,'brier')} | {ci(p,'logloss')} | {e} | More {tiers(more)}; Less {tiers(less)} | {decisions} |\n"
    text+='\nTier membership can change with probabilities; no outcome changes. N_RESULTS.json also reports fixed-incumbent tier membership, mean probability before/after, actual hits and both paired loss CIs. N_RELIABILITY.md contains every before/after decile for More/Less on both raw and reconstructed-recipe panels, including60–70/70–85/85+ and63–85 diagnostics.\n\n'
    text+='## Ranking and high-confidence tails\n\n| Candidate | Top10 hit before→after | Game-clustered hit gain95% CI | Fixed raw Less85+ n / mean before→after / actual hit |\n|---|---|---|---|\n'
    for group,res in results.items():
        p=res['panels'].get('pick_log_raw/recipe/all');under=res['panels'].get('pick_log_raw/saved_raw/under')
        if not p:continue
        t=p['top10'];z=under['fixed_incumbent_tiers']['85_plus'] if under else {}
        text+=f"| {group} | {fmt(t['hit_before'])}→{fmt(t['hit_after'])} | {t['hit_gain_ci']} | {z.get('n',0)} / {fmt(z.get('mean_before'))}→{fmt(z.get('mean_after'))} / {fmt(z.get('hit_before'))} |\n"
    text+='\nA pooled score pass does not establish85% leg accuracy, close a missing-as-of input, or certify a selector. Re-ranking top10 is diagnostic on retained pools; complete historical admission-state parity is still missing. No post-hoc More/Less, tier, stat or date subgroup is promoted.\n\n'
    text+=f"PBP coverage: {inv.get('pbp')}. Historical first-quarter pairs are measurements under strict lineup checks; no full-game on/off extrapolation or1Q prediction change. NBA1Q needs its own exact-strike, issued-before-tip incumbent and outcomes. Current official referee assignments are publicly retrievable under robots, but historical pregame assignment receipts are absent; final crew names were not used.\n\n"
    text+='Data exclusions: '+str(inv['exclusions'])+'. Final-game box grades must agree; pushes and unresolved/DNP contracts stay outside binary scoring. Whole-date batching excludes same-day outcomes even if an earlier game ended. Source-box revisions lack historic publication timestamps; a four-hour availability proxy is not proof of the original revision timestamp.\n\n'
    validation=OUT/'N_VALIDATION.json'
    if validation.exists():
        vv=json.loads(validation.read_text());text+='Validation: '+str(vv['assertions'])+'. Earlier-label shuffle null (combined offset) Brier gain '+fmt(vv['shuffle_null']['brier_gain'])+', LL gain '+fmt(vv['shuffle_null']['logloss_gain'])+'; original nine raw candidate values on'+str(vv['matched_stage1_rows'])+' common rows changed by at most'+str(vv['original_raw_max_abs_change'])+'. Maximum corrected validator RSS KiB'+str(vv['max_rss_kib'])+'. Q1 scoreboard and exposure diagnostics '+str(vv['q1'])+'.\n\n'
    text+='Operational limit: the first refresh used the inherited all-sport H collector and briefly exceeded the1.5GB process target. Only this wave\'s own runner was interrupted; the collector was replaced with NBA-only streaming SQLite iteration. Corrected-run RSS is recorded in N_RUN.log/N_VALIDATION.json. No protected process was stopped or restarted.\n\n'
    text+='No existing list/bet/database was written, no shared runtime/list source was edited, no routine/cron/process action beyond the own-run interruption, no authenticated/paid source call/order/bet, no commit/push. New cached public responses live only under data/raw/matchup_N. Required full-suite tests can update their existing scratch/report outputs; those are not model artifacts or new evidence. N_FILES_CHANGED.txt enumerates intended files.\n'
    late=OUT/'N_LATE/N_LATE_SUMMARY.md'
    if late.exists():text+='\n## Separate late-completion cohort\n\n'+late.read_text()+'\nRaw receipts and all decile/tier/ranking metrics remain under N_LATE; original primary results above are unchanged.\n'
    (OUT/'N_SUMMARY.md').write_text(text)
    rel='# N — More/Less reliability and fixed-tier diagnostics\n\nAll probabilities in[0,1]; hit rates are observed binary outcomes. Empty bins NA. Cohorts overlap across comparators; do not sum n.\n\n'
    for group,res in results.items():
        for key,p in res['panels'].items():
            if not key.startswith('pick_log_raw/') or key.rsplit('/',1)[1] not in ('over','under'):continue
            rel+=f"## {group} / {key}\n\nn={p['n']}, games={p['games']}, PT dates={p['dates']}; ECE {fmt(p['before']['ece'])}→{fmt(p['after']['ece'])}.\n\nTiers: {tiers(p)}.\n\n| Decile | Before n/mean/hit | After n/mean/hit |\n|---|---|---|\n"
            for a,b in zip(p['before']['deciles'],p['after']['deciles']):rel+=f"| {a['lo']:.1f}–{a['hi']:.1f} | {a['n']}/{fmt(a['mean_p'])}/{fmt(a['hit'])} | {b['n']}/{fmt(b['mean_p'])}/{fmt(b['hit'])} |\n"
            rel+='\nFixed-incumbent tiers (unchanged outcomes; paired same-membership losses):\n\n| Tier | n | Mean before→after | Hit before→after | Brier gain95% CI | LL gain95% CI |\n|---|---|---|---|---|---|\n'
            for tier,q in p['fixed_incumbent_tiers'].items():
                if q['n']:rel+=f"| {tier} | {q['n']} | {fmt(q['mean_before'])}→{fmt(q['mean_after'])} | {fmt(q['hit_before'])}→{fmt(q['hit_after'])} | {ci(q,'brier')} | {ci(q,'logloss')} |\n"
            rel+='\n'
    (OUT/'N_RELIABILITY.md').write_text(rel)


def negative(results,label='MATCHUP_N'):
    entries=[]
    for group,res in results.items():
        p=res['panels'].get('pick_log_raw/recipe/all')
        if not p:continue
        entries.append(f"2026-10-30 — {label}/{group}: NOT PROMOTED; n/games/PTdates={p['n']}/{p['games']}/{len(p['dates'])}; Brier gain {ci(p,'brier')}; LL gain {ci(p,'logloss')}; top10 hit {p['top10']['hit_before']:.6f}→{p['top10']['hit_after']:.6f}, CI {p['top10']['hit_gain_ci']}. 5000 paired game draws. Pooled recipe loss screen {'passes but current exact incumbent certification missing' if res['joint_loss_gate'] else 'fails'}; More/Less/tier details N_RESULTS.json/N_RELIABILITY.md. Reused October chronological outcomes, shot extension preregistered separately; all flags DEFAULT OFF, incumbent retained.\n")
    (OUT/'N_NEGATIVE_ENTRIES.txt').write_text(''.join(entries))
    path=ROOT/'research/NEGATIVE_RESULTS.md';existing=path.read_text()
    new=[line for line in entries if line not in existing]
    if new:
        fd=os.open(path,os.O_WRONLY|os.O_APPEND)
        try:os.write(fd,('\n'+''.join(new)).encode())
        finally:os.close(fd)


if __name__=='__main__':
    results=json.loads((OUT/'N_RESULTS.json').read_text())['variants'];inv=json.loads((OUT/'N_INVENTORY.json').read_text())
    extra=OUT/'N_ROTATION_RESULTS.json'
    if extra.exists():results.update(json.loads(extra.read_text())['variants'])
    rows=audit(results);report(results,inv);negative(results)
    print(f"NBA N: {len(rows)} audit rows, {len(results)} granular candidates; no promotion. Full metrics and missing inputs in N_SUMMARY.md / N_DATA_GAPS.md.")
