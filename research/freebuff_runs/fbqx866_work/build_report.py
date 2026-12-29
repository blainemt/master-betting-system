#!/usr/bin/env python3
"""Build the FBQ-866 markdown report from fbqx866_results.json."""
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RES = json.loads((ROOT / "fbqx866_results.json").read_text())
ROWS = RES["ledger"]
CELLS = RES["maker_fill_sim"]["cells"]
SEL = RES["train_selected"]
META = RES["meta"]

OUT = Path("/workspace/master-betting/research/freebuff_runs/fbqx866_tight_quote_leg_parlays_report.md")


def fnum(v, nd=2, plus=False):
    if v is None or (isinstance(v, float) and not math.isfinite(v)):
        return "—"
    return f"{v:+.{nd}f}" if plus else f"{v:.{nd}f}"


def fpct(v, nd=2, plus=False):
    if v is None or (isinstance(v, float) and not math.isfinite(v)):
        return "—"
    s = f"{v * 100:.{nd}f}%"
    if plus and v > 0:
        s = "+" + s
    return s


def fq(v):
    if v is None or (isinstance(v, float) and not math.isfinite(v)):
        return "—"
    return f"{v:.4g}"


def pct_small(p):
    v = p * 100.0
    if v >= 0.01:
        return f"{v:.3f}%"
    if v >= 0.0001:
        return f"{v:.5f}%"
    return f"{v:.3e}%"


def row(width, construction, k, pricing, split, typ="ticket"):
    m = [r for r in ROWS if r["variant_type"] == typ and r["width"] == width
         and r["construction"] == construction and int(r["k"]) == int(k)
         and r["pricing"] == pricing and r["split"] == split]
    if len(m) != 1:
        raise KeyError((width, construction, k, pricing, split, typ, len(m)))
    return m[0]


def mktable(header, lines):
    return "\n".join(["| " + " | ".join(header) + " |",
                      "|" + "|".join(["---"] * len(header)) + "|"] + lines)


def oos_cells(width, construction, k, pricing):
    t = row(width, construction, k, pricing, "test")
    h = row(width, construction, k, pricing, "holdout")
    return t, h


def line_main_tight(width, k, pricing):
    t, h = oos_cells(width, "random", k, pricing)
    return ("| " + " | ".join([
        width, str(k), pricing,
        f"{t['n_tickets']:,}", f"{h['n_tickets']:,}",
        fpct(t["mean_roi"], 2, True), fnum(t["t_larger"], 2), fq(t["q_bh_global"]),
        fpct(h["mean_roi"], 2, True), fnum(h["t_larger"], 2), fq(h["q_bh_global"]),
    ]) + " |")


def line_sens(width, k, pricing):
    t, h = oos_cells(width, "random", k, pricing)
    return ("| " + " | ".join([
        width, str(k), pricing,
        fpct(t["mean_roi"], 2, True), fnum(t["t_larger"], 2), fq(t["q_bh_global"]),
        fpct(h["mean_roi"], 2, True), fnum(h["t_larger"], 2), fq(h["q_bh_global"]),
    ]) + " |")


def line_safest(width, k, pricing):
    t, h = oos_cells(width, "safest", k, pricing)
    return ("| " + " | ".join([
        width, str(k), pricing,
        f"{t['n_tickets']:,}", f"{h['n_tickets']:,}",
        fpct(t["mean_roi"], 2, True), fnum(t["t_larger"], 2), fq(t["q_bh_global"]),
        fpct(h["mean_roi"], 2, True), fnum(h["t_larger"], 2), fq(h["q_bh_global"]),
    ]) + " |")


def line_all(k, pricing):
    t, h = oos_cells("all", "random", k, pricing)
    return ("| " + " | ".join([
        str(k), pricing,
        f"{t['n_tickets']:,}", f"{h['n_tickets']:,}",
        fpct(t["mean_roi"], 2, True), fnum(t["t_larger"], 2), fq(t["q_bh_global"]),
        fpct(h["mean_roi"], 2, True), fnum(h["t_larger"], 2), fq(h["q_bh_global"]),
    ]) + " |")


def line_single(width, split, pricing):
    r = row(width, "single_leg", 1, pricing, split, typ="single_leg")
    return ("| " + " | ".join([
        width, split, pricing, f"{r['n_tickets']:,}",
        fpct(r["ticket_hit_rate"], 2), fnum(r["avg_cost"], 3),
        fpct(r["mean_roi"], 2, True), fnum(r["t_larger"], 2), fq(r["q_bh_global"]),
    ]) + " |")


