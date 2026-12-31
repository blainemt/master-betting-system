#!/usr/bin/env python3
"""Render the GB200-011 refill lane report from the refill JSON/CSV outputs."""
import json
from pathlib import Path
import pandas as pd

WORK = Path("/workspace/master-betting/research/freebuff_runs/gb200_011_refill1_work")
OUT = Path("/workspace/master-betting/research/gb200_zero_miss/lane_reports/GB200-011_refill1.md")

summary = json.load(open(WORK / "refill_summary.json"))
cands = json.load(open(WORK / "refill_candidates.json"))
hold = json.load(open(WORK / "holdout_scores.json"))
ledger = [json.loads(l) for l in open(WORK / "refill_ledger.jsonl")]
fmap = pd.read_csv(WORK / "refill_frontier_map.csv")

RULE_TEXT = {
    "floor_topk_nodedup": "price floor, top-k by price rank, no game dedup",
    "floor_topk_modelfloor": "model floor (mp >= f), top-k by price rank, dedup by game",
    "band_topk_wide": "wide price band, top-k by price rank, dedup by game",
    "floor_topk": "price floor, top-k by price rank, dedup by game",
}


def rule_desc(c):
    r = RULE_TEXT[c["policy"]]
    if c["policy"] in ("floor_topk_nodedup", "floor_topk_modelfloor"):
        r += " (floor=%.2f)" % c["floor"]
    elif c["policy"] == "band_topk_wide":
        r += " (band=%s)" % c["band"]
    r += ", k=%d" % c["k"]
    if c["policy"] == "floor_topk_nodedup":
        r += ", dedup=off"
    return r


def folds_str(fd):
    parts = []
    for f in ["F1", "F2", "F3"]:
        if f in fd:
            parts.append("%s %.3f" % (f, fd[f]["p0"]))
    mn = min([v["p0"] for v in fd.values()], default=None)
    s = " / ".join(parts)
    if mn is not None:
        s += " (min %.3f)" % mn
    return s


def alt_folds_for(c):
    key = (c["source"], c["policy"], c["rank"], c["floor"], c["band"], c["k"])
    for r in ledger:
        if (r["source"], r["policy"], r["rank"], r["floor"], r["band"], r["k"]) == key:
            return r.get("fold_alt_detail") or {}
    return {}


def cell(p0, pay):
    if p0 is None or pay is None:
        return "—"
    return "%.3f / %.2fx" % (p0, pay)


def f3(x):
    return "—" if x is None else "%.3f" % x


def f4(x):
    return "—" if x is None else "%.4f" % x


L = []
A = L.append

A("# GB200-011-refill1 — NHL C_frontier red-team: nodedup / modelfloor / wide-band / extended-k variants")
A("")
A("**Lane:** 00_FBQ-GB200-011 (`C_frontier`, NHL only) · **Refill pass 1** · **Date:** 2026-12-30 PT · **Research only — no bets, no orders, no DB writes, no live changes, no git operations.**")
A("")
A("This is a new versioned report (`GB200-011_refill1.md`); the existing `GB200-011.md` and other lane reports were not modified.")
A("")
A("## Summary")
A("- **Refill pass scope:** new ticket-shape variants not tested in prior GB200-011 (270 variants): `floor_topk_nodedup` (32: floors 0.80/0.85/0.88/0.90 x k in {2,3,4,5,6,8,12,16}), `floor_topk_modelfloor` (32: model floor mp>=f x same k grid), `band_topk_wide` (24: bands [0.80,0.85), [0.85,0.90), [0.90,0.95) x k in {2,3,4,5,6,8,12,16}), `floor_topk` extended k (12: floors 0.80/0.85/0.88/0.90 x k in {12,16}), plus kalshi-universe red-test (4: floors 0.85/0.90 x k in {12,16}). **Variant count: 100** (prior family: 270, not re-tested).")
A("- **Universe and split:** discovery = NHL `real_distinct_legs`, `is_holdout==0`, pregame (`live != True`): **1,263 legs / 27 dates / 186 games**; secondary real-ask universe = NHL `kalshi_legs_85_95` (2,203 legs / 51 dates). Baseline leg level: real pregame hit 0.8535 vs price 0.8439; kalshi universe hit 0.8924 vs ask 0.8962.")
A("- **Multiplicity:** all 100 variants logged in `refill_ledger.jsonl` with p_cons = max(one-sided binomial p0-vs-implied, one-sided t on ticket-level (allhit - implied)); BH q=0.10: **0/100 pass**; Bonferroni (alpha=0.001): **0/100 pass**.")
A("- **Frontier answer at payout >= 1.25x (red-team selection rules, same as prior):** highest discovery P(zero misses) = `floor_topk_modelfloor` floor=0.80, k=3: **0.941** (16/17), median payout **1.34x** (vs prior winner floor=0.90, k=4: 0.900, 1.30x). The modelfloor family wins because its pool is pre-filtered to legs with model probability >= floor; treat as a selection effect, not a replicated edge (its fold P0s are 1.000/0.857/1.000, min 0.857).")
A("- **Holdout (scored once, after freeze):** 2 ET dates (2026-12-28, 2026-12-29), 48 pregame legs / 62 total NHL holdout rows. **All 8 frozen candidates INCONCLUSIVE** (holdout independent-slate ticket counts < 10 for every candidate).")
A("")
A("## Frontier map (new variants: P0 / median gross payout; one row per non-empty variant)")
A("")
A("| Rule (floor/band) | k | P0 | Median payout |")
A("|---|---|---|---|")
for _, r in fmap.iterrows():
    lbl = ""
    if pd.notna(r["floor"]):
        lbl = "floor=%.2f" % r["floor"]
    elif pd.notna(r["band"]):
        lbl = "band=%s" % r["band"]
    src_lbl = "" if r["source"] == "real_kalshi_ticket_legs" else r["source"] + " "
    A("| %s%s %s | %s | %s |" % (src_lbl, r["policy"], lbl, r["k"], cell(r["p_zero_miss"], r["median_payout"])))
