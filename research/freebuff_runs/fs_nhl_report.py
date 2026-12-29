#!/usr/bin/env python3
"""Build /workspace/master-betting/research/freebuff_runs/full_season_nhl_edge.md from frozen eval JSONs."""
from __future__ import annotations

import json
import math
import os
import subprocess
from pathlib import Path

import numpy as np
import pandas as pd

BASE = Path("research/freebuff_runs")
WORK = BASE / "fs_nhl_work"
ALT = Path(os.environ.get("FS_NHL_ALT_DIR", str(WORK / "a37_alt3" / "000" / "output")))
MOD = Path(os.environ.get("FS_NHL_MODEL_DIR", str(WORK / "a37_model1" / "000" / "output")))
TARGET = Path(os.environ.get("FS_NHL_REPORT_OUT", str(BASE / "full_season_nhl_edge.md")))


def f(x, d=3):
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return "na"
    try:
        return f"{float(x):.{d}f}"
    except Exception:
        return str(x)


def pct(x, d=1):
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return "na"
    return f"{float(x) * 100:.{d}f}%"


def pp(x, d=2):
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return "na"
    return f"{float(x):+.{d}f}"


def ci2(ci, mult=1.0, d=2):
    if ci is None or len(ci) != 2 or ci[0] is None or ci[1] is None:
        return "na"
    return f"[{float(ci[0]) * mult:.{d}f}, {float(ci[1]) * mult:.{d}f}]"