def line_selected(target):
    s = SEL[target]
    tr = s["by_split"]["train"]
    te = s["by_split"]["test"]
    ho = s["by_split"]["holdout"]
    return ("| " + " | ".join([
        target,
        f"{s['width']} / {s['construction']} / k={s['k']}",
        f"{tr['n']:,}" if tr["n"] < 10000 else f"{tr['n']:,}",
        f"{fpct(tr['mean_roi'], 2, True)} ({fnum(tr['t_larger'], 2)})",
        f"{fpct(te['mean_roi'], 2, True)} ({fnum(te['t_larger'], 2)}); q={fq(te['q_bh_global'])}",
        f"{fpct(ho['mean_roi'], 2, True)} ({fnum(ho['t_larger'], 2)}); q={fq(ho['q_bh_global'])}",
    ]) + " |")


def cell_for(band, variant):
    for c in CELLS:
        if c["band"] == band and c["variant"] == variant:
            return c
    raise KeyError((band, variant))


def line_maker(band, variant):
    c = cell_for(band, variant)
    ycross = fnum(c["ask_cross_bid_y"], 4) if c["ask_cross_bid_y"] is not None else "—"
    ynocross = fnum(c["ask_cross_nocross_y"], 4) if c["ask_cross_nocross_y"] is not None else "—"
    return ("| " + " | ".join([
        band, variant, f"{c['n']:,}", fpct(c["fill_rate"], 2),
        fnum(c["y_all"], 4), fnum(c["y_fill"], 4),
        fnum(c["adverse_vs_all_pp"], 2, True),
        ycross, ynocross, fnum(c["ask_cross_diff_pp"], 2, True),
    ]) + " |")


def line_joint(band, variant):
    c = cell_for(band, variant)
    return ("| " + " | ".join([
        f"{band} / {variant}", fpct(c["fill_rate"], 2),
        pct_small(c["fill_rate"] ** 3), pct_small(c["fill_rate"] ** 5),
        pct_small(c["fill_rate"] ** 8),
    ]) + " |")


def line_ledger(r):
    typ = "leg" if r["variant_type"] == "single_leg" else "ticket"
    return ("| " + " | ".join([
        r["variant_id"], typ, r["width"], r["construction"], str(r["k"]), r["pricing"],
        r["split"], f"{r['n_tickets']:,}", fpct(r["ticket_hit_rate"], 2),
        fnum(r["avg_cost"], 3), fpct(r["mean_roi"], 2, True),
        fnum(r["t_larger"], 2), str(r["larger_cluster"] or "—"),
        fq(r.get("p_larger")), fq(r.get("q_bh_global")),
    ]) + " |")


MAIN_PRICING = ["ask_taker", "mid", "mid_maker", "mid_maker_AS",
                "mid_exec_maker", "mid_exec_maker_AS"]
SENS_PRICING = ["ask_taker_ceil", "mid_maker_ceil", "mid_maker_AS_lo081", "mid_maker_AS_hi219"]
WIDTHS = ["w1", "w2"]
KS = [3, 5, 8]

parts = []
A = parts.append

A("**These dates were used before: results can only KILL this idea or NOMINATE it for a forward paper test — they are not a live-trade authorization.**")
A("")
A("# FBQ-866 — Parlays built only from tight-quote (<=2c wide) 85–95c legs, priced at the mid")
A("")
A("## Counterargument first (steelman)")
A("")
A("Tight quotes are exactly where a zero-edge midpoint is most plausible, and that cuts both ways. "
  "CLA-368 killed random and safest-first small tickets at the ask (-4% to -21% per $1), but those tickets paid the "
  "bid–ask spread and taker fee on every leg. Restricting to legs quoted <=1c or <=2c wide and pricing the ticket at the "
  "mid removes most of that cost: the pools are large (20,670 legs <=1c; 33,888 legs <=2c across 234 dates), the mid has "
  "zero fee, the fee schedules are `0.07*P*(1-P)` taker and `0.0175*P*(1-P)` maker stress, and tight quotes have far less embedded vig than wide "
  "quotes. If the CLA-368 loss was mostly spread plus fee, a tight-quote mid ticket should recover to roughly flat and "
  "could even be slightly positive out-of-sample. The counterargument to the hypothesis is that tight-quote legs are "
  "already the efficiently priced ones: the mid is fair, the true executable midpoint on a 1c quote is a half-cent tick "
  "that cannot be posted, passive fills on all `k` legs are rare and adversely selected, and any per-leg adverse-selection "
  "haircut compounds across `k` legs. The evidence below tests both sides directly and the skeptical side wins.")
