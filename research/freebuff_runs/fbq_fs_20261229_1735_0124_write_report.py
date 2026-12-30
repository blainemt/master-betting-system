#!/usr/bin/env python3
"""Write the FBQ-FS-20261229-1735-0124 report (md), report JSON, and ledger CSV.

Reads compact outputs in fbq_fs_20261229_1735_0124_work/. No SQLite, no network.
Refuses to overwrite any git-tracked report file.
"""
import json
import os
import shutil
import subprocess

ROOT = "/workspace/master-betting"
STUDY = "FBQ-FS-20261229-1735-0124"
SLUG = "late_season_rest_and_locked_seed_starters"
RUN = "fbq_fs_20261229_1735_0124"
WORK = os.path.join(ROOT, "research/freebuff_runs", f"{RUN}_work")
OUT_MD = os.path.join(ROOT, "research/freebuff_runs", f"{RUN}_{SLUG}.md")
OUT_JSON = os.path.join(ROOT, "research/freebuff_runs", f"{RUN}_{SLUG}.json")
OUT_LEDGER = os.path.join(ROOT, "research/freebuff_runs", f"{RUN}_{SLUG}_ledger.csv")


def is_git_tracked(path):
    rel = os.path.relpath(path, ROOT)
    r = subprocess.run(["git", "-C", ROOT, "ls-files", "--error-unmatch", rel],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return r.returncode == 0


for p in (OUT_MD, OUT_JSON, OUT_LEDGER):
    if is_git_tracked(p):
        raise SystemExit(f"REFUSING to overwrite git-tracked file: {p}")

R = json.load(open(os.path.join(WORK, "results.json")))
EV = {m: json.load(open(os.path.join(WORK, "evals", f"eval_{m}.json")))
      for m in ("glm", "lgbm", "nb")}
BL = {m: json.load(open(os.path.join(WORK, "evals", f"blind_result_{m}.json")))
      for m in ("glm", "lgbm", "nb")}
LIVE_CTX = json.load(open(os.path.join(WORK, "inputs", "live_2026_context.json")))


def f(x, d=3):
    return "n/a" if x is None else f"{x:.{d}f}"


def pct(x, d=1):
    return "n/a" if x is None else f"{100.0 * x:.{d}f}%"


def pp(x, d=1):
    return "n/a" if x is None else f"{x:+.{d}f}"


def ci(c, pct_fmt=False):
    if not c or c[0] is None or c[1] is None:
        return "n/a"
    if pct_fmt:
        return f"[{100.0 * c[0]:+.1f}%, {100.0 * c[1]:+.1f}%]"
    return f"[{c[0]:+.2f}, {c[1]:+.2f}]"


L = []
w = L.append

w(f"# {STUDY} — NFL late-season rest and locked-seed starters: player prop hit rates, market line adjustment, near-miss lines, and inverse side")
w("")
w("**Verdict: NO EDGE / NOT DEPLOYABLE** (EDGE=false, deployable=false; high confidence for NO EDGE).")
w(f"**Date:** 2026-12-29 (queued PT 17:35). **Holdout max for fitting:** 2026-12-26. **Focus sport:** NFL.")
w("Research only: no bets/orders, no trading APIs, no SQLite opened (master.db, pm.db, snapshots.db and WAL/SHM untouched), no live model edits, no git commit/push. This run is an independent rebuild and extension of the NFL locked-seed starter-rest question with a new study ID; it does not overwrite earlier studies (2026-12-28 0028, 2026-12-29 1353-0076).")
w("")
w("**Strongest counterargument first:** the mechanism is real and large. In weeks 17–18, `seed_locked` starters lose "
  "**35.9 pp** of snap share and **31.0 pp** of played rate versus alive starters (game-cluster p<0.001; baseline W10–16 starter snap share 0.689), "
  "with large drops in receptions (−1.24), targets (−1.88), receiving yards (−16.7), rushing yards (−10.8), carries (−2.14), "
  "passing yards (−21.5) and anytime TD (−0.091). The official injury-report `Out` flag is an exact absence marker (Out starters play 0 snaps) "
  "and confirms these players are removed from the game-day roster. But the testable prop cells do not survive multiple testing or the "
  "price-matched placebo, and the core `seed_locked` class has only **4 prop legs** in 2023–2025 real-vig consensus main lines (6 side-rows "
  "in the 35–70c band). Official `Out` players have **0 prop legs**: books pull the lines before listing. Walk-forward models do not beat "
  "the market price. The broader `clinched_not_locked` / `eliminated` / `alive` cells are null after BH, and auxiliary real-vig alt-line "
  "cells are also non-significant (nothing_to_play starter-under n=936, ROI −7.6%, CI [−19.4%, +4.5%]; backup-over n=451, ROI −17.6%, "
  "CI [−29.6%, −5.3%], wrong direction).")

w("")
w("## 1. Data, coverage, and fixed splits")
w("")
d = R["data"]
w(f"- **Schedules / lock states (2012–2026):** REG games from nflverse schedules (`games.parquet`); pre-kickoff clinch / seed-lock / eliminated state built by "
  f"scenario enumeration over remaining games in weeks 17–18 ({R['lock_states']['seasons_lock_states'][0]}–{R['lock_states']['seasons_lock_states'][1]}). "
  f"Lock states: nothing_to_play={R['lock_states']['nothing_to_play_by_season'] and sum(R['lock_states']['nothing_to_play_by_season'].values())} team-weeks, "
  f"seed_locked={len(R['lock_states']['seed_locked_team_weeks'])}. Week 18 exists only from 2021; 2012–2020 had 17 weeks. "
  "Tiebreakers: win% + division% + conference% + point differential (approximate NFL rules, not full league tiebreakers).")
w(f"- **Snap/stat panel ({d['panel_seasons'][0]}–{d['panel_seasons'][1]}, strictly-prior features):** **{d['panel_rows']:,}** player-weeks; "
  f"{d['panel_w17_18_lock_rows_2013_2025']:,} W17–18 locked-state player-weeks with snap data. Weekly stats/snaps cover all seasons 2013–2026 "
  "(2019 included from the `stats_player` release). Roles come from strictly prior 5-week snap share (starter, backup, other).")
w(f"- **Historical prop lines (2023–2025):** real-vig `consensus_main` main lines from `research/feature_mart/prop_lines/sport=americanfootball_nfl/part-0.parquet` "
  f"(median of ≥4 books, vig 1%–15%), joined to outcomes by ET `slate_date_et` and `game_id`; **{d['prop_legs_rows']:,} matched legs** "
  f"(2023: 4,007; 2024: 3,865; 2025: 3,865; receptions {d['prop_legs_markets']['player_receptions']:,}; reception yards {d['prop_legs_markets']['player_reception_yds']:,}; "
  f"rush yards {d['prop_legs_markets']['player_rush_yds']:,}). No `translated_main_fair` / synthetic-ask rows. Pushes excluded; half-point lines.")
w(f"- **W17–18 locked-state prop legs:** {d['prop_legs_w17_18_lock_rows']} legs in 2023–2025 real-vig consensus main lines; "
  "`seed_locked` subset is tiny (4 legs: 2 starter, 1 backup, 1 other; all 4 fell in the 35–70c band on both sides, giving 8 side-rows). "
  "**Official `Out` prop legs: 0** — the market removes lines for ruled-out players; `out_or_rest` prop legs = 40 (all from practice-rest text).")
w("- **Auxiliary alt-line panel (real-vig book asks):** `research/freebuff_runs/fbq834_work/nfl_panel.parquet` (book_2023_2025; ask > fair on 100% of rows; "
  "over/under decimal implied probs sum > 1; 30,667 rows, 2 markets: reception yards 20,769 and rush yards 9,898; main 9,927, high 11,057, low 9,683; "
  "W17–18 locked-state rows 2,381; seed_locked starter rows 5). Used only as an auxiliary near-miss / inverse power check and sensitivity; not mixed into main claims.")
cov = d["kalshi_coverage"]
fg = cov["f3_global"]
w(f"- **Kalshi / F3 coverage audit (derived files only, read-only):** `quote_time_log` has {fg['n_snapshots']} snapshot files and "
  f"**{fg['n_et_dates']} ET dates** {fg['date_min']}..{fg['date_max']} with **{fg['matched_pregame_legs_rows']:,}** matched pregame leg rows "
  f"(global 15+ dates / 23k+ legs gate = **{fg['f3_global_gate_15dates_23klegs']}**). NFL series seen are only "
  f"{fg['nfl_series_seen']}; **Kalshi NFL prop rows in quote_time_log = 0**. `results.jsonl` has {cov['results_lines']:,} lines, "
  f"{cov['results_total_settled']:,} settled, **{cov['results_dec2026_finalized']:,} finalized Dec-2026 rows over {len(cov['results_dec2026_settled_dates'])} settled dates**, "
  f"and **0 settled KXNFL rows**. `snapshots.db` was not opened per the hard no-SQLite rule. NFL-prop F3 is therefore **INCONCLUSIVE**; "
  "historical pricing uses real-vig book consensus ask plus the exact Kalshi taker fee `ceil(7*p*(1-p))/100` as a conservative fee sensitivity (not a real Kalshi-ask claim).")
w("- **Strict walk-forward splits:** season expanding window 2023 → 2024 and 2023–24 → 2025. Train/test game overlap = 0; all train kickoffs strictly "
  "before test kickoffs. Features are strictly prior (rolling stats use `shift(1)`; lock state uses only pre-week results; no future information). "
  "All joins use ET `slate_date_et` / `game_id`; no raw UTC slicing. Fitting data are dated ≤ 2026-12-26; 2026 week 17/18 context is descriptive only "
  "and uses the schedule snapshot on the run date.")

w("")
w("## 2. Mechanism: snap share and stats collapse only for seed-locked starters")
w("")
snap_rows = R["mechanism"]["snap_table_w17_18_2013_2025"]
base = R["mechanism"]["season_baseline_w10_16_alive_starters"]
w(f"Weeks 17–18, 2013–2025 (season baseline: W10–16 starters mean snap share {base['mean_offense_pct_alive']:.3f}, "
  f"played rate {base['played_rate_all']:.3f}):")
w("")
w("| Lock class | Starter n | Starter snap share | Starter played | Starter snap ≤50% | Backup n | Backup snap share | Other snap share |")
w("|---|---:|---:|---:|---:|---:|---:|---:|")
for lc in ["seed_locked", "clinched_not_locked", "eliminated", "alive"]:
    def row(role):
        for r in snap_rows:
            if r["role"] == role and r["lockclass"] == lc:
                return r
        return None
    s = row("starter"); b = row("backup"); o = row("other")
    if not s:
        continue
    w(f"| {lc} | {s['n']:,} | {'**' if lc == 'seed_locked' else ''}{s['mean_offense_pct']:.3f}{'**' if lc == 'seed_locked' else ''} | "
      f"{s['played_rate']:.3f} | {100.0 * s['pct_snap_le_50']:.1f}% | {b['n'] if b else 0:,} | "
      f"{b['mean_offense_pct'] if b else float('nan'):.3f} | {o['mean_offense_pct'] if o else float('nan'):.3f} |")
w("")
st = R["mechanism"]["shock_tests_vs_alive"]
sl = st["starter|seed_locked_vs_alive"]
bb = st["starter|seed_locked_vs_w10_16_alive_baseline"]
bk = st["backup|seed_locked_vs_alive"]
w(f"- Starter `seed_locked` vs `alive`: snap share difference **{100.0 * sl['offense_pct_diff']:+.1f} pp** "
  f"(game-cluster 95% CI {ci(sl['offense_pct_diff_ci95'], True)}, p<0.001); vs W10–16 baseline **{100.0 * bb['offense_pct_diff']:+.1f} pp** "
  f"(CI {ci(bb['offense_pct_diff_ci95'], True)}). Played rate difference {100.0 * sl['played_diff']:+.1f} pp "
  f"(CI {ci(sl['played_diff_ci95'], True)}).")
w(f"- **Backup volume does not rise:** backup snap share {100.0 * bk['offense_pct_diff']:+.1f} pp "
  f"(CI {ci(bk['offense_pct_diff_ci95'], True)}, p={bk['offense_pct_p_two']:.3f}), and backup played rate falls "
  f"{100.0 * bk['played_diff']:+.1f} pp (p={bk['played_p_two']:.3f}). The deep-depth \"other\" role absorbs the snaps: "
  "0.091 → 0.245. This is why backup-over legs miss and why deep-depth other-over was a pre-registered extension (it also misses; see §3).")
stt = R["mechanism"]["starter_stat_tests_seed_locked_vs_alive"]
parts = []
for c in ["receptions", "targets", "receiving_yards", "rushing_yards", "carries", "passing_yards", "anytime_td"]:
    v = stt[f"starter|{c}|seed_locked_vs_alive"]
    parts.append(f"{c} {v['seed_locked_mean']:.2f} vs {v['alive_mean']:.2f} ({v['diff']:+.2f} {ci(v['diff_ci95'])})")
w("- Starter stat collapse (`seed_locked` vs `alive` means; game-cluster 95% CI): " + "; ".join(parts) + ".")
w("- **Official Out vs rest text:** `out_flag` (report_status Out, available 2013–2025) is an exact absence marker: Out starters play 0% snaps "
  "(seed_locked n=3, nothing_to_play other n=49, alive n=19 in 2021–2025). `rest_flag` (injury-report text containing \"rest\") is practice rest "
  "and does not identify the locked-seed rest shock (seed_locked starters with rest_flag=1 still average 0.102 snaps in 2021–2025 vs 0.248 without). "
  "`out_or_rest_flag` combines both: seed_locked starters flagged 1 have 0.102 snaps / 33.3% played (n=9) vs 0.248 / 54.9% (n=51); "
  "nothing_to_play_other flagged 1 have 0.283 / 36.9% (n=84) vs 0.650 / 88.9% (n=897). Timing (`date_modified` report hours before kickoff) is only available 2021–2024.")
seas = R["mechanism"]["seed_locked_starter_by_season"]
w("- Expanding-window walk-forward predicts the tiny per-season `seed_locked` mean poorly (mean absolute error "
  f"{R['mechanism']['expanding_walk_forward_snap']['mean_abs_error_pred_vs_obs_seed_locked_snap']:.3f}), because each season has only 5–20 `seed_locked` starter rows.")

w("")
w("## 3. Registered prop-leg looks (31 looks, BH family)")
w("")
w("W17–18, 2023–2025 real-vig consensus main-line ask in 0.35–0.70 band. Hypothesis legs: starter-under and backup-over; extensions add deep-depth "
  "other-over, starter-under conditional on the market line at/above the strictly-prior 5-week average (`line_minus_prior >= 0`), and new "
  "official Out / rest-or-out / late-Out-news cells. Fee-adjusted ROI uses exact Kalshi taker fee schedule on the consensus ask (sensitivity, not a real Kalshi ask). "
  "Game-cluster bootstrap; n<30 flagged insufficient and given p_bh=1.0. Price-matched placebo permutes the lock/rest label within market × price-bin strata (1,000 permutations).")
w("")
w("| Look | n | Games | Hit | B1 fair | Ask | Hit−fair (pp) | ROI post-fee | Game-cluster 95% CI | p (ROI≤0) | BH q |")
w("|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|")
for x in R["registered_looks"]["looks"]:
    if x["n"] == 0:
        w(f"| {x['look']} | 0 | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | 1.00 |")
        continue
    w(f"| {x['look']} | {x['n']} | {x.get('n_games', 0)} | {f(x.get('hit_rate'))} | {f(x.get('mean_fair_B1'))} | "
      f"{f(x.get('mean_price'))} | {pp(x.get('hit_minus_fair_pp'))} | {pct(x.get('roi_post_fee_kalshi_sched'))} | "
      f"{ci(x.get('roi_post_fee_ci95_game'), True)} | {f(x.get('p_for_bh'))} | {f(x.get('bh_q_roi'), 2)} |")
w("")
w("- No registered cell survives BH (min q=1.0). `eliminated_backup_over` and `eliminated_other_over` are negative (wrong direction), "
  "with placebo p=0.043 and p=0.101 respectively. `out_or_rest_backup_over` is also negative (n=11, ROI −70.2%, placebo p=0.049).")
w("- **Official Out prop coverage is zero:** `official_out_*` and `late_out_news_*` cells have n=0 because no official-Out player has a prop leg; "
  "`late_news_any_*` and `out_or_rest_*` cells therefore reduce to the practice-rest legs (n=25 starter-under, n=11 backup-over), both negative. "
  "Books effectively de-list ruled-out players.")
w("- The core `seed_locked` class has only 4 prop legs total in 2023–2025 consensus (Puka Nacua W18 2025 reception yds/receptions; Nelson Agholor W18 2023 "
  "reception yds; Tyler Huntley W18 2023 rush yds). Books effectively de-list resting-seed starters, leaving no statistical power to certify the mechanism in props.")
w("- **Market line adjustment diagnostic (table below, §3b):** the market already lowers starter lines relative to prior 5-week production for eliminated (−1.96) "
  "and alive (−1.85) starters; the seed_locked starter mean is −21.6 but n=2 in one game, so no test is performed. Conditioning starter-under on "
  "`line_minus_prior >= 0` does not produce a BH or placebo-significant edge (best pooled cell n=156, ROI +4.2%, CI crosses 0, q=1.0; "
  "the subset where the line already dropped ≥1 point has n=110, ROI −9.2%).")

w("")
w("### 3b. Market line adjustment (descriptive mechanism diagnostic)")
w("")
w("Consensus main line minus strictly-prior 5-week average stat, W17–18 2023–2025 (negative = market already lowered the line relative to recent production). "
  f"Baseline W10–16 all starters (no lock state): n={R['market_line_adjustment']['w10_16_alive_starter_baseline']['n']:,}, "
  f"mean {R['market_line_adjustment']['w10_16_alive_starter_baseline']['mean_line_minus_prior']:.2f}, "
  f"median {R['market_line_adjustment']['w10_16_alive_starter_baseline']['median_line_minus_prior']:.2f}, "
  f"share ≥0 = {100.0 * R['market_line_adjustment']['w10_16_alive_starter_baseline']['share_line_ge_prior']:.1f}%. "
  "`seed_locked` starter n=2 is insufficient for inference.")
w("")
w("| Lock class | Role | n | Mean line−prior5 | Game-cluster 95% CI | Median | Share ≥0 | Mean line |")
w("|---|---|---:|---:|---|---:|---:|---:|")
for x in R["market_line_adjustment"]["table_w17_18_2013_2025_seasons_2023_2025"]:
    w(f"| {x['lockclass']} | {x['role']} | {x['n']} | {x['mean_line_minus_prior']:+.2f} | {ci(x['mean_ci95_game'])} | "
      f"{x['median_line_minus_prior']:+.2f} | {100.0 * x['share_line_ge_prior']:.1f}% | {x['mean_line']:.2f} |")

w("")
w("### 3c. Auxiliary real-vig alt-line extension (main + high + low lines)")
w("")
alt = R["alt_lines_extension"]
asum = alt["summary"]
w(f"- Alt-line panel: {asum['n_rows']:,} rows, {asum['n_games']} games, {asum['n_rows_by_alt_dir']}; W17–18 locked-state rows "
  f"{asum['n_w17_18_lock_rows']:,} ({asum['n_w17_18_lock_rows_by_alt_dir']}); seed_locked starter rows {asum['seed_locked_starter_rows']}, "
  f"backup {asum['seed_locked_backup_rows']}, other {asum['seed_locked_other_rows']}; ask>fair on {100.0 * asum['where_ask_gt_fair']:.1f}% of rows "
  f"(real vig; books ≥4 on {100.0 * asum['books_ge4_share']:.1f}%).")
w("")
w("| Alt-line look | n | Games | Hit | Ask | ROI post-fee | Game-cluster 95% CI |")
w("|---|---:|---:|---:|---:|---:|---|")
for x in alt["registered_looks"]:
    if x["n"] == 0:
        w(f"| {x['look']} | 0 | 0 | n/a | n/a | n/a | n/a |")
        continue
    w(f"| {x['look']} | {x['n']} | {x.get('n_games', 0)} | {f(x.get('hit_rate'))} | {f(x.get('mean_price'))} | "
      f"{pct(x.get('roi_post_fee_kalshi_sched'))} | {ci(x.get('roi_post_fee_ci95_game'), True)} |")
w("")
w("- Auxiliary alt-line hypothesis cells are also null/negative: `alt_nothing_to_play_starter_under` n=936, hit 51.0%, ROI −7.6% (CI [−19.4%, +4.5%]); "
  "`alt_nothing_to_play_backup_over` n=451, hit 45.5%, ROI −17.6% (CI [−29.6%, −5.3%]); `alt_seed_locked_starter_under` n=5 (one game, degenerate). "
  "The alt-line panel adds only 5 seed_locked starter legs, so it does not resolve the core sample-size limitation.")

w("")
w("## 4. Near-miss lines and inverse side (diagnostic + pregame rule)")
w("")
w("Half-point lines: near-miss loss = `actual = line − 0.5` (`y=0`) or `actual = line + 0.5` (`y=1`). Pushes are excluded in prep. "
  "The inverse side at the same line wins 100% of near-miss rows by construction; these rows are selected after the final stat is known and are "
  "**diagnostics only**, excluded from EDGE claims and from the formal BH family.")
w("")
w("| Scope | n | Near-miss any | Over-loss near-miss | Under-loss near-miss | Inverse cond. n | Mean inverse ask | Inverse cond. post-fee ROI |")
w("|---|---:|---:|---:|---:|---:|---:|---:|")
nm = R["near_miss"]["diagnostic_blocks"]
for key, label in [("all_hist_2023_2025", "all_hist_2023_2025"), ("season_2023", "season_2023"), ("season_2024", "season_2024"),
                   ("season_2025", "season_2025"), ("w17_18_locked_state_all", "W17–18 locked-state all"),
                   ("alt_all_hist_2023_2025", "alt_all_hist_2023_2025"), ("alt_dir_main", "alt_dir_main"),
                   ("alt_dir_high", "alt_dir_high"), ("alt_dir_low", "alt_dir_low"),
                   ("alt_w17_18_locked_state_all", "alt_W17–18 locked-state all")]:
    v = nm.get(key)
    if not v:
        continue
    w(f"| {label} | {v['n']:,} | {'**' if key == 'all_hist_2023_2025' else ''}{100.0 * v['near_miss_share']:.2f}%{'**' if key == 'all_hist_2023_2025' else ''} | "
      f"{100.0 * v['over_loss_near_miss_share']:.2f}% | {100.0 * v['under_loss_near_miss_share']:.2f}% | "
      f"{v.get('inverse_conditional_n', 0):,} | {f(v.get('mean_inverse_ask'))} | {'**' if key == 'all_hist_2023_2025' else ''}"
      f"{pct(v.get('inverse_conditional_roi_post_fee'), 2)}{'**' if key == 'all_hist_2023_2025' else ''} |")
w("")
w(f"- By market near-miss share (main lines): receptions **{100.0 * nm['market_player_receptions']['near_miss_share']:.2f}%** "
  f"(n={nm['market_player_receptions']['n']:,}), reception yards {100.0 * nm['market_player_reception_yds']['near_miss_share']:.2f}% "
  f"(n={nm['market_player_reception_yds']['n']:,}), rush yards {100.0 * nm['market_player_rush_yds']['near_miss_share']:.2f}% "
  f"(n={nm['market_player_rush_yds']['n']:,}). Alt-line near-miss share is lower ({100.0 * nm['alt_all_hist_2023_2025']['near_miss_share']:.2f}% overall), "
  "as expected for wider-spaced ladders.")
w("- **Pregame-observable inverse rule R1** (strictly prior played-game stat = today's line − 0.5 → bet under; = today's line + 0.5 → bet over; real ask; "
  "price band 0.10–0.90; cluster bootstrap):")
w("")
w("| Cell | n | Hit | B1 fair | Ask | Hit−fair (pp) | ROI post-fee | Game-cluster 95% CI | BH q |")
w("|---|---:|---:|---:|---:|---:|---:|---|---:|")
for x in R["near_miss_inverse_rules"]["cells"]:
    if x["n"] == 0:
        w(f"| {x['name']} | 0 | n/a | n/a | n/a | n/a | n/a | n/a | 1.00 |")
        continue
    w(f"| {x['name']} | {x['n']} | {f(x.get('hit_rate'))} | {f(x.get('mean_fair_B1'))} | {f(x.get('mean_price'))} | "
      f"{pp(x.get('hit_minus_fair_pp'))} | {pct(x.get('roi_post_fee_kalshi_sched'))} | {ci(x.get('roi_post_fee_ci95_game'), True)} | "
      f"{f(x.get('bh_q_roi'), 2)} |")
w("")
w("- The raw inverse tilt is small and the ask premium plus taker fee absorbs it; no inverse rule cell is BH-significant (min q=1.0). "
  "The 100% inverse-conditional diagnostic must not be read as an exploitable signal. The alt-line inverse sensitivity cells are also non-significant "
  "(e.g., alt W17–18 starter-locked n=53, hit 60.4%, ROI +7.5%, q=1.0).")

w("")
w("## 5. Walk-forward models, calibration, and OOS results")
w("")
w("Platt-calibrated OOS probabilities (no raw probabilities). B1 = real-vig consensus close no-vig fair; B1 ask shown for fee context; "
  "B2 = Kalshi mid unavailable historically (0 Kalshi NFL prop rows in quote_time_log; 0 settled KXNFL outcomes). Features: line, strictly prior "
  "5-week usage/stat averages, prior-game stat minus line, spread, total, week, rest flags (including official Out / late-news flags), role, position, market, lock class.")
w("")
w("| Scope | Model | OOS n | Brier model | Brier B1 fair | Brier B1 ask | Skill vs fair | ECE(10) | Cal slope |")
w("|---|---|---:|---:|---:|---:|---:|---:|---:|")
cal = {}
import csv
with open(os.path.join(WORK, "calibration_summary.csv")) as fh:
    for row in csv.DictReader(fh):
        cal[(row["scope"], row["model"])] = row
mw = R["model_walkforward"]
for scope, tag in [("W17–18", "w17_18"), ("All legs", "all_legs")]:
    for mlabel, mkey, calname in [("GLM", "p_glm", "glm"), ("LightGBM", "p_lgbm", "lgbm"), ("NB2 count", "p_nb", "nb")]:
        blk = mw.get(mkey, {}).get(tag, {})
        cs = cal.get((tag.replace("w17_18", "w17_18").replace("all_legs", "all_legs"), calname), {})
        w(f"| {scope} | {mlabel} | {blk.get('n', 0):,} | {f(blk.get('brier_model'), 5)} | {f(blk.get('brier_B1_fair'), 5)} | "
          f"{f(blk.get('brier_B1_ask'), 5)} | {pct(blk.get('brier_skill_vs_B1_fair'))} | {f(blk.get('ece_model'), 4)} | "
          f"{f(float(cs.get('cal_slope_logit')) if cs.get('cal_slope_logit') else None, 2)} |")
w("")
w("- Models do not beat the market close fair; ECE ≈ 0.051–0.054 on W17–18 vs market fair 0.041. GLM and NB2 calibration slopes are far below 1 (shrunk predictions); the LightGBM W17–18 slope 1.03 is noise on small n (all-legs slope 0.32).")
mlooks = mw.get("oos_strategy_looks", [])
w(f"- OOS strategy looks on W17–18 (3 models × 3 strategies = {len(mlooks)} cells): no BH-significant look (min q="
  f"{min([x.get('bh_q_roi', 1.0) for x in mlooks] or [1.0]):.2f}).")
for x in mlooks:
    w(f"  - {x['look']}: n={x['n']}, hit={f(x.get('hit_rate'))}, ROI={pct(x.get('roi_post_fee_kalshi_sched'))}, "
      f"CI={ci(x.get('roi_post_fee_ci95_game'), True)}, p={f(x.get('p_for_bh'), 3)}, q={f(x.get('bh_q_roi'), 2)}")
w("")
cs0 = mw.get("canonical_oos_slice", {})
w(f"- **Frozen evaluator + blind gate (canonical OOS hypothesis slice, n={cs0.get('n')} rows / {cs0.get('n_games')} games / "
  f"{cs0.get('n_dates')} ET dates {cs0.get('date_min')}..{cs0.get('date_max')}):** hit {pct(cs0.get('hit_rate'), 2)}, "
  f"mean ask {f(cs0.get('mean_price'))}. Per model:")
for mlabel, mkey in [("GLM", "glm"), ("LightGBM", "lgbm"), ("NB2 count", "nb")]:
    em = EV[mkey]["metrics"]
    bl = BL[mkey]
    w(f"  - {mlabel}: Brier model {f(em.get('brier_model'), 5)} vs market ask {f(em.get('brier_market'), 5)} "
      f"(skill {pct(em.get('brier_skill_vs_market'))}); pre-fee ROI {pct(em.get('roi_pre_fee'), 2)}, post-fee ROI **{pct(em.get('roi_post_fee'), 2)}**, "
      f"game-cluster 95% CI {ci(em.get('roi_post_fee_boot95_cluster') or em.get('roi_post_fee_boot95_game'), True)}, ECE {f(em.get('ece_10bin'), 4)}; "
      f"blind recompute **{bl['result']}**, promotion_edge **{bl['promotion_edge']}**.")
w("  - Three discard rows logged to `research/freebuff_runs/experiment_log.jsonl` (`oos_hyp_side_glm`, `oos_hyp_side_lgbm`, `oos_hyp_side_nb`).")

w("")
w("## 6. Live 2026 week 17/18 context (descriptive; not used for fitting)")
w("")
w("- Schedule data on disk: W16 slate 2026-12-24..2026-12-28 (includes games after the 2026-12-26 fitting cutoff); "
  "W17 slate 2026-12-31..2027-01-04 (16 games); W18 slate 2027-01-10 (16 games).")
w(f"- 2026 W17 pre-kickoff lock classes (run-date schedule snapshot): {R['live_2026']['counts_2026']} team-weeks. "
  "2026 W18 lock classes are provisional because W17 games are unplayed: 3 `seed_locked` (BUF, CIN, SF), 8 `clinched_not_locked`, "
  "16 eliminated, 5 alive (CLE, NE, PIT, NYG, WAS). Live context only, not fitting.")
w(f"- 2026 injury reports through W16+: rest flags {LIVE_CTX.get('injury_rest_flags_2026_wk16plus')}, "
  f"official Out flags {LIVE_CTX.get('injury_out_flags_2026_wk16plus')} (includes practice/other players; no 2026 W17/W18 reports yet).")
w("- No Kalshi NFL prop asks exist on disk for 2026 W17/W18 (0 NFL prop rows in quote_time_log; `snapshots.db` not opened; 0 settled KXNFL outcomes).")

w("")
w("## 7. Leakage checks, multiplicity, and guardrails")
w("")
w("- **Leakage checks:** strictly prior rolling features (`shift(1)`); lock states from pre-week standings only; chronological season folds with "
  "zero shared game IDs and all train kickoffs < test kickoffs; pregame-only consensus lines (hours_before_commence ≥ 0); ET slate dates; "
  "holdout max 2026-12-26 for fitting; 2026 context descriptive only; 0 synthetic-ask rows. Official-Out / late-news flags use only injury-report "
  "status and report timestamps before kickoff (no post-game information).")
mt = R["multiple_testing"]
w(f"- **Multiple testing:** `multiple_testing_ledger.csv` has **{mt['ledger_rows_total']} rows** across {len(mt['by_family'])} families: "
  f"{mt['by_family'].get('registered_prop_look', 0)} registered prop looks, {mt['by_family'].get('price_matched_placebo', 0)} price-matched placebo tests, "
  f"{mt['by_family'].get('near_miss_inverse_pregame_rule', 0)} near-miss inverse pregame rule cells, "
  f"{mt['by_family'].get('walk_forward_model_strategy', 0)} walk-forward model strategy cells, "
  f"{mt['by_family'].get('walk_forward_model_calibration', 0)} model calibration/Brier rows, "
  f"{mt['by_family'].get('near_miss_diagnostic', 0)} near-miss diagnostic blocks, "
  f"{mt['by_family'].get('market_line_adjustment_diagnostic', 0)} market-line adjustment diagnostic rows, and "
  f"{mt['by_family'].get('alt_line_extension', 0)} auxiliary alt-line extension cells. "
  f"**Formal family size = {mt['formal_family_size']}** (diagnostic and calibration rows listed with blank p and excluded from BH); "
  f"global BH q ≤ 0.05 count = **{mt['bh_q_le_0_05']}**; min BH q = {f(mt['min_bh_q'], 2)}, min Holm p = {f(mt['min_holm_p'], 2)}. "
  "Every tested variant is counted (including 0-row and n<30 extension cells).")
w("- **Guardrails:** no synthetic-ask ROI claim (real-vig consensus ask + Kalshi taker fee sensitivity only); no maker claim "
  "(taker/consensus only, so maker fill simulator not required); no SQLite opened; no bets/RFQs/trading APIs/secrets; no git commit/push.")
w(f"- **F3 coverage:** quote_time_log global gate {fg['f3_global_gate_15dates_23klegs']} ({fg['n_et_dates']} ET dates, "
  f"{fg['matched_pregame_legs_rows']:,} matched pregame legs); NFL prop rows = {fg['nfl_prop_rows_in_quote_time_log']}; "
  f"results.jsonl Dec-2026 finalized = {cov['results_dec2026_finalized']:,} over {len(cov['results_dec2026_settled_dates'])} dates; "
  f"settled KXNFL = {cov['results_kxnfl_settled']}. NFL prop F3 is inconclusive; historical real-vig consensus is the pricing test.")

w("")
w("## 8. Limitations and next branch")
w("")
w("- The core `seed_locked` starter-under / backup-over leg class is nearly unobservable in historical player-prop markets (books pull resting-starter lines; "
  "only 4 `seed_locked` prop legs in 2023–2025 main-line consensus, 5 starter rows in the alt-line panel). The mechanism is real, but prop-market "
  "mispricing cannot be certified from this data. Official `Out` players have zero prop legs for the same reason.")
w("- Backup volume does not absorb the vacated snaps; deep-depth \"other\" does, but after the real ask and taker fee other-over is not profitable "
  "(`eliminated_other_over` is strongly negative). Rest-text flags are practice rest, not game-day inactive; official Out is game-day absence but "
  "lines are already removed.")
w("- Near-miss inverse-conditional ROI is 100% by construction and post-game selected; pregame-observable inverse rules fail fees. No tradable near-miss edge "
  "(main lines and auxiliary alt lines both fail).")
w("- **Next branch:** capture live W17/W18 Kalshi NFL prop ladders (KXNFLRECYDS/KXNFLREC/KXNFLRSHYDS) plus official game-day inactive/Out rest news for "
  "2026 W17 (Dec 31–Jan 4) and W18 (Jan 10), pre-register seed_locked starter-under / backup-over / deep-depth alt-line YES; alternatively test team-level "
  "locked-seed lines (spread/total) where real asks exist, since player-prop markets already de-list resting starters.")

w("")
w("## 9. Artifacts")
w("")
w(f"- Report: `research/freebuff_runs/{RUN}_{SLUG}.md`")
w(f"- Report JSON: `research/freebuff_runs/{RUN}_{SLUG}.json`")
w(f"- Multiple-testing ledger: `research/freebuff_runs/{RUN}_{SLUG}_ledger.csv` (also `research/freebuff_runs/{RUN}_work/multiple_testing_ledger.csv`)")
w(f"- Prep script: `research/freebuff_runs/{RUN}_prep.py`")
w(f"- Compute script: `research/freebuff_runs/{RUN}_compute.py`")
w(f"- Full results JSON: `research/freebuff_runs/{RUN}_work/results.json`")
w(f"- Calibration summary: `research/freebuff_runs/{RUN}_work/calibration_summary.csv`")
w(f"- Calibration bins: `research/freebuff_runs/{RUN}_work/calibration_bins.csv`")
w(f"- Frozen evaluator evals: `research/freebuff_runs/{RUN}_work/evals/eval_glm.json`, `eval_lgbm.json`, `eval_nb.json`")
w(f"- Blind recompute: `research/freebuff_runs/{RUN}_work/evals/blind_result_glm.json`, `blind_result_lgbm.json`, `blind_result_nb.json`, "
  "claims `blind_claims_glm.json`, `blind_claims_lgbm.json`, `blind_claims_nb.json`")
w(f"- Coverage audit: `research/freebuff_runs/{RUN}_work/inputs/coverage_audit.json`")
w(f"- Live 2026 context: `research/freebuff_runs/{RUN}_work/inputs/live_2026_context.json`")
w(f"- Run logs: `research/freebuff_runs/{RUN}_work/prep.log`, `agent37_run.log`, `compute_stdout.log`")
w("- Experiment log (append-only): `research/freebuff_runs/experiment_log.jsonl`")
w("")
w("**Disk hygiene:** raw nflverse downloads, intermediate study input parquets, Agent37 payload/output copies, and non-winner OOS prediction parquets "
  "were deleted after frozen_evaluator and blind_recompute finished (NO EDGE; no winner raw dumps kept). Shared input parquets were not modified or deleted. "
  "Existing git-tracked reports were not overwritten.")

md = "\n".join(L) + "\n"
with open(OUT_MD, "w") as fh:
    fh.write(md)
shutil.copyfile(os.path.join(WORK, "results.json"), OUT_JSON)
shutil.copyfile(os.path.join(WORK, "multiple_testing_ledger.csv"), OUT_LEDGER)
print(f"wrote {OUT_MD} ({len(md)} chars)")
print(f"wrote {OUT_JSON}")
print(f"wrote {OUT_LEDGER}")
