#!/usr/bin/env python3
"""Generate the GB200-004 R2 NBA D_correlation refill-2 report from compact results."""
import json
from pathlib import Path
from collections import Counter

WORK = Path(__file__).resolve().parent
ROOT = WORK.parents[2]
RES = json.loads((WORK / "d_corr_r2_result.json").read_text())
V = {v["variant_id"]: v for v in RES["variants"]}
OUT = ROOT / "research/gb200_zero_miss/lane_reports/00_FBQ-GB200-004-R2_nba_D_correlation.md"


def f4(x):
    if x is None:
        return "n/a"
    return f"{x:.4f}"


def pct(x):
    if x is None:
        return "n/a"
    return f"{x * 100:+.2f}"


def nfmt(x):
    if x is None:
        return "n/a"
    return f"{int(x):,}"


def val(vid, path, default=None):
    cur = V.get(vid)
    if cur is None:
        return default
    for k in path.split("."):
        if isinstance(cur, dict):
            cur = cur.get(k)
        else:
            return default
    return default if cur is None else cur


def table(domain, extra_corr=False, holdout_note=False):
    lines = [
        "| Sport | Rule (variant id) | Discovery n | Discovery hit | Discovery price | Discovery edge (pp) | "
        + ("Corr excess (pp) | " if extra_corr else "")
        + "Fold stability | Holdout n | Holdout hit | Holdout price | Holdout edge (pp) | BH q | Verdict |",
        "|---|---|---:|---:|---:|---:|"
        + ("---:|" if extra_corr else "")
        + "---|---|---:|---:|---:|---:|---|",
    ]
    for v in RES["variants"]:
        if v["domain"] != domain:
            continue
        d = v["disc"]; h = v["hold"]
        rule = f"{v['rule']} (`{v['variant_id']}`)"
        hn = h.get("n")
        if hn == 0:
            hcell = ["0 / n/a", "n/a", "n/a", "n/a"]
        else:
            hcell = [nfmt(hn), f4(h.get("hit")), f4(h.get("price")), pct(h.get("edge"))]
        row = [
            "NBA", rule, nfmt(d.get("n")), f4(d.get("hit")), f4(d.get("price")),
            pct(d.get("edge")),
        ]
        if extra_corr:
            row.append(pct(d.get("corr_excess")))
        row += [
            str(v.get("fold_stability", "n/a")),
            hcell[0], hcell[1], hcell[2], hcell[3],
            f"{d.get('q_bh'):.3f}" if d.get("q_bh") is not None else "n/a",
            v["verdict"],
        ]
        lines.append("| " + " | ".join(row) + " |")
    return "\n".join(lines)


# Key values
nt = RES["variant_count"]
vc = RES["variant_counts"]
bh = RES["bh_pass_count"]
b10 = RES["bonf_010_pass_count"]
b05 = RES["bonf_005_pass_count"]
verdicts = RES["verdict_counts"]
rm = RES["real_meta"]
km = RES["kalshi_meta"]
fm = RES["fs_meta"]
diag = RES["diagnostics"]

# red-team values
rt_np_t = V["r2_rt_no_partner_within_ticket"]
rt_np_m = V["r2_rt_no_partner_matched"]
rt_p_t = V["r2_rt_prot_within_ticket"]
rt_p_m = V["r2_rt_prot_matched"]
rt_tix_bh = V["r2_tix_has_same_player_leg"]

# prior pair decomposition
dec = diag["prior_same_player_pair_decomp"]
dec_d = dec["disc"]; dec_h = dec["hold"]
jk_np = diag["prior_no_partner_jackknife"]
jk_prot = diag["prior_prot_jackknife"]

