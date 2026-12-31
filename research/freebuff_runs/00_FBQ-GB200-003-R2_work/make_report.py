#!/usr/bin/env python3
"""Build the GB200-003-R2 markdown lane report from frozen outputs."""
import json
from collections import Counter
from pathlib import Path

import pandas as pd

WORK = Path("/workspace/master-betting/research/freebuff_runs/00_FBQ-GB200-003-R2_work")
OUT = Path("/workspace/master-betting/research/gb200_zero_miss/lane_reports/00_FBQ-GB200-003-R2.md")
PRIOR_HOLD = Path("/workspace/master-betting/research/freebuff_runs/gb200_003_nba_c_frontier_work/holdout_eval.json")

S = json.load(open(WORK / "discovery_summary.json"))
H = json.load(open(WORK / "holdout_eval_refill2.json"))
RT = json.load(open(WORK / "redteam_discovery.json"))
RTN = json.load(open(WORK / "redteam_new_signals.json"))
TIE = pd.read_csv(WORK / "tie_sensitivity.csv")
L = pd.read_json(WORK / "discovery_ledger.jsonl", lines=True)
FC = json.load(open(WORK / "frozen_candidates.json"))
PH = json.load(open(PRIOR_HOLD))

meta = S["meta"]
base = S["baseline_leg_level"]
verdicts = Counter(r["verdict"] for r in H["results"])
hold_by_bucket = {r["candidate_bucket"]: r for r in H["results"]}
prior_hold_by_bucket = {r["candidate_bucket"]: r for r in PH["results"]}
fam_counts = pd.Series([c.get("family") for c in FC]).value_counts().to_dict()


def fnum(x, nd=3):
    if x is None or (isinstance(x, float) and pd.isna(x)):
        return "—"
    return f"{x:.{nd}f}"


def rule_str(c):
    src = "Kalshi" if c["source"] == "kalshi_85_95_universe" else "real"
    if c["policy"] == "band_topk":
        base_s = f"{src} band {c['band']} k={int(c['k'])}"
    elif c["policy"] == "payout_target":
        base_s = f"{src} floor≥{c['floor']:.2f} payout≥{c['target']:.2f}x"
    elif c["policy"] == "all_eligible":
        base_s = f"{src} floor≥{c['floor']:.2f} all-eligible"
    elif c.get("alt") == "per_player":
        base_s = f"{src} floor≥{c['floor']:.2f} k={int(c['k'])} one-per-player"
    elif c.get("alt") == "per_mtype":
        base_s = f"{src} floor≥{c['floor']:.2f} k={int(c['k'])} one-per-mtype"
    elif c.get("alt") == "max2_per_game":
        base_s = f"{src} floor≥{c['floor']:.2f} k={int(c['k'])} max2/game"
    else:
        base_s = f"{src} floor≥{c['floor']:.2f} k={int(c['k'])} rank={c['rank']}"
    if c.get("filter"):
        base_s += f" & {c['filter']}"
    return base_s


def fold_str(disc):
    return f"{int(disc['folds_edge_pos'])}/{int(disc['folds_tested'])} edge+ (min P0 {fnum(disc.get('min_fold_p0'),3)})"


# ---------------- build markdown ----------------
out = []
out.append("# 00_FBQ-GB200-003-R2 — NBA C_frontier: legs-vs-payout frontier (refill pass 2)\n")
out.append("**Lane:** C_frontier (NBA only) · **Pass:** refill pass 2 · **Date:** 2026-12-30 (PT) · "
           "**Research only — no bets, no orders, no DB writes, no git push.**\n")

N_DIFF_PRIOR = int(((TIE[TIE.tag == "prior_frozen"].published_p0 - TIE[TIE.tag == "prior_frozen"].p0_ticker_asc).abs() > 0.005).sum())
out.append("## Summary\n")
out.append(
    f"- **Scope and data.** NBA only (`sport == \"nba\"`), never pooled. Discovery = `real_distinct_legs` "
    f"`is_holdout == 0`, pregame (`live != True`): **{meta['discovery_real_legs']:,} legs, "
    f"{meta['discovery_real_dates']} slates, {meta['discovery_real_games']} games** (2026-10-21..2026-12-27). "
    f"Secondary real-ask universe = `kalshi_legs_85_95` NBA: **{meta['discovery_kalshi_legs']:,} quotes, "
    f"{meta['discovery_kalshi_dates']} dates, {meta['discovery_kalshi_games']} games** (2026-10-21..2026-12-26). "
    f"Holdout = `is_holdout == 1` pregame: **290 legs (307 rows including live), 2 slates "
    f"(2026-12-28, 2026-12-29), 10 games**; scored once after the 30-candidate manifest was frozen "
    f"(SHA-256 `{meta['frozen_candidate_sha256'][:12]}…`).\n")
