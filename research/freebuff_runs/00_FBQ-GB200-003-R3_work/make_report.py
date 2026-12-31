#!/usr/bin/env python3
"""Generate GB200-003-R3 lane report markdown from compact JSON/CSV outputs."""
import json
from collections import Counter
from pathlib import Path

import pandas as pd

WORK = Path("/workspace/master-betting/research/freebuff_runs/00_FBQ-GB200-003-R3_work")
OUT = Path("/workspace/master-betting/research/gb200_zero_miss/lane_reports/00_FBQ-GB200-003-R3.md")

S = json.load(open(WORK / "discovery_summary.json"))
H = json.load(open(WORK / "holdout_eval_refill3.json"))
L = pd.read_csv(WORK / "frontier_refill3.csv")
M = S["meta"]

vc = Counter(r["verdict"] for r in H["results"])
R2Z = json.load(open("/workspace/master-betting/research/freebuff_runs/00_FBQ-GB200-003-R2_work/holdout_eval_refill2.json"))
R2VC = Counter(r["verdict"] for r in R2Z["results"])


def pct(x):
    return "NA" if x is None or pd.isna(x) else f"{float(x):.4f}"


def p0fmt(x):
    return "NA" if x is None or pd.isna(x) else f"{float(x):.3f}"


lines = []
A = lines.append

A("# 00_FBQ-GB200-003-R3 — NBA C_frontier: legs-vs-payout frontier (refill pass 3)\n")
A("**Lane:** C_frontier (NBA only) · **Pass:** refill pass 3 · **Date:** 2026-12-30 (PT) · "
  "**Research only — no bets, no orders, no DB writes, no git push.**\n")

A("## Summary\n")
A(f"- **Scope and data.** NBA only (`sport == \"nba\"`), never pooled. Discovery = "
  f"`real_distinct_legs` `is_holdout == 0`, pregame (`live != True`): **{M['discovery_real_legs']:,} legs, "
  f"{M['discovery_real_dates']} slates, {M['discovery_real_games']} games** (2026-10-21..2026-12-27). "
  f"Secondary real-ask universe = `kalshi_legs_85_95` NBA: **{M['discovery_kalshi_legs']:,} quotes, "
  f"{M['discovery_kalshi_dates']} dates, {M['discovery_kalshi_games']} games** (2026-10-21..2026-12-26). "
  f"Holdout = `is_holdout == 1` pregame: **{H['holdout_rows_nba_pregame']} legs, 2 slates "
  f"(2026-12-28, 2026-12-29), {H['holdout_games']} games**; scored once after the 15-candidate manifest "
  f"was frozen (SHA-256 `{M['frozen_candidate_sha256'][:12]}…`).\n")
A(f"- **Variant count (NEW tests only).** **{M['new_variants_tested']:,} new ticket-shape variants** "
  f"logged in `discovery_ledger.jsonl` (0 duplicates of the 1,731 prior keys; 0 internal duplicates; "
  f"{M['valid_p_variants']:,} with a valid p-value). Families: new_filter2 {M['families'].get('new_filter2')}, "
  f"new_rank2 {M['families'].get('new_rank2')}, kalshi_transfer {M['families'].get('kalshi_transfer')}, "
  f"tie_avg_frontier {M['families'].get('tie_avg_frontier')}, anchor_fill {M['families'].get('anchor_fill')}. "
  f"**Cumulative C_frontier grid = {M['cumulative_variants']:,}** (pass 0: 354 + R2: 1,377 + R3: {M['new_variants_tested']:,}).\n")
A(f"- **Multiplicity:** **0 of {M['new_variants_tested']:,}** new variants pass BH q=0.10 for edge over "
  f"implied ticket price; **0** pass Bonferroni (alpha = {M['bonferroni_alpha_new']:.2e}); **0** pass BH "
  f"q=0.10 on the cumulative {M['cumulative_variants']:,}-variant grid. "
  f"{(L.p_cons < 0.05).sum()} new variants have uncorrected p<0.05 and {(L.p_cons < 0.01).sum()} have p<0.01. "
  f"Smallest new p = {L.p_cons.min():.5f} (`opp_b2b_first` rank, floor≥0.85, k=3) has BH q = "
  f"{L.loc[L.p_cons.idxmin(), 'q_bh_edge']:.3f}.\n")
