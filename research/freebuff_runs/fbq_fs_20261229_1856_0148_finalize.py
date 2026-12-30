#!/usr/bin/env python3
"""FBQ-FS-20261229-1856-0148 finalize: compact JSON, ledger copy, markdown report.

Reads only compact results/evals JSONs inside the study work directory.
Checks the no-overwrite guard (target must not exist or be git-tracked).
"""
from __future__ import annotations

import json
import math
import shutil
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path("/workspace/master-betting")
FR = ROOT / "research" / "freebuff_runs"
WORK = FR / "fbq_fs_20261229_1856_0148_work"
EV = WORK / "evals"

STUDY = "FBQ-FS-20261229-1856-0148"
SLUG = "late_season_rest_and_locked_seed_starters"
JSON_OUT = FR / f"FBQ-FS-20261229-1856-0148_{SLUG}.json"
MD_OUT = FR / f"FBQ-FS-20261229-1856-0148_{SLUG}.md"
LEDGER_OUT = FR / "FBQ-FS-20261229-1856-0148_multiple_testing_ledger.csv"


def fnum(x, nd=2, pct=False, signed=False):
    if x is None or (isinstance(x, float) and (math.isnan(x) or math.isinf(x))):
        return "n/a"
    v = 100.0 * float(x) if pct else float(x)
    if signed:
        return f"{v:+.{nd}f}%" if pct else f"{v:+.{nd}f}"
    return f"{v:.{nd}f}%" if pct else f"{v:.{nd}f}"


def ci_pair(ci, nd=3, pct=False):
    if not ci or ci[0] is None or ci[1] is None:
        return "n/a"
    return f"[{fnum(ci[0], nd, pct, signed=True)}, {fnum(ci[1], nd, pct, signed=True)}]"