out.append(
    f"- **Variant count (NEW tests only).** **{meta['new_variants_tested']:,} new ticket-shape variants** logged in "
    f"`discovery_ledger.jsonl` (0 duplicates of the 354 pass-0 keys; 0 internal duplicates; "
    f"{meta['valid_p_variants']:,} with a valid p-value). Families: "
    + ", ".join(f"{k} {v}" for k, v in meta["families"].items()) +
    f". **Cumulative C_frontier grid = {meta['cumulative_variants']:,}** variants "
    f"(pass 0: {meta['prior_variants']} + this pass: {meta['new_variants_tested']:,}).\n")
out.append(
    f"- **Multiplicity:** **0 of {meta['new_variants_tested']:,}** new variants pass BH q=0.10 for edge over implied ticket price; "
    f"**0** pass Bonferroni (alpha = {meta['bonferroni_alpha_new']:.2e}); **0** pass BH q=0.10 on the cumulative 1,731-variant grid. "
    f"23 new variants have uncorrected p<0.05 and 6 have p<0.01, but none survives correction. "
    f"Smallest new p = 0.00356 (`n_tickets` rank, floor≥0.85, k=4) had BH q = 0.989.\n")
out.append(
    "- **Frontier answer (discovery, meaningful payout).** The highest discovery P(zero misses) at median payout ≥1.25x among new shapes "
    "with n≥10 and ≥2 folds is **rank by `n_tickets` (ticket-reuse count), floor≥0.85, k=4, max 1 leg/game**: "
    "**26/27 = 0.963** vs mean implied ticket price 0.744, median gross payout **1.34x**, edge **+21.8pp** "
    "(date-cluster/binomial p=0.0036, folds 3/3, LOO worst +21.1pp, random tie-order edge +18.1pp to +25.6pp). "
    "At payout ≥1.50x: `n_tickets` rank, floor≥0.85, k=6 → **20/22 = 0.909** at **1.60x**, implied 0.641, edge +26.8pp "
    "(p=0.0048, folds 3/3). At payout ≥2.00x: **rank by earliest placement (`lead_early`), floor≥0.80, k=8** → "
    "**14/18 = 0.778** at **2.07x**, implied 0.481, edge +29.7pp (p=0.0102, folds 3/3, LOO worst +27.3pp). "
    "**All three fail BH.** The two frozen `n_tickets` shapes scored on holdout are INCONCLUSIVE (2/2 and 1/1 slate tickets; ticketed edge not powered); "
    "`lead_early` was not frozen/scored on holdout in this pass. `n_tickets` is an extract-context field computed over all "
    "tickets/dates (including later tickets), so it is a diagnostic, not a deployable pregame filter.\n")
out.append(
    "- **Frontier answer excluding extract-context `n_tickets`.** Best new shape at payout ≥1.25x: **one leg per player "
    "(alternative diversification), floor≥0.85, k=4** → **27/30 = 0.900** at 1.29x, implied 0.778, edge +12.2pp "
    "(p=0.075, folds 3/3); holdout both slates: 1/2 hit. **Payout-target greedy construction** (floor≥0.80, target ≥1.25x, "
    "mean k=4.76) → **33/37 = 0.892** at 1.29x, implied 0.800, edge +9.2pp (p=0.112, folds 3/3, tie-range edge +1.1pp to +14.6pp); "
    "holdout both slates hit (2/2). **`not_prot & model_cov`, floor≥0.80, k=4** → **18/19 = 0.947** at 1.25x, "
    "implied 0.802, edge +14.5pp (p=0.087, folds 3/3, LOO worst +13.3pp); **holdout 0/1 independent ticket (one slate, 4 legs) → "
    "NOT CONFIRMED** (holdout leg-level edge still +2.9pp over 38 legs).\n")
out.append(
    "- **Prior candidates red-teamed — tie-order fragility is the main finding.** Every pass-0 frontier shape is "
    "**tie-sensitive**: price grids have many equal-rank/equal-price legs, so \"top-k, max 1/game\" depends on which tied leg "
    f"the sort keeps. Recomputing the 13 pass-0 frozen candidates with a deterministic ticker-ascending tie-break changes {N_DIFF_PRIOR} of 13 "
    "published P0 values; across 25 seeded random tie orders all 13 vary. Example: prior `best_p0_payout_ge_1.25` "
    "(floor≥0.92, k=6) published **16/17 = 0.941**, ticker-asc **14/17 = 0.824**, random-tie range **0.706–0.941** "
    "(edge range **−5.9pp to +17.6pp**); prior `best_p0_payout_ge_1.50` (floor≥0.88, k=8) published **0.875**, "
    "range **0.688–0.938** (edge **+0.6pp to +25.6pp**). Prior headline P0 values sat at the top of their tie ranges. "
    "Prior holdout verdicts are unchanged (INCONCLUSIVE 12, NOT CONFIRMED 1).\n")
