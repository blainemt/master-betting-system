#!/usr/bin/env python3
"""FBQ-252 step 3: render markdown report and 5-line summary from fbq252 JSON (no new statistics)."""
import json
import os
from pathlib import Path

HERE = Path(os.path.dirname(os.path.abspath(__file__)))
J = HERE / "fbq252_nhl_vs_nba_passive_maker_adverse_selection.json"
MD = HERE / "fbq252_nhl_vs_nba_passive_maker_adverse_selection.md"
SUMMARY = HERE / "fbq252_work" / "summary_5line.txt"

r = json.load(open(J))


def f(v, d=2, pct=False):
    if v is None:
        return "NA"
    if pct:
        return f"{100 * v:+.{d}f}%"
    return f"{v:+.{d}f}" if d >= 0 else f"{v}"


def ci(c, d=2, pct=False):
    if not c or c[0] is None:
        return "NA"
    return f"[{f(c[0], d, pct)}, {f(c[1], d, pct)}]"


L = []
A = L.append
A("# FBQ-252 — NHL vs NBA passive-maker adverse-selection regime split\n")
A(f"**Verdict: {r['verdict']}** (gate not certifiable: see Gate). Generated {r['generated_utc']}.\n")
A("Research only. `data/odds_hist.db` opened read-only (`?mode=ro`); no writes, no bets, no RFQs, no secrets. "
  "All artifacts in `research/freebuff_runs/`.\n")

A("## Bottom line\n")
reg = r["pre_specified_regime_NHL_NFL_p0.40-0.75_bottom50_nonlate"]
mo = reg["markout_net_advantage_all_quotes_in_band_nonlate"]
A(f"- Pre-specified regime (NHL+NFL, p0 in [0.40,0.75], bottom-50% predicted toxicity, non-late window T1-T3), F2 2025-26: "
  f"n_fill(1c)={reg['n_fill_off1']:,} on {reg['n_quotes_matched']:,} matched quotes; maker ROI {f(reg['maker_roi_off1'], 2, True)} "
  f"(CI {ci(reg['maker_ci_date'], 2, True)}), taker ROI on same fills {f(reg['taker_roi_same_quotes'], 2, True)}. "
  f"Maker beats taker by {f(reg['maker_minus_taker'] * 100, 2)}pp, but that gap is mechanical (1c limit + fee gap on identical fills).")
A(f"- Adverse-selection markout (spec net = fee savings + conditional markout) for the same NHL+NFL band, non-late quotes: "
  f"fee savings {f(mo['fee_savings_off1_c'], 2)}c + cond markout {f(mo['cond_markout_off1_c'], 2)}c = net {f(mo['net_advantage_off1_c'], 2)}c "
  f"(date CI {ci(mo['net_advantage_off1_ci_date'], 2)}). Net is negative: NO EDGE condition in the spec is met.")
A("- Sport split: NHL net is closest to zero (-0.04c to -0.22c across bands with n>=100) but still negative in every band. NBA and NFL are clearly negative.")
A("- Replication: this pipeline reproduces FBQ-217 early->late markouts exactly (NBA 5,061 pairs / -2.20c; NHL 2,786 / -1.19c; NFL 7,186 / -1.48c).\n")

A("## Replication of FBQ-217 (early->late, p0 in [0.45,0.80], raw implied, off 1c)\n")
A("| sport | pairs (this) | pairs (FBQ-217) | fill (this) | fill (FBQ-217) | cond markout c (this) | cond markout c (FBQ-217) |")
A("|---|---:|---:|---:|---:|---:|---:|")
for x in r["replication_fbq217"]["this_study"]:
    ref = r["replication_fbq217"]["fbq217_reported"][x["sport"]]
    A(f"| {x['sport']} | {x['n_pairs']:,} | {ref['n_pairs']:,} | {x['fill_off1']:.4f} | {ref['fill_off1']:.4f} | "
      f"{x['cond_markout_off1_c']:+.3f} | {ref['cond_markout_off1_c']:+.3f} |")
A("")

A("## Data and split\n")
d = r["data"]
A(f"- Early->late pairs: **{d['pairs']:,}** (both sides, per line); matched to settled outcomes: **{d['matched_outcome_pairs']:,}**. "
  "Pair construction and definitions are identical to FBQ-217 (raw implied, mean across books per snapshot, early = latest snapshot >360 min, mid = 60-360 min, late = latest pre-tip snapshot <60 min).")