A("- **Frontier answer, tie-averaged (method fix).** Pass-2 showed every price-grid P0 depends on the "
  "tie-break among equal-price legs. Recomputing the frontier as the average over 25 seeded tie orders "
  "lowers the published P0 values. At meaningful payout ≥1.25x the highest tie-averaged discovery P0 is "
  "**floor≥0.92, k=6: P0 0.892** (implied 0.765, median payout **1.37x**, edge +12.7pp, folds 3/3, p=0.200, "
  "BH q=0.9998; deterministic ticker-asc was 0.941). At payout ≥1.50x: **floor≥0.88, k=8: P0 0.828** "
  "(implied 0.682, payout **1.54x**, edge +14.6pp, folds 2/3, p=0.200). At any payout the highest "
  "tie-averaged P0 is **floor≥0.90, k=1: 0.960** at 1.03x. **No tie-averaged shape passes BH.** "
  "Both frozen tie-averaged candidates scored INCONCLUSIVE on the 2-slate holdout (1/1 and 0/0 slate tickets).\n")
A("- **New rank rules (9 tested).** The raw p-winner is `opp_b2b_first` rank at floor≥0.85, k=3: "
  "**33/33 = 1.000** vs implied 0.857 (payout 1.17x, edge +14.3pp, folds 3/3, p=0.00625, BH q=0.9998). "
  "Red-team shows this is a **near-lock pool artifact, not an edge**: the rule selects 99 near-lock legs "
  "(mean price 0.950, all 99 hit) that overlap heavily with top-3-by-price (96/99 legs hit; 3 misses in "
  "0.97/0.99 ticks). Random tie orders give P0 0.970–1.000. It is not favourable after multiplicity "
  "correction and holdout has no k=3 slate ticket difference (2/2 hit, leg edge +0.75pp over 261 legs). "
  "`spread_large` floor≥0.90 k=4 → 23/25 = 0.920 at 1.25x (edge +10.6pp, p=0.131, 2/3 folds); "
  "`home_first` floor≥0.90 k=6 → 17/19 = 0.895 at 1.39x (edge +15.2pp, p=0.100, 3/3 folds). "
  "All fail BH.\n")
A("- **New filters (15 tested).** Best is `home_only` floor≥0.90 k=3 → **26/27 = 0.963** at 1.17x "
  "(implied 0.865, edge +9.8pp, folds 3/3, p=0.103); frozen and scored on holdout: leg-level edge "
  "**−0.43pp** over 93 legs but 2/2 independent slate tickets hit → **INCONCLUSIVE**. "
  "`composite_avoid_kept` (lane-001 drop-all-8-avoid-flags) floor≥0.90 k=6 → 9/10 = 0.90 at **1.43x** "
  "(edge +16.2pp, folds 3/3, p=0.219); holdout leg edge +1.76pp (n=33), 0 independent tickets → INCONCLUSIVE. "
  "`ex_prop_ast` floor≥0.85 k=8 → 12/15 = 0.80 at 1.52x (folds 3/3, p=0.244). "
  "Lane-001 keep cells: `lane001_keep2` floor≥0.88 k=3 → 5/5 = 1.000 at 1.36x (edge +26.6pp, "
  "folds 3/3, p=0.213) is small-sample (n=5, not frozen); `lane001_keep1` k=1 → 14/14 = 1.000 "
  "at 1.06x (p=0.386). All fail BH.\n")
A("- **New construction `anchor_fill` (anchor ≥0.92/0.94/0.96 + fill to k).** Best discovery: "
  "anchor≥0.92, fill floor≥0.80, k=4 → 24/27 = 0.889 at 1.23x (edge +6.3pp, folds 2/3, p=0.285); "
  "no shape is BH-significant. Frozen candidates scored INCONCLUSIVE (2/2 and 1/1 slate tickets).\n")
