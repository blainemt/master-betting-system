from pathlib import Path
import re

HERE = Path("/workspace/master-betting/research/freebuff_runs")
parent = HERE / "fbq855_feat_nba_coach_garbage_time_pull_margin_bench_props.py"
out = HERE / "fbq894_feat_nba_q1_two_foul_bench_tendency.py"
txt = parent.read_text()

# 1. splice PBP + feature map block
start = txt.index("# ===========================================================================\n# 1. PBP parsing")
end = txt.index("# ===========================================================================\n# 3. Historical panel")
pbp_block = (HERE / "fbq894_work" / "pbp_block.py").read_text()
txt = txt[:start] + pbp_block + "\n" + txt[end:]

# 2. identifiers
txt = txt.replace("FBQ855", "FBQ894").replace("fbq855", "fbq894").replace("FBQ-855", "FBQ-894")
txt = txt.replace("COACH", "FOUL")
txt = txt.replace("fbq894_feat_nba_coach_garbage_time_pull_margin_bench_props", "fbq894_feat_nba_q1_two_foul_bench_tendency")

# 3. constants
txt = txt.replace('STUDY = "FBQ894"', 'STUDY = "FBQ894"')
txt = txt.replace('SEED = 8552026', 'SEED = 8942026')
txt = txt.replace('F3_TRAIN_END = "2026-12-12"', 'F3_TRAIN_END = "2026-12-10"')
txt = txt.replace('F3_TEST_START = "2026-12-13"', 'F3_TEST_START = "2026-12-11"')
txt = txt.replace('F3_TEST_END = "2026-12-26"', 'F3_TEST_END = "2026-12-31"')
txt = txt.replace('PBP_TEAM_CACHE = WORK / "pbp_team_games.parquet"', 'PBP_TEAM_CACHE = WORK / "pbp_q1_foul_team.parquet"')
txt = txt.replace('PBP_PLAYER_CACHE = WORK / "pbp_player_games.parquet"', 'PBP_PLAYER_CACHE = WORK / "pbp_q1_foul_player.parquet"')
txt = txt.replace('PBP_BUILD_HELPER = WORK / "build_pbp_pull.py"', 'PBP_BUILD_HELPER = WORK / "none.py"')
txt = txt.replace("fbq894_work", "fbq894_work")

# 4. feature lists
old_feats_start = txt.index("FOUL_FEATS = [")
old_feats_end = txt.index("TEAM_FULL2AB = {")
new_feats = '''FOUL_FEATS = [
    "f_bench_rate_dev", "f_reach2_dev", "f_bench2_dev", "f_starter_foul_rate_dev",
    "f_first_foul_early_dev", "f_bench_elapsed_dev", "f_draw_fouls_dev",
    "p_q1_fouls_dev", "p_q1_reach2_dev", "p_q1_bench2_dev", "p_q1_min_dev",
    "f_bench_x_pfoul", "f_bench_x_preach", "f_bench_x_pfoul_x_blow",
    "f_reach_x_pfoul", "f_firstfoul_x_pfoul", "f_bench_x_pfoul_x_close",
    "f_bench_x_pbench2", "f_draw_x_pfoul",
]
CANDIDATES = {
    "U_bench_rate": ["f_bench_rate_dev"],
    "U_player_fouls": ["p_q1_fouls_dev"],
    "U_bench_x_pfoul": ["f_bench_x_pfoul"],
    "U_bench_x_preach": ["f_bench_x_preach"],
    "U_bench_x_preach_x_blow": ["f_bench_x_pfoul_x_blow"],
    "U_reach_x_pfoul": ["f_reach_x_pfoul"],
    "U_earlyfoul_x_pfoul": ["f_firstfoul_x_pfoul"],
    "U_bench_x_pfoul_x_close": ["f_bench_x_pfoul_x_close"],
    "U_bench_x_pbench2": ["f_bench_x_pbench2"],
    "U_player_preach": ["p_q1_reach2_dev"],
    "U_draw_x_pfoul": ["f_draw_x_pfoul"],
    "U_b2b_x_blow": ["b2b_x_blow"],
    "U_player_sens_x_blow": ["blowout_sens_x_blow"],
}
MODEL_FEATS = {"BASE": BASE_FEATS, "FOUL": BASE_FEATS + FOUL_FEATS}
for _k, _v in CANDIDATES.items():
    MODEL_FEATS[_k] = BASE_FEATS + _v

'''
txt = txt[:old_feats_start] + new_feats + txt[old_feats_end:]