out.append(
    "- **Prior discovery sensitivity rows frozen and scored once this pass (5).** `floor_topk rank=mp floor=0.88 k=8` "
    "(published P0 0.875, edge +24.7pp, p=0.031) recomputed under ticker-asc tie-break is **12/16 = 0.750** (edge +12.2pp; "
    "random-tie P0 0.750–0.875); holdout has no slate with 8 games (n=0 tickets), leg-level holdout edge **+0.9pp** → INCONCLUSIVE. "
    "`band[0.88,0.90) k=3` → holdout 0/2 slate tickets, combo P0 0.417 < 0.5×discovery → **NOT CONFIRMED**. "
    "The other 3 prior sensitivity rows are INCONCLUSIVE. **0 CONFIRMED.**\n")
out.append(
    f"- **Frozen candidate verdicts (30 candidates: 25 new-family + 5 prior sensitivity; 22 real-leg, 8 Kalshi-universe transfer).** "
    f"**CONFIRMED = {verdicts.get('CONFIRMED', 0)}, NOT CONFIRMED = {verdicts.get('NOT CONFIRMED', 0)}, "
    f"INCONCLUSIVE = {verdicts.get('INCONCLUSIVE', 0)}.** The two NOT CONFIRMED rows: `filter not_prot&model_cov floor≥0.80 k=4` "
    f"(all independent holdout tickets missed; n=1 slate) and prior `band[0.88,0.90) k=3` (holdout combo P0 0.417 < 0.5×discovery). "
    f"The 8 Kalshi-universe candidates have no holdout rows in the extract; their real-leg holdout transfer legs are listed as diagnostics "
    f"and verdict INCONCLUSIVE.\n")
out.append(
    "- **Conclusion for the 4:30 AM ladder.** No ticket shape is CONFIRMED for edge over implied ticket price. The market is roughly "
    "fair to slightly rich at 80–95c per leg; the frontier falls as k rises (e.g. new price-rank floors: P0 0.946 at k=1, "
    "0.914 at k=2, 0.912 at k=3, 0.893 at k=4, 0.800 at k=5 at floor 0.82). Best discovery signals are `n_tickets` ranking "
    "(extract-context, non-deployable), one-per-player diversification, payout-target construction, and placement-earliness ranking "
    "at high payout; none is BH-certified and holdout n is tiny (2 slates). Use them as watch-list hypotheses for the next forward pass, "
    "not as proven edges.\n")

out.append("## Data and method\n")
out.append("- **Sport filter:** `sport == \"nba\"` only in both extracts. No pooling with NFL/NHL/NCAAB/NCAAF. "
           "`fs_parlay_legs` was not used (its NBA 85–95 band has only 28 real-vig `consensus_main` rows ≥0.85; "
           "synthetic `translated_main_fair` rows are excluded per CoS-064).\n")
out.append("- **Ticket shape and payout (all new policies checked against the same discovery data):** one synthetic ticket per slate date. "
           "Pool = NBA pregame legs at/above the floor (or inside a band/with a leg filter). Take top-k by the chosen rank, max one leg per game "
           "by default. Ticket hits only if every leg hits (zero misses). Implied ticket price = product of leg prices (clipped 0.01–0.999). "
           "Gross payout multiple = 1 / implied price. Edge = P(zero misses) − mean implied ticket price; EV per $1 = mean(all_hit × payout) − 1. "
           "All prices are real Kalshi asks/ticket prices; no maker-priced ROI claim is made.\n")
out.append("- **New variant families (not in the pass-0 grid):**\n"
           "  1. `new_floor_price`: 8 finer floors (0.82, 0.84, 0.86, 0.87, 0.89, 0.91, 0.93, 0.945) × k=1..15, price rank (80).\n"
           "  2. `new_band_price`: 8 new narrow price bands ([0.84,0.86), [0.86,0.88), [0.89,0.91), [0.91,0.93), [0.93,0.95), [0.95,0.97), [0.97,0.99), [0.99,1.00)) × k=1..8 (56).\n"
           "  3. `new_rank`: 7 rank rules never tested in pass 0 — raw `model_p`, raw `cal_p`, `edge_model` (model_p−price), `edge_cal`, `n_tickets`, "
           "`lead_early` (earlier placement first), `lead_late` — × 5 floors × k=1..8 (245 non-empty cells).\n"
           "  4. `filter_conditioned`: 22 pre-set leg filters (structural: not_prot, no_b2b, rest≥3d, lead≥1h, model coverage/confirmation, "
           "prop/game-line splits, abs spread, side, period, ticket-reuse count, start rate, minutes, + 2 combos) × 5 floors × k=1..8 (770).\n"
           "  5. `alt_construction`: alternative diversification — one leg per player, one leg per mtype, max 2 legs per game — × floors × k=2..8 (90).\n"
           "  6. `payout_target`: greedy construction that adds top-priced legs (max 1/game) until implied product ≤ 1/target; floors 0.80–0.90 × targets 1.10/1.25/1.50/2.00x (16).\n"
           "  7. `all_eligible`: ticket = all eligible games at floor (variable k); 7 floors.\n"
           "  8. Kalshi-universe replications: 7 new floors × k (56), 8 new bands × k (48), payout-target floors 0.85–0.90 × targets 1.10–1.50x (9).\n")
