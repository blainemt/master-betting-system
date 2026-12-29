#!/usr/bin/env python3
"""Write final merged JSON and markdown report for XRES-LIVE-2136952075145838812."""
import datetime, json, math, os

ROOT = "/workspace/master-betting"
HERE = os.path.join(ROOT, "research/freebuff_runs")
WORK = os.path.join(HERE, "xres_live_2136952075145838812_work")
OUT_JSON = os.path.join(HERE, "xres_live_2136952075145838812_cross_venue_leadlag.json")
OUT_MD = os.path.join(HERE, "xres_live_2136952075145838812_cross_venue_leadlag.md")


def compact(obj):
    if isinstance(obj, dict):
        return {str(k): compact(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [compact(x) for x in obj]
    if isinstance(obj, (float,)):
        if math.isnan(obj) or math.isinf(obj):
            return None
        return round(float(obj), 6)
    if isinstance(obj, bool):
        return obj
    return obj


def pct(x, nd=1):
    if x is None:
        return "n/a"
    return f"{100*float(x):.{nd}f}%"


def num(x, nd=4):
    if x is None:
        return "n/a"
    return f"{float(x):.{nd}f}"


def ci(d, scale=1.0, nd=1, is_pct=False):
    if not d or d.get("ci") in (None, [None, None]):
        return "n/a"
    lo, hi = d["ci"]
    if is_pct:
        return f"[{100*lo*scale:.{nd}f}%, {100*hi*scale:.{nd}f}%]"
    return f"[{scale*lo:.{nd}f}, {scale*hi:.{nd}f}]"


def main():
    p1 = json.load(open(os.path.join(WORK, "metrics_part1.json")))
    p2 = json.load(open(os.path.join(WORK, "metrics_part2.json")))
    bs = json.load(open(os.path.join(WORK, "build_summary.json")))

    sv = p1["sharp_vs_kalshi"]
    pm = p1["kalshi_vs_polymarket"]
    fe = p1["fillable_edge"]
    gs = p1["game_state"]
    snaps = p2["sharp_snapshot_ci"]
    smv = p2["sharp_move_ci"]
    st = p2["spreads_totals"]
    lt = p2["stale_flag_leg_test"]
    co = p2["cash_out_test"]
    pmci = p2["polymarket_ci"]

    verdict = {
        "study": "XRES-LIVE-2136952075145838812",
        "source": "https://x.com/i/status/2136952075145838812",
        "generated_utc": datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        "verdict": "NO-GO / NO EDGE",
        "EDGE": False,
        "DEPLOYABLE_FEATURE": False,
        "recommendation": "NO-GO for an automated live stale-quote execution, leg-selection veto, or cash-out trigger. "
                          "Allow only as passive display/telemetry, if at all. Never force earlier cash-outs on big-upside "
                          "tickets; if ever revisited, treat any lead-lag flag as one input and require denser sub-5-minute "
                          "sharp/PM tape plus a fresh OOS test.",
        "headline": "Kalshi leads Polymarket in the 1-minute overlap (Hasbrouck Kalshi information share 83.9-85.2%); "
                    "the claim that Kalshi never lags is false (Polymarket led 91/464 = 19.6% of >=2c gap episodes). "
                    "Sharp sportsbook snapshots are sparse (~30-min median cadence) and staler than Kalshi; the sharp "
                    "stale-quote flag degrades out-of-sample leg-hit accuracy and its cash-out trigger loses money.",
    }

    guardrails = {
        "synthetic_ask_roi_claims": "none; translated_main_fair rows used = 0; Kalshi entries use real bid/ask",
        "sharp_reference": "two-way normalized real-vig sharp book probabilities (Pinnacle preferred, else consensus of pinnacle/betonlineag/lowvig/circasports)",
        "maker_roi_claims": "none; no maker-priced ROI/EDGE claim was made, so maker_fill_simulator adverse-selection requirement is not triggered",
        "taker_fees": "exact Kalshi taker fee ceil(7*p*(1-p))/100 applied to every entry and cash-out proxy",
        "et_slate_joins": True,
        "f3_used": False,
        "f3_note": "no F3 quote_time_log/results.jsonl claim; leg-hit test uses multi-season Kalshi 1-min resolved h2h settlement (3 seasons, 1,343 resolved events)",
        "protected_sqlite": "no protected DB opened directly; pm.db byte copy (created before this session) was read read-only and deleted during cleanup",
        "live_orders_or_apis": "none; no bets, no trading APIs, no :8787, no recorders touched",
        "no_overwrite": "target report/json were not git-tracked and did not exist before this run",
    }

    coverage = {
        "kalshi_1min": {
            "rows": bs["kalshi_rows"],
            "events_by_season_sport": bs["kalshi_events_by_season"],
            "rows_by_season_sport": bs["kalshi_by_season"],
            "markets": bs["kalshi_markets"],
            "seasons": ["24-25", "25-26", "26-27"],
            "sports": ["nba", "nhl", "nfl", "ncaab"],
            "note": "24-25/25-26 Kalshi 1-min bars from read-only pm.db copy; 26-27 from research/freebuff_runs/xres2136_work/kalshi_ingame.parquet",
        },
        "sharp_odds": {
            "in_game_rows": bs["odds_sharp_rows"],
            "events": bs["odds_sharp_events"],
            "by_book": bs["odds_sharp_by_book"],
            "by_market": bs["odds_sharp_by_market"],
            "h2h_matched_snapshot_rows": snaps["n_rows"],
            "h2h_matched_events": snaps["events"],
            "h2h_matched_dates": snaps["dates"],
            "cadence_note": "global historical snapshots are sparse batches; per-event in-game snapshot count median 2, median gap 30 min; minute-scale sharp lead-lag is not identifiable",
        },
        "polymarket": {
            "trades": bs["pm_trades_rows"],
            "events": bs["pm_events"],
            "events_by_league": bs["pm_by_league"],
            "minute_rows": pm["coverage"]["minute_rows"],
            "minute_rows_both": pm["coverage"]["minute_rows_both"],
            "events_with_both": pmci["events"],
            "date_range": "2025-11-08..2026-01-04 (25-26 season)",
        },
        "game_state_capture": {
            "matched_events": gs["capture_matched_events"],
            "rows": gs["capture_rows"],
            "flag_share": {k: v["flag_share"] for k, v in gs["move_events"].items()},
        },
        "fillable_edge_sample": {
            "cells": 9, "lags_s": [30, 60, 120], "thresholds": [0.02, 0.03, 0.05],
            "baseline_any_gap_60s_n": fe["baseline_any_gap_60s"]["n"],
        },
    }

    final = dict(p1)
    final.update(p2)
    final["verdict"] = verdict
    final["guardrails"] = guardrails
    final["coverage"] = coverage
    final["meta"] = {
        "study": "XRES-LIVE-2136952075145838812",
        "source": "https://x.com/i/status/2136952075145838812",
        "generated_utc": verdict["generated_utc"],
        "scripts": [
            "research/freebuff_runs/xres_live_2136952075145838812_work/step1_build_panels.py",
            "research/freebuff_runs/xres_live_2136952075145838812_work/step2_analyze.py",
            "research/freebuff_runs/xres_live_2136952075145838812_cross_venue_leadlag.py",
            "research/freebuff_runs/xres_live_2136952075145838812_write_report.py",
        ],
    }
    with open(OUT_JSON, "w") as fh:
        json.dump(compact(final), fh, indent=1)

    # ------------------------------------------------------------------ markdown
    L = []
    A = L.append
    A("# XRES-LIVE-2136952075145838812 — Cross-Venue Live Lead-Lag Audit: Kalshi vs Polymarket vs Sharp Sportsbooks")
    A("")
    A(f"**Generated (UTC):** `{verdict['generated_utc']}` | **Study:** XRES-LIVE-2136952075145838812 | "
      f"**Source:** {verdict['source']}  ")
    A("**Verdict:** **NO-GO / NO EDGE** (`EDGE=False`, `DEPLOYABLE_FEATURE=False`) | Research only: no bets, no live APIs, "
      "no protected DB writes, no git commit/push.")
    A("")
    A("## Executive summary")
    A("")
    A(f"- **Claim tested:** {verdict['source']} — Kalshi and Polymarket sat within 1c most of the game; the widest gaps "
      "came when Kalshi repriced first and Polymarket matched ~1 minute later; never the reverse.")
    A(f"- **Kalshi vs Polymarket (1-min overlap, 36 events, 4,278 matched minutes):** 64.6% of minutes within 1c "
      f"(95% event-clustered CI {ci(pmci['frac_within_1c'], is_pct=True)}), 85.9% within 2c "
      f"({ci(pmci['frac_within_2c'], is_pct=True)}), median absolute gap 0.57c.")
    A(f"- **Direction:** Kalshi led in 183/464 >=2c gap episodes ({pct(pmci['share_kalshi_led']['mean'])}, CI "
      f"{ci(pmci['share_kalshi_led'], is_pct=True)}); Polymarket led in 91/464 ({pct(pmci['share_pm_led']['mean'])}, CI "
      f"{ci(pmci['share_pm_led'], is_pct=True)}); simultaneous 105 (22.6%). Among directional episodes Kalshi led 66.8% "
      f"(183/274, CI {ci(pmci['directional_kalshi_led_share'], is_pct=True)}, binomial p < 1e-6). "
      "**The 'never the reverse' part of the claim is false**, but Kalshi clearly leads about 2:1.")
    A(f"- **Information share:** Hasbrouck VECM information share Kalshi **83.9–85.2%** vs Polymarket **14.8–16.1%**; "
      f"VAR FEVD at h=5: {pct(pm['var_granger_fevd_is']['fevd_h5_share_dp_from_dk'])} of PM variance from Kalshi shocks vs "
      f"{pct(pm['var_granger_fevd_is']['fevd_h5_share_dk_from_dp'])} of Kalshi variance from PM; Granger PM-on-Kalshi "
      f"t={pm['var_granger_fevd_is']['granger_dp_on_dk_l1']['t']:.2f}, Kalshi-on-PM t={pm['var_granger_fevd_is']['granger_dk_on_dp_l1']['t']:.2f}.")
    A("- **Sharp books vs Kalshi:** local The Odds API historical tape is sparse global batches (per-event in-game "
      "snapshots median 2, median gap 30 min), so a minute-scale sharp lead-lag test is **not identifiable**. At snapshot "
      f"times Kalshi is usually already ahead: 69.7% of >=2c sharp moves were already in Kalshi (CI "
      f"{ci(smv['share_moved_already'], is_pct=True)}), only 25.9% of observations had Kalshi still >=2c behind the new "
      f"sharp level (CI {ci(smv['share_stale_at_obs'], is_pct=True)}), and Kalshi mid has better Brier than sharp de-vig.")
    rois = [c["wf_test"]["roi_postfee"]["roi"] for c in fe["cells"]]
    tm = lt["test_season_26_27"]["models"]
    ts = lt["calibration_cells"]["test_season_26_27_stale_on"]
    ct2 = co["thresholds"][1]
    ca = ct2["overpriced_cashout_all"]["mean_delta_pp"]
    cg = ct2["overpriced_cashout_no_big_upside"]["mean_delta_pp"]
    cu = co["unconditional_cashout"]["mean_delta_pp"]
    A(f"- **Fillable edge after real Kalshi ask + exact ceil fee and latency:** all 9 latency/threshold cells are "
      f"negative. Out-of-sample (chronological 60/40 test) ROI ranges from **{100*max(rois):.2f}% to {100*min(rois):.2f}%** "
      f"with both event- and date-clustered CIs below zero. No fillable edge.")
    A(f"- **Stale-quote flag for live leg-hit accuracy (OOS 26-27, n={lt['test_season_26_27']['n']:,}, "
      f"{lt['test_season_26_27']['events']} events):** Kalshi mid Brier **{tm['p_kalshi']['brier']:.4f}**; "
      f"sharp fair **{tm['p_sharp']['brier']:.4f}** (delta +{tm['p_sharp']['brier_delta_vs_kalshi']['mean']:.4f}, "
      f"CI [{tm['p_sharp']['brier_delta_vs_kalshi']['ci'][0]:.4f}, {tm['p_sharp']['brier_delta_vs_kalshi']['ci'][1]:.4f}]); "
      f"flag-adjusted variants are all worse. On stale rows the sharp-favored side hit only {pct(ts['hit_rate_sharp_favored_side'])} "
      f"vs Kalshi-implied {pct(ts['mean_p_kalshi_dir'])} (OOS lift {100*ts['lift_vs_kalshi']['mean']:.2f}pp, "
      f"CI [{100*ts['lift_vs_kalshi']['ci'][0]:.2f}pp, {100*ts['lift_vs_kalshi']['ci'][1]:.2f}pp]); sharp implied "
      f"{pct(ts['mean_p_sharp_dir'])} (lift {100*ts['lift_vs_sharp']['mean']:.2f}pp). The flag degrades accuracy.")
    A(f"- **Cash-out test (Kalshi bid minus fee proxy):** using sharp overpricing (sharp fair <= bid - 2c) to trigger cash-out "
      f"loses **{ca['mean']:.2f}pp** per triggered ticket vs holding (CI [{ca['ci'][0]:.2f}, {ca['ci'][1]:.2f}]); "
      f"with the big-upside guard (skip bid <= 20c) {cg['mean']:.2f}pp (CI [{cg['ci'][0]:.2f}, {cg['ci'][1]:.2f}]). "
      f"Unconditional early cash-out loses {cu['mean']:.2f}pp (CI [{cu['ci'][0]:.2f}, {cu['ci'][1]:.2f}]). Never use the "
      f"flag to force earlier cash-outs on big-upside tickets.")
    A("- **Recommendation:** **NO-GO** for an automated live stale-quote feature (execution, leg-selection veto, or "
      "cash-out trigger). Passive display/telemetry only. Revisit only with sub-5-minute sharp + PM tape and a fresh OOS test.")
    A("")
    A("## 1. Data coverage and guardrails")
    A("")
    A("| Input | Verified local state |")
    A("|---|---|")
    A(f"| Kalshi 1-min bars (`kalshi_min.parquet`) | {bs['kalshi_rows']:,} rows; 9 season×sport cells: "
      f"24-25 NBA/NHL, 25-26 NBA/NFL/NHL, 26-27 NBA/NCAAB/NFL/NHL; markets h2h {bs['kalshi_markets']['h2h']:,}, "
      f"spreads {bs['kalshi_markets']['spreads']:,}, totals {bs['kalshi_markets']['totals']:,} |")
    A(f"| Sharp books (`odds_min.parquet`) | {bs['odds_sharp_rows']:,} in-game rows, {bs['odds_sharp_events']:,} events; "
      f"Pinnacle {bs['odds_sharp_by_book'].get('pinnacle',0):,}, BetOnline {bs['odds_sharp_by_book'].get('betonlineag',0):,}, "
      f"LowVig {bs['odds_sharp_by_book'].get('lowvig',0):,}, Circa {bs['odds_sharp_by_book'].get('circasports',0):,}; "
      f"h2h matched snapshots {snaps['n_rows']:,} over {snaps['events']:,} events and {snaps['dates']} ET dates |")
    A(f"| Polymarket trades (read-only `pm.db` copy) | {bs['pm_trades_rows']:,} trades, {bs['pm_events']} events "
      f"(NBA {bs['pm_by_league'].get('nba',0)}, NFL {bs['pm_by_league'].get('nfl',0)}, NHL {bs['pm_by_league'].get('nhl',0)}), "
      f"25-26 season (2025-11-08..2026-01-04); {pm['coverage']['minute_rows_both']:,} matched 1-min rows over 36 events |")
    A(f"| Game-state capture (ESPN, 2026-12) | {gs['capture_rows']:,} rows, {gs['capture_matched_events']} matched events; "
      f"score flag 3.9%, timeout flag 2.6%, injury flag 0.0% |")
    A("")
    A("Guardrails (CoS-064):")
    A("- **No synthetic-ask ROI:** `translated_main_fair` rows used = **0**. Sharp reference is two-way de-vigged "
      "real-vig consensus/Pinnacle; Kalshi entries use real bid/ask with exact ceil taker fee.")
    A("- **Maker adverse-selection sim:** no maker-priced ROI/EDGE claim is made in this study (all fills are taker "
      "at Kalshi ask/bid), so the maker-fill-simulator requirement is not triggered.")
    A("- **ET dates:** all game dates are America/New_York `et_date` from the panel builders; no raw UTC `[:10]` slicing.")
    A("- **F3:** no F3 quote_time_log/results.jsonl claim. The leg-hit test uses multi-season Kalshi 1-min resolved "
      "h2h settlement (24-25 through 26-27; 1,343 resolved events / 3,771 resolved snapshot legs).")
    A("- **Read-only:** protected SQLite DBs were not opened directly; the `pm.db` byte copy was read read-only and "
      "deleted at cleanup. No live orders, APIs, recorders, or `:8787` touched.")
    A("")
    A("## 2. Kalshi vs Polymarket — 1-minute overlap")
    A("")
    A("### 2.1 Price agreement")
    A("")
    A("| Slice | matched minutes | events | within 1c | within 2c | within 3c | mean |gap| | median |gap| |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|")
    wa = pm["within_1c"]["all"]
    A(f"| All | {wa['n_minutes']:,} | {wa['events']} | {pct(wa['frac_within_1c'])} | {pct(wa['frac_within_2c'])} | "
      f"{pct(wa['frac_within_3c'])} | {wa['mean_abs_gap_pp']:.2f}pp | {wa['median_abs_gap_pp']:.2f}pp |")
    for sp, v in pm["within_1c"]["by_sport"].items():
        A(f"| {sp.upper()} | {v['n_minutes']:,} | {v['events']} | {pct(v['frac_within_1c'])} | {pct(v['frac_within_2c'])} | "
          f"{pct(v['frac_within_3c'])} | {v['mean_abs_gap_pp']:.2f}pp | {v['median_abs_gap_pp']:.2f}pp |")
    A("")
    A(f"- Event-clustered 95% CI for all-minute within-1c: {ci(pmci['frac_within_1c'], is_pct=True)}; within-2c: "
      f"{ci(pmci['frac_within_2c'], is_pct=True)}; mean |gap| {pmci['mean_abs_gap_pp']['mean']:.2f}pp "
      f"(CI {ci(pmci['mean_abs_gap_pp'], nd=2)}).")
    A(f"- Polymarket VWAP-based comparison (n={pm['within_1c']['by_vwap']['n_minutes']:,}): within 1c "
      f"{pct(pm['within_1c']['by_vwap']['frac_within_1c'])}, within 2c {pct(pm['within_1c']['by_vwap']['frac_within_2c'])}.")
    A("- Coverage caveat: 25-26 sample only (NBA 3 events, NFL 9, NHL 24 with both series); 2 weeks. "
      "PM last trade is carried forward up to 5 min; Kalshi bar within 3 min.")
    A("")
    A("### 2.2 Cross-correlation at lags -5..+5 min")
    A("")
    A("`ccf[lag] = corr(dKalshi_t, dPolymarket_{t-lag})`. Negative lag = Polymarket change AFTER Kalshi (Polymarket "
      "follows); positive lag = Polymarket change BEFORE Kalshi (Polymarket leads):")
    A("")
    A("| lag (min) | -5 | -4 | -3 | -2 | -1 | 0 | +1 | +2 | +3 | +4 | +5 |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    row = "| corr(dK_t, dPM_{t-lag}) |"
    for l in range(-5, 6):
        c = pm["ccf"].get(str(l), {})
        row += f" {num(c.get('corr'),3)} |" if l != 0 else f" **{num(c.get('corr'),3)}** |"
    A(row)
    A("")
    A("Peak is at lag 0 (0.619). PM's next-minute change after a Kalshi move (lag -1 = 0.195) is larger than PM's "
      "previous-minute change before a Kalshi move (lag +1 = 0.059), consistent with PM following Kalshi. By sport the "
      "same asymmetry holds in NHL (lag -1 0.160 vs lag +1 0.036) and NFL (0.299 vs 0.055); NBA is noisier "
      "(0.342 vs 0.230) on only 3 events.")
    A("")
    A("### 2.3 Directional >=2c gap episodes")
    A("")
    A(f"Total >=2c gap episodes: **{pm['gap_episodes']['all']['n']}** over {pm['gap_episodes']['all']['events']} events, "
      f"median duration {pm['gap_episodes']['all']['median_dur_s']:.0f}s, mean gap at start "
      f"{pm['gap_episodes']['all']['mean_gap0_pp']:.2f}pp, censored {pct(pm['gap_episodes']['all']['share_censored'])}.")
    A("")
    A("| Slice | episodes | Kalshi led | PM led | simultaneous | Kalshi only | PM only | no move | median lead (s) |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    def ep_row(name, e):
        return (f"| {name} | {e['n']} | {e['who_counts'].get('kalshi_led',0)} ({pct(e['share_kalshi_led'])}) | "
                f"{e['who_counts'].get('pm_led',0)} ({pct(e['share_pm_led'])}) | "
                f"{e['who_counts'].get('simultaneous',0)} ({pct(e['share_simultaneous'])}) | "
                f"{e['who_counts'].get('kalshi_only_move',0)} | {e['who_counts'].get('pm_only_move',0)} | "
                f"{e['who_counts'].get('no_move_detected',0)} | {e.get('lead_s_median_when_both') or 'n/a'} |")
    A(ep_row("All", pm["gap_episodes"]["all"]))
    for sp, e in pm["gap_episodes"]["by_sport"].items():
        A(ep_row(sp.upper(), e))
    A("")
    A(f"- Event-clustered CIs: Kalshi-led share {ci(pmci['share_kalshi_led'], is_pct=True)}, PM-led share "
      f"{ci(pmci['share_pm_led'], is_pct=True)}, simultaneous {ci(pmci['share_simultaneous'], is_pct=True)}.")
    A(f"- Among directional episodes (Kalshi led vs PM led), Kalshi share 66.8% (183/274, CI "
      f"{ci(pmci['directional_kalshi_led_share'], is_pct=True)}, two-sided binomial p < 1e-6).")
    A(f"- Lead time when both moved: median {pm['gap_episodes']['all']['lead_s_median_when_both']:.0f}s, mean "
      f"{pm['gap_episodes']['all']['lead_s_mean_when_both']:.0f}s.")
    A("- **Verdict on claim:** within-1c most of the time is supported (64.6%); Kalshi leading is supported; "
      "**'never the reverse' is rejected** — Polymarket led 19.6% of episodes (33.2% of directional episodes).")
    A("")
    A("### 2.4 Granger, FEVD, Hasbrouck information share")
    A("")
    A("| Statistic | Value |")
    A("|---|---|")
    A(f"| Granger PM change on lagged Kalshi change | coef {pm['var_granger_fevd_is']['granger_dp_on_dk_l1']['coef']:.3f}, "
      f"t={pm['var_granger_fevd_is']['granger_dp_on_dk_l1']['t']:.2f} |")
    A(f"| Granger Kalshi change on lagged PM change | coef {pm['var_granger_fevd_is']['granger_dk_on_dp_l1']['coef']:.3f}, "
      f"t={pm['var_granger_fevd_is']['granger_dk_on_dp_l1']['t']:.2f} |")
    A(f"| FEVD h=5: PM variance from Kalshi shocks | {pct(pm['var_granger_fevd_is']['fevd_h5_share_dp_from_dk'])} |")
    A(f"| FEVD h=5: Kalshi variance from PM shocks | {pct(pm['var_granger_fevd_is']['fevd_h5_share_dk_from_dp'])} |")
    A(f"| Hasbrouck information share Kalshi | {pct(pm['var_granger_fevd_is']['hasbrouck_info_share']['kalshi_share_lower'])} – "
      f"{pct(pm['var_granger_fevd_is']['hasbrouck_info_share']['kalshi_share_upper'])} |")
    A(f"| Hasbrouck information share Polymarket | {pct(pm['var_granger_fevd_is']['hasbrouck_info_share']['pm_share_lower'])} – "
      f"{pct(pm['var_granger_fevd_is']['hasbrouck_info_share']['pm_share_upper'])} |")
    A(f"| VECM adjustment speeds alpha (Kalshi, PM) | {pm['var_granger_fevd_is']['hasbrouck_info_share']['alpha_kalshi']:.4f}, "
      f"{pm['var_granger_fevd_is']['hasbrouck_info_share']['alpha_pm']:.4f} |")
    A("")
    A("## 3. Sharp sportsbooks vs Kalshi")
    A("")
    A("**Cadence limitation (headline):** local `data/odds_api_historical/game_snapshots` are sparse global capture "
      "batches. Among 4,362 in-game event-snapshots (1,771 events), 467 events have only 1 snapshot, 545 have 2, 431 "
      "have 3; median gap between consecutive snapshots is 30 min (p10 10 min). This cannot resolve minute-scale sharp "
      "leadership; results below are interval-censored snapshot diagnostics, not a minute lead-lag test.")
    A("")
    A("### 3.1 Snapshot price gap and staleness")
    A("")
    A("| Metric | Value (95% event-cluster CI) |")
    A("|---|---|")
    A(f"| h2h matched snapshot rows / events / ET dates | {snaps['n_rows']:,} / {snaps['events']:,} / {snaps['dates']} |")
    A(f"| Within 1c | {pct(snaps['frac_within_1c']['mean'])} ({ci(snaps['frac_within_1c'], is_pct=True)}) |")
    A(f"| Within 2c | {pct(snaps['frac_within_2c']['mean'])} ({ci(snaps['frac_within_2c'], is_pct=True)}) |")
    A(f"| Within 5c | {pct(snaps['frac_within_5c']['mean'])} ({ci(snaps['frac_within_5c'], is_pct=True)}) |")
    A(f"| >=2c gap | {pct(snaps['frac_ge_2c']['mean'])} ({ci(snaps['frac_ge_2c'], is_pct=True)}) |")
    A(f"| Mean absolute gap | {snaps['mean_abs_gap_pp']['mean']:.2f}pp ({ci(snaps['mean_abs_gap_pp'], nd=2)}) |")
    A("")
    A("By season×sport (mean |gap|, within 1c, >=2c):")
    A("")
    A("| Season | Sport | rows | mean |gap| | within 1c | >=2c |")
    A("|---|---|---:|---:|---:|---:|")
    for k, v in snaps["by_season"].items():
        se, sp = k.split("|")
        A(f"| {se} | {sp.upper()} | {v['n']} | {v['mean_abs_gap_pp']:.2f}pp | {pct(v['frac_within_1c'])} | {pct(v['frac_ge_2c'])} |")
    A("")
    A("### 3.2 Move events (>=2c sharp move between snapshots)")
    A("")
    mv = sv["move_events"]
    A(f"- Move events: **{mv['n']}** over {mv['events']} events; mean |sharp move| {mv['mean_abs_dp_pp']:.1f}pp; "
      f"median snapshot gap {mv['median_gap_min']:.0f} min.")
    A(f"- Kalshi already at/above the new sharp level at observation: **{pct(mv['share_moved_already'])}** "
      f"(CI {ci(smv['share_moved_already'], is_pct=True)}); Kalshi still >=2c behind (stale): "
      f"**{pct(mv['share_stale_at_obs'])}** (CI {ci(smv['share_stale_at_obs'], is_pct=True)}); "
      f"sharp-led with Kalshi followed: {pct(mv['share_followed'])} of all move events "
      f"({int(round(mv['share_followed']*mv['n']))}/{mv['n']}; = 29.2% of the {int(round(mv['share_stale_at_obs']*mv['n']))} "
      "stale-at-obs observations).")
    A(f"- Classification counts: `{json.dumps(mv.get('who_counts', {}))}`.")
    A(f"- Post-snapshot Kalshi movement toward sharp (mean signed pp): 1m {mv['mean_post_toward_pp_1m']:.2f}, "
      f"3m {mv['mean_post_toward_pp_3m']:.2f}, 5m {mv['mean_post_toward_pp_5m']:.2f}, 10m {mv['mean_post_toward_pp_10m']:.2f}; "
      "Kalshi does not systematically chase the stale sharp level.")
    A("")
    A("| Sport | move events | events | stale at obs | Kalshi already moved | Kalshi led | followed | median conv (s) |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|")
    for sp, v in sv["move_by_sport"].items():
        A(f"| {sp.upper()} | {v['n']} | {v['events']} | {pct(v['share_stale_at_obs'])} | {pct(v['share_moved_already'])} | "
          f"{pct(v['share_kalshi_led'])} | {pct(v['share_followed'])} | {v.get('median_conv_s') or 'n/a'} |")
    A("")
    A("Splits by phase, liquidity (Kalshi spread quartile), and week (walk-forward descriptive):")
    A("")
    A("- **Phase (fraction of expected game length):** stale-at-obs early 34.5%, mid1 24.3%, mid2 24.1%, late 32.0%; "
      "Kalshi-led 39.7% / 37.0% / 37.2% / 30.3%; followed 17.2% / 5.8% / 9.5% / 4.1%.")
    A("- **Liquidity proxy (Kalshi spread quartiles tight→wide):** stale-at-obs 18.7% → 23.9% → 27.8% → 33.1%; "
      "Kalshi-led 43.5% → 31.9% → 32.4% → 35.9%. Wider Kalshi spreads are more often behind the sharp snapshot.")
    A("- **By week:** 32 ISO-week cells (walk-forward descriptive) are in the JSON for inspection.")
    A("")
    A("### 3.3 Event-conditioned cross-correlation and VAR")
    A("")
    A("Mean signed Kalshi change (pp) in the minute ending at tag around the sharp snapshot minute:")
    A("")
    A("| lag (min) | -5 | -4 | -3 | -2 | -1 | 0 | +1 | +2 | +3 | +4 | +5 |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    row = "| mean signed dK (pp) |"
    for l in range(-5, 6):
        c = sv["ccf_event_conditioned"].get(str(l), {})
        row += f" {num(c.get('mean_signed_dk_pp'),2)} |"
    A(row)
    A("")
    v = sv["var_granger_fevd"]
    A(f"- VAR(1) Kalshi change on lagged sharp move: coef {v['dk_on_ds_l1']['coef']:.4f}, "
      f"t={v['dk_on_ds_l1']['t']:.2f}, p={v['dk_on_ds_l1']['p']:.3f}; lag2 p={v['dk_on_ds_l2']['p']:.3f}. "
      "No significant sharp→Kalshi response at minute lags.")
    A(f"- FEVD at h=5 is degenerate because sharp moves are interval-censored at sparse snapshots: Kalshi share from "
      f"sharp {v['fevd_h5_share_dk_from_ds']:.6f}, sharp share from Kalshi {v['fevd_h5_share_ds_from_dk']:.6f}. "
      "Treat as uninformative; do not use as an information-share claim.")
    A("")
    A("### 3.4 Gap episodes (snapshot gaps >=2c)")
    A("")
    A(f"- {sv['gap_episodes']['all']['n_snapshot_gaps']:,} snapshot gaps over {sv['gap_episodes']['all']['events']:,} events; "
      f"mean gap {sv['gap_episodes']['all']['mean_gap_abs_pp']:.2f}pp; median duration "
      f"{sv['gap_episodes']['all']['median_dur_s']:.0f}s; censored {pct(sv['gap_episodes']['all']['share_censored'])}.")
    A(f"- Closers: {json.dumps(sv['gap_episodes']['all']['closers'])} — most gaps are unresolved within the 30-min "
      "snapshot window, so they mostly reflect snapshot timing, not tradable stale Kalshi quotes.")
    A("")
    A("| Sport | gaps | events | mean |gap| | median duration (s) | censored |")
    A("|---|---:|---:|---:|---:|---:|")
    for sp, g in sv["gap_episodes"]["by_sport"].items():
        A(f"| {sp.upper()} | {g['n_snapshot_gaps']} | {g['events']} | {g['mean_gap_abs_pp']:.2f}pp | "
          f"{g['median_dur_s']:.0f} | {pct(g['share_censored'])} |")
    A("")
    A("### 3.5 Game-state splits (score / timeout / injury)")
    A("")
    A(f"Only {gs['capture_matched_events']} events overlapped the 2026-12 ESPN capture ({gs['capture_rows']:,} rows); "
      "flags are heuristics from play-by-play text; injury flag count = 0 (untestable).")
    A("")
    A("| Flag | move events with flag | stale at obs | followed | median conv (s) | without flag stale / followed |")
    A("|---|---:|---:|---:|---:|---|")
    for ty in ("score", "timeout", "injury"):
        w = gs["move_events"][ty]["with_flag"]
        wo = gs["move_events"][ty]["without_flag"]
        if w.get("n", 0) == 0:
            A(f"| {ty} | 0 | n/a | n/a | n/a | {pct(wo.get('share_stale_at_obs'))} / {pct(wo.get('share_followed'))} |")
        else:
            A(f"| {ty} | {w['n']} | {pct(w.get('share_stale_at_obs'))} | {pct(w.get('share_followed'))} | "
              f"{w.get('median_conv_s') or 'n/a'} | {pct(wo.get('share_stale_at_obs'))} / {pct(wo.get('share_followed'))} |")
    A("")
    A("Score flags (n=89) show somewhat more staleness/following than non-flag moves, but n is small and flags are coarse.")
    A("")
    A("### 3.6 Spreads/totals descriptive alignment")
    A("")
    st_over = st.get("overall", {})
    A(f"Exact-line snapshot match only: {st_over.get('n', 0)} rows / {st_over.get('events', 0)} events "
      f"(Kalshi spreads/totals exist only for a 2026-27 subset). No outcome grading used; descriptive only.")
    A("")
    A("| Market | rows | events | mean |gap| | median |gap| | within 1c | within 2c |")
    A("|---|---:|---:|---:|---:|---:|---:|")
    for mk, d in st.get("by_market", {}).items():
        A(f"| {mk} | {d['n']} | {d['events']} | {d['mean_abs_gap_pp']:.2f}pp | {d['median_abs_gap_pp']:.2f}pp | "
          f"{pct(d['frac_within_1c'])} | {pct(d['frac_within_2c'])} |")
    A("")
    A("## 4. Fillable-edge estimate (sharp lead → Kalshi stale, after spread/fee/latency)")
    A("")
    A("Entry: if sharp fair > Kalshi mid by >= threshold at snapshot and still >= threshold at decision time, buy YES "
      "at Kalshi ask; if sharp fair < Kalshi mid, buy NO at 1 - Kalshi bid. Fee = exact `ceil(7*p*(1-p))/100`. "
      "Chronological 60/40 walk-forward split by ET date inside each cell. 30s and 60s latency collapse to the same "
      "next 1-min Kalshi bar (snapshot seconds ~:36); 120s uses the following bar.")
    A("")
    A("| lag (s) | thr | all n | hit | mean entry | all ROI | wf_test n | wf_test hit | wf_test ROI | wf_test ROI 95% CI (gid) | 95% CI (date) | mtm5 (pp) |")
    A("|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---:|")
    for c in fe["cells"]:
        a = c["all"]; t = c["wf_test"]
        A(f"| {c['lag_s']} | {c['threshold']:.2f} | {a['n']} | {pct(a['hit_rate'])} | {a['mean_entry']:.3f} | "
          f"{pct(a['roi_postfee']['roi'])} | {t['n']} | {pct(t['hit_rate'])} | {pct(t['roi_postfee']['roi'])} | "
          f"{ci(t['roi_postfee'], is_pct=True)} | {ci(t['roi_postfee_ci_date'], is_pct=True)} | {t['mtm5_mean_pp']:.2f} |")
    A("")
    b = fe["baseline_any_gap_60s"]
    A(f"Baseline (any gap, 60s, no threshold): n={b['n']:,}, hit {pct(b['hit_rate'])}, ROI "
      f"{pct(b['roi_all']['roi'])} (CI {ci(b['roi_all'], is_pct=True)}).")
    A("")
    A("**Read:** every cell is negative out of sample (-20% to -24%); clustered CIs are entirely below zero. "
      "The tiny positive 5-min mark-to-market move (+0.3 to +0.8pp) is far below fee+spread and does not survive "
      "settlement. There is no fillable edge from betting against Kalshi when it is behind a stale sharp snapshot.")
    A("")
    A("## 5. Does the stale-quote flag improve live leg-hit accuracy? (Test 4a)")
    A("")
    A(f"Snapshot-level h2h resolved legs: n={lt['calibration_cells']['all_resolved']['n']:,} "
      f"(events={lt['calibration_cells']['all_resolved']['events']:,}); stale flag on when |sharp fair - Kalshi mid| >= 2c. "
      f"Season walk-forward: train 24-25 + 25-26, test 26-27 (n={lt['test_season_26_27']['n']:,}, "
      f"{lt['test_season_26_27']['events']} events).")
    A("")
    A("| Model (OOS 26-27) | Brier | Log loss | ΔBrier vs Kalshi (95% event CI) | ΔLogLoss vs Kalshi (95% CI) |")
    A("|---|---:|---:|---|---|")
    names = [("p_kalshi", "Kalshi mid (baseline)"), ("p_sharp", "Sharp de-vig fair"),
             ("p_blend", "Train-fit blend of Kalshi + sharp"), ("p_lin_gap", "Train-fit linear gap adjustment"),
             ("p_flag_slope", "Train-fit flag-only slope adjustment")]
    for key, lab in names:
        v = lt["test_season_26_27"]["models"][key]
        if key == "p_kalshi":
            A(f"| {lab} | {v['brier']:.4f} | {v['logloss']:.4f} | — | — |")
        else:
            A(f"| {lab} | {v['brier']:.4f} | {v['logloss']:.4f} | +{v['brier_delta_vs_kalshi']['mean']:.4f} "
              f"(CI [{v['brier_delta_vs_kalshi']['ci'][0]:.4f}, {v['brier_delta_vs_kalshi']['ci'][1]:.4f}]) | "
              f"+{v['logloss_delta_vs_kalshi']['mean']:.4f} "
              f"(CI [{v['logloss_delta_vs_kalshi']['ci'][0]:.4f}, {v['logloss_delta_vs_kalshi']['ci'][1]:.4f}]) |")
    A("")
    wfp = lt["weekly_expanding_walk_forward"]["pooled"]
    A(f"**Expanding weekly walk-forward** ({wfp['p_kalshi']['folds']} folds, pooled test n={wfp['p_kalshi']['test_n']:,}): "
      f"Kalshi mean fold Brier {wfp['p_kalshi']['mean_fold_brier']:.4f}; sharp {wfp['p_sharp']['mean_fold_brier']:.4f} "
      f"(worse in {wfp['p_sharp']['folds_total'] - wfp['p_sharp']['folds_brier_better']}/{wfp['p_sharp']['folds_total']} folds); "
      f"blend {wfp['p_blend']['mean_fold_brier']:.4f} (worse in "
      f"{wfp['p_blend']['folds_total'] - wfp['p_blend']['folds_brier_better']}/{wfp['p_blend']['folds_total']}); "
      f"flag slope {wfp['p_flag_slope']['mean_fold_brier']:.4f} "
      f"(better in {wfp['p_flag_slope']['folds_brier_better']}/{wfp['p_flag_slope']['folds_total']}).")
    A("")
    A("### Calibration on stale-leg cells")
    A("")
    A("Direction = sharp-favored side (YES if sharp fair > Kalshi mid, else NO). `lift` = hit rate minus implied probability.")
    A("")
    A("| Cell | n | hit rate | Kalshi-implied | Sharp-implied | lift vs Kalshi (CI) | lift vs Sharp (CI) | ΔBrier sharp-Kalshi (CI) |")
    A("|---|---:|---:|---:|---:|---|---|---|")
    for key, lab in [("all_resolved", "All resolved"), ("stale_flag_on", "Stale flag ON (all)"),
                     ("stale_flag_off", "Stale flag OFF"), ("test_season_26_27", "Test 26-27 all"),
                     ("test_season_26_27_stale_on", "Test 26-27 stale ON")]:
        c = lt["calibration_cells"][key]
        lk = c["lift_vs_kalshi"]; ls = c["lift_vs_sharp"]; db = c["brier_delta_sharp_minus_kalshi"]
        A(f"| {lab} | {c['n']:,} | {pct(c['hit_rate_sharp_favored_side'])} | {pct(c['mean_p_kalshi_dir'])} | "
          f"{pct(c['mean_p_sharp_dir'])} | {100*lk['mean']:+.2f}pp ({ci(lk, scale=100, nd=2)}pp) | "
          f"{100*ls['mean']:+.2f}pp ({ci(ls, scale=100, nd=2)}pp) | {db['mean']:+.4f} ({ci(db, nd=4)}) |")
    A("")
    A("By gap size (all resolved):")
    A("")
    A("| |gap| bucket | n | hit | Kalshi implied | Sharp implied | lift vs Kalshi | lift vs Sharp |")
    A("|---|---:|---:|---:|---:|---|---|")
    for k, c in lt["calibration_cells"]["by_gap_bucket"].items():
        A(f"| {k} | {c['n']} | {pct(c['hit_rate_sharp_favored_side'])} | {pct(c['mean_p_kalshi_dir'])} | "
          f"{pct(c['mean_p_sharp_dir'])} | {100*c['lift_vs_kalshi']['mean']:+.2f}pp | "
          f"{100*c['lift_vs_sharp']['mean']:+.2f}pp |")
    A("")
    A("**Read:** Kalshi mid is well calibrated; the sharp-favored side underperforms both Kalshi mid and the sharp "
      "fair probability, and the gap grows with |gap| (>10c: sharp implied 50.3% vs actual 29.7%). The flag is "
      "anti-informative for leg-hit accuracy because the sharp snapshot is the stale series.")
    A("")
    A("## 6. Does the flag improve cash-out decisions? (Test 4b; big-upside guard)")
    A("")
    A("Proxy: liquidate at Kalshi bid minus exact ceil fee; hold = settlement y. Delta = cash-out proceeds - hold value "
      "(positive means cash-out is better). No real cash-out offer tape exists, so this is a Kalshi-bid proxy. "
      "Big-upside guard = never trigger cash-out when bid <= 20c.")
    A("")
    A("| Rule (threshold) | triggered n (events) | mean delta vs hold (pp) | 95% event-cluster CI | share cash-out better | share hold better |")
    A("|---|---:|---:|---|---:|---:|")
    for t in co["thresholds"]:
        for key, lab in [("overpriced_cashout_all", "Overpriced by >= thr → cash out (all)"),
                         ("overpriced_cashout_no_big_upside", "Overpriced by >= thr → cash out (guard)"),
                         ("underpriced_cashout_all", "Underpriced by >= thr → cash out (all)"),
                         ("underpriced_cashout_no_big_upside", "Underpriced by >= thr → cash out (guard)")]:
            if t["thr"] != 0.02 and key != "overpriced_cashout_all":
                continue
            c = t[key]
            A(f"| {lab} (thr {t['thr']:.2f}) | {c['n']} ({c['events']}) | {c['mean_delta_pp']['mean']:+.2f} | "
              f"{ci(c['mean_delta_pp'], nd=2)} | {pct(c['share_cashout_better'])} | {pct(c['share_hold_better'])} |")
    u = co["unconditional_cashout"]
    A(f"| Unconditional cash-out at snapshot | {u['n']} ({u['events']}) | {u['mean_delta_pp']['mean']:+.2f} | "
      f"{ci(u['mean_delta_pp'], nd=2)} | {pct(u['share_cashout_better'])} | {pct(u['share_hold_better'])} |")
    b = co["big_upside_all"]
    A(f"| Big-upside subset (bid<=20c), cash out vs hold | {b['n']} ({b['events']}) | {b['mean_delta_pp']['mean']:+.2f} | "
      f"{ci(b['mean_delta_pp'], nd=2)} | {pct(b['share_cashout_better'])} | {pct(b['share_hold_better'])} |")
    A("")
    A("Threshold sensitivity (all rows, overpriced rule): thr 1c delta "
      f"{co['thresholds'][0]['overpriced_cashout_all']['mean_delta_pp']['mean']:+.2f}pp "
      f"(CI {ci(co['thresholds'][0]['overpriced_cashout_all']['mean_delta_pp'], nd=2)}); thr 2c "
      f"{co['thresholds'][1]['overpriced_cashout_all']['mean_delta_pp']['mean']:+.2f}pp "
      f"(CI {ci(co['thresholds'][1]['overpriced_cashout_all']['mean_delta_pp'], nd=2)}); thr 3c "
      f"{co['thresholds'][2]['overpriced_cashout_all']['mean_delta_pp']['mean']:+.2f}pp "
      f"(CI {ci(co['thresholds'][2]['overpriced_cashout_all']['mean_delta_pp'], nd=2)}).")
    A("")
    A("By season (overpriced 2c, all): 24-25 "
      f"{co['by_season_overpriced_2c']['24-25']['mean_delta_pp']['mean']:+.2f}pp, 25-26 "
      f"{co['by_season_overpriced_2c']['25-26']['mean_delta_pp']['mean']:+.2f}pp, 26-27 "
      f"{co['by_season_overpriced_2c']['26-27']['mean_delta_pp']['mean']:+.2f}pp "
      f"(CI {ci(co['by_season_overpriced_2c']['26-27']['mean_delta_pp'], nd=2)}).")
    A("")
    A("**Read:** cashing out when the stale sharp snapshot says Kalshi is overpriced loses ~4-5pp per trigger vs holding; "
      "unconditional early cash-out also loses. Big-upside tickets 'win' the cash-out 80% of the time (small locked "
      "gains) but lose -3.18pp on average vs holding because the 12% wins are large — this is exactly why the guard "
      "against earlier cash-outs on big-upside tickets must stay. The flag is not a safe cash-out trigger.")
    A("")
    A("## 7. Counterargument tested head-on")
    A("")
    A("Counterargument: *\"Even if sharp snapshots are sparse, Kalshi could still underreact to big moves elsewhere; a "
      "stale-quote flag could improve live leg selection and let us cash out before Kalshi converges.\"*")
    A("- Tested directly: 69.7% of >=2c sharp moves were already in Kalshi at observation; only 25.9% left Kalshi "
      "behind. Betting the stale-sharp direction at 30/60/120s loses -20% to -24% OOS with CIs below zero. A flag "
      "adjustment degrades OOS Brier in both season and 5-fold weekly walk-forward. Sharp-overprice cash-out loses "
      "vs hold in every season and threshold. The counterargument does not hold on this tape.")
    A("")
    A("## 8. Recommendation for live betting, leg selection and cash-out")
    A("")
    A("**GO/NO-GO: NO-GO for a live actionable stale-quote feature.**")
    A("- **Live betting / execution:** do not add a sharp-lead stale-quote taker or maker strategy. No certified edge; "
      "all fillable-edge cells are negative after fee and latency.")
    A("- **Leg selection:** do not use a sharp-vs-Kalshi stale flag as a leg probability adjustment, veto, or boost. "
      "It degrades OOS Brier/log loss and stale-cell hit accuracy; Kalshi mid is the better calibrated input.")
    A("- **Cash-out:** do not trigger earlier cash-outs from the flag. It loses vs holding. Keep the hard rule: never "
      "force earlier cash-outs on big-upside tickets; if a future verified signal exists, use it only as one input, "
      "never as an automatic cash-out trigger.")
    A("- **Optional passive telemetry:** a display-only monitor of Kalshi-vs-PM divergence (Kalshi usually leads) is "
      "acceptable for awareness, not for orders. Re-open only with sub-5-minute sharp + PM tape, multi-season "
      "outcomes, and a pre-registered OOS test that beats Kalshi mid on Brier/log loss with clustered CIs.")
    A("")
    A("## 9. Artifacts and hygiene")
    A("")
    A("- Scripts: `research/freebuff_runs/xres_live_2136952075145838812_work/step1_build_panels.py`, "
      "`.../step2_analyze.py`, `research/freebuff_runs/xres_live_2136952075145838812_cross_venue_leadlag.py`, "
      "`research/freebuff_runs/xres_live_2136952075145838812_write_report.py`.")
    A("- Metrics: `research/freebuff_runs/xres_live_2136952075145838812_cross_venue_leadlag.json` "
      "(merged part1 + part2 + verdict/guardrails/coverage); "
      "`..._work/metrics_part1.json`, `..._work/metrics_part2.json`, `..._work/build_summary.json`.")
    A("- Report: `research/freebuff_runs/xres_live_2136952075145838812_cross_venue_leadlag.md`.")
    A("- Hygiene: deleted the 2.8 GB `pm_copy.db` read-only byte copy and temporary probe scripts/caches; "
      "only compact panels, metrics JSONs, and scripts remain. No prediction dumps were created. "
      "Shared input parquets and other studies' files untouched. "
      "No git commit/push. No protected DB writes; no live orders/APIs.")
    A("")

    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(L))
    print("wrote", OUT_JSON)
    print("wrote", OUT_MD)
    print("md lines", len(L), "json bytes", os.path.getsize(OUT_JSON))


if __name__ == "__main__":
    main()
