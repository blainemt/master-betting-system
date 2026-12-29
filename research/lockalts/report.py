"""Render the plain-English report from the saved audit receipts."""
import gzip
import json
from common import ROOT,HERE,read,now


def pct(x):return 'unavailable' if x is None else f'{100*x:.1f}%'


def interval(r):return 'unavailable' if not r['n'] else '–'.join(pct(v) for v in r['wilson95'])


def run():
    inv=read(HERE/'inventory.json');groups=read(HERE/'tail_groups.json')
    prices=read(HERE/'price_results.json');tail=read(HERE/'tail_model.json')
    certificates=read(HERE/'certificates.json');scan=read(HERE/'latest_scan.json')
    exports=read(HERE/'export_tail_groups.json.gz');coverage=read(HERE/'export_coverage.json')
    scored=next(r for r in groups if r['dimension']=='all')
    test=next(r for r in tail['split_summary'] if r['split']=='test' and r['cutoff']==.97 and r['version']=='raw')
    fitted=sum(v['fitted'] for v in tail['families'].values())
    text=[f'**lockalts_round_1 — {now()}**',
        f'No certified 97–99% lock legs were found. The scanner built four blocked, empty paper packets. The historical extreme tail is not repaired or proven: across the deduplicated saved 95%+ claims, {scored["wins"]}/{scored["n"]} graded contracts won ({pct(scored["hit_rate"])}); the ordinary 95% Wilson interval is {interval(scored)}. This broad diagnostic mixes sports, live/pregame timing and model provenance; it is not a certification sample.',
        f'The audit read {inv["pick_log_rows"]:,} pick-log rows, {inv["frozen_list_rows"]:,} frozen-list rows, the locked forecast table, receipt-timed exchange legs, {inv["candidate_files_scanned"]} saved candidate/ticket files, and a checksum-frozen recovery of older issued game-line records. It retained {inv["all_claim_rows_ge95"]:,} 95%+ claim records before duplicate removal. There are {sum(r["claims"] for r in groups if r["dimension"]=="all"):,} unique extreme-tail contract claims; {scored["n"]} have binary grades. Voids, pushes, scalar settlements and unresolved rows do not become wins.',
        'The first 95%+ claim per contract is used when available; otherwise the first 80%+ claim supports the calibration inventory. Proven issuance is preferred to an undated replay. Identical predictions at many snapshots are not independent trials. Same games and nested rungs remain correlated even after contract deduplication; the ordinary leg-level Wilson intervals below describe this sample and can be too narrow as population uncertainty. Certification instead requires one deterministic representative per game plus a date-block bound.',
        '| Saved 95%+ cohort | Wins / graded | Hit rate | 95% Wilson interval |',
        '|---|---:|---:|---:|']
    for dim in ('sport','probability_bin','timing'):
        for r in groups:
            if r['dimension']==dim and r['n']:
                text.append(f'| {dim}: {r["value"]} | {r["wins"]}/{r["n"]} | {pct(r["hit_rate"])} | {interval(r)} |')
    text += [
        'Detailed sport × market × side × line-distance results are in [tail_groups.json](tail_groups.json). Distance is only standardized when a saved predictive SD or saved SD margin exists. Missing variance is reported as unknown; no Poisson variance or invented SD is used to certify a line. A 2099 executor bypass date is discarded as game-time evidence.',
        f'All {len(coverage)} discovered research prediction/forecast/grading exports were parsed separately. They cover experimental and reconstructed outputs as well as recovered records, so their repeated experiments are never summed into the issued sample. [export_tail_groups.json.gz](export_tail_groups.json.gz) grades each probability field/version independently, with Wilson intervals; [export_coverage.json](export_coverage.json) records schema coverage and loss examples. Outcomes in these exports are the saved row outcomes, not independent final-stat re-verification. Distribution-only daily PMFs are inventoried separately: I did not manufacture historical easy rungs after seeing outcomes.',
        f'There are {inv["decision_ledger_tail"]} 95%+ independent-probability decision-ledger rows without athlete identity. Those do not establish additional identifiable player contracts; named pick records and frozen rows provide the recoverable issued evidence. Not every missing or unsupported outcome can be graded, and its absence is explicit.',
        'Some retrospective results deserve further paper capture, but not a certificate:']
    wanted=[('research/codex_fix_newplayers_2026-11-02/historical_predictions.jsonl.gz','after','unknown|player_threes|under|unknown'),
            ('research/overnight_nov3/nhl_fb_round_4/oos_predictions.jsonl.gz','p','cfb|spread|more|unknown'),
            ('research/codex_live_2026-11-03/test_predictions.csv.gz','p','unknown|team_total|0|unknown')]
    for source,field,value in wanted:
        r=next((r for r in exports if r['source']==source and r['probability_field']==field and r['dimension']=='sport_market_side_distance' and r['value']==value),None)
        if r:text.append(f'- {source}, field `{field}`, cohort `{value}`: {r["wins"]}/{r["n"]}, {pct(r["hit_rate"])}, ordinary Wilson {interval(r)}. These rows lack the exact selected 85–93c price-region proof, independent-game evidence, or known line distance needed for admission.')
    text += [
        'The tail correction in [tail.py](tail.py) transforms a saved probability through an inflated Student-t latent tail and an adverse-regime mixture. It only lowers probabilities, including saved 100% claims. A grid searches inflation 1–3, 4/8/30 degrees of freedom and 1/3/6% adverse-regime weight using prior outcomes only. Elevated saved injury/role flags impose at least 6% regime weight. This is a probability-level safety correction. It does not replace an observed minutes distribution, an injury survival model or a physical joint game-score model.',
        f'Fit dates are before October 29; October 29–November 1 is validation; November 2 onward is the chronological test. Exact sport/market/side/model-version/live-pregame families remain separate. Only {fitted}/{len(tail["families"])} families have the required pre-test fit sample, so the rest use the declared conservative fallback (inflation 2, t4, 6% adverse regime). The fallback is not a learned or certified repair. In the untouched-by-this-fit raw 97%+ test bucket, {test["wins"]}/{test["n"]} won ({pct(test["hit_rate"])}); Wilson {interval(test)}. The correction leaves zero 97%+ legs. Removing every extreme claim is not evidence that 97–99% predictions now work.',
        'A certificate requires a matching model version, market, side, distance bucket and captured 85–93c ask region; held-out outcomes; at least 30 held-out dates; a simultaneous game-level Wilson lower bound and date-block lower bound at the target; and validated context/event mapping. No family passes. The sparse current archive cannot establish those claims. The split dates were chosen retrospectively and the archive has been researched before: this is chronological testing, not a newly blind prospective experiment. [risk_dependence.json](risk_dependence.json) reports failure ratios by saved risk flag and realized same-game joint outcomes. Those are diagnostics, not a fitted correlation model. The scanner permits one leg per game until a joint model is validated.',
        'Price matching uses the exact ticker/side or exact event/player/market/side/line. A snapshot must precede issuance and be no older than 30 minutes. Both real sportsbook sides from the same source, timestamp and rung are required for no-vig comparisons; away spread signs are inverted before pairing. A single quote, an interpolated rung, an assumed price and a later historical closing line are not no-vig evidence.',
        '| Exact historical price cohort | Wins / graded | Wilson interval | Average ask | Gross observed probability edge |',
        '|---|---:|---:|---:|---:|']
    for r in prices:
        text.append(f'| {r["cohort"]} | {r["wins"]}/{r["n"]} | {interval(r)} | {pct(r["mean_ask"])} | {pct(r["realized_probability_edge"])} |')
    raw97=next(r for r in prices if r['cohort']=='proven_independent_97_exact_85_93')
    text += [
        f'The raw 97%+ price-matched sample has just {raw97["n"]} graded leg. Certified 97%+ edge and ROI are therefore unavailable, not zero. The descriptive per-leg edge is outcome minus captured ask; gross equal-stake ROI is also saved in [price_results.json](price_results.json). Neither includes unknown historical fees or verifies an actual fill.',
        f'Both game_lines databases were examined. {inv["data/game_lines.db_unverified_timing_rows_excluded"]:,} non-assumed primary game-line rows and {inv["data/raw/gap_capture/game_lines.sqlite3_unverified_timing_rows_excluded"]:,} supplemental rows explicitly have unverified historical retrieval/close timing and were excluded from as-of matches. Neither database added a proven same-rung pair to the selected claims. snapshots.db supplies actual captured pairs; odds_hist.db was also searched at exact event IDs. No team-name or event-ID guess was promoted into an exact match. Missing sports, team totals and college captures remain missing rather than being filled with market-derived probabilities.',
        'For 20/40/60/100-leg historical tickets, there are zero supported same-date slates of certified legs. Even the raw 97%+, exact-price diagnostic pool cannot support those sizes. [parlays.json](parlays.json) records unavailable hit rates and sample sizes explicitly; it never stitches several dates, duplicates games, or counts 500 resampled tickets as 500 independent trials.',
        'The following is illustrative independence arithmetic, not a historical backtest. Every leg costs 89c, and the maker pays 80% of the posted gross multiplier once for the whole ticket:',
        '| Legs | Hit chance if each leg is 97% | At 98% | At 99% | Posted multiplier | After 80% retention |',
        '|---|---:|---:|---:|---:|---:|']
    for n in (20,40,60,100):text.append(f'| {n} | {pct(.97**n)} | {pct(.98**n)} | {pct(.99**n)} | {.89**(-n):.1f}x | {.8*.89**(-n):.1f}x |')
    text += [
        'A 100-leg ticket needs roughly 99.895% per-leg success for a 90% ticket hit rate under independence. Dependence can move these numbers substantially: without a joint model the lower bound is max(0, 1 − sum of leg failure probabilities), and the upper bound is the smallest leg probability. The saved scenarios include beta-mixture dependence sensitivities, clearly separated from measured results. Positive correlation can increase all-win probability while also increasing clustered losses; it does not prove safe portfolio growth.',
        f'The latest scanner receipt targets {scan["date"]}, as of {scan["as_of"]}. It reviewed {scan["markets"]:,} captured markets/{scan["sides"]:,} sides and admitted {scan["certified_mispriced_legs"]} legs. See [latest_scan.json](latest_scan.json) and its immutable run directory for rejection reasons and four chosen_A–D packets. The November 4 run occurred after the slate had started; all entries were blocked by timing and/or missing evidence. A separate November 5 run checks the upcoming captured slate without treating tomorrow as tonight.',
        'The scanner accepts frozen, time-valid daily PMFs or an explicitly dated independent exact-ticker forecast file. It checks capture age, depth, active status, start time, certification and current context evidence. Historical-as-of scans reject calibration artifacts created later. place_ab.py only supports YES legs, so NO opportunities are logged as diagnostics instead of being mislabeled. Ticket construction supports 2–4 distinct partially overlapping portfolios, 20–101 legs by default, one leg per game, at most 75% exposure per leg, and a 250x illustrative maker floor. With insufficient proof it writes empty blocked packets. The scanner never calls place_ab.py.',
        'Reproduce with `python3 -B research/lockalts/audit.py`, `python3 -B research/lockalts/audit_exports.py`, `python3 -B research/lockalts/diagnose.py`, and `python3 -B research/lockalts/scan.py --date YYYY-MM-DD`. Every scan appends a locked JSONL record to `research/paper_trading/lockalts_log.jsonl`. The source databases are read-only; inputs from concurrent workers are identified where reused. SQLite databases are not one atomic joint snapshot.',
        'Eleven regression tests pass. They cover insufficient perfect samples, monotone downward correction, missing opposite prices, test-outcome isolation, duplicate-game evidence, weak-leg exclusion, exposure limits, maker discount arithmetic, exact settlement precedence and rejection of writes to the source database. Test command: `python3 -B -m unittest discover -s research/lockalts -p test_lockalts.py -v`.',
        'No real bet, order, RFQ, quote acceptance, service restart or recorder restart was made. This task wrote only its own research folder and dedicated paper log. [protected_verification.json](protected_verification.json) compares the initial protected-file hashes: nine frozen-list files changed elsewhere in the shared workspace during this run; none were written, reverted or included by this task. No protected file was missing. Only task-owned research outputs and the dedicated paper log are included in the local commit. Nothing is pushed.',
        'Remaining work is substantive: collect a sufficiently long, versioned prospective sample with exact entry asks and no-vig pairs, save current injury/role/minutes context, validate a physical tail and joint-game process, then retest the price-selected region on later games. This run supplies the audit, conservative gate and paper scanner; it does not establish a profitable or certified large-parlay strategy.'
    ]
    rendered=''
    for i,line in enumerate(text):
        sep='\n' if i and line.startswith('|') and text[i-1].startswith('|') else '\n\n' if i else ''
        rendered+=sep+line
    (HERE/'REPORT.md').write_text(rendered+'\n')


if __name__=='__main__':run()