A("- Outcomes: `fs_parlay_legs.parquet` (read-only), matched on ET date + normalized player + market + line; YES = over, verified (0 mismatches vs actual>line). Nov 28-29 excluded.")
A("- Season counts (pairs by season):")
A("")
A("| sport | season | pairs |")
A("|---|---|---:|")
for x in d["season_pair_counts"]:
    A(f"| {x['sport']} | {x['season_odds']} | {x['n']:,} |")
A("")
A("**Deviation from the spec's fold design.** The constructed panel has zero early->late pairs for 2023-24 (odds_hist has zero multi-snapshot NHL events that season and only 12 NBA / 25 NFL multi-snapshot events). "
  "F1 (train 2023-24 -> test 2024-25) therefore has **zero training pairs** and the toxicity predictor is **not estimable** for F1. "
  "2024-25 is reported descriptively (zero-refit, unfiltered). F2 (train 2024-25 -> test 2025-26) is the only estimable predictor fold. 2026-27 has NHL quotes but no outcomes (fs_parlay_legs ends 2026-04-16), so it is markout-only.\n")

A("## Adverse selection by sport x band (all quotes, off 1c)\n")
A("| sport | p0 band | n pairs | tox rate | fill | cond markout c [date CI] | fee savings c | net c (spec) | P(net<=0) |")
A("|---|---|---:|---:|---:|---|---:|---:|---:|")
for x in r["adverse_selection_table_by_sport_band"]:
    if x["n_pairs"] < 20:
        A(f"| {x['sport']} | {x['band']} | {x['n_pairs']} | {x['tox_rate']:.3f} | — | insufficient (n<20) | — | — | — |")
        continue
    A(f"| {x['sport']} | {x['band']} | {x['n_pairs']:,} | {x['tox_rate']:.3f} | {x['fill_off1']:.3f} | "
      f"{f(x['cond_markout_off1_c'])} {ci(x['cond_markout_off1_ci_date'])} | {f(x['fee_savings_off1_c'])} | "
      f"{f(x['net_advantage_off1_c'])} | {x['p_net_le0_date']:.3f} |")
A("")
A("Adverse selection by sport x time-to-tip bucket (entry snapshot, off 1c):\n")
A("| sport | tip bucket | n pairs | fill | cond markout c | net c |")
A("|---|---|---:|---:|---:|---:|")
for x in r["adverse_selection_table_by_sport_tip"]:
    A(f"| {x['sport']} | {x['tip_bucket']} | {x['n_pairs']:,} | {x['fill_off1']:.3f} | {f(x['cond_markout_off1_c'])} | {f(x['net_advantage_off1_c'])} |")
A("")
A("Net = fee savings + conditional markout (spec formula). Fee savings = taker fee at p0 minus maker fee at p0-1c (exact Kalshi schedule). "
  "Mid-prob 1c fee gap is 1c at all bands 0.35-0.80 (see FBQ-217 fee table).\n")

A("## Season-split realized outcomes (zero-refit, unfiltered; matched quotes)\n")
A("| season | sport | band | n matched | fill | maker ROI (fills) [date CI] | taker ROI same fills | taker ROI all matched (unselected) | cond markout c |")
A("|---|---|---|---:|---:|---|---:|---:|---:|")
for x in r["season_split_unfiltered"]:
    A(f"| {x['season']} | {x['sport']} | {x['price_band']} | {x['n_matched']:,} | {x['fill_rate_off1']:.3f} | "
      f"{f(x['maker_roi_filled'], 2, True)} {ci(x['maker_roi_ci_date'], 2, True)} | {f(x['taker_roi_same_fills'], 2, True)} | "
      f"{f(x['taker_roi_all_matched_unselected'], 2, True)} | {f(x['cond_markout_off1_c'])} |")
A("")
A("Taker ROI on the full matched set is about -9.7%: raw implied p0 carries the vig, so the taker baseline is negative. "
  "Taker ROI on the maker's fills is worse than on all quotes, which is realized adverse selection. NHL fills are too few (about 40-100 per season) for tight CIs.\n")

A("## Toxicity predictor (FBQ-218-style, logistic regression, trained per sport on training seasons only)\n")
A("Label: close-minus-open no-vig prob < -0.02. Features: entry-snapshot p0, no-vig p0, cross-book n, std, range, sharp-vs-soft gap (BetOnline/Bovada vs DK/FD/BetMGM), "
  "prior line velocity (NaN if no earlier snapshot), mtt, line, market dummies. Deciles use training-score cut-points (zero-refit).\n")
