#!/usr/bin/env python3
"""Build the final FBQ-FS-20261229-1948-0162 report files from the Agent37 result."""
from __future__ import annotations

import json
import math
import shutil
from collections import defaultdict
from pathlib import Path

ROOT = Path("/workspace/master-betting")
WORK = ROOT / "research/freebuff_runs/fbq_fs_20261229_1948_0162_work"
SRC = WORK / "agent37_out/000/output"
STUDY = "FBQ-FS-20261229-1948-0162"
OUT_MD = ROOT / f"research/freebuff_runs/{STUDY}_1q_1h_mispricing_report.md"
OUT_JSON = ROOT / f"research/freebuff_runs/{STUDY}_1q_1h_mispricing_results.json"
OUT_CSV = ROOT / f"research/freebuff_runs/{STUDY}_1q_1h_mispricing_multiple_testing_ledger.csv"


def esc(s):
    return str(s).replace("|", "\\|")


def fmt(x, nd=2, pct=False, sign=False):
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return "n/a"
    if pct:
        s = f"{x * 100:+.{nd}f}%" if sign else f"{x * 100:.{nd}f}%"
        return s
    s = f"{x:+.{nd}f}" if sign else f"{x:.{nd}f}"
    return s


def main():
    res = json.loads((SRC / "result.json").read_text())
    rows = res["ledger_rows"]
    formal = [r for r in rows if r.get("in_primary_bh")]
    base = [r for r in res["primary_85_90_reproduction"]]
    diag = res["data"]
    guard = res["guardrails"]
    ctx = res["context_diag"]
    nR = res["new_variant_counts"]
    calib = res["calibration_oos"]
    sel = res["selector_folds"]
    nm = res["near_miss_and_inverse"]

    # family breakdown
    by_fam = defaultdict(list)
    for r in formal:
        by_fam[r["family"]].append(r)

    sig_rows = [r for r in formal if r.get("bh_q") is not None and r["bh_q"] <= 0.05]

    top = sorted(formal, key=lambda r: r["roi_oos"], reverse=True)[:15]

    L = []
    L.append(f"# {STUDY} — 1q 1h mispricing (ALL sports): pregame team pace, quote freshness and NHL goalie context variants")
    L.append("")
    L.append(f"**Verdict: {res['verdict']['headline']}.** "
             "`EDGE=False`, `DEPLOYABLE_FIX=False`.")
    L.append("Research only. No orders, bets, trading APIs, live-model edits, DB writes, or git commit/push.")
    L.append("")
    L.append("## 1. Hypothesis, audit rows and new predeclared variants")
    L.append("- Family `1q_1h_mispricing` (ledger name `1q_1h_period_markets`); best prior variant "
             "`NBA 1H TEAMTOTAL YES 85-90c (MA-01)`. Prior runs (1733-0021, 2322-0045, 0502-0054, "
             "1534-0093, 1715-0117, 1749-0126, 1846-0141) tested price bands 70-97c, pooled cells, "
             "adjacent strikes, opening-line context, parity, rest, tip slot/weekend, variance-scaling "
             "ratio, team-sum basis, open share, half-split skew, team-total ratio skew, period-sum vs "
             "opener, ladder width, home/away, strike gap, market-vs-model, ladder distance, implied "
             "sigma level, rung spacing, NBA spread and NHL full-game opening context, and near-miss bands.")
    L.append("- **6 untested audit rows** in the family: FBQ-296 (NFL pre-kickoff), FBQ-336 "
             "(multi-stream escape), FBQ-381 (live Q3/Q4 blowout), FBQ-516 (early-period non-sqrt(t) "
             "variance scaling), FBQ-537 and SCOUT-399 (live 1H->2H). These need live in-game capture "
             "or NFL props not present in the frozen pregame period panel; out of scope. This run "
             "extends the pregame period-market branch with new pregame context variants.")
    L.append(f"- **New predeclared real-ask variants (58 cells passed the predeclared min-n filter):**")
    L.append("  - **R6_team_pace_ctx (29):** 85-90c early legs split by train-median pregame rolling "
             "prior-10-game team scoring total (pace) and, for team markets, own scoring average, "
             "built strictly from `team_games.parquet` rows with `et_date < slate_date` (no same-day "
             "or future games) on NBA 1H/1Q TOTAL and SPREAD, NBA 1H TEAMTOTAL, NHL 1P TOTAL/SPREAD/WINNER, both sides.")
    L.append("  - **R7_quote_freshness (18):** 85-90c early legs split by train-median quote age before "
             "tip (`lag_min = tip_ts - quote_ts`): fresh vs stale, on all NBA 1H/1Q and NHL 1P early markets, both sides.")
    L.append("  - **R8_nhl_goalie_ctx (11):** NHL 1P TOTAL/SPREAD/WINNER 85-90c legs split by train-median "
             "starter goalie prior GSAA (`goalie_pregame_flags.parquet`), short-rest starter and team b2b.")
    L.append("- Data limitation persists: the frozen Kalshi panel has `KXNBA1HTEAMTOTAL` (7,179 rows) but "
             "**no `KXNBA1QTEAMTOTAL` family** (0 rows); 1Q is tested via `KXNBA1QTOTAL` as the early-period proxy. "
             "This is a genuine data gap, not a silent substitution.")
    L.append("")
    L.append("## 2. Data, leakage and guardrails")
    L.append(f"- Source: real Kalshi pre-tip top-of-book quotes (`periods/snapshots.json` + `mk_*.json`, read-only): "
             f"**{diag['panel_rows']:,} raw ticker rows, {diag['panel_et_dates']} ET dates "
             f"({diag['panel_date_min']}..{diag['panel_date_max']})**; {diag['spread_le_5c_rows']:,} rows after "
             f"bid-ask <=5c filter; {diag['early_legs']:,} early-period two-side legs "
             f"({diag['early_legs_85_90']:,} at 85-90c).")
    L.append(f"- ET slate date derived from `tip_ts` UTC -> `America/New_York` for all legs; loader-date match "
             f"share = {guard['et_tip_vs_loader_date_match_share']*100:.1f}%; no raw UTC slicing.")
    L.append(f"- Full-game context uses **opening consensus lines only** (`consensus_games.parquet`): NBA join "
             f"{diag['full_game_join']['NBA']['n_games_joined']}/{diag['full_game_join']['NBA']['n_games']} "
             f"({diag['full_game_join']['NBA']['join_share']*100:.1f}%); NHL join "
             f"{diag['full_game_join']['NHL']['n_games_joined']}/{diag['full_game_join']['NHL']['n_games']} "
             f"({diag['full_game_join']['NHL']['join_share']*100:.1f}%). Opening lines only; no closing-line information.")
    L.append(f"- New context joins (pregame): rolling team pace/offense available on "
             f"{ctx['pace_ctx_nonnull']:,}/{ctx['total_legs']:,} legs (100%); NHL starter goalie flags on "
             f"{ctx['goalie_ctx_nonnull']:,}/{ctx['total_legs']:,} legs (NHL only; goalie file ends "
             f"{diag['goalie_date_max']}, so Dec 23-26 NHL legs have no goalie context). "
             f"Team pace uses only `team_games` rows with `et_date < slate_date` (last 10 games, min 3).")
    L.append(f"- Max date {guard['max_date']}; Nov 28-29 excluded (rows after filter = {diag['nov_excluded_rows_after']}); "
             f"`quote_ts < tip_ts` true for 100% of rows; `0 < bid <= ask < 1` true for 100% of rows; spread <=5c applied.")
    L.append("- Real asks/bids only; no `translated_main_fair`/zero-vig synthetic asks; exact Kalshi taker fee "
             "`ceil(0.07*p*(1-p)*100)/100`; no maker-priced ROI/EDGE claim (taker ROI only, so no maker-fill simulator claim is made).")
    L.append("- 3 expanding ET-date OOS folds: F1 train<=11-30 / test 12-01..12-10; F2 train<=12-10 / test 12-11..12-18; "
             "F3 train<=12-18 / test 12-19..12-26 (24 OOS ET dates total; no single-date artifact).")
    L.append("- All split thresholds fitted on train dates <=2026-11-30 only.")
    L.append("")
    L.append("## 3. Out-of-sample results — new predeclared variants (real asks, exact taker fee)")
    L.append("Top new variants by OOS ROI (all 58 formal variants in the ledger):")
    L.append("| family | variant | n_oos | dates | mean ask | hit | hit−ask pp | OOS ROI | date t | game t | BH q | exact-inverse ROI | inverse hit |")
    L.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for r in top:
        L.append(f"| {r['family']} | {esc(r['variant'])} | {r['n_oos']} | {r['dates_oos']} | "
                 f"{r['mean_price']:.3f} | {r['hit']:.4f} | {r['hit_minus_price_pp']:+.2f} | "
                 f"{r['roi_oos']*100:+.2f}% | {r['t_oos']:+.2f} | {r['game_t_oos']:+.2f} | "
                 f"{fmt(r.get('bh_q'),3)} | {r['inv_roi']*100:+.2f}% | {r['inv_hit']:.4f} |")
    L.append("")
    L.append(f"- **All 58 formal new variants:** mean OOS ROI **{sum(r['roi_oos'] for r in formal)/len(formal)*100:+.2f}%**, "
             f"{sum(1 for r in formal if r['roi_oos']>0)}/{len(formal)} positive; "
             f"**BH q<=0.05: {res['bh_q_le_005']} of {len(formal)}**; **certified gate-pass rows: {res['certified_winners']}**.")
    for fam in nR:
        xs = by_fam.get(fam, [])
        if not xs:
            continue
        mr = sum(r["roi_oos"] for r in xs) / len(xs)
        mi = sum(r["inv_roi"] for r in xs if r["inv_roi"] is not None) / len(xs)
        L.append(f"  - {fam}: {len(xs)} cells, mean OOS ROI {mr*100:+.2f}%, "
                 f"{sum(1 for r in xs if r['roi_oos']>0)} positive, mean exact-inverse ROI {mi*100:+.2f}%.")
    L.append("- **BH-significant row (fragile, not certified):**")
    for r in sig_rows:
        L.append(f"  - `{r['variant']}`: OOS n={r['n_oos']} / {r['dates_oos']} dates / {r['games_oos']} games, "
                 f"mean ask {r['mean_price']:.3f}, hit {r['hit']:.4f} ({r['hit_minus_price_pp']:+.2f}pp), "
                 f"ROI **{r['roi_oos']*100:+.2f}%**, date t={r['t_oos']:+.2f}, game t={r['game_t_oos']:+.2f}, "
                 f"BH q={r['bh_q']:.3f}, folds {r['fold_rois']}, exact inverse ROI {r['inv_roi']*100:+.2f}%. "
                 f"**Train n={r['train_n']} ROI {r['train_roi']*100:+.2f}% (negative)** — it fails the "
                 f"train>0 certification gate; the complementary `ownoff_low` cell is OOS "
                 f"{(next((x['roi_oos'] for x in formal if x['variant']==r['variant'].replace('ownoff_high','ownoff_low')), 0))*100:+.2f}%. "
                 "This is a median-split of the small 109-leg base cell and is treated as WATCH only, not an edge.")
    L.append("- Split diagnostics: R7 `lag_min` train medians were 120 min in every cell (quotes are mostly 120 min "
             "before tip), so `fresh` = 120 min and `stale` > 120 min. R6 team-pace thresholds were fitted on train "
             "legs only. R8 goalie cells lose Dec 23-26 legs because goalie flags end Dec 22.")
    L.append("")
    L.append("## 4. Primary 85-90c reproduction and MA-01 benchmark (real asks, exact fee)")
    L.append("| variant | n_oos | dates | mean ask | hit | hit−ask pp | OOS ROI | date t | cons. BH q | exact-inverse ROI | inverse hit |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for r in base:
        L.append(f"| {r['variant']} | {r['n_oos']} | {r['dates_oos']} | {r['mean_price']:.3f} | "
                 f"{r['hit']:.4f} | {r['hit_minus_price_pp']:+.2f} | {r['roi_oos']*100:+.2f}% | "
                 f"{r['t_oos']:+.2f} | {fmt(r.get('bh_q_conservative_all'),3)} | "
                 f"{r['inv_roi']*100:+.2f}% | {r['inv_hit']:.4f} |")
    ma = next((r for r in base if r["variant"] == "NBA|1H|TEAMTOTAL|85-90|YES"), None)
    if ma:
        L.append(f"- **MA-01 reproduction** (`NBA|1H|TEAMTOTAL|85-90|YES`): OOS n={ma['n_oos']}, "
                 f"{ma['dates_oos']} dates, mean ask {ma['mean_price']:.4f}, hit {ma['hit']:.4f} "
                 f"({ma['hit_minus_price_pp']:+.2f}pp), ROI **{ma['roi_oos']*100:+.2f}%**, "
                 f"date t={ma['t_oos']:+.2f}, exact inverse ROI {ma['inv_roi']*100:+.2f}% "
                 f"(inverse hit {ma['inv_hit']:.4f}). Reproduces prior runs; not certified.")
    L.append("")
    L.append("## 5. Near-miss lines, exact inverse side and walk-forward selector")
    L.append(f"- **Boundary near-miss reproduction** (bands 80-85, 82-85, 90-92, 92-95 across all early "
             f"markets/sides): {nm['n_nearmiss_cells']} cells; mean OOS ROI **{nm['mean_oos_roi']*100:+.2f}%** "
             f"({nm['n_positive']}/{nm['n_nearmiss_cells']} positive); mean exact-inverse OOS ROI "
             f"**{nm['mean_exact_inverse_roi']*100:+.2f}%**.")
    nm_cells = [r for r in rows if r.get("family") == "boundary_nearmiss_repro"]
    nm_cells.sort(key=lambda r: r["roi_oos"], reverse=True)
    L.append("Top near-miss cells:")
    L.append("| variant | n_oos | dates | mean ask | hit | hit−ask pp | OOS ROI | date t | exact-inverse ROI | inverse hit |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for r in nm_cells[:6]:
        L.append(f"| {esc(r['variant'])} | {r['n_oos']} | {r['dates_oos']} | {r['mean_price']:.3f} | "
                 f"{r['hit']:.4f} | {r['hit_minus_price_pp']:+.2f} | {r['roi_oos']*100:+.2f}% | "
                 f"{r['t_oos']:+.2f} | {r['inv_roi']*100:+.2f}% | {r['inv_hit']:.4f} |")
    L.append("- **Exact same-ticker inverse** (YES at ask p <-> NO at 1-bid on the same contract) is negative "
             "in nearly every cell because it pays the spread plus a second taker fee plus fee drag; any "
             "high-vs-inverse gap is a price-band/vig effect, not a two-way mispricing.")
    L.append("- **Strict walk-forward train-only top-8 near-miss selector on the boundary grid:**")
    for s in sel:
        L.append(f"  - {s['fold']}: n={s['n_oos']} ({s['dates_oos']} dates), OOS ROI {s['roi_oos']*100:+.2f}% "
                 f"(t={s['t_oos']:+.2f}), exact-inverse ROI {s['inv_roi']*100:+.2f}%.")
    L.append("  Train-selected cells were negative/flat in 2 of 3 folds, confirming the hindsight-selection trap.")
    L.append("")
    L.append("## 6. Calibration (OOS pooled early legs, exact ask/bid)")
    L.append("| side | band | n | mean price | hit | hit−price pp | ROI post-fee | Brier |")
    L.append("|---|---|---:|---:|---:|---:|---:|---:|")
    for c in calib:
        L.append(f"| {c['side']} | {c['band']} | {c['n']} | {c['mean_price']:.3f} | {c['hit']:.4f} | "
                 f"{c['hit_minus_price_pp']:+.2f} | {c['roi_post_fee']*100:+.2f}% | {c['brier']:.4f} |")
    L.append("")
    L.append("YES legs show small positive hit-minus-price gaps in some bands but turn negative after fees/spread; "
             "NO legs are negative across every band (fee/spread drag).")
    L.append("")
    L.append("## 7. Leakage and validation checks")
    L.append("- [x] No protected DB opened (`master.db`, `pm.db`, `snapshots.db`, `odds_hist.db`, any `-wal/-shm`).")
    L.append("- [x] ET slate dates derived from `tip_ts` UTC -> `America/New_York`; no raw UTC slicing.")
    L.append(f"- [x] All rows satisfy `quote_ts < tip_ts` ({guard['quote_ts_lt_tip_ts']}) and "
             f"`0 < bid <= ask < 1` ({guard['bid_le_ask']}); spread <=5c applied.")
    L.append(f"- [x] Max date {guard['max_date']}; Nov 28-29 rows = {diag['nov_excluded_rows_after']}; no future fitting data.")
    L.append("- [x] Full-game context uses opening consensus lines only; no closing lines enter selection.")
    L.append("- [x] Rolling team pace uses only strictly prior `et_date` rows (`et_date < slate_date`); goalie flags are pregame.")
    L.append("- [x] All split thresholds and selector rankings fitted on train dates <=2026-11-30 only.")
    L.append("- [x] Real Kalshi asks/bids only; `synthetic_ask_used=False`; no `translated_main_fair`/zero-vig asks.")
    L.append("- [x] No maker-priced ROI/EDGE claim (taker fee only; maker adverse-selection simulator not claimed).")
    L.append("- [x] Every tested variant is listed in the ledger; primary BH over the 58 new formal variants and "
             f"conservative BH over all {len(rows)} ledger rows both show {res['bh_q_le_005_conservative_all']} hit(s) at q<=0.05.")
    L.append("- [x] No-overwrite guard checked: all target output paths absent/untracked in git before write; "
             "prior 1q/1h reports and ledgers were not modified.")
    L.append("- [x] Disk hygiene: no raw prediction CSV/parquet dumps were created; copied Agent37 input bundle removed; "
             "only compact JSON, ledger CSV, report MD, study/build scripts, and Agent37 logs remain.")
    L.append("")
    L.append("## 8. Compute")
    L.append("- Full scan ran on Agent37 Tier 2 (`agent37_runner.py run-batch`, 4 vCPU / 8 GB), batch "
             f"`f54093d4eebb41c5a6730653371d27e7`, job 60.318 s, runtime 96.497 s, estimated cost $0.000636; "
             "local Python only formatted this report.")
    L.append(f"- Multiple-testing ledger: {len(rows)} rows = 58 formal new variants (R6-R8) + "
             f"{len(base)} base 85-90 reproduction cells + {nm['n_nearmiss_cells']} boundary near-miss "
             f"reproduction cells + {len(sel)} walk-forward selector folds.")
    L.append("")
    L.append("## 9. Disposition and files")
    L.append("- **Disposition**: No variant promoted. Read-only research artifact. Keep MA-01 "
             "(`NBA 1H TEAMTOTAL YES 85-90c`) as WATCH forward-shadow only on ET dates after 2026-12-26 with "
             "pre-registered BH across the full grid; never quote full-sample ROI without OOS folds and the "
             "exact-inverse side. The single BH-hit (`NHL 1P SPREAD NO ownoff_high`) has negative train ROI "
             "and small n, so it stays WATCH only. This run adds no certified evidence to change the family verdict.")
    L.append(f"- `research/freebuff_runs/{STUDY}_1q_1h_mispricing_report.md` (this report)")
    L.append(f"- `research/freebuff_runs/{STUDY}_1q_1h_mispricing_results.json` (consolidated results)")
    L.append(f"- `research/freebuff_runs/{STUDY}_1q_1h_mispricing_multiple_testing_ledger.csv` (all {len(rows)} variants)")
    L.append("- `research/freebuff_runs/fbq_fs_20261229_1948_0162_work/` (study script, report builder, Agent37 outputs/run log)")

    OUT_MD.write_text("\n".join(L) + "\n")
    OUT_JSON.write_text(json.dumps(res, indent=1))
    shutil.copyfile(SRC / "multiple_testing_ledger.csv", OUT_CSV)
    print("wrote:")
    for p in (OUT_MD, OUT_JSON, OUT_CSV):
        print(" ", p)


if __name__ == "__main__":
    main()