out.append("- **Tie-breaking:** deterministic `market_ticker`/`kalshi_ticker` ascending within equal rank+price, applied identically in discovery "
           "and holdout. Because equal-price ties are common, a dedicated red-team repeats frozen shapes under 25 seeded random tie orders "
           "(`tie_sensitivity.csv`).\n")
out.append("- **Folds (discovery only):** F1 ≤2026-12-01; F2 2026-12-02..2026-12-18; F3 ≥2026-12-21. Fold stability = folds with positive edge over implied price.\n")
out.append("- **Tests and clustering:** one-sided date-cluster bootstrap (2,000 resamples across slate tickets) and exact binomial test against mean implied "
           "ticket price; conservative p = max of the two. BH q=0.10 and Bonferroni applied across all new variants (and recomputed on the cumulative grid). "
           "Leg-level holdout checks cluster by game.\n")
out.append("- **Holdout protocol:** 30 frozen candidates (SHA-256 verified by `holdout_refill2.py`) were scored once on the 2 holdout slates. "
           "Verdict rule was fixed before reading holdout (same as pass 0): CONFIRMED requires discovery BH q≤0.10 AND 3/3 folds edge+ "
           "AND holdout leg edge≥0 AND holdout independent-slate tickets n≥10 AND holdout P0≥discovery−0.05; NOT CONFIRMED if holdout leg edge<−0.03 "
           "(n≥20), or holdout combo P0<0.5×discovery (combo n≥10), or all independent holdout tickets miss; otherwise INCONCLUSIVE.\n")

# ---------------- frontier map: new finer floors ----------------
out.append("## Frontier map — new finer floors (real Kalshi ticket legs, discovery, price rank)\n")
out.append("Cell = **P(zero misses) / median gross payout / number of slate tickets**. Max one leg per game; top-k by price.\n")
ks_show = [1, 2, 3, 4, 5, 6, 8, 10]
nf = L[(L.family == "new_floor_price") & (L["rank"] == "price") & (L.k.isin(ks_show))]
piv_p0 = nf.pivot_table(index="floor", columns="k", values="p_zero_miss")
piv_pay = nf.pivot_table(index="floor", columns="k", values="median_payout")
piv_n = nf.pivot_table(index="floor", columns="k", values="n_tickets")
hdr = "| Per-leg floor | " + " | ".join(f"k={k}" for k in ks_show) + " |"
out.append(hdr)
out.append("|---|" + "---|" * len(ks_show))
for fl in sorted(nf["floor"].dropna().unique()):
    cells = []
    for k in ks_show:
        if fl in piv_p0.index and k in piv_p0.columns and pd.notna(piv_p0.loc[fl, k]):
            cells.append(f"{piv_p0.loc[fl,k]:.3f} / {piv_pay.loc[fl,k]:.2f}x / {int(piv_n.loc[fl,k])}")
        else:
            cells.append("—")
    out.append(f"| {fl:.3f} | " + " | ".join(cells) + " |")
out.append("")

# ---------------- payout target table ----------------
out.append("## Payout-target greedy construction (real legs, discovery, price rank)\n")
out.append("Add top-priced legs one at a time (max one per game) until implied ticket price ≤ 1/target. "
           "Payout is the median realized (1/prodp); mean k is the average number of legs actually used.\n")
pt = L[L.family == "payout_target"].copy()
out.append("| Floor | Target | n tickets | P0 | Mean implied | Median payout | Mean k | EV/$1 | Folds edge+ | p_cons |")
out.append("|---|---:|---:|---:|---:|---:|---:|---:|---|---:|")
for _, r in pt.sort_values(["floor", "target"]).iterrows():
    out.append(f"| {r['floor']:.2f} | {r['target']:.2f}x | {int(r['n_tickets'])} | {r['p_zero_miss']:.3f} | "
               f"{r['mean_implied']:.3f} | {r['median_payout']:.2f}x | {r['mean_k']:.2f} | {r['ev_per_dollar']:+.3f} | "
               f"{int(r['folds_edge_pos'])}/{int(r['folds_tested'])} | {r['p_cons']:.3f} |")
out.append("")

