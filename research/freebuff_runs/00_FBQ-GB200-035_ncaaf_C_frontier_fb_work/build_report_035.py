#!/usr/bin/env python3
"""Build the GB200-035 C_frontier NCAAF markdown lane report from work outputs."""
import json
import subprocess
from pathlib import Path

import pandas as pd

ROOT = Path("/workspace/master-betting")
OUT = ROOT / "research/freebuff_runs/00_FBQ-GB200-035_ncaaf_C_frontier_fb_work"
BASE_REPORT = ROOT / "research/gb200_zero_miss/lane_reports/00_FBQ-GB200-035_ncaaf_C_frontier_fb.md"

s = json.loads((OUT / "summary_035.json").read_text())
f = pd.read_csv(OUT / "frontier_035_all.csv")
lf = pd.read_csv(OUT / "per_leg_filters_035.csv")
ref = pd.read_csv(OUT / "per_leg_slices_035.csv")


def pct(x, d=2):
    if pd.isna(x):
        return "—"
    return f"{100*x:.{d}f}%"


def pp(x, d=2):
    if pd.isna(x):
        return "—"
    return f"{100*x:+.{d}f}pp"


def money(x, d=2):
    if pd.isna(x):
        return "—"
    return f"{x:.{d}f}x"


def row_cell(name):
    q = f[f.cell == name]
    return q.iloc[0] if len(q) else None


def ticket_row(rule_txt, r, holdout_txt="0 / — / —", verdict_extra=""):
    verdict = r.verdict if "verdict" in r else ("INCONCLUSIVE" if r.disc_pass else "NOT CONFIRMED")
    if verdict_extra:
        verdict = f"{verdict} ({verdict_extra})"
    return (f"| NCAAF | {rule_txt} | {int(r.n_tickets)} | {pct(r.p_zero, 1)} | "
            f"{pct(r.implied, 1)} implied; per-leg ask {100*r.sel_ask:.1f}c; payout {money(r.payout_median)} | "
            f"{int(r.folds_same)}/{int(r.folds_tested)} (F1 {pp(r.f1_edge,1)}, F2 {pp(r.f2_edge,1)}, F3 {pp(r.f3_edge,1)}) | "
            f"{holdout_txt} | **{verdict}** |")


def leg_row(rule, r, verdict_extra=""):
    verdict = r.verdict
    if verdict_extra:
        verdict = f"{verdict} ({verdict_extra})"
    hold = "0 / — / —"
    return (f"| NCAAF | `{rule}` | {int(r.n)} | {pct(r.hit, 2)} | {100*r.ask:.2f}c ask ({100*r.mid:.2f}c mid) | "
            f"{int(r.folds_same)}/{int(r.folds_tested)} | {hold} | **{verdict}** |")


# choose report path respecting no-overwrite / git-tracked guard
target = BASE_REPORT
tracked = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", str(target)],
                         capture_output=True, text=True)
if target.exists() or tracked.returncode == 0:
    for i in range(2, 10):
        alt = target.with_name(target.stem + f"_v{i}" + target.suffix)
        if not alt.exists():
            target = alt
            break

univ = s["universe"]
vc = s["variant_counts"]
mult = s["multiplicity"]
hold = s["holdout"]

lines = []
lines.append("# GB200-035 — NCAAF C_frontier: legs-vs-payout zero-miss frontier")
lines.append("")
lines.append("**Lane:** C_frontier (NCAAF only) · **Date:** 2026-12-30 · "
             "**Research only — no bets, no orders, no DB writes, no git push.**")
lines.append("")
lines.append("## Summary")
lines.append("")
lines.append(f"- **Universe:** NCAAF Kalshi 85–95c pregame extract — **{univ['n']:,} legs, {univ['dates']} slates, "
             f"{univ['games']:,} games, 2026-08-27..2026-11-28** (real asks 0.85–0.95; min 85c, max 95c). "
             f"Holdout rows on/after 2026-12-28: **{univ['holdout_rows_ge_2026_12_28']}** in the main Kalshi extract and "
             f"**0** in `real_distinct_legs.parquet` (cfb n=68, max placed_date 2026-12-26). "
             "Supplemental `real_ticket_legs_export.csv` (ET slate dates): 24 NCAAF rows on/after 2026-12-28 ET, "
             "**13 settled on 2026-12-29 (one game, HOU-ORE), 13/13 hit, mean fill 0.882**; one game cannot form a k≥2 "
             "distinct-game ticket → holdout ticket n=0. **No NCAAF finding can be CONFIRMED.**")