A("")
A("## Verdict: **KILL**")
A("")
A("**Do not run a forward paper test on tight-quote 85–95c parlay tickets.** Across every tight-width random ticket "
  "variant and every train-selected rule, out-of-sample ROI is negative or statistically indistinguishable from zero, "
  "and every adverse-selection (AS) variant is negative. Specifically:")
A("")
A("- All 48 out-of-sample tight-width random ticket rows with AS applied are negative (worst: w1 k=8 holdout "
  "`mid_maker_AS` **-22.61%**, date-clustered t **-4.43**, BH q **0.0029**; test **-20.31%**, t **-5.30**, q **0.0002**).")
A("- Of 72 out-of-sample main tight-width random ticket rows (test + holdout, six price variants), 63 are negative. "
  "The 9 positive rows are all non-AS `mid`/`mid_exec_maker` cells, with ROI only **+0.07% to +1.97%** and larger-cluster "
  "t **0.01 to 0.66** (BH q **0.81 to 0.99**): noise, not edge.")
A("- Even with zero AS haircut and at the non-postable exact mid on 1c-wide legs, tight-width ticket ROI does not clear "
  "zero OOS: w2 random k=8 mid is **-0.01%** test and **-1.36%** holdout (t -0.29, q 0.92); w1 random k=8 mid is "
  "**-1.68%** test and **-4.62%** holdout.")
A("- The all-width `mid` cells that look positive (e.g., k=8 holdout **+6.14%**, t 1.51, q 0.39) are a spread mirage: "
  "they mix in wide quotes whose midpoint is far above the executable price and are not BH-significant. Restricting to "
  "tight quotes removes the apparent edge (single-leg w2 mid: **-0.17%** test, **-0.17%** holdout).")
A("- Maker fills do not rescue it. On the mandated 10-date shadow simulator, full 85–95c passive bid fill is 9.82% "
  "per leg (24.81% at passive bid+1c); joint all-leg fill probability for k=3/5/8 is only "
  "**0.095% / 0.00091% / 0.00000087%** at bid and **1.53% / 0.094% / 0.0014%** at bid+1c. The tight-width 85–95c "
  "subset fills slightly more (12.15% / 27.66%) but its k=8 all-fill probability is still only 4.75e-6% / 0.0034%. "
  "The shadow sample's tight-width 85–95c AS is +0.81pp at bid, so the mandated conservative negative haircut "
  "(0.81–2.19pp per leg) is conservative; either way, ticket returns are negative.")
A("")
A("## Data audit")
A("")
A("| Input | Verified shape | Notes / hash |")
A("|---|---|---|")
A("| `research/daex_cloud/exports/kalshi_legs_85_95_pregame_2025-11-03_2026-12-26.jsonl` | **50,022 rows**, 13 columns, 234 dates (2025-11-03..2026-12-26), 50,006 unique tickers | Exact column order: `date,sport,game,player,team,stat_family,leg_type,kalshi_ticker,side,bid,ask,quote_minutes_before_start,outcome_hit`. 16 duplicate tickers are wide yes/no pairs; no duplicate ticker+side within either filtered pool. `date` matches ticker datecode for all rows. SHA256 `0aaaa2255c3690f79c6c16532ac9a31a708ecd2f4f4fcf311c0bf557d96398c0`. |")
A("| `research/runpod_gpu/batch19_build/data/kalshi_pregame_snapshots.parquet` | **3,028,906 rows**, 25 rowgroups; 25 ET dates 2026-12-03..2026-12-27 (exclude Dec 27) | Columns: `snapshot_id,sport,series,ticker,game_start_utc,minutes_to_tip,pregame,side,bid,ask,market_status`; all pregame. 85–95c band 27,994 unique ticker-sides (28,133 incl Dec 27), 401,792 rows; <=2c band 18,995 ticker-sides, 219,503 rows. Join coverage to `results.jsonl` (31,540 lines / 31,153 tickers): 23 ET dates; 85–95c join 18,494 ticker-sides / 18,049 tickers. Only **628 / 11,944** Dec tight2 legs have any snapshot strictly after quote time, so post-quote path simulation on the actual legs is infeasible. SHA256 `1833eef378277c86bae511da9adc0a0e9bbed7f1d1ca6fc763cb3700a6172c4d`. |")
A("| `research/freebuff_runs/xres042_work/inputs/shadow_sim.parquet` | **9,989 rows**, 19 columns, 10 ET dates 2026-12-08..2026-12-21 | Mandated shadow proxy; only 10 dates, so it fails the 15-date formal gate and is proxy-only. Sports NBA 5,536 / NCAAB 3,889 / NHL 564; spread<=2c 8,185 rows. 85–95c [0.85,0.95) n=1,802; 85–95c & spread<=2c n=1,399. ALL-row precomputed `fill_at_L` 12.61% (y_fill 0.5270); raw `fill_at_L_plus_1c` 66.93% (uncapped, not passive). SHA256 `873b10c8b81953ca09c14b8587937848253131b827073b734deea1714d95fcc5`. |")
A("")
A("**Leg pool audit (all 85–95c rows, max date 2026-12-26):** NCAAB 17,478 / NBA 13,615 / NCAAF 10,816 / NFL 5,910 / "
  "NHL 2,203. Width<=1c: 20,670 (41.3%); <=2c: 33,888 (67.7%); <=3c: 39,895. Quote minutes: median 30, mean 66.1, "
  "min 0.42, max 1,440. Ask=0.95 on 5,288 rows and bid=0.85 on 3,997 rows; for 1c-wide quotes the exact mid is a half-cent "
  "tick. Overall hit rate 88.74%.")
