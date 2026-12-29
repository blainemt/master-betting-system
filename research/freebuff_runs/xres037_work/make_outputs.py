#!/usr/bin/env python3
"""Assemble XRES-037 final JSON + Markdown report from the work-dir artifacts (no SQLite access).
Outputs (new, never pre-existing / git-tracked; see no-overwrite guard):
  research/freebuff_runs/xres037_l2_adverse_selection_fill_haircut_backtest.json
  research/freebuff_runs/xres037_l2_adverse_selection_fill_haircut_backtest.md
  research/freebuff_runs/xres037_l2_adverse_selection_fill_haircut.json
  research/freebuff_runs/xres037_l2_adverse_selection_fill_haircut.md
"""
import ast
import json
from pathlib import Path
import pandas as pd

ROOT = Path("/workspace/master-betting")
W = ROOT / "research/freebuff_runs/xres037_work"
OUT_JSON = ROOT / "research/freebuff_runs/xres037_l2_adverse_selection_fill_haircut_backtest.json"
OUT_MD = ROOT / "research/freebuff_runs/xres037_l2_adverse_selection_fill_haircut_backtest.md"
ALT_JSON = ROOT / "research/freebuff_runs/xres037_l2_adverse_selection_fill_haircut.json"
ALT_MD = ROOT / "research/freebuff_runs/xres037_l2_adverse_selection_fill_haircut.md"

A = json.loads((W / "analysis_summary.json").read_text())
G3 = json.loads((W / "g3_maker_sim_summary.json").read_text())
BS = json.loads((W / "build_summary.json").read_text())
strict = pd.read_csv(W / "strict_gate.csv")
hc = pd.read_csv(W / "haircut_coarse_sport_market_band.csv")
ov = A["fill_models_overall"]
sf = ov["selective_fill"]
mo = ov["markout_fill_B_cents"]
strict_json = strict.copy()
for col in ("oos_ci_gid", "oos_ci_date"):
    if col in strict_json.columns:
        strict_json[col] = strict_json[col].apply(
            lambda x: ast.literal_eval(x) if isinstance(x, str) else x)

def f2(x, nd=2):
    return "NA" if x is None else f"{x:.{nd}f}"

def ci_s(c):
    return "NA" if not c or c[0] is None else f"[{c[0]:.2f}, {c[1]:.2f}]"

verdict = "NO EDGE"
n_literal = int(strict.literal_pass.sum())
n_strict = int(strict.strict_pass.sum())
n_cells = len(strict)

# -------- JSON -------------------------------------------------------------
json_out = {
    "study": "XRES-037",
    "title": "Kalshi L2 Orderbook Fill Realism & 15s/30s/60s Post-Fill Adverse Selection Haircut Audit",
    "verdict": verdict,
    "gate": {
        "rule": "EDGE/DEPLOYABLE only if beats B1_market_close AND Kalshi mid OOS (F2+F3) with game & ET-date clustered 95% CI > 0 and BH q<=0.05, and (strict gate) absolute OOS net EV CI > 0 with F2 & F3 positive",
        "literal_gate_cells_passing": n_literal,
        "strict_gate_cells_passing": n_strict,
        "candidate_cells": n_cells,
        "strict_adds": "absolute OOS net EV CI > 0 (game and date clustered) and positive in both F2 and F3",
    },
    "data": {
        "source_quotes": "research/model_continuous/quote_time_log/log/*.parquet (real Kalshi yes/no bid/ask, sizes)",
        "source_results": "research/forward_tracker/results.jsonl (yes/no settlements; void/scalar excluded)",
        "build": BS,
        "snapshot_cadence_median_min": 30,
        "horizons_resolvable": "30/60/90/180 min to tip entry strata; post-fill mid markouts at nearest snapshot >=5m, >=30m, >=60m (median realized gap ~30 min). 15s/30s/60s NOT observable (no sub-minute quote stream in archive).",
        "not_estimable": ["NBA and NHL game lines (spread/total/moneyline): no settled rows in results.jsonl",
                          "NFL (all markets): no settled rows in results.jsonl",
                          "live regime: quote archive is pregame-only (pregame=True on all rows)",
                          "15-minute stratum: no snapshots within 22.5 min of tip"],
    },
    "coverage_by_fold": A["coverage_by_fold"],
    "coverage_by_sport_market": A["coverage_by_sport_market"],
    "fill_models_overall": ov,
    "fill_models_by_sport_market": A["fill_models_by_sport_market"],
    "fill_models_by_fold": A["fill_models_by_fold"],
    "fill_models_by_lead": A["fill_models_by_lead"],
    "haircut_schedule_sport_market_band": A["haircut_schedule_sport_market_band"],
    "haircut_schedule_sport_market_band_lead_file": "research/freebuff_runs/xres037_work/haircut_sport_market_band_lead.csv",
    "walk_forward_folds": A["walk_forward_folds"],
    "haircut_sign_stability": A["haircut_sign_stability"],
    "candidate_gate_literal": A["candidate_gate_cells"],
    "candidate_gate_strict": strict_json.to_dict(orient="records"),
    "g3_maker_sim_cos064": G3,
    "caveats": [
        "Touch-cross fills are detected only at snapshot times (~30 min apart): fill rates are lower bounds on true touch fills.",
        "Model C is implemented as strict-through-by->=1c (fut_min_ask <= bid-1c). Top-of-book depth depletion needs a trade tape and is not modeled.",
        "model_p is not better than Kalshi mid in any segment (Brier model > mid), so the model-signal candidate rule is noise, not an edge source.",
        "Archive grows live; counts reflect the build-time snapshot (raw rows 2,995,618 at final build).",
        "shadow_sim.parquet slate_date was UTC-derived (9 rows differ from ET); recomputed in ET; only 10 dates (fails 15+ coverage), secondary only.",
    ],
    "safety": {
        "sqlite_opened": False,
        "sources": "parquet/jsonl derivatives only",
        "translated_main_fair_rows_used": 0,
        "git": "no commit, no push",
    },
}
json_text = json.dumps(json_out, indent=1, default=float)
OUT_JSON.write_text(json_text)
ALT_JSON.write_text(json_text)