lines.append(f"- **Per-leg baseline (85–95 band):** hit **{pct(univ['hit'],2)}** vs ask **{pct(univ['ask'],2)}** "
             f"(**{pp(univ['edge_vs_ask'])}** vs ask), vs mid **{pct(univ['mid'],2)}** (**{pp(univ['edge_vs_mid'])}** vs mid). "
             "The hit−ask gap is almost entirely the bid-ask spread (taker cost), not market miscalibration.")
lines.append("- **Unfiltered legs-vs-payout frontier (one highest-ask eligible leg per game, max one leg/game, same slate):** "
             "**negative EV vs ask at every floor×leg-count cell**. P(zero misses) falls faster than the payout grows. "
             "Best empirical P(zero misses) at a ≥2.0x median payout is `floor=0.92, k=12`: "
             "P0 **44.4%** vs implied **48.3%** (edge −3.9pp; ROI −7.3%; median payout **2.01x**; n=1,213, 13 slates) → NOT CONFIRMED. "
             "The independent per-leg model (highest-ask leg per game) gives best at ≥2x payout `floor=0.95, k=14`: "
             "P0 **44.4%** at **2.05x** payout, EV **−9.0%** before fees.")
lines.append("- **Highest P(zero misses) at a meaningful payout (≥2.0x) — filtered pool:** "
             "`Spread + 60m + width≤1c, floor=0.85, k=10` (highest-ask leg per game on the 10 big slates with ≥10 qualifying games): "
             "P0 **68.6%** vs implied **45.9%** (+22.8pp), median payout **2.14x**, gross ROI **+52.4%**, n=966 simulated tickets "
             "across 10 slates (345 selected game-legs: hit 94.78% vs ask 92.48%, +2.30pp per leg). "
             "Cluster p=0.014, 3/3 folds, LODO min edge +18.2pp, but only 6/10 slates positive and **it fails BH q=0.10 / "
             "Bonferroni within its family and globally** → **NOT CONFIRMED** (discovery hypothesis only).")
lines.append("- **Other payout points (best filtered shapes):** "
             "at ≥1.5x payout `side=no+60m+width≤1c, floor=0.93, k=8`: P0 **77.0%** at **1.62x** (implied 61.9%, edge +15.2pp, ROI +24.7%, p=0.091) → NOT CONFIRMED. "
             "At ≥3.0x payout `non-Total+side=no+60m+width≤1c, floor=0.85, k=14`: P0 **47.1%** at **3.21x** (implied 30.9%, edge +16.2pp, ROI +58.7%, p=0.091, 4/10 slates positive) → NOT CONFIRMED.")
lines.append("- **Priority — per-leg accuracy 80–95 band / right side:** at the same mean ask (90.06c), "
             "`side=no` hits **88.02%** vs `side=yes` **85.61%**; `Spread` **88.14%** vs `ML` **88.91%** vs `Total` **86.24%**; "
             "`60m` quote **87.72%** vs `30m` **86.63%**; narrow `width≤1c` **88.98%** vs `width>5c` **83.76%** "
             "(wide is mostly spread cost: +1.43pp vs mid). The only slices with positive edge over ask are "
             "`non-Total+60m+width≤1c` (n=2,002, hit **92.06%** vs ask **89.66%**, +2.40pp, 3/3 folds, p=0.00175) and "
             "`Spread+60m+width≤1c` (n=1,702, hit **92.01%** vs ask **89.59%**, +2.42pp, 3/3 folds, p=0.00648). "
             "Both match prior GB200-033 discoveries; both fail global BH across all 632 evaluable variants; no holdout rows.")
lines.append("- **Verdict:** No NCAAF ticket shape or filter is **CONFIRMED**. The unfiltered frontier is priced fairly at mid and "
             "loses the spread at ask. The best discovery shapes (narrow 60m non-Total/Spread legs, compounded to 2–3x) are "
             "**INCONCLUSIVE / NOT CONFIRMED** and need 2026-27 holdout rows before use.")