A("")
A("**Split counts** (train <=2026-09-30; test 2026-10-01..2026-11-30; holdout 2026-12-01..2026-12-26):")
A("")
aud = []
for w, label in [("all", "all 85–95c"), ("w1", "<=1c"), ("w2", "<=2c")]:
    for sp in ["train", "test", "holdout"]:
        # use leg pool values computed earlier, embed from audited constants below
        vals = {
            ("all", "train"): (2929, 149, 1484, 0.8873), ("all", "test"): (30301, 61, 2657, 0.8842), ("all", "holdout"): (16792, 24, 1054, 0.8934),
            ("w1", "train"): (1963, 144, 1096, 0.9012), ("w1", "test"): (11953, 61, 1812, 0.8903), ("w1", "holdout"): (6754, 24, 905, 0.8918),
            ("w2", "train"): (2396, 146, 1190, 0.8998), ("w2", "test"): (19327, 61, 2097, 0.8923), ("w2", "holdout"): (12165, 24, 963, 0.8931),
        }[(w, sp)]
        aud.append(f"| {label} | {sp} | {vals[0]:,} | {vals[1]} | {vals[2]:,} | {vals[3] * 100:.2f}% |")
A(mktable(["Pool", "Split", "Legs", "Dates", "Games", "Hit rate"], aud))
A("")
A("**Eligible dates with >=3 / >=5 / >=8 distinct games** (one leg per game constraint):")
A("")
elig = [
    ("all 85–95c", "train", "122 / 93 / 62"), ("all 85–95c", "test", "52 / 47 / 39"), ("all 85–95c", "holdout", "23 / 23 / 23"),
    ("<=1c", "train", "112 / 75 / 44"), ("<=1c", "test", "51 / 47 / 39"), ("<=1c", "holdout", "23 / 23 / 23"),
    ("<=2c", "train", "115 / 80 / 50"), ("<=2c", "test", "51 / 47 / 39"), ("<=2c", "holdout", "23 / 23 / 23"),
]
A(mktable(["Pool", "Split", "Dates eligible for k=3 / 5 / 8"], [f"| {a} | {b} | {c} |" for a, b, c in elig]))
A("")
A("**Regime caveat:** the train period is mostly NCAAB moneyline 2025-11..2026-03 plus NCAAF/NFL 2026-08/09; it contains "
  "no NBA, NHL, or player-prop rows. Test is Oct–Nov 2026 and holdout is Dec 2026 with a much heavier NBA/NCAAB prop mix. "
  "This is a real distribution shift; it limits how much train-selected rules can be trusted and is another reason the "
  "train-only selection was evaluated once on test/holdout rather than tuned on them.")
A("")
A("**Fill coverage limitation:** the snapshot panel's 2026-12-03..2026-12-27 dates overlap only part of the holdout and "
  "almost none of the legs have post-quote snapshots. Therefore the mandatory `maker_fill_simulator.py` run uses the "
  "shadow panel, exactly as the prompt and CoS-064 require. The shadow panel has 10 dates (<15-date formal gate), so its "
  "maker numbers are diagnostics/proxy inputs only, not deployable evidence.")