# ---------------- best new shapes per family / highlights ----------------
out.append("## New-shape discovery highlights (n≥10 tickets, ≥2 folds; not frozen unless listed below)\n")
out.append("| Family | Shape | n | P0 | Mean implied | Median payout | Edge | Folds | p_cons | BH q |")
out.append("|---|---|---:|---:|---:|---:|---:|---|---:|---:|")
high = []
# best p0 at payout>=1.25, >=1.50, >=2.00 and best p_cons per family
for fam in ["new_floor_price", "new_band_price", "new_rank", "filter_conditioned",
            "alt_construction", "payout_target", "all_eligible"]:
    sub = L[(L.family == fam) & (L.n_tickets >= 10) & (L.folds_tested >= 2) & L.p_cons.notna()]
    if len(sub) == 0:
        continue
    pick = [sub[sub.median_payout >= 1.25].sort_values(["p_zero_miss", "p_cons"], ascending=[False, True]).head(1),
            sub[sub.median_payout >= 1.50].sort_values(["p_zero_miss", "p_cons"], ascending=[False, True]).head(1),
            sub[sub.median_payout >= 2.00].sort_values(["p_zero_miss", "p_cons"], ascending=[False, True]).head(1),
            sub.sort_values("p_cons").head(1)]
    for x in pick:
        if len(x):
            high.append(x.iloc[0])
seen_hi = set()
for r in high:
    key = (str(r["family"]), str(r["policy"]), str(r["rank"]), str(r["floor"]), str(r["band"]), str(r["filter"]),
           str(r["target"]), str(r["alt"]), str(r["k"]))
    if key in seen_hi:
        continue
    seen_hi.add(key)
    out.append(f"| {r['family']} | {rule_str({'source': r['source'], 'policy': r['policy'], 'rank': r['rank'], 'floor': r['floor'], 'band': r['band'] if pd.notna(r['band']) else None, 'k': r['k'], 'filter': r['filter'] if pd.notna(r['filter']) else None, 'target': r['target'] if pd.notna(r['target']) else None, 'alt': r['alt'] if pd.notna(r['alt']) else None})} | "
               f"{int(r['n_tickets'])} | {r['p_zero_miss']:.3f} | {r['mean_implied']:.3f} | {r['median_payout']:.2f}x | "
               f"{r['edge']:+.3f} | {int(r['folds_edge_pos'])}/{int(r['folds_tested'])} | {r['p_cons']:.4f} | {r['q_bh_edge']:.3f} |")
out.append("")

# ---------------- frozen candidate table ----------------
out.append("## Candidate filters (frozen pre-holdout; scored once on holdout)\n")
out.append(f"Sport is NBA for every row. `Disc price` is the mean implied ticket price; `Hold n/hit/price` are independent-slate tickets "
           f"(one per holdout slate; max 2 slates exist). `Hold leg edge` is the leg-level hit−price edge in the same floor/band/filter pool "
           f"(game-clustered p in notes). Rows marked `*` are Kalshi-universe candidates: the Kalshi extract has no holdout rows, so the holdout "
           f"columns are a labelled real-leg transfer diagnostic only and the verdict stays INCONCLUSIVE.\n")
out.append("| Sport | Rule | Disc n | Disc hit | Disc price | Median payout | Fold stability | Hold n | Hold hit | Hold price | Hold leg edge | Verdict |")
out.append("|---|---|---:|---:|---:|---:|---|---:|---:|---:|---|---|")
order_fam = ["payout_target", "all_eligible", "alt_construction", "filter_conditioned",
             "new_rank", "new_band_price", "new_floor_price", "prior_redteam",
             "kalshi_new_band", "kalshi_new_floor", "kalshi_payout_target"]
for c in sorted(FC, key=lambda x: (order_fam.index(x.get("family")) if x.get("family") in order_fam else 99,
                                   x["candidate_bucket"])):
    r = hold_by_bucket[c["candidate_bucket"]]
    h = r["hold_slate"]
    hl = r["hold_leg"]
    star = "*" if r["transfer_only"] else ""
    rule = rule_str(c) + (f" [{c['candidate_bucket'].split('__')[-1]}]" if c.get("family") != "prior_redteam" else " [prior-sensitivity]")
    h_n = "—" if h["n_tickets"] == 0 else f"{h['n_tickets']}{star}"
    h_hit = "—" if h["p_zero_miss"] is None else f"{h['p_zero_miss']:.3f}"
    h_price = "—" if h["mean_implied"] is None else f"{h['mean_implied']:.3f}"
    h_leg = "—" if hl["edge"] is None else f"{hl['edge']:+.4f} (n={hl['n_legs']})"
    verdict = r["verdict"]
    if r["transfer_only"]:
        verdict = "INCONCLUSIVE*"
    out.append(f"| NBA | {rule} | {int(c['n_tickets'])} | {c['p_zero_miss']:.3f} | {c['mean_implied']:.3f} | "
               f"{c['median_payout']:.2f}x | {fold_str(c)} | {h_n} | {h_hit} | {h_price} | {h_leg} | **{verdict}** |")
out.append("")
out.append("Verdict notes:\n")
for c in FC:
    r = hold_by_bucket[c["candidate_bucket"]]
    if r["verdict"] != "INCONCLUSIVE" or r["transfer_only"]:
        out.append(f"- `{c['candidate_bucket']}` — {r['verdict']} ({r['verdict_reason']}).")
out.append("")

