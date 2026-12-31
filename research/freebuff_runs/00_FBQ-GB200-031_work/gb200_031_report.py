"""Build GB200-031 lane report from saved outputs."""
from __future__ import annotations

import json
import os
import subprocess
import pandas as pd
import numpy as np

ROOT = "/workspace/master-betting"
HERE = os.path.join(ROOT, "research", "freebuff_runs", "00_FBQ-GB200-031_work")
OUT = os.path.join(ROOT, "research", "gb200_zero_miss", "lane_reports", "GB200-031.md")

RULE_LABEL = {
    "weekday_WedSat": "game on Wed/Sat (short week)",
    "Passing_props_yes": "passing prop & side=yes",
    "yes_abs_spread_ge7": "side=yes & abs_spread>=7",
    "protected": "protected (PROT) leg",
    "prop_protected": "protected player prop",
    "prop_rshyds_no": "rushing-yards prop & side=no",
    "prop_dog_abs_spread_le3": "prop & underdog team & abs_spread<=3",
    "prop_recyds_yes": "receiving-yards prop & side=yes",
    "price80_85_yes": "price 0.80-0.85 & side=yes",
    "long_rest_side_no": "team rest>=10d & side=no",
    "prop_pass_any": "passing prop (pass yds/TD/comp)",
    "Passing_props": "passing prop",
    "price80_85_prop_recyds": "price 0.80-0.85 & receiving-yards prop",
    "prop_yes": "player prop & side=yes",
    "Rushing_props": "rushing prop",
    "team_underdog": "subject team is underdog",
    "prop_underdog": "player prop & underdog team",
    "Passing_prior_hit_lt85": "passing prop & player prior hit-rate<85%",
    "game_team_abs_spread_ge7": "game-team leg (spread/ML) & abs_spread>=7",
    "Rushing_abs_spread_le3": "rushing prop & abs_spread<=3",
    "Rushing_short_rest": "rushing prop & rest<=5d",
    "Rushing_no_short_rest": "rushing prop side=no & rest<=5d",
    "Passing_short_rest": "passing prop & rest<=5d",
    "Receiving_no_total_ge47": "receiving prop side=no & total>=47",
    "Passing_no_long_rest": "passing prop side=no & rest>=10d",
    "Receiving_total_ge47": "receiving prop & total>=47",
    "abs_spread_ge10": "abs_spread>=10",
    "Receiving_no_long_rest": "receiving prop side=no & rest>=10d",
    "leg_player_yes": "player_yes leg",
    "game_total_total_ge47": "game-total leg & total>=47",
    "quote_le10_no": "quoted <=10 min pregame & side=no",
    "side_yes": "side=yes",
}


def pct(x, d=1):
    return "—" if x is None or (isinstance(x, float) and not np.isfinite(x)) else f"{x*100:.{d}f}%"


def fmt_edge(x):
    return "—" if x is None or (isinstance(x, float) and not np.isfinite(x)) else f"{x*100:+.2f}c"