A("| sport | fold | estimable | n train | train pos | n test | test AUC | note |")
A("|---|---|---|---:|---:|---:|---:|---|")
for x in r["toxicity_models"]:
    A(f"| {x['sport']} | {x['fold']} | {x['estimable']} | {x['n_train']:,} | {x['n_train_pos']} | {x['n_test']:,} | "
      f"{f(x.get('auc_test'), 3) if x.get('auc_test') is not None else 'NA'} | {x.get('reason', 'ok')} |")
A("")
A("AUCs are near 0.5-0.6 and training positives are few (NHL 14, NFL 29): the predictor has little signal in this sample.\n")

A("## Cancel-top-x% filter (F2 only; train-threshold cut; maker off 1c; matched fills)\n")
A("| sports | cancel top | n base fills | n kept | maker ROI base | maker ROI kept | delta ROI [date CI] | markout base c | markout kept c |")
A("|---|---:|---:|---:|---:|---:|---|---:|---:|")
for x in r["filter_cancel_results"]:
    if x["fold"] != "F2":
        continue
    A(f"| {x['sports']} | {x['cancel_top_pct']}% | {x['n_base_fill']:,} | {x['n_kept_fill']:,} | {f(x['maker_roi_base'], 2, True)} | "
      f"{f(x['maker_roi_kept'], 2, True)} | {f(x['delta_roi'] * 100, 2)}pp {ci([v * 100 if v is not None else None for v in x['delta_roi_ci_date']], 2)} | "
      f"{f(x['markout_base_c'])} | {f(x['markout_kept_c'])} |")
A("")
A("Filtering improves markout for NBA and NHL but does not reliably improve realized maker ROI (every delta CI includes zero except NBA cancel-50%, which is negative). "
  "F1 filter results are absent because F1 is not estimable.\n")

A("## Cell-level gate candidates (sport x band x tox decile, off 1c and 2c, F2)\n")
gc = [c for c in r["cells"] if c["fold"] == "F2" and c["eligible"] and c.get("q_bh") is not None]
gc_pass = [c for c in gc if c.get("gate_fold_pass")]
A(f"- Eligible F2 cells (n_fill>=20, offsets 1c and 2c): {len(gc)}. Cells with positive maker ROI, maker-minus-taker CI>0 (date & game), BH q<=0.05: **{len(gc_pass)}**.")
for c in sorted(gc_pass, key=lambda z: -z["maker_roi"])[:12]:
    A(f"  - {c['sport']} {c['band']} decile {c['tox_decile']} off {c['off_c']}c: n_fill={c['n_fill']}, maker ROI {f(c['maker_roi'], 2, True)}, "
      f"diff CI date {ci(c['diff_ci_date'], 2, True)}, BH q={c['q_bh']:.4f}")
A(f"- Three NFL cells pass in F2 with maker ROI about +2% (see list). They are the strongest candidates but are post-hoc picks from the only estimable fold (F2), selected among {len(r['cells'])} total cell records ({len([c for c in r['cells'] if c['fold']=='F2'])} in F2). They have no F1 replication and are not a deployable rule.")
A("- Maker-minus-taker CI > 0 is largely mechanical: 1c limit + fee gap apply to identical fills, so the test does not isolate adverse selection.\n")

A("## Forward checks\n")
for x in r["forward_taker_only_real_ask"]:
    A(f"- Dec 2026 real-ask legs, taker only, zero-refit, {x['sport']}: n={x['n']:,} ({x['date_min']}..{x['date_max']}), "
      f"taker ROI {f(x['taker_roi_at_real_ask'], 2, True)} CI {ci(x['taker_roi_ci_date'], 2, True)}. Maker not evaluated (no early/late quotes).")
fw = r["forward_secondary"]
A(f"- 2026-27 NHL quotes: {fw['n_quotes_markout_only']:,} pairs, markout only (no outcomes available).\n")

A("## Gate and verdict\n")
A("- **EDGE** requires a sport x band x decile cell with positive OOS maker ROI and a maker-vs-taker CI >0 (date and game), BH q<=0.05, in both F1 and F2. "
  "F1 is not estimable, so no cell can pass the two-fold gate. Result: **not met**.")
A("- **DEPLOYABLE FIX** requires a verified sport-by-sport table showing maker-viable vs taker-only regimes. The table above is delivered. No sport x band has a positive net advantage with a CI above zero.")
A("- **NO EDGE** condition (low-tox NHL/NFL mid-prob maker quotes net negative on markout + fee gap): met. The pre-specified regime net is negative, and the maker ROI level is negative (-12.1%).")
A(f"- Verdict: **{r['verdict']}**. Caveat: NHL is the only sport whose net is near zero, with very few fills (fill rate 6-14%, about 40-100 fills per season).\n")