# ---------------- prior red-team tie table ----------------
out.append("## Red-team of prior pass-0 candidates (discovery robustness and tie-order sensitivity)\n")
out.append("All 13 pass-0 frozen candidates were recomputed from discovery rows. `Published P0` is the pass-0 value; "
           "`Ticker-asc P0` is the deterministic tie-break used in this pass; `Random-tie P0 [min–max]` is across 25 seeded tie orders. "
           "`LOO worst edge` = worst leave-one-ticket/leave-one-date-out edge (one ticket per slate). "
           "Prior holdout verdicts were scored once in pass 0 and are shown unchanged.\n")
out.append("| Prior candidate | n | Published P0 | Ticker-asc P0 | Random-tie P0 range | Edge ticker-asc | Random-tie edge range | LOO worst edge | Prior holdout verdict |")
out.append("|---|---:|---:|---:|---|---:|---|---:|---|")
for b in sorted(TIE[TIE.tag == "prior_frozen"].bucket.unique(), key=lambda x: list(TIE.bucket).index(x)):
    tr = TIE[(TIE.tag == "prior_frozen") & (TIE.bucket == b)].iloc[0]
    ph = prior_hold_by_bucket.get(b, {})
    pv = ph.get("verdict", "—")
    pub = tr["published_p0"]
    out.append(f"| {b} | {int(tr['n_tickets'])} | {pub:.3f} | {tr['p0_ticker_asc']:.3f} | "
               f"{tr['p0_rand_min']:.3f}–{tr['p0_rand_max']:.3f} | {tr['edge_ticker_asc']:+.4f} | "
               f"{tr['edge_rand_min']:+.4f} to {tr['edge_rand_max']:+.4f} | "
               f"{tr['edge_rand_min']:+.4f} | {pv} |")
out.append("")
out.append(f"- {N_DIFF_PRIOR}/13 prior shapes change by >0.5pp between published and ticker-ascending tie-break; "
           f"13/13 are tie-sensitive across random tie orders.\n")

# prior sensitivity rows scored this pass
out.append("### Prior discovery-sensitivity rows frozen and scored once on holdout (5)\n")
out.append("| Prior shape | Disc n | Disc P0 (published) | Disc P0 (ticker-asc) | Random-tie P0 range | Disc edge (published) | Hold n | Hold P0 | Hold leg edge | Verdict |")
out.append("|---|---:|---:|---:|---|---:|---:|---:|---|---|")
for c in [x for x in FC if x.get("family") == "prior_redteam"]:
    r = hold_by_bucket[c["candidate_bucket"]]
    tr = TIE[(TIE.tag == "new_frozen") & (TIE.bucket == c["candidate_bucket"])]
    tr = tr.iloc[0] if len(tr) else None
    h = r["hold_slate"]
    hl = r["hold_leg"]
    out.append(f"| {rule_str(c)} | {int(c['n_tickets'])} | {c['p_zero_miss']:.3f} | "
               f"{(tr['p0_ticker_asc'] if tr is not None else float('nan')):.3f} | "
               f"{(f'{tr.p0_rand_min:.3f}–{tr.p0_rand_max:.3f}' if tr is not None else '—')} | "
               f"{c['edge']:+.4f} | "
               f"{'—' if h['n_tickets']==0 else h['n_tickets']} | "
               f"{'—' if h['p_zero_miss'] is None else f'{h['p_zero_miss']:.3f}'} | "
               f"{'—' if hl['edge'] is None else f'{hl['edge']:+.4f} (n={hl['n_legs']})'} | **{r['verdict']}** |")
out.append("")

# ---------------- new signal red-team ----------------
out.append("## Red-team of strongest new discovery signals\n")
out.append("| Signal | Disc n / P0 / payout / edge / p | LOO worst edge | Random-tie edge range | Selected-leg hit / price / edge | Top date / game share | Holdout slate P0 (n) | Holdout leg edge | Caveat |")
out.append("|---|---|---:|---|---|---|---|---|---|")
seen_rtn = set()
for x in RTN:
    spec = x["spec"]
    rtn_key = tuple(str(spec.get(k)) for k in ["source", "policy", "rank", "floor", "band", "k", "filter", "target", "alt"])
    if rtn_key in seen_rtn:
        continue
    seen_rtn.add(rtn_key)
    rt = x["redteam"]
    comp = rt.get("composition", {})
    tr = TIE[(TIE.tag == "new_frozen") & (TIE.bucket == x.get("bucket", ""))]
    # identify matching frozen bucket by spec if available
    name = x["family"] + ": " + rule_str(spec)
    # find holdout result matching spec fields
    match = None
    for c in FC:
        if all((c.get(k) if k not in ("floor", "target") else c.get(k)) == spec.get(k)
               for k in ["policy", "rank", "floor", "band", "k", "filter", "target", "alt"]):
            match = c
            break
    tid = tr.iloc[0] if len(tr) else None
    tie_txt = "—"
    if match is not None:
        tt = TIE[(TIE.tag == "new_frozen") & (TIE.bucket == match["candidate_bucket"])]
        if len(tt):
            tie_txt = f"{tt.iloc[0].edge_rand_min:+.4f} to {tt.iloc[0].edge_rand_max:+.4f}"
    htxt, hleg = "not frozen/scored", "—"
    if match is not None:
        r = hold_by_bucket[match["candidate_bucket"]]
        hs = r["hold_slate"]
        htxt = f"{'—' if hs['p_zero_miss'] is None else f'{hs['p_zero_miss']:.3f}'} (n={hs['n_tickets']})"
        hleg = "—" if r["hold_leg"]["edge"] is None else f"{r['hold_leg']['edge']:+.4f}"
    caveat = "extract-context `n_tickets` (not strictly pregame)" if ("n_tickets" in str(spec)) else ""
    d = x["disc"]
    out.append(f"| {name} | {int(d['n_tickets'])} / {d['p_zero_miss']:.3f} / {d['median_payout']:.2f}x / {d['edge']:+.3f} / {d['p_cons']:.4f} | "
               f"{fnum(rt.get('loo_worst_edge'),4)} | {tie_txt} | "
               f"{fnum(comp.get('leg_hit'),4)} / {fnum(comp.get('leg_price'),4)} / {fnum(comp.get('leg_edge'),4)} | "
               f"{fnum(comp.get('top_date_share_selected_legs'),3)} / {fnum(comp.get('top_game_share_selected_legs'),3)} | "
               f"{htxt} | {hleg} | {caveat} |")