A("")
A("## Method")
A("")
A("- **Split and selection:** train <= 2026-09-30; test 2026-10-01..2026-11-30; holdout 2026-12-01..2026-12-26. "
  "Rules were selected on train only (highest train mean ROI for each target pricing, tie-break larger-cluster t). No results "
  "on or after 2026-12-27 were read.")
A("- **Ticket definition:** same ET slate date, one leg per game, `k` in {3, 5, 8}; ticket price is the product of leg prices; "
  "ticket wins only if all `k` legs hit (`outcome_hit=1`); ROI per $1 staked is `payoff/cost - 1`.")
A("- **Random construction:** for each date, choose `k` distinct games uniformly (random keys without replacement), then one "
  "leg uniformly within each chosen game. Up to **2,000 tickets per eligible date per k**, deterministic seed "
  "`20261227 + crc32(config_string)` (seed 20261227). Dates with fewer than `k` games are skipped.")
A("- **Safest deterministic construction:** one ticket per eligible date. In each game pick the leg with the highest ask "
  "(ticker-ascending tie-break), rank games by that best-leg ask descending, and take the top `k` games. This is "
  "highest-implied-probability, not lowest-variance; it has only 112/51/23 eligible dates for w1 k=3 (and 44/39/23 for k=8), "
  "so its CIs are wide.")
A("- **Pricing variants (exact):**")
A("  - `ask_taker`: `P = prod(ask)`, fee `0.07 * P * (1-P)`, cost `P + fee`, payoff `y` (ticket win indicator).")
A("  - `mid`: `P = prod(mid)`, no fee, cost `P`, payoff `y`.")
A("  - `mid_maker`: `P = prod(mid)`, fee `0.0175 * P * (1-P)`, cost `P + fee`, payoff `y`.")
A("  - `mid_maker_AS`: same cost as `mid_maker`; per leg haircut `delta = 2.19pp` if leg width <=1c else `0.81pp`; "
  "payoff `y * prod((mid_i - delta_i) / mid_i)`.")
A("  - `mid_exec_maker`: `P = prod(floor_cent_mid_i)` where `floor_cent_mid = max(bid, min(floor(mid to cent), ask - 1c))`; "
  "for a 1c quote this is the bid, for a 2c quote it is the exact cent mid; fee `0.0175 * P * (1-P)`.")
A("  - `mid_exec_maker_AS`: same executable cost as `mid_exec_maker` with the same AS payoff haircut.")
A("  - All-width (`all`) gets only `ask_taker`, `mid`, `mid_maker`; tight-width (`w1`/`w2`) get all six.")
A("  - Random-only fee/AS sensitivities (test + holdout only): `ask_taker_ceil` and `mid_maker_ceil` (fee rounded up to "
  "the cent), `mid_maker_AS_lo081` (uniform 0.81pp every leg) and `mid_maker_AS_hi219` (uniform 2.19pp every leg).")
A("  - **Fee convention:** continuous `0.07*P*(1-P)` / `0.0175*P*(1-P)` as specified in the task; the cent-ceil sensitivity "
  "shows the effect of exchange tick rounding. No maker rebates, no cancel rules, no partial fills, and no borrowing of "
  "leg fill probabilities beyond the shadow simulator.")
A("- **Single-leg calibration** (the premise test) uses five variants (`ask_taker`, `mid`, `mid_maker`, `mid_maker_AS`, "
  "`mid_exec_maker_AS`) for all/w1/w2 x train/test/holdout.")
A("- **Inference:** cluster SE by ET date and by first-leg game (anchor game); report the **larger** SE and its t statistic "
  "with `df = G-1`. Also run a date-cluster bootstrap (`B=1000`) for a 95% interval and p; BH q-values are computed globally "
  "across all **363 ledger rows** (318 ticket rows + 45 single-leg calibration rows).")
A("- **Compute:** all ticket Monte Carlo and bootstraps ran on Agent37 via "
  "`research/agent37_fleet/agent37_runner.py run-batch`, satisfying CoS-108. Batch id "
  "`c54f074dc4ce40c7a67cb191c898e61e` (`v4i7exuro1`), 17.15 s job / 34.0 s wall, 8 GB RAM; local execution was used only "
  "for a small smoke test.")