A("- **R2 candidates red-teamed on the wider Kalshi 85–95 real-ask universe (new test).** Every R2 frozen "
  "shape that can be expressed there is **negative** on the Kalshi universe: `alt_construction` "
  "(one-per-player floor≥0.85 k=4) discovery P0 0.900 → Kalshi P0 0.727 vs implied 0.813 (**−8.6pp**); "
  "`payout_target` (floor≥0.80 ≥1.25x) 0.892 → 0.709 vs 0.802 (**−9.3pp**); `all_eligible` floor≥0.90 → "
  "0.618 vs 0.704 (**−8.6pp**); `new_floor_price` floor≥0.93 k=5 → 0.692 vs 0.774 (**−8.2pp**); "
  "`alt_construction` floor≥0.85 k=8 → 0.480 vs 0.663 (**−18.3pp**). The R2 real-ticket-leg frontier does "
  "**not replicate** on the wider real-ask quote universe. Rank/filter-dependent R2 shapes (n_tickets, "
  "model_p, band, prot/composite filters) cannot be expressed on that extract.\n")
A("- **New Kalshi-universe variants (170).** Quote-freshness filter `fresh_le30` (quote ≤30 min before tip) "
  "floor≥0.85 k=4 → P0 0.909 (10/11) at 1.23x, implied 0.815, edge +9.5pp, p=0.367; `fresh_le30` k=3 → "
  "0.929 (13/14) at 1.17x, folds 1/2; `props_only` floor≥0.85 k=4 → 0.900 (9/10), p=0.421. "
  "All Kalshi-universe candidates stay transfer-only INCONCLUSIVE (no holdout rows).\n")
A(f"- **Frozen candidate verdicts (15: 12 real-leg + 3 Kalshi-universe transfer).** "
  f"**CONFIRMED = {vc.get('CONFIRMED', 0)}, NOT CONFIRMED = {vc.get('NOT CONFIRMED', 0)}, "
  f"INCONCLUSIVE = {vc.get('INCONCLUSIVE', 0)}.** All 12 real-leg candidates have positive (or near-zero) "
  f"holdout leg-level edges except `home_only` (−0.43pp); none can reach the n≥10 independent-slate gate "
  f"because the holdout has only 2 slates (4 and 6 games). Prior R2 verdicts are unchanged "
  f"(CONFIRMED {R2VC.get('CONFIRMED', 0)}, NOT CONFIRMED {R2VC.get('NOT CONFIRMED', 0)}, "
  f"INCONCLUSIVE {R2VC.get('INCONCLUSIVE', 0)}).\n")
A("- **Bottom line for the 4:30 AM ladder.** No NBA ticket shape is CONFIRMED for edge over implied ticket "
  "price after three passes. The market is roughly fair in the 0.88–0.96 per-leg band (discovery "
  "+0.5pp to +1.3pp, holdout +0.8pp to +3.2pp) and rich below 0.85 and above 0.96. "
  "Best measured ticket shapes at payoff ≥1.25–1.50x are floor≥0.92 k=6 (tie-averaged P0 0.892 at 1.37x) "
  "and floor≥0.88 k=8 (0.828 at 1.54x), both under-powered and not BH-significant. "
  "For Blaine's priority (right side of every 80%+ leg): prefer per-leg prices ≥0.88 (positive leg edge in "
  "discovery and holdout) and avoid 0.80–0.85 props and 0.96–0.99 legs; stack few legs (k≤3) to keep "
  "P(zero misses) high.\n")

A("## Data and method\n")
A("- **Sport filter:** `sport == \"nba\"` only in both extracts. No pooling with NFL/NHL/NCAAB/NCAAF. "
  "`fs_parlay_legs` not used (NBA 85–95 real-vig consensus sparse; synthetic `translated_main_fair` "
  "excluded per CoS-064).\n")
A("- **Ticket shape and payout:** one synthetic ticket per slate date. Pool = NBA pregame legs at/above "
  "the floor, inside a band, or after a leg filter. Take top-k by the chosen rank, max one leg per game "
  "(or per-player/per-mtype alternatives). Ticket hits only if every leg hits (zero misses). "
  "Implied ticket price = product of leg prices (clipped 0.01–0.999). Gross payout = 1/implied. "
  "Edge = P0 − mean implied price; EV/$1 = mean(all_hit × payout) − 1. All prices are real Kalshi asks.\n")
A("- **NEW families in this pass (not in prior 1,731 keys):**\n")
A("  1. `tie_avg_frontier` — floor × k grid re-evaluated as the average over **25 seeded random tie orders** "
  "(breaks the equal-price tie dependence found in pass 2); floors 0.80–0.94 × k=1..8 (49 variants). "
  "p-value uses the date-cluster bootstrap plus exact binomial on the averaged P0.\n")