# 5. replace persistence function
p0 = txt.index("def coach_persistence_table(")
p1 = txt.index("# ===========================================================================\n# 6. Persistence, gates, placebo and reporting")
pers = '''def foul_persistence_table(pbp_team: pd.DataFrame, pbp_player: pd.DataFrame):
    rows = []
    for (s, tm), g in pbp_team.groupby(["season", "team"]):
        sr = float(g["q1_starter_reach2"].sum())
        sb = float(g["q1_starter_bench2"].sum())
        rows.append(dict(
            season=s, team=tm, n_games=int(len(g)),
            raw_two_foul_bench_rate=(sb / sr) if sr > 0 else np.nan,
            raw_reach2_pg=float(g["q1_starter_reach2"].mean()),
            raw_starter_foul_rate=float(pd.to_numeric(g["q1_starter_foul_rate36"], errors="coerce").mean()),
            raw_first_foul_elapsed=float(pd.to_numeric(g["q1_first_foul_elapsed_min"], errors="coerce").mean()),
            raw_draw_fouls_pg=float(g["q1_opp_fouls"].mean()),
        ))
    tbl = pd.DataFrame(rows)
    prow = []
    for (s, pid), g in pbp_player.groupby(["season", "pid"]):
        if len(g) < 5:
            continue
        prow.append(dict(
            season=s, pid=pid, n=len(g),
            player_q1_fouls_pg=float(g["q1_fouls"].mean()),
            player_reach2_rate=float(g["q1_reach2"].mean()),
        ))
    ptbl = pd.DataFrame(prow)
    pairs = [("2023-24", "2024-25"), ("2024-25", "2025-26"), ("2025-26", "2026-27")]
    corrs = {}
    for metric in ["raw_two_foul_bench_rate", "raw_reach2_pg", "raw_starter_foul_rate", "raw_first_foul_elapsed", "raw_draw_fouls_pg"]:
        d = {}
        for a, b in pairs:
            xa = tbl[tbl["season"] == a].set_index("team")[metric]
            xb = tbl[tbl["season"] == b].set_index("team")[metric]
            j = pd.concat([xa, xb], axis=1).dropna()
            d[f"{a}_{b}"] = float(j.iloc[:, 0].corr(j.iloc[:, 1])) if len(j) >= 8 else np.nan
        v = tbl[tbl["season"] == "2025-26"][metric]
        d["sd_2025-26"] = float(v.std()) if v.notna().sum() > 1 else np.nan
        corrs[metric] = d
    for metric in ["player_q1_fouls_pg", "player_reach2_rate"]:
        d = {}
        for a, b in pairs:
            xa = ptbl[ptbl["season"] == a].set_index("pid")[metric]
            xb = ptbl[ptbl["season"] == b].set_index("pid")[metric]
            j = pd.concat([xa, xb], axis=1).dropna()
            d[f"{a}_{b}"] = float(j.iloc[:, 0].corr(j.iloc[:, 1])) if len(j) >= 20 else np.nan
        v = ptbl[ptbl["season"] == "2025-26"][metric]
        d["sd_2025-26"] = float(v.std()) if v.notna().sum() > 1 else np.nan
        corrs[metric] = d
    return tbl, corrs


'''
txt = txt[:p0] + pers + txt[p1:]

