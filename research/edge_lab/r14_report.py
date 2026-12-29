"""Render frozen R14 evidence; append only this round's negative-result entry."""
from pathlib import Path
import json
import os

ROOT = Path(__file__).resolve().parents[2]
HERE = ROOT/'research/edge_lab'
RUN = ROOT/'research/loop_runs/edge_r14_2026-11-02'


def signed(x, percent=False):
    return 'NA' if x is None else f'{x:+.2%}' if percent else f'{x:+.8f}'


def interval(e, percent=False):
    return f'{signed(e["effect"], percent)} [{signed(e["ci"][0], percent)}, {signed(e["ci"][1], percent)}]'


def main():
    r = json.loads((HERE/'results_r14.json').read_text())
    audit = json.loads((RUN/'validation.json').read_text())
    assert audit['status'] == 'PASS'
    lines = [
        '# Edge R14 — exposure/rate dependence', '',
        '**NOT_GO. No FDR survivor, no promotion. All R14 flags OFF.**', '',
        f'Preregistered `{r["prereg_commit"]}` before R14 feature construction, fits or tests. '
        'Six hypotheses / 24 endpoints, one BH family at q=.10. Fixed 2023/2024 season training, '
        'completed 2025 season chronological OOS. Actual lower observed median sportsbook payouts with vig; '
        '9,999 whole-game bootstrap draws per endpoint. Zero network/Odds API calls or spend.', '',
        'The candidate retains the pairing between prior minutes/TOI and smoothed per-minute production. '
        'The matched base receives the independent product of exactly those two marginal observations. '
        'Both mixture means equal the prior mean count. Candidate adds only paired-minus-independent '
        'logit tail to the matched market-offset regression. This isolates dependence beyond independent '
        'exposure/rate mixtures; variance and higher moments can differ. No dispersion or zero-hurdle '
        'parameter is fitted. Prior starter/reserve groups are disjoint and use earlier boxes only.', '',
        '| ID / target | OOS rows/games | Bets/games | Median ROI [95% CI] | ROI p/q | Incremental LL [95% CI] / q |',
        '|---|---:|---:|---|---|---|']
    labels = ['NBA points, prior starters', 'NBA points, prior reserves', 'NBA rebounds', 'NBA assists', 'NBA threes', 'NHL SOG']
    for h, label in zip(r['hypotheses'], labels):
        b, c = h['endpoints']['B'], h['endpoints']['C']
        n = h['scores']['candidate']
        lines.append(f'| {h["id"]} {label} | {n["n"]}/{n["games"]} | {c["n"]}/{c["games"]} | '
                     f'{interval(c, True)} | {c["p"]:.4f}/{c["q"]:.4f} | {interval(b)} / {b["q"]:.4f} |')
    lines += ['',
        'All six incremental log-loss and Brier point estimates deteriorate. NBA rebounds alone clears '
        'the selected size minimum: 281 bets/168 games, 139 wins/142 losses, ROI −4.96% '
        '[−17.24%, +7.33%]. It fails both profit and incremental forecast gates. Every incremental-score '
        'and ROI q-value is 1.0. No live change is warranted.', '',
        'NBA threes improves LL versus raw no-vig by +.00105113 [+.00002289, +.00206600], '
        'nominal p=.0212 but round-wide q=.5088, while losing to the matched independent-mixture base. '
        'NHL SOG has descriptive +53.62% ROI [+0.25%, +108.70%], but only 9 bets/8 games; '
        'the preregistered <30-game rule assigns p=q=1. It is not a statistical survivor or independent '
        'evidence for NHL points. No NHL points historical target or known 66-bet family was retested.', '',
        '## Coverage and exact inference', '',
        '| ID | Training rows/games | Training dates | OOS dates | W–L / selected sides |',
        '|---|---:|---|---|---|']
    for h in r['hypotheses']:
        bets = h['bet_summary']
        lines.append(f'| {h["id"]} | {h["train_n"]}/{h["train_games"]} | {h["train_dates"]} | '
                     f'{h["test_dates"]} | {bets["wins"]}–{bets["losses"]} / {bets["sides"]} |')
    lines += ['',
        'The panel has 45,666 training rows and 23,452 OOS forecasts. Games overlap across targets and '
        'hypotheses; these sums are not independent game counts. All unquoted earlier valid appearances '
        'are eligible history, last25/min10, strictly before the earliest quote UTC date and target UTC '
        'date. Missing counts, DNP and zero exposure do not become statistical zeros. Source revisions '
        'and historical first-publication times remain uncertified.', '',
        'Policy is frozen: highest candidate side EV, >=3% EV and >=3pp absolute candidate–no-vig gap, '
        'one modal player/game/market contract. Games are drawn whole, keeping every contribution and '
        'using sampled sum/count ratios. CIs are marginal; p-values test positive gains and are corrected '
        'once across all24 endpoints. Fixed-fit bootstrap omits training uncertainty.', '',
        '| ID | Endpoint | N/games | Effect [95% CI] | p | BH q |',
        '|---|---|---:|---|---:|---:|']
    for h in r['hypotheses']:
        for key, e in h['endpoints'].items():
            lines.append(f'| {h["id"]} | {key} | {e["n"]}/{e["games"]} | {interval(e, key=="C")} | {e["p"]:.4f} | {e["q"]:.4f} |')
    lines += ['',
        'A=LL gain over median paired no-vig; B=incremental LL gain over independent mixture; '
        'C=median-price flat-unit ROI; D=incremental Brier gain. Full coefficients, standardization, '
        'scores, exclusions, prices, source and artifact hashes are in `results_r14.json`.', '',
        '## Easy rungs and 80%+ probabilities', '',
        'The registered descriptive standard-rung cohorts have 469 NBA points rows, 1,468 rebounds, '
        '1,966 assists, 959 threes and 752 NHL SOG rows. These are actual posted strikes, often the '
        'modal line for low-volume players; a small numeric rung does not make it an 80% proposition. '
        'There are zero Over p0>=.80 contracts and zero candidate Over>=.80 forecasts. The only '
        'candidate 80%+ bucket is 3 threes Unders/3 games, all hits, descriptive and insufficient.', '',
        'Consequently R14 does not test or repair the observed live 80%+ alt-line overconfidence. '
        'X3/W38 already tested broad explicit-book shrinkage and high/easy-floor tiers; R14 does not '
        'recycle those exposed fits. A new forward high-tail study needs immutable issued probabilities '
        'joined to exact-strike contemporaneous paired median-book quotes, plus later captured closes. '
        'Do not manufacture a no-vig anchor by extrapolating a main line.', '',
        '## GO, current live and prior-state review', '',
        'GO requires >=200 bets/100 selected games AND positive lower CIs and q<=.10 on all A/B/C/D. '
        'None passes. Historical matched base is not the live model; archived current-live pairs are '
        'unavailable for this cohort. No superiority over current live is demonstrated. Archived pregame '
        'prices are closing proxies; no independent later close or entry-to-close CLV was measured. '
        'All R14 flags remain OFF; no serving hook or next-slate promotion was created.', '',
        'The full negative index and R5–R13 state were reviewed before registration. W31/N absence '
        'roles, W36/N minutes mixtures, E early-clinch, G intensity (including NFL/CFB), O2 NHL/Kalshi, '
        'generic rest/travel and W37/X4/DEEP recorded movement were excluded as already exposed. '
        'Exposure–rate pairing at a fixed mean is the narrow new test. It is historical exploratory '
        'evidence, not a blind prospective replication.', '',
        'November2 review contains 19 recent real combos, all labeled lost, and source-specific '
        'high-tail overconfidence. The current pick scorecard has 95,187 settled rows/161 games, '
        'ROI −2.93% [−10.54%, +5.44%]. News-lag has zero picks; outside-model providers have zero '
        'forward captures. Existing paper angles remain unqualified; plans are paper rather than '
        'executed evidence. Matchup FINAL_REPORT and GAP_REGISTER promote nothing and require '
        'current-incumbent/as-of/selector certification. None of this supplies R14 GO.', '',
        '## Forward capture and validation', '',
        'Start unmodified capture: **24 entries / 2 settled selected bets / 1 settled game / 0 added**, '
        'with 12 pending forecasts. The ledger count is all eligible forecasts; settlement count is '
        'selected bets, so these are different denominators. This supersedes the prompt’s earlier '
        '12/0 snapshot. End capture and full-suite outcomes are recorded in the requested run STATUS. '
        'No frozen forward model, protocol or existing ledger bytes were manually edited.', '',
        f'Independent validation PASS: {audit["raw_history_quote_outcome_rows"]:,} raw history/quote/outcome rows, '
        f'{audit["oos_predictions"]:,} OOS forecasts, {audit["fit_gradient_forecast_checks"]} '
        f'fit/gradient/forecast checks, all24 bootstrap/BH endpoints, {audit["hashed_source_files"]:,} hashed source files. '
        'Validator reconstructs cohort completeness, raw histories and mixed tails using incomplete gamma '
        'rather than runner Poisson survival, and independently checks fits, actual observed median '
        'prices, policies and inference. It never imports the R14 runner.', '',
        'The initial full suite had two fixture failures: feed override and first-name alias tests '
        'inherited current real injury statuses through the default snapshot database. Their fixture '
        'environments now point MB_SNAPSHOT_DB at their own temporary directory. Both modules pass '
        '(30 tests/16 subtests); the final complete-suite result is in STATUS and pytest.log. '
        'Initial failure evidence is preserved in pytest_initial.log. These edits change tests only.', '',
        '```bash',
        'OPENBLAS_NUM_THREADS=1 python3 research/edge_lab/r14_run.py',
        'OPENBLAS_NUM_THREADS=1 python3 research/edge_lab/r14_validate.py',
        'python3 research/edge_lab/r14_report.py',
        'OPENBLAS_NUM_THREADS=1 pytest -q',
        '```', '',
        'Canonical result: `research/edge_lab/results_r14.json`. The requested `results_r13.json` '
        'basename is also written inside `research/loop_runs/edge_r14_2026-11-02/`, preserving '
        'the original R13 result. Raw receipts/panels/predictions and audit logs are there. '
        'The previous R13 STATUS is retained as `previous_R13_STATUS.md` before the explicitly '
        'requested STATUS destination receives the R14 summary. Local commits only; no push.', '']
    (HERE/'RESULTS_R14.md').write_text('\n'.join(lines))
    if r['survivors']:
        (HERE/'R14_SURVIVOR.md').write_text('# R14 statistical survivor\n\n'+
            '\n'.join(f'{h["id"]}: GO={h["go"]}; {interval(h["endpoints"]["C"], True)}; '
                      'new exposure/rate hypothesis, not recurring NHL points evidence.'
                      for h in r['hypotheses'] if h['roi_bh_discovery'])+'\n')
    heading = '## 2026-11-02 — Edge R14 exposure/rate dependence — NOT_GO'
    negative = ROOT/'research/NEGATIVE_RESULTS.md'
    if heading not in negative.read_text():
        entry = '\n'+heading+'\n\nPreregistered **65d4aab** before features/fits/tests. '
        entry += ('Six fixed cohorts: NBA points prior starters/reserves, rebounds, assists, threes, NHL SOG. '
                  'New paired exposure/per-minute-rate mixture versus independent product mixture, '
                  'same marginal observations and equal count means; matched base already gets independent '
                  'mixture. Not a minutes-only/dispersion/hurdle/role mean refit. Strict2023/2024 fit, '
                  'completed2025 chronological OOS; lower observed median actual prices,9999 WHOLE-game '
                  'draws, ONE24-endpoint BH q=.10. No FDR survivor; no promotion; all R14 flags OFF.\n\n')
        entry += '| ID | Cohort | Bets/games | Median ROI [95%CI] | ROI p/q | Incremental LL/q |\n|---|---|---:|---|---|---|\n'
        for h, label in zip(r['hypotheses'], labels):
            b, c = h['endpoints']['B'], h['endpoints']['C']
            entry += f'| {h["id"]} | {label} | {c["n"]}/{c["games"]} | {interval(c, True)} | {c["p"]:.4f}/{c["q"]:.4f} | {signed(b["effect"])} / {b["q"]:.4f} |\n'
        entry += ('\nAll six incremental LL/Brier point gains negative. Rebounds alone clears200/100 '
                  'but loses4.96% ROI; threes raw-book LL nominalp=.0212 becomesq=.5088 and incremental '
                  'scores deteriorate. NHL SOG9bets/8games positive descriptive CI hasp=q=1 under the '
                  '<30game rule, not a survivor. Zero Over80% market/candidate rows: modal low numeric '
                  'rungs cannot test high-confidence alt recalibration. No current-live historical pairs '
                  'or measured later-close CLV. Exposed historical OOS, not blind confirmation; '
                  'historical source publication vintage uncertified. NHL points recurring family '
                  'not retested. Start frozen capture24entries/2settled selected bets/1game/0added; '
                  'end capture/full pytest in requested edge_r13 STATUS. Independent raw/forecast/bootstrap '
                  'validation PASS. See RESULTS_R14.md/results_r14.json; requested results_r13 basename '
                  'under edge_r14 run preserves prior R13. Zero network/Odds spend; no live, frozen pick, '
                  'bet, placement or frozen forward model/protocol edits.\n')
        fd = os.open(negative, os.O_WRONLY | os.O_APPEND)
        try:
            payload = entry.encode()
            assert os.write(fd, payload) == len(payload)
        finally:
            os.close(fd)


if __name__ == '__main__':
    main()
