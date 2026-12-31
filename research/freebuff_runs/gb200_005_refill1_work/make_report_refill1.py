#!/usr/bin/env python3
"""Build GB200-005_refill1.md lane report from compact result JSON/CSVs."""
import json
import os

WORK = "/workspace/master-betting/research/freebuff_runs/gb200_005_refill1_work"
REPORT = "/workspace/master-betting/research/gb200_zero_miss/lane_reports/GB200-005_refill1.md"


def fmt_price(p):
    if not p or not p.get("n"):
        return "0"
    return "%d @ hit %.3f / ask %.3f" % (p["n"], p["hit"], p["ask"])


def main():
    ds = json.load(open(os.path.join(WORK, "discovery_summary_refill1.json")))
    hs = json.load(open(os.path.join(WORK, "holdout_summary_refill1.json")))
    rt = json.load(open(os.path.join(WORK, "redteam_summary_refill1.json")))
    rows = hs["rows"]
    # check no-overwrite (target versioned filename; stop if somehow exists)
    if os.path.exists(REPORT):
        raise SystemExit("target already exists; refusing to overwrite: " + REPORT)

    L = []
    A = L.append
    A("# GB200-005-refill1 — NBA E_live_state: lead-dynamics / sustained-lead variants + red-team of prior 97%+ claims")
    A("")
    A("**Lane:** 00_FBQ-GB200-005 (`E_live_state`, NBA only) · **Refill pass 1** · **Date:** 2026-12-30 PT · "
      "**Research only — no bets, no orders, no DB writes, no live changes, no git operations.**")
    A("")
    A("This is a new versioned report (`GB200-005_refill1.md`); the existing `GB200-005.md`, "
      "`GB200-005_opencode.md`, and other lane reports were not modified.")
    A("")
    A("## Summary")
    A("")
    A("- **Refill pass scope:** new variants not tested in prior `GB200-005.md` (2,887 variants) or "
      "`GB200-005_opencode.md` (264 variants): lead sustained duration, lead momentum/trend, distance from game-peak lead, "
      "leader side, and total-points context — all restricted to NBA Q4 live states. Plus a red-team of prior 97%+ BH claims "
      "and prior frozen near-lock rules, and an expanded live-price comparison.")
    A("- **Discovery universe:** **16,202** non-final non-tied NBA snapshots / **120 games** / **16 ET slate dates** "
      "(2026-12-10..2026-12-27), from `research/gb200_zero_miss/inputs/live_states_preholdout.jsonl`; "
      "event `401910133` dropped (no final). ET slate date converted from `start_utc` via America/New_York "
      "(0 mismatches vs supplied date field).")
    A("- **Holdout (updated, scored once for new frozen rules):** **2,042** non-final snapshots / **13 finalized games** / "
      "**2 ET dates** (2026-12-28: 4 games / 617 states; 2026-12-29: 9 games / 1,425 states) from "
      "`research/live_game/capture/2026-12-28.jsonl` and `2026-12-29.jsonl`. The 12/29 capture now includes the final for "
      "event `401910219` (LAL-HOU, final margin +18), so this is one game larger than the 12-game holdout in earlier reports.")
    A("- **New multiple-testing ledger:** **700 new rule parameterizations** (sustained 120, dynamics 360, offmax 140, "
      "context_side 40, context_total 40) × **2 one-sided hypotheses** (H97: leader-win ≤ 0.97; H80: leader-win ≤ 0.80) = "
      "**1,400 hypothesis tests**, with conservative cluster-aware p = max(snapshot binomial, exact game-entry binomial, "
      "date-level one-sided t on game-entry rates), BH q=0.10 globally per hypothesis and within family, plus Bonferroni. "
      "**H97: 0/700 pass BH** (best conservative p = **0.1018**; global Bonferroni 0); at ≤120 discovery games even a "
      "100%-hit rule cannot reach BH significance against 0.97 (e.g. 0.97^75 = 0.102). **H80: 697/700 pass global BH** "
      "(407/700 global Bonferroni) — high-hit Q4 rules strongly reject ≤0.80, as expected.")
    A("- **Pre-registered freeze (before any holdout scoring):** 554 near-lock parameterizations met the discovery criteria → "
      "**15 unique entry masks** frozen; 2 band80 parameterizations met the band criteria → **2 unique entry masks** frozen. "
      "Full criteria and verdict rules are below and in `frozen_refill1.json`.")
    A("- **Holdout verdicts (new frozen rules, scored once on 13 games / 2 dates):** "
      "**near97: 0 CONFIRMED, 15 NOT CONFIRMED, 0 INCONCLUSIVE**; **band80: 2 CONFIRMED, 0 NOT CONFIRMED, 0 INCONCLUSIVE.** "
      "Every frozen near-lock rule lost the same single holdout game, `401910213` (IND-LAC: LAC led by 15-17 in early Q4, "
      "11 at 4:04, 7 at 2:23, and lost by 2). Snapshot holdout hit was 0.913-0.989, but game-level hit was 7/13 to 13/13 "
      "(≤0.923 for the rules that fired on that game), below the frozen 0.97 game-level bar. No new sustained/trend/off-peak "
      "filter eliminated that collapse.")
    A("- **Red-team result 1 — prior v1 97%+ BH pass claim does not replicate:** earlier `GB200-005.md` claimed "
      "**227/715** state variants passed BH q=0.10 at p0=0.97. Re-testing the exact same 715 masks with the corrected "
      "conservative p gives **0/715 BH pass** (min p = 0.090; best BH q = 1.0; 0 Bonferroni). Cause: prior `cluster_p` used "
      "residual variance around p0 rather than null variance p0(1-p0), which is severely anticonservative when p0=0.97 "
      "(all-wins residual variance 0.0009 vs null variance 0.0291). The prior v2 band claim (530/715 BH pass at p0=0.80) "
      "falls to 405/715 corrected; many still pass, so the band direction is not overturned, but the count was inflated.")
    A("- **Red-team result 2 — prior frozen near-lock rules on the updated 13-game holdout:** v1 R3 "
      "(`Q4 sec<=300 & lead>=12`) and R5 (`Q4 sec<=180 & lead>=10`) are both **CONFIRMED** (R3 10/10 holdout games — the new "
      "13th game promoted it across the n≥10 bar; R5 11/11), all discovery folds 1.000, leave-one-game-out 1.000. Neither "
      "fires on IND-LAC. Prior OpenCode-v2 48 nearlock97 parameterizations: **12 CONFIRMED / 21 NOT CONFIRMED / 15 "
      "INCONCLUSIVE** on 13 games; on the prior 12-game subset it was 5 / 14 / 29 (14 verdict flips from adding the new final "
      "game: 7 INCONCLUSIVE→CONFIRMED, 7 INCONCLUSIVE→NOT CONFIRMED).")
    A("- **Live-price comparison (real Kalshi ML asks only; descriptive, no EDGE/ROI claim):** discovery panel "
      "**1,868** matched leader quotes / 80 games / **9 ET dates** (tight spreads: mean 0.010, max 0.030; outcome mismatch 0); "
      "holdout panel **340** matched leader quotes / 13 games / **2 ET dates** (2026-12-28: 98 quotes / 4 games; 2026-12-29: "
      "242 quotes / 9 games; mean spread 0.010, max 0.020; mismatch 0) — this adds the 12/29 price file that earlier reports "
      "lacked. Ask [0.80,0.95] band: discovery 568 quotes, hit 0.9225 vs ask 0.8689 (+5.36pp); holdout 120 quotes, hit "
      "0.9167 vs ask 0.8842 (+3.25pp). In 97%+ late-lead states live asks are already 0.98-1.00 (R3 discovery 61 quotes: "
      "hit 1.000 / ask 0.999; holdout 15 quotes: 1.000 / 1.000; R5 40: 1.000 / 0.999; holdout 11: 1.000 / 1.000), so no "
      "live-price gap is visible there. Price coverage remains **9 discovery dates (<15-date F3 gate)** and **0 price "
      "variants are BH-certified**; **no taker/maker ROI or EDGE=True claim is made**, no synthetic fair rows are used, and "
      "no maker-fill simulation is triggered.")
    A("- **Measured progress toward target:** 97%+ near-lock states remain confined to tight late-clock + large-lead rules "
      "(Q4 ≤180s & lead ≥8-10; Q4 ≤300s & lead ≥12), consistent with prior reports. New lead-dynamics filters add "
      "descriptive discrimination in the 80-95% band (2 pre-registered band rules held at 0.91-0.92 game hit on 2 dates) but "
      "do not turn broad Q4 lead states into 97%+ near-locks; one collapse game (`401910213`) still breaks every broader "
      "rule tested. No zero-miss rule beyond tight late large leads; no certified live-price edge.")
    A("")
    A("## Data, method and guardrails")
    A("")
    A("- **Unit of analysis:** game-entry (first in-game snapshot per game where the rule becomes true); "
      "snapshot rows are also reported to show repeated-snapshot inflation. Leader = side with positive `margin_home` at "
      "entry; `leader_won = sign(margin_home) == sign(final_margin_home)`.")
    A("- **Features (computed within each game, sorted by fetch time):** "
      "`held_M` = seconds the current leader has continuously held lead ≥ M at every snapshot (same leader, continuity gap "
      "≤180s); `trend_L` = current leader's lead change since the latest snapshot at least L seconds earlier (tolerance "
      "120s; invalid if unavailable); `off_max` = game-to-date max lead minus current lead; `total_points` = home+away "
      "score; `leader_home`; Q4 clock = `sec_remaining` in period 4.")
    A("- **New families:** sustained (`Q4 sec<=T & lead>=M & held_M>=W`; T∈{180,300,420,600,720}, M∈{6,8,10,12,15,18}, "
      "W∈{30,60,120,300}); dynamics (`Q4 sec<=T & lead>=M & trend_L >= +d / >=0 / <= -d`; T∈{180,300,420,600}, "
      "M∈{6,8,10,12,15}, L∈{60,120,300}, d∈{2,4}); offmax (`off_max <= d` or `>= d`; d∈{0,2,4,6}); context_side "
      "(leader home/away); context_total (total points ≤/> 197.0, the discovery Q4 median).")
    A("- **Folds:** F1 = slate dates ≤2026-12-15 (5 dates); F2 = 2026-12-16..2026-12-21 (5 dates); "
      "F3 = ≥2026-12-22 (6 dates), matching the prior lane fold convention. All statistics cluster by game at minimum; "
      "date-level t-test added conservatively.")
    A("- **Pre-registered freeze criteria (discovery only, before holdout):** "
      "near97: game-entry n≥15, dates≥5, snapshot hit≥0.97, game hit≥0.97, ≥2 folds with ≥3 games and fold game-hit≥0.95, "
      "min fold game-hit (≥3 games) ≥0.90; all BH-pass included then top 15 unique entry masks by discovery games. "
      "band80: snapshot n≥100, game-entry n≥20, dates≥5, snapshot hit and game hit in [0.80,0.95], snapshot Wilson95 lower "
      "≥0.80, game Wilson95 lower ≥0.75, ≥2 folds with ≥5 games and fold game-hit≥0.80, min fold game-hit ≥0.75, global "
      "BH q≤0.10 at p0=0.80; top 10 unique masks (2 qualified).")
    A("- **Pre-registered holdout verdict rules:** near97: CONFIRMED iff holdout games≥10 and snapshot hit≥0.97 and game "
      "hit≥0.97; NOT CONFIRMED iff (games≥10 and either <0.97) or (games≥3 and game hit<0.90); else INCONCLUSIVE. "
      "band80: CONFIRMED iff games≥10 and snapshot hit≥0.80 and game hit≥0.80; NOT CONFIRMED iff (games≥10 and either "
      "<0.80) or (games≥5 and either <0.75); else INCONCLUSIVE. New frozen rules were scored once; the holdout was not used "
      "for selection or tuning.")
    A("- **Guardrails:** only read-only derived extracts used (no SQLite DB opened); ET slate dates from `start_utc` "
      "(no raw UTC `[:10]` joins); real Kalshi paired YES/NO `ask` rows only (no synthetic `translated_main_fair` rows); "
      "no ROI/EDGE claim; no maker-priced claim; no bets/orders; no live/model/recorder edits; no git commit/push; "
      "all new scripts/outputs under `research/freebuff_runs/gb200_005_refill1_work/`; local compute is lightweight "
      "(discovery script max RSS 101 MB, red-team 96 MB; no heavy compute offload needed).")
    A("")
    A("## Candidate filters (new frozen rules, scored once on holdout)")
    A("")
    A("`n / hit` shows snapshot n and hit, with `g n / game-hit` in parentheses (game-entry unit). "
      "`price` is real matched Kalshi leader ML quotes: `quotes n @ hit / mean ask`. Folds are discovery game-entry hit by "
      "fold F1/F2/F3.")
    A("")
    A("| Sport | Rule | Discovery n / hit / price | Fold stability (F1/F2/F3 game-hit) | Holdout n / hit / price | Verdict |")
    A("|---|---|---|---|---|---|")
    for r in rows:
        disc = "%d / %.4f (g %d / %.4f) / %s" % (
            r["disc_n"], r["disc_hit"], r["disc_games"], r["disc_game_hit"],
            "%d @ hit %.3f / ask %.3f" % (r["disc_price_n"], r["disc_price_hit"], r["disc_price_ask"]))
        folds = "%.3f / %.3f / %.3f" % (r["F1_game_hit"], r["F2_game_hit"], r["F3_game_hit"])
        hold = "%d / %.4f (g %d / %.4f) / %d @ hit %.3f / ask %.3f" % (
            r["hold_n"], r["hold_hit"], r["hold_games"], r["hold_game_hit"],
            r["hold_price_n"], r["hold_price_hit"], r["hold_price_ask"])
        A("| NBA | `%s` (%s %s) | %s | %s | %s | **%s** |" % (
            r["rule"], r["tier"], r["variant_id"], disc, folds, hold, r["verdict"]))
    A("")
    A("Prior key near-lock rules re-scored for red-team (same updated 13-game holdout; prior lane verdict rule: "
      "CONFIRMED iff holdout games≥10 and game hit≥0.97, NOT CONFIRMED iff games≥10 below, else INCONCLUSIVE):")
    A("")
    A("| Sport | Rule | Discovery n / hit / price | Fold stability | Holdout n / hit / price | Verdict (13-game) |")
    A("|---|---|---|---|---|---|")
    for pr in rt["prior_key_rules"]:
        dp = pr["disc_price"]; hp = pr["hold_price"]
        h13 = pr["hold13"]; h12 = pr["hold12"]
        disc = "%d / %.4f (g %d / %.4f) / %d @ hit %.3f / ask %.3f" % (
            pr["disc_n"], pr["disc_hit"], pr["disc_games"], pr["disc_game_hit"],
            dp["pn"], dp["phit"], dp["pask"])
        folds = "%.3f / %.3f / %.3f" % (
            pr["folds_game_hits"]["F1"], pr["folds_game_hits"]["F2"], pr["folds_game_hits"]["F3"])
        hold = "%d / %.4f (g %d / %.4f) / %d @ hit %.3f / ask %.3f" % (
            h13["n"], h13["hit"], h13["games"], h13["game_hit"],
            hp["pn"], hp["phit"], hp["pask"])
        A("| NBA | `%s` (%s) | %s | %s | %s | **%s** (12-game subset: %s, g %d/%.4f) |" % (
            pr["rule"], pr["name"], disc, folds, hold, h13["verdict"],
            h12["verdict"], h12["games"], h12["game_hit"]))
    A("")
    A("Post-hoc threshold diagnostic (descriptive only, NOT used for selection; shows why tight late-large-lead rules "
      "survive while broader rules fail):")
    A("")
    A("| Sport | Rule | Discovery game n / hit | Holdout game n / hit | Holdout losses |")
    A("|---|---|---|---|---|")
    for ph in rt["posthoc_threshold_diagnostic"]:
        A("| NBA | `%s` | %d / %.4f | %d / %.4f | %s |" % (
            ph["rule"], ph["disc_games"], ph["disc_game_hit"], ph["hold_games"], ph["hold_game_hit"],
            ", ".join(x[0] for x in (ph["hold_losses"] or [])) or "none"))
    A("")
    A("## Red-team detail")
    A("")
    A("- **Prior v1 715-grid BH re-test:** exact same 715 masks reproduced (max `disc_n` difference vs prior ledger = 0). "
      "Prior claimed 227 BH passes at p0=0.97; corrected conservative p gives **0/715 BH pass** (min p 0.090, best q 1.0; "
      "0 Bonferroni). Prior v2 claimed 530/715 BH passes at p0=0.80; corrected gives **405/715 BH pass** (176 family "
      "Bonferroni).")
    A("- **Why the prior v1 claim failed:** the earlier `cluster_p` treated the variance of `(y - p0)` as the null variance. "
      "At p0=0.97, all-wins outcomes give (1−0.97)^2 = 0.0009 instead of the correct p0(1−p0) = 0.0291, shrinking the "
      "standard error by ~5.7× and making a 100%-hit rule look significant. The prior v1 R3/R5 rules themselves still hold "
      "on the updated holdout (10/10 and 11/11) but the family-level BH claim does not.")
    A("- **IND-LAC counterexample trajectory (`401910213`):** Q4 states show LAC (away) leading by 15 at 9:58, 17 at 9:44, "
      "12-16 through 6:42, 11 at 4:04, 7 at 2:23, 4 at 1:31, 1 at 0:16, then IND won by 2. Held-lead duration at those states "
      "was >3,000s for the lead≥10 thresholds; trend over 120s was already negative (-4 at 4:04) but earlier was positive. "
      "This is why sustained-lead and generic momentum filters do not exclude the collapse, while R3/R5 (which require a "
      "larger margin or shorter clock) never fire on it.")
    A("- **New frozen near-lock rules holdout losses:** every one of the 15 near97 frozen rules has loss list "
      "`[401910213 IND-LAC]`; 7 rules matched only 7-12 games on holdout and 8 matched all 13, but all had game-level hit "
      "≤0.923. Snapshot hit can exceed 0.97 (e.g. RS001 0.989, RS002 0.989) because the same winning games contribute many "
      "repeated snapshots — game-level scoring is the honest per-leg measure.")
    A("- **Prior OpenCode-v2 near-lock rules:** 48 frozen parameterizations scored on updated 13-game holdout: "
      "12 CONFIRMED / 21 NOT CONFIRMED / 15 INCONCLUSIVE; on 12-game subset (excluding `401910219`): 5 / 14 / 29; 14 flips "
      "(7 INCONCLUSIVE→CONFIRMED, 7 INCONCLUSIVE→NOT CONFIRMED). The new final game was LAL-HOU, margin +18, and added one "
      "game-entry for several rules.")
    A("")
    A("## Live price comparison (real Kalshi asks; descriptive only)")
    A("")
    A("| Panel | Quotes n | Games | ET dates | Hit | Mean ask | Hit − ask | Mean spread | Max spread |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for label, p in [("Discovery all leader quotes", rt["price_comparison"]["discovery_panel"]),
                     ("Holdout all leader quotes", rt["price_comparison"]["holdout_panel"]),
                     ("Discovery ask 0.80-0.95", rt["price_comparison"]["discovery_band80_95"]),
                     ("Holdout ask 0.80-0.95", rt["price_comparison"]["holdout_band80_95"])]:
        A("| %s | %d | %d | %d | %.4f | %.4f | %+.4f | %.4f | %.4f |" % (
            label, p["n"], p["games"], p["dates"], p["hit"], p["ask"], p["diff"],
            p["spread_mean"], p["spread_max"]))
    A("")
    A("- **Holdout price coverage is now 2 dates / 13 games / 340 quotes** (12/28 98 quotes/4 games; 12/29 242 quotes/9 games) "
      "— earlier reports had only 12/28 (98 quotes/4 games). Still far below the 15-date F3 quote-coverage gate.")
    A("- **Rule-level near-lock prices:** R3 discovery 61 quotes hit 1.000 / ask 0.999, holdout 15 quotes hit 1.000 / ask "
      "1.000; R5 discovery 40 quotes hit 1.000 / ask 0.999, holdout 11 quotes hit 1.000 / ask 1.000. The market is already "
      "at 0.98-1.00 in these states; no live-price mispricing is visible.")
    A("- **Band / wrong-side descriptive buckets (quotes n≥10 shown):** discovery Q4 181-420s lead 1-4: 32 quotes hit "
      "0.594 / ask 0.682 (−8.9pp, 9 dates); holdout Q4 181-420s lead 12+: 15 quotes hit 0.867 / ask 0.995 (−12.8pp, 2 dates); "
      "holdout Q4 >420s lead 12+: 16 quotes hit 0.750 / ask 0.968 (−21.8pp, 2 dates) — the latter two are dominated by the "
      "IND-LAC collapse and have only 2 dates, so descriptive only. Discovery Q4 >420s lead 8-11: 23 quotes hit 1.000 / "
      "ask 0.871 (+12.9pp, 7 dates), also descriptive only.")
    A("- **No EDGE/ROI claim:** all prices are real Kalshi asks paired YES/NO; no synthetic zero-vig fair rows; no maker-fill "
      "ROI claim; price coverage is below the 15-date gate and 0 price variants are BH-certified in this lane. Comparisons "
      "are pre-fee and not a profitability claim.")
    A("")
    A("## Multiple-testing ledger and variant count")
    A("")
    A("- **This refill study:** **700 new rule parameterizations** × 2 hypotheses = **1,400 hypothesis tests** "
      "(H97 and H80), all logged in `ledger_discovery_refill1.csv` with conservative p-values, global/family BH q and "
      "Bonferroni flags. Frozen candidates: 15 near97 + 2 band80 (unique entry masks); holdout scored once "
      "(`holdout_results_refill1.csv`).")
    A("- **Red-team re-tests (not new hypotheses):** 715 prior v1 state-grid masks re-scored at p0=0.97 and 0.80 "
      "(`redteam_prior_v1_715.csv`); 2 prior key rules R3/R5; 48 prior OpenCode-v2 nearlock97 parameterizations "
      "(`redteam_opencode_nearlock.csv`); post-hoc threshold diagnostic (descriptive, not counted as selection variants).")
    A("- **Lane cumulative:** prior reports `GB200-005.md` (v1 2,151 + v2 736 = 2,887) + `GB200-005_opencode.md` (264) = "
      "3,151 logged variant tests; plus this refill's 1,400 hypothesis tests = **4,551 logged variant/hypothesis tests** "
      "(this refill adds 700 distinct parameterizations).")
    A("- **Files:** `research/freebuff_runs/gb200_005_refill1_work/` contains scripts (`prep_lib.py`, "
      "`discovery_refill1.py`, `holdout_score_refill1.py`, `redteam_refill1.py`, `make_report_refill1.py`), compact JSON "
      "summaries, frozen rules JSON, and compact CSV ledgers/results. No raw prediction dumps were created or retained; "
      "no shared input parquets were modified.")
    A("")
    with open(REPORT, "w") as f:
        f.write("\n".join(L))
    print("wrote", REPORT, "lines", len(L))


if __name__ == "__main__":
    main()