lines.append("")
lines.append("## Frontier method")
lines.append("")
lines.append("- **Sport filter:** NCAAF only (`kalshi_legs_85_95.csv.gz`, `sport == \"NCAAF\"`); no pooling. "
             "`fs_parlay_legs.parquet` has no NCAAF rows (0), `live_states_preholdout.jsonl` has no NCAAF rows; not used.")
lines.append("- **Per-leg floor:** minimum eligible real ask per leg (0.85, 0.86, …, 0.95). Ask is the real observed Kalshi ask; "
             "no synthetic/fair-price row is used (guardrail CoS-064).")
lines.append("- **Ticket shape:** leg count k ∈ {1,2,3,4,5,6,7,8,10,12,14,16,20} (primary) / {1,2,3,5,8,10,12,14} (filtered). "
             "Within each slate date, eligible legs with ask ≥ floor are deduplicated to **one leg per game** "
             "(highest-ask eligible leg; tie → side=no then ticker). Tickets are k distinct-game legs on the same slate. "
             "Where a slate has C(G,k) ≤ 100 eligible combinations all are evaluated, else 100 deterministic random subsets.")
lines.append("- **P(zero misses):** empirical share of simulated tickets whose k legs all hit (`outcome_hit == 1`). "
             "Implied zero-miss probability = product of leg asks. Edge = empirical P0 − implied P0. "
             "ROI = mean(all_hit × payout − 1) at ask prices. **Payout** = product(1/ask), a multiplicative decimal payout "
             "(stake included, gross); Kalshi combo fees/slippage/liquidity are not modeled. This is not a maker ROI claim; "
             "no maker fill simulation is needed since all prices are taker asks.")
lines.append("- **Inference / folds:** cluster-robust t test over slate dates on the pooled ticket edge (Liang–Zeger sandwich for "
             "weighted mean, df = dates−1); date-cluster bootstrap 95% CI (B=500) reported in JSON/CSV. "
             "Folds: F1 2026-08-27..10-17, F2 2026-10-20..11-07, F3 2026-11-10..11-28 (same as prior lanes). "
             "Fold stability = folds (with ≥20 tickets) whose edge sign matches discovery. LODO = leave-one-date-out min edge.")
lines.append("- **Formal multiplicity families:** A = primary floor×k grid (m_eval=135 of 143); "
             "B = filtered-pool floor×k grid (m_eval=477 of 640); C = 20 per-leg filter rules (all evaluable). "
             f"Global BH/Bonferroni over all **{vc['evaluable_global_m']}** evaluable formal variants. "
             "Evaluable = n_tickets ≥ 100 and dates ≥ 10; small cells stay in the ledger but are skipped, not counted. "
             "BH q=0.10 and Bonferroni α=0.05.")
lines.append("- **Holdout handling:** main Kalshi NCAAF extract has 0 rows ≥ 2026-12-28, so discovery = all rows. "
             "The frozen rule (selected from discovery only: max P0 with median payout ≥ 2.0x, n≥100, dates≥10) is "
             "`Spread+60m+width≤1c|floor=0.85|k=10`; it is scored once on the supplemental export after selection. "
             "Supplemental UTC timestamps were converted to America/New_York ET slate dates before the holdout filter.")
lines.append("")
lines.append("## Per-leg calibration — 80–95% band (reference slices, descriptive)")
lines.append("")
lines.append("| Slice | n | Hit | Ask | Mid | Hit−Ask | Hit−Mid | Folds same sign |")
lines.append("|---|---:|---:|---:|---:|---:|---:|---|")
band_rows = ref[ref.rule.str.startswith("ask_band=")]
for _, r in band_rows.iterrows():
    lines.append(f"| `{r.rule}` | {int(r.n):,} | {pct(r.hit,2)} | {100*r.ask:.2f}c | {100*r.mid:.2f}c | "
                 f"{pp(r.edge_ask)} | {pp(r.edge_mid)} | {int(r.folds_same)}/{int(r.folds_tested)} |")
lines.append("")
lines.append("| Slice | n | Hit | Ask | Mid | Hit−Ask | Hit−Mid | Folds same sign |")
lines.append("|---|---:|---:|---:|---:|---:|---:|---|")
other_rules = ["all_85_95", "side=no", "side=yes", "Spread", "ML", "Total", "width<=1c", "width>5c",
               "quote=60m", "quote=30m", "Spread+60m+width<=1c", "non-Total+60m+width<=1c", "ML+side=yes+60m"]