A("  2. `new_rank2` — 9 new rank rules: `rest_high`, `l5_min_high`, `start_rate_high`, `dnp_low`, "
  "`spread_small`, `spread_large`, `home_first`, `opp_b2b_first`, `conservative` (min(model_p, price)) "
  "× floors 0.80–0.92 × k=1..8 (315).\n")
A("  3. `new_filter2` — 15 new leg filters: `opp_b2b_true`, `rest_eq2`, `dnp0`, `dnp_ge1`, "
  "`start_rate_ge09`, `spread_le5`, `spread_ge10`, `home_only`, `away_only`, `ex_prop_pts`, "
  "`ex_prop_ast`, `no_spread`, `composite_avoid_kept` (lane-001 drop-all-8-avoid-flags), "
  "`lane001_keep1` (price 0.92–0.95 & mp 0.80–0.85), `lane001_keep2` (price 0.89–0.92 & gap 2–5c) "
  "× floors 0.80–0.92 × k=1..8 (525).\n")
A("  4. `anchor_fill` — one anchor leg ≥ anchor_floor (0.92/0.94/0.96, top price) plus top-price fill "
  "legs ≥ fill floor (0.80/0.85/0.88), max 1/game, to total k=3..6 (36).\n")
A("  5. `kalshi_transfer` — on the Kalshi 85–95 NBA quote universe: R2 shape transfer "
  "(one-per-player floor 0.85 k=4 / floor 0.80 k=3; payout-target floor 0.80 targets 1.10–2.00x), "
  "new quote-timing ranks (`quote_early`, `quote_late`) × floors 0.82–0.90 × k=1..8, and new filters "
  "(`props_only`, `game_only`, `side_yes`, `side_no`, `fresh_le30`, `fresh_gt60`) × floors 0.85–0.90 "
  "× k=1..6 (170).\n")
A("- **Folds (discovery only):** F1 ≤2026-12-01; F2 2026-12-02..2026-12-18; F3 ≥2026-12-21. Fold "
  "stability = folds with positive edge over implied price.\n")
A("- **Tests and clustering:** one-sided date-cluster bootstrap (2,000 resamples across slate tickets) "
  "and exact binomial test against mean implied ticket price; conservative p = max of the two. "
  "BH q=0.10 and Bonferroni across all new variants; BH recomputed on the cumulative 2,826 grid. "
  "Leg-level checks cluster by game.\n")
A("- **Holdout protocol:** 15 candidates (family buckets + R2 carry-over `lead_early` floor≥0.80 k=8) "
  "were frozen in `frozen_manifest_refill3.json` (SHA-256 of candidate file recorded) **before** reading "
  "holdout. Holdout rows (`is_holdout == 1`, 2026-12-28..2026-12-29, 290 pregame legs) were scored once. "
  "Verdict rule is the same as pass 0 / R2 and was fixed before reading holdout.\n")

A("## Frontier map — tie-averaged (NBA real Kalshi ticket legs, discovery, pregame)\n")
A("Cell = **tie-averaged P(zero misses) / median gross payout / number of slate tickets** for "
  "`floor_topk` selecting top-k by price, max one leg per game, averaged over 25 seeded tie orders. "
  "Floor = per-leg minimum price; payout = 1 / product of leg prices.\n")
t = L[L.family == "tie_avg_frontier"]
p0 = t.pivot_table(index="floor", columns="k", values="p_zero_miss")
pay = t.pivot_table(index="floor", columns="k", values="median_payout")
nt = t.pivot_table(index="floor", columns="k", values="n_tickets")
ks = sorted(t.k.unique())
A("| Per-leg floor | " + " | ".join(f"k={int(k)}" for k in ks) + " |")
A("|---|" + "---|" * len(ks))
for fl in sorted(t.floor.unique()):
    cells = []
    for k in ks:
        v = p0.loc[fl, k]
        pv = pay.loc[fl, k]
        nv = int(nt.loc[fl, k])
        cells.append(f"{v:.3f} / {pv:.2f}x / {nv}")
    A(f"| {fl:.2f} | " + " | ".join(cells) + " |")