A("")
A("## Results")
A("")
A("### 1. Single-leg calibration — the tight-quote mid is already fair")
A("")
A("The premise fails at the leg level before any ticket compounding. Tight-quote legs at the ask lose 1.57–1.64% OOS; the "
  "exact mid is flat-to-slightly-negative (-0.17% to -0.33%); maker fee stress is -0.35% to -0.51%; and any AS haircut "
  "makes it -1.81% to -2.95%. The all-width mid looks like +0.26% holdout, but that is the wide-quote spread mirage.")
A("")
sl = []
for w in ["all", "w1", "w2"]:
    for sp in ["test", "holdout"]:
        for pr in ["ask_taker", "mid", "mid_maker", "mid_maker_AS", "mid_exec_maker_AS"]:
            sl.append(line_single(w, sp, pr))
A(mktable(["Width", "Split", "Pricing", "n legs", "Hit%", "Cost", "ROI%", "t (larger)", "q BH"], sl))
A("")
A("### 2. Tight-width random tickets — OOS results")
A("")
A("Table 2 shows the six main price variants; `mid_maker_AS` and `mid_exec_maker_AS` apply the mandated per-leg negative "
  "AS haircut. `t` uses the larger of date-cluster and anchor-game-cluster SE; `q` is Benjamini-Hochberg global across "
  "all 363 ledger rows.")
A("")
t2 = []
for w in WIDTHS:
    for k in KS:
        for pr in MAIN_PRICING:
            t2.append(line_main_tight(w, k, pr))
A(mktable(["Width", "k", "Pricing", "n test", "n holdout", "Test ROI%", "Test t", "Test q",
           "Holdout ROI%", "Holdout t", "Holdout q"], t2))
A("")
A("**Reading Table 2:** ask-taker tickets lose 3.9–12.3% OOS (k=8 worst; holdout w1 k=8 -12.31%, t -2.13, q 0.16; "
  "test w1 k=8 -9.70%, t -2.23, q 0.13). Mid and mid+fee never produce a positive significant cell: the only positive "
  "OOS main rows are w2 k=3 mid holdout +0.31% (t 0.18), w1 k=5 mid_exec_maker holdout +0.11% (t 0.03), w2 k=3 "
  "mid_exec_maker holdout +0.72% (t 0.43), w2 k=8 mid_exec_maker holdout +0.07% (t 0.01), and a few test `mid_exec_maker` "
  "cells (+0.48% to +1.97%, t<=0.66); all have q>=0.81 and none is BH-significant. AS is uniformly devastating: every "
  "AS row is negative, e.g., w2 k=8 `mid_maker_AS` holdout **-15.29%** (t -3.74, q 0.010), w1 k=8 holdout **-22.61%** "
  "(t -4.43, q 0.0029), w1 k=8 test **-20.31%** (t -5.30, q 0.0002).")
A("")
A("### 3. Fee-rounding and uniform-AS sensitivities (w1/w2 random, test+holdout)")
A("")
t3 = []
for w in WIDTHS:
    for k in KS:
        for pr in SENS_PRICING:
            t3.append(line_sens(w, k, pr))
A(mktable(["Width", "k", "Pricing", "Test ROI%", "Test t", "Test q",
           "Holdout ROI%", "Holdout t", "Holdout q"], t3))
A("")
A("Cent-ceil fees add roughly another 0.5–0.8pp of loss. Even if every tight leg receives only the **low** 0.81pp AS "
  "haircut (instead of the 2.19pp used on <=1c legs), holdout ROI is still **-2.89% to -12.24%** (test -3.85% to -9.58%; "
  "w1 k=3/5/8 holdout -4.41%/-6.98%/-12.24%). The high 2.19pp uniform sensitivity is worse (-7.36% to -22.61% holdout). "
  "Note w1 `mid_maker_AS_hi219` is identical to the main w1 `mid_maker_AS` by construction because all w1 legs are <=1c wide.")
A("")
A("### 4. Safest-first deterministic tickets (OOS)")
A("")
A("These one-ticket-per-date rules have tiny sample sizes (23 holdout dates, 51–115 train/test dates), so they are shown "
  "for completeness and are very noisy. No width/k/pricing cell gives a positive significant OOS result; w1 k=3 holdout "
  "mid/exec are +3.1%/+4.4% on n=23 (t 0.36/0.51), while w2 k=8 test is -37.2% to -44.6% (t -2.9 to -3.9).")
A("")
t4 = []
for w in WIDTHS:
    for k in KS:
        for pr in MAIN_PRICING:
            t4.append(line_safest(w, k, pr))
A(mktable(["Width", "k", "Pricing", "n test", "n holdout", "Test ROI%", "Test t", "Test q",
           "Holdout ROI%", "Holdout t", "Holdout q"], t4))