for rule in other_rules:
    rq = ref[ref.rule == rule]
    if len(rq):
        r = rq.iloc[0]
        lines.append(f"| `{r.rule}` | {int(r.n):,} | {pct(r.hit,2)} | {100*r.ask:.2f}c | {100*r.mid:.2f}c | "
                     f"{pp(r.edge_ask)} | {pp(r.edge_mid)} | {int(r.folds_same)}/{int(r.folds_tested)} |")
lines.append("")
lines.append("## Primary frontier map — all NCAAF legs (floor × leg count)")
lines.append("")
lines.append("Representative rows; the complete 143-cell grid is in `frontier_primary_NCAAF.csv`. "
             "`sel per-leg hit/ask` is the pool of highest-ask eligible legs per game used to build tickets.")
lines.append("")
lines.append("| Floor | k | Sel per-leg hit / ask | Tickets n (slates) | P(zero misses) | Implied P0 | Edge | Median payout | ROI | Folds |")
lines.append("|---:|---:|---|---:|---:|---:|---:|---:|---:|---|")
for fl in [0.85, 0.90, 0.93, 0.95]:
    for k in [1, 2, 3, 5, 8, 10, 12, 14, 20]:
        q = f[(f.family == "frontier_A") & (f.floor == fl) & (f.k == k)]
        if not len(q):
            continue
        r = q.iloc[0]
        lines.append(f"| {fl:.2f} | {k} | {pct(r.sel_hit,2)} / {100*r.sel_ask:.1f}c | {int(r.n_tickets)} ({int(r.n_dates)}) | "
                     f"{pct(r.p_zero,1)} | {pct(r.implied,1)} | {pp(r.edge_hit)} | {money(r.payout_median)} | "
                     f"{pp(r.roi,1)} | {int(r.folds_same)}/{int(r.folds_tested)} |")
lines.append("")
lines.append("**Reading:** higher floor raises per-leg accuracy but the ask rises faster; longer k multiplies the per-leg "
             "negative edge. Unfiltered, P(zero misses) at ≥2x payout is ~31–44% at a ~2.0–2.3x payout. "
             "Best unfiltered at ≥1.5x: `floor=0.92, k=7` P0 68.2% at 1.51x (implied 65.4%, edge +2.8pp, ROI +4.6%, p=0.29, folds 2/3) — NOT CONFIRMED.")
lines.append("")
lines.append("## Best ticket shapes at meaningful payout thresholds (frozen selection rule: max P0 with median payout ≥ threshold, n≥100, slates≥10)")
lines.append("")
lines.append("| Payout ≥ | Scope | Shape (highest-ask leg/game, same slate) | Tickets n (slates) | P(zero misses) | Implied P0 | Edge | Median payout | ROI | Cluster p | Folds | LODO min edge | Verdict |")
lines.append("|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---|")
for th in ["1.5", "2.0", "3.0"]:
    b = s["best_at_payout_any"].get(th)
    p = s["best_at_payout_primary"].get(th)
    if b:
        lines.append(f"| {th}x | Filtered | `{b['cell']}` | {int(b['n_tickets'])} ({int(b['n_dates'])}) | {pct(b['p_zero'],1)} | "
                     f"{pct(b['implied'],1)} | {pp(b['edge_hit'])} | {money(b['payout_median'])} | {pp(b['roi'],1)} | "
                     f"{b['p_hit']:.3f} | {int(b['folds_same'])}/{int(b['folds_tested'])} | {pp(b['lodo_min_edge'],1)} | "
                     f"**{b['verdict']}** (BH {b['bh_pass']}, Bonf {b['bonf_pass']}) |")
    if p:
        lines.append(f"| {th}x | Unfiltered | `{p['cell']}` | {int(p['n_tickets'])} ({int(p['n_dates'])}) | {pct(p['p_zero'],1)} | "
                     f"{pct(p['implied'],1)} | {pp(p['edge_hit'])} | {money(p['payout_median'])} | {pp(p['roi'],1)} | "
                     f"{p['p_hit']:.3f} | {int(p['folds_same'])}/{int(p['folds_tested'])} | {pp(p['lodo_min_edge'],1)} | "
                     f"**{p['verdict']}** |")