A("")
A("## Candidate filters (required table: sport, rule, discovery n / hit / price, fold stability, holdout n / hit / price, verdict)")
A("")
A("Column notes: discovery `n` = slate tickets, `hit` = P(zero misses), `price` = mean implied ticket price (payout = 1/price); holdout `n` = legs in the rule pool, `hit` = leg hit fraction, `price` = mean real Kalshi leg price.")
A("")
A("| Sport | Rule | Discovery n / hit / price | Fold stability | Holdout n / hit / price | Verdict |")
A("|---|---|---|---|---|---|")
for c in cands:
    h = next(x for x in hold if x["bucket"] == c["bucket"])
    fd = None
    for r in ledger:
        rb = r["band"]
        if rb != rb:
            rb = None
        rf = r["floor"]
        if rf != rf:
            rf = None
        if (r["source"], r["policy"], r["rank"], rf, rb, r["k"]) == \
           (c["source"], c["policy"], c["rank"], c["floor"], c["band"], c["k"]):
            fd = r
            break
    if fd is None:
        fd = {}
    n = c["n_tickets"]
    hit = c["p_zero_miss"]
    price = c["mean_implied"]
    hs = h["hold_leg"]
    A("| NHL | %s | %s / %s / %s | %s | %s / %s / %s | %s |" % (
        rule_desc(c), n, f3(hit), f4(price), folds_str(fd.get("fold_detail", {})),
        hs["n_legs"], f3(hs["hit"]), f4(hs["price"]), h["verdict"]))