out.append("")
out.append("- **`n_tickets` rank** is the strongest new discovery pattern: re-ranking legs within each slate by ticket-reuse count "
           "puts the most-reused legs first (e.g. floor≥0.85, k=4 → 26/27 P0, edge +21.8pp; k=6 → 20/22, edge +26.8pp). "
           "It is robust to leave-one-ticket-out and to random tie order (min edge +13.2pp at k=6; +18.1pp at k=4), and selected legs hit "
           "99.1%/98.5% vs price 92.8%. **But** `n_tickets` was built by counting distinct tickets containing `(market_ticker, side)` across "
           "the whole extract (including later tickets/dates) — an extract-context/capture-time variable flagged in prior lane reports as not "
           "strictly pregame-known. Treat it as a diagnostic, not a deployable filter.\n")
out.append("- **`lead_early` rank** (earliest placement first) at floor≥0.80, k=8 is the best discovery shape at payout≥2.0x: "
           "14/18 = 0.778 at 2.07x, edge +29.7pp, folds 3/3, LOO worst +27.3pp, selected-leg edge +4.4pp, top-date share 5.6%. "
           "It was **not** in the frozen selection buckets (the family buckets selected by P0 at payout≥1.25/1.50 and by min p); it is not scored "
           "on holdout in this pass and is the top candidate to pre-register for the next refill.\n")
out.append("- **Payout-target construction** is stable to tie order (edge range +1.1pp to +14.6pp at floor≥0.80/target≥1.25x; "
           "+0.6pp to +14.1pp at target≥1.50x) and both holdout slates hit, but it is not BH-significant and the holdout leg edge "
           "is only +1.2pp (n=268). **Alternative per-player diversification** is also tie-robust (floor≥0.80 k=3 edge range +10.5pp to +16.2pp) "
           "but holdout split 1/2 slates.\n")
out.append("- **`n_tickets_le1` / `n_tickets_ge2` filters** share the same extract-context caveat. `ex_prop_pts_ast` and "
           "`not_prot&model_cov` are structural/deployable filters; both looked positive in discovery (floor≥0.85 k=8 P0 0.867; "
           "floor≥0.80 k=4 P0 0.947) but are not BH-significant, and `not_prot&model_cov` missed its single holdout ticket.\n")

# ---------------- multiple testing details ----------------
out.append("## Multiple-testing ledger and counts\n")
out.append("| Item | Count |\n|---|---:|\n"
           f"| Pass-0 C_frontier variants | {meta['prior_variants']} |\n"
           f"| New variants this pass (unique; 0 dupes of pass 0 or internal) | {meta['new_variants_tested']:,} |\n"
           f"| New variants with valid p-value | {meta['valid_p_variants']:,} |\n"
           f"| Cumulative variants | {meta['cumulative_variants']:,} |\n"
           f"| New variants pass BH q=0.10 | {meta['bh_q10_edge_pass_new']} |\n"
           f"| New variants pass Bonferroni (alpha {meta['bonferroni_alpha_new']:.2e}) | {meta['bonferroni_edge_pass_new']} |\n"
           f"| Cumulative variants pass BH q=0.10 | {meta['bh_q10_edge_pass_cumulative']} |\n"
           f"| Frozen candidates scored once on holdout | {len(FC)} |\n"
           f"| Frozen candidates: new-family / prior-sensitivity | {len(FC)-5} / 5 |\n"
           f"| Verdicts | CONFIRMED {verdicts.get('CONFIRMED',0)}, NOT CONFIRMED {verdicts.get('NOT CONFIRMED',0)}, INCONCLUSIVE {verdicts.get('INCONCLUSIVE',0)} |\n")