# 6. main calls
txt = txt.replace("pbp_team, pbp_player = load_pbp(pf)", "pbp_team, pbp_player = load_pbp(pf)")
txt = txt.replace("pers_tbl, pers_corrs = coach_persistence_table(pbp_team)", "pers_tbl, pers_corrs = foul_persistence_table(pbp_team, pbp_player)")
txt = txt.replace('coach_map_prev = build_coach_map(pbp_team, ["2025-26"])', 'coach_map_prev = build_foul_team_map(pbp_team, ["2025-26"])')
txt = txt.replace('player_map_prev = build_player_map(pbp_player, ["2025-26"])', 'player_map_prev = build_foul_player_map(pbp_player, ["2025-26"])')
txt = txt.replace('"pull_event_coverage": float(pbp_team["n_starters_pulled"].gt(0).mean()),', '"foul_event_coverage": float(pbp_team["any_q1_foul"].gt(0).mean()),\n        "bench2_event_coverage": float((pbp_team["q1_starter_reach2"] > 0).mean()),\n        "bench_rate_overall": float(pbp_team["q1_starter_bench2"].sum() / max(1.0, pbp_team["q1_starter_reach2"].sum())),')
txt = txt.replace('"coach_persistence": {"corrs": pers_corrs, "table": pers_tbl.to_dict("records") if len(pers_tbl) else []},',
                  '"foul_persistence": {"corrs": pers_corrs, "table": pers_tbl.to_dict("records") if len(pers_tbl) else []},')

# 7. rename report/title/notes strings
txt = txt.replace("Coach-Specific Garbage-Time Pull Margin from PBP -> Starter UNDER & Bench OVER Prop Tails",
                  "Q1 Two-Foul Bench Tendency from PBP -> Starter UNDER & Bench OVER Prop Tails")
txt = txt.replace("## Coach Pull-Margin Persistence (PBP raw, team-season)",
                  "## Q1 Two-Foul Bench Persistence (PBP raw, team-season and player-season)")
# report var
txt = txt.replace('res["coach_persistence"]["corrs"]', 'res["foul_persistence"]["corrs"]')
txt = txt.replace('"team sd 2025-26"', '"sd 2025-26"')
txt = txt.replace("PBP coach-pull extraction (read-only local PBP)", "PBP Q1 two-foul bench extraction (read-only local PBP)")
txt = txt.replace("pull-event coverage={fmt(res['pbp_cov']['pull_event_coverage'],3)};",
                  "Q1 foul-event coverage={fmt(res['pbp_cov']['foul_event_coverage'],3)}; two-foul reach coverage={fmt(res['pbp_cov']['bench2_event_coverage'],3)}; overall two-foul bench rate={fmt(res['pbp_cov']['bench_rate_overall'],3)};")
txt = txt.replace('`margin_q3` matches `pbp_team.pkl` exactly on 2025-26 (r=1.000, mean abs diff=0.0).', 'PBP foul events deduplicated by player+clock within Q1; margin_q3 carried for prior-season blowout-sensitivity context.')
txt = txt.replace("**Coach identity limitation:** no head-coach names exist in local PBP/box JSON; the coach is proxied by the team-coach regime (team identity, EB-shrunk), same limitation as FBQ-590/715/788. Coach changes mid-season are not separately identified.",
                  "**Coach identity limitation:** no head-coach names exist in local PBP/box JSON; two-foul bench tendency is a team-coach regime proxy (team identity, EB-shrunk, same limitation as FBQ-590/715/788). Mid-season coach changes are not separately identified.")
txt = txt.replace("no maker-ROI claim (taker only, no shadow-fill claim)", "no maker-ROI claim (taker only, no shadow-fill claim)")
txt = txt.replace("Head-coach names are absent locally; coach effects are team-coach regime proxies. Mid-season coach changes are not isolated.",
                  "Head-coach names are absent locally; two-foul bench tendency is a team-coach regime proxy (team identity, EB-shrunk). Mid-season coach changes are not isolated.")
txt = txt.replace("F3 B1_market_close is available only for sharp close props from Dec 16 onward; {g['f3_test_b1close_matched_rows']}/{g['f3_test_primary_rows']} primary test-window rows match (Dec 13-15 have no sharp close rows and use Kalshi mid only).",
                  "F3 B1_market_close is available only for sharp close props from Dec 16 onward; {g['f3_test_b1close_matched_rows']}/{g['f3_test_primary_rows']} primary test-window rows match (earlier Dec dates have no sharp close rows and use Kalshi mid only).")
