"""Render frozen R5 results; append each go-rule failure once. No fitting or testing."""
import json
from pathlib import Path
OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]


def number(x, percent=False):
    return 'NA' if x is None else f'{x*100:+.2f}%' if percent else f'{x:+.7f}'


def interval(e, percent=False):
    return '['+', '.join(number(v,percent) for v in e['ci'])+']'


def main():
    result = json.loads((OUT/'results_r5.json').read_text())
    audit = json.loads((OUT/'r5_validation.json').read_text())
    discoveries = [dict(hypothesis=h['id'],endpoint=k,**e) for h in result['hypotheses'] for k,e in h['endpoints'].items() if e['q']<=.10 and e['effect'] is not None and e['effect']>0]
    result['fdr_discoveries'] = discoveries
    (OUT/'results_r5.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    lines = [
        '# Edge R5 results — 2026-10-29', '',
        '**No candidate clears the preregistered go rule.** NHL points has one median-price ROI endpoint surviving nine-test BH (q=0.0936), but only 67 bets/47 games and worse log loss than the simple market calibration. It is a small paper lead, not an approved model or betting policy. No live changes.', '',
        'Preregistration committed **383a68f** before feature construction/fitting/outcome comparisons. Three hypotheses, exactly nine inferential endpoints; one global Benjamini–Hochberg family q=0.10, 9,999 whole-game bootstrap draws per endpoint, fixed PCG64 seeds. Positive gains mean better. All nine tests are measured; no unavailable p=1 placeholders in the final analysis. CIs are marginal 95% percentile intervals, not simultaneous.', '',
        'Train: seasons starting 2023 and 2024 only. Test: completed 2025–26 season only. No October 2026 fitting, testing, threshold choice, or live-incumbent comparison. These historical seasons have been examined in prior studies: chronological OOS, not fresh blind confirmation.', '',
        '| ID | New feature / target | Train n / games | Test n / games | Train dates | Test dates |',
        '|---|---|---:|---:|---|---|']
    names={'R5-01':'Player identity residual / NBA points','R5-02':'Points/assist pricing / NBA assists','R5-03':'Shots/points pricing / NHL points'}
    for h in result['hypotheses']:
        e=h['endpoints']['A']
        lines.append(f"| {h['id']} | {names[h['id']]} | {h['train_n']:,} / {h['train_games']} | {e['n']:,} / {e['games']} | {' → '.join(h['train_dates'])} | {' → '.join(h['test_dates'])} |")
    lines += ['', 'A = candidate logloss gain over median-book no-vig; B = gain over the identical-cohort earlier-season nuisance calibration; C = frozen median-price betting-policy ROI. A/B include every eligible test contract; C includes only selected bets. Bet policy and all model penalties/features are unchanged from preregistration.', '',
              '| ID | Endpoint | n | Games | Effect | 95% game-cluster CI | p | BH q |',
              '|---|---|---:|---:|---:|---|---:|---:|']
    for h in result['hypotheses']:
        for k,e in h['endpoints'].items():
            lines.append(f"| {h['id']} | {k}: {'ROI' if k=='C' else 'logloss gain'} | {e['n']:,} | {e['games']} | {number(e['effect'],k=='C')} | {interval(e,k=='C')} | {e['p']:.4f} | {e['q']:.4f} |")
    lines += ['', '| ID | Median NV Brier / LL | Base Brier / LL | Candidate Brier / LL | Brier gain vs NV / base | Selected W–L |',
              '|---|---:|---:|---:|---:|---|']
    for h in result['hypotheses']:
        s=h['scores'];b=h['bet_summary']
        score=lambda k:f"{s[k]['brier']:.7f} / {s[k]['logloss']:.7f}"
        lines.append(f"| {h['id']} | {score('median_nv')} | {score('base')} | {score('candidate')} | {number(h['brier_gains']['median_nv'])} / {number(h['brier_gains']['base'])} | {b['wins']}–{b['losses']} |")
    lines += ['', 'R5-01 loses both forecast comparisons and 11.48% at selected median prices. R5-02 has no incremental forecast benefit over the nuisance base; its ROI interval spans large losses and gains. R5-03 improves raw-book point estimates but **loses to the nuisance base** (LL gain −0.0016323); the apparent raw-book benefit does not establish new information beyond known market/strike calibration. Its ROI endpoint alone clears FDR: +18.70% [1.70%, 34.62%], q=.0936. It fails ≥200 bets/≥100 games, and its forecast-base point gain is negative. Do not call this a go-qualified survivor. See R5_SURVIVOR.md for the statistical discovery and exact restrictions.', '',
        'Prices and coverage:', '',
        '- Original latest per-book target modal strikes were chosen before outcomes using odds_hist.eval.contracts. Target half-integer strikes avoid push-dependent entry. Price is the lower **observed** median decimal quote for the selected side, never an arithmetic payout or best book. Benchmark is median independently paired-book multiplicative no-vig. At least two books are required.',
        '- R5-02/03 use at least two common books at exactly the same snapshot timestamp for both target and auxiliary. Auxiliary modal selection uses source quotes without auxiliary outcomes. Missing/ambiguous pairs abstain. No realized points, SOG, minutes, TOI, or injury features enter these price models.',
        '- A first availability run found legacy boxes omitted season type. Existing cached ESPN scoreboard event metadata certifies NBA regular games; NHL uses official regular-game IDs (02) through the repository nhl_regular helper. Explicit nonregular/Cup-final games remain excluded. This repaired metadata coverage before any populated R5 outcome test; no model/threshold/protocol change.',
        f"- The shared NHL outcome reader crashes on cached envelopes lacking game id. A research-local adapter skips {len(result['outcome_adapter_exclusions'])} such files and retains the same name/game/played-outcome rules. No production module was edited. Every excluded path is recorded in results_r5.json.", '',
        '| ID | Excluded eligible-season target contracts (reasons) |', '|---|---|']
    for h in result['hypotheses']:
        lines.append(f"| {h['id']} | "+'; '.join(f'{k}: {v:,}' for k,v in sorted(h['exclusions'].items()))+' |')
    lines += ['', 'Join/source coverage, fitted coefficients including all player effects, training bounds, original-box and regular-schedule SHA256 hashes, and all nine p/q values are retained in results_r5.json. r5_predictions.csv retains each test row, p0/base/candidate, real price/book/timestamp on both sides, selections and returns. Independent audit verified **24,074 offered prices across 12,037 test rows**, protocol-commit/hash, source hash, quote timing, exact selection/return arithmetic, losses, family correction, synthetic unseen-player behavior and clustered-resampling invariants.', '',
        'Paper-angle review:', '',
        '- The saved gap-scan numeric screen says GO for [5,10): 497 settled /253 hits, hit 50.91% [46.52%,55.28%] vs mean proxy break-even 45.54%; mean reference-vs-entry CLV +5.98pp, CLV-win CI [96.90%,99.19%]. These are existing monitoring statistics, not R5 tests or median-book ROI evidence; no new p/q is assigned.',
        '- The full preregistered rule also requires no integrity faults. gap_scan.review checks numeric thresholds but does not check that condition. Current [5,10) frozen cohort has 406 adjusted-Dabble-payout-unknown rows and no saved sharp-close snapshot receipts. gap_scan.close_details retains generic close_at while replacing the fair probability, so that field cannot certify sharp-reference quote time. Existing gap_angle_audit explicitly calls DFS profits hypothetical and CLV a cross-reference level, not fair-price movement. **No new paper GO can be certified from this review.** No source rows or monitoring files were changed. Full numeric flags and provenance counts are saved in r5_validation.json; ungraded frozen counts have advanced since the saved scorecard.',
        '- NHL early SOG has only 124 settled/8 games and negative ROI CI; NFL residual/B2B/news/alt leads have no qualifying saved sample. Early-season spread ledger has 13 forward first entries, zero binary forward grades in its current aggregate, and no offered prices/independent closes. No paper angle is promoted.', '',
        'Limits and use:', '',
        '- Source snapshots are pregame closing proxies, not independently certified executable final closes. A single near-close archive cannot estimate entry-to-later-close CLV. No postgame odds or opening prices were fabricated.',
        '- Bootstrap resamples fixed-fit game clusters; it does not include training-parameter uncertainty. Cross-book dependence and historical coverage/selection remain limitations. NHL has only 92 full-cohort test games.',
        '- R5-03 may only motivate a fresh prospective frozen paper protocol with synchronized main-line prices. Do not tune this cutoff or replay these exposed seasons until significant. No probability/ranking/selection/runtime/flag was shipped; tonight’s live behavior is unchanged.', '',
        'Reproduce offline:', '', '```bash',
        'python3 research/edge_lab/r5_run.py', 'python3 research/edge_lab/r5_validate.py', 'python3 research/edge_lab/r5_report.py', '```', '',
        'All source database opens use file:...?mode=ro, uri=True. No network/Odds API/authenticated Kalshi/order/RFQ calls, no routines/process restarts or kills, and no push. Only research files are changed. Validation: full `python3 -m pytest -q tests/ -p no:cacheprovider` — **1,488 passed, 1 skipped, 49 subtests passed**, 69.93 seconds. Research price/artifact/inference audit also passed.', '']
    (OUT/'RESULTS_R5.md').write_text('\n'.join(lines))
    if discoveries:
        survivor=['# R5 statistical discovery — go rule NOT passed', '',
            '**R5-03 endpoint C survives BH at the median offered price; no R5 hypothesis is go-qualified.** This file records the required statistical survivor without treating a sparse selected subset as a deployment approval.', '',
            '| Hypothesis / endpoint | n | Games | Effect | 95% game-cluster CI | p | Nine-test BH q |',
            '|---|---:|---:|---:|---|---:|---:|']
        for d in discoveries:
            survivor.append(f"| {d['hypothesis']} / {d['endpoint']} | {d['n']} | {d['games']} | {number(d['effect'],True)} | {interval(d,True)} | {d['p']:.4f} | {d['q']:.4f} |")
        survivor += ['', 'Exact policy: NHL player_points candidate logit offset from median paired-book no-vig plus fixed ridge20 intercept/strike terms and synchronized SOG/points price features; trained only 2023–24/2024–25. Choose highest candidate EV side at the lower observed median book price, EV≥3% and absolute candidate-minus-no-vig probability gap≥3pp; one bet/player/game. Completed 2025–26 test only. Selected record 52 wins, 15 losses, all Unders. Bootstrap: 9,999 whole-game draws, seed 20261332; nine-endpoint BH.', '',
            '**Why it is not GO:** 67<200 bets and 47<100 games. Candidate LL gain vs simple market/strike calibration is −0.0016323 [−0.0033514,+0.0000885], q=.9975; Brier also loses. The all-contract NHL cohort has only 92 games. Its raw-book LL interval crosses zero and q=.2246. No incremental forecast advantage over calibration, no independent CLV, no live-incumbent win and no blind confirmation.', '',
            'Use: candidate for a separately preregistered, prospectively frozen paper replication on new games. Keep this exact historical result as exposed evidence; no retuning or profitable-subset expansion. **No runtime implementation or live promotion.** Any future integration must be default-OFF and apply only to eligible future dates; no current slate/list regeneration.', '',
            'Existing gap-scan numeric paper GO flags are separately documented in RESULTS_R5.md/r5_validation.json. Missing verified adjusted payouts and sharp-close receipts prevent certifying the integrity part of its go rule. It is not a second certified survivor.']
        (OUT/'R5_SURVIVOR.md').write_text('\n'.join(survivor)+'\n')
    negative=ROOT/'research/NEGATIVE_RESULTS.md'
    text=negative.read_text()
    entries=[]
    for h in result['hypotheses']:
        marker=f"## 2026-10-29 — Edge R5 {h['id']}"
        if marker in text:continue
        a,b,c=[h['endpoints'][k] for k in 'ABC']
        entries += [marker+' — '+names[h['id']], '',
            f"Preregistered local commit 383a68f; train {h['train_n']:,}/{h['train_games']} earlier-season contracts/games, 2023–24+2024–25; completed 2025–26 chronological OOS n={a['n']:,}/{a['games']} games, historically exposed, not blind. New fixed feature, no October retune. Median observed offered prices, >=2 books; cross-stat inputs same-book/same-snapshot. 9,999 whole-game bootstrap draws; one BH q=.10 across all nine R5 endpoints.", '',
            f"LL gain vs median NV {number(a['effect'])} {interval(a)}, p={a['p']:.4f}, q={a['q']:.4f}; vs identical-cohort market/strike calibration {number(b['effect'])} {interval(b)}, p={b['p']:.4f}, q={b['q']:.4f}. Selected median-price ROI {number(c['effect'],True)} {interval(c,True)}, n={c['n']}/{c['games']} games, p={c['p']:.4f}, q={c['q']:.4f}.", '',
            ('Verdict: **go-rule failure, statistical paper lead retained**. NHL ROI endpoint C survives FDR, but n<200 and games<100, and candidate loses to nuisance calibration in LL and Brier. Do not label this a measured rejection of the ROI lead; do not promote. Required discovery record: research/edge_lab/R5_SURVIVOR.md.' if h['id']=='R5-03' else 'Verdict: **rejected for promotion**. Candidate adds no reliable out-of-season information beyond earlier-season market/strike calibration; no qualifying median-price ROI gate. No live/runtime changes.'), '',
            'Full protocol, tables, fitted coefficients, provenance, row predictions and audit: research/edge_lab/HYPOTHESES_R5.md, RESULTS_R5.md, results_r5.json, r5_predictions.csv, r5_validation.json; reproducible research-only r5_*.py. No measured entry-to-close CLV from this archive. No DB writes/network/paid calls/orders/process changes/push.', '']
    if entries:negative.write_text(text.rstrip()+'\n\n'+'\n'.join(entries))
    print('Reports rendered; appended',len(entries)//8,'new failure records; FDR discoveries:',len(discoveries))


if __name__=='__main__':
    main()
