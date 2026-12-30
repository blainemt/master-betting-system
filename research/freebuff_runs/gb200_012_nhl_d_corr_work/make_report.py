#!/usr/bin/env python3
"""Build GB200-012 lane report from d_corr_result.json."""
import json, subprocess, sys
from pathlib import Path

WORK = Path("/workspace/master-betting/research/freebuff_runs/gb200_012_nhl_d_corr_work")
REPORT = Path("/workspace/master-betting/research/gb200_zero_miss/lane_reports/GB200-012.md")

r = json.load(open(WORK / "d_corr_result.json"))
vs = r["variants"]
by_id = {v["variant_id"]: v for v in vs}


def f4(x):
    return "n/a" if x is None else f"{x:.4f}"


def pct(x):
    return "n/a" if x is None else f"{100*x:+.2f}"


def fnum(x, d=2):
    return "n/a" if x is None else f"{x:.{d}f}"


def row(v):
    d = v["disc"]
    h = v["hold"]
    dn = d.get("n", 0)
    hn = h.get("n", 0)
    return (
        f"| NHL | {v.get('label', v['variant_id'])} | {dn} | {f4(d.get('hit'))} | {f4(d.get('price'))} | "
        f"{pct(d.get('edge'))} | {v.get('fold_stability', 'n/a')} | {hn} | {f4(h.get('hit'))} | {f4(h.get('price'))} | "
        f"{v['verdict']} |"
    )