out.append(f"Frozen-candidate family mix: " + ", ".join(f"{k} {v}" for k, v in fam_counts.items()) + ".\n")
out.append("Full variant ledger: `research/freebuff_runs/00_FBQ-GB200-003-R2_work/discovery_ledger.jsonl` "
           "(and compact `frontier_refill2.csv`); red-team files `redteam_discovery.json`, `redteam_new_signals.json`, "
           "`tie_sensitivity.csv`; holdout results `holdout_eval_refill2.json`; frozen manifest `frozen_manifest_refill2.json`.\n")

out.append("## Data used and guardrails\n")
out.append("| Item | Path | Use |\n|---|---|---|\n"
           "| Distinct real Kalshi ticket legs | `research/gb200_zero_miss/inputs/real_distinct_legs.parquet` | Primary discovery (NBA, is_holdout==0, pregame) and holdout scored once on frozen manifest |\n"
           "| Kalshi 85–95 pregame universe | `research/gb200_zero_miss/inputs/kalshi_legs_85_95.csv.gz` | Secondary real-ask NBA discovery replication (dates < 2026-12-28); no holdout rows exist |\n"
           "| Prior GB200-003 work | `research/freebuff_runs/gb200_003_nba_c_frontier_work/` | Pass-0 ledger (354 keys deduped), frozen manifest (13 candidates), tie red-team baseline |\n"
           "| Prior GB-200 lane reports / sweep ledgers | `research/gb200_zero_miss/lane_reports/`, `outputs/` | Read for context; no identical test repeated |\n"
           "| Historical multi-season legs | `research/gb200_zero_miss/inputs/fs_parlay_legs.parquet` | Not used (NBA 85–95 real-vig consensus sparse; synthetic translated_main_fair excluded) |\n"
           "| Live states | `research/gb200_zero_miss/inputs/live_states_preholdout.jsonl` | Not used (frontier is pregame) |\n")
out.append("- **CoS-064 guardrails:** (1) no ROI/EDGE claim uses `fs_parlay_legs` synthetic zero-vig `translated_main_fair` rows; all claims use real Kalshi prices. "
           "(2) All joins use extract-provided ET slate dates (`placed_date` / `date`); no raw UTC `[:10]` slicing. "
           "(3) No maker-priced ROI/EDGE claim is made (taker/ask implied-price comparisons only), so the maker adverse-selection simulator was not required.\n")
out.append("- **Holdout guardrail:** holdout rows (placed ≥2026-12-28) were not read by `scan_refill2.py`; the 30 candidates were frozen and SHA-256 verified before "
           "`holdout_refill2.py` read holdout once. No hyperparameter was tuned on holdout.\n")
out.append("- **Read-only / no side effects:** no `.db` opened or modified; no recorders, live models, ports, or running processes touched; no bets or orders; no git commit/push. "
           "All scripts/outputs are under `research/freebuff_runs/00_FBQ-GB200-003-R2_work/`; all local Python was lightweight (<200 MB RAM, vectorized scan 41s).\n")

out.append("## Limitations and next tests\n")
out.append("- **Holdout is tiny (2 slates, 10 games, 290 pregame legs), so independent-slate ticket n≤2; k≥8 shapes cannot be built on holdout at all.** "
           "Every non-kalshi candidate is therefore under-powered; holdout leg-level checks (n up to 268) are the only reasonably powered check, and all 22 real-leg "
           "frozen candidates had small positive holdout leg-level edges (+0.41pp to +4.26pp).\n")
out.append("- **Tie-order sensitivity is the main methodological risk for frontier claims.** Every tested shape changes P0 across equal-price tie orders; "
           "the pass-0 published frontier values are one high-end draw. Future frontier definitions should either average over tie orders or use a continuous "
           "rank (e.g. model/edge) with documented tie handling, and report the tie range alongside P0.\n")
out.append("- **`n_tickets` (and `lead_h`-based ranks partially) are extract-context features.** `n_tickets` is a whole-period ticket-reuse count, "
           "not known at placement time for the first ticket on a leg; do not deploy it as a pregame filter without a causal/online approximation. "
           "`lead_early` uses placement time, which is known at placement, but its advantage may reflect sharper/later lines or slate selection — test forward.\n")
out.append("- **Next refill:** pre-register `lead_early` floor 0.80–0.85 k=6–8 (payout 1.8–2.1x), one-per-player floor 0.80–0.85 k=3–4, "
           "payout-target floor 0.80 target 1.25–1.50x, and structural filters (`not_prot & model_cov`, `ex_prop_pts_ast`) on a longer post-2026-12-29 holdout; "
           "also run a unified real-ask 85–95 universe with exact quote timing and re-score the frontier with tie-averaged P0.\n")

OUT.write_text("\n".join(out))
print("wrote", OUT, len("\n".join(out)), "chars")