A("## Limitations\n")
for x in r["limitations"]:
    A(f"- {x}")
A("- Multi-snapshot coverage in odds_hist.db: about 9% of NBA events (119 of 1,298) and about 26% of NHL events (100 of 389).")
A("- Entry p0 is raw implied (includes vig). The maker and taker reference prices are approximations, not executable asks.")
A("- Filter AUCs are low. The F2 cell-level candidates are selected post hoc and carry selection bias.\n")

A("## Artifacts\n")
A("- `fbq252_build_panel.py` (pair construction, read-only SQLite, outcome join)")
A("- `fbq252_analysis.py` (markout decomposition, toxicity models, cancel filters, cell gate, regime, season split)")
A("- `fbq252_report.py` (renders this file and the 5-line summary from the JSON)")
A("- `fbq252_nhl_vs_nba_passive_maker_adverse_selection.json` (all metrics, CIs, cells, multiplicity)")
A("- `fbq252_work/pairs_all.parquet` (~1.3 MB pair panel; no large prediction dumps were written)")
A("- Bootstrap B=1000, seed 20261222; date and gid cluster bootstraps; BH and Holm across cell tests.\n")

MD.write_text("\n".join(L) + "\n")

# 5-line summary (numbers from JSON)
reg_roi = reg["maker_roi_off1"]
nhl = [x for x in r["adverse_selection_table_by_sport_band"] if x["sport"] == "NHL" and x["n_pairs"] >= 100]
nba = [x for x in r["adverse_selection_table_by_sport_band"] if x["sport"] == "NBA" and x["n_pairs"] >= 100]
lines = [
    f"1. **OOS metric:** FBQ-252 early->late pairs {d['pairs']:,} (matched {d['matched_outcome_pairs']:,}); pre-specified NHL+NFL p0 in [0.40,0.75], bottom-50% tox, non-late F2 (2025-26): maker ROI {f(reg_roi, 2, True)} vs taker same fills {f(reg['taker_roi_same_quotes'], 2, True)} (n_fill={reg['n_fill_off1']:,}); spec net (fee savings + markout) {f(mo['net_advantage_off1_c'], 2)}c.",
    f"2. **95% CI / multiplicity:** maker-minus-taker CI date {ci(reg['diff_ci_date'], 3, True)}, game {ci(reg['diff_ci_gid'], 3, True)} (mechanical: 1c + fee gap); maker ROI CI date {ci(reg['maker_ci_date'], 2, True)}; B=1000; BH q<=0.05 cells: F1 = 0 (not estimable), F2 = {len(gc_pass)} (all NFL p0 [0.35,0.50), post-hoc, unreplicated); {len(gc)} eligible F2 cells tested.",
    f"3. **Mechanism:** adverse selection is larger than the 1c fee gap: cond markout NBA {f(min(x['cond_markout_off1_c'] for x in nba), 2)}c to {f(max(x['cond_markout_off1_c'] for x in nba), 2)}c, NHL {f(min(x['cond_markout_off1_c'] for x in nhl), 2)}c to {f(max(x['cond_markout_off1_c'] for x in nhl), 2)}c; NHL net per band {f(min(x['net_advantage_off1_c'] for x in nhl), 2)}c to {f(max(x['net_advantage_off1_c'] for x in nhl), 2)}c; toxicity predictor AUC F2 NBA {f(r['toxicity_models'][1].get('auc_test'), 3)}, NHL {f(r['toxicity_models'][3].get('auc_test'), 3)}, NFL {f(r['toxicity_models'][5].get('auc_test'), 3)}; F1 predictor not estimable (zero 2023-24 pairs).",
    f"4. **Verdict:** **{r['verdict']}** (EDGE not certifiable: two-fold gate unmet because F1 is not estimable; NO EDGE condition met: regime net negative, maker ROI negative); DEPLOYABLE FIX table delivered, no maker-viable sport x band found; forward NBA taker-only real-ask ROI {f(r['forward_taker_only_real_ask'][0]['taker_roi_at_real_ask'], 2, True)} (zero-refit).",
    "5. **Artifacts:** `fbq252_build_panel.py`, `fbq252_analysis.py`, `fbq252_report.py`, `.json`, `.md`, `fbq252_work/` (1.3 MB panel); odds_hist.db read-only (mode=ro); no bets, no secrets, no git commit or push.",
]
SUMMARY.write_text("\n".join(lines) + "\n")
print(MD, J, SUMMARY)
