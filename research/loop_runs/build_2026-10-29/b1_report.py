"""Render B1's frozen offline validation artifacts. No database/network access."""
import json
from pathlib import Path

OUT=Path(__file__).parent
R=json.loads((OUT/'B1_results.json').read_text())
F=json.loads((OUT/'B1_refit.json').read_text())


def number(v):return '—' if v is None else f'{v:.5f}'
def interval(v):return 'unavailable' if v is None else '['+', '.join(f'{x:+.5f}' for x in v)+']'
def gain(m,key):
    v=m['gain_vs_live'][key]
    return f"{v['mean']:+.5f} {interval(v['ci95'])}"


def losses_table(v):
    lines=['| Model | n / games | Brier | Log loss | Brier gain vs incumbent (95% CI) | Log-loss gain (95% CI) |',
           '|---|---:|---:|---:|---|---|']
    for name,m in v.get('models',{}).items():
        lines.append(f"| {name} | {v['n']} / {v['games']} | {m['brier']:.5f} | {m['logloss']:.5f} | {gain(m,'brier')} | {gain(m,'logloss')} |")
    return lines


def reliability(v):
    lines=['| Model | Band | n / games | Stated | Hit | Hit − stated 95% game CI |', '|---|---|---:|---:|---:|---|']
    for name,m in v.get('models',{}).items():
        bands={b['band']:b for b in m['reliability']}
        for label in ['0.75-0.80','0.80-0.85','0.85-0.90','0.90-0.95','0.95-1.00']:
            b=bands.get(label)
            if b is None:lines.append(f'| {name} | {label} | 0 / 0 | — | — | unavailable |');continue
            lines.append(f"| {name} | {b['band']} | {b['n']} / {b['games']} | {b['stated']:.1%} | {b['hit']:.1%} | {interval(b['hit_minus_stated_ci95'])} |")
    return lines


sections=[('Past-only W29 replay','oos_past_only_replay'),('Current live floor_cal retrospective diagnostic','current_live_retrospective_diagnostic'),('Recorded pregame pick_log models (fill timestamps)','saved_pregame_pick_log'),('Ledger exact ticker/probability matches','ledger_exact_pick_log_matches')]
tables=['# B1 detailed score and reliability tables','',
        'Positive gain means lower loss than the matched incumbent. Whole-game paired percentile bootstrap: 4,000 draws, seed 102901, marginal 95% CIs. Nested rungs and players stay together. One-game CIs are unavailable; tiny game counts remain weak evidence. Splits use game start PT date.','',
        'The four-model panels always use identical contracts. The incumbent is the stated comparator in each panel; only W29 is past-only replay. Current live parameters are retrospective, and pick_log shown_at is a fill timestamp. No panel certifies the originally served current floor_cal model.']
for title,key in sections:
    for fold,v in [('pooled',R[key]['pooled']),*R[key]['by_pt_date'].items()]:
        tables+=['',f'## {title}: {fold}','']+losses_table(v)+['']+reliability(v)
for key in ['softer_only','soft_ask_cohort']:
    tables+=['',f'## W29 {key}','']+losses_table(R[key])+['']+reliability(R[key])
for key,v in R['gate_diagnostic'].items():
    tables+=['',f'## Gate diagnostic {key} (book >=80%, descriptive; different selected cohorts)','']+losses_table(v)
(OUT/'B1_TABLES.md').write_text('\n'.join(tables)+'\n')

coverage=R['coverage']
summary=['# B1 — Book-anchored NB floor pricer (2026-10-29)', '',
         '**Implemented as a report-only second opinion. No promotion: BOOK_FLOOR_GATE remains default OFF.** Book-NB does not establish both-loss improvement in the soft-floor cohort or recorded-model panel. The 50/50 blend is promising, but tiny saved-model samples, reused dates and missing forecast/version provenance prevent a certified live-incumbent claim. Model %, rankings and selections retain their incumbent behavior with the flag unset.','',
         '| Market | Frozen report r | Pre-Oct refit floor rows | Earlier-season fit r | 2025-26 test rows / games | NB Brier gain vs Poisson, 95% CI |',
         '|---|---:|---:|---:|---:|---|']
for key,v in F['markets'].items():
    summary.append(f"| {key} | {F['sizes'][key]:g} | {v['refit_n']:,} | {v['train_r']} | {v['holdout_n']:,} / {v['holdout_games']} | {v['brier_gain_vs_poisson']:+.5f} {interval(v['gain_ci95'])} |")
