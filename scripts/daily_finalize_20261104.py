"""Publish the Nov 4 grading evidence and append the local operator log."""
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'data/iteration'
WORK=ROOT/'research/daily_grading_2026-11-04'


def load(name):return json.loads((OUT/name).read_text())
def pc(value):return '—' if value is None else f'{value:.2%}'


def main():
    audit=load('audit_2026-11-04.json');snap=load('snapshot_check_2026-11-04.json')
    latest=load('latest.json');rel=load('model_calibration.json');cal=load('cal_blend_v1.json')
    gate=load('cal_blend_gate_2026-11-04.json');promotion=load('promotion_audit_2026-11-04.json')
    real=load('real_receipt_results_2026-11-04.json');dabble=load('dabble_2026-11-04/dabble_slips_summary.json')
    post=load('postmortem_2026-11-03.json');dpost=load('dabble_postmortem_2026-11-04.json')
    normal=load('normal_more_less_2026-11-04.json');clv=load('clv_report.json')
    clues=load('signal_refits_2026-11-04.json');lists=load('list_results_2026-11-04.json')
    assert latest['at'].startswith('2026-11-04')
    assert audit['original_fields_preserved'] and not audit['historical_protected_files_changed']
    assert not real['errors']
    notable=[r for r in rel['by_sport']+rel['detail'] if r['bucket'] in ('80-90','90-95','95+') and r['n_priced']>=200 and r['ci_lo_above_be']]
    night_pass=sum(r['brier_cal']<r['brier_raw'] and r['ll_cal']<r['ll_raw'] for r in cal['walk_forward'])
    nov3_cal=next(r for r in cal['walk_forward'] if r['holdout']=='2026-11-03')
    registry=load('registry.json')
    registry['calibrator_refits']=[r for r in registry.get('calibrator_refits',[]) if r['version']!=gate['version']]+[gate]
    (OUT/'registry.json').write_text(json.dumps(registry,indent=2)+'\n')
    note=f"- 2026-11-04: {gate['version']}; live={cal['live']}; {cal['n_rows']} model-source contracts; {night_pass}/{len(cal['walk_forward'])} forward nights beat raw Brier AND LL. Base model remains {registry['current']}; real-market superiority={gate['vs_real_market']['passed']}. Pacific DST corrected; original forecasts unchanged."
    changelog=(OUT/'CHANGELOG.md').read_text()
    if note not in changelog:(OUT/'CHANGELOG.md').write_text(changelog+'\n'+note+'\n')
    free=shutil.disk_usage(ROOT).free/1024**3
    run=dict(latest,operator_date='2026-11-04',slate_graded='2026-11-03 PT and older finals',audit=audit,
             snapshot_health=snap,real_bets=real['totals'],dabble=dict(manifests=len(dabble['slips']),exposure_results=dpost['results'],pnl=None,pnl_reason=dpost['pnl_reason']),
             calibrator_gate=gate,promotion_audit=promotion,clv_report=clv,notable_priced_buckets=notable,
             signal_refits=dict(eligible=clues['eligible'],evaluated=clues['evaluated'],promoted=False),
             notable=dict(a=bool(notable),b=False,c=True),disk=dict(free_gib=free,full_backup_created=False,deleted_by_this_task=False),
             execution=dict(initial_iterate_exit=137,memory_limited_retry='MemoryError on unused quote payloads',final_iterate='completed after lazy quote loading',
                            tests='73 passed focused suite; 24 passed memory/capture/postmortem regressions; dated Dabble offline replay passed'),
             boundaries='Local commits only, no bets, no pushes, no service restart or deletes, no edits to original frozen observations or real-bet sources.')
    (OUT/'run_2026-11-04.json').write_text(json.dumps(run,indent=2)+'\n')
    def result(tag):
        r=next((r for r in lists if r['date']=='2026-11-03' and r['tag']==tag),None)
        if not r:return 'absent'
        if not r['n']:return 'empty v1'
        return f"{r['results'].get('win',0)}–{r['results'].get('loss',0)} ({r['pending']} pending)"
    r=notable[0] if notable else None
    text=['# Daily grading — November 4, 2026','',
        'Grading cutoff: Nov 3 Pacific slate plus older completed games. Captured prices and official venue settlements only. This run placed no bets, sent no orders, pushed no commits, deleted nothing and restarted no service. Existing concurrent work is excluded from the task commit.','',
        '## Snapshot health and disk incident','',
        '**Read-only `PRAGMA quick_check`: master.db = `ok`; snapshots.db = `ok`.** No full DB copy was made; free space started near 16 GiB and is now '+f'{free:.1f} GiB. The retained Nov 3 preloop backup and git remain the safety net.','',
        'Nov 3 added 891 snapshot-run rows, 62,483 line rows, 58 event identities, 1,402 injury rows, 1,709 lineup rows and 66 goalie rows. Scheduled line rows:','',
        '| Slot | Rows |','|---|---:|']
    for row in snap['pregame_lines_by_slot']:text.append(f"| {row['slot']} | {row['n']:,} |")
    text += ['',
        'All 11 NHL games lack T−3m. EDM–NJ, CAR–NSH and ANA–VAN lack T−15m; ANA–VAN also lacks T−60m. Example cause: 15:55:39 PT news polling ran through 15:59:48, followed by the detector through 16:00:42, spanning the 15:57 deadline. The new guard defers background stages near fixed slots; it cannot bound an already running feed job. The recorder was already relaunched externally at 08:19 before this code change; this task did not restart it. Arrange an operator reload for the guard.','',
        'DraftKings: 10 intentional blocked-source errors, no bypass. FanDuel: one scheduled and one news matching failure, later slots succeeded. NBA had no Nov 3 games: empty official report and unpublished tomorrow lineups generated parser errors; Nov 4 morning PDF recovered 121 rows. Raw receipts remain intact.','',
        'The first-attempt disk-full failure is confirmed at 08:09:39 PT. Recorder/app/refresh logs contain no disk-full errors, and successful recorded jobs span 08:09–08:12. No game had a fixed pregame slot due in that window; no known slot loss is attributable to the disk incident. An unlogged failed append cannot be ruled out. The Nov 3 late-slot losses occurred earlier and are separate. Full evidence: [snapshot_check](../../data/iteration/snapshot_check_2026-11-04.json).','',
        '## App grading and frozen lists','',
        f"The scheduler had already graded the supported Nov 3 finals before this resumed baseline. This run added **46 older app grades: 30 wins, 16 losses**, including explicit NFL passing TDs and extra NBA/NHL stats. No new forecast or ticket grades were required. Audit: {audit['grading']['list_grades_added']} list grades added after baseline; all original {audit['immutable']['pick_log']['original_rows']:,} pick-time rows, {audit['immutable']['forecasts']['original_rows']:,} forecast records and {audit['immutable']['list_snapshots']['original_rows']:,} list snapshots retain their original fields.",'',
        f"Nov 3 app shows: **2,058 wins / 1,361 losses = 60.19%**, 8 pushes, 313 unresolved across 3,740 displays. Deduplicating exact contracts by venue gives **739/1,237 = 59.74%**, 4 pushes and 115 pending; these are displayed forecasts, not extra real wagers. Dabble shows: 556/882 = 63.04%. No Nov 3 app-suggested ticket_log entries or user-locked tickets exist.",'',
        f"`python3 -m daily_top50 --grade` completed. Official Nov 3 v1: NHL All100 **{result('list:top100_all:nhl')}**; Daily Top50 **{result('list:daily_top50')}**; Best20 **{result('list:best20')}**. Props50 NBA/NFL/NHL/MLB, Alt50 and Less v1 are empty. NBA/NFL All100 v1 is absent for this slate. No freeze was rebuilt or overwritten.",'',
        f"There remain {sum(audit['unresolved_finished'].values()):,} historical displayed picks on completed events ({audit['unresolved_finished']}) without supported explicit evidence. Examples include wrong-sport markets, team names in player props, missing athletes, and missing stats. Nov 3 has 786 graded NHL frozen forecasts and 206 still locked for missing evidence. No missing stat was converted to zero or DNP. See [unresolved rows](../../data/iteration/unresolved_2026-11-04.json), [list history](../../data/iteration/list_results_2026-11-04.json), and [audit](../../data/iteration/audit_2026-11-04.json). Concurrent Nov 4 exports advanced; historical exports and every real-bet/slip source retained their hashes.",'',
        '## Real bets and P&L','',
        'All four confirmed Nov 3 Kalshi fills are officially finalized **NO**. Fees below are already included in stake. Their receipts include Nov 4 games, so remaining individual legs stay pending even though the losing combo is settled.','',
        '| Fill | Legs | Won / lost / pending | Stake incl. fees | Return | P&L |','|---|---:|---|---:|---:|---:|']
    for t in real['results']:
        g=t['counts'];text.append(f"| {t['tag']} | {t['n_legs']} | {g.get('win',0)} / {g.get('loss',0)} / {g.get('pending',0)} | ${t['stake']:.4f} | ${t['payout']:.4f} | ${t['pnl']:.4f} |")
    text += ['',
        '**Kalshi total: $6.5254 staked, $0 returned, net −$6.5254.** SMALL busted on Ohio–Akron first-half over 13.5; LARGE2 on California Baptist ML; X300B and X500B share UNF–CBU over 147.5 as their bust. These mixed college/NBA game-line legs contain market-fallback p values, not an independent model forecast. Model %, calibrated % and book no-vig stay null where absent; generic p never enters model-only reliability. Legacy app import does not support every college/half/team-total contract, so the dated receipt ledger grades them directly without inventing app identities. Fifty existing imported historical combo records also have retained official settlements. No additional Nov 3 live execution receipt was found; Nov 2 live fills remain separate. See [exact receipt results](../../data/iteration/real_receipt_results_2026-11-04.json).','',
        '**Every delivered Dabble slip is treated as real per Blaine.** All 28 manifests were graded, including revisions/variants and the two candidate pools (whose ticket grouping remains unknown). Four Nov 3 deliveries:','',
        '| Delivery | Wins | Losses | Payout / P&L |','|---|---:|---:|---|']
    for t in dabble['slips']:
        if t['date']=='2026-11-03':text.append(f"| {t['slip_id']} | {t['counts'].get('win',0)} | {t['counts'].get('loss',0)} | Unknown actual stake/adjusted receipt |")
    text += ['',
        'Nov 3 Dabble exposures: **23/40 = 57.5%**; deliveries overlap. Standard unadjusted tables yield zero for the 5-, 8- and 16-leg tickets, but these are scenarios. The 11-leg second slip has no saved mode and contains shield/power-play uncertainty. **Actual Dabble dollar P&L is unknown**, because stakes and adjusted payout receipts were not retained; placement is confirmed by Blaine and is not questioned. Across the full archive there are 238 wins, 189 losses, 3 voids and one unresolved leg: Dejounte Murray threes in the ambiguous Oct 29 20-row delivery. No original real_bets file or slip was edited. [Ledger and per-slip results](../../data/iteration/dabble_2026-11-04/dabble_slips_summary.json).','',
        '## Miss post-mortem','',
        'Nov 3 confident raw model ≥80%: 1/2. Anthony Cirelli Less 2.5 SOG missed with 5 shots in 18.65 TOI: raw 81.19%, prior-night calibrated 70.91%, captured books 72.94%. No stronger cached cause than outcome noise. Best20: 14/20; six misses. Frozen Less v1 is empty.','',
        'Every Dabble archive miss has Model %, prior-night calibrated %, captured book %, actual and an evidence-qualified cause. Descriptive hypotheses: 119 noise, 30 minutes/TOI, 36 market qualification and 4 stale-line exposures; shared legs are dependent. Nov 3 repeated goalie Less misses are the main market-qualification warning: Bobrovsky raw 76.94%, calibrated 55.78%, books 56.84%, actual 33 saves versus 28.5; Jarry raw 75.14%, calibrated 52.09%, books 52.72%, actual 31 versus 27.5. Missing inputs remain null. These are associations, not causal injury diagnoses.','',
        'Systematic fixes: lazy loading of the 1.87 GB quote payload column eliminated the iteration memory failure; Pacific DST is used for calibrator folds; recorder deadline guard added; extra-stat final grading and plural-receipt handling added; market-derived stack p excluded from model reliability. No distribution or selector change was promoted from one night of misses. [App post-mortem](../../data/iteration/postmortem_2026-11-03.md), [all Dabble misses](../../data/iteration/dabble_postmortem_2026-11-04.md).','',
        '## Model reliability and More/Less','',
        f"Cumulative **{rel['n_rows']:,} model-source observations**: {rel['n_by_source']}. Sources are reported separately because lists, forecasts and shows overlap. Market-derived/blended list probabilities and live legs are excluded. Tables include 50–60, 60–70, 70–80, 80–90, 90–95, 95+, per sport/stat including alternate lines, with predicted mean, hit rate, Wilson 95% and priced-subset break-even gaps. [Complete reliability tables](../../data/iteration/model_calibration.md).",'']
    if r:text += [f"NBA app-model 80–90% bucket: **N={r['n']}, predicted {pc(r['pred_mean'])}, hit {pc(r['hit_rate'])}, Wilson {pc(r['wilson95'][0])}–{pc(r['wilson95'][1])}**. The priced subset is N={r['n_priced']}, hit {pc(r['hit_rate_priced'])}, Wilson {pc(r['wilson95_priced'][0])}–{pc(r['wilson95_priced'][1])}, versus mean BE {pc(r['break_even_mean'])}: +{100*r['gap_hit_vs_be']:.2f}pp realized gap. It passes the requested descriptive test while remaining {100*r['gap_pred_vs_hit']:.2f}pp overconfident. No independent parlay profitability follows.",'']
    text += ['Normal Dabble strikes, unique delivered contracts including variants; full-game only:','','| Sport | More W/N (hit) | Less W/N (hit) |','|---|---|---|']
    for sport in ('nba','nhl','nfl','cfb'):
        def side(label):
            row=next(x for x in normal['real_deliveries'] if x['league']==sport and x['market']=='ALL' and x['side']==label)
            return f"{row['wins']}/{row['n']} ({pc(row['hit_rate'])})"
        text.append(f"| {sport.upper()} | {side('more')} | {side('less')} |")
    text += ['',
        'The [full sport/stat/side table](../../data/iteration/normal_more_less_2026-11-04.md) includes threes, rebounds, assists, PRA, SOG, points, goalie saves, goals, football yards/receptions/TDs and Wilson intervals. For example NHL SOG More 6/9 (66.67%) vs Less 25/46 (54.35%); NBA threes More 3/4 (75%) vs Less 38/67 (56.72%). The JSON also retains exact-strike app forecast comparisons by venue. Small and selected samples do not prove one side is better.','',
        '## Refit, real-line tests and labs','',
        f"`models/iterate.py` completed: {latest['n']:,} leg-day outcomes, {latest['eval_n']:,} evaluation legs. Evaluation LL current {latest['evaluation']['current']['log_loss']:.6f}, candidate {latest['evaluation']['candidate']['log_loss']:.6f}. {latest['status']}. **Base version unchanged: v3.** All-history displayed blend hit {pc(latest['calibration']['blended_prob']['hit_rate'])} vs predicted {pc(latest['calibration']['blended_prob']['predicted'])}; this legacy mixed-source metric is separate from model-only reliability.",'',
        f"Calibrator refit **{gate['version']}**, N={cal['n_rows']:,}, live={cal['live']}: {night_pass}/{len(cal['walk_forward'])} forward nights improve both raw Brier and log loss. Nov 3 holdout N=513: raw LL {nov3_cal['ll_raw']:.6f} → calibrated {nov3_cal['ll_cal']:.6f}; raw Brier {nov3_cal['brier_raw']:.6f} → {nov3_cal['brier_cal']:.6f}. Real-priced forward N={gate['vs_raw']['n']:,}, {gate['vs_raw']['games']} games: LL delta versus raw {gate['vs_raw']['diff']:+.6f}, CI {gate['vs_raw']['ci95']}; versus captured market {gate['vs_real_market']['diff']:+.6f}, CI {gate['vs_real_market']['ci95']}. Better calibration than raw is supported; market superiority is not. Refit logged in registry/CHANGELOG; raw forecasts remain frozen.",'',
        f"Captured same-line CLV: N={clv['all']['n']:,}/{clv['all']['games']} games, mean {100*clv['all']['mean_clv']:+.3f}pp, game-bootstrap CI [{100*clv['all']['clv_ci95'][0]:+.3f}, {100*clv['all']['clv_ci95'][1]:+.3f}]pp. ≥10pp model-lean mean is near zero with CI spanning zero. A positive lean/movement slope does not establish positive average CLV. Missing frozen forecast close fields: 0 newly filled of 5,518; no interpolation or synthetic closes.",'',
        'The real odds history was inspected read-only: 689,912 prop-line rows (NBA 480,392; NFL 144,692; NHL 64,828), plus current captured lines in snapshots/master. No synthetic-line result was used for a promotion. Six NHL snapshot clue groups now have ≥300 samples/eight Pacific dates and received expanding earlier-slate refits: zero diagnostic BH survivors and zero full confirmation passes. R14 remains NOT_GO, all flags OFF. NHL SOG early, NFL residual and Pinnacle-v-Dabble paper reviews remain stopped; other paper angles lack evidence. [Refit evidence](../../data/iteration/signal_refits_2026-11-04.json), [promotion/real-line audit](../../data/iteration/promotion_audit_2026-11-04.json).','',
        '## Disk retention recommendation','',
        'Largest growth sources: raw/gap_capture **18 GB**, raw/pm **12 GB**, sibling mb-* clones **~8 GB at the incident** (now roughly 11 GB by du), backups_pre_x2 **4.4 GB**. Repeated book-price JSON occupies another 1.87 GB inside master.db. No cleanup, database VACUUM, full backup or deletion was performed by this task.','',
        'Recommended operator-approved policy: retain immutable bets, frozen predictions and parsed audit/settlement evidence indefinitely; compress raw captures after 7 days and move raw blobs older than 30 days to external storage after hash verification; retain the latest two known-good DB backups plus weekly checkpoints externally; archive completed sibling clones after confirming commits; rotate logs weekly. Alert below 25 GB free and pause bulk backups/collectors below 20 GB. Require >25 GB free before another full master.db backup. Do not remove datasets needed to replay open studies.','',
        '## NOTABLE','',
        f"**(a) YES.** Model bucket ≥80%, N≥200, priced Wilson lower above priced BE: NBA app-model 80–90%, total N=299 / priced N=250, priced Wilson lower 66.55% > BE 63.80%. It is still overconfident and is a descriptive marginal result.",'',
        '**(b) NO.** No new executable edge/angle passes out-of-sample/current-incumbent real-line gates, and mean same-line CLV is significantly negative. Calibration improves raw scores but does not establish market superiority.','',
        '**(c) YES.** Blaine needs to arrange recorder reload/slot monitoring and storage retention; retain actual Dabble stakes and adjusted settlement receipts to reconcile dollar P&L; resolve the ambiguous Oct 29 Murray leg/grouping. Nov 3 Kalshi stacks also used market-fallback probabilities contrary to the model-first requirement; they must not be represented as validated model picks. Historical missing/invalid app markets need source review.','',
        '## Validation','',
        '73 focused tests passed; 24 memory/capture/postmortem regression tests passed; dated scripts compile; the Dabble ledger and summary reproduce offline exactly. Audit checks preserve original pick/forecast/list fields, all historical frozen files, real-bet receipts and slip manifests. Only this task’s paths are staged and committed locally.']
    (WORK/'REPORT.md').write_text('\n'.join(text)+'\n')
    log='\n'.join(['## 2026-11-04 PT daily grading — Nov 3 and older finals',
        '- DB quick_check both ok; no backup copy/delete/restart/orders/push. Disk started ~16 GiB free; late-slot loss predates 08:09 disk incident.',
        '- Nov3 scheduled lines 28,362: T-6h 7,335 / T-2h 7,957 / T-60m 7,367 / T-15m 5,703; all T-3m missed. News deadline guard added, operator reload needed.',
        '- Forty-six extra supported app grades (30W/16L); Nov3 shows 2058W/1361L, unique contracts 739/1237. Frozen NHL All100 59/100, Daily50 30/50, Best20 14/20; Props/Alt/Less v1 empty.',
        '- Real Nov3 Kalshi four fills all official NO; total stake/fees $6.5254, return $0, P&L -$6.5254. Future individual legs retained pending. Generic market-fallback p excluded from model reliability.',
        '- Every delivered Dabble slip is real: 28 manifests audited; Nov3 four deliveries 23W/17L with repeated exposure. Actual dollar P&L unknown for absent stakes/adjusted receipts. Full archive 238W/189L/3void/1unresolved.',
        f"- Model-only reliability N={rel['n_rows']}; qualifying NBA 80-90 bucket N299/priced250, realized73.91%, priced Wilson lower66.55% > BE63.80%; overconfidence remains10.85pp.",
        f"- Base model {registry['current']} retained after significance gate. {gate['version']} live={cal['live']}, 8/8 forward nights beat raw; market superiority false. CLV {100*clv['all']['mean_clv']:+.3f}pp; no positive edge. Six newly eligible NHL clues refit, no survivor/promotion.",
        '- Systematic fixes: bulk book-payload memory, DST slate boundaries, background capture deadline guard; strict extra-stat grading and mixed-sport receipt evidence without invented forecasts. 73 focused + 24 regression checks passed; offline Dabble replay passed.',
        '- NOTABLE: (a) YES; (b) NO; (c) YES. Detailed evidence/report: research/daily_grading_2026-11-04/REPORT.md; data/iteration/run_2026-11-04.json.'])+'\n'
    path=OUT/'daily_log.md';existing=path.read_text();heading=log.splitlines()[0]
    if heading not in existing:path.write_text(existing+'\n'+log)
    print('Published REPORT.md, run_2026-11-04.json, calibrator registry and daily log')


if __name__=='__main__':main()
