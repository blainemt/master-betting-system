"""Render R13 result and append the round's negative ledger entry once."""
from pathlib import Path
import json
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]

def fmt(x,percent=False):
    return 'NA' if x is None else (f'{100*x:+.2f}%' if percent else f'{x:+.8f}')

def main():
    r=json.loads((HERE/'results_r13.json').read_text())
    lines=['# Edge R13 — crossed player/opponent identities','',
        '**NOT_GO. No FDR survivor; no promotion. All R13 flags OFF.**', '',
        f'Preregistered `{r["prereg_commit"]}` before any R13 panel/fit/test. Six fixed hypotheses, exactly 24 endpoints, ONE Benjamini–Hochberg family at q=.10. Strict season-start 2023/2024 training and completed 2025 chronological OOS; previously exposed history, not blind confirmation. Actual lower observed median-book prices with vig; 9,999 whole-game bootstrap draws per endpoint. Zero network/Odds API calls or spend.', '',
        'Candidate adds player × inferred opponent coefficients to a matched logistic-offset base with player, own-team, opponent, home and strike main effects. Pair columns need three distinct earlier training games. No outcome-dependent category selection or holdout refit. This tests the interaction, rather than attributing base player or generic opponent effects to it.', '',
        '| ID / target | OOS rows/games | Bets/games | Median ROI [95% CI] | ROI p/q | Incremental LL [95% CI] / q |',
        '|---|---:|---:|---|---|---|']
    for h in r['hypotheses']:
        a,b,c,d=[h['endpoints'][k] for k in 'ABCD']
        lines.append(f'| {h["id"]} {h["sport"]} {h["target"]} | {a["n"]}/{a["games"]} | {c["n"]}/{c["games"]} | {fmt(c["effect"],True)} [{fmt(c["ci"][0],True)}, {fmt(c["ci"][1],True)}] | {c["p"]:.4f}/{c["q"]:.4f} | {fmt(b["effect"])} [{fmt(b["ci"][0])}, {fmt(b["ci"][1])}] / {b["q"]:.4f} |')
    lines += ['', 'All 24 q-values are 1.0. Four NBA measured markets exceed 200 bets and 100 selected games, but every ROI interval includes zero and all incremental proper-score intervals include zero. NHL shots has 348 bets but only 69 selected games; its ROI and score intervals also include zero. PRA has no eligible real quotes (all four endpoints unavailable p=1); it is not a measured null and was not replaced.', '',
        'No NHL points target was constructed or tested. The recurring 66-bet/47-game family was not retested. R13 supplies no independent positive evidence and no blind prospective replication.', '',
        '## Data coverage and interpretation', '',
        '| ID | Training rows/games | Training dates | OOS dates | OOS seen-pair rows | W–L |',
        '|---|---:|---|---|---:|---:|']
    for h in r['hypotheses']:
        bet=h.get('bet_summary',{})
        lines.append(f'| {h["id"]} | {h.get("train_n",0)}/{h.get("train_games",0)} | {h.get("train_dates")} | {h.get("test_dates")} | {h.get("seen_pair_test_n",0)} | {bet.get("wins",0)}–{bet.get("losses",0)} |')
    lines += ['', 'Only about one fifth of NBA OOS rows have an admitted training pair (NHL: 13/1290). Pair-sparse candidate refitting can change main effects even for unseen pairs; such rows are retained, as preregistered. No post-hoc seen-pair-only test was run. The size rule counts selected bets/games, not all contracts or nominal category counts.', '',
        'Own franchise is the last-known franchise from two strictly earlier played boxes, agreeing and recent within 14 days. All quote teams must agree; unmatched, short, stale and changing membership abstain. The inferred opponent is the other quoted team. A trade directly between those two franchises can fool this proxy; no target box was used to repair membership. Raw historical box revision times and as-issued roster identity are uncertified. These are predictive proxy tests, not causal player-defender estimates.', '',
        'Exclusion counts by market, full price/history receipts, all fitted category dictionaries/coefficients, forecast probabilities, and all 24 effect/CI/p/q values are in `results_r13.json` and the loop artifacts. Shared source DB was unchanged across the extraction snapshot.', '',
        '## GO, live comparator and closing lines', '',
        'Every hypothesis fails the frozen GO rule: >=200 bets/100 games plus positive lower CIs and q<=.10 on A (LL versus median no-vig), B (incremental LL), C (median ROI) and D (incremental Brier). No current-live comparison is available on this historical cohort; separate base effects are not the live model. No candidate qualifies for promotion. No flags or serving hooks were created; existing live configuration is retained.', '',
        'The saved pregame prices are closing proxies. No independent later closing snapshot or entry-to-close CLV was measured. Neither beating closing lines nor beating the current live model was demonstrated.', '',
        '## Prior-state and forward review', '',
        'R9/R10/R11/R12 add no independent historical edge. Matchup E already covers early-clinch; N covers minutes mixtures, announced absences/on-off and role/archetype interactions; G covers NFL/CFB intensity, O2 covers granular NHL/Kalshi candidates. None is rerun here. Paper news/capper angles lack certified forward GO: current news_lag has 0 picks; outside_models has 0 forward captures for both providers. Frozen pick scorecard is 86,497 settled rows/132 games, ROI −3.08% with CI crossing zero, and cannot certify a new angle. Numeric gap-scan counts do not repair missing payout/close integrity. Early-season spreads lack a qualifying real-price/independent-close test; existing paper angles remain NOT_GO.', '',
        'Forward capture at start: **12 entries / 0 settled / 0 added**, all 12 pending. Frozen R7 model/protocol/ledger were not manually edited. End capture and final suite/audit status are recorded in `research/loop_runs/edge_r13_2026-10-31/STATUS.md`.', '',
        '## Reproduce and audit', '',
        '```bash', 'OPENBLAS_NUM_THREADS=1 python3 research/edge_lab/r13_run.py',
        'OPENBLAS_NUM_THREADS=1 python3 research/edge_lab/r13_validate.py',
        'OPENBLAS_NUM_THREADS=1 pytest -q', '```', '',
        'The independent validator does not call the R13 fitter, feature builder or inference code. It reconstructs membership from raw boxes, checks original modal quote/outcome receipts and observed median payouts, rebuilds sparse designs, checks training gradients/objectives and OOS forecasts, and independently reproduces all whole-game draws and the single BH adjustment. Validation and full-suite logs are in the loop directory. No frozen picks, real bets, placement code or shared data writes are part of R13.', '']
    (HERE/'RESULTS_R13.md').write_text('\n'.join(lines))
    negative=ROOT/'research/NEGATIVE_RESULTS.md';text=negative.read_text();heading='## 2026-10-31 — Edge R13 crossed player/opponent identities — NOT_GO'
    if heading not in text:
        entry='\n'+heading+'\n\nPreregistered **d0679a9** before panels/fits/tests. Six fixed relational player × inferred opponent identity models conditional on separate player/team/opponent/home/strike effects; pair columns >=3 earlier training games, ridge20. Strict2023/2024 fit, completed2025 chronological OOS; real lower observed median payouts,9999 WHOLE-game draws, ONE24-endpoint BH q=.10. No endpoint survives FDR (all q=1); all R13 flags OFF, no promotion. Recurring NHL points-family history was not retested: NHL target is SOG only.\n\n'
        entry+='| ID | Target | Bets/games | ROI [95%CI] | ROI p/q | Incremental LL/q |\n|---|---|---:|---|---|---|\n'
        for h in r['hypotheses']:
            b=h['endpoints']['B'];c=h['endpoints']['C']
            entry+=f'| {h["id"]} | {h["sport"]} {h["target"]} | {c["n"]}/{c["games"]} | {fmt(c["effect"],True)} [{fmt(c["ci"][0],True)}, {fmt(c["ci"][1],True)}] | {c["p"]:.4f}/{c["q"]:.4f} | {fmt(b["effect"])} / {b["q"]:.4f} |\n'
        entry+='\nFour NBA measured targets clear200bets/100games but fail ROI and incremental-score CIs. PRA unavailable (0actual quotes), not a measured null; NHL SOG lacks100selected games and fails score/ROI gates. Last-known team proxy from two earlier agreeing appearances/14day freshness can misidentify direct trades; no target membership/absence leakage repair. Only~20%NBA OOS and13/1290NHL rows have admitted pair history. No timestamp-safe current-live paired comparator or later-close CLV; no independent prospective evidence. No NHL points or recurring-family retest. Start capture12entries/0settled; end status and independent audit/full pytest in edge_r13 loop STATUS. Zero network/Odds calls/spend, no live/frozen pick/bet/placement changes. RESULTS_R13.md/results_r13.json, r13_run.py/r13_validate.py contain reproducible details.\n'
        negative.write_text(text+entry)
if __name__=='__main__':main()