A("")
A("Tie-averaged P0 is lower than the published pass-0/R2 values that happened to sit at the top of their "
  "tie ranges: e.g. floor≥0.92 k=6 went 0.941 (published, pass 0) → **0.892** (tie-averaged); "
  "floor≥0.88 k=8 went 0.875 → **0.828**; floor≥0.85 k=5 went 0.708 → **0.828** (higher, pass 0 value was "
  "a low draw). Use the tie-averaged table as the honest frontier; the per-cell edge and p-value are in "
  "`frontier_refill3.csv`.\n")

A("## Candidate filters (frozen pre-holdout; scored once on holdout)\n")
A("Sport is NBA for every row. `Disc price` is the mean implied ticket price; `Hold n/hit/price` are "
  "independent-slate tickets (one per holdout slate; max 2 slates exist). Rows marked `*` are "
  "Kalshi-universe candidates: the Kalshi extract has no holdout rows, so the holdout columns are a "
  "labelled real-leg transfer diagnostic only and the verdict stays INCONCLUSIVE.\n")
A("| Sport | Rule | Disc n | Disc hit | Disc price | Median payout | Fold stability | Hold n | Hold hit | Hold price | Hold leg edge | Verdict |")
A("|---|---|---:|---:|---:|---:|---|---:|---:|---:|---|---|")
for r in H["results"]:
    b = r["candidate_bucket"]
    c = r["family"]
    src = "*" if r["transfer_only"] else ""
    rule = (f"{r['source'].replace('real_kalshi_ticket_legs','real').replace('kalshi_85_95_universe','Kalshi')} "
            f"{r['policy']} r={r['rank']} fl={r['floor']} k={r['k']}"
            + (f" filt={r['filter']}" if r.get("filter") else "")
            + (f" tgt={r['target']}" if r.get("target") else "")
            + (f" alt={r['alt']}" if r.get("alt") else src))
    d = r["disc"]
    hs = r["hold_slate"]
    hl = r["hold_leg"]
    folds = f"{d.get('folds_edge_pos')}/{d.get('folds_tested')} edge+"
    if d.get("min_fold_p0") is not None:
        folds += f" (min P0 {float(d['min_fold_p0']):.3f})"
    hold_n = "—" if hs["n_tickets"] == 0 else str(hs["n_tickets"])
    hold_hit = "—" if hs["n_tickets"] == 0 else f"{hs['p_zero_miss']:.3f}"
    hold_px = "—" if hs["n_tickets"] == 0 else f"{hs['mean_implied']:.3f}"
    leg_edge = f"{hl['edge']:+.4f} (n={hl['n_legs']})" if hl["n_legs"] else "NA"
    A(f"| NBA | {rule} [{b}] | {d['n_tickets']} | {p0fmt(d['p_zero_miss'])} | "
      f"{p0fmt(d['mean_implied'])} | {d['median_payout']:.2f}x | {folds} | {hold_n} | {hold_hit} | "
      f"{hold_px} | {leg_edge} | **{r['verdict']}**{src} |")
A("")
A(f"Verdict counts: CONFIRMED={vc.get('CONFIRMED', 0)}, NOT CONFIRMED={vc.get('NOT CONFIRMED', 0)}, "
  f"INCONCLUSIVE={vc.get('INCONCLUSIVE', 0)}.\n")

A("### Holdout detail and verdict reasons\n")
A("| Candidate | Discovery P0 | Holdout independent-slate tickets (n / P0) | Holdout combo P0 (n) | Holdout leg edge (p_game) | Verdict reason |")
A("|---|---:|---|---:|---|---|")
for r in H["results"]:
    if "hold_slate" not in r:
        continue
    d = r["disc"]
    hs = r["hold_slate"]
    hc = r["hold_combo"]
    hl = r["hold_leg"]
    combo = "—" if hc["n_tickets"] == 0 else f"{hc['p_zero_miss']:.3f} ({hc['n_tickets']})"
    leg = (f"{hl['edge']:+.4f} (p={hl['p_edge_game']})" if hl["n_legs"] else "NA")
    A(f"| {r['candidate_bucket']} | {p0fmt(d['p_zero_miss'])} | "
      f"{hs['n_tickets']} / {('—' if hs['n_tickets']==0 else f'{hs['p_zero_miss']:.3f}')} | {combo} | "
      f"{leg} | {r['verdict_reason']} |")