txt = txt.replace("F3 test window Dec 13-26 contains {g['f3_test_min_et_dates']}-{g['f3_test_max_et_dates']} ET dates with main-line MR-80 prop rows in the four cells (14 calendar days max), below the 15-ET-date EDGE requirement; therefore no EDGE can be certified in this window regardless of ROI.",
                  "F3 test window {F3_TEST_START}..{F3_TEST_END} contains {g['f3_test_min_et_dates']}-{g['f3_test_max_et_dates']} ET dates with main-line MR-80 prop rows in the four cells; if below 15 ET dates, no EDGE can be certified regardless of ROI.")
txt = txt.replace("PBP 2026-27 raw summaries run through Dec 25; Dec 26 prior-season coach map uses 2025-26 only (strictly prior-season feature map). No head-coach labels were used.",
                  "PBP 2026-27 raw summaries run through Dec 25; F3 prior-season feature map uses 2025-26 only (strictly prior information). No head-coach labels were used; early-foul events are pregame-prior features, not live signals.")

# 8. strongest counterargument and variant/family strings
old_ca = '''        "strongest_counterargument": (
            "Closing spread already prices blowout risk; PBP coach pull metrics have weak season-to-season "
            "persistence (raw pull-margin corr 0.17/-0.11/-0.08 across seasons), and any small residual faces exact taker fees, "
            f"spread<=0.05 filter and clustered uncertainty. The fixed Dec-13..26 F3 test window has only 6-8 ET dates "
            f"with main-line MR-80 prop rows (max {f3_test_dates}; 14 calendar days), so the >=15-date EDGE gate is "
            "unreachable by construction."
        ),
        "confidence": "moderate-high for NO EDGE on the coach-pull ROI hypothesis; low for generalizing beyond Dec-2026",'''
new_ca = '''        "strongest_counterargument": (
            "Early fouls are largely unpredictable pregame; a team two-foul bench tendency only pays off conditional on "
            "the foul trouble actually happening, so a pregame-only signal may be tiny and mostly absorbed by the market. "
            "Sportsbook consensus_main closes already price player points/minutes; any residual faces exact taker fees, "
            f"spread<=0.05 filter and clustered uncertainty. The Dec-11..end F3 test window has {f3_test_dates} ET dates "
            "with main-line MR-80 prop rows (max possible 15 from data coverage), so the >=15-date EDGE gate may be "
            "unreachable if coverage is short."
        ),
        "confidence": "moderate-high if NO EDGE on the pregame two-foul bench ROI hypothesis; low for live-only use and beyond Dec-2026",'''
if old_ca not in txt:
    raise SystemExit("counterargument block not found")
txt = txt.replace(old_ca, new_ca)
txt = txt.replace('fsum = {"preds_rows": 0, "variant": "F3_MAIN_STARTER_UNDER_BENCH_OVER_35_70_FOUL"}',
                  'fsum = {"preds_rows": 0, "variant": "F3_MAIN_STARTER_UNDER_BENCH_OVER_35_70_FOUL"}')
txt = txt.replace('--family", "fbq894_coach_garbage_time_pull"', '--family", "fbq894_q1_two_foul_bench"')
txt = txt.replace('fbq894_tmp_preds', 'fbq894_tmp_preds')