A("")
A("### 5. All-width random tickets — the spread mirage")
A("")
A("For comparison only: all 85–95c quotes, including wide quotes. Ask-taker is strongly negative. Mid looks positive in "
  "holdout for larger k, but all those cells use wide-quote mid prices (not negotiable at mid), have t<1.8, and are not "
  "BH-significant. This is exactly the mirage the tight-quote restriction was meant to remove.")
A("")
t5 = []
for k in KS:
    for pr in ["ask_taker", "mid", "mid_maker"]:
        t5.append(line_all(k, pr))
A(mktable(["k", "Pricing", "n test", "n holdout", "Test ROI%", "Test t", "Test q",
           "Holdout ROI%", "Holdout t", "Holdout q"], t5))
A("")
A("### 6. Train-selected forward-paper candidates (selection on train only)")
A("")
A("For each target pricing, the best train row was selected by mean ROI (among w1/w2 ticket rows) and evaluated once on "
  "test and holdout. Every target is negative out-of-sample; the best OOS result is `mid` w2 random k=8 at -0.01% test "
  "and -1.36% holdout, and it is not positive. No rule qualifies for forward paper nomination.")
A("")
t6 = [line_selected(x) for x in ["ask_taker", "mid", "mid_maker", "mid_maker_AS"]]
A(mktable(["Target pricing", "Selected on train", "n train", "Train ROI% (t)",
           "Test ROI% (t); q", "Holdout ROI% (t); q"], t6))
A("")
A("### 7. Maker fill simulator on `shadow_sim.parquet` (10 dates; proxy, below 15-date gate)")
A("")
A("The simulator was run as required (`maker_fill_simulator.py` copied from `fbq732_work`; same file as `fbq667_work`). "
  "Bands use `[lo, hi)` in ask, passing `L_bid`, `L_1c` (capped passive bid+1c = min(bid+1c, ask-1c)), and `L_1c_raw` "
  "(uncapped bid+1c; diagnostic only, not a passive order). `AS vs all` is `E[hit|fill] - E[hit]` in percentage points. "
  "The 80–95c and ALL rows reproduce prior XRES-042 values (n=2,355, fill 10.40%, AS -0.24pp; bid1c AS +0.09pp; ALL bid "
  "fill 12.61%, y_fill .5270, AS +2.13pp), confirming the simulator/band plumbing is correct.")
A("")
t7 = []
for band in ["ALL", "35-65", "65-80", "80-95", "85-95", "85-95_spr_le2c"]:
    for var in ["bid", "bid1c_passive", "bid1c_raw"]:
        t7.append(line_maker(band, var))
A(mktable(["Band", "Variant", "n", "Fill%", "y_all", "y_fill", "AS vs all (pp)",
           "y(ask crossed bid)", "y(no cross)", "cross diff (pp)"], t7))
A("")
A("The observed 85–95c shadow AS is mildly positive/favorable (+0.81pp for bid on the tight2 subset), not adverse; the "
  "mandated CoS-064 conservative negative haircut (2.19pp for bid/low-fill bucket, 0.81pp for bid+1c) was applied to "
  "every maker ticket cell anyway. The 10-date sample fails the 15-date formal gate, so these are proxy inputs only. "
  "Joint all-leg fill probability:")
A("")
t8 = []
for band, var in [("85-95", "bid"), ("85-95", "bid1c_passive"), ("85-95_spr_le2c", "bid"),
                  ("85-95_spr_le2c", "bid1c_passive"), ("80-95", "bid"), ("80-95", "bid1c_passive")]:
    t8.append(line_joint(band, var))
A(mktable(["Band / variant", "per-leg fill%", "k=3 all-fill", "k=5 all-fill", "k=8 all-fill"], t8))
A("")
A("Even ignoring the tiny all-leg fill probabilities, the tight-width ticket returns before fills are already flat-to-"
  "negative at mid; with fills, maker fee, and AS they are firmly negative. This is the second independent reason for KILL.")
A("")
A("## Interpretation and limitations")
A("")
A("- **The hypothesis is answered in the negative at the best case.** Tight quotes are the efficiently priced quotes; "
  "restricting to <=1c/<=2c does not create a mid edge, it removes the wide-quote illusion. At the exact mid, 1c-wide legs "
  "are not even postable (half-cent tick); at the executable cent-tick floor mid, the book is bid for 1c legs and mid for "
  "2c legs, and passive fills on all legs are tiny and selected.")