lines.append("")
lines.append("## Candidate filters")
lines.append("")
lines.append("Holdout n/hit/price is `0 / — / —` for every rule (no NCAAF holdout tickets). "
             "Price is the market-implied zero-miss probability product(ask) for ticket shapes, and mean real ask for per-leg rules. "
             "Gaps are probability points (not ROI); ROI is gross taker ask pricing.")
lines.append("")
lines.append("### Ticket-shape candidates (ticket rules; n = simulated tickets)")
lines.append("")
lines.append("| Sport | Rule | Discovery n | Discovery hit (P0) | Discovery price | Fold stability | Holdout n / hit / price | Verdict |")
lines.append("|---|---|---:|---:|---|---|---|---|")
ticket_specs = [
    ("**Spread+60m+width≤1c**, floor 0.85, k=10 — best P0 at ≥2.0x payout; 10 big slates", "Spread+60m+width<=1c|floor=0.85|k=10", "p=0.014; fails BH/Bonf; 6/10 slates +"),
    ("**side=no+60m+width≤1c**, floor 0.93, k=8 — best P0 at ≥1.5x payout", "side=no+quote=60m+width<=1c|floor=0.93|k=8", "p=0.091; fails BH/Bonf; 6/10 slates +"),
    ("**non-Total+side=no+60m+width≤1c**, floor 0.85, k=14 — best P0 at ≥3.0x payout", "non-Total+side=no+60m+width<=1c|floor=0.85|k=14", "p=0.091; fails BH/Bonf; 4/10 slates +"),
    ("**all** (unfiltered), floor 0.92, k=12 — best unfiltered P0 at ≥2.0x payout", "all|floor=0.92|k=12", "edge −3.9pp; p=0.81; folds 2/3"),
    ("**non-Total+60m+width≤1c**, floor 0.93, k=2 — smallest p in filtered grid (payout only 1.13x)", "non-Total+60m+width<=1c|floor=0.93|k=2", "p=0.00063; fails BH (m=477 threshold 0.00021); payout 1.13x"),
    ("**Spread+60m+width≤1c**, floor 0.85, k=8 — highest P0 at 1.87x payout", "Spread+60m+width<=1c|floor=0.85|k=8", "p=0.0047; fails BH; 9/13 slates +"),
    ("**Spread+60m+width≤1c**, floor 0.95, k=10 — degenerate cell (2 tickets, 2 slates)", "Spread+60m+width<=1c|floor=0.95|k=10", "n<100: skipped from formal family"),
]
for txt, cell, extra in ticket_specs:
    r = row_cell(cell)
    if r is not None:
        lines.append(ticket_row(txt, r, verdict_extra=extra))
lines.append("")
lines.append("### Per-leg candidate filters (n = legs; threshold-free 85–95 pool)")
lines.append("")
lines.append("| Sport | Rule | Discovery n | Discovery hit | Discovery price | Fold stability | Holdout n / hit / price | Verdict |")
lines.append("|---|---|---:|---:|---|---|---|---|")
for _, r in lf.sort_values("p_ask_t").head(10).iterrows():
    extra = ""
    if r.rule == "non-Total+60m+width<=1c":
        extra = "family BH+Bonf pass; fails global BH/Bonf (m=632); no holdout"
    elif r.rule == "Spread+60m+width<=1c":
        extra = "family BH pass; Bonf fail; fails global; no holdout"
    elif r.rule == "ML+side=yes+60m":
        extra = "p=0.075; fails multiplicity"
    elif r.rule == "non-Total+side=no+60m+width<=1c":
        extra = "p=0.017; fails multiplicity"
    lines.append(leg_row(r.rule, r, verdict_extra=extra))
lines.append("")
lines.append("## Holdout detail")
lines.append("")
lines.append(f"- **Official holdout (slate date ≥ 2026-12-28):** Kalshi 85–95 NCAAF extract max date 2026-11-28 → **n=0**; "
             "`real_distinct_legs.parquet` cfb max placed_date 2026-12-26, `is_holdout` all 0 → **n=0**.")
lines.append(f"- **Supplemental export (not used for selection):** `research/claude_handoff/real_ticket_legs_export.csv` "
             f"converted UTC→America/New_York ET: 24 NCAAF rows on/after 2026-12-28 ET (11 unfinalized on 2026-12-30), "
             f"**13 settled all from one game on 2026-12-29 ET (HOU-ORE), 13/13 hit, mean fill price 0.8823**. "
             f"The frozen rule needs k={hold['frozen_k']} distinct games on one slate; the holdout slate has "
             f"{hold['holdout_max_distinct_games_per_slate']} distinct game → **holdout ticket n=0**. "
             f"Per-leg holdout is one game and cannot confirm or reject any rule; verdict **{hold['verdict']}**.")