def table(varlist):
    out = [
        "| Sport | Rule | Discovery n | Discovery hit | Discovery price | Discover edge (pp) | Fold stability | Holdout n | Holdout hit | Holdout price | Verdict |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    out += [row(v) for v in varlist]
    return "\n".join(out)


leg_v = [v for v in vs if v["domain"] == "real_leg"]
pair_v = [v for v in vs if v["domain"] == "real_pair"]
tix_v = [v for v in vs if v["domain"] == "real_ticket"]
fs_v = [v for v in vs if v["domain"] == "fs_hist"]
sup_v = [v for v in vs if v["domain"] == "supporting_k85"]

meta = r["real_meta"]
fsm = r["fs_meta"]
supm = r["supporting_meta"]
ts = {t["label"]: t for t in r["ticket_summary"]}
pdg = {(x["split"], x["variant_id"]): x for x in r["pair_diag"]}
fsb = r["fs_basis"]

sp = by_id["fs_main_same_player_diff_market"]
fg = by_id["fs_main_same_game_diff_player"]
fgm = by_id["fs_main_same_game_same_market"]
fbase = by_id["fs_main_cross_game_baseline"]
fvf = by_id["fs_main_same_player_vs_fair"]
band_leg = by_id["leg_price_80_95"]
no_sgp = by_id["leg_band_no_same_game_partner"]
all_nhl_leg = by_id["leg_band_all_nhl_ticket"]
sg_pair = by_id["pair_same_game_diff_player"]
sg_pair_band = by_id["pair_same_game_diff_player_band"]
sp_pair = by_id["pair_same_player"]
tk_all = by_id["ticket_all_ge2_nhl_legs"]
k85 = by_id["k85_marginal_band"]
k85_pair = by_id["k85_same_game_diff_player_player_pairs"]
k85_base = by_id["k85_cross_game_player_pairs_baseline"]

n_confirmed = sum(1 for v in vs if v["verdict"].startswith("CONFIRMED"))
bh_passes = [v["variant_id"] for v in vs if v["disc"].get("bh_pass")]

lines = []
A = lines.append

A("# GB200-012 — NHL D_correlation")
A("")
A("**Lane:** GB200-012 (NHL only) — same-game and same-player combo correlation versus independence, and whether combo pricing treats correlated legs as independent.")
A("**Date:** 2026-12-29/30 (PT). **Research only:** no bets, no orders, no live-system edits, no database writes.")
A(f"**Compute:** lightweight local script `research/freebuff_runs/gb200_012_nhl_d_corr_work/analyze_d_corr_nhl.py`; compact result `d_corr_result.json`; variant ledger `d_corr_ledger.jsonl`; frozen rule manifest `frozen_manifest.json`.")
A("")
A("## Summary")
A("")
A(f"- **Same-player combo legs are positively correlated in the 3-season NHL historical extract** (`fs_parlay_legs`, YES main lines, real-vig `book_contract`, points + shots on goal): same-player different-market pairs hit together **{f4(sp['disc']['hit']*100)}%** vs **{f4(sp['disc']['price']*100)}%** independent expectation (**{pct(sp['disc']['edge'])}pp**, p={sp['disc']['p']:.2e}, 3/3 seasons, phi={f4(fsb['same_player_diff_market']['phi'])}; conditional hit {f4(fsb['same_player_diff_market']['p_hit_given_j'])} vs {f4(fsb['same_player_diff_market']['uncond_hit'])} unconditional). This is the **only BH/Bonferroni-passing variant**; it is **CONFIRMED on 3-season replication** (no 2026-12-28+ holdout exists in the FS extract).")
A(f"- **Same-game different-player legs are near independent.** FS main lines: **{f4(fg['disc']['hit']*100)}% vs {f4(fg['disc']['price']*100)}% ({pct(fg['disc']['edge'])}pp**, p={fg['disc']['p']:.2f}, phi={f4(fsb['same_game_diff_player']['phi'])}); same-market {pct(fgm['disc']['edge'])}pp (p={fgm['disc']['p']:.2f}); cross-game baseline {pct(fbase['disc']['edge'])}pp. Real Kalshi tickets: same-game diff-player pair phi is small (band 0.058; same-team 0.133, opponent -0.010; band pair edge {pct(sg_pair_band['disc']['edge'])}pp, p={sg_pair_band['disc']['p']:.2f}, 3/3 folds).")
A(f"- **Combo pricing (independence-product benchmark):** the extracts contain per-leg asks, not the combo ticket ask, so the actual combo quote cannot be observed directly. Using the product of leg asks as the independence-priced combo: tickets with ≥2 NHL legs hit all NHL legs **{ts['discovery_all']['observed_winners']} wins vs {ts['discovery_all']['expected_winners_independence']:.2f} expected** (discovery; {ts['discovery_all']['observed_all_hit_rate']:.4f} vs {ts['discovery_all']['expected_all_hit_rate_independence']:.4f}, p={ts['discovery_all']['p_cluster']:.2f}); all-NHL tickets {ts['discovery_all_nhl_ticket']['observed_winners']} vs {ts['discovery_all_nhl_ticket']['expected_winners_independence']:.2f} (p={ts['discovery_all_nhl_ticket']['p_cluster']:.2f}); holdout {ts['holdout_all']['observed_winners']} vs {ts['holdout_all']['expected_winners_independence']:.2f} (p={ts['holdout_all']['p_cluster']:.2f}, 2 date clusters). Observed joint hit is close to independence-product with a small, non-significant positive residual.")
A(f"- **Correlation lift vs marginal-price gap (FS same-player):** vs empirical season×market marginals {pct(fsb['same_player_diff_market']['excess_vs_q'])}pp; vs product of **de-vigged fair** only **{pct(fsb['same_player_diff_market']['excess_vs_fair'])}pp** (p={fsb['same_player_diff_market']['p_vs_fair']:.2f}, 3/3 seasons); vs raw **book ask** product **{pct(fsb['same_player_diff_market']['excess_vs_ask'])}pp**. The market's own de-vigged marginals already absorb most of the same-player correlation; raw ask vig overstates it.")
A(f"- **Real Kalshi tickets almost never combine same-player legs:** only **{sp_pair['disc']['n']}** within-ticket same-player pairs in discovery (2/2 hit, product {f4(sp_pair['disc']['price'])}, {pct(sp_pair['disc']['edge'])}pp) and **0** on holdout → **INCONCLUSIVE** (small n). Real same-game diff-player pairs: {sg_pair['disc']['n']} discovery ({pct(sg_pair['disc']['edge'])}pp, p={sg_pair['disc']['p']:.2f}), holdout n={sg_pair['hold']['n']}.")
A(f"- **80–95% priority band is roughly fairly priced and no filter is CONFIRMED.** Discovery real legs 80–95c: n={band_leg['disc']['n']}, hit **{f4(band_leg['disc']['hit']*100)}%** vs price **{f4(band_leg['disc']['price']*100)}%** ({pct(band_leg['disc']['edge'])}pp, p={band_leg['disc']['p']:.2f}, {band_leg['fold_stability']} folds); holdout n={band_leg['hold']['n']}, hit **{f4(band_leg['hold']['hit']*100)}%** vs price **{f4(band_leg['hold']['price']*100)}%** ({pct(band_leg['hold']['edge'])}pp). **0 of 45 real-Kalshi variants pass BH q=0.10**; **0 real-ticket verdicts are CONFIRMED**. Best nominal uncorrected: `leg_band_no_same_game_partner` {pct(no_sgp['disc']['edge'])}pp (n={no_sgp['disc']['n']}, p={no_sgp['disc']['p']:.3f}, 3/3 folds; holdout n={no_sgp['hold']['n']}, {pct(no_sgp['hold']['edge'])}pp; BH q={no_sgp['disc']['q_bh']:.2f}) and `leg_band_all_nhl_ticket` {pct(all_nhl_leg['disc']['edge'])}pp (n={all_nhl_leg['disc']['n']}, p={all_nhl_leg['disc']['p']:.3f}, 2/3 folds, holdout n=0; BH q={all_nhl_leg['disc']['q_bh']:.2f}).")
A(f"- **Supporting Kalshi 85–95c NHL universe (2,203 legs, 51 dates, no holdout):** marginal edge **{pct(k85['disc']['edge'])}pp** (hit {f4(k85['disc']['hit']*100)}% vs ask {f4(k85['disc']['price']*100)}%, p={k85['disc']['p']:.2f}); same-game diff-player player pairs **{f4(k85_pair['disc']['hit']*100)}% vs ask product {f4(k85_pair['disc']['price']*100)}% ({pct(k85_pair['disc']['edge'])}pp**, p={k85_pair['disc']['p']:.2f}) versus cross-game baseline {pct(k85_base['disc']['edge'])}pp → no incremental same-game correlation; both sit at the same ~-1.3pp marginal calibration gap.")
A(f"- **Holdout is small:** 62 NHL legs on 2 dates (2026-12-28, 2026-12-29), 18 tickets, 13 tickets with ≥2 NHL legs, 119 within-ticket pairs, 44 band legs, 3 same-game diff-player band pairs. Most holdout verdicts are INCONCLUSIVE or NOT CONFIRMED and cannot confirm anything.")
A(f"- **Variant count: {r['variant_count']}** = {r['variant_counts']['real_leg']} real leg + {r['variant_counts']['real_pair']} real pair + {r['variant_counts']['real_ticket']} ticket + {r['variant_counts']['fs_hist']} FS historical + {r['variant_counts']['supporting_k85']} supporting. BH q=0.10 across all {r['variant_count']}; Bonferroni alpha={r['bonferroni_threshold']:.5f}. BH passes: {len(bh_passes)} (`{bh_passes[0]}`), also Bonferroni pass. **CONFIRMED verdicts: {n_confirmed}** (the FS same-player 3-season replication only; no real-Kalshi/holdout confirmation).")
A("")
A("## Data and method")
A("")
A(f"- **Sport:** `sport == \"nhl\"` only; no sport pooling. Real ticket-level checks use NHL legs only (all-NHL tickets, and the NHL-leg subset inside mixed tickets evaluated on NHL legs alone).")
A(f"- **Real extract:** `real_distinct_legs.parquet` → {meta['n_legs']:,} distinct NHL legs in {meta['n_tickets']} tickets, placed {meta['discovery_date_min']} to {meta['holdout_dates'][-1]}; {meta['discovery_legs']} discovery legs ({meta['discovery_dates']} dates, {meta['discovery_tickets']} tickets) and {meta['holdout_legs']} holdout legs ({meta['holdout_tickets']} tickets on {', '.join(meta['holdout_dates'])}). Prices are real Kalshi leg asks; the extract mixes sides as traded (1,302 no / 143 yes). 80–95c band = 0.80 ≤ price ≤ 0.95: {meta['discovery_band_legs']} discovery legs, {meta['holdout_band_legs']} holdout legs. Dates are `placed_date` from the extract; no raw UTC timestamp slicing. Dedupe on (ticket, market_ticker).")
A(f"- **Pair universe:** {meta['n_pairs']:,} within-ticket NHL leg pairs ({meta['discovery_pairs']:,} discovery, {meta['holdout_pairs']} holdout). \"Same-player\" requires a real player-prop row (`prop_pts`/`prop_goal`/`prop_ast`) on the same game_key (the `player` field on total/spread/moneyline rows is a label, not a player — excluded).")
A(f"- **Historical extract:** `fs_parlay_legs.parquet`, NHL YES legs only. Primary analysis uses `alt_dist==0` main lines: {fsm['n_main_legs']:,} legs, {fsm['n_games']} games, {fsm['main_pairs']:,} within-game pairs, seasons {', '.join(fsm['seasons'])}, markets {', '.join(fsm['markets'])}, price_source `{fsm['price_source'][0]}` (real-vig book contract). Marginal hit {fsm['main_hit']:.4f}, mean ask {fsm['main_ask']:.4f}, mean fair {fsm['main_fair']:.4f}. **No 80–95 band rows exist** (max fair {fsm['main_fair_max']:.4f}) and **no 2026-12-28+ holdout exists** in this extract.")
A(f"- **Independence tests:** pair both-hit rate vs product of leg probabilities. Historical uses season×market empirical marginal `q`; also reported vs product of de-vigged `fair` and raw book `ask` (outcome-only; no ROI/EDGE claims from book prices). Real uses product of Kalshi leg asks (independence-priced combo) plus phi/conditional diagnostics reported separately from price calibration.")
A(f"- **Clustering:** real data by `placed_date` ({meta['discovery_dates']} discovery date clusters); historical by `gid` ({fsm['n_games']} game clusters); supporting by date ({supm['n_dates']} dates). Holdout has 2 date clusters, so holdout p-values are not used for decisions.")
A(f"- **Time folds:** 3 discovery date folds (by leg count) for real/ticket; 3 seasons for FS; 3 date folds for supporting. Fold stability = number of folds with the same sign as discovery.")
A(f"- **Multiple testing:** every variant tested is in `d_corr_ledger.jsonl`; **{r['variant_count']} variants total**. Benjamini-Hochberg applied across all {r['variant_count']} two-sided discovery p-values at q=0.10; Bonferroni threshold {r['bonferroni_threshold']:.5f}.")
A("- **Verdict rule (pre-specified):** CONFIRMED = BH pass + 3/3 same-sign folds + holdout n≥20 + same-sign holdout edge. NOT CONFIRMED = BH fail, fold fail, or holdout sign flip. INCONCLUSIVE = small discovery n (<30) or holdout n<20. FS historical has no holdout in the extract and is judged on BH + 3-season replication (labelled accordingly).")
A("")
A("## Candidate filters — real Kalshi NHL tickets (discovery = placed before 2026-12-28; holdout = placed 2026-12-28/29)")
A("")
A("Hit/price are leg hit rate vs mean leg ask for leg rows; for pair rows they are pair both-hit rate vs mean product of the two leg asks. Edge is in percentage points (hit - price). Tickets rows are ticket joint all-NHL-hit rate vs mean product of NHL leg prices.")
A("")
A("### Leg-level rules")
A("")
A(table(leg_v))
A("")
A("### Pair-level rules (within-ticket NHL leg pairs)")
A("")
A(table(pair_v))
A("")
A("### Ticket-level rules (ticket all-NHL-hit vs product of NHL leg prices)")
A("")
A(table(tix_v))
A("")
A("**Real discovery pair correlation diagnostics (phi = binary correlation; not a price-calibration metric):**")
A("")
A("| Pair type (discovery) | n | both-hit | price product | phi | P(i hit \\| j hit) | P(i hit) | P(j hit) |")
A("|---|---|---|---|---|---|---|---|")
for vid in ["pair_same_game_diff_player_band", "pair_same_game_same_mtype_band", "pair_same_game_same_team_band",
            "pair_same_game_opp_team_band", "pair_same_player_band", "pair_cross_game_band",
            "pair_same_game_diff_player", "pair_same_game_same_mtype"]:
    x = pdg.get(("discovery", vid))
    if not x:
        continue
    A(f"| {x['label']} | {x['n']:,} | {x['both_hit']:.4f} | {x['price_prod']:.4f} | {x['phi']:.4f} | {f4(x['p_hit_given_j'])} | {x['p_hit_i']:.4f} | {x['p_hit_j']:.4f} |")
A("")
A("Same-player pairs are too few in real tickets (n=2) to estimate correlation. Same-game different-player pairs show a small positive phi (band 0.058 overall; teammate 0.133, opponent -0.010, same-market 0.053) but the price-product edge is not significant (+1.08pp, p=0.57 in band) and same-game diff-player 80–90c is negative (-6.16pp, p=0.08). No pair rule passes BH.")
A("")
A("### Ticket-level all-hit versus independence pricing")
A("")
A("| Slice | Tickets | Mean NHL legs | Observed winners | Expected winners (prod of NHL leg prices) | Observed all-hit rate | Independence all-hit rate | Mean residual | Cluster p |")
A("|---|---|---|---|---|---|---|---|---|")
for lab in ["discovery_all", "discovery_all_nhl_ticket", "discovery_single_game", "discovery_multi_game",
            "discovery_no_same_player", "discovery_all_legs_80_95", "discovery_size_2_4", "discovery_size_5_14",
            "discovery_size_15plus", "holdout_all", "holdout_all_legs_80_95", "holdout_size_2_4", "holdout_size_5_14"]:
    t = ts.get(lab)
    if not t or t.get("n_tickets", 0) == 0:
        continue
    A(f"| {lab} | {t['n_tickets']} | {t['n_legs_mean']:.1f} | {t['observed_winners']} | {t['expected_winners_independence']:.2f} | {t['observed_all_hit_rate']:.4f} | {t['expected_all_hit_rate_independence']:.4f} | {t['mean_residual']:+.4f} | {t['p_cluster']:.3f} |")
A("")
A(f"Discovery all tickets: {ts['discovery_all']['observed_winners']} winners vs {ts['discovery_all']['expected_winners_independence']:.2f} expected under the leg-price product (mean residual +{ts['discovery_all']['mean_residual']:.4f}, p={ts['discovery_all']['p_cluster']:.2f}). All-NHL tickets: {ts['discovery_all_nhl_ticket']['observed_winners']} vs {ts['discovery_all_nhl_ticket']['expected_winners_independence']:.2f} (p={ts['discovery_all_nhl_ticket']['p_cluster']:.2f}). Holdout has only 13 tickets with ≥2 NHL legs ({ts['holdout_all']['observed_winners']} winners vs {ts['holdout_all']['expected_winners_independence']:.2f}; +{ts['holdout_all']['mean_residual']:.4f}, p={ts['holdout_all']['p_cluster']:.2f}, 2 clusters). Observed joint hit is close to independence pricing with a small, non-significant positive residual; it is not evidence that combos are systematically mispriced for same-game correlation.")
A("")
A("## Historical replication — `fs_parlay_legs` NHL, 3 seasons (no 2026-12-28+ holdout in this extract)")
A("")
A(table(fs_v))
A("")
A("Historical details:")
A(f"- Main-line meta: {fsm['n_main_legs']:,} YES legs, {fsm['n_games']} games, {fsm['main_pairs']:,} within-game pairs; hit mean {fsm['main_hit']:.4f}, fair mean {fsm['main_fair']:.4f}, ask mean {fsm['main_ask']:.4f}.")
A(f"- Same-player diff-market (points+shots, same player/game): both-hit **{fsb['same_player_diff_market']['both_rate']:.4f}** vs empirical-marginal independence **{fsb['same_player_diff_market']['exp_q_rate']:.4f}** (excess **{pct(fsb['same_player_diff_market']['excess_vs_q'])}pp**, p={fsb['same_player_diff_market']['p_vs_q']:.2e}, phi={fsb['same_player_diff_market']['phi']:.4f}, conditional hit {fsb['same_player_diff_market']['p_hit_given_j']:.4f} vs {fsb['same_player_diff_market']['uncond_hit']:.4f}). Season folds vs q: " + " / ".join(f"{f['fold']} {100*f['excess_vs_q']:+.2f}pp (n={f['n']})" for f in fsb['same_player_diff_market']['folds']) + ".")
A(f"- Same-player vs de-vigged fair: excess **{pct(fsb['same_player_diff_market']['excess_vs_fair'])}pp** (p={fsb['same_player_diff_market']['p_vs_fair']:.2f}); vs raw book ask product: **{pct(fsb['same_player_diff_market']['excess_vs_ask'])}pp**. Season folds vs fair: " + " / ".join(f"{f['fold']} {100*f['excess_vs_fair']:+.2f}pp" for f in fsb['same_player_diff_market']['folds']) + ".")
A(f"- Same-game diff-player pairs: excess {pct(fsb['same_game_diff_player']['excess_vs_q'])}pp vs q (n={fsb['same_game_diff_player']['n']:,}, p={fsb['same_game_diff_player']['p_vs_q']:.2f}, phi={fsb['same_game_diff_player']['phi']:.4f}); vs fair {pct(fsb['same_game_diff_player']['excess_vs_fair'])}pp (p={fsb['same_game_diff_player']['p_vs_fair']:.2e}); folds vs q: " + " / ".join(f"{f['fold']} {100*f['excess_vs_q']:+.2f}pp" for f in fsb['same_game_diff_player']['folds']) + ".")
A(f"- Same-game same-market diff-player pairs: excess {pct(fgm['disc']['edge'])}pp (n={fgm['disc']['n']:,}, p={fgm['disc']['p']:.2f}, {fgm['fold_stability']} seasons). Cross-game baseline: {pct(fbase['disc']['edge'])}pp (p={fbase['disc']['p']:.2f}).")
A("- No 80–95c band test is possible in this FS extract: all main-line fair probabilities are below 0.80 (max 0.674) and the alt lines are lower-probability; no 2026-12-28+ holdout exists. All FS results are outcome-only correlation; no ROI/EDGE claim.")
A("")
A("## Supporting — Kalshi 85–95c NHL universe (no holdout; dates 2026-10-21 to 2026-12-26)")
A("")
A(table(sup_v))
A("")
A(f"Meta: {supm['n_legs']:,} legs across {supm['n_dates']} dates; leg types {supm['leg_types']}; stat families {supm['stat_families']}. Overall marginal edge {pct(k85['disc']['edge'])}pp (hit {k85['disc']['hit']:.4f} vs ask {k85['disc']['price']:.4f}, p={k85['disc']['p']:.2f}), consistent with GB200-010's -0.38c. Same-game different-player player pairs ({k85_pair['disc']['n']:,}) show no incremental correlation over the cross-game baseline ({pct(k85_pair['disc']['edge'])}pp vs {pct(k85_base['disc']['edge'])}pp). No holdout exists in this supporting extract.")
A("")
A("## Interpretation and limits")
A("")
A("1. **Correlation versus independence:** same-player multi-market legs are positively correlated in NHL historical data (points + shots on goal: +4.21pp over empirical-marginal independence, phi≈0.14, confirmed 3/3 seasons and BH/Bonferroni). Same-game different-player legs are effectively independent (FS +0.18pp, phi≈0.014; real Kalshi band phi≈0.058, edge +1.08pp p=0.57). Real Kalshi tickets almost never pair same-player legs (2 pairs), so same-player correlation is not a practical factor in this ticket universe.")
A("2. **Combo pricing:** the extracts contain per-leg asks, not the combo ticket ask, so we cannot directly observe whether Kalshi multiplies leg prices or applies an adjustment. Using the independence-product benchmark: ticket all-hit matches independence product (47 vs 43.76 discovery winners, p=0.51; 10 vs 8.73 all-NHL, p=0.43). For same-player pairs, empirical-marginal independence would understate joint hit by +4.21pp, but the market's de-vigged fair marginals already mostly price that (residual vs fair +1.08pp, p=0.21), and raw book ask product overstates (-2.30pp). There is no evidence of a systematic same-game combo mispricing.")
A("3. **Per-leg accuracy in the 80–95c band (priority):** overall band calibration is close to fair (discovery +1.19pp, p=0.28; holdout +0.39pp, n=44). No leg, pair, or ticket rule passes BH q=0.10 or is CONFIRMED on holdout. The two nominal discovery signals (`leg_band_no_same_game_partner` +3.88pp, p=0.029, holdout +0.46pp; `leg_band_all_nhl_ticket` +5.45pp, p=0.014, no holdout rows) fail BH (q=0.52 and 0.39) and are NOT CONFIRMED. Do not use same-player correlation as a standalone per-leg filter; it is a joint/combination effect, not a per-leg hit-rate uplift.")
A("4. **Multiple testing:** 54 variants tested; BH q=0.10 across all discovery p-values passes only `fs_main_same_player_diff_market` (also Bonferroni pass). All 45 real-Kalshi/holdout variants fail. The supporting 85–95 marginal and pair tests fail BH.")
A("5. **Holdout caution:** holdout has 62 NHL legs on 2 dates, 18 tickets, 13 tickets with ≥2 NHL legs, 119 within-ticket pairs (3 same-game diff-player band pairs) and 44 band legs. A single date dominates; sign flips with n≈2–35 are expected noise. Any finding that does not replicate on holdout is marked NOT CONFIRMED or INCONCLUSIVE, as required.")
A("")
A(f"**Variant count: {r['variant_count']}** ({r['variant_counts']['real_leg']} real leg rules + {r['variant_counts']['real_pair']} real pair rules + {r['variant_counts']['real_ticket']} ticket tests + {r['variant_counts']['fs_hist']} historical FS tests + {r['variant_counts']['supporting_k85']} supporting Kalshi 85–95 tests). Files: `research/freebuff_runs/gb200_012_nhl_d_corr_work/` — `analyze_d_corr_nhl.py`, `d_corr_result.json`, `d_corr_ledger.jsonl`, `frozen_manifest.json`, `make_report.py`.")

text = "\n".join(lines) + "\n"
# NO-OVERWRITE GUARD
if REPORT.exists():
    res = subprocess.run(["git", "ls-files", "--error-unmatch", str(REPORT)],
                         cwd="/workspace/master-betting", capture_output=True, text=True)
    if res.returncode == 0:
        raise SystemExit(f"REFUSING to overwrite git-tracked report {REPORT}")
    else:
        print(f"Note: {REPORT} exists but is not git-tracked; overwriting.")
REPORT.parent.mkdir(parents=True, exist_ok=True)
REPORT.write_text(text)
print("WROTE", REPORT, "chars", len(text))