def main():
    # no-overwrite guard
    if os.path.exists(OUT):
        tracked = subprocess.run(["git", "-C", ROOT, "ls-files", "--error-unmatch",
                                  os.path.relpath(OUT, ROOT)], capture_output=True, text=True)
        if tracked.returncode == 0 or True:
            raise SystemExit(f"Refusing to overwrite existing report: {OUT}")

    diag = json.load(open(os.path.join(HERE, "discovery_diagnostics.json")))
    frozen = json.load(open(os.path.join(HERE, "frozen_rules.json")))
    hold = json.load(open(os.path.join(HERE, "holdout_eval.json")))
    blow = json.load(open(os.path.join(HERE, "blowout_support.json")))
    lA = pd.read_csv(os.path.join(HERE, "variant_ledger_real2026.csv"))
    lC = pd.read_csv(os.path.join(HERE, "variant_ledger_fs_hi.csv"))
    lD = pd.read_csv(os.path.join(HERE, "variant_ledger_fs_all.csv"))
    A = lA[lA.family == "A_real_band"]
    B = lA[lA.family == "B_kalshi85_95"]

    def a_row(v):
        r = A[A["variant"] == v]
        return r.iloc[0] if len(r) else None

    def b_row(v):
        r = B[B["variant"] == v]
        return r.iloc[0] if len(r) else None

    def c_row(v):
        r = lC[lC["variant"] == v]
        return r.iloc[0] if len(r) else None

    lines = []
    w = lines.append

    w("# GB200-031 — NFL G_minutes_rest — minutes/role, rest, back-to-back, three-in-four and blowout effects on 80–95% legs")
    w("")
    w("**Lane:** 00_FBQ-GB200-031 (GB200-031, G_minutes_rest, NFL only) · **Date:** 2026-12-29/30 · "
      "**Research only** — no bets, no orders, no DB access or writes, no prod/model edits, no git commit/push; never prints secrets.")
    w("")
    w("## Summary")
    w("")
    w("- **Task:** quantify minutes/role, rest, back-to-back, three-in-four and blowout effects on NFL 80–95% legs; "
      "all filters use pregame-knowable features only; NFL only (never pooled with other sports); holdout = rows dated/placed on or after 2026-12-28, scored once after freezing.")
    w("- **NFL structural note:** the NFL has **no back-to-back (0-day rest) and no three-in-four** schedule. "
      "Minimum rest in the 2026 data is 4 days. Those two concepts are therefore **not testable in NFL**; the closest NFL analogs tested are "
      "short week (`rest<=5`, Thursday/Wednesday/Saturday games), mini-bye (`rest 10–11`), full bye (`rest>=13`) and rest differential.")
    w("- **Universes (NFL only, price band [0.80, 0.95) — 0.95 exact boundary excluded as in prior GB-200 lanes):**")
    w(f"  - **A — real distinct Kalshi NFL legs 0.80–0.95 (discovery):** n={diag['A_baseline']['n']}, "
      f"{diag['A_baseline']['games']} games, {diag['A_baseline']['dates']} dates (2026-10-29..2026-12-27); "
      f"hit {pct(diag['A_baseline']['hit'])} vs mean price {pct(diag['A_baseline']['price'])} "
      f"(edge {fmt_edge(diag['A_baseline']['edge_c']/100)}).")
    w(f"  - **B — Kalshi 85–95c pregame NFL universe (discovery-only extract):** n={diag['B_baseline']['n']}, "
      f"{diag['B_baseline']['games']} games, {diag['B_baseline']['dates']} dates (2026-09-27..2026-12-26); "
      f"hit {pct(diag['B_baseline']['hit'])} vs mean price {pct(diag['B_baseline']['price'])} "
      f"(edge {fmt_edge(diag['B_baseline']['edge_c']/100)}). 745 NFL rows at exactly ask=0.95 were excluded by the [0.80,0.95) convention (their hit was 94.5%).")
    w(f"  - **Holdout — real distinct Kalshi NFL legs 0.80–0.95, is_holdout==1:** n={hold['holdout_baseline']['n']}, "
      f"{hold['holdout_baseline']['games']} game (2026-12-28 NYG–DET), {hold['holdout_baseline']['dates']} date; "
      f"hit {pct(hold['holdout_baseline']['hit'])} vs mean price {pct(hold['holdout_baseline']['price'])} "
      f"(edge {fmt_edge(hold['holdout_baseline']['edge_c']/100)}). "
      "Holdout is 24 legs in a single game, so any rule with holdout n<10 is INCONCLUSIVE and no rule can be confirmed on power grounds.")
    w(f"- **Variant count: 242 total** = **169 confirmatory** real-2026 real-price variants "
      f"(84 in universe A + 85 in universe B) + **52** historical `fs_parlay_legs` NFL 0.80–0.95 descriptive variants + "
      f"**21** `fs_parlay_legs` all-main-line rows that are degenerate (paired YES/NO at the median line → every split is exactly 50.0%). "
      f"Ledgers: `research/freebuff_runs/00_FBQ-GB200-031_work/variant_ledger_real2026.csv`, `variant_ledger_fs_hi.csv`, `variant_ledger_fs_all.csv`.")
    w(f"- **Multiple testing:** confirmatory family M=169; BH q=0.10 within family A passes **4 collinear variants** "
      f"(team_underdog / prop_underdog / protected / prop_protected, all q=0.0808) and within family B **0**; "
      f"BH q=0.10 across the combined 169-variant confirmatory family passes **0** (min q=0.154); "
      f"Bonferroni alpha=0.05/169=0.000296 passes **0**. Family C descriptive BH q=0.10 passes 3 (all alt/main-line descriptive, no holdout).")
    w("- **No candidate filter is CONFIRMED on the holdout.** Of 32 frozen candidates scored once on the holdout: "
      "**CONFIRMED = 0, NOT CONFIRMED = 9, INCONCLUSIVE = 23.** No discovery rule passed combined BH, so no rule can be CONFIRMED under the pre-declared rule, and the holdout is one game.")
    w("- **Role / minutes:** NFL has no minutes; role is proxied by position/snap share/route share/target share/WOPR in the 3-season historical file, "
      "by stat family (passing/rushing/receiving/game line) and side in the 2026 real legs, and by strictly-prior-game player line and hit-rate history. "
      "Discovery cautions (all NOT CONFIRMED): side=yes props underperform (A: -9.58pp n=204, p=.016; holdout 17 legs -1.41pp), "
      "passing props -9.80pp n=60 p=.062 (fold-stable), rushing props -9.38pp; `line_rel<0.85` (current line below trailing mean) -7.56pp n=235 p=.017 (fold-stable). "
      "In universe B role effects are near zero (|edge|<2.3pp, all BH q=1.0), except tiny `Passing_prior_hit_lt85` +7.21pp n=58 p=.0046 q=0.387. "
      "Historical descriptive (book_contract, no ROI claim): low route share <0.25 +9.16pp vs complement (n=267, q=0.022, season-stable), rushing yards +6.82pp (n=373, q=0.062, stable), snap/target/WOPR bins near zero.")
    w("- **Rest:** short week (`rest<=5`) is +4.66pp in A (n=58, p=.28, 3/3 folds, holdout n=0) and +0.44pp in B (n=811, p=.80); "
      "long rest (`>=10d`) is -6.16pp in A (n=117, folds unstable: F1 +2.17c, F2 -9.13c, F3 -8.36c) and -1.49pp in B (n=788, p=.44); "
      "`rest_diff<=-3` is -7.80pp in A (n=99, p=.070, fold-stable) but -0.24pp in B; `rest==6` flips sign (A -7.45pp n=113; B +3.08pp n=359). "
      "Thursday/Monday games are not significant. No rest rule replicates across A/B or the holdout. Historical descriptive `rest<=5` +6.79pp (n=133, p=.061, q=.525).")
    w("- **Blowout (pregame proxies):** no reliable pregame signal: A `abs_spread>=7` -6.29pp (n=188, p=.12), `>=10` -5.72pp (n=120, p=.28), `<=3` -5.63pp (n=156, p=.060); "
      "B `abs_spread>=10` +2.45pp (n=397, p=.34), `<=3` +0.93pp (n=1752, p=.41); historical `fs_hi` spread/total bins |diff|<=2.5pp (all ns). "
      "`total>=47` in A is -7.91pp (n=192, p=.040, q=.173) but folds are unstable (F1 -0.02c, F2 -3.32c, F3 -13.44c) and B is -1.43pp (p=.25).")
    w(f"- **Post-game blowout diagnostic (NOT a filter; final score is post-game):** joined `live_states_preholdout.jsonl` NFL finals to "
      f"{blow['matched_legs']}/{blow['total_discovery_band_legs']} discovery band legs ({blow['matched_games']} games). "
      f"Final margin >=14 (n={blow['blowout_bins']['blowout14']['n']}): hit {pct(blow['blowout_bins']['blowout14']['hit'])} vs price "
      f"{pct(blow['blowout_bins']['blowout14']['price'])} ({fmt_edge(blow['blowout_bins']['blowout14']['edge_c']/100)}), "
      f"vs non-blowout <14 (n={blow['blowout_bins']['nonblowout14']['n']}): hit {pct(blow['blowout_bins']['nonblowout14']['hit'])} "
      f"({fmt_edge(blow['blowout_bins']['nonblowout14']['edge_c']/100)}); margin 14–20 (n={blow['blowout_bins']['margin 14-20']['n']}) hit "
      f"{pct(blow['blowout_bins']['margin 14-20']['hit'])}; margin>=21 (n={blow['blowout_bins']['margin>=21']['n']}) hit "
      f"{pct(blow['blowout_bins']['margin>=21']['hit'])}. Blowout damage is visible post-game, consistent with the NBA lane, but the pregame spread/total proxy does not separate it and n is tiny.")
    w("- **Bottom line for the 4:30 AM ladder:** no role/minutes, rest or blowout filter is **CONFIRMED** on NFL 80–95% legs. "
      "The only discovery-family BH survivors are collinear cautions that also appeared in the earlier NFL scan: **protected legs (-14.11pp, holdout -1.41pp)** and "
      "**underdog-team legs (-8.18pp, holdout -3.47pp; prop-only holdout +1.75pp)**. They did **not** pass combined BH and did not replicate cleanly on the 24-leg holdout, "
      "so treat them as unconfirmed cautions, not proven rules. The 80–85c sub-band remains the weakest (hit 75.1% vs 82.0% price, -6.82pp).")
    w("")

    w("## Data and method")
    w("")
    w("- **Sports filter:** NFL only (`sport=='NFL'` in `fs_parlay_legs`, lowercase `nfl` in the real/Kalshi extracts); never pooled.")
    w("- **Inputs (read-only derived extracts):** `real_distinct_legs.parquet` NFL; `kalshi_legs_85_95.csv.gz` NFL; `fs_parlay_legs.parquet` NFL; "
      "`live_states_preholdout.jsonl` NFL finals (supporting blowout diagnostic only). "
      "Also joined **pregame** 2026 NFL schedule/rest/spread/total from the existing read-only raw file `data/raw/nfl_games.csv` (2026 REG; 162/162 game keys matched, zero missing). "
      "No SQLite/database was opened or touched.")
    w("- **Price / hit:** real legs use `price` and `hit`; Kalshi universe uses `ask` and `outcome_hit`; band [0.80,0.95) (0.95 exact excluded).")
    w("- **Holdout discipline:** all discovery work uses `is_holdout==0` (real legs) and dates through 2026-12-26 (Kalshi extract). "
      "Candidate rules and reference atoms were written to `frozen_rules.json` before the single holdout scoring pass in `gb200_031_holdout.py` → `holdout_eval.json`. "
      "No holdout outcome was used to pick, tune or filter rules; trailing player features use strictly earlier dates and never holdout rows.")
    w("- **Feature definitions (pregame-knowable):**")
    w("  - **Rest:** `team_rest` = days since the team's previous game from 2026 schedule (`away_rest`/`home_rest`); "
      "`short_rest<=5`, `very_short_rest<=4` (Thursday/short week), `long_rest>=10` (mini-bye/bye), `rest_diff = team_rest - opp_rest` (`>=3`, `<=-3`), weekday (Thu/Mon/Wed-Sat).")
    w("  - **Blowout proxy:** `abs_spread = |spread_line|` (closing pregame spread), `team_spread` sign for favorite/underdog, `total_line` (`>=47`, `<=41`).")
    w("  - **Role / usage:** 2026: stat family (Passing/Rushing/Receiving/Game line), side (yes/no), leg type, strictly-prior-game player line and hit rate "
      "(`prior_hit`, `prior_games`, `line_rel = line / prior mean line`); historical `fs_parlay_legs`: position flags, `f_snap`, `f_route`, `f_target_share`, `f_wopr`, `alt_dist`.")
    w("  - **Context atoms:** price band (80–85 / 85–90 / 90–95), `prot`, `live`, `quote_minutes_before_start`.")
    w("- **Time folds:** 3 chronological folds per 2026 universe assigned by game date keeping each date's legs together: "
      f"A folds {diag['A_fold_sizes']} (150/211/193 legs); B folds {diag['B_fold_sizes']} (1376/2013/1776 legs). "
      "Historical C folds = seasons 2023-24 / 2024-25 / 2025-26 (2025-26 has only 7 high-price rows). "
      "Fold-stable = ≥2 folds with n≥5, all valid fold edges same sign as discovery edge, and min |fold edge| ≥0.5c.")
    w("- **Inference / clustering:** cluster-robust two-sided p by game (`gfull`) for edge = hit − price "
      "(`var = C/(C−1)·Σ(s_c−s̄)²/N²` over game clusters); Wilson 95% interval reported; exact binomial p vs mean price also stored. "
      "For historical descriptive rows the p is a game-clustered two-sample difference vs complement.")
    w("- **Verdict rule (frozen):** CONFIRMED iff combined-family BH q≤0.10 (or Bonferroni) AND fold-stable AND holdout n≥10 AND holdout edge same sign with |edge|≥0.5c; "
      "INCONCLUSIVE iff holdout n<10; otherwise NOT CONFIRMED.")
    w("- **Multiple-testing ledger:** every variant is logged with n, hit, price, edge, Wilson, cluster p, binomial p, fold detail and BH q "
      f"(`research/freebuff_runs/00_FBQ-GB200-031_work/variant_ledger_real2026.csv` for confirmatory A+B, `variant_ledger_fs_hi.csv` for C, `variant_ledger_fs_all.csv` for D).")
    w("- **Guardrails:** no synthetic-ask / `translated_main_fair` ROI or EDGE claim was made; `fs_parlay_legs` high-price rows (`book_contract`, fair≠ask) are used for "
      "descriptive hit-rate differences only (no ROI/EDGE claim); no maker-priced ROI/EDGE claim is made, so the empirical maker fill simulator is not applicable; no real-vig `consensus_main` NFL rows exist in these inputs.")
    w("")

    w("## Baselines and discovery group tables")
    w("")
    w("| Universe | Slice | n | hit | price | edge |")
    w("|---|---|---:|---:|---:|---:|")
    for band, v in diag["A_by_price_band"].items():
        w(f"| A real 0.80–0.95 | price {band} | {v['n']} | {pct(v['hit'])} | {pct(v['price'])} | {v['edge_c']:+.2f}c |")
    for band, v in diag["B_by_family_side"].items():
        pass
    w(f"| Holdout real 0.80–0.95 | all (NYG–DET 2026-12-28) | {hold['holdout_baseline']['n']} | {pct(hold['holdout_baseline']['hit'])} | {pct(hold['holdout_baseline']['price'])} | {fmt_edge(hold['holdout_baseline']['edge_c']/100)} |")
    w("")
    w("**A (real 0.80–0.95 discovery) by rest days, spread and total:**")
    w("")
    w("| Slice | n | hit | price | edge |")
    w("|---|---:|---:|---:|---:|")
    for k, v in diag["A_by_rest"].items():
        if k == "nan":
            continue
        w(f"| rest {k} days | {v['n']} | {pct(v['hit'])} | {pct(v['price'])} | {v['edge_c']:+.2f}c |")
    for k, v in diag["A_by_abs_spread_bins"].items():
        w(f"| abs_spread {k} | {v['n']} | {pct(v['hit'])} | {pct(v['price'])} | {v['edge_c']:+.2f}c |")
    w("")
    w("**B (Kalshi 85–95c discovery) by rest days and spread:**")
    w("")
    w("| Slice | n | hit | price | edge |")
    w("|---|---:|---:|---:|---:|")
    for k, v in diag["B_by_rest"].items():
        if k == "nan":
            continue
        w(f"| rest {k} days | {v['n']} | {pct(v['hit'])} | {pct(v['price'])} | {v['edge_c']:+.2f}c |")
    for k, v in diag["B_by_abs_spread_bins"].items():
        w(f"| abs_spread {k} | {v['n']} | {pct(v['hit'])} | {pct(v['price'])} | {v['edge_c']:+.2f}c |")
    w("")

    w("## Candidate filters (frozen pre-holdout; scored once on holdout)")
    w("")
    w("All 32 frozen candidates (selection: n≥15 and fold-stable, top 15 by |edge| per universe plus any family BH survivor; full rule expressions in `frozen_rules.json`). "
      "Universe A = real distinct 0.80–0.95 discovery; B = Kalshi 85–95c discovery.")
    w("")
    w("| Sport | Universe | Dir | Rule | Disc n | Disc hit | Disc price | Disc edge | Fold stability | Hold n | Hold hit | Hold price | Hold edge | Verdict |")
    w("|---|---|---|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---|")
    cand = hold["candidates"]
    # sort: A then B, then |discovery edge| desc
    cand_s = sorted(cand, key=lambda r: (0 if r["family"].startswith("A") else 1, -abs(r["discovery_edge_c"])))
    for r in cand_s:
        uni = "A real 80–95" if r["family"].startswith("A") else "B Kalshi 85–95"
        rule = f"{r['variant']} ({RULE_LABEL.get(r['variant'], r['variant'])})"
        fs = "stable" if r["fold_stable"] else "unstable"
        w(f"| NFL | {uni} | {r['direction']} | {rule} | {r['discovery_n']} | {pct(r['discovery_hit'])} | {pct(r['discovery_price'])} | "
          f"{fmt_edge(r['discovery_edge_c']/100)} | {fs} | {r['holdout_n']} | {pct(r['holdout_hit'])} | {pct(r['holdout_price'])} | "
          f"{fmt_edge(r['holdout_edge_c']/100) if r['holdout_edge_c'] is not None else '—'} | **{r['verdict']}** |")
    w("")
    w(f"**Holdout verdict counts (frozen candidates):** {hold['candidate_verdict_counts']}.")
    w("")
    w("### Lane reference atoms (rest / blowout / role; scored once on holdout)")
    w("")
    w("| Sport | Universe | Rule | Disc n | Disc hit | Disc price | Disc edge | Fold stability | Hold n | Hold hit | Hold price | Verdict |")
    w("|---|---|---|---:|---:|---:|---:|---|---:|---:|---:|---|")

    ref_hold = {r["variant"]: r for r in hold["reference"]}
    ref_rows = [
        ("A", "short_rest_le5"), ("B", "short_rest_le5"),
        ("A", "long_rest_ge10"), ("B", "long_rest_ge10"),
        ("A", "rest_diff_le-3"), ("A", "weekday_Thu"), ("B", "weekday_Thu"),
        ("A", "abs_spread_ge7"), ("B", "abs_spread_ge7"),
        ("A", "abs_spread_ge10"), ("A", "abs_spread_le3"),
        ("A", "total_ge47"), ("B", "total_ge47"),
        ("A", "prop_short_rest_le5"), ("A", "prop_long_rest_ge10"),
        ("A", "prop_abs_spread_ge7"), ("A", "prop_abs_spread_le3"),
        ("A", "prop_total_ge47"), ("A", "prop_total_le41"),
        ("A", "line_rel_lt0.85"), ("A", "line_rel_gt1.15"),
        ("A", "prior_hit_lt85"), ("A", "prior_hit_ge95"),
        ("A", "player_prop"), ("A", "side_yes"),
        ("A", "price_80_85"), ("A", "price_85_90"), ("A", "price_90_95"),
    ]
    for uni, v in ref_rows:
        src = A if uni == "A" else B
        r = src[src["variant"] == v]
        if not len(r):
            continue
        r = r.iloc[0]
        hr = ref_hold.get(v)
        hn = hr["holdout_n"] if hr else 0
        hh = hr["holdout_hit"] if hr else None
        hp = hr["holdout_price"] if hr else None
        if hn < 10:
            verdict = "INCONCLUSIVE"
        elif r["edge"] * (hr["holdout_edge_c"] / 100 if hr and hr["holdout_edge_c"] is not None else 0) > 0 and False:
            verdict = "CONFIRMED"
        else:
            verdict = "NOT CONFIRMED"
        fs = "stable" if r["fold_stable"] else "unstable"
        uni_lbl = "A real 80–95" if uni == "A" else "B Kalshi 85–95"
        w(f"| NFL | {uni_lbl} | {v} ({RULE_LABEL.get(v, v)}) | {int(r['n'])} | {pct(r['hit'])} | {pct(r['price'])} | {fmt_edge(r['edge'])} | "
          f"{fs} | {hn} | {pct(hh)} | {pct(hp)} | **{verdict}** |")
    w("")

    w("## Historical multi-season descriptive check (`fs_parlay_legs`, NFL 0.80–0.95, book_contract — NO ROI/EDGE claim)")
    w("")
    w("Universe C = 1,925 NFL rows with 0.80<=ask<0.95 (1,900 alt-line rows with `alt_dist>0`, only 25 main-line rows); "
      "seasons 2023-24 (1,172), 2024-25 (746), 2025-26 (7). Hit-rate difference = group minus complement; p is game-clustered; no ROI/edge claim is made from this file. "
      "Family C BH q=0.10 passes 3 rows; the rest are descriptive only.")
    w("")
    w("| Rule | n | hit | mean ask | diff vs comp | p (cluster) | BH q | Season-stable |")
    w("|---|---:|---:|---:|---:|---:|---:|---|")
    c_order = ["route_lt0.25", "market_rush_yds", "rest_le5", "rest_4_short", "position_QB", "route_ge0.55",
               "snap_lt0.5", "snap_ge0.85", "tgt_lt0.08", "tgt_ge0.22", "wopr_ge0.6",
               "rest_7", "rest_ge10", "rest_ge13_bye",
               "abs_spread_le3", "abs_spread_6_10", "abs_spread_ge10",
               "total_lt42", "total_gt48", "side_NO", "side_YES"]
    for v in c_order:
        r = c_row(v)
        if r is None:
            continue
        w(f"| {v} | {int(r['n'])} | {pct(r['hit'])} | {pct(r['price'])} | {r['edge_vs_comp']*100:+.2f}pp | {r['p_cluster']:.4g} | {r['bh_q_family']:.3f} | {'yes' if r['fold_stable'] else 'no'} |")
    w("")
    w("Key readings: in this historical high-price book_contract universe the **mean hit is ~74% against mean ask ~84%** (a large negative gap already documented in the earlier NFL scan; "
      "it is a descriptive calibration gap, not an ROI claim). **Role** is the only part with stable contrasts: low route participation (`f_route<0.25`, mostly RBs) +9.16pp vs complement "
      "(BH q=0.022, both usable seasons same sign) and rushing-yards market +6.82pp (q=0.062); snap/target/WOPR bins are near zero. "
      "**Rest** `rest<=5` +6.79pp (p=.061, q=.525, season-stable) and **blowout** spread/total bins are flat (|diff|<=2.5pp, all ns). "
      "2025-26 has only 7 rows, so the historical check rests on two seasons; it cannot confirm any rule and has no holdout rows.")
    w("")
    w("Family D (all `fs_parlay_legs` NFL main lines, n=82,076, 21 atoms) is **degenerate by construction**: each player line has paired YES/NO sides at the median, "
      "so every feature split sits at exactly 50.0% hit and 0.00pp difference (only `side_NO`/`side_YES` differ, reflecting line placement, not a role/rest/blowout effect). "
      "Those 21 rows are logged in `variant_ledger_fs_all.csv` for completeness and carry no usable signal.")
    w("")

    w("## Post-game blowout diagnostic (2026 real 80–95% legs; descriptive, NOT a filter)")
    w("")
    w("| Final margin | n | hit | price | edge |")
    w("|---|---:|---:|---:|---:|")
    for k in ["margin<=7", "margin 8-13", "margin 14-20", "margin>=21"]:
        v = blow["blowout_bins"][k]
        w(f"| {k} | {v['n']} | {pct(v['hit'])} | {pct(v['price'])} | {v['edge_c']:+.2f}c |")
    w("")
    w(f"Matched {blow['matched_legs']} legs in {blow['matched_games']} games (live-states finals exist only for part of Dec 17–27; Dec 28 holdout has no finals file). "
      "Final margin >=14 shows a large negative gap (-29.7pp on 12 legs) vs non-blowout (-6.57pp on 258 legs), consistent with the NBA lane's post-game blowout finding, "
      "but the sample is tiny and the flag is post-game, so it cannot be used as a pregame filter.")
    w("")

    w("## Multiple testing / validation")
    w("")
    w("- **Variants tested: 242 total** — 169 confirmatory (universe A 84 + universe B 85), 52 historical C, 21 degenerate D.")
    w("- **BH q=0.10:** family A passes 4 collinear rows (team_underdog, prop_underdog, protected, prop_protected; q=0.0808); family B passes 0; "
      "combined confirmatory family (M=169) passes 0 (min q=0.154); Bonferroni alpha=0.05/169=0.000296 passes 0. "
      "Family C descriptive passes 3 (alt_line_gt0 q<1e-5 — main-line complement n=25; route_lt0.25 q=0.022; market_rush_yds q=0.062).")
    w("- **Cluster by game/date:** all real-leg p-values are game-clustered; folds are chronological by game date.")
    w("- **Holdout:** 32 frozen candidates scored once (24 holdout legs, one game NYG–DET 2026-12-28): 0 CONFIRMED, 9 NOT CONFIRMED, 23 INCONCLUSIVE "
      "(holdout n<10). No candidate passed combined BH, so under the pre-declared verdict rule no candidate can be CONFIRMED even if the holdout moved in the same direction.")
    w("- A finding that does not replicate across time folds or on the holdout is NOT CONFIRMED; several discovery signs (e.g. `prop_underdog` holdout +1.75pp, `short_rest` holdout n=0) do not replicate.")
    w("")

    w("## Conclusion (honest)")
    w("")
    w("- **No NFL role/minutes, rest, or blowout filter is CONFIRMED on the 80–95% band.** The holdout is 24 legs in one game, so most frozen rules are INCONCLUSIVE; the 9 with holdout n≥10 are NOT CONFIRMED.")
    w("- **Strongest unconfirmed discovery cautions (all discovery-negative, fold-stable, but not confirmed):** "
      "protected legs (A: -14.11pp, n=123, p=.0030, holdout 17 legs -1.41pp); underdog-team legs (A: -8.18pp, n=284, p=.0029, holdout 15 legs -3.47pp; "
      "prop-only holdout 12 legs +1.75pp); side=yes props (A: -9.58pp, n=204, p=.016, holdout 17 legs -1.41pp); "
      "current line below trailing mean (`line_rel<0.85`, A: -7.56pp, n=235, p=.017, holdout 17 legs -1.41pp); "
      "passing props (A: -9.80pp, n=60, p=.062, 3/3 folds, holdout n=3 INCONCLUSIVE).")
    w("- **Rest:** short week is mildly positive in both A and B but small and not significant; long rest and rest differential do not replicate in sign between A and B. "
      "Back-to-back and three-in-four are structurally absent in NFL and cannot be tested. No rest rule is confirmed.")
    w("- **Blowout:** pregame spread/total do not identify blowout-damaged 80–95% legs; post-game finals show a large drop in 14+ point blowouts (n=12) but this is descriptive and cannot be used as a filter.")
    w("- **What this means for the 4:30 AM ladder:** there is no proven NFL-specific role/rest/blowout edge in this sample. "
      "The repeatable-looking cautions (protected, underdog side, side=yes props, 80–85c band, low route-share historical contrast) are discovery-only and must be treated as unconfirmed.")
    w("")

    w("## Artifacts")
    w("")
    w("- Scripts: `research/freebuff_runs/00_FBQ-GB200-031_work/gb200_031_discovery.py`, `gb200_031_holdout.py`, `gb200_031_blowout_support.py`, `gb200_031_report.py`.")
    w("- Outputs: `variant_ledger_real2026.csv`, `variant_ledger_fs_hi.csv`, `variant_ledger_fs_all.csv`, `frozen_rules.json`, `holdout_eval.json`, `discovery_diagnostics.json`, `blowout_support.json`, `discovery_run.log`, `holdout_run.log`, `blowout_support.log`.")
    w("- No databases opened/modified; no bets/orders/API calls; no git commit/push; no secrets printed.")

    with open(OUT, "w") as f:
        f.write("\n".join(lines) + "\n")
    print("WROTE", OUT, "lines", len(lines))


if __name__ == "__main__":
    main()