# 9. MASTER summary lines
m0 = txt.index('    marker = "FBQ-894 verified summary"') if 'marker = "FBQ-894 verified summary"' in txt else txt.index('    marker = "FBQ-894 verified summary"')
m1 = txt.index('    log(f"done verdict={gates[\'verdict\']}')
new_master = '''    marker = "FBQ-894 verified summary"
    mtxt = MASTER.read_text(encoding="utf-8") if MASTER.exists() else ""
    if marker not in mtxt:
        lines = [
            "",
            f"<!-- {marker} (2026-12-28) -->",
            f"## FBQ-894 verified summary (2026-12-28) — Q1 two-foul bench tendency from PBP -> starter UNDER / bench OVER prop tails",
            f"1. **Verdict: {gates['verdict']}** (EDGE={gates['EDGE']}, DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']}); strongest counterargument first: early fouls are largely unpredictable pregame, team two-foul bench tendency only matters conditional on foul trouble, and closes already price minutes/points; PBP raw two-foul bench rate team persistence (23-24->24-25 / 24-25->25-26 / 25-26->26-27) = {fmt(pers_corrs.get('raw_two_foul_bench_rate',{}).get('2023-24_2024-25'),2)}/{fmt(pers_corrs.get('raw_two_foul_bench_rate',{}).get('2024-25_2025-26'),2)}/{fmt(pers_corrs.get('raw_two_foul_bench_rate',{}).get('2025-26_2026-27'),2)}; F3 test window {F3_TEST_START}..{F3_TEST_END} has {gates['f3_test_max_et_dates']} ET dates with main-line MR-80 props.",
            f"2. **Data/coverage:** F1/F2 real-vig consensus_main rows={hist_audit['rows']:,} (seasons {hist_audit['seasons']}, fair==ask={fmt(hist_audit['fair_eq_ask_rate'],6)}, banned translated_main_fair used=0); PBP parsed team-games={res['pbp_cov'].get('by_season_team_games')}; Q1 two-foul bench rate={fmt(res['pbp_cov'].get('bench_rate_overall'),3)}; F3 Dec-2026 quote_time_log multi-date gate={gates['coverage_gate']} (NBA prop tickers={cov['settled_nba_prop_tickers']:,} over {cov['settled_nba_prop_et_dates']} ET dates, entry sides={cov['entry_sides']:,}, main rows={cov['main_rows_pre_box']:,}, MR-80 excluded<=18={cov['mr80_excluded_le18']}, DNP excluded={cov['dnp_excluded']}, B1-close matched={cov['b1_close_matched_rows']:,}); fixed F1/F2/F3 expanding-ET splits zero-overlap, Nov 28-29 excluded, ET slate dates converted from UTC.",
            f"3. **Foul-bench mechanism & features:** team team-coach proxy two-foul bench rate EB-shrunk + player Q1 foul rate/reach2 + interaction terms + 13 WF-tested candidates; FOUL model beats B1_market_close in hist cells={gates['matched_hist_cells']}, beats Kalshi mid F3 by cell={gates['f3_foul_beats_kalshi_mid_by_cell']}, beats B1_close F3 by cell={gates['f3_foul_beats_b1_close_by_cell']}; formal tests={ms['n_tests']} with global BH<=0.05 beneficial={ms['n_bh_le_005_beneficial']}, Holm<=0.05 beneficial={ms['n_holm_le_005_beneficial']}.",
            f"4. **F3 real-ask ROI / placebo:** F3 taker ROI cells evaluated at real Kalshi asks with exact ceil fee, spread<=0.05, DNP and MR-80 filters, price-matched placebo for every arm; EDGE ROI candidates passing all gates={gates['edge_roi_candidates_passing']}; frozen_evaluator+blind_recompute ran on transient F3 primary predictions (temp dumps deleted); no maker-ROI claim.",
            f"5. **Artifacts/guardrails:** research/freebuff_runs/{STEM}.{{py,json,md}}; preds_csv_kept={preds_kept}; no SQLite opened, read-only inputs only, no bets/APIs/secrets/live wiring; ET slate_date joins; read-only derived files; MASTER append-only; no git commit/push.",
        ]
        with open(MASTER, "a", encoding="utf-8") as fh:
            fh.write("\\n".join(lines) + "\\n")
'''
txt = txt[:m0] + new_master + txt[m1:]

# 10. report gates key names (global COACH replaced uppercase only, keys lowercase coach remained)
txt = txt.replace("hist_coach_b1_pass_by_cell", "hist_foul_b1_pass_by_cell")
txt = txt.replace("f3_coach_beats_kalshi_mid_by_cell", "f3_foul_beats_kalshi_mid_by_cell")
txt = txt.replace("f3_coach_beats_b1_close_by_cell", "f3_foul_beats_b1_close_by_cell")

out.write_text(txt)
print("wrote", out, "chars", len(txt))