A("")

A("## Red-team of prior R2 candidates on the Kalshi 85–95 real-ask universe (new test)\n")
A("R2 frozen real-leg shapes that are expressible on the Kalshi extract (price rank, no band, no "
  "prot/model filter) were rebuilt on the 13,615-quote NBA universe (55 dates, 55 slate tickets). "
  "All are negative there — the real-ticket-leg frontier does not transfer to the broader real-ask "
  "quote universe.\n")
A("| R2 candidate | Policy / rank / floor / k / alt | Disc P0 | Disc implied | Kalshi n | Kalshi P0 | Kalshi implied | Kalshi edge |")
A("|---|---|---:|---:|---:|---:|---:|---:|")
for r in S["r2_frozen_kalshi_transfer"]:
    kt = r.get("kalshi_transfer", {})
    if not kt.get("available"):
        continue
    if not kt.get("n_tickets"):
        continue
    desc = f"{r['policy']} / {r['rank']} / fl={r['floor']} / k={r['k']} / alt={r['alt']}"
    A(f"| {r['candidate_bucket']} | {desc} | {r['disc_p0']:.3f} | {r['disc_implied']:.3f} | "
      f"{kt['n_tickets']} | {kt['p_zero_miss']:.3f} | {kt['mean_implied']:.3f} | {kt['edge']:+.4f} |")
na_rows = [r for r in S["r2_frozen_kalshi_transfer"]
           if not r.get("kalshi_transfer", {}).get("available")]
A("")
A(f"Not expressible on the Kalshi extract ({len(na_rows)} R2 rows: rank `n_tickets`/`model_p`, narrow "
  "price bands, or `prot`/`composite` filters absent from that extract).\n")

A("## Red-team of R3 strongest discovery signals\n")
A("| Signal | Disc n / P0 / payout / edge / p | LOO worst edge | Random-tie P0 range | Selected legs hit / price / edge | Kalshi transfer edge |\n"
  "|---|---|---:|---|---|---|")
for r in S["r3_top_signal_redteam"]:
    sp = r.get("spec", {})
    d = r.get("disc", {})
    if not d:
        continue
    desc = (f"{r['family']}: {sp.get('policy')} r={sp.get('rank')} fl={sp.get('floor')} "
            f"k={sp.get('k')}" + (f" filt={sp.get('filter')}" if sp.get("filter") else ""))
    sel = r.get("selected_legs")
    sel_s = "NA" if not sel else f"{sel['hit']:.4f} / {sel['price']:.4f} / {sel['edge']:+.4f}"
    kt = r.get("kalshi_transfer")
    kt_s = "NA" if not kt else f"{kt['edge']:+.4f} (n={kt['n_tickets']})"
    loo = r.get("loo_worst_edge")
    tie = r.get("tie_rand_p0_range")
    tie_s = "NA" if not tie else f"{tie[0]:.3f}–{tie[1]:.3f}"
    loo_s = "NA" if loo is None else f"{loo:+.4f}"
    A(f"| {desc} | {d['n_tickets']} / {d['p_zero_miss']:.3f} / {d['median_payout']:.2f}x / "
      f"{d['edge']:+.4f} / {d['p_cons']:.4f} | {loo_s} | {tie_s} | {sel_s} | {kt_s} |")
A("")
A("- **`opp_b2b_first` rank at floor≥0.85 k=3 is a near-lock pool artifact.** The 33/33 = 1.000 tickets "
  "select 99 legs at mean price 0.950, all of which hit; top-3-by-price on the same pool selects 99 "
  "legs of which 96 hit (3 misses at 0.97/0.99 ticks). The apparent +14pp edge over implied price comes "
  "from the rank rule re-shuffling among near-locks and avoiding 3 misses by luck, not from a repeatable "
  "opponent-back-to-back signal. It fails BH (q=0.9998).\n")
A("- **`home_only` filter floor≥0.90 k=3** (26/27 = 0.963 at 1.17x, folds 3/3, p=0.103) reversed to "
  "**−0.43pp** leg edge on the holdout (n=93 legs), with 2/2 independent slate tickets hitting; "
  "INCONCLUSIVE, not confirmed.\n")
