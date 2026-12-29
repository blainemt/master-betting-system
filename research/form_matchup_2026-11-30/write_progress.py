"""Write an explicitly incomplete, outcome-free progress report and status table."""
import csv
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
FORMS = [f'F-{weight}-{window}' for weight in ('EQ', 'MW') for window in (3, 5, 10, 20)]
MATCHUPS = ['M-DVP', 'M-PACE', 'M-RATE', 'X-PRIM', 'M-DEF', 'SQ-3PM']
TEAMS = [f'TF-{weight}-{window}' for weight in ('EQ', 'MW') for window in (3, 5, 10, 20)] + ['TM-DEF', 'TM-PACE', 'TX-PRIM']


def main():
    inventory = json.loads((HERE / 'inventory_confirm.json').read_text())
    rows = []
    for pool in ('P1', 'P2', 'P3', 'P4', 'P5', 'P6'):
        for coef in (FORMS + MATCHUPS if pool in ('P1', 'P2', 'P3') else TEAMS):
            status = 'blocked-no-data' if coef in ('M-DEF', 'SQ-3PM') else 'not executed'
            rows.append({'pool': pool, 'coefficient': coef, 'family_a_status': status,
                         'family_b_status': status, 'join_status': status,
                         'n_ask': '', 'n_games': '', 'n_days': '', 'delta_ll': '',
                         'brier_vs_ask': '', 'brier_vs_r_prod': '', 'hit_minus_ask': '',
                         'ci_90': '', 'bh_a': '', 'bh_b': ''})
    with (HERE / 'score_status.csv').open('w', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    (HERE / 'betas.json').write_text(json.dumps({'state': 'not fitted; not frozen', 'betas': {},
        'p_base': 'not constructed or frozen', 'holdout_scoring_authorized': False}, indent=2) + '\n')
    lines = ['# Form and matchup — incomplete, no outcome look', '',
             '**Execution is incomplete.** No coefficient has been fitted or scored, and no holdout outcome or Kalshi settlement was opened. No factor has survived or failed. The status `not executed` means work remains; it is not a statistical verdict or a claim that inputs are missing.', '',
             'The locked PREREG and addendum remain unchanged. No production change is justified by this incomplete work; nothing is supported to replace or join R_prod. Paper only.', '',
             '## Quote inventory (metadata only)', '',
             '| Pool | Rows | Games | Days | Dates | Minimum time before start |',
             '|---|---:|---:|---:|---|---:|']
    for key in ('P1', 'P2', 'P3', 'P6-k', 'P4', 'P5', 'P6-r'):
        item = inventory['pools'][key]
        unit = 'h' if key in ('P1', 'P2', 'P3', 'P6-k') else 'min'
        lines.append(f"| {key} | {item['rows']:,} | {item['games']} | {item['days']} | {item['date_min']}–{item['date_max']} | {item['timing_min']:.3f} {unit} |")
    lines += ['', 'P4, P5 and P6-r include the secondary ML slice; primary SPREAD/TOTAL row counts are 9,621, 1,420 and 2,265 respectively. P6 union and deduplication have not been performed. P3 has only 14 games and 7 days in the priced inventory, below the verdict floor. Eligible k_legs asks range from 0.05 to 0.90; no 0.90–0.99 calibration can be inferred from that file.', '',
              'The pre-2026 NFL weekly files for 2020–2025 have 1,693 games, each matched to a schedule date and start time, and no duplicate player-game keys within those annual files. The files have the four requested stat columns. This establishes available historical inputs, not a completed timestamp-safe feature panel. See audit_inputs.json for the annual counts. M-DEF remains blocked pending demonstrable suitable defender or on-court data; SQ-3PM is blocked as specified in the PREREG.', '',
              '## Question 1: is it real?', '',
              'No train baseline, betas, in-sample slopes, official-result OOS estimates, intervals, or Family A tests have been calculated. Blank values in score_status.csv mean unavailable, not zero.', '',
              '| Pool | Every registered coefficient and status |', '|---|---|']
    for pool in ('P1', 'P2', 'P3', 'P4', 'P5', 'P6'):
        subset = [x for x in rows if x['pool'] == pool]
        lines.append(f"| {pool} | " + '; '.join(f"{x['coefficient']}: {x['family_a_status']}" for x in subset) + ' |')
    lines += ['', '## Question 2: is it priced in?', '',
              'No holdout coefficient coverage, Brier or log-loss differences, hit-minus-ask, residual slopes, intervals, or Family B tests have been calculated. Inventory rows above are not coefficient-specific n_ask. The reporting-only high-ask slice has not been evaluated.', '',
              '| Pool | Every registered coefficient and status |', '|---|---|']
    for pool in ('P1', 'P2', 'P3', 'P4', 'P5', 'P6'):
        subset = [x for x in rows if x['pool'] == pool]
        lines.append(f"| {pool} | " + '; '.join(f"{x['coefficient']}: {x['family_b_status']}" for x in subset) + ' |')
    lines += ['', '## Join of the two questions', '',
              '| Pools | Coefficients | Join status |', '|---|---|---|',
              '| P1–P3 | M-DEF; SQ-3PM | blocked-no-data |',
              '| P1–P3 | eight prop forms, M-DVP, M-PACE, M-RATE, X-PRIM | not executed |',
              '| P4–P6 | eight team forms, TM-DEF, TM-PACE, TX-PRIM | not executed |', '',
              'No inference can be made that a factor is real, not real, priced in, or not priced in. No BH decisions or confidence intervals exist. The next work is to build and validate strictly pre-tip train features, construct and freeze the plain baseline and every train-only beta, and only then access holdout outcomes for the registered tests.', '',
              '**Confidence:** high in the quoted inventory and the reported NFL-file audit; low in any conclusion about coefficients because the experiment has not been run.', '']
    (HERE / 'REPORT.md').write_text('\n'.join(lines))


if __name__ == '__main__':
    main()