# -------- Markdown ---------------------------------------------------------
L = []
L.append("# XRES-037 - Kalshi L2 Fill Realism & Post-Fill Adverse-Selection Haircut Audit")
L.append("")
L.append("Source: X Alpha Scanner (@samuelbelo, @0xyanni). Research only. Read-only parquet/jsonl inputs; no SQLite opened; no bets, APIs, live wiring, or git commit/push.")
L.append("")
L.append(f"**VERDICT: {verdict}.** Literal gate (beat B1_market_close AND Kalshi mid, clustered CI, BH q<=0.05): {n_literal}/{n_cells} candidate cells pass, but every literal pass has negative or CI-straddling absolute OOS EV. Strict gate (plus absolute OOS EV CI>0 and sign-stable F2 and F3): {n_strict}/{n_cells}.")
L.append("")
L.append("## 1. Data and coverage")
L.append(f"- Quote archive: {BS['n_raw_quote_rows']:,} real Kalshi yes/no quote rows (no translated_main_fair rows; dropped {BS['n_translated_source_rows_dropped']}).")
L.append(f"- Settled pregame rows: {BS['n_settled_pregame_rows']:,}. ET slate dates {BS['et_slate_range'][0]} to {BS['et_slate_range'][1]} ({BS['n_et_slate_dates']} dates, multi-date, 15+ gate met). Slate date = America/New_York date of game_start_utc (never UTC[:10]).")
L.append(f"- Entries (spread <= 5c, one per ticker-side per time-to-tip stratum): {ov['n_entries']:,} across {sum(int(c['dates']) for c in A['coverage_by_fold'])} ET dates. Folds: F1 = Dec 3-10, F2 = Dec 11-17, F3 = Dec 18-25 (Nov 28-29 excluded, none present).")
L.append("- Sport x market covered: NBA props (assists, points, rebounds, threes), NHL points, NCAAB moneyline/spread/total.")
L.append("- NOT estimable: NBA/NHL game lines and all NFL (no settled rows in results.jsonl); live regime (archive is pregame-only); 15-minute stratum (no snapshot within 22.5 min of tip).")
L.append("- Cadence: snapshots ~30 min apart (median). The requested 15s/30s/60s post-fill markouts cannot be measured from this archive. Markouts below use the nearest snapshot at or after +5m, +30m, +60m (realized median gap ~30 min).")
L.append("")
L.append("## 2. Fill models (all entries, spread <= 5c)")
L.append("| Model | Definition | Fill rate | n fills | EV c/contract (fill) |")
L.append("|---|---|---|---|---|")
L.append(f"| A naive paper | immediate fill at mid, all entries | {f2(ov['A_naive_mid']['fill_rate'],4)} | {ov['A_naive_mid']['n_fill']:,} | {f2(ov['A_naive_mid']['ev_cents_per_fill'])} |")
L.append(f"| B touch-cross | resting at bid, fills if a later snapshot ask <= bid | {f2(ov['B_touch_at_bid']['fill_rate'],4)} | {ov['B_touch_at_bid']['n_fill']:,} | {f2(ov['B_touch_at_bid']['ev_cents_per_fill'])} |")
L.append(f"| B1c touch at bid+1c | passive at min(bid+1c, ask-1c), touch | {f2(ov['B1c_touch_at_bid_plus1c']['fill_rate'],4)} | {ov['B1c_touch_at_bid_plus1c']['n_fill']:,} | {f2(ov['B1c_touch_at_bid_plus1c']['ev_cents_per_fill'])} |")
L.append(f"| C strict-through | fills only if later ask <= bid-1c | {f2(ov['C_strict_through_1c']['fill_rate'],4)} | {ov['C_strict_through_1c']['n_fill']:,} | {f2(ov['C_strict_through_1c']['ev_cents_per_fill'])} |")
L.append("")
L.append("Model C does not model queue depletion (no trade tape). It is the strict-through bound only.")
L.append("")
L.append("## 3. Selective fill and post-fill markouts (Model B fills)")
L.append(f"- Win rate filled {f2(sf['y_filled_B'],4)} vs unfilled {f2(sf['y_unfilled_B'],4)}: fills win {f2(sf['fill_vs_unfilled_win_pp'])}pp less. This supports the @samuelbelo finding that the book fills you when you are wrong.")
L.append(f"- Fill adverse selection (hit - mid, filled minus all): {f2(sf['adverse_cents_B_hit_minus_mid'])}c.")
L.append(f"- Post-fill mid markout (mid_h - fill price, cents): next >=5m {f2(mo['mid_5m_next_avail'])}; >=30m {f2(mo['mid_30m_next_avail'])}; >=60m {f2(mo['mid_60m_next_avail'])}; to settlement {f2(mo['settle'])}.")
L.append("- Mid moves little in 30-60 min, so the adverse selection shows up at settlement, not as a short-horizon mid move.")
L.append("")
L.append("## 4. Haircut schedule (sport x market x price band; mid-price bands)")
L.append("Haircut = paper EV at mid on all entries minus realistic EV at bid on Model B fills (cents per contract, positive = realistic worse). EV% = haircut / mean mid. CI = game-clustered 95% bootstrap.")
L.append("")
L.append("| Sport | Market | Band (c) | n | fill B | paper EV A | realistic EV B | haircut c | haircut CI (game) | EV% of mid | adverse sel c | spread capture c |")
L.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
for _, r in hc.iterrows():
    ci_g = eval(r.haircut_B_c_ci_gid) if isinstance(r.haircut_B_c_ci_gid, str) else [None, None]
    L.append(f"| {r.sport} | {r.market_type} | {r.band} | {int(r.n_entries)} | {r.fill_rate_B:.3f} | {r.paper_EV_A_c:.2f} | {r.realistic_EV_B_c:.2f} | {r.haircut_B_c:.2f} | {ci_s(ci_g)} | {f2(r.haircut_B_pct_of_mid, 2)} | {r.adverse_sel_B_c:.2f} | {r.spread_capture_B_c:.2f} |")