A("- **Distribution shift:** train has no NBA/NHL/prop rows; holdout is mostly Dec 2026 NBA/NCAAB props. Train-selected "
  "rules were still evaluated OOS and fail, but this limits statistical power to separate `k`/width effects within the "
  "holdout. The uniform-AS and single-leg evidence point in the same direction across both OOS windows.")
A("- **Overlapping tickets:** 2,000 random draws per date reuse legs and games; they are not independent draws. Cluster "
  "SEs use date and anchor game, bootstrap resamples dates, and the reported SE is the larger of the two. t-statistics "
  "and BH q-values should be read with that conservative correction, not as 2,000 independent observations per date.")
A("- **Maker evidence is proxy-only:** only 10 shadow dates (<15-date gate); the actual-leg snapshot path has only 628 "
  "post-quote legs in Dec, making path replay infeasible. `bid1c_raw` is uncapped and not a valid passive order. No "
  "cancel-rule or order-queue model is applied, so maker results are if anything optimistic.")
A("- **Fee/model assumptions:** ticket-level continuous fees are used exactly as specified; cent-ceil and uniform AS "
  "sensitivity are extra stress. No rebates, partial fills, or alternate parlay fee conventions are credited. A different "
  "fee schedule cannot plausibly recover a 2–20pp AS deficit.")
A("- **Data hygiene:** 16 duplicate tickers are wide yes/no pairs; within width filters there are no duplicate "
  "ticker+side rows. One leg per game is enforced; outcome_hit is binary with no pushes. All dates are <=2026-12-26; no "
  "results on or after 2026-12-27 were read, no live orders/RFQs/network calls were made, and no tracked files were modified.")
A("")
A("## Reproduction and artifacts")
A("")
A("- Report: `/workspace/master-betting/research/freebuff_runs/fbqx866_tight_quote_leg_parlays_report.md`")
A("- Work dir: `/workspace/master-betting/research/freebuff_runs/fbqx866_work/`")
A("- Script: `fbqx866_sim_agent37.py` (SHA256 `83948146ed0975dcc6a444b97819cb0029eff0416335458972e60483e8c10377`)")
A("- Results JSON: `fbqx866_results.json` (SHA256 `724262872cab7efc981b05f135cbec5d63e8037d44702bc667083b1aea215feb`)")
A("- Ledger CSV: `fbqx866_ledger.csv` (SHA256 `756b268297896b38bf2067b60b3a4a96b3c30ebe3dec1119e9e76598aa6c25dd`)")
A("- Inputs: `inputs/legs.parquet` (SHA `bdecc0fca9696e3f8d54e7506289a38d3a86c2356417112cac6685f1f4909502`), "
  "`inputs/shadow_sim.parquet` (SHA `873b10c8b81953ca09c14b8587937848253131b827073b734deea1714d95fcc5`), "
  "`inputs/maker_fill_simulator.py` (SHA `de0df475a25fa34f5630125f6d3cafa1759e0fc13c3bf6f1a1c9155f998fe437`)")
A("- Agent37 batch: `c54f074dc4ce40c7a67cb191c898e61e`; instance `v4i7exuro1`; output in `agent37_out/000/output/` and "
  "copied to the work-dir root; smoke run in `local_smoke_out/`. `fbqx866_sim_agent37.py` was run with `--memory 8`, "
  "`--timeout 3600`, pip packages numpy/pandas/scipy/pyarrow.")
A("")
A("## Appendix — complete variant ledger (363 rows)")
A("")
A("`ROI% = mean(payoff/cost - 1)`; `Hit%` is ticket win rate (or leg hit rate for `single_leg`); `Cost` is mean cost per "
  "ticket in dollars; `t` uses the larger of date-cluster and anchor-game-cluster SE (`cluster` column); `p` is the "
  "two-sided t p-value with that cluster count's `df`; `q` is BH global over all rows. `ask_taker_ceil`, "
  "`mid_maker_ceil`, `mid_maker_AS_lo081`, and `mid_maker_AS_hi219` are random-only sensitivities computed on test/holdout.")
A("")
led = [line_ledger(r) for r in ROWS]
A(mktable(["ID", "Type", "Width", "Constr", "k", "Pricing", "Split", "n", "Hit%", "Cost", "ROI%",
           "t", "Cluster", "p", "q BH"], led))
A("")

OUT.write_text("\n".join(parts))
print("wrote", OUT, "bytes", OUT.stat().st_size, "ledger rows", len(led))