lines.append("- Frozen rule selected from discovery only (max P0 at ≥2.0x median payout, n≥100, dates≥10): "
             f"`{s['frozen_rule'].get('cell')}`. It is not favourable under multiplicity (BH/Bonf fail), so the frozen "
             "score cannot promote it; the holdout has no ticket rows.")
lines.append("")
lines.append("## Variant count, multiplicity, and artifacts")
lines.append("")
lines.append(f"- **Formal variants tested: {vc['formal_total']}** = {vc['family_A_primary_frontier']} primary frontier cells (A) "
             f"+ {vc['family_B_filtered_frontier']} filtered frontier cells (B) + {vc['family_C_per_leg_filters']} per-leg filters (C). "
             f"Evaluable (n≥100 and dates≥10): {vc['evaluable_frontier_A']} + {vc['evaluable_frontier_B']} + "
             f"{vc['evaluable_leg_filters_C']} = **{vc['evaluable_global_m']}**; skipped small cells: "
             f"{vc['skipped_small_frontier_A']} + {vc['skipped_small_frontier_B']} + {vc['skipped_small_leg_filters_C']}. "
             f"Descriptive reference slices (not counted): {vc['reference_slices_descriptive']}.")
lines.append(f"- **Multiplicity results (BH q=0.10 / Bonferroni α=0.05 within family and globally across {vc['evaluable_global_m']}):** "
             f"A: {mult['frontier_A_bh_pass']} BH / {mult['frontier_A_bonf_pass']} Bonf / {mult['frontier_A_disc_pass']} discovery pass (folds ok {mult['frontier_A_fold_ok']}); "
             f"B: {mult['frontier_B_bh_pass']} BH / {mult['frontier_B_bonf_pass']} Bonf / {mult['frontier_B_disc_pass']} discovery pass (folds ok {mult['frontier_B_fold_ok']}); "
             f"C: {mult['leg_filter_C_bh_pass']} BH / {mult['leg_filter_C_bonf_pass']} Bonf / {mult['leg_filter_C_disc_pass']} discovery pass; "
             f"**global: {mult['global_bh_pass']} BH, {mult['global_bonf_pass']} Bonferroni pass**.")
lines.append("- The one discovery passer is the per-leg filter `non-Total+60m+width≤1c`: family-wise BH+Bonferroni pass + 3/3 folds, "
             "but it is one of 632 evaluable variants globally (fails global BH/Bonf) and has no holdout rows → **INCONCLUSIVE**, "
             "not usable as a confirmed edge. It replicates the prior GB200-033 `Spread+60m+width≤1c` / non-Total family.")
lines.append("- **Files** (all under `research/freebuff_runs/00_FBQ-GB200-035_ncaaf_C_frontier_fb_work/`): "
             "`gb200_035_c_frontier_fb.py` (analysis), `build_report_035.py` (report), `ledger_035_frontier.csv` (all variants + reference slices), "
             "`frontier_primary_NCAAF.csv` (143-cell primary grid), `frontier_035_all.csv` (A+B), `per_leg_slices_035.csv`, "
             "`per_leg_filters_035.csv`, `summary_035.json`, `frozen_rule_035.json`, `run.log`.")
lines.append("- **Guardrails / limitations:** real Kalshi asks only (no `translated_main_fair`/synthetic-fair ROI claim; no maker claim, "
             "so no maker adverse-selection simulation needed); taker asks are gross of Kalshi combo fees/liquidity; "
             "single NCAAF season (2026), 58 slates heavily concentrated in ~10 big Saturday slates (median 3 games/slate, max 115); "
             "filtered frontier cells with large k exist only on big slates (10 dates) and depend on the highest-ask-leg-per-game "
             "selection rule; simulated ticket draws within a slate share games (cluster inference is by slate date); "
             "no NCAAF holdout tickets exist. No databases opened or modified, no running processes touched, no bets, no git commit/push. "
             "No raw prediction dumps created (compact CSVs/JSONs only).")
lines.append("")

text = "\n".join(lines)
target.write_text(text)
print("report written:", target, "chars:", len(text))