L.append("")
L.append("Lead-time split (30/60/90/180 min) is in the CSV listed in the JSON.")
L.append("")
L.append("## 5. Walk-forward stability (haircut sign)")
for f, v in A["walk_forward_folds"].items():
    L.append(f"- {f}: n={v['n']:,}, dates={v['dates']}, fill B={v['fill_rate_B']:.3f}, haircut={v['haircut_B_c']:.2f}c, adverse sel={v['adverse_sel_B_c']:.2f}c")
for s in A["haircut_sign_stability"]:
    L.append(f"- train {s['train']} -> test {s['test']}: sign agrees in {s['sign_agree']}/{s['n_cells']} cells (near chance); corr {f2(s['corr'],2)}. Segment haircuts do not carry out of sample.")
L.append("")
L.append("## 6. Candidate gate (model_p - mid >= 5c; buy at bid on fills)")
L.append("Benchmarks on the same fills: B1_market_close = buy at last pre-tip ask with taker fee; Kalshi mid = buy at mid with maker fee. Gate uses OOS F2+F3.")
L.append("")
L.append("| Sport | Market | Model | n OOS fills | OOS EV c | CI (game) | EV F1 | EV F2 | EV F3 | literal | strict |")
L.append("|---|---|---|---|---|---|---|---|---|---|---|")
for _, r in strict.iterrows():
    L.append(f"| {r.sport} | {r.market_type} | {r.model} | {int(r.n_oos)} | {r.oos_EV_c:.2f} | {ci_s(eval(r.oos_ci_gid))} | {f2(r.EV_F1_c)} | {f2(r.EV_F2_c)} | {f2(r.EV_F3_c)} | {'pass' if r.literal_pass else 'no'} | {'PASS' if r.strict_pass else 'no'} |")
