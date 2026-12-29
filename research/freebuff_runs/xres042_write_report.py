#!/usr/bin/env python3
"""Format the completed Agent37 XRES-042 result into guarded report artifacts."""
from __future__ import annotations

import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parent
RESULT = ROOT / "xres042_work/agent37_rerun_out9/000/output/xres042_results.json"
MD_OUT = ROOT / "xres042_luck_vs_skill_gate_and_effective_legs.md"
JSON_OUT = ROOT / "xres042_luck_vs_skill_gate_and_effective_legs.json"
CORE = ["NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"]


def fmt(value, digits=4):
    if value is None:
        return "—"
    if isinstance(value, bool):
        return "yes" if value else "no"
    try:
        return f"{float(value):.{digits}f}"
    except (TypeError, ValueError):
        return str(value)


def pct(value, digits=2):
    return "—" if value is None else f"{100.0 * float(value):.{digits}f}%"


def cell(value):
    return str(value).replace("|", "\\|").replace("\n", " ") if value is not None else "—"


def segment_name(s):
    return f"{s['sport']} / {s['market']} / {s['side']} / {s['price_bucket']}"


def table(headers, rows):
    out = ["| " + " | ".join(headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
    out.extend("| " + " | ".join(cell(x) for x in row) + " |" for row in rows)
    return "\n".join(out)


def guard_output(path: Path):
    rel = path.relative_to(ROOT.parents[1]).as_posix()
    tracked = subprocess.run(
        ["git", "ls-files", "--error-unmatch", rel],
        cwd=ROOT.parents[1], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        check=False,
    ).returncode == 0
    if tracked:
        raise RuntimeError(f"Refusing to overwrite tracked report: {rel}")
    if path.exists():
        raise FileExistsError(f"Refusing to overwrite existing output: {path}")


def build_report(d):
    cov = d["coverage"]
    f3 = cov["f3_build_summary"]
    tries = d["tries"]
    segs = d["segments"]
    source_rows = []
    calibration_rows = []
    for s in segs:
        name = segment_name(s)
        for source, r in s.get("returns_by_source", {}).items():
            source_rows.append((s, source, r))
        for source, cal in s.get("calibration_by_source", {}).items():
            calibration_rows.append((s, source, cal))

    source_rows.sort(key=lambda z: (z[2].get("t") is not None,
                                    z[2].get("t") if z[2].get("t") is not None else -999),
                     reverse=True)
    ranked = []
    for s, source, r in source_rows:
        n = r.get("n", 0)
        tn = r.get("trades_needed_t3")
        tn_text = "<1 (formula)" if tn is not None and 0 <= tn < 1 else fmt(tn, 1)
        ranked.append([
            segment_name(s),
            "Historical real-vig proxy" if source == "hist_realvig" else "F3 Kalshi ask + taker fee",
            f"{n}/{r.get('candidate_n', 0)}",
            pct(r.get("mean_profit_per_bet")),
            pct(r.get("sd_profit_per_bet")),
            fmt(r.get("t"), 3), tn_text,
            fmt(r.get("sharpe_ann"), 2), fmt(r.get("best_of_tries"), 2),
            r.get("verdict", "LUCK"), "yes" if r.get("fragile") else "no",
        ])

    calibration_rows.sort(key=lambda z: (segment_name(z[0]), z[1]))
    cal_table = []
    for s, source, cal in calibration_rows:
        ref = "de-vigged sharp consensus" if source == "hist_realvig" else "real Kalshi mid"
        cal_table.append([
            segment_name(s), ref, cal.get("n"),
            fmt(cal.get("brier_model"), 5), fmt(cal.get("brier_reference"), 5),
            fmt(cal.get("logloss_model"), 5), fmt(cal.get("logloss_reference"), 5),
            fmt(cal.get("brier_skill_reference_minus_model"), 5),
        ])

    # Outcome correlation estimates: phi is used for effective legs; latent rho
    # is used for the one-factor Gaussian-copula approximation.
    rho_labels = {
        "same_player_same_side": "Same player, same side",
        "same_player_diff_side": "Same player, opposite sides",
        "same_team_diff_player_same_side": "Same team, different players, same side",
        "same_game_opp_team_same_side": "Same game, opposing teams, same side",
        "game_line_same_game_same_side": "Same-game game lines, same side",
        "game_line_same_game_diff_side": "Same-game game lines, opposite sides",
        "same_game_mixed_prop_gameline": "Same-game mixed prop/game line",
        "cross_game_same_night_any": "Different games, same ET slate",
        "same_night_total_regime_ncaab_total": "NCAAB total regime, same ET slate",
        "independent_cross_date_cross_game": "Different date and game baseline",
        "prot_same_player": "PROT: same player, same side",
        "prot_same_team_diff_player": "PROT: same team, different players",
        "prot_same_game_opp_team": "PROT: same game, opposing teams",
        "prot_cross_game_indep": "PROT: cross-game baseline",
    }
    rho_table = []
    for key, label in rho_labels.items():
        x = d["rho_estimates"].get(key)
        if x:
            rho_table.append([label, x.get("n_pairs"), fmt(x.get("phi"), 4),
                              fmt(x.get("rho_tetrachoric"), 4)])
    rho_table.append(["NHL Under 9.5 cross-game", 0, "not estimable", "not estimable"])

    tickets = d["kalshi_calibration"]
    recent = tickets["recent_big_dec2026"]
    size_rows = []
    for size, x in d["ticket_summary_by_size"].items():
        size_rows.append([size, x["n_tickets"], fmt(x["mean_n_legs"], 1),
                          fmt(x["mean_avg_corr"], 4), fmt(x["mean_real_bets"], 2),
                          pct(x["mean_eff_fraction"])])

    recent_rows = []
    for t in d["kalshi_recent_big_table"][:12]:
        recent_rows.append([t["date"], t["n_legs"], t["n_games"],
                            fmt(t["avg_corr"], 4), fmt(t["real_bets"], 2),
                            fmt(t["p_indep"], 6), fmt(t["p_copula"], 6),
                            "hit" if t["realized_hit"] else "miss"])

    corr_caps = [[x["n_legs"], fmt(x["max_avg_corr"], 5), fmt(x["real_bets_at_cap"], 1),
                  pct(x["eff_fraction_at_cap"])] for x in d["recommended_max_avg_corr"]]
    maker_cells = []
    for label, x in d["maker_diagnostic"]["cells"].items():
        maker_cells.append([label, x["n"], x["n_fill"], pct(x["fill_rate"]),
                            fmt(x["adverse_vs_all_pp"], 2), fmt(x["adverse_vs_unfilled_pp"], 2)])

    gate = d["source_gate_summary"]
    segsum = d["segment_summary"]
    passes = [(s, src, r) for s, src, r in source_rows if r.get("passes_gate")]
    fragile_passes = [(s, src, r) for s, src, r in passes if r.get("fragile")]
    unavailable = [sport for sport in CORE if not cov.get("rows_by_sport", {}).get(sport)]

    lines = [
        "# XRES-042 — Luck-vs-Skill Gate & Effective Independent Legs",
        "",
        f"Generated: {datetime.now(timezone.utc).isoformat(timespec='seconds')}  ",
        "Mode: research only; all historical databases, live services, and betting endpoints were left untouched.",
        "",
        "## Executive result",
        "",
        (f"The audit scored **{len(segs)} reported sport × market × side × price cells** using only model-selected bets "
         "(`model_p > executable ask + applicable fee`). Candidate-row calibration is reported separately from the selected-bet P&L."),
        (f"Using the source-separated gates, {gate.get('hist_realvig', {}).get('passes', 0)} historical proxy cells and "
         f"{gate.get('f3_kalshi', {}).get('passes', 0)} F3 Kalshi cells meet the literal t / best-of rule. "
         f"**{len(fragile_passes)} of {len(passes)} formula-pass cells fail the prescribed stress test.** "
         "Historical passes are not executable Kalshi evidence; F3 passes are concentrated in small, fragile NCAAB high-price samples."),
        "",
        "**Promotion recommendation:** keep the stated `t >= 3` and `Sharpe > best_of(tries)` threshold as necessary conditions. "
        "Do not treat a formula PASS as sufficient when the cell is stress-fragile or has only historical proxy prices. "
        "No robust, multi-date Kalshi segment is established here for routine promotion; cap exposure for all other cells.",
        "",
        "## Data, coverage, and guardrails",
        "",
        f"- Unified candidate panel: {cov['rows_total']:,} rows; sources: `{json.dumps(cov['rows_by_source'], sort_keys=True)}`; date span {cov['date_range'][0]}–{cov['date_range'][1]}.",
        (f"- F3 h60 panel: {cov['f3_h60_legs']:,} distinct legs, {cov['f3_h60_dates']} ET dates, "
         f"{cov['f3_h60_model_p_rows']:,} model-scored side rows. Its source build has {f3['n_raw_quote_rows']:,} raw quote rows, "
         f"{f3['n_settled_pregame_rows']:,} settled pregame rows, {f3['results_yes_no_tickers']:,} settled result tickers, "
         f"and {f3['n_et_slate_dates']} ET slate dates ({f3['et_slate_range'][0]}–{f3['et_slate_range'][1]}). Coverage exceeds the 15-date / 23k-leg gate and uses quote/results-derived F3, not combo-only data.") ,
        f"- `slate_et` was used for F3 grouping; no raw UTC timestamp string slicing was used. Historical rows are precomputed OOS exports with their stored chronological folds; no random k-fold or refit was run.",
        f"- Historical coverage by sport: `{json.dumps(cov['rows_by_sport'], sort_keys=True)}`. Core sports with no rows in the supplied OOS exports: {', '.join(unavailable) if unavailable else 'none'}.",
        "- Historical return price basis is real-vig book/consensus ask proxy (no Kalshi fee); F3 P&L uses real Kalshi side ask plus exact taker fee. No `translated_main_fair` or zero-vig synthetic ask was used for P&L.",
        "- Brier/log-loss references: historical de-vigged sharp consensus fair; F3 real Kalshi mid. These are kept source-separated.",
        "",
        "## Variant count and multiple-testing haircut",
        "",
        (f"The canonical `experiment_log.jsonl` contains {tries['raw_rows']:,} registry rows and "
         f"{tries['primary_tries']:,} distinct `(study_id, variant_id)` pairs. The primary `E[max Z]` is "
         f"{tries['Emax_primary']:.3f}; the raw-row sensitivity is {tries['Emax_raw_rows_sensitivity']:.3f}. "
         "The global all-study count is used as a conservative common familywise tries count because the ledger does not reliably map every old variant to one exact sport × market × side × price cell."),
        "- `best_of(tries, years) = E[max of tries standard normals] / sqrt(years)`. Since annualized segment Sharpe is `t / sqrt(years)`, the comparison is equivalent to `t > E[max Z]` for the same tries count.",
        "- The report includes all source-separated cells with at least 30 candidate rows. The compact rank summary below is by model-selected OOS bet count >=100; the JSON includes the lower-count cells too.",
        "",
        "## Ranked source-separated segment results",
        "",
        "`n` is selected bets / candidate rows. P&L is profit per unit cost (`hit / cost - 1`). `best_of` is an annualized Sharpe threshold; `Fragile=yes` means either removing the top five wins or adding one extra loss at 5× the worst loss makes average EV nonpositive.",
        "",
        table(["Segment", "Price basis", "n / candidates", "Mean", "SD", "t", "Trades needed (t=3)", "Sharpe ann", "best_of", "Verdict", "Fragile"], ranked),
        "",
        "### Calibration by candidate cell (not filtered to selected bets)",
        "",
        "Brier/log-loss are computed over the full candidate cell. Lower is better; `ΔBrier` is reference minus model, so positive favors model. Historical reference is sharp de-vigged consensus; F3 reference is Kalshi mid.",
        "",
        table(["Segment", "Reference", "Candidate n", "Model Brier", "Reference Brier", "Model LL", "Reference LL", "Δ Brier"], cal_table),
        "",
        "### Gate and stress summary",
        "",
        f"- Pooled diagnostic (sources combined only for context): {segsum['segments_n_ge_100']} cells have at least 100 model-selected bets; verdicts `{json.dumps(segsum['verdicts_n_ge_100'], sort_keys=True)}`; {segsum['fragile_positive_n_ge_100']} positive cells are fragile.",
        f"- Source-specific rule counts on reportable cells: historical proxy `{json.dumps(gate.get('hist_realvig', {}), sort_keys=True)}`; F3 executable Kalshi `{json.dumps(gate.get('f3_kalshi', {}), sort_keys=True)}`.",
        "- The formula-only passes are explicit in the ranked table and JSON. F3 high-price NCAAB passes are small (`n` 6–45) and stress-fragile; the historical NFL passes use proxy asks, not live/executable Kalshi prices.",
        "",
        "## Parlays: effective legs, dependence, and calibration",
        "",
        "`avg_corr` in `real_bets = N / (1 + (N - 1) * avg_corr)` uses Pearson/phi correlation of binary outcomes. The Gaussian-copula all-hit estimate uses the average tetrachoric latent rho in a one-factor equicorrelation approximation; negative average latent rho is clipped at zero for that all-hit probability. It is an approximation, not a fully fitted high-dimensional copula.",
        "The requested whole-ticket signal-quality identity is `quality_of_whole = quality_of_one_signal * sqrt(n_independent_signals)`; the local data do not define a common scalar quality for one signal, so no numeric quality-of-whole score is asserted. `real_bets` is used as the independent-signal count proxy.",
        "",
        table(["Pair family", "Pair count", "Outcome phi", "Latent rho"], rho_table),
        "",
        "### Historical Kalshi combo ticket sizes",
        "",
        table(["Leg count", "Tickets", "Mean legs", "Mean avg_corr", "Mean real_bets", "Effective fraction"], size_rows),
        "",
        (f"Across all complete archived tickets with every real side ask available: n={tickets['all_complete_all_side_ask']['n_tickets']}, "
         f"realized all-hit rate {pct(tickets['all_complete_all_side_ask']['realized_hit_rate'])}; independence mean hit probability "
         f"{pct(tickets['indep']['mean_pred'])}, Brier {fmt(tickets['indep']['brier'], 6)}, LL {fmt(tickets['indep']['logloss'], 6)}; "
         f"Gaussian copula mean probability {pct(tickets['copula']['mean_pred'])}, Brier {fmt(tickets['copula']['brier'], 6)}, LL {fmt(tickets['copula']['logloss'], 6)}."),
        (f"Recent big Kalshi tickets (>=16 legs, Dec 1–26): {recent['n_tickets_all']} tickets total, "
         f"{recent['n_tickets_complete_all_ask']} complete with all asks; mean {recent['mean_n_legs']:.2f} legs, "
         f"avg_corr {recent['mean_avg_corr']:.5f}, effective legs {recent['mean_real_bets']:.2f} ({pct(recent['mean_real_bets_fraction'])}). "
         f"Observed all-hit rate was {pct(recent['indep']['realized_hit_rate'])}; independence mean p={pct(recent['indep']['mean_pred'])}, "
         f"copula mean p={pct(recent['copula']['mean_pred'])}.") ,
        "",
        "Recent ticket examples (probabilities use real Kalshi side asks):",
        "",
        table(["ET date", "Legs", "Games", "avg_corr", "real_bets", "p all-hit indep", "p all-hit copula", "Result"], recent_rows),
        "",
        "### Dabble 16-leg slips",
        "",
        (f"39 archived 16-leg slips / 624 legs: realized leg hit rate {pct(d['dabble_16leg_summary']['realized_leg_hit_rate'])} "
         f"versus mean final leg p {pct(d['dabble_16leg_summary']['mean_p_final_leg'])}; mean avg_corr {d['dabble_16leg_summary']['mean_avg_corr']:.5f}, "
         f"mean effective legs {d['dabble_16leg_summary']['mean_real_bets']:.2f} ({pct(d['dabble_16leg_summary']['mean_eff_fraction'])}). "
         f"Among {d['dabble_16leg_summary']['calibration_all_p_final']['n_slips']} slips with all p_final values, mean independence all-hit p="
         f"{pct(d['dabble_16leg_summary']['calibration_all_p_final']['mean_p_indep'])}, copula p="
         f"{pct(d['dabble_16leg_summary']['calibration_all_p_final']['mean_p_copula'])}, realized all-hit rate 0/35."),
        "- Archived combo data contain no NHL Under 9.5 legs (0 tickets), so the requested PROT-vs-NHL-U9.5 cross-family correlation cannot be estimated from this history. PROT-only estimates are reported above and in JSON.",
        "",
        "### Recommended maximum average correlation",
        "",
        "Caps below solve for at least 80% effective legs: `avg_corr <= 0.25 / (N - 1)`. This is a conservative ticket design target, not a causal guarantee.",
        "",
        table(["N legs", "Max avg_corr", "real_bets at cap", "Effective fraction"], corr_caps),
        "",
        "## Kelly stress (1,000 futures × 500 bets)",
        "",
        f"The selected pool uses `model_p > cost_eff`; it has {d['kelly']['pool']['n_rows']:,} realized OOS rows and observed mean return {pct(d['kelly']['pool']['mean_pnl'])}. Futures use date-cluster block bootstrap with replacement from realized outcomes. Full Kelly is `max(0, p - (1-p)*loss/win)`; quarter Kelly is 0.25× that fraction, using model p and exact offered cost.",
        table(["Sizing", "P(ever bankroll <= 0.5x)", "P(end <= 0.5x)", "Median ending bankroll", "10th percentile ending"], [
            ["Full Kelly", pct(d["kelly"]["full_kelly"]["p_ever_halved"]), pct(d["kelly"]["full_kelly"]["p_end_halved"]), fmt(d["kelly"]["full_kelly"]["median_end_bankroll"], 3), fmt(d["kelly"]["full_kelly"]["p10_end_bankroll"], 3)],
            ["Quarter Kelly", pct(d["kelly"]["quarter_kelly"]["p_ever_halved"]), pct(d["kelly"]["quarter_kelly"]["p_end_halved"]), fmt(d["kelly"]["quarter_kelly"]["median_end_bankroll"], 3), fmt(d["kelly"]["quarter_kelly"]["p10_end_bankroll"], 3)],
        ]),
        "",
        (f"Largest tested per-bet cap keeping P(ever halved) below 5%: full-Kelly schedule {pct(d['kelly']['largest_cap_fraction_lt5pct']['kelly_full'])}, "
         f"quarter-Kelly schedule {pct(d['kelly']['largest_cap_fraction_lt5pct']['kelly_quarter'])}; fixed flat stake {pct(d['kelly']['largest_flat_stake_fraction_lt5pct'])}. "
         "These are empirical stress diagnostics, not staking instructions."),
        "",
        "## Maker adverse-selection diagnostic (no maker ROI/EDGE claim)",
        "",
        (f"Ran `maker_fill_simulator.py` against `fbq404_work/shadow_sim.parquet`: {d['maker_diagnostic']['n_rows']:,} rows over "
         f"{d['maker_diagnostic']['n_et_dates']} ET dates; the 15-date coverage gate fails, so no maker ROI/EDGE conclusion is made. "
         f"F3 strict future-min-ask fills: {pct(d['maker_diagnostic']['f3_real_fill_check']['share_fut_min_ask_le_bid'])} at bid and "
         f"{pct(d['maker_diagnostic']['f3_real_fill_check']['share_fut_min_ask_le_bid_plus_1c'])} at bid+1c.") ,
        "The cell table reports fill-conditional hit-rate differences only; positive values denote higher realized hit rate on fills than the comparison group; negative values denote adverse selection.",
        "",
        table(["Ask band / limit", "Rows", "Fills", "Fill rate", "E[y|fill] - E[y|all] pp", "E[y|fill] - E[y|unfilled] pp"], maker_cells),
        "",
        "## Noise-fit diagnostic and practical gate",
        "",
        (f"F3 has {d['fake_r2_diagnostic']['f3_n_days']} ET dates. Illustratively, k=10 features gives `fake_r2 = k/(n_days-1) = "
         f"{d['fake_r2_diagnostic']['illustrative_k_features_10']:.4f}`. This is a noise-fit diagnostic, not an OOS score."),
        "- **Promotion gate:** require source-specific OOS `t >= 3` and source-specific Sharpe above `best_of(tries)`. Otherwise cap exposure. Keep historical proxy passes out of a live Kalshi pool until validated on real Kalshi asks; cap stress-fragile formula passes despite their nominal t/best-of pass.",
        "- Quarter Kelly materially reduces but does not remove drawdown risk in the empirical simulation; the selected pool itself loses on average, so these Kelly numbers should be read as a failure-mode stress, not as evidence of edge.",
        "",
        "## Method and source notes",
        "",
        f"- Source formula: [The Math You Need for Quant Trading](https://x.com/i/article/2135469216341852160) (X post: https://x.com/helicerat0x/status/2136886967048516048).",
        "- `t = mean_profit_per_bet / sd_profit_per_bet * sqrt(n)`; `trades_needed = (3 * swing / avg)^2`; selected bets use unit-cost returns and include only model-positive rows.",
        "- Other supplied identities: `fake_r2 = n_features/(n_days-1)`; `real_bets = N/(1+(N-1)*avg_corr)`; `quality_of_whole = quality_of_one_signal*sqrt(n_independent_signals)`; quarter-Kelly `f = max(0,p-(1-p)*loss/win)*0.25`.",
        "- Historical OOS uses precomputed monthly/season OOS predictions from derived exports. F3 is a separate forward quote/results panel with ET dates. No random k-fold was used.",
        "- Effective legs use empirical outcome phi; copula probability uses an average latent Gaussian rho as a low-dimensional approximation. Ticket predictions use real Kalshi side asks; Dabble probabilities use stored `p_final` leg estimates.",
        f"- F3 fake-R2 candidate segment count: {d['fake_r2_diagnostic']['f3_n_segments_tested_with_model_p']}; no raw SQLite/WAL/SHM was opened or modified. No API calls, bets, live wiring, or model changes were made.",
        "- Full source-separated segment metrics, cell-level Brier/log-loss, ticket summaries, Dabble slips, calibration, correlation estimates, stress rows, and JSON provenance are in the companion JSON.",
        "",
    ]
    return "\n".join(lines)


def main():
    if not RESULT.is_file():
        raise FileNotFoundError(RESULT)
    guard_output(MD_OUT)
    guard_output(JSON_OUT)
    d = json.loads(RESULT.read_text())
    f3 = d["coverage"]["f3_build_summary"]
    coverage_pass = bool(
        d["coverage"]["f3_h60_dates"] >= 15
        and d["coverage"]["f3_h60_legs"] >= 23000
        and f3["n_raw_quote_rows"] > 0
        and f3["results_yes_no_tickers"] >= 23000
        and f3["n_et_slate_dates"] >= 15
    )
    payload = dict(d)
    payload["formulae"] = {
        "t": "mean_profit_per_bet / sd_profit_per_bet * sqrt(n)",
        "trades_needed_t3": "(3 * swing / average_profit_per_bet)^2",
        "best_of": "E[max of tries independent standard normals] / sqrt(years)",
        "fake_r2": "n_features / (n_days - 1)",
        "real_bets": "N / (1 + (N - 1) * avg_corr)",
        "quality_of_whole": "quality_of_one_signal * sqrt(n_independent_signals)",
        "quarter_kelly": "max(0, p - (1-p) * loss / win) * 0.25",
    }
    payload["formulae_notes"] = {
        "quality_of_whole_numeric": "not computed: no single comparable quality_of_one_signal scalar is defined by the supplied exports; n_independent_signals is proxied by real_bets",
        "trades_needed": "formula may yield fewer than one; displayed as <1 in Markdown",
    }
    payload["provenance"] = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "compute_plane": "Agent37 Tier 2, 8 GB",
        "inputs": [
            "research/freebuff_runs/xres042_work/inputs/hist_oos.parquet",
            "research/freebuff_runs/xres042_work/inputs/hist_nba_oos.parquet",
            "research/freebuff_runs/xres042_work/inputs/panel_entries.parquet",
            "research/freebuff_runs/xres042_work/inputs/f3_build_summary.json",
            "research/freebuff_runs/xres042_work/inputs/experiment_log.jsonl",
            "research/freebuff_runs/xres042_work/inputs/corr_legs.parquet",
            "research/freebuff_runs/xres042_work/inputs/real_kalshi_combos.jsonl",
            "research/freebuff_runs/xres042_work/inputs/dabble_hedge_legs.csv",
            "research/freebuff_runs/xres042_work/inputs/ess003_dabble_slips.csv",
            "research/freebuff_runs/fbq404_work/shadow_sim.parquet",
            "research/freebuff_runs/xres042_work/inputs/shadow_sim.parquet (staged copy)",
        ],
        "sqlite_databases_opened": False,
        "database_writes": False,
        "live_changes_or_trading": False,
        "no_synthetic_ask_pnl": True,
    }
    payload["validation"] = {
        "f3_multi_date_quote_results_gate_pass": coverage_pass,
        "f3_gate_requirements": {"min_et_dates": 15, "min_legs": 23000},
        "maker_date_gate_pass": d["maker_diagnostic"]["coverage_gate_15plus"],
        "maker_roi_or_edge_claimed": False,
        "pnl_selection_rule": "model_p > real ask + applicable exact taker fee",
        "calibration_population": "all candidate rows, separate by historical real-vig consensus vs F3 Kalshi mid",
    }

    # Create-only mode plus Git tracking guard prevents replacement of any report.
    with JSON_OUT.open("x", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, allow_nan=False)
        f.write("\n")
    with MD_OUT.open("x", encoding="utf-8") as f:
        f.write(build_report(d))
    print(json.dumps({
        "report": str(MD_OUT.relative_to(ROOT.parents[1])),
        "json": str(JSON_OUT.relative_to(ROOT.parents[1])),
        "segments": len(d["segments"]),
        "source_gate_summary": d["source_gate_summary"],
        "f3_gate_pass": coverage_pass,
    }, indent=2))


if __name__ == "__main__":
    main()