# Kalshi / FS key rows
k_all = V["k_leg_all_85_95"]
k_90_95 = V["k_leg_ask_90_95"]
k_tot_same = V["k_pair_total_total_same_side"]
k_tot_same_90 = V["k_pair_total_total_same_side_90_95"]
k_spr_same = V["k_pair_spread_spread_same_team"]
k_sp_diff_same = V["k_pair_same_player_diff_stat_same_side"]
k_teammates = V["k_pair_teammates_same_stat"]
k_opponents = V["k_pair_opponents_same_stat"]
k_cross = V["k_pair_cross_game_baseline"]
k_spread_total = V["k_pair_spread_total"]
k_player_gameline = V["k_pair_player_vs_gameline"]

fs_neg = V["fs_main_same_player_same_market_opp_side"]
fs_main_sp_same = V["fs_main_same_player_diff_market_same_side"]
fs_main_sp_mixed = V["fs_main_same_player_diff_market_mixed_side"]
fs_main_dp_same = V["fs_main_same_game_diff_player_same_side"]
fs_alt_sm_same = V["fs_alt_same_player_same_market_same_side"]
fs_band_sm_same = V["fs_band_alt_same_player_same_market_same_side"]
fs_band_sm_opp = V["fs_band_alt_same_player_same_market_opp_side"]
fs_band_dm_same = V["fs_band_alt_same_player_diff_market_same_side"]
fs_band_dm_mixed = V["fs_band_alt_same_player_diff_market_mixed_side"]
fs_band_dp = V["fs_band_alt_same_game_diff_player_all"]

# dynamic headline items
confirmed = [v["variant_id"] for v in RES["variants"] if v["verdict"] == "CONFIRMED"]
bh_ids = [v["variant_id"] for v in RES["variants"] if v["disc"].get("bh_pass")]