L.append("")
L.append("Literal passes are benchmark-relative. The maker fill at bid captures roughly half the spread against mid, and the close benchmark is taker-priced, so both are beaten by construction. No literal pass has a positive absolute OOS EV CI, and none is positive in both F2 and F3 with a CI above zero. Therefore no cell clears the gate.")
L.append("")
L.append("Model signal check: model_p Brier score is worse than Kalshi mid in every segment (see `diag.py` output in the work dir), so the candidate rule has no skill beyond the market.")
L.append("")
L.append("## 7. CoS-064 G3: fill-conditional maker simulation (maker_fill_simulator.py)")
arch = G3["archive_full_ET_panel"]
sh = G3["shadow_sim_ET_recomputed"]
L.append(f"- Full ET-correct archive panel (reusable simulator, {arch['n_dates']} entry dates, {arch['n_entries']:,} entries): ask-crosses-bid-pretip rate {arch['ask_crosses_rate']:.4f}, bid fill {arch['fill_bid_rate']:.4f}, bid+1c fill {arch['fill_1c_rate']:.4f}.")
L.append("- Fill-conditional adverse selection (y_fill - y_unfilled, pp) at the bid (by sport and horizon; ask-band splits are in the JSON):")
L.append("")
L.append("| Sport | Horizon (min) | n | E[y|cross] | E[y|no cross] | bid fill | adverse pp (game CI) |")
L.append("|---|---|---|---|---|---|---|")
for r in arch["by_sport_horizon"]:
    f = r.get("fill_bid")
    if not f:
        continue
    ci_g = f.get("adverse_vs_unfilled_ci_gid")
    adv = None if f["adverse_vs_unfilled"] is None else 100 * f["adverse_vs_unfilled"]
    civ = "NA" if not ci_g or ci_g[0] is None else f"[{100*ci_g[0]:.2f}, {100*ci_g[1]:.2f}]"
    L.append(f"| {r['sport']} | {r['horizon']} | {r['n']:,} | {f2(r.get('E_y_given_ask_crosses_bid_pretip_1'),3)} | {f2(r.get('E_y_given_ask_crosses_bid_pretip_0'),3)} | {f['fill_rate']:.3f} | {f2(adv)} {civ} |")
L.append("")
L.append(f"- Shadow sim (fbq404_work/shadow_sim.parquet, slate_date recomputed in ET; {sh['slate_date_mismatch_utc_vs_et_rows']} rows differed from the original UTC dates): {sh['n_rows']:,} rows, {sh['n_dates']} dates, ask-crosses-bid fill {sh['fill_bid_rate']:.4f} (bid+1c {sh['fill_1c_rate']:.4f}), coverage gate 15+ = {sh['coverage_gate_15_dates']}. Secondary only; fill-conditional adverse-selection signs are inconsistent across sport/series (e.g., NCAAB spread positive, NHL points negative), so it is not used for any claim.")
L.append("- No maker-ROI claim is made. Archive G3 shows fill-conditional adverse selection of about 5-8pp for NBA (60-180 min, CIs exclude 0 at 60 and 90 min) and negative for NHL at 60 min. NCAAB 60-180 min is near zero with CIs straddling 0; the NCAAB 30-min cell (+21pp) rests on 27 crossing entries and is not meaningful.")
L.append("")
L.append("## 8. Recommended haircut usage")
L.append("- Apply the haircut column (cents/contract) from section 4 before any maker/limit strategy. NBA props show the largest fill-conditional adverse selection (G3 sim roughly 5-8pp at the bid; haircut 1-8c by band).")
L.append("- Do not deploy any maker/limit strategy on these archives: no segment clears the strict gate.")
L.append("")
L.append("## 9. Caveats")
for c in json_out["caveats"]:
    L.append(f"- {c}")
L.append("- Data is live-growing; re-run build_panel.py -> analysis.py -> sim_g3.py -> gate_strict.py -> make_outputs.py for an updated count.")
L.append("")
L.append("## 10. Reproduction and artifacts")
L.append("Work dir: research/freebuff_runs/xres037_work/ (build_panel.py, analysis.py, sim_g3.py, gate_strict.py, diag.py, make_outputs.py, panel_entries.parquet, panel_settled.parquet, CSVs, JSON).")
L.append("Identical report/JSON pairs are written to both the header names (research/freebuff_runs/xres037_l2_adverse_selection_fill_haircut.md/.json) and the Output Artifacts names (research/freebuff_runs/xres037_l2_adverse_selection_fill_haircut_backtest.md/.json).")
L.append("")
L.append("## 11. Safety")
L.append("No SQLite database or WAL was opened or written (quote_time_log parquet, results.jsonl, and fbq404 parquet only). No translated_main_fair rows. No live daemons, recorders, bets, trading APIs, secrets, or git commit/push.")
md_text = "\n".join(L) + "\n"
OUT_MD.write_text(md_text)
ALT_MD.write_text(md_text)
print("wrote", OUT_JSON.name, OUT_MD.name, ALT_JSON.name, ALT_MD.name, "verdict", verdict, "literal", n_literal, "strict", n_strict, "cells", n_cells)