A("")
A("## Red-team detail")
A("- **nodedup family (`floor_topk_nodedup`)** removes the max-one-leg-per-game dedup. At k=2 the nodedup P0 is marginally higher (0.864 vs 0.857, within noise), but at k>=4 it falls below the deduped original (floor=0.80: k=4 0.762 vs 0.842; k=8 0.500 vs 0.700). The dedup constraint was load-bearing; no nodedup shape reaches the original frontier, so multi-leg-per-game tickets do not rescue the zero-miss rate.")
A("- **modelfloor family (`floor_topk_modelfloor`)** pre-filters the pool to legs with model probability >= floor (mp = cal_p.fillna(model_p)) while still selecting top-k by price rank. This inflates apparent P0 (e.g., floor=0.80, k=3: 16/17 = 0.941 vs 0.900 for the prior best at payout >= 1.25x). Under the red-team selection rules the best payout>=1.25x shape becomes `floor_topk_modelfloor` floor=0.80, k=3 (0.941, payout 1.34x). This is a selection effect, not a replicated edge; its p_cons = 0.0325 (not significant).")
A("- **wide bands (`band_topk_wide`)** underperform the original narrow bands (best payout>=1.50x band candidate: [0.85,0.90) k=4, P0 0.667, payout 1.59x; original best band at payout>=1.50 was 0.667 at 1.52x).")
A("- **extended k (k=12,16) on price floors** give very low P0 (0.0-0.5) with high payouts (2.07x-5.19x); e.g., floor=0.80 k=12: 0.312 / 2.59x, k=16: 0.333 / 3.57x.")
A("- **kalshi-universe red-test** (floors 0.85/0.90, k=12) has 10 tickets per variant with P0 0.2-0.3 and median payout 2.38x; k=16 yields 0 tickets; no replication of the real-ticket-leg frontier.")
A("- **Holdout:** every frozen candidate has holdout independent-slate ticket count < 10 (max 2), so no candidate can be CONFIRMED on this holdout; the band [0.80,0.85) candidate has holdout leg-level edge -0.840 with n_legs=1 (descriptive only).")
A("- **No variant passes BH q=0.10 or Bonferroni** (0/100), so no CONFIRMED verdict is possible under the pre-set gates.")
A("")
A("## Multiple-testing ledger and variant count")
A("- **New variants:** 100 (32 nodedup + 32 modelfloor + 24 band_topk_wide + 12 floor_topk extended-k red-test + 4 kalshi red-test).")
A("- **Ledger:** `refill_ledger.jsonl` (100 rows) with n_tickets, hits, p_zero_miss, mean_implied, median_payout, p_binom, p_t, p_cons, BH q, BH pass, Bonferroni flag; frontier map `refill_frontier_map.csv`.")
A("- **Prior GB200-011 family:** 270 variants (9 floors x 2 ranks x 8 ks = 144; 8 non-empty bands x 6 ks = 48; kalshi floors x ks = 48+30) - not re-tested here.")
A("- **BH q=0.10:** 0/100 pass (best q = 1.0); **Bonferroni alpha = 0.001:** 0/100 pass.")
A("")
A("## Data, method and guardrails")
A("- Ticket shape = per-leg floor (price >= f) or band ([lo,hi)) or model floor (mp >= f) x leg count k; per slate date, top-k by price rank, with or without the max-one-leg-per-game dedup (red-team axes). Ticket all-hit = min leg hit; implied price = product of leg prices; gross payout multiple = 1 / implied price.")
A("- p-value: one-sided binomial (H0: p0 <= implied) plus one-sided t on ticket-level (allhit - implied) differences (with one ticket per slate date, the deterministic stand-in for the date bootstrap); p_cons = max. No Monte Carlo/bootstrap (CoS-108); local compute stayed lightweight (1,263 discovery legs / 2,203 kalshi-universe legs / 100 variants, closed-form p-values only, no offload required.")
A("- **CoS-064 synthetic-ask guardrail:** no ROI/EDGE claim from `fs_parlay_legs` `translated_main_fair` (zero-vig) rows; all prices are real Kalshi prices from `real_distinct_legs` / `kalshi_legs_85_95`.")
A("- **ET slate-date / F3 coverage guardrail:** derived slate dates (`placed_date`) used; no raw UTC timestamp slicing; no box-score JSON joins; the joined universe is multi-date (NHL kalshi universe: 2,203 legs / 51 dates).")
A("- **Maker-fill guardrail:** no maker-priced ROI/EDGE claim; the maker adverse-selection simulator is not triggered.")
A("- **Holdout guardrail:** holdout rows (placed >= 2026-12-28) were excluded from all discovery, fold, candidate selection and ledger decisions; the 8 candidates were frozen pre-holdout and holdout was scored once.")
A("- **Read-only / no-betting:** no SQLite database was opened or written; no bets, orders, recorders, live-model files, or running processes touched; no git commit/push.")
A("")
A("## Files")
A("- Scripts and outputs: `research/freebuff_runs/gb200_011_refill1_work/` (`refill_scan.py`, `make_report.py`, `refill_ledger.jsonl`, `refill_frontier.csv`, `refill_frontier_map.csv`, `refill_candidates.json`, `holdout_scores.json`, `refill_summary.json`).")
A("- Prior artifacts (read-only): `research/freebuff_runs/gb200_011_nhl_c_frontier_work/` (original GB200-011 scan, frozen candidates, holdout eval).")

OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text("\n".join(L) + "\n")
print("wrote", OUT, len(L), "lines")