summary+=['',
          'Historical check fits only dates before 2025-08-01 and tests 2025-08-01 through 2026-09-30. October Kalshi tests use a separate deployment refit on all available dates strictly before 2026-10-01. Fit objective: Brier on predefined strictly softer floors (same grid as T1). Each player/game can contribute multiple nested floors; counts above are floor rows, not independent games. NHL points 1+ dispersion can only be learned from main lines above 0.5: only 308 refit rows and 68 held-out rows, CI crossing zero. When the main line is 0.5, 1+ equals the supplied book probability exactly.','',
          'Median anchors were rebuilt from paired odds_hist source rows through read-only SQLite; the ideas cache’s market_p is an arithmetic mean. Latest per-book source timestamps must be at least five minutes before source commence. 7,219 late source rows excluded; 63 cached modal contracts lacking an exact normalized source name excluded. Modal strike/outcomes come from the supplied joined cache. Main lines in master/snapshots lack an explicit main-line label: use the modal strike across latest paired snapshots per book, ties closest no-vig to 50%, then lower strike; median no-vig across books at that strike. This is a documented main-line proxy, never a nearest-floor quote. Integer/push-ambiguous lines are unavailable.','',
          f"Coverage: W29 {coverage['w29_total']:,} graded rungs → {coverage['timestamp_safe_book']:,} supported book matches → {coverage['past_only_replay_model']:,} past-only comparator rows / 43 games. Missing safe paired main-line proxy: {coverage['exclusions']['no_timestamp_safe_paired_main_proxy']:,}; unsupported markets: {coverage['exclusions']['unsupported_market']:,}. Current literal NBA live replay: {coverage['current_literal_model']:,} / 25 games, retrospective only. Additional graded saved plans: {coverage['additional_graded_plan_rows']}.",'',
          f"Ledger: 220 total, 93 graded and 127 ungraded. Its saved observations have no forecast timestamp. Exact ticker/probability matches to pregame pick_log recover {R['ledger_exact_pick_log_matches']['pooled']['n']} rows / 3 games with book coverage. Separately found 99 graded Kalshi over-model records in pick_log; 11 were in-game and excluded, leaving 88 distinct pregame contracts, {coverage['saved_pick_book_matched']} book matched / 9 games. The recorded timestamp is a fill time; the historical model version and generation time are not independently retained. Ledger rows are a subset, never pooled again as independent data.",'',
          'All October book inputs are <= the retained rung timestamp or recorded fill time and strictly < game start, paired at exactly one book/fetch/strike. No cross-time Over/Under pairing. Fit nothing on an October holdout. W29 uses earlier-month floor_cal parameters, not the final current artifact; NHL points there is a diagnostic, whereas daily_plan supports NHL SOG. Literal current NBA floor_cal uses prior-date means and current shape/posthoc, so is reported separately and cannot justify promotion. Reused October dates are not fresh blind validation.','',
          'Relevant W29 soft-ask cohort: incumbent >=85%, ask 80–97¢ (numeric proxy; historical complete eligibility/injury flags unavailable).','']+losses_table(R['soft_ask_cohort'])
summary+=['','Recorded pregame probabilities (87 contracts / 9 games; provenance limitation above):','']+losses_table(R['saved_pregame_pick_log']['pooled'])
summary+=['','PT-date book-NB gains against the past-only W29 comparator:','',
          '| PT slate | n / games | Brier gain (95% CI) | Log-loss gain (95% CI) |','|---|---:|---|---|']
for day,v in R['oos_past_only_replay']['by_pt_date'].items():
    summary.append(f"| {day} | {v['n']} / {v['games']} | {gain(v['models']['book'],'brier')} | {gain(v['models']['book'],'logloss')} |")
summary+=['','Full pooled/per-date losses and all requested reliability bands for all four models are in **B1_TABLES.md** and B1_results.json. Paired game bootstrap: 4,000 draws, 95% percentile intervals; positive gain favors the candidate. Selected/dropped gate cohorts are descriptive, not a validated causal gate benefit. Main-line coverage, several very small game panels, date reuse, and missing originally served parameters limit inference.','',
          'Runtime: `book_floor_prob(line, p_over_nv, floor_k, market, league)` returns P(X>=k), or None for unsupported/invalid inputs. Report fields are `book_nb`, `book_nb_anchor` (line, probability, books, timestamps), and `book_nb_provenance`. “Book-NB %” appears in newly generated daily soft-leg and combo Markdown, plus best20 Kalshi rows. Existing plan files without the field render “—” until regenerated. No existing plan or frozen list was regenerated. `BOOK_FLOOR_GATE=1` explicitly excludes known Book-NB <80% from soft rows, combo eligibility and best20 Kalshi candidates; missing book coverage stays eligible under incumbent rules. No environment flag was enabled.','',
          'Validation: '+(OUT/'B1_pytest.log').read_text().strip().splitlines()[-1]+'. Targeted math/timestamp/gate/render/validation checks also pass. Commands: `python3 research/loop_runs/build_2026-10-29/b1_validate.py`; `python3 research/loop_runs/build_2026-10-29/b1_report.py`; `python3 -m pytest -q tests/ -p no:cacheprovider`. No orders/RFQs/auth calls, paid calls, DB writes, commits, pushes, frozen-list edits or process changes. App 428808 and recorder 103032 remain running.','',
          'Exact files changed/created by B1 (best20.py is shared; parallel B4 additions were preserved):','']
files=['engine/book_floor.py','scripts/daily_plan.py','scripts/best20.py','tests/test_book_floor.py','research/NEGATIVE_RESULTS.md']
files += ['research/loop_runs/build_2026-10-29/'+name for name in ['b1_validate.py','b1_report.py','B1_SUMMARY.md','B1_TABLES.md','B1_refit.json','B1_results.json','B1_predictions.json','B1_saved_predictions.json','B1_ledger_audit.json','B1_validation.log','B1_pytest.log']]
summary += ['- `'+path+'`' for path in files]
(OUT/'B1_SUMMARY.md').write_text('\n'.join(summary)+'\n')