def main():
    for p in [JSON_OUT, MD_OUT, LEDGER_OUT]:
        if p.exists():
            raise SystemExit(f"NO-OVERWRITE GUARD: target already exists: {p}")

    r = json.loads((WORK / "results.json").read_text())
    ev = {m: json.loads((EV / f"eval_{m}.json").read_text())["metrics"] for m in ["glm", "lgbm", "nb"]}
    bl = {m: json.loads((EV / f"blind_result_{m}.json").read_text()) for m in ["glm", "lgbm", "nb"]}
    cov = json.loads((WORK / "inputs" / "coverage_audit.json").read_text())
    canon_sha = (WORK / "canonical_sha256.txt").read_text().strip() if (WORK / "canonical_sha256.txt").exists() else None

    shutil.copy2(WORK / "multiple_testing_ledger.csv", LEDGER_OUT)

    d = r["data"]
    fg = d["kalshi_coverage"]["f3_global"]
    m = r["mechanism"]
    looks = r["registered_looks"]["looks"]
    look_by = {x["look"]: x for x in looks}
    mt = r["multiple_testing"]
    mw = r["model_walkforward"]
    mla = r["market_line_adjustment"]
    live = r["live_2026"]

    # compact top-level JSON
    compact = {
        "study_id": STUDY,
        "title": r["title"],
        "focus_sport": "NFL",
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "data_cutoff_et": r["holdout_max"],
        "verdict": r["verdict"]["verdict"],
        "edge": r["verdict"]["edge"],
        "deployable": False,
        "harness_fee_formula": r["harness_fee_formula"],
        "verdict_block": r["verdict"],
        "data": d,
        "lock_states": r["lock_states"],
        "mechanism": m,
        "registered_looks": r["registered_looks"],
        "near_miss": r["near_miss"],
        "near_miss_inverse_rules": r["near_miss_inverse_rules"],
        "market_line_adjustment": mla,
        "price_matched_placebo": r["price_matched_placebo"],
        "model_walkforward": mw,
        "calibration": r["calibration"],
        "live_2026": live,
        "multiple_testing": mt,
        "guardrails": r["guardrails"],
        "frozen_evaluator": {k: {kk: v.get(kk) for kk in
                                 ["n", "hit_rate", "brier_model", "brier_market", "brier_skill_vs_market",
                                  "log_loss", "ece_10bin", "roi_pre_fee", "roi_post_fee",
                                  "roi_post_fee_boot95_row", "liquidity_default", "fee_series_default"]}
                             for k, v in ev.items()},
        "blind_recompute": {k: {kk: v.get(kk) for kk in
                                ["result", "reproduction_ok", "promotion_edge", "brier_skill_vs_market",
                                 "preds_sha256", "n_recomputed", "split"]}
                            for k, v in bl.items()},
        "canonical_oos_sha256": canon_sha,
    }
    JSON_OUT.write_text(json.dumps(compact, indent=2, allow_nan=False) + "\n")

    # ---------------------------------------------------------------- markdown
    L = []
    A = L.append
    A(f"# {STUDY} — NFL late-season rest and locked-seed starters: player prop hit rates, market line adjustment, open-to-close line movement, near-miss lines, and inverse side")
    A("")
    A("**Verdict: NO EDGE / NOT DEPLOYABLE** (`EDGE=false`, `deployable=false`; high confidence for NO EDGE).")
    A(f"**Study:** {STUDY} (independent refill replication with extensions; focus sport NFL).")
    A("**Date (PT):** 2026-12-29. **Data cutoff (ET):** 2026-12-26 for fitting. Research only: no bets/orders, no trading APIs, no SQLite/DB opened, no live model edits, no git commit/push. No existing git-tracked study report was overwritten.")
    A("")
    A("**Strongest counterargument first:** the core mechanism is real and large. In weeks 17–18, `seed_locked` starters lose "
      f"**{abs(m['shock_tests_vs_alive']['starter|seed_locked_vs_alive']['offense_pct_diff'])*100:.1f} pp** of snap share and "
      f"**{abs(m['shock_tests_vs_alive']['starter|seed_locked_vs_alive']['played_diff'])*100:.1f} pp** of played rate versus alive starters "
      f"(game-cluster 95% CI {ci_pair(m['shock_tests_vs_alive']['starter|seed_locked_vs_alive']['offense_pct_diff_ci95'], 3, True)}, p<0.001). "
      "Official-report Out/Doubtful starters did not play at all in W17–18 (mean snap share 0.000), unlike practice \"rest\" text. "
      "The broader testable prop cells point in the expected direction (`clinched_not_locked` starter-under: 58.3% hit, +7.9 pp vs fair, "
      "+4.3% post-fee ROI, n=120). But the core `seed_locked` class has only **4 prop legs** in 2023–2025 real-vig consensus "
      "(3 starter/backup/other legs in the registered cells: n=2 starter-under, n=1 backup-over, n=1 other-over), no cell survives "
      "Benjamini-Hochberg or the price-matched placebo, **official Out/Doubtful prop legs are absent (0 rows)** because books pull those lines, "
      "and walk-forward models do not beat the market. Near-miss losses are common (22.1% of legs) and the inverse side wins 100% of them "
      "by construction, but that is a post-game-selected mechanical diagnostic, not a tradable edge; every pregame-observable inverse rule "
      "loses after the real ask and taker fee.")
    A("")
    A("## 1. Data, coverage, and validation")
    A("")
    A(f"- **Schedules / lock states (2012–2026):** REG schedules from nflverse; pre-kickoff clinch / seed-lock / eliminated state built by scenario enumeration over remaining games in weeks 17–18 ({len(r['lock_states']['seed_locked_team_weeks'])} `seed_locked` team-weeks 2012–2026; {sum(r['lock_states']['nothing_to_play_by_season'].values())} `nothing_to_play` team-weeks; W18 exists only from 2021). Tiebreakers: win% + division% + conference% + point differential (approximate, not full NFL rules).")
    A(f"- **Snap/stat panel (2013–2026, strictly-prior features):** {d['panel_rows']:,} player-weeks (77 columns); {d['panel_w17_18_lock_rows_2013_2025']:,} W17–18 locked-state player-weeks with snap data. Roles come from strictly prior 5-week snap share (starter, backup, other). Added fields: official injury report status (`Out`/`Doubtful`/`Questionable`/DNP) and `official_out_or_doubtful`.")
    A(f"- **Historical prop lines (2023–2025):** real-vig `consensus_main` main lines from `research/feature_mart/prop_lines/sport=americanfootball_nfl/part-0.parquet` (median of ≥4 books, vig 1%–15%), joined to outcomes by ET `slate_date_et` and `game_id`; **{d['prop_legs_rows']:,} matched legs** ({', '.join(str(x) for x in d['prop_legs_seasons'])}; receptions {d['prop_legs_markets']['player_receptions']:,}; reception yards {d['prop_legs_markets']['player_reception_yds']:,}; rush yards {d['prop_legs_markets']['player_rush_yds']:,}). No `translated_main_fair` / synthetic-ask rows; 0 integer-line legs (pushes excluded).")
    A("- **Open-to-close line movement extension:** computed on events with ≥2 snapshot timestamps and ≥4 books at each snapshot; 204 of 857 W17–18 locked-state legs (1,791 legs overall) have an open-to-close line move (`close_line - open_line`).")
    A(f"- **W17–18 locked-state prop legs:** {d['prop_legs_w17_18_lock_rows']} legs in 2023–2025 real-vig consensus; `seed_locked` subset is tiny (**4 legs**; all 4 fell in the 35–70c band on both sides, giving 6 starter/backup/other side-rows).")
    A("- **Official report-status extension:** W17–18 locked-state prop legs had **0 Out/Doubtful rows** and 39 Questionable rows; 4 Questionable legs were clinched-not-locked starter-under in the 35–70c band. This confirms books withdraw lines for Out/Doubtful players.")
    A(f"- **Kalshi / F3 coverage audit (derived files only, read-only):** `quote_time_log` has {fg['n_snapshots']} snapshots and **{fg['n_et_dates']} ET dates** {fg['date_min']}..{fg['date_max']} with **{fg['matched_pregame_legs_rows']:,}** matched pregame leg rows (global 15+ dates / 23k+ legs gate = **{fg['f3_global_gate_15dates_23klegs']}**). NFL series seen are only KXNFLSPREAD ({fg['nfl_series_seen'].get('KXNFLSPREAD',0):,}), KXNFLTOTAL ({fg['nfl_series_seen'].get('KXNFLTOTAL',0):,}), KXNFLGAME ({fg['nfl_series_seen'].get('KXNFLGAME',0):,}); **Kalshi NFL prop rows in quote_time_log = {fg['nfl_prop_rows_in_quote_time_log']}**. `results.jsonl` has {cov['results_lines']:,} lines, {cov['results_total_settled']:,} settled, **{cov['results_dec2026_finalized']:,} finalized Dec-2026 rows over {len(cov['results_dec2026_settled_dates'])} dates**, and **{cov['results_kxnfl_settled']} settled KXNFL rows**. `snapshots.db` was not opened per the hard no-SQLite rule. NFL-prop F3 is **INCONCLUSIVE**; historical pricing uses real-vig consensus ask plus the exact Kalshi taker fee `ceil(7*p*(1-p))/100` as a conservative fee sensitivity (not a real Kalshi-ask claim).")
    A("- **Strict walk-forward splits:** season expanding window 2023 → 2024 and 2023–24 → 2025. Train/test game overlap = 0; all train kickoffs strictly before test kickoffs. Features are strictly prior (rolling stats use `shift(1)`; lock state uses only pre-week results; no future information). All joins use ET `slate_date_et` / `game_id`; no raw UTC slicing. Fitting data are dated ≤ 2026-12-26; 2026 week 17/18 context is descriptive only.")
    A("")
    A("## 2. Mechanism: snap share and stats collapse only for seed-locked starters")
    A("")
    A(f"Weeks 17–18, 2013–2025 (season baseline W10–16 starters mean snap share {m['season_baseline_w10_16_alive_starters']['mean_offense_pct_all']:.3f}, played rate {m['season_baseline_w10_16_alive_starters']['played_rate_all']:.3f}):")
    A("")
    A("| Lock class | Role | n | Mean snap share | Played rate | Share snap ≤50% |")
    A("|---|---|---:|---:|---:|---:|")
    for row in m["snap_table_w17_18_2013_2025"]:
        if row["role"] in ("starter", "backup", "other") and row["lockclass"] in ("seed_locked", "clinched_not_locked", "eliminated", "alive"):
            A(f"| {row['lockclass']} | {row['role']} | {row['n']:,} | {row['mean_offense_pct']:.3f} | {row['played_rate']:.3f} | {row['pct_snap_le_50']*100:.1f}% |")
    A("")
    sh = m["shock_tests_vs_alive"]["starter|seed_locked_vs_alive"]
    shb = m["shock_tests_vs_alive"]["starter|seed_locked_vs_w10_16_alive_baseline"]
    A(f"- Starter `seed_locked` vs `alive`: snap share difference **{sh['offense_pct_diff']*100:+.1f} pp** (95% CI {ci_pair(sh['offense_pct_diff_ci95'], 1, True)}, p={sh['offense_pct_p_two']:.4f}); played rate difference **{sh['played_diff']*100:+.1f} pp** (CI {ci_pair(sh['played_diff_ci95'], 1, True)}); vs W10–16 baseline snap share difference **{shb['offense_pct_diff']*100:+.1f} pp** (CI {ci_pair(shb['offense_pct_diff_ci95'], 1, True)}).")
    A("- **Starter stat collapse (`seed_locked` vs alive means; game-cluster 95% CI):**")
    for k, v in m["starter_stat_tests_seed_locked_vs_alive"].items():
        stat = k.split("|")[1]
        A(f"  - {stat}: {v['seed_locked_mean']:.2f} vs {v['alive_mean']:.2f} (diff {v['diff']:.2f}, CI {ci_pair(v['diff_ci95'], 2, False)}, p={v['p_two']:.4f}).")
    sl_snap = [x for x in m["snap_table_w17_18_2013_2025"] if x["lockclass"] == "seed_locked"]
    bk = next(x for x in sl_snap if x["role"] == "backup")
    ot = next(x for x in sl_snap if x["role"] == "other")
    st = next(x for x in sl_snap if x["role"] == "starter")
    A(f"- **Backup volume does not rise:** backup snap share on `seed_locked` teams is {bk['mean_offense_pct']:.3f} vs {next(x for x in m['snap_table_w17_18_2013_2025'] if x['lockclass']=='alive' and x['role']=='backup')['mean_offense_pct']:.3f} for alive (+{ (bk['mean_offense_pct']-next(x for x in m['snap_table_w17_18_2013_2025'] if x['lockclass']=='alive' and x['role']=='backup')['mean_offense_pct'])*100:.1f} pp). The deep-depth \"other\" role absorbs snaps: {next(x for x in m['snap_table_w17_18_2013_2025'] if x['lockclass']=='alive' and x['role']=='other')['mean_offense_pct']:.3f} → {ot['mean_offense_pct']:.3f}. This explains weak backup-over legs.")
    A("- **Rest flag caveat:** injury-report \"rest\" text exists in 2021–2025 and flags practice rest, not game-day inactive/Out. Official report status extension: among W17–18 `seed_locked` starters, Out/Doubtful rate is 17.4% (n=20/115), and those Out/Doubtful players had mean snap share 0.000 and played rate 0.000; Questionable rate is 3.5%, DNP 12.2%.")
    A("")
    A("## 3. Registered prop-leg hit rates vs market price, and extensions")
    A("")
    A("B1 = real-vig consensus close no-vig fair; ask = real-vig consensus ask (fee sensitivity shown post-fee with the exact Kalshi taker fee). Price band 35–70c. All 29 variants below are counted in the ledger (including 0-row and n<30 extension cells); min n for BH = 30.")
    A("")
    A("| Look | n | Hit | Fair | Ask | Hit−fair (pp) | ROI post-fee | Game-cluster 95% CI | BH q | Insuff. n |")
    A("|---|---:|---:|---:|---:|---:|---:|---|---:|---|")
    for x in looks:
        A(f"| {x['look']} | {x['n']} | {fnum(x.get('hit_rate'),3,pct=True)} | {fnum(x.get('mean_fair_B1'),3)} | {fnum(x.get('mean_price'),3)} | {fnum(x.get('hit_minus_fair_pp'),2,signed=True)} | {fnum(x.get('roi_post_fee_kalshi_sched'),2,pct=True,signed=True)} | {ci_pair(x.get('roi_post_fee_ci95_game'),3,True)} | {fnum(x.get('bh_q_roi'),3)} | {'Y' if x.get('insufficient_n') else 'N'} |")
    A("")
    A(f"- No registered look survives BH (min q = {r['registered_looks']['bh_summary']['min_q_roi']:.3f}; min hit-vs-fair q = {r['registered_looks']['bh_summary']['min_q_hit_fair']:.3f}). `clinched_not_locked_starter_under` (n=120, hit 58.3%, +7.9 pp vs fair, +4.3% post-fee ROI) has a game-cluster CI crossing zero and placebo p=0.339; `eliminated_backup_over` is negative (n=97, ROI −24.7%, placebo p=0.043 in the wrong direction).")
    A(f"- Extension cells: official Out/Doubtful looks have n=0 (books pull those lines); `clinched_not_locked_starter_under_questionable` n=4; open-to-close moved-down starter-under (`nothing_to_play`) n=18, hit 66.7%, ROI +16.2%, CI [−32.4%, +58.7%], insufficient n; flat/up n=73, ROI −2.5%, q=1.0. None are certifiable.")
    A("")
    A("## 4. Near-miss lines and their inverse side (diagnostic + pregame rule)")
    A("")
    A("Half-point lines: over-loss near-miss = `actual = line − 0.5`; under-loss near-miss = `actual = line + 0.5`. Pushes excluded in prep (0 integer-line legs). The inverse side at the same line wins 100% of near-miss rows by construction; these rows are selected after the final stat is known and are **diagnostics only**, excluded from EDGE claims and from the formal BH family.")
    A("")
    A("| Scope | n | Near-miss any | Over-loss near-miss | Under-loss near-miss | Inverse cond. n | Inverse cond. post-fee ROI |")
    A("|---|---:|---:|---:|---:|---:|---:|")
    show_nm = ["all_hist_2023_2025", "season_2023", "season_2024", "season_2025", "w17_18_locked_state_all",
               "market_player_receptions", "market_player_reception_yds", "market_player_rush_yds"]
    for key in show_nm:
        b = r["near_miss"]["diagnostic_blocks"].get(key)
        if not b or b.get("n", 0) == 0:
            continue
        A(f"| {key} | {b['n']:,} | {b['near_miss_share']*100:.2f}% | {fnum(b.get('over_loss_near_miss_share'),2,pct=True)} | {fnum(b.get('under_loss_near_miss_share'),2,pct=True)} | {b.get('inverse_conditional_n','n/a')} | {fnum(b.get('inverse_conditional_roi_post_fee'),2,pct=True,signed=True)} |")
    A("")
    A("**Pregame-observable inverse rule R1** (strictly prior played-game stat = today's line − 0.5 → bet under; = today's line + 0.5 → bet over; real ask; price band 0.10–0.90; cluster bootstrap):")
    A("")
    A("| Cell | n | Hit | B1 fair | Ask | Hit−fair (pp) | ROI post-fee | Game-cluster 95% CI | BH q |")
    A("|---|---:|---:|---:|---:|---:|---:|---|---:|")
    for x in r["near_miss_inverse_rules"]["cells"]:
        A(f"| {x['name']} | {x['n']} | {fnum(x.get('hit_rate'),3,pct=True)} | {fnum(x.get('mean_fair_B1'),3)} | {fnum(x.get('mean_price'),3)} | {fnum(x.get('hit_minus_fair_pp'),2,signed=True)} | {fnum(x.get('roi_post_fee_kalshi_sched'),2,pct=True,signed=True)} | {ci_pair(x.get('roi_post_fee_ci95_game'),3,True)} | {fnum(x.get('bh_q_roi'),3)} |")
    A("")
    A(f"- No inverse rule cell is BH-significant (min q = {r['near_miss_inverse_rules']['bh_summary']['min_q_roi']:.3f}). New extension slices (receptions n=124, rec_yds n=10, rush_yds n=2, backup-locked n=43, official-out n=0) are also negative/insignificant. The 100% inverse-conditional diagnostic must not be read as an exploitable signal.")
    A("")
    A("## 5. Market line adjustment and open-to-close line movement")
    A("")
    A("Consensus main line minus strictly-prior 5-week average of the same stat; negative = market already lowered the line relative to recent production.")
    A("")
    A("| Lock class | Role | n | Mean line−prior5 | 95% CI (game) | Share line ≥ prior |")
    A("|---|---|---:|---:|---|---:|")
    for x in mla["table_w17_18_2013_2025_seasons_2023_2025"]:
        A(f"| {x['lockclass']} | {x['role']} | {x['n']} | {x['mean_line_minus_prior']:+.2f} | {ci_pair(x['mean_ci95_game'],2,False)} | {x['share_line_ge_prior']*100:.1f}% |")
    A("")
    bg = mla["w10_16_alive_starter_baseline"]
    A(f"- W10–16 alive starter baseline: n={bg['n']:,}, mean line−prior5 {bg['mean_line_minus_prior']:+.2f}, share line≥prior {bg['share_line_ge_prior']*100:.1f}%. `seed_locked` starter legs (n=2) show mean {mla['test_starter_seed_locked_vs_alive_w17_18']['seed_locked_mean_line_minus_prior']:+.2f} vs alive {mla['test_starter_seed_locked_vs_alive_w17_18']['alive_mean_line_minus_prior']:+.2f}; insufficient N (<30), no test performed.")
    A("- **Open-to-close line movement extension** (events with ≥4 books at open and close; `line_move = close_line - open_line`, negative = line dropped):")
    A("")
    A("| Lock class | Role | n | Mean line move | Share moved down ≥0.5 | Share moved up ≥0.5 |")
    A("|---|---|---:|---:|---:|---:|")
    for x in mla["open_to_close_line_move"]:
        A(f"| {x['lockclass']} | {x['role']} | {x['n']} | {x['mean_line_move']:+.2f} | {x['share_moved_down']*100:.1f}% | {x['share_moved_up']*100:.1f}% |")
    A("")
    A(f"- Open-to-close test `seed_locked` vs alive starter: n={mla['test_starter_seed_locked_vs_alive_open_to_close']['n_seed_locked']} vs {mla['test_starter_seed_locked_vs_alive_open_to_close']['n_alive']}; mean move {mla['test_starter_seed_locked_vs_alive_open_to_close']['seed_locked_mean_line_move']:+.2f} vs {mla['test_starter_seed_locked_vs_alive_open_to_close']['alive_mean_line_move']:+.2f}; insufficient N (<30). The market already adjusts the line; no tradable residual is shown.")
    A("")
    A("## 6. Walk-forward models, calibration, and OOS results")
    A("")
    A("Platt-calibrated OOS probabilities (no raw probabilities). B1 = real-vig consensus close no-vig fair; B1 ask shown for fee context; B2 = Kalshi mid unavailable historically (0 Kalshi NFL prop rows in quote_time_log; 0 settled KXNFL outcomes). Features: line, strictly prior 5-week usage/stat averages, prior-game stat minus line, spread, total, week, rest flags, role, position, market, lock class, official report flags, open-to-close line move.")
    A("")
    A("| Scope | Model | OOS n | Brier model | Brier B1 fair | Brier B1 ask | Skill vs fair | ECE(10) | Cal slope |")
    A("|---|---|---:|---:|---:|---:|---:|---:|---:|")
    cal_rows = r["calibration"]["summary"]
    for mname in ["glm", "lgbm", "nb", "market_fair", "market_ask"]:
        for scope in ["w17_18", "all_legs"]:
            row = next((z for z in cal_rows if z["scope"] == scope and z["model"] == mname), None)
            if row is None:
                continue
            bm = row.get("brier")
            bfair = next((z["brier"] for z in cal_rows if z["scope"] == scope and z["model"] == "market_fair"), None)
            bask = next((z["brier"] for z in cal_rows if z["scope"] == scope and z["model"] == "market_ask"), None)
            skill = (1 - bm / bfair) if (bm is not None and bfair) else None
            A(f"| {'W17–18' if scope=='w17_18' else 'All legs'} | {mname} | {row['n']:,} | {fnum(bm,5)} | {fnum(bfair,5)} | {fnum(bask,5)} | {fnum(skill*100 if skill is not None else None,2,signed=True)}% | {fnum(row.get('ece_10bin'),4)} | {fnum(row.get('cal_slope_logit'),2)} |")
    A("")
    A("- Models do not beat the market close fair; NB2 is slightly better than the consensus ask on W17–18 (Brier 0.24881 vs ask 0.25071) but its ROI is still negative. Calibration slopes are well below 1 (shrunk predictions), ECE ≈ 0.053–0.054 on W17–18 vs market fair 0.041.")
    A("- OOS strategy looks on W17–18 (3 models × 3 strategies = 9 cells): no BH-significant look (min q=0.864). Best cells are small-n positive ROI (`hyp_side_edge5`: GLM n=33 ROI +12.5%, LGBM n=30 ROI +17.3%) with CIs crossing zero; all-sides edge5 is negative.")
    canon = mw["canonical_oos_slice"]
    A(f"- **Canonical OOS hypothesis slice (n={canon['n']} rows / {canon['n_games']} games / {canon['n_dates']} ET dates {canon['date_min']}..{canon['date_max']}, hit {canon['hit_rate']*100:.2f}%, mean ask {canon['mean_price']:.3f}):**")
    A("")
    A("| Model | n | Brier model | Brier market ask | Skill vs ask | ECE | ROI pre-fee | ROI post-fee [bootstrap 95%] | p(ROI≤0) | Blind gate |")
    A("|---|---:|---:|---:|---:|---:|---:|---|---:|---|")
    for mname, label in [("glm", "GLM"), ("lgbm", "LightGBM"), ("nb", "NB2 count")]:
        e = ev[mname]
        b = bl[mname]
        A(f"| {label} | {e['n']} | {fnum(e.get('brier_model'),5)} | {fnum(e.get('brier_market'),5)} | {fnum(e.get('brier_skill_vs_market')*100 if e.get('brier_skill_vs_market') is not None else None,2,signed=True)}% | {fnum(e.get('ece_10bin'),4)} | {fnum(e.get('roi_pre_fee'),2,pct=True,signed=True)} | {fnum(e.get('roi_post_fee'),2,pct=True,signed=True)} {ci_pair(e.get('roi_post_fee_boot95_row'),2,True)} | {fnum(e.get('p_roi_le0_row',1.0),3)} | {b.get('result')} / {b.get('split',{}).get('status')} |")
    A("")
    A(f"- **Frozen evaluator (`frozen_evaluator/1.0.1`):** all 3 canonical rows logged as `discard` to `experiment_log.jsonl`; label sanity OK; 0 unparseable dates. Canonical SHA-256: `{canon_sha}`.")
    A(f"- **Blind recompute (`blind_recompute.py`):** all 3 **`REPRO_OK_NO_EDGE`**, `reproduction_ok=true`, `promotion_edge=FAIL`, 0 numeric mismatches, split CLEAN (dates {canon['date_min']}..{canon['date_max']}).")
    A("- Raw canonical prediction parquet dumps (`canonical_oos_side_rows.parquet`, `oos_w17_18_legs.parquet`) were **deleted after frozen_evaluator and blind_recompute** per disk hygiene (not EDGE winners); canonical SHA-256 recorded in `fbq_fs_20261229_1856_0148_work/canonical_sha256.txt`.")
    A("")
    A("## 7. Live 2026 week 17/18 context (descriptive; not used for fitting)")
    A("")
    A("- Schedule on disk: W17 slate 2026-12-31..2027-01-04 (16 games); W18 slate 2027-01-10 (16 games). Run-date lock states use all completed W16 games through 2026-12-28; strict-cutoff lock states mask games dated after 2026-12-26.")
    A(f"- **Run-date 2026 lock counts:** {live['counts_2026']}.")
    A(f"- **Strict-cutoff (fitting rules) 2026 lock counts:** {live['counts_2026_strict_cutoff']}.")
    A(f"- **2026 W18 provisional `seed_locked` teams:** {[x['team'] for x in live['lock_2026_w18_provisional'] if x['seed_locked']]} (W17 unplayed, provisional; differs from the earlier 2026-12-28 snapshot as W16 completed).")
    A(f"- **Injuries 2026 W16 official report status counts (latest nflverse file):** {live.get('injuries_2026_wk16plus_status_counts')}.")
    A(f"- **Kalshi NFL prop asks on disk for 2026 W17/W18:** none (0 NFL prop rows in quote_time_log; `snapshots.db` not opened; 0 settled KXNFL outcomes). Live ladder snapshot is not available for NFL props.")
    A("")
    A("## 8. Leakage checks, multiplicity, and guardrails")
    A("")
    A("- **Leakage checks:** strictly prior rolling features (`shift(1)`); lock states from pre-week standings only; chronological season folds with zero shared game IDs and all train kickoffs < test kickoffs; pregame-only consensus lines (hours_before_commence ≥ 0); ET slate dates; holdout max 2026-12-26 for fitting; 2026 context descriptive only; 0 synthetic-ask rows; official report status from the injury report only (no game-day inactive leakage).")
    A(f"- **Multiple testing:** `multiple_testing_ledger.csv` has **{mt['ledger_rows_total']} rows** across {len(mt['by_family'])} families: {mt['by_family']}. **Formal family size = {mt['formal_family_size']}** (diagnostic and calibration rows listed with blank p and excluded from BH); global BH q ≤ 0.05 count = **{mt['bh_q_le_0_05']}**; min BH q = {fnum(mt['min_bh_q'],3)}; min Holm p = {fnum(mt['min_holm_p'],3)}. Every tested variant is counted (including 0-row and n<30 extension cells).")
    A("- **Guardrails:** no synthetic-ask ROI claim (real-vig consensus ask + Kalshi taker fee sensitivity only); no maker claim (taker/consensus only, so maker_fill_simulator not required); no SQLite opened; no bets/RFQs/trading APIs/secrets; no git commit/push; no existing git-tracked report overwritten.")
    A(f"- **F3 coverage:** quote_time_log global gate True ({fg['n_et_dates']} ET dates, {fg['matched_pregame_legs_rows']:,} matched pregame legs); NFL prop rows = {fg['nfl_prop_rows_in_quote_time_log']}; results.jsonl Dec-2026 finalized = {cov['results_dec2026_finalized']:,} over {len(cov['results_dec2026_settled_dates'])} dates; settled KXNFL = {cov['results_kxnfl_settled']}. NFL prop F3 is inconclusive; historical real-vig consensus is the pricing test.")
    A("")
    A("## 9. Limitations and next branch")
    A("")
    A("- The core `seed_locked` starter-under / backup-over leg class is nearly unobservable in historical player-prop markets (books pull resting/Out starter lines; only 4 `seed_locked` prop legs in 2023–2025 consensus, 0 Out/Doubtful prop legs). The mechanism is real, but prop-market mispricing cannot be certified from this data.")
    A("- Backup volume does not absorb the vacated snaps; deep-depth \"other\" does, but after the real ask and taker fee other-over is not profitable (`eliminated_other_over`: n=31, 32.3% hit, −40.7% post-fee ROI, CI [−74.6%, −1.1%]).")
    A("- Open-to-close line movement data are available for only 204 of 857 W17–18 locked legs and just 2 seed-locked starter legs, too thin to test the rest-shock line move directly; the broader direction is consistent with market adjustment.")
    A("- Near-miss inverse-conditional ROI is 100% by construction and post-game selected; pregame-observable inverse rules fail fees. No tradable near-miss edge.")
    A("- **Next branch:** capture live W17/W18 Kalshi NFL prop ladders (KXNFLRECYDS/KXNFLREC/KXNFLRSHYDS) plus official game-day inactive/Out rest news for 2026 W17 (slate Dec 31–Jan 4) and W18 (Jan 10), pre-register seed_locked starter-under / backup-over / deep-depth alt-line YES; alternatively test team-level locked-seed lines (spread/total) where real Kalshi asks exist, because player-prop markets already de-list resting starters.")
    A("")
    A("## 10. Artifacts and reproducibility")
    A("")
    A(f"- Report: `research/freebuff_runs/{MD_OUT.name}` (this file)")
    A(f"- Report JSON: `research/freebuff_runs/{JSON_OUT.name}`")
    A(f"- Multiple-testing ledger: `research/freebuff_runs/{LEDGER_OUT.name}` (also `research/freebuff_runs/fbq_fs_20261229_1856_0148_work/multiple_testing_ledger.csv`)")
    A("- Prep script: `research/freebuff_runs/fbq_fs_20261229_1856_0148_prep.py`")
    A("- Compute script: `research/freebuff_runs/fbq_fs_20261229_1856_0148_compute.py`")
    A("- Finalize script: `research/freebuff_runs/fbq_fs_20261229_1856_0148_finalize.py`")
    A("- Full results JSON: `research/freebuff_runs/fbq_fs_20261229_1856_0148_work/results.json`")
    A("- Calibration summary: `research/freebuff_runs/fbq_fs_20261229_1856_0148_work/calibration_summary.csv`")
    A("- Calibration bins: `research/freebuff_runs/fbq_fs_20261229_1856_0148_work/calibration_bins.csv`")
    A("- Frozen evaluator evals: `research/freebuff_runs/fbq_fs_20261229_1856_0148_work/evals/eval_glm.json`, `eval_lgbm.json`, `eval_nb.json`")
    A("- Blind recompute: `research/freebuff_runs/fbq_fs_20261229_1856_0148_work/evals/blind_result_glm.json`, `blind_result_lgbm.json`, `blind_result_nb.json`, claims `blind_claims_glm.json`, `blind_claims_lgbm.json`, `blind_claims_nb.json`")
    A("- Coverage audit: `research/freebuff_runs/fbq_fs_20261229_1856_0148_work/inputs/coverage_audit.json`")
    A("- Live 2026 context: `research/freebuff_runs/fbq_fs_20261229_1856_0148_work/inputs/live_2026_context.json`")
    A("- Run logs: `research/freebuff_runs/fbq_fs_20261229_1856_0148_work/prep.log`, `agent37_run.log`, `compute_stdout.log`")
    A("- Experiment log (append-only): `research/freebuff_runs/experiment_log.jsonl`")
    A("")
    A("**Disk hygiene:** raw nflverse downloads, intermediate study input parquets, Agent37 payload/output copies, and non-winner OOS prediction parquets (`oos_w17_18_legs.parquet`, `canonical_oos_side_rows.parquet`) were deleted after frozen_evaluator and blind_recompute finished (NO EDGE; no winner raw dumps kept). Shared input parquets were not modified or deleted. Existing git-tracked reports were not overwritten.")
    A("")
    MD_OUT.write_text("\n".join(L))
    print("WROTE", JSON_OUT.name, MD_OUT.name, LEDGER_OUT.name)


if __name__ == "__main__":
    main()