A("- **`composite_avoid_kept` ticket filter** (lane-001 drop-all-8-avoid-flags applied as a ticket pool) "
  "gives 9/10 = 0.90 at 1.43x (folds 3/3, p=0.219); holdout leg edge +1.76pp (n=33) but 0 independent "
  "tickets can be built (holdout max 6 games, filtered pool smaller) → INCONCLUSIVE.\n")
A("- **`spread_large` rank floor≥0.90 k=4** (23/25 = 0.920 at 1.25x, p=0.131, 2/3 folds) and "
  "**`home_first` rank floor≥0.90 k=6** (17/19 = 0.895 at 1.39x, p=0.100, 3/3 folds) are the best new "
  "meaningful-payout signals; tie ranges in `discovery_summary.json`, both under-powered and not BH-significant; "
  "holdout 2/2 and 1/1 slate tickets hit, leg edges +0.97pp, INCONCLUSIVE.\n")
A("- **R2 carry-over `lead_early` floor≥0.80 k=8** (the pass-2 unmatched shape at 2.07x) was frozen and "
  "scored once: discovery 14/18 = 0.778 vs implied 0.481 (edge +29.7pp, folds 3/3, p=0.0102, BH q=0.989), "
  "holdout 0 independent tickets (needs 8 games; holdout has 4 and 6), leg edge +1.20pp (n=268) → "
  "INCONCLUSIVE.\n")

A("## Leg-level calibration in the 0.80–0.95 band (priority per-leg accuracy)\n")
A("| Source | Price band | n legs | Hit | Mean price | Edge (hit−price) | Games | Edge game-cluster p |")
A("|---|---|---:|---:|---:|---:|---:|---:|")
for b in S["band_table"]:
    A(f"| {b['source']} | {b['band']} | {b['n']} | {b['hit']:.4f} | {b['price']:.4f} | "
      f"{b['edge']:+.5f} | {b['games']} | {b['p_edge_game']} |")
for b in H["holdout_band_table"]:
    A(f"| {b['source']} | {b['band']} | {b['n']} | {b['hit']:.4f} | {b['price']:.4f} | "
      f"{b['edge']:+.5f} | {b['games']} | — |")
A("")
A("Key point for Blaine's 80%+ leg priority: on real discovery legs the 0.88–0.96 bands are slightly "
  "positive (+0.5pp to +1.3pp), 0.80–0.85 is negative (−1.9pp to −2.9pp), 0.96–0.98 is −1.3pp; the "
  "holdout repeats the same shape (+0.8pp to +3.2pp in 0.88–0.96, −0.8pp in 0.85–0.88, −5.6pp at 0.98+; "
  "holdout n is small and 2 dates). The broad Kalshi 85–95 universe is negative in every band. "
  "So the best per-leg side in the 80–95 band is at price ≥0.88 (and ≤0.96), with fewer legs stacked.\n")

A("## Multiple-testing ledger and counts\n")
A("| Item | Count |")
A("|---|---:|")
A(f"| Pass-0 C_frontier variants | 354 |")
A(f"| R2 new variants | 1,377 |")
A(f"| R3 new variants (unique; 0 dupes of prior or internal) | {M['new_variants_tested']:,} |")
A(f"| R3 new variants with valid p-value | {M['valid_p_variants']:,} |")
A(f"| Cumulative variants | {M['cumulative_variants']:,} |")
A(f"| R3 variants pass BH q=0.10 | {M['bh_q10_edge_pass_new']} |")
A(f"| R3 variants pass Bonferroni (alpha {M['bonferroni_alpha_new']:.2e}) | {M['bonferroni_edge_pass_new']} |")
A(f"| Cumulative variants pass BH q=0.10 | {M['bh_q10_edge_pass_cumulative']} |")
A(f"| Frozen candidates scored once on holdout | {H['frozen_candidates']} |")
A(f"| Verdicts | CONFIRMED {vc.get('CONFIRMED',0)}, NOT CONFIRMED {vc.get('NOT CONFIRMED',0)}, INCONCLUSIVE {vc.get('INCONCLUSIVE',0)} |")
A("")
fam_counts = ", ".join(f"{k} {v}" for k, v in sorted(M["families"].items()))
A(f"R3 family mix: {fam_counts}.\n")
A("Full variant ledger: `research/freebuff_runs/00_FBQ-GB200-003-R3_work/discovery_ledger.jsonl` "
  "(compact `frontier_refill3.csv`); red-team results `discovery_summary.json`; holdout results "
  "`holdout_eval_refill3.json`; frozen manifest `frozen_manifest_refill3.json`.\n")