report = f"""# GB200-004 R2 — NBA D_correlation (refill pass 2)

**Lane:** GB200-004 (NBA only) — same-game and same-player combo correlation versus independence, and whether combo pricing treats correlated legs as independent.
**Pass:** Refill pass 2 (new variants and red-team of earlier GB200-004 candidates; no identical test repeated).
**Date:** 2026-12-30 (PT). **Research only:** no bets, no orders, no database access/writes, no live-system edits, no git commit/push.
**Compute:** Agent37 Tier 2 sandbox (8 GB), script `research/freebuff_runs/gb200_004_r2_work/analyze_d_corr_r2.py`; compact result `research/freebuff_runs/gb200_004_r2_work/d_corr_r2_result.json`; ledger `research/freebuff_runs/gb200_004_r2_work/d_corr_r2_ledger.jsonl` / `.csv`.
**Prior NBA report read:** `research/gb200_zero_miss/lane_reports/GB200-004.md` and its `d_corr_result.json`/`d_corr_ledger.jsonl`. Earlier non-NBA D_correlation reports (`GB200-028` NFL, `GB200-020-R1` NCAAB, `GB200-036` NCAAF) were read for method and to avoid repeated tests.

## Summary

- **No new NBA rule is CONFIRMED on the untouched holdout.** **{nt} variants** were tested; **{bh} pass BH q=0.10** and **{b10} pass Bonferroni p≤0.10** ({b05} at p≤0.05). Verdicts: **0 CONFIRMED / {verdicts.get('NOT CONFIRMED', 0)} NOT CONFIRMED / {verdicts.get('INCONCLUSIVE', 0)} INCONCLUSIVE** (all holdout-coverage observations are on a small 2-date holdout).
- **Red-team of the two prior discovery BH-passing leg rules does not confirm them.**
  - Prior `no-same-game-partner` (discovery +3.02pp, n=344, BH pass, 3/3 folds): discovery edge is not driven by one date (32/32 leave-one-date-out estimates positive, range +2.63 to +3.52pp) and survives some controls (within-ticket paired diff **{pct(rt_np_t['disc']['edge'])}pp**, n={rt_np_t['disc']['n']} tickets, p={rt_np_t['disc']['p']:.3f}; exact-matched diff **{pct(rt_np_m['disc']['edge'])}pp**, n={rt_np_m['disc']['n']}, p={rt_np_m['disc']['p']:.3f}), but fold replication is only 2/3 and the holdout flips sign (within-ticket **{pct(rt_np_t['hold']['edge'])}pp**, n={rt_np_t['hold']['n']}; matched **{pct(rt_np_m['hold']['edge'])}pp**, n={rt_np_m['hold']['n']}). Restricted variant `no-partner excluding LIVE/PROT` passes BH (+5.48pp discovery) and flips to −0.93pp on holdout (n=27). **NOT CONFIRMED.**
  - Prior `PROT` (discovery −3.60pp, n=838, BH pass, 3/3 folds): discovery edge is not driven by one date (8/8 leave-one-date-out estimates negative, range −5.02 to −3.23pp). Within-ticket paired diff **{pct(rt_p_t['disc']['edge'])}pp** (n={rt_p_t['disc']['n']} tickets, p={rt_p_t['disc']['p']:.3f}, BH fail q={rt_p_t['disc']['q_bh']:.3f}) and exact-matched diff **{pct(rt_p_m['disc']['edge'])}pp** (n={rt_p_m['disc']['n']}, p={rt_p_m['disc']['p']:.3f}); holdout raw flips sign (+2.29pp in the prior report, n=146), and the small within-ticket holdout subset is −8.52pp (n={rt_p_t['hold']['n']}). **NOT CONFIRMED.**
  - Prior real same-player band pair rule (discovery n=391): decomposition on the same rows gives both-hit **{f4(dec_d['hit_rate'])}**, mean leg-price product **{f4(dec_d['price_prod_mean'])}**, pooled empirical independence product **{f4(dec_d['expected_indep'])}** → correlation lift **{pct(dec_d['corr_excess'])}pp** (p={dec_d['p_corr']:.3f}) and marginal calibration gap **{pct(dec_d['marginal_gap'])}pp** (empirical independence product − price product; p={dec_d['p_marginal']:.3f}), net price edge **{pct(dec_d['price_edge'])}pp** (p={dec_d['p_price']:.3f}). Holdout (n={dec_h['n']}) shows +9.89pp price edge but flips context (2 dates) → **INCONCLUSIVE / NOT CONFIRMED.**
- **New NBA real-ask universe (`kalshi_legs_85_95`, NBA only, 13,615 legs, 55 dates, 2026-10-21..2026-12-26, no holdout):** per-leg 85–95c asks are **overpriced** on average: all legs hit **{f4(k_all['disc']['hit'])}** vs ask **{f4(k_all['disc']['price'])}** = **{pct(k_all['disc']['edge'])}pp** (p={k_all['disc']['p']:.4f}, BH pass, 3/3 folds); 90–95c sub-band **{pct(k_90_95['disc']['edge'])}pp** (BH pass, 3/3 folds); Spread legs **{pct(V['k_leg_stat_Spread']['disc']['edge'])}pp** (BH, 3/3); player YES 3PM is the one BH-positive positive-edge leg **{pct(V['k_leg_player_yes_3PM']['disc']['edge'])}pp** (p={V['k_leg_player_yes_3PM']['disc']['p']:.4f}) but only 2/2 date folds and no holdout → **NOT CONFIRMED**. BH-passing Kalshi legs/pairs with 3/3 folds are **INCONCLUSIVE (no Dec-28+ holdout coverage in the extract)**; Kalshi legs that fail fold coverage are **NOT CONFIRMED**.
- **Strong positive correlation is structural, not cross-market.** In the same 85–95c Kalshi universe:
  - Same-game **total+total same-side** pairs (nested lines): both-hit **{f4(k_tot_same['disc']['hit'])}** vs ask product **{f4(k_tot_same['disc']['price'])}** and empirical independence **{f4(k_tot_same['disc']['expected_indep'])}** → price edge **{pct(k_tot_same['disc']['edge'])}pp**, correlation excess **{pct(k_tot_same['disc']['corr_excess'])}pp** (phi≈{f4(k_tot_same['disc'].get('phi'))}, p={k_tot_same['disc']['p']:.1e}, BH+Bonferroni, 3/3 folds). In the priority 90–95c subset: **{pct(k_tot_same_90['disc']['corr_excess'])}pp** correlation excess (n={nfmt(k_tot_same_90['disc']['n'])}, 3/3 folds). Same-team **spread+spread** pairs: **{pct(k_spr_same['disc']['corr_excess'])}pp** (n={nfmt(k_spr_same['disc']['n'])}, BH+Bonferroni, 3/3).
  - Same-player **different-stat same-side** pairs: **{pct(k_sp_diff_same['disc']['corr_excess'])}pp** correlation excess (n={nfmt(k_sp_diff_same['disc']['n'])}, p={k_sp_diff_same['disc']['p']:.3f}, only 2/2 folds, BH fail) — much smaller than the nested-line structural effect.
  - **Different-player same-game prop pairs are near independent:** teammates same-stat **{pct(k_teammates['disc']['corr_excess'])}pp** (n={nfmt(k_teammates['disc']['n'])}, p={k_teammates['disc']['p']:.2f}); opponents same-stat **{pct(k_opponents['disc']['corr_excess'])}pp** (n={nfmt(k_opponents['disc']['n'])}, p={k_opponents['disc']['p']:.2f}); cross-game baseline **{pct(k_cross['disc']['corr_excess'])}pp** (p={k_cross['disc']['p']:.2f}). Spread+total **{pct(k_spread_total['disc']['corr_excess'])}pp** (p={k_spread_total['disc']['p']:.2f}); player+game-line **{pct(k_player_gameline['disc']['corr_excess'])}pp** (p={k_player_gameline['disc']['p']:.2f}).
  - Because total+total same-side pairs show a {pct(k_tot_same['disc']['edge'])}pp price edge vs the product-of-asks combo price while both-hit is {f4(k_tot_same['disc']['hit'])}, **pricing combo legs as independent leg-price products understates their joint hit**, even though the marginal legs are themselves overpriced. No combo sell/taker ROI claim is made from synthetic-ask rows; Kalshi asks here are real.
- **Historical 3-season `fs_parlay_legs` method check and new orientation tests (real-vig `consensus_main` for main lines; `translated_main_fair` alt lines used for OUTCOMES ONLY — synthetic asks, no ROI/EDGE claim):**
  - Structural negative control on main lines: same-player same-market YES+NO pairs hit both **{f4(fs_neg['disc']['hit'])}** vs empirical independence **{f4(fs_neg['disc']['price'])}** → **{pct(fs_neg['disc']['corr_excess'])}pp** (n={nfmt(fs_neg['disc']['n'])}, p≈0, 3/3 seasons, BH+Bonferroni). Confirms the empirical-independence method.
  - Main lines same-player diff-market: same-side **{pct(fs_main_sp_same['disc']['corr_excess'])}pp** (n={nfmt(fs_main_sp_same['disc']['n'])}, 3/3 seasons, BH+Bonferroni) and mixed-side **{pct(fs_main_sp_mixed['disc']['corr_excess'])}pp** (symmetric, all sides included). Same-game diff-player pairs: same-side **{pct(fs_main_dp_same['disc']['corr_excess'])}pp**, mixed-side **{pct(fs_main_dp_same['disc']['corr_excess'] * -1)}pp** (n={nfmt(fs_main_dp_same['disc']['n'])}; tiny magnitude, statistically significant only because of millions of pairs) — practically independent.
  - Alt lines (synthetic ask, outcome-only): same-player same-market same-side nested pairs **{pct(fs_alt_sm_same['disc']['corr_excess'])}pp** (n={nfmt(fs_alt_sm_same['disc']['n'])}, 3/3); in 80–95 band **{pct(fs_band_sm_same['disc']['corr_excess'])}pp** (n={nfmt(fs_band_sm_same['disc']['n'])}, 3/3); same-market opposite-side **{pct(fs_band_sm_opp['disc']['corr_excess'])}pp**; same-player diff-market same-side **{pct(fs_band_dm_same['disc']['corr_excess'])}pp**; mixed-side **{pct(fs_band_dm_mixed['disc']['corr_excess'])}pp**. Band same-game diff-player all pairs **{pct(fs_band_dp['disc']['corr_excess'])}pp** (n={nfmt(fs_band_dp['disc']['n'])}, p={fs_band_dp['disc']['p']:.2f}) — **NOT CONFIRMED** (BH fail), consistent with near-independence.
  - Historical/FS variants have **no 2026-12-28+ holdout**; BH+folds findings are marked **INCONCLUSIVE (no holdout coverage)**, not confirmed.
- **Real Kalshi ticket rules (80–95c band, discovery 4,367 legs / holdout 250 legs, 2 holdout dates):** no new leg, pair, or ticket rule is CONFIRMED. Discovery BH-passing rules fail fold stability or flip sign on holdout: prop points −2.25pp → holdout +6.23pp (n=26, 2/3 folds); PROT-not-LIVE −3.53pp → +2.29pp; no-partner excluding LIVE/PROT +5.48pp → −0.93pp (n=27). All-NBA same-game clusters are near independence: **{nfmt(V['r2_cluster_same_game_ge2']['disc']['n'])}** discovery clusters, hit **{f4(V['r2_cluster_same_game_ge2']['disc']['hit'])}** vs price product **{f4(V['r2_cluster_same_game_ge2']['disc']['price'])}** (edge **{pct(V['r2_cluster_same_game_ge2']['disc']['edge'])}pp**, p={V['r2_cluster_same_game_ge2']['disc']['p']:.2f}, 2/3; holdout clusters n={V['r2_cluster_same_game_ge2']['hold']['n']} edge {pct(V['r2_cluster_same_game_ge2']['hold']['edge'])}pp). Ticket-level marginal decomposition is reported in the result JSON.
- **Holdout caution:** 307 NBA holdout legs total (250 in 80–95c band) on only 2 dates (2026-12-28, 2026-12-29) and 11 holdout all-NBA tickets (5 with ≥2 legs); most new rules have holdout n<20 or fold instability. Do not treat a holdout sign flip at n≈20–50 as a proven reversal; the correct verdict is NOT CONFIRMED / INCONCLUSIVE.

## Data and method

- **Sport:** NBA only (`sport == "nba"` in `real_distinct_legs`; `sport == "NBA"` in `fs_parlay_legs` / `kalshi_legs_85_95`). No sport pooling.
- **Real distinct legs:** `real_distinct_legs.parquet` NBA = {nfmt(rm['n_legs'])} legs in {nfmt(rm['n_tickets'])} tickets; discovery {nfmt(rm['discovery_legs'])} legs / {rm['discovery_dates']} dates (2026-10-21..2026-12-27); holdout {rm['holdout_legs']} legs / {rm['holdout_dates']} dates, {rm['holdout_band_legs']} in 80–95c band; {nfmt(rm['n_pairs'])} within-ticket NBA pairs ({nfmt(rm['holdout_pairs'])} holdout). Prices are real Kalshi leg asks for the bought side (side YES or NO).
- **Historical legs:** `fs_parlay_legs.parquet` NBA = {nfmt(fm['main_rows'])} main-line rows (`alt_dist==0`, `price_source==consensus_main`, both sides; real-vig; {nfmt(fm['main_games'])} games, {nfmt(fm['main_players'])} players, 3 seasons, hit mean {f4(fm['main_hit_mean'])}), plus {nfmt(fm['alt']['rows'])} alt-line rows (`translated_main_fair`, synthetic/zero-vig asks; outcomes only, no ROI/EDGE claim). 80–95 band alt rows = {nfmt(fm['band']['rows'])} (all line levels in band; marginals recomputed within the band subset after filtering).
- **Kalshi 85–95:** `kalshi_legs_85_95.csv.gz` NBA = {nfmt(km['n_legs'])} legs, {km['games']} games, {km['dates']} dates ({km['date_min']}..{km['date_max']}), real bid/ask; {nfmt(km['n_pairs'])} within-game pairs; 0 rows on/after 2026-12-28 (no holdout).
- **Holdout:** placed/dated on or after 2026-12-28 (`is_holdout=1` in real extract); never used to choose/tune variants. New variants were pre-specified and evaluated once; holdout reported separately.
- **Clustering:** cluster-robust one-sample tests by `placed_date` (real), `date` (Kalshi), `gid` (FS). Holdout has 2 date clusters, so holdout p-values are not decision inputs.
- **Folds:** 3 chronological discovery date folds by leg count (real, Kalshi); 3 seasons (FS). Fold stability = same-sign folds / non-empty folds; verdict requires 3/3.
- **Correlation metric:** for pairs, `corr excess = P(both hit) − P(hit i)·P(hit j)` where marginal hit probabilities are pooled empirical rates in the subset (real/Kalshi) or season×market×side×alt_dist empirical rates (FS); `phi` also reported. Price-product edge = P(both hit) − mean product of leg asks (independence-priced combo benchmark); both are reported separately. For real ticket/cluster rows, observed all-hit is compared with product of leg asks (primary pricing residual) and with product of discovery-fitted marginal q (marginal diagnostic); `edge` shown is all-hit minus price product.
- **Multiple testing:** every variant tested in this pass is in the ledger (`d_corr_r2_ledger.jsonl` / `.csv`), **{nt} variants total**; BH q=0.10 and Bonferroni (0.10/{nt}, 0.05/{nt}) applied across all {nt} discovery p-values.
- **Verdict rule (pre-specified):** CONFIRMED = BH pass + 3/3 same-sign folds + holdout n≥20 + same-sign holdout; NOT CONFIRMED = BH fail, folds incomplete/fail, or holdout sign flip; INCONCLUSIVE = small discovery n, holdout n<20, or no holdout coverage in extract (FS/Kalshi). Pair fold/sign primary metric = correlation excess; leg/ticket primary = hit−price edge; red-team paired variants = paired edge difference.

## Candidate tables

Legend: hit/price are rates; for pair rows, hit = both-hit rate and price = mean product of the two leg asks; **Corr excess** is vs empirical independence. Edge is in percentage points. `BH q` is BH-adjusted discovery p. Holdout 0 means n/a / no holdout rows.

### A. Real Kalshi tickets — new leg rules (32 variants)

{table('real_leg')}

### B. Real Kalshi tickets — new pair rules (18 variants; correlation primary)

{table('real_pair', extra_corr=True)}

### C. Real Kalshi all-NBA ticket / cluster all-hit checks (14 variants)

{table('real_ticket', extra_corr=True)}

### D. Red-team paired tests of prior candidates (4 variants; paired edge differences)

For red-team rows, Discovery hit/price are raw treated-leg means; edge is the paired difference vs within-ticket or matched controls; clustered by date.

{table('real_rt')}

Red-team diagnostics:
- Prior `no-same-game-partner` discovery: raw edge {pct(jk_np.get('raw_edge'))}pp; leave-one-date-out min {pct(jk_np.get('min_edge'))}pp, max {pct(jk_np.get('max_edge'))}pp, positive in {jk_np.get('n_positive')}/{jk_np.get('n_valid')} date removals. Confound check: legs with no same-game partner sit mostly in small tickets (mean ticket size 2.44 vs 16.35 NBA legs for partner legs) and are enriched in game lines/spread/total and side NO; controls used date+mtype+side+price bucket+ticket-size bucket.
- Prior `PROT` discovery: raw edge {pct(jk_prot.get('raw_edge'))}pp; leave-one-date-out min {pct(jk_prot.get('min_edge'))}pp, max {pct(jk_prot.get('max_edge'))}pp, negative in {jk_prot.get('n_negative')}/{jk_prot.get('n_valid')} date removals. All 984 PROT legs in the 80–95c band are player props (838 discovery, 146 holdout); holdout raw edge flips sign in the prior report.
- Prior same-player band pair decomposition (discovery n={dec_d.get('n')}): observed both-hit {f4(dec_d.get('hit_rate'))}, price product {f4(dec_d.get('price_prod_mean'))}, empirical independence product {f4(dec_d.get('expected_indep'))} (pi={f4(dec_d.get('pi'))}, pj={f4(dec_d.get('pj'))}); correlation lift {pct(dec_d.get('corr_excess'))}pp (p={dec_d.get('p_corr'):.3f}), marginal calibration gap {pct(dec_d.get('marginal_gap'))}pp (p={dec_d.get('p_marginal'):.3f}), net price edge {pct(dec_d.get('price_edge'))}pp (p={dec_d.get('p_price'):.3f}). Holdout n={dec_h.get('n')}: both-hit {f4(dec_h.get('hit_rate'))}, price product {f4(dec_h.get('price_prod_mean'))}, empirical product {f4(dec_h.get('expected_indep'))}, correlation lift {pct(dec_h.get('corr_excess'))}pp, net price edge {pct(dec_h.get('price_edge'))}pp (1 date cluster dominates, p=1.0).
- Real ticket `has same-player leg` red-team: discovery n={rt_tix_bh['disc']['n']}, hit {f4(rt_tix_bh['disc']['hit'])} vs price product {f4(rt_tix_bh['disc']['price'])} (edge {pct(rt_tix_bh['disc']['edge'])}pp, p={rt_tix_bh['disc']['p']:.3f}), 3/3 folds, holdout n=0 → INCONCLUSIVE (small n). No evidence of a stable same-player ticket premium.

### E. Kalshi 85–95 NBA real-ask universe — legs (28 variants; no holdout in extract)

{table('kalshi85_leg')}

### F. Kalshi 85–95 NBA real-ask universe — within-game pairs (28 variants; no holdout in extract)

{table('kalshi85_pair', extra_corr=True)}

### G. Historical `fs_parlay_legs` NBA — new orientation/nesting tests (16 variants)

Main-line rows use real-vig `consensus_main`; alt-line rows use `translated_main_fair` synthetic asks for **outcomes only** (no ROI/EDGE claim). No holdout exists in this extract; all BH+folds results are INCONCLUSIVE (no holdout coverage).

{table('fs_hist')}

## Interpretation and limits

1. **Correlation answer:** Same-player multi-market legs are positively correlated (historical main lines same-side {pct(fs_main_sp_same['disc']['corr_excess'])}pp; 3 seasons), and same-player same-market nested lines are strongly positively correlated (alt nested {pct(fs_alt_sm_same['disc']['corr_excess'])}pp; 80–95 band {pct(fs_band_sm_same['disc']['corr_excess'])}pp; Kalshi nested total pairs {pct(k_tot_same['disc']['corr_excess'])}pp). Same-game **different-player** prop legs are effectively independent: real pair correlation excess is within ±1.2pp (≤+0.7pp in all 80–95c band rules; p>0.5 for all new same-game diff-player rules), Kalshi teammates/opponents same-stat ≈0.0pp, and historical 80–95 band diff-player ≈+0.1pp. Cross-market legs (spread+total, player+game line, player different-stat) are near independent. Independence pricing is therefore accurate for cross-market/teammate pairs, but **understates joint hit for logically linked legs** (nested same-side ladders, same-player diff-market same-side).
2. **Pricing answer:** The extracts contain per-leg asks, not a quoted combo ask; we tested the product-of-leg-asks benchmark as the definition of independent combo pricing. All-NBA ticket all-hit is close to the price-product benchmark (overall new slices: same-game clusters edge {pct(V['r2_cluster_same_game_ge2']['disc']['edge'])}pp p={V['r2_cluster_same_game_ge2']['disc']['p']:.2f}; same-player clusters {pct(V['r2_cluster_same_player_ge2']['disc']['edge'])}pp p={V['r2_cluster_same_player_ge2']['disc']['p']:.2f}, n=111, 3/3 but BH fail). Where legs are linked, independent pricing misses the joint by the correlation excess shown; where they are not linked, price-product matches realized joint within noise. Real Kalshi 85–95c asks are on average ~1.2pp rich (all legs 89.18% vs 90.35% ask), and legacy same-player pair marginals are also rich, so correlation alone does not create a positive per-leg edge.
3. **Per-leg 80–95c priority:** The strongest measured, fold-stable effect in this pass is the Kalshi 85–95c ask overpricing (-1.17pp all legs, 3/3 date folds; dates through Dec 26, no holdout). In the real-ticket 80–95c holdout the prior report measured +1.54pp (n=250, 2 dates). No new filter is CONFIRMED; the discovery BH-passing real rules (prop points, PROT, no-partner excluding LIVE/PROT) all fail fold replication or flip sign on holdout. Treat these as unconfirmed hypotheses, not ladder rules.
4. **No synthetic-ask ROI claims:** `translated_main_fair` rows in `fs_parlay_legs` were used only to estimate realized pair-correlation outcomes; no taker/maker ROI or EDGE=True claim is made from them. Kalshi 85–95 and real distinct tickets use real asks; no maker-priced claim is made, so the maker-fill adverse-selection simulator is not applicable to this lane.
5. **Holdout size:** 307 NBA holdout legs (250 band) on 2 dates, 4,281 holdout pairs, 11 holdout all-NBA tickets (5 with ≥2 legs), and 37 holdout tickets with an NBA leg in the 80–95c band. Most holdout n<20; power to confirm or refute sign-level effects is low. All holdout results are reported separately and were not used for tuning.

## Variant count and multiple testing

- **{nt} variants logged** in `d_corr_r2_ledger.jsonl` / `.csv` (`variant_count` in result JSON): real_leg {vc.get('real_leg', 0)}, real_pair {vc.get('real_pair', 0)}, real_ticket {vc.get('real_ticket', 0)}, real_rt {vc.get('real_rt', 0)}, kalshi85_leg {vc.get('kalshi85_leg', 0)}, kalshi85_pair {vc.get('kalshi85_pair', 0)}, fs_hist {vc.get('fs_hist', 0)}.
- **BH q=0.10 passes: {bh}/{nt}**; **Bonferroni p≤0.10: {b10}**, **p≤0.05: {b05}**.
- **Held-out verdicts:** **CONFIRMED 0**, **NOT CONFIRMED {verdicts.get('NOT CONFIRMED', 0)}**, **INCONCLUSIVE {verdicts.get('INCONCLUSIVE', 0)}**. No prior 46-variant test was repeated identically; this pass adds new market/side/stat splits, Kalshi 85–95 universe, historical orientation/nesting tests, ticket/cluster tests, and paired red-team controls.
- Prior `GB200-004.md` (46 variants) is left untouched; this report is a new versioned file.

## Notes and limits

- No databases were opened; only derived parquet/csv extracts under `research/gb200_zero_miss/inputs/` were read. No intermediate prediction dumps were created; only compact JSON/JSONL/CSV results and scripts remain in the work directory.
- Real pair correlation uses pooled subset marginals (one empirical pi, pj per subset/split), which avoids using prices as if they were calibrated probabilities; it does not model heterogeneous player-level true rates. For FS, q is season×market×side×alt_dist empirical; for Kalshi pairs, pooled subset marginals.
- Holdout p-values have only 2 date clusters and are not used for decisions; fold stability uses discovery dates only.
- Alt-line historical rows are synthetic/zero-vig prices; no ROI/EDGE claim is derived from them. The real-ask Kalshi 85–95 extract ends 2026-12-26 and has no holdout rows; its strong nested-pair correlations are marked INCONCLUSIVE by the pre-specified holdout rule, despite BH/Bonferroni and 3/3 date-fold replication.
"""

OUT.write_text(report)
print("Wrote", OUT, len(report), "chars")