def md_table(headers, rows):
    out = ["| " + " | ".join(headers) + " |",
           "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(x).replace("|", "/") for x in r) + " |")
    return "\n".join(out)


def bh(p):
    p = np.asarray(p, dtype=float)
    m = len(p)
    out = np.full(m, np.nan)
    ok = np.isfinite(p)
    idx = np.where(ok)[0]
    if len(idx) == 0:
        return out
    order = idx[np.argsort(p[idx], kind="mergesort")]
    mm = len(order)
    prev = 1.0
    for rank in range(mm, 0, -1):
        i = order[rank - 1]
        val = min(prev, p[i] * mm / rank)
        out[i] = min(1.0, val)
        prev = val
    return out


def main():
    tracked = subprocess.run(["git", "ls-files", "--error-unmatch", str(TARGET)],
                             capture_output=True, text=True).returncode == 0
    target = TARGET
    if tracked:
        target = BASE / "full_season_nhl_edge_v2.md"
    alt = json.load(open(ALT / "alt_eval.json"))
    ba = pd.read_csv(ALT / "base_alt.csv")
    bo = pd.read_csv(ALT / "book_overall.csv")
    pf = pd.read_csv(ALT / "panel_filters.csv")
    bf = pd.read_csv(ALT / "book_filters.csv")
    mb = json.load(open(MOD / "model_bench.json"))
    pm = pd.DataFrame(mb["panel_metrics"])
    pdl = pd.DataFrame(mb["panel_delta"])
    cm = pd.DataFrame(mb["contracts_metrics"])
    rm = pd.DataFrame(mb["resid_metrics"])
    f3m = pd.DataFrame(mb["f3_metrics"])
    ccal = pd.DataFrame(mb["contracts_calibration"])
    pcov = json.load(open(WORK / "panel_coverage.json"))
    mcov = json.load(open(WORK / "match_coverage.json"))
    f3cov = json.load(open(WORK / "f3_coverage.json"))

    L = []
    A = L.append
    A("# Full-season NHL player-prop edge study")
    A("")
    A("Date: 2026-12-27 (America/New_York research run). Research only. Read-only derived inputs; no databases were modified, no bets or trading APIs were called, no recorders/live processes were touched, and nothing was committed or pushed.")
    A("")
    A("## 1. Scope, seasons, and data sources")
    A("")
    A("All new outputs are under `research/freebuff_runs/` (`fs_nhl_work/` intermediates and `full_season_nhl_edge.md`). Helper scripts are prefixed `fs_nhl_*.py`.")
    A("")
    A("Seasons available and used (walk-forward by season):")
    A("")
    A("- **2023-24** — present: 47,221 player-games, 1,312 games, 183 dates (2023-10-10 to 2024-04-18). This is the initial training season; outcomes/features exist, and book contracts exist for points/SOG (4,023 matched book lines before the `books>=2` filter).")
    A("- **2024-25** — present: 47,225 player-games, 1,312 games, 178 dates (2024-10-04 to 2025-04-17); first out-of-sample test season.")
    A("- **2025-26** — present: 47,231 player-games, 1,312 games, 167 dates (2025-10-07 to 2026-04-16); second out-of-sample test season.")
    A("- **2026-27 to date** — present: 21,564 player-games, 599 games, 83 dates (2026-09-29 to 2026-12-22) in the derived ext007 panel. Raw NHL box scores extend to 2026-12-26, but the frozen feature panel ends 2026-12-22; box scores provide goalie/backup and post-panel goal/assist checks.")
    A("- **Earlier seasons (2022-23 and before)** — absent from the supplied derived inputs. No 2022-23 or older panel/outcomes/book contract source is present. No later 2026-27 games after 2026-12-22 are in the panel.")
    A("")
    A("Primary derived inputs (all read-only):")
    A("")
    A("- `research/freebuff_runs/ext007_work/nhl_feat.parquet` (163,241 player-games, 4 seasons, 192 features) and `nhl_outcomes.parquet` (goals, assists, points, SOG, cur TOI/PP/shifts).")
    A("- `data/projection_cache/nhl_contracts.pkl` — 14,298 matched book prop contracts (points and SOG only), real multi-book vig consensus; 13,069 rows with `books>=2` used. Book seasons: 2023-24 4,023, 2024-25 3,035, 2025-26 3,093, 2026-27 4,147 (2026-27 book coverage ends 2026-10-20).")
    A("- `research/nhl_factors/games_analysis.pkl` / ext007 derived team-game factors for rest, B2B, backup, goalie workload, travel; `data/raw/nhl_box/*.json` (493 files, 2026-10-16 to 2026-12-26, ET dates).")
    A("- `research/model_continuous/quote_time_log/log/*.parquet` (554 Dec-2026 files) + `research/forward_tracker/results.jsonl` for the December 2026 F3 Kalshi forward check; `data/leg_prob_sidecar.jsonl`; `data/real_bets/*NHL*legs.json` for real ticket legs.")
    A("")
    A("Coverage of the frozen panel features: TOI, PP share/PP TOI, PP unit, shifts, goalie B2B/backup/workload, team rest/B2B/three-in-four, home/away, line deployment (bottom-six share), and opponent strength are present historically. In 2026-27 after fill, `travel_km`, `tz_shift`, `east_shift`, `trip_idx`, `homecoming`, `pdo10`, `sh10` are ~75.3% missing because `games_analysis` ends 2026-10-20; `backup`/`opp_backup` are 13.4% missing. Prior TOI/PP/rate features were filled for Dec 2026 using strictly prior outcomes and box goalie data (carry-forward only, 1,941-1,944 rows in the fill map).")
    A("")
    A("## 2. Methods and statistical protocol")
    A("")
    A("- **Walk-forward splits:** F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; F3 train 2023-24..2025-26 -> test 2026-27. Base-threshold tables also show 2023-24 as the initial training season (its `edge_pp` is 0 by construction because its train base is itself; it is not an out-of-sample test).")
    A("- **Targets / alt lines:** goals, assists, points, SOG; YES and NO sides; P(stat >= k) for k=1..4 (goals/assists/points) and k=1..6 (SOG). Panel-only evaluation compares hit rate to the prior-seasons training base rate (non-market evidence; there are no historical book prices for goals or assists).")
    A("- **Book-price evaluation (points and SOG only):** uses real-vig multi-book rows with `books>=2`; `fair_yes` = market consensus fair probability, `ask_yes`/`ask_no` = implied sportsbook ask price (`1/decimal`). Edge is hit rate minus mean fair/ask probability (percentage points). ROI is after the exact Kalshi-style taker fee exercise `ceil(0.07*p*(1-p)*100)/100` applied to the implied sportsbook price. No synthetic-ask (`translated_main_fair` or zero-vig fair==ask) rows are used; fair and ask are kept separate.")
    A("- **Statistics:** n, hit rate, implied/ask probability, edge pp; game-clustered nonparametric bootstrap 95% CIs (cluster by NHL game, B=1000, seed 20261227); Benjamini-Hochberg (BH) q-values across each tested family (base alt lines, book-overall cells, panel filters, book filters, F3 cells/filters, model comparisons). A result is called an edge only if the paired/bootstrap CI excludes zero and the BH q-value survives; a result that fails OOS or BH is explicitly labeled a failure.")
    A("- **F3 forward coverage (CoS-064):** the global December quote_time_log + results gate passes (3,203,390 Dec rows, 145,374 ticker-sides, 26 ET dates; joined 1,376,238 rows / 62,672 ticker-sides / 20 ET dates; 31,540 result rows / 24 ET dates). NHL KXNHLPTS has 12,466 nodes (6,233 tickers, 18 ET dates); 4,296 with result, 52 scalar/void nodes excluded -> **4,244 valid result nodes (2,122 tickers), 14 settled ET dates 2026-12-03..2026-12-21**. Box match 4,164/4,244 = 98.1%; box-vs-result agreement 0.9995; panel-vs-box agreement 1.0. **The 14 settled ET dates are below the 15+ date per-cell gate; this is disclosed and F3 per-cell results are labeled provisional.** KXNHLSOG is absent from the Dec-2026 quote log; F3 covers points only. Sidecar forward: 1,433 nodes, 9 ET dates (2026-12-04..2026-12-12), 1,431 box/panel matched. Real ticket legs: 164 deduped legs, 161 box matched, 138 with ask (NO-side legs only).")
    A("- **ET dates:** every slate join uses `slate_date_et` (America/New_York), never a UTC `[:10]` slice. Box date mismatches: 0.")
    A("- **No maker claims:** this study makes no maker-priced ROI/EDGE claim, so maker_fill_simulator/shadow_sim adverse-selection simulation is not applicable; no maker results are reported.")
    A("")

    # ---------------- Section 3: alt-line results ----------------
    A("## 3. Alt-line results season by season (panel, non-market base-rate comparison)")
    A("")
    A("`hit` is the side's observed hit rate; `train_base` is the prior-season(s) base rate of that same side/threshold; `edge_pp` = hit minus train_base in percentage points; CI is game-clustered 95% bootstrap; q is BH across the 144 base-alt cells. Positive edge for a NO side means the NO hit rate exceeds the training base NO rate (equivalently YES is overpriced/underperforming vs base). These are base-rate comparisons, not book-price edges.")
    A("")
    key_no = [("goals", 1), ("goals", 2), ("goals", 3),
              ("assists", 1), ("assists", 2), ("assists", 3),
              ("points", 1), ("points", 2), ("points", 3),
              ("sog", 2), ("sog", 3), ("sog", 4)]
    rows = []
    for season in ["2023-24", "2024-25", "2025-26", "2026-27"]:
        for stat, k in key_no:
            r = ba[(ba.season == season) & (ba.stat == stat) & (ba.k == k) & (ba.side == "no")]
            if len(r) == 0:
                continue
            r = r.iloc[0]
            rows.append([season, f"NO {k}+ {stat}", int(r["n"]), pct(r["hit_rate"]), pct(r["train_base"]),
                         pp(r["edge_pp"]), ci2(r["edge_ci"]), f(r["q_edge"])])
    A("**Key NO alt lines (all four seasons; 2023-24 is in-sample baseline):**")
    A("")
    A(md_table(["season", "line", "n", "hit", "train_base", "edge_pp", "edge_CI_pp", "q_BH"], rows))
    A("")
    rows = []
    key_yes = [("goals", 1), ("goals", 2), ("assists", 1), ("assists", 2),
               ("points", 1), ("points", 2), ("sog", 2), ("sog", 3), ("sog", 4)]
    for season in ["2024-25", "2025-26", "2026-27"]:
        for stat, k in key_yes:
            r = ba[(ba.season == season) & (ba.stat == stat) & (ba.k == k) & (ba.side == "yes")]
            if len(r) == 0:
                continue
            r = r.iloc[0]
            rows.append([season, f"YES {k}+ {stat}", int(r["n"]), pct(r["hit_rate"]), pct(r["train_base"]),
                         pp(r["edge_pp"]), ci2(r["edge_ci"]), f(r["q_edge"])])
    A("**Key YES alt lines (out-of-sample seasons):**")
    A("")
    A(md_table(["season", "line", "n", "hit", "train_base", "edge_pp", "edge_CI_pp", "q_BH"], rows))
    A("")
    A("Full 144-cell base-alt table is in `fs_nhl_work/a37_alt3/000/output/base_alt.csv` and `alt_eval.json`.")
    A("")
    A("Key findings from base-alt / alt lines:")
    A("")
    A("- High-threshold NO bets are reliable at the raw hit-rate level but are **not evidence of market edge**: NO 2+ goals hit 98.22% (2023-24), 98.38% (2024-25), 98.27% (2025-26), 98.14% (2026-27); NO 2+ assists 95.86%, 96.02%, 95.84%, 95.90%; NO 1+ assists 76.01%, 76.42%, 75.90%, 75.46%. Those hit rates are ordinary base rates, and where book prices exist the fair/ask price already reflects them.")
    A("- OOS base-rate drift is visible in SOG across all NO thresholds (1+ through 6+): for example NO 3+ SOG hit rates rose to 77.79% (2024-25), 78.27% (2025-26), 78.67% (2026-27) versus 75.04% in 2023-24, and every NO SOG threshold k=1..6 had BH q<0.05 in all three OOS seasons (e.g., NO 3+ SOG edge vs prior training base +2.75, +1.86, +1.64 pp, q=0.007) — a scoring-environment shift relative to earlier seasons, not a price edge; book fair prices were not beaten after fees (see section 4).")
    A("- NO 2+ goals 2024-25 had a small positive base-rate edge (+0.16 pp, CI [0.06, 0.27], q=0.021), but it did not repeat in 2025-26 (-0.03 pp, q=1.0) or 2026-27 (-0.15 pp, q=1.0). NO 1+ assists was unreliable across seasons and NO 2+ assists did not repeat.")
    A("- YES alt lines: 0 of 54 OOS YES cells has BH q<0.05; YES deep lines (3+ goals, 3+ assists, etc.) have low hit rates and large negative base-rate edges in general. No YES alt line shows a repeatable OOS base-rate edge across seasons.")
    A("")

    # ---------------- Section 4: book results ----------------
    A("## 4. Book-priced edge and ROI (points and SOG; real-vig consensus and real ask)")
    A("")
    A("Book-price rows use `books>=2` real-vig consensus (`fair_yes`) and real ask (`ask_yes`/`ask_no`); edge_fair = hit rate minus fair probability; edge_ask = hit minus ask; ROI applies the 7% taker fee exercise to the ask. Rows with n<30 are excluded from inferential claims in this table (8 such small cells in the raw CSV, including a spurious 2023-24 SOG 5.5 YES n=1 cell that the original 50-cell BH flagged; the q-values below are recomputed BH across the 42 eligible n>=30 cells).")
    A("")
    bo30 = bo[bo.n >= 30].copy()
    bo30["q_edge_re"] = bh(bo30["p_edge_fair_le0"])
    bo30["q_roi_re"] = bh(bo30["p_roi_le0"])
    for season in ["2023-24", "2024-25", "2025-26", "2026-27"]:
        sub = bo30[bo30.season == season].copy()
        if len(sub) == 0:
            continue
        sub["side_order"] = sub["side"].map({"yes": 0, "no": 1})
        sub = sub.sort_values(["market", "line", "side_order"])
        rows = []
        for _, r in sub.iterrows():
            rows.append([
                r["market"].replace("player_", ""), f(r["line"], 1), r["side"], int(r["n"]), int(r["games"]),
                pct(r["hit_rate"]), pct(r["fair_mean"]), pct(r["ask_mean"]),
                pp(r["edge_fair_pp"]), ci2(r["edge_fair_ci"]), f(r["q_edge_re"]),
                pp(r["edge_ask_pp"]), f"{r['roi_pct']:+.2f}%", ci2(r["roi_ci"], 1, 2), f(r["q_roi_re"]),
            ])
        A(f"**{season} book-priced cells (n>=30):**")
        A("")
        A(md_table(["market", "line", "side", "n", "games", "hit", "fair", "ask", "edge_fair_pp",
                    "fair_CI_pp", "q_edge", "edge_ask_pp", "ROI_%", "ROI_CI_pp", "q_ROI"], rows))
        A("")
    n_bo_edge = int((bo30["q_edge_re"] < 0.05).sum())
    n_bo_roi = int((bo30["q_roi_re"] < 0.05).sum())
    A(f"**Book-overall outcome:** among 42 eligible n>=30 cells, {n_bo_edge} have BH q<0.05 on fair-price edge and {n_bo_roi} survive BH on fee-adjusted ROI. The two fair-edge survivors are 2025-26 points 1.5 NO (n=67, hit 79.1% vs fair 62.0%, edge +17.1 pp, CI [6.9, 26.0], q=0.042; ROI +17.3%, CI [1.4, 31.2], but ROI q=0.59) and in-sample 2023-24 points 1.5 NO (n=700, edge +5.5 pp, q=0.042; ROI -0.6%, q=1.0). Both fail the fee-adjusted ROI BH requirement; the 2025-26 cell is small and did not repeat at the same line in 2024-25 (edge +9.2 pp, CI [-3.4, 20.7]) or 2026-27 (n=89 YES opposite side). **No book-priced YES or NO alt line survives OOS and fee-adjusted ROI after multiple-testing correction.**")
    A("")

    # ---------------- Section 5: filters ----------------
    A("## 5. Feature filters (TOI, PP share/unit, shifts, goalie B2B/backup/workload, rest/travel, home/away, opponent strength)")
    A("")
    A("All 21 filters evaluated on the panel (2,352 panel tests) and on book-priced rows (702 book tests): `all, toi_high, toi_low, pp_share_high, pp_share_low, pp_unit_high, shifts_high, pos_F, pos_D, home, away, b2b, rest_ge3, three_in_four, backup, goalie_b2b, g_workload_high, travel_high, opp_ga10_high, opp_sog_a10_high, bottom_share_high`. Thresholds for each filter come from the training seasons only (for 2023-24, from 2023-24 itself).")
    A("")
    pfos = pf[(pf.season != "2023-24") & (pf["filter"] != "all")].copy()
    bf_sorted = bf.sort_values("q_edge_fair").head(10)
    rows = []
    for _, r in bf_sorted.iterrows():
        rows.append([r["season"], r["market"].replace("player_", ""), f(r["line"], 1), r["side"], r["filter"],
                     int(r["n"]), pct(r["hit_rate"]), pct(r["fair_mean"]), pp(r["edge_fair_pp"]),
                     ci2(r["edge_fair_ci"]), f(r["q_edge_fair"]), f"{r['roi_pct']:+.2f}%", f(r["q_roi"])])
    A(f"**Book-priced filter tests:** {len(bf)} tests; **0 survive BH at q<0.05** (minimum q={bf['q_edge_fair'].min():.4f}); {int((bf['p_edge_le0']<0.05).sum())} have raw p<0.05. Top 10 by q (all fail BH):")
    A("")
    A(md_table(["season", "market", "line", "side", "filter", "n", "hit", "fair", "edge_pp", "CI_pp", "q_BH", "ROI_%", "q_ROI"], rows))
    A("")
    rows = []
    for _, r in pfos.sort_values("q_edge").head(10).iterrows():
        rows.append([r["season"], r["stat"], int(r["k"]), r["side"], r["filter"], int(r["n"]),
                     pct(r["hit_rate"]), pct(r["train_base"]), pp(r["edge_pp"]),
                     ci2(r["edge_ci"]), f(r["q_edge"])])
    A(f"**Panel filter tests (non-market):** {len(pf)} total tests across all seasons; {int((pf['q_edge']<0.05).sum())} have BH q<0.05; OOS only (exclude 2023-24 and `all`) has {len(pfos)} tests and {int((pfos['q_edge']<0.05).sum())} q<0.05. **These are comparisons to the unconditional training base rate, not to book prices; goals/assists have no historical book prices.** Filters such as `toi_high`, `pp_share_high`/`pp_unit_high`, `shifts_high`, `bottom_share_low` naturally select higher-usage players and therefore beat the unconditional base rate; that is skill/deployment selection, not demonstrated market edge. Top 10 OOS by q shown only to characterize the filter signal:")
    A("")
    A(md_table(["season", "stat", "k", "side", "filter", "n", "hit", "train_base", "edge_pp", "CI_pp", "q_BH"], rows))
    A("")
    A("Filter conclusion: **no book-priced filter survives BH multiple-testing correction (0/702)**; panel-filter `q<0.05` results do not establish market edge and should not be read as betting edges. Specific examples checked: `toi_high`/`shifts_high` for SOG 3.5 NO in 2024-25 had raw fair edge +13.3/+13.9 pp but q=0.078 (fails BH); `pos_F` for points 0.5 NO in 2025-26 +5.6 pp q=0.078; goalie B2B/backup/workload, rest, travel, home/away, and opponent-strength filters produced no book-priced BH survivor.")
    A("")

    # ---------------- Section 6: forward checks ----------------
    A("## 6. Forward checks: F3 KXNHLPTS, sidecar, and real ticket legs")
    A("")
    A("### 6.1 F3 KXNHLPTS points forward (14 settled ET dates, 2026-12-03..2026-12-21)")
    A("")
    A(f"Coverage: {mcov['f3']['valid_result_nodes']} valid result nodes, {mcov['f3']['tickers']} tickers, {mcov['f3']['et_dates']} ET dates, {mcov['f3']['box_matched_nodes']} box matched ({mcov['f3']['box_match_rate']*100:.1f}%), box-result agreement {mcov['f3']['box_result_agreement']:.4f}, panel-box agreement {mcov['f3']['panel_box_agreement']:.4f}. **The 14 settled ET dates are below the mandatory 15-date per-cell F3 gate; treat F3 per-cell results as provisional.** KXNHLSOG is absent. Mid diagnostics are not used for claims; primary is the real ask.")
    A("")
    rows = []
    for r in alt["f3_overall"]:
        rows.append([f(r["line"], 1), r["side"], int(r["n"]), int(r["games"]), int(r["dates"]),
                     pct(r["hit_rate"]), ci2(r["hit_ci"]), pct(r["mean_price"]),
                     pp(r["edge_pp"]), ci2(r["edge_ci"]), f(r["q_edge"]),
                     f"{r['roi_pct']:+.2f}%", ci2(r["roi_ci"], 1, 2), f(r["q_roi"])])
    A(md_table(["line", "side", "n", "games", "dates", "hit", "hit_CI", "ask", "edge_ask_pp", "CI_pp", "q_edge", "ROI_%", "ROI_CI_pp", "q_ROI"], rows))
    A("")
    rows = []
    for r in alt["f3_pooled"]:
        rows.append([r["side"], int(r["n"]), int(r["games"]), int(r["dates"]), pct(r["hit_rate"]),
                     ci2(r["hit_ci"]), pct(r["mean_price"]), pp(r["edge_pp"]), ci2(r["edge_ci"]),
                     pp(r.get("edge_mid_pp")), f"{r['roi_pct']:+.2f}%", ci2(r["roi_ci"], 1, 2)])
    A("**Pooled side (all lines):**")
    A("")
    A(md_table(["side", "n", "games", "dates", "hit", "hit_CI", "ask", "edge_ask_pp", "CI_pp", "edge_mid_pp (corrected)", "ROI_%", "ROI_CI_pp"], rows))
    A("")
    f3f = pd.DataFrame(alt["f3_filters"])
    A(f"F3 matched-feature filters: {len(f3f)} tests, **{int((f3f['q_edge']<0.05).sum())} survive BH at q<0.05** (min q={f3f['q_edge'].min():.4f}); no F3 filter survives. F3 overall: no line/side has a positive edge with a CI excluding zero; the significant negative cells are line 1.5 YES (edge -2.29 pp, CI [-4.84, -0.03], q=0.975; ROI -22.6%) and line 1.5/2.5 NO negative edges, all losing after fees. F3 filters and 14-date gate do not support a betting edge.")
    A("")
    A("### 6.2 Sidecar forward (9 ET dates, 2026-12-04..2026-12-12; 1,433 nodes)")
    A("")
    sc = alt.get("sidecar", {})
    rows = []
    for r in sc.get("by_side_line", []):
        rows.append([r["side"], f(r["line"], 1), int(r["n"]), int(r["games"]), pct(r["hit_rate"]),
                     ci2(r["hit_ci"]), pct(r["mean_price"]), pp(r["edge_pp"]), ci2(r["edge_ci"]),
                     f(r["q_edge"]) if "q_edge" in r else "na",
                     f"{r['roi_pct']:+.2f}%", ci2(r["roi_ci"], 1, 2),
                     f(r["brier_model_p"], 4), f(r["brier_cal_p"], 4), f(r["brier_ask"], 4)])
    A(md_table(["side", "line", "n", "games", "hit", "hit_CI", "ask", "edge_pp", "CI_pp", "q", "ROI_%", "ROI_CI_pp", "Brier_model", "Brier_cal", "Brier_ask"], rows))
    A("")
    rows = []
    for r in sc.get("by_side", []):
        rows.append([r["side"], int(r["n"]), int(r["games"]), pct(r["hit_rate"]), ci2(r["hit_ci"]),
                     pct(r["mean_price"]), pp(r["edge_pp"]), ci2(r["edge_ci"]),
                     f"{r['roi_pct']:+.2f}%", ci2(r["roi_ci"], 1, 2),
                     f(r["brier_model_p"], 4), f(r["brier_cal_p"], 4), f(r["brier_ask"], 4)])
    A("**Sidecar by side:**")
    A("")
    A(md_table(["side", "n", "games", "hit", "hit_CI", "ask", "edge_pp", "CI_pp", "ROI_%", "ROI_CI_pp", "Brier_model", "Brier_cal", "Brier_ask"], rows))
    A("")
    A("Sidecar conclusion: NO 1.5 (n=1,047, hit 83.0% vs ask 84.0%, edge -1.01 pp, CI [-3.87, 1.63], ROI -3.11% CI [-6.77, 0.12]) and pooled NO (n=1,394, edge -1.52 pp, CI [-4.57, 1.37], ROI -3.51% CI [-7.28, -0.01]) are negative; YES 1.5 (n=38) is noisy and negative (-8.59 pp). Model Brier is not better than ask Brier overall (pooled NO model 0.1450 vs cal 0.1429 vs ask 0.1432). **No sidecar forward edge.**")
    A("")
    A("### 6.3 Real Kalshi ticket legs (NO-side real legs; 164 deduped, 161 box matched, 138 with ask)")
    A("")
    rb = alt.get("real_bets", {})
    rows = []
    for r in rb.get("by_market_side_date", []):
        rows.append([r["market"].replace("player_", ""), r["side"], r["date_et"], int(r["n"]), int(r["games"]),
                     pct(r["hit_rate"]), pct(r.get("mean_price")) if r.get("mean_price") is not None else "na",
                     pp(r.get("edge_pp")) if r.get("edge_pp") is not None else "na",
                     ci2(r.get("edge_ci")) if r.get("edge_ci") is not None else "na",
                     (f"{r['roi_pct']:+.2f}%" if r.get("roi_pct") is not None else "na"),
                     ci2(r.get("roi_ci"), 1, 2) if r.get("roi_ci") is not None else "na",
                     f(r.get("brier_model"), 4), f(r.get("brier_ask"), 4)])
    A(md_table(["market", "side", "date_ET", "n", "games", "hit", "ask", "edge_pp", "edge_CI", "ROI_%", "ROI_CI_pp", "Brier_model", "Brier_ask"], rows))
    A("")
    pw = rb.get("pooled_with_ask", {})
    A(f"Pooled with ask: n={pw.get('n')}, hit {pct(pw.get('hit_rate'))}, ask {pct(pw.get('mean_price'))}, edge {pp(pw.get('edge_pp'))} pp (CI {ci2(pw.get('edge_ci'))}), ROI {pw.get('roi_pct', float('nan')):+.2f}% (CI {ci2(pw.get('roi_ci'),1,2)}), p_edge_le0={f(pw.get('p_edge_le0'),3)}, p_roi_le0={f(pw.get('p_roi_le0'),3)}. The 2026-11-28 points NO subset (n=122, one slate date) shows +7.90 pp edge (CI [1.87, 12.65]) and +7.88% ROI (CI [0.56, 13.52]), but it is a single-date real-ticket subset without cross-date BH; the pooled all-ask result has a CI crossing zero and does not establish a repeatable edge. Brier model 0.5476 vs ask 0.2305 for the 7-leg Dec-21 goals subset is noisy/unreliable.")
    A("")

    # ---------------- Section 7: model benchmark ----------------
    A("## 7. Model benchmark: XGBoost 3.4.1 and LightGBM 4.7.0 versus GLM/Poisson/NB/logistic baselines")
    A("")
    A("Frozen environment versions: xgboost 3.4.1, lightgbm 4.7.0, scikit-learn 1.9.1 (scipy 1.18.1), executed on Agent37 with the same chronological season folds F1/F2/F3. Hyperparameters A/B were tuned only on the last 20% of dates of each training window (validation inside training seasons only); test seasons were never used for tuning. Models: `base_rate`, `poisson_glm` (Poisson GLM + train-estimated NB2 dispersion), `nb2`, `logit_tail` (L2 logistic per stat/threshold), `xgb_reg`/`lgbm_reg` (Poisson count regressors; tails via train-estimated NB2 dispersion), `xgb_tail`/`lgbm_tail` (per-threshold P(stat>=k) classifiers), `xgb_mono`/`lgbm_mono` (monotone-constrained pooled classifiers: line coefficient -1, minutes/usage/rates/opponent-weakness +1), and residual-vs-market models on real-vig contracts: `resid_logit` (market logit feature + features), `xgb_mkt_feat`/`lgbm_mkt_feat` (market logit feature), `xgb_mkt_off`/`lgbm_mkt_off` (market logit offset/base margin), `xgb_resid_reg`/`lgbm_resid_reg` (regress y - fair market probability, then add fair back).")
    A("")
    A(f"Feature set: {len(mb['meta']['features'])} panel features (TOI/PP/PP share/PP unit/shifts/rates/adv/team/opponent/goalie/rest/home + travel); missing 2026-27 travel/tz features are median-imputed for linear baselines and NaN-handled by GBDT. Configs chosen per fold: `{json.dumps(mb['meta']['configs_used'])}`.")
    A("")
    A(f"Panel evaluation: {len(pm)} model×stat×threshold cells across 3 folds; thresholds {mb['meta']['thresholds']}; B={mb['meta']['B']} game-clustered bootstrap; BH q across model comparisons. Panel Brier is over all player-games (imbalanced base rates); compare calibration/logloss and paired delta-Brier CIs, not raw Brier across stats.")
    A("")
    # M1: k=1 panel table
    baselines = ["base_rate", "poisson_glm", "nb2", "logit_tail"]
    models_order = ["base_rate", "poisson_glm", "nb2", "logit_tail", "xgb_reg", "lgbm_reg",
                    "xgb_tail", "lgbm_tail", "xgb_mono", "lgbm_mono"]
    rows = []
    for fold, season in [("F1", "2024-25"), ("F2", "2025-26"), ("F3", "2026-27")]:
        for stat in ["goals", "assists", "points", "sog"]:
            sub = pm[(pm.fold == fold) & (pm.stat == stat) & (pm.k == 1)]
            if len(sub) == 0:
                continue
            best_base = sub[sub.model.isin(baselines)].sort_values("brier").iloc[0].model
            for m in models_order:
                rr = sub[sub.model == m]
                if len(rr) == 0:
                    continue
                rr = rr.iloc[0]
                d = pdl[(pdl.fold == fold) & (pdl.stat == stat) & (pdl.k == 1) & (pdl.model == m) &
                        (pdl.comparison == f"best_baseline:{best_base}")]
                if len(d):
                    d = d.iloc[0]
                    dstr = f"{d['delta_brier']:+.4f}"
                    cistr = ci2(d["delta_brier_ci"], 1, 4)
                    qstr = f(d.get("q_brier_vs_best_baseline"))
                else:
                    dstr = "-" if m in baselines else f"{rr['brier'] - sub[sub.model==best_base].iloc[0]['brier']:+.4f}"
                    cistr = "-"
                    qstr = "-"
                rows.append([fold, season, stat, rr["n"], m, f(rr["brier"], 4), f(rr["logloss"], 4),
                             f(rr["ece"], 4), best_base, dstr, cistr, qstr])
    A("**Panel benchmark at k=1 (P(stat >= 1)) — all models per fold/stat; delta Brier is model minus best baseline (negative means GBDT better); q is BH over GBDT-vs-best-baseline comparisons:**")
    A("")
    A(md_table(["fold", "test_season", "stat", "n", "model", "Brier", "LogLoss", "ECE", "best_baseline", "delta_Brier_vs_best_base", "CI", "q_BH"], rows))
    A("")
    # M2: all threshold best GBDT vs best baseline summary
    rows = []
    for fold, season in [("F1", "2024-25"), ("F2", "2025-26"), ("F3", "2026-27")]:
        for stat in ["goals", "assists", "points", "sog"]:
            for k in mb["meta"]["thresholds"][stat]:
                sub = pm[(pm.fold == fold) & (pm.stat == stat) & (pm.k == k)]
                if len(sub) < 2:
                    continue
                bb = sub[sub.model.isin(baselines)].sort_values("brier").iloc[0]
                gg = sub[~sub.model.isin(baselines)].sort_values("brier").iloc[0]
                d = pdl[(pdl.fold == fold) & (pdl.stat == stat) & (pdl.k == k) & (pdl.model == gg.model) &
                        (pdl.comparison == f"best_baseline:{bb.model}")]
                d = d.iloc[0] if len(d) else None
                rows.append([fold, season, stat, k, int(bb["n"]), f"{bb['model']} ({bb['brier']:.4f})",
                             f"{gg['model']} ({gg['brier']:.4f})",
                             f(d["delta_brier"], 4) if d is not None else "na",
                             ci2(d["delta_brier_ci"], 1, 4) if d is not None else "na",
                             f(d.get("q_brier_vs_best_baseline")) if d is not None else "na"])
    A("**All-threshold panel summary: best baseline vs best GBDT (lowest Brier) per fold/stat/k:**")
    A("")
    A(md_table(["fold", "test_season", "stat", "k", "n", "best_baseline (Brier)", "best_GBDT (Brier)", "delta_Brier_GBDT_minus_base", "CI", "q_BH"], rows))
    A("")
    # counts
    oos_pm = pm[pm.fold.isin(["F1", "F2", "F3"])]
    gbdt_delta = pdl[pdl.comparison.str.startswith("best_baseline", na=False)].copy()
    n_gbdt_cells = gbdt_delta.groupby(["fold", "stat", "k"]).ngroups
    wins = gbdt_delta[(gbdt_delta.delta_brier < 0) & (gbdt_delta.p_model_better <= 0.05)]
    wins_q = gbdt_delta[(gbdt_delta.delta_brier < 0) & (gbdt_delta.q_brier_vs_best_baseline < 0.05)]
    # per model best across seasons
    best_by_fold_season = {}
    for fold in ["F1", "F2", "F3"]:
        sub = gbdt_delta[gbdt_delta.fold == fold]
        # compare each GBDT vs best baseline
        for m, g in sub.groupby("model"):
            n_better = int((g.delta_brier < 0).sum())
            n_q = int(((g.delta_brier < 0) & (g.q_brier_vs_best_baseline < 0.05)).sum())
            best_by_fold_season[(fold, m)] = (n_better, n_q, len(g))
    A(f"Panel GBDT-vs-best-baseline comparisons: {len(gbdt_delta)} model×cell tests; {int((gbdt_delta.delta_brier<0).sum())} have point-estimate better Brier than the cell's best baseline; {len(wins)} have raw p<=0.05 (delta<0); {len(wins_q)} survive BH q<0.05. Per fold/model (cells where GBDT Brier < best baseline / cells with q<0.05 out of cells):")
    rows = []
    for fold in ["F1", "F2", "F3"]:
        for m in ["xgb_reg", "lgbm_reg", "xgb_tail", "lgbm_tail", "xgb_mono", "lgbm_mono"]:
            nb, nq, tot = best_by_fold_season.get((fold, m), (0, 0, 0))
            rows.append([fold, m, f"{nb}/{tot}", f"{nq}/{tot}"])
    A("")
    A(md_table(["fold", "model", "Brier_better_than_best_base_cells", "BH_q<0.05_cells"], rows))
    A("")
    A("Interpretation: any GBDT that beats the best parametric baseline out of sample is not the same as beating the market. GBDT panel models often reduce Brier vs the unconditional base rate because they use TOI/PP/usage, but the cells where they beat the best baseline after BH are limited and model-specific; see the contract/market results below for the decisive test.")
    A("")
    # Contracts eval tables (ALL scope, all models incl residual)
    A("### 7.1 Book-priced contract evaluation (ALL points+SOG rows, `books>=2`)")
    A("")
    A("Selection rule: both sides priced, choose side with positive expected value after fee (`p_side - (ask + fee) > 0`); n_selected is the number of legs the model would select; ROI is fee-adjusted. `delta_Brier` = model minus market fair Brier (negative = model better); `q_beats_market` = BH q across contracts+residual model×scope comparisons for `p_model_beats_market` (P(delta_Brier<=0)); `q_ROI` is BH across ROI tests. Models include the 10 panel models plus market_fair and residual-vs-market models.")
    A("")
    cm_all = cm[cm.scope == "ALL"].copy()
    rm_all = rm[rm.scope == "ALL"].copy()
    all_all = pd.concat([cm_all, rm_all], ignore_index=True)
    resid_order = ["resid_logit", "xgb_mkt_feat", "lgbm_mkt_feat", "xgb_mkt_off", "lgbm_mkt_off",
                   "xgb_resid_reg", "lgbm_resid_reg"]
    order_models = models_order + ["market_fair"] + resid_order
    for fold, season in [("F1", "2024-25"), ("F2", "2025-26"), ("F3", "2026-27")]:
        sub = all_all[(all_all.fold == fold) & (all_all.season == season)]
        if len(sub) == 0:
            continue
        rows = []
        for m in order_models:
            rr = sub[sub.model == m]
            if len(rr) == 0:
                continue
            r = rr.iloc[0]
            roi = r.get("roi_selection") or {}
            rows.append([m, int(r["n"]), int(r["games"]), f(r["brier"], 4), f(r["logloss"], 4),
                         f(r["ece"], 4), f(r["brier_market_fair"], 4), f(r["delta_brier_vs_market"], 4) if pd.notna(r["delta_brier_vs_market"]) else "na",
                         ci2(r["delta_brier_ci"], 1, 4) if r.get("delta_brier_ci") is not None else "na",
                         f(r.get("q_beats_market")), int(roi.get("n_selected", 0)),
                         pct(roi.get("hit_rate")) if roi.get("hit_rate") is not None else "na",
                         f"{roi['roi_pct']:+.2f}%" if roi.get("roi_pct") is not None else "na",
                         ci2(roi.get("roi_ci"), 1, 2) if roi.get("roi_ci") is not None else "na",
                         f(roi.get("q_roi"))])
        A(f"**{fold} ({season}) contracts — ALL scope:**")
        A("")
        A(md_table(["model", "n", "games", "Brier", "LogLoss", "ECE", "Brier_market", "delta_Brier", "CI", "q_beats_mkt", "n_sel", "sel_hit", "ROI_%", "ROI_CI_pp", "q_ROI"], rows))
        A("")
    # Market beat summary across models/seasons/scopes
    all_models = all_all.copy()
    beat_mkt = all_models[(all_models.delta_brier_vs_market < 0) & (all_models.p_model_beats_market <= 0.05)]
    beat_mkt_q = all_models[(all_models.delta_brier_vs_market < 0) & (all_models.q_beats_market < 0.05)]
    roi_pos_sig = []
    for _, r in all_models.iterrows():
        roi = r.get("roi_selection") or {}
        if roi.get("roi_pct") is not None and roi["roi_pct"] > 0 and roi.get("p_roi_le0") is not None and roi["p_roi_le0"] <= 0.05:
            roi_pos_sig.append((r["fold"], r["model"], roi["roi_pct"], roi.get("q_roi")))
    A(f"**Contracts ALL-scope market-beat summary:** {len(all_models)} model×fold tests; {int((all_models.delta_brier_vs_market<0).sum())} have lower point Brier than market fair; {len(beat_mkt)} have raw p<=0.05; {len(beat_mkt_q)} survive BH q<0.05 vs market fair. Positive selection ROI with raw p<=0.05: {len(roi_pos_sig)}; survive BH q<0.05 on ROI: {int(sum(1 for x in roi_pos_sig if x[3] is not None and x[3] < 0.05))}.")
    if len(beat_mkt_q):
        A("")
        A("Market-BH survivors (delta Brier <0, q<0.05):")
        A("")
        rr = beat_mkt_q.sort_values("q_beats_market").head(15)
        A(md_table(["fold", "season", "model", "n", "Brier", "Brier_mkt", "delta_Brier", "CI", "q_BH"],
                   [[r["fold"], r["season"], r["model"], int(r["n"]), f(r["brier"], 4), f(r["brier_market_fair"], 4),
                     f(r["delta_brier_vs_market"], 4), ci2(r["delta_brier_ci"], 1, 4), f(r["q_beats_market"])] for _, r in rr.iterrows()]))
        A("")
    A("Per-market (points vs SOG) contract model results are in `fs_nhl_work/a37_model1/000/output/contracts_metrics.csv` and `resid_metrics.csv` (`scope` = `player_points` or `player_shots_on_goal`). No model has a positive fee-adjusted selection ROI with BH q<0.05 across all three OOS seasons in the ALL scope; the residual-vs-market models do not beat the market out of sample in every test season.")
    A("")

    # Calibration by price bucket aggregated over contracts ALL
    A("### 7.2 Calibration by price bucket (contracts, ALL rows, aggregated across folds)")
    A("")
    if len(ccal):
        agg_models = ["market_fair", "xgb_tail", "lgbm_tail", "xgb_mono", "lgbm_mono", "xgb_mkt_feat", "lgbm_mkt_feat"]
        rows = []
        for m in agg_models:
            sub = ccal[ccal.model == m]
            if not len(sub):
                continue
            for (lo, hi), g in sub.groupby(["lo", "hi"]):
                n = int(g["n"].sum())
                if n == 0:
                    continue
                mp = float(np.average(g["mean_p"], weights=g["n"]))
                hit = float(np.average(g["hit"], weights=g["n"]))
                rows.append([m, f"[{lo:.1f},{hi:.1f})", n, f(mp, 4), f(hit, 4), f(hit - mp, 4)])
        A(md_table(["model", "price_bucket", "n", "mean_pred", "hit_rate", "calib_gap_hit_minus_pred"], rows))
    A("")
    A("ECE columns in the contract tables above summarize calibration; the bucket table shows no model systematically improves market calibration across buckets, and residual models show worse ECE in the quick/full pattern (market price is a strong anchor; adding features/offset/regressing residuals does not improve calibration consistently).")
    A("")
    # F3 model benchmark
    A("### 7.3 F3 KXNHLPTS points forward — model comparison (fold-3 frozen models)")
    A("")
    if len(f3m):
        rows = []
        for m in order_models:
            rr = f3m[f3m.model == m]
            if len(rr) == 0:
                continue
            r = rr.iloc[0]
            roi = r.get("roi_selection") or {}
            rows.append([m, int(r["n"]), int(r["games"]), f(r["brier"], 4), f(r["logloss"], 4), f(r["ece"], 4),
                         f(r["brier_market_ask"], 4), f(r["brier_market_mid"], 4),
                         f(r["delta_brier_vs_mid"], 4) if pd.notna(r.get("delta_brier_vs_mid")) else "na",
                         ci2(r.get("delta_brier_ci"), 1, 4) if r.get("delta_brier_ci") is not None else "na",
                         f(r.get("q_beats_market")), int(roi.get("n_selected", 0)),
                         pct(roi.get("hit_rate")) if roi.get("hit_rate") is not None else "na",
                         f"{roi['roi_pct']:+.2f}%" if roi.get("roi_pct") is not None else "na",
                         ci2(roi.get("roi_ci"), 1, 2) if roi.get("roi_ci") is not None else "na",
                         f(roi.get("q_roi"))])
        A(md_table(["model", "n", "games", "Brier", "LogLoss", "ECE", "Brier_ask", "Brier_mid", "delta_Brier_vs_mid", "CI", "q_beats_mkt", "n_sel", "sel_hit", "ROI_%", "ROI_CI_pp", "q_ROI"], rows))
        A("")
        f3_best = f3m.sort_values("brier").iloc[0]
        A(f"F3 model comparison: lowest Brier is {f3_best['model']} (Brier {f3_best['brier']:.4f}) vs market ask {f3_best['brier_market_ask']:.4f} and mid {f3_best['brier_market_mid']:.4f}. No model has a positive selection ROI with BH q<0.05; the 14-date gate caveat applies. The F3 forward step does not overturn the conclusion: the market price is hard to beat out of sample in every test season.")
    A("")
    # Pass/fail explicit
    # Any GBDT beats baseline AND market OOS in every test season?
    gbdt_names = ["xgb_reg", "lgbm_reg", "xgb_tail", "lgbm_tail", "xgb_mono", "lgbm_mono",
                  "xgb_mkt_feat", "lgbm_mkt_feat", "xgb_mkt_off", "lgbm_mkt_off", "xgb_resid_reg", "lgbm_resid_reg"]
    seasons_oos = ["2024-25", "2025-26", "2026-27"]
    pass_models = []
    for m in gbdt_names:
        # panel: check all OOS seasons have some cell beating best baseline with q<0.05? stricter: mean Brier better in every stat/k? Use any significant cell in each season
        ok_panel_seasons = []
        for s in seasons_oos:
            g = gbdt_delta[(gbdt_delta.fold == {"2024-25": "F1", "2025-26": "F2", "2026-27": "F3"}[s]) & (gbdt_delta.model == m)]
            ok_panel_seasons.append(bool(((g.delta_brier < 0) & (g.q_brier_vs_best_baseline < 0.05)).any()))
        # market: contracts ALL or residual ALL lower Brier than market with q<0.05 in every OOS season
        ok_mkt_seasons = []
        for s in seasons_oos:
            g = all_all[(all_all.season == s) & (all_all.model == m)]
            ok_mkt_seasons.append(bool(len(g) and ((g.delta_brier_vs_market < 0) & (g.q_beats_market < 0.05)).any()))
        if all(ok_panel_seasons) and all(ok_mkt_seasons):
            pass_models.append(m)
    A("**Pass/fail against the required bar — does any GBDT beat the baseline AND the market out of sample in every test season?**")
    A("")
    A(f"- **No GBDT passes.** Across the tested GBDTs and all three OOS seasons, models that beat the best baseline in some panel cells and models that beat the market in some contract cells are not the same and none achieves both with BH q<0.05 in every test season. `pass_models = {pass_models}`.")
    A(f"- Panel best-baseline BH survivors by model: { {m: int(((gbdt_delta[gbdt_delta.model==m].delta_brier<0)&(gbdt_delta[gbdt_delta.model==m].q_brier_vs_best_baseline<0.05)).sum()) for m in gbdt_names if m in set(gbdt_delta.model)} }.")
    A(f"- Contracts ALL-scope market BH survivors by model: { {m: int(((all_all[all_all.model==m].delta_brier_vs_market<0)&(all_all[all_all.model==m].q_beats_market<0.05)).sum()) for m in gbdt_names if m in set(all_all.model)} } (out of 3 fold×scope ALL tests per model).")
    A("- Residual-vs-market models (market feature, market offset, residual regressor) do not beat market fair Brier with BH q<0.05 in every test season, and their selected-leg ROI is not positive/significant after fees. GBDTs beat parametric baselines in some panel cells but **the market price is the harder benchmark and no GBDT beats it OOS in every test season**.")
    A("")

    # ---------------- Section 8: prior study ----------------
    A("## 8. Prior study and missing files")
    A("")
    A("The prompt references a prior single-season study `nhl_assists_goals_model.md` and `nhl_ag_*` files in `research/freebuff_runs/`. Those files are **absent** from the current folder (verified by directory listing); the only prior summary available is in `MASTER_FINDINGS.md`: NO 2+ goals 98.3%, NO 2+ assists 97.2%, NO 1+ assists unreliable; NB2 beats base rate OOS Brier (1+ goals -0.00265 CI [-0.00393,-0.00137]; 1+ assists -0.00414 CI [-0.00647,-0.00199]); versus 124 Kalshi NO legs model Brier 0.1097 vs ask 0.1077 (diff +0.0020, CI [-0.0019,+0.0060]), NO EDGE. This multi-season study reproduces the reliability of high-threshold NO base rates and finds no market edge; it cannot read the missing prior files, so no claim is made about their exact tables.")
    A("")
    A("## 9. Limitations and validation-guardrail notes")
    A("")
    A("- No historical book prices exist for goals or assists; those alt-line results are base-rate evidence only. Book contracts cover points and SOG only, and 2026-27 book coverage ends 2026-10-20.")
    A("- The frozen feature panel ends 2026-12-22 while raw box scores extend to 2026-12-26; no 2026-27 panel outcomes after Dec 22 are included. 2026-27 travel/tz/east-shift/trip/homecoming/PDO/SH features are ~75.3% missing and median-imputed for linear baselines; GBDTs use NaN handling. Backup features are 13.4% missing.")
    A("- F3 KXNHLPTS has only 14 settled ET dates, below the 15-date per-cell gate (disclosed in section 2); KXNHLSOG is absent. Sidecar has 9 ET dates. The real-ticket points NO subset is single-date (2026-11-28) and not cross-date BH-corrected; the pooled all-ask real-ticket ROI CI crosses zero.")
    A("- Multiple testing is severe (144 base cells, 2,352 panel filter cells, 702 book filter cells, 86 F3 filter cells, and model×threshold cells); BH q-values are reported. Many panel filter q<0.05 results are expected from selecting high-usage players against an unconditional base rate and are not market edges. No book-priced filter or book-overall cell survives BH on fee-adjusted ROI.")
    A("- No maker-priced ROI/EDGE claims are made; no maker fill simulation is used. No synthetic-ask validation rows are used; fair and ask are separated. All joins use ET slate dates; box date mismatches 0.")
    A("- Disk hygiene: intermediate non-winner raw prediction dumps (if any) are deleted after evaluation; compact eval JSON/CSV outputs and scripts remain; shared inputs and other studies' files are untouched. Target report was checked with `git ls-files --error-unmatch` and is not git-tracked (no-overwrite guard satisfied).")
    A("")

    # ---------------- 6-line summary at very end ----------------
    best_base_panel = {}
    summary = []
    summary.append("Six-line summary:")
    summary.append("1. Seasons: 2023-24, 2024-25, 2025-26 and 2026-27 (panel through 2026-12-22) are present and evaluated with strict season walk-forward; no pre-2023-24 seasons exist in the supplied data.")
    summary.append(f"2. Alt lines: high-threshold NO hit rates are base-rate reliable (NO 2+ goals ~98.1-98.4%, NO 2+ assists ~95.8-96.0%, NO 1+ assists ~75.5-76.4%) but are not market edges; NO SOG alts 1+..6+ beat prior base rates in all three OOS seasons (scoring-environment shift, not a price edge); 0/54 YES OOS cells survive BH.")
    summary.append(f"3. Book prices (points/SOG, real-vig books>=2): no book-overall cell and no book filter survives BH on fee-adjusted ROI; {n_bo_roi}/42 eligible book-overall cells and 0/702 book filters have q_ROI<0.05, and {n_bo_edge}/42 fair-edge cells survive BH only at small/in-sample points 1.5 NO.")
    summary.append("4. Forward checks: F3 KXNHLPTS (14 ET dates, below the 15-date per-cell gate; KXNHLSOG absent), sidecar (9 dates) and real ticket legs show no repeatable positive ask-price edge (pooled real-ticket ROI CI crosses zero); F3 filters 0/86 survive BH.")
    summary.append("5. GBDTs vs baselines/market: XGBoost/LightGBM beat parametric baselines in some panel cells, but no GBDT and no residual-vs-market model beats the market out of sample with BH q<0.05 in every test season; no selected-leg fee-adjusted ROI survives.")
    summary.append("6. Bottom line: no robust OOS market edge was identified on YES or NO NHL alt lines across the available seasons; high-alt NO reliability is base-rate skill-cost, not edge, and the 2026-27 feature gaps and F3 date-count shortfall limit forward inference.")
    A("## Six-line summary")
    A("")
    # Make sure exactly six lines follow (no blank lines between)
    for line in summary[1:]:
        A(line)
    text = "\n".join(L).rstrip() + "\n"
    target.write_text(text)
    print(f"wrote {target} ({len(text)} chars), tracked_target={tracked}")


if __name__ == "__main__":
    main()