A("## Data used and guardrails\n")
A("| Item | Path | Use |")
A("|---|---|---|")
A("| Distinct real Kalshi ticket legs | `research/gb200_zero_miss/inputs/real_distinct_legs.parquet` | Primary discovery (NBA, is_holdout==0, pregame) and holdout scored once on frozen manifest |")
A("| Kalshi 85–95 pregame universe | `research/gb200_zero_miss/inputs/kalshi_legs_85_95.csv.gz` | Secondary real-ask NBA discovery replication (dates < 2026-12-28); no holdout rows exist |")
A("| Prior R2 work | `research/freebuff_runs/00_FBQ-GB200-003-R2_work/` | Prior 1,377-variant ledger keys (deduped), frozen candidates, red-team baseline |")
A("| Prior pass-0 work | `research/freebuff_runs/gb200_003_nba_c_frontier_work/` | Prior 354-variant ledger keys (deduped) |")
A("| Lane-001 R2 report | `research/gb200_zero_miss/lane_reports/00_FBQ-GB200-001-R2_nba_A_band_s.md` | Composite avoid-flag definition and keep-cell predicates tested as ticket filters |")
A("| Other lane reports / sweep ledgers | `research/gb200_zero_miss/lane_reports/`, `outputs/` | Read for context; no identical test repeated |")
A("")
A("- **CoS-064 guardrails:** (1) no ROI/EDGE claim uses `fs_parlay_legs` synthetic zero-vig "
  "`translated_main_fair` rows; all claims use real Kalshi prices. (2) All joins use extract-provided ET "
  "slate dates (`placed_date` / `date`); no raw UTC `[:10]` slicing. (3) No maker-priced ROI/EDGE claim is "
  "made (taker/ask implied-price comparisons only), so the maker adverse-selection simulator was not required.\n")
A("- **Holdout guardrail:** holdout rows (placed ≥2026-12-28) were not read by `scan_refill3.py`; the 15 "
  "candidates were frozen and SHA-256 verified before `holdout_refill3.py` read holdout once. No "
  "hyperparameter was tuned on holdout.\n")
A("- **Read-only / no side effects:** no `.db` opened or modified; no recorders, live models, ports, or "
  "running processes touched; no bets or orders; no git commit/push. All scripts/outputs are under "
  "`research/freebuff_runs/00_FBQ-GB200-003-R3_work/`; all local Python was lightweight (<200 MB RAM, "
  "vectorized scan 55s). No raw prediction dumps created.\n")

A("## Limitations and next tests\n")
A("- **Holdout is tiny (2 slates, 10 games, 290 pregame legs), so independent-slate ticket n≤2; k=8 shapes "
  "cannot be built on holdout at all.** Every non-Kalshi candidate is under-powered; holdout leg-level "
  "checks (n up to 268) are the only reasonably powered check.\n")
A("- **Tie-order sensitivity is now quantified for the frontier.** Use the tie-averaged table; published "
  "pass-0/R2 P0 values were single tie-order draws. Random tie averaging changes several headline values "
  "by 3–5pp. Future passes should report tie-averaged P0 by default.\n")
A("- **No shape replicates on the wider Kalshi 85–95 real-ask universe.** The real-ticket-leg positive "
  "bands may reflect selection of more-liquid legs; any promoted rule needs a unified real-ask leg "
  "universe with exact quote timing, not just the ticket-leg extract.\n")
A("- **Next refill:** extend the holdout with post-2026-12-29 slates (5+ slates) so k≥3 independent-slate "
  "tickets can be scored; pre-register tie-averaged floor≥0.92 k=6 / floor≥0.88 k=8; test `home_only`, "
  "`composite_avoid_kept`, `spread_large` rank and `home_first` rank on that longer holdout; and test the "
  "Kalshi `fresh_le30` quote-freshness filter on a matched 85–95 real-ask universe with holdout rows.\n")

OUT.write_text("\n".join(lines) + "\n")
print("wrote", OUT, len("\n".join(lines)), "chars")
