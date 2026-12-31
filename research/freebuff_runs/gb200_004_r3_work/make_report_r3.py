#!/usr/bin/env python3
"""Generate GB200-004 R3 NBA D_correlation report from compact result JSON."""
import json
from pathlib import Path
from collections import Counter

WORK = Path("/workspace/master-betting/research/freebuff_runs/gb200_004_r3_work")
REPORT = Path("/workspace/master-betting/research/gb200_zero_miss/lane_reports/00_FBQ-GB200-004-R3_nba_D_correlation.md")
r = json.loads((WORK / "d_corr_r3_result.json").read_text())
variants = r["variants"]
diag = r["diagnostics"]


def fmt_rate(x):
    return "n/a" if x is None else f"{x:.4f}"


def fmt_pp(x):
    return "n/a" if x is None else f"{x*100:+.2f}"


def fmt_n(x):
    return "n/a" if x is None else f"{int(x):,}"


def fmt_p(x):
    if x is None:
        return "n/a"
    if x == 0:
        return "0.000"
    if x < 0.001:
        return f"{x:.2e}"
    return f"{x:.3f}"


def table_for(domains, title, note=None, corr=True):
    lines = [f"### {title}", ""]
    if note:
        lines += [note, ""]
    if corr:
        lines.append("| Sport | Rule (variant id) | Discovery n | Discovery hit | Discovery price | Discovery edge (pp) | Corr excess (pp) | Fold stability | Holdout n | Holdout hit | Holdout price | Holdout edge (pp) | Holdout corr (pp) | BH q | Verdict |")
        lines.append("|---|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---|")
    else:
        lines.append("| Sport | Rule (variant id) | Discovery n | Discovery hit | Discovery price | Discovery edge (pp) | Fold stability | Holdout n | Holdout hit | Holdout price | Holdout edge (pp) | BH q | Verdict |")
        lines.append("|---|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---|")
    for v in variants:
        if v["domain"] not in domains:
            continue
        d = v["disc"]; h = v["hold"]
        label = f"{v['rule']} (`{v['variant_id']}`)"
        if corr:
            row = [ "NBA", label, fmt_n(d.get("n")), fmt_rate(d.get("hit")), fmt_rate(d.get("price")),
                    fmt_pp(d.get("edge")), fmt_pp(d.get("corr_excess")), str(v.get("fold_stability")),
                    fmt_n(h.get("n")), fmt_rate(h.get("hit")), fmt_rate(h.get("price")),
                    fmt_pp(h.get("edge")), fmt_pp(h.get("corr_excess")), fmt_p(d.get("q_bh")), v["verdict"] ]
        else:
            row = [ "NBA", label, fmt_n(d.get("n")), fmt_rate(d.get("hit")), fmt_rate(d.get("price")),
                    fmt_pp(d.get("edge")), str(v.get("fold_stability")),
                    fmt_n(h.get("n")), fmt_rate(h.get("hit")), fmt_rate(h.get("price")),
                    fmt_pp(h.get("edge")), fmt_p(d.get("q_bh")), v["verdict"] ]
        lines.append("| " + " | ".join(row) + " |")
    lines.append("")
    return "\n".join(lines)


def getv(vid):
    for v in variants:
        if v["variant_id"] == vid:
            return v
    raise KeyError(vid)


conf = getv("r3_pair_same_player_diff_mtype_same_side_all_expanded")
kalshi_meta = diag["kalshi_meta"]
real_meta = diag["real_meta"]
pre_meta = real_meta["pre_slice_meta"]
fs_meta = diag["fs_meta"]
jk = diag["kalshi_structural_jackknife"]

# key retrieved values for narrative
v_total_yes = getv("k3_pair_total_same_side_yes_yes")
v_total_no = getv("k3_pair_total_same_side_no_no")
v_total_g2 = getv("k3_pair_total_same_side_gap_le2")
v_total_g36 = getv("k3_pair_total_same_side_gap_3_6")
v_total_g7 = getv("k3_pair_total_same_side_gap_ge7")
v_sp_no = getv("k3_pair_spread_same_team_same_side_no_no")
v_sp_g2 = getv("k3_pair_spread_same_team_same_side_gap_le2")
v_sp_g36 = getv("k3_pair_spread_same_team_same_side_gap_3_6")
v_sp_g7 = getv("k3_pair_spread_same_team_same_side_gap_ge7")
v_tot_opp = getv("k3_pair_total_coherent_opp_gap_le44")
v_tot_opp2 = getv("k3_pair_total_coherent_opp_gap_45_50")
v_tot_opp3 = getv("k3_pair_total_coherent_opp_gap_gt50")
v_lad_tot = getv("k3_ladder_total_same_side_len2plus")
v_lad_tot3 = getv("k3_ladder_total_same_side_len3plus")
v_lad_tot_yes = getv("k3_ladder_total_yes_len2plus")
v_lad_tot_no = getv("k3_ladder_total_no_len2plus")
v_lad_tot_no4 = getv("k3_ladder_total_no_len4plus")
v_lad_sp = getv("k3_ladder_spread_same_team_same_side_len2plus")
v_lad_sp3 = getv("k3_ladder_spread_same_team_same_side_len3plus")
v_lad_sp_no = getv("k3_ladder_spread_same_team_no_len2plus")
v_leg_nested = getv("k3_leg_has_nested_partner")
v_leg_hi = getv("k3_leg_nested_higher_price_leg")
v_leg_lo = getv("k3_leg_nested_lower_price_leg")
v_leg_sp = getv("k3_leg_spread_nested_partner")
v_leg_9095 = getv("k3_leg_nested_partner_90_95")
v_leg_me = getv("k3_leg_has_me_partner")
v_leg_tpm = getv("k3_pair_same_player_diff_stat_same_side_pts_tpm")
v_fs_main_ss = getv("fs_main_same_game_diff_player_same_market_same_side")
v_fs_main_mx = getv("fs_main_same_game_diff_player_same_market_mixed_side")
v_fs_alt_coh = getv("fs_alt_same_player_same_market_coherent_opp")
v_fs_alt_g1 = getv("fs_alt_same_player_same_market_same_side_gap_le1")
v_fs_alt_g2 = getv("fs_alt_same_player_same_market_same_side_gap_gt1")
v_fs_b_g1 = getv("fs_band_alt_same_player_same_market_same_side_gap1")
v_fs_b_g2 = getv("fs_band_alt_same_player_same_market_same_side_gap_ge2")
v_fs_b_coh1 = getv("fs_band_alt_same_player_same_market_coherent_gap_le8")
v_fs_b_coh2 = getv("fs_band_alt_same_player_same_market_coherent_gap_gt8")
v_fs_pts_tpm = getv("fs_band_alt_same_player_diff_market_same_side_pts_tpm")
v_fs_pts_reb = getv("fs_band_alt_same_player_diff_market_same_side_pts_reb")
v_fs_pts_ast = getv("fs_band_alt_same_player_diff_market_same_side_pts_ast")
v_fs_reb_ast = getv("fs_band_alt_same_player_diff_market_same_side_reb_ast")
v_fs_reb_tpm = getv("fs_band_alt_same_player_diff_market_same_side_reb_tpm")
v_fs_ast_tpm = getv("fs_band_alt_same_player_diff_market_same_side_ast_tpm")
v_pre_np = getv("r3_pre_leg_band_no_partner_excl_live_prot")
v_pre_prot = getv("r3_pre_leg_band_prot_not_live")
v_pre_pts = getv("r3_pre_leg_band_prop_pts")
v_pre_base = getv("r3_pre_leg_band_baseline_80_95")
v_pre_pair = getv("r3_pre_pair_same_player_diff_mtype_band_same_side")

report = f"""# GB200-004 R3 — NBA D_correlation (refill pass 3)

**Lane:** GB200-004 (NBA only) — same-game and same-player combo correlation versus independence, and whether combo pricing treats correlated legs as independent.
**Pass:** Refill pass 3 (new variants and red-team of earlier GB200-004 candidates; no identical test repeated).
**Date:** 2026-12-30 (PT). **Research only:** no bets, no orders, no database access/writes, no live-system edits, no git commit/push.
**Compute:** Offloaded to Runpod via the automatic fleet router (provider=runpod, 8 GB; job wall 275 s, estimated cost $0.069; Runpod was used first per CoS-108). Script `research/freebuff_runs/gb200_004_r3_work/analyze_d_corr_r3.py`; compact result `d_corr_r3_result.json`; multiple-testing ledger `d_corr_r3_ledger.jsonl` / `.csv`; report generator `make_report_r3.py`.
**Prior reports read:** `GB200-004.md` (pass 1), `00_FBQ-GB200-004-R2_nba_D_correlation.md` (pass 2), and sibling D_correlation reports (NFL 028-R2, NHL 012-R2, NCAAB 020-R2, NCAAF 036-R2) for method and to avoid repeated tests.

## Summary

- **118 variants tested; 41 pass BH q=0.10; 30 pass Bonferroni p<=0.10 and p<=0.05. Verdicts: 1 CONFIRMED / 56 NOT CONFIRMED / 61 INCONCLUSIVE.** No new positive-edge per-leg ladder rule is CONFIRMED.
- **ONE correlation rule is CONFIRMED under the pre-specified rule** (`r3_pair_same_player_diff_mtype_same_side_all_expanded`): real-ticket same-player different-market same-side pairs (all prices, expanded discovery with the preholdout extract), discovery n=528, both-hit 0.7311 vs price product 0.7692 (price-product edge **-3.81pp**), **correlation excess +6.83pp** (p=0.0229, BH q=0.0676, Bonferroni fail), 3/3 time folds (+3.62 / +9.06 / +16.09pp); holdout n=39, both-hit 0.8718 vs price product 0.8771, **correlation excess +1.97pp** (same sign). **Caveats:** holdout has only one date cluster (p=1.0), the price-product edge is negative in both discovery and holdout (the same-player legs are overpriced on marginals), and the result confirms only that independence pricing understates the joint hit, not a tradeable leg edge. The 80-95c subset of the same rule (expanded n=336, corr +6.42pp, 3/3 folds) fails BH (q=0.180) and its holdout corr is 0.00pp (n=20, price edge +9.89pp) -> NOT CONFIRMED.
- **Red-team of R2's BH-passing real ticket rules on the independent `real_legs_preholdout` extract (8,050 valid NBA legs, 256 tickets, Dec 1-27, no holdout) does not replicate them:** 80-95c baseline edge -0.22pp (n=6,860); no-partner excluding LIVE/PROT **-0.01pp** (n=75); PROT-not-LIVE **-1.31pp** (n=2,661); points prop **-1.56pp** (n=1,235); prior same-player diff-market band pair both-hit 0.6789 vs price 0.8013 (edge -12.24pp, corr excess +11.33pp, n=109, 3/3 folds). All BH fail (q>=0.58). Treat R2's real-ticket discovery candidates as **NOT CONFIRMED**.
- **Structural nested-line correlation strongly dominates and replicates across every split, but has no Dec-28+ holdout coverage** (Kalshi 85-95 NBA real-ask universe: 13,615 legs, 393 games, 55 dates, 0 holdout rows):
  - **Total+total nested same-side pairs** (over+over or under+under): YES+YES both-hit 0.8666 vs 0.8255 price product, correlation excess **+8.11pp** (n=4,529); NO+NO **+5.90pp** (n=4,831); all gap bins BH+Bonferroni 3/3 folds: gap<=2 **+8.12pp** (n=3,371), gap 3-6 **+6.75pp** (n=4,426), gap>=7 **+5.04pp** (n=1,563). Combined raw +6.96pp; leave-one-date-out positive in **55/55** dates.
  - **Same-team spread+spread nested same-side NO+NO**: both-hit 0.8611 vs 0.8255 price product, correlation excess **+8.48pp** (n=5,549, BH+Bonferroni, 3/3 folds); gap<=2 **+9.32pp** (n=2,536), gap 3-6 **+7.95pp** (n=2,711), gap>=7 **+6.02pp** (n=323); leave-one-date-out positive in **29/29** dates. YES+YES has only n=21 (INCONCLUSIVE).
  - **Total opposite-side pairs in 85-95c are always coherent intervals (over low + under high); mutually exclusive pairs cannot both have 85-95c asks, so none exist (n=0).** Their correlation excess is slightly negative in every gap bin (-1.48 / -0.82 / -0.44pp, BH fail; raw -1.09pp, 55/55 dates negative) because the failures are at opposite tails; their price-product edge is -2.0 to -3.6pp (marginal overpricing).
  - **All of these Kalshi structural findings are INCONCLUSIVE by the pre-specified holdout rule (no 2026-12-28+ rows in the extract), despite BH/Bonferroni and 3/3 fold replication.** They are not tradeable per-leg edges: in the same universe, legs with a nested partner are still overpriced vs ask (nested partner leg edge **-1.63pp**, n=7,709, BH q=0.0527, 3/3 folds; higher-price nested leg -1.67pp; lower-price nested leg -1.57pp; spread nested partner -2.60pp, n=3,333, 3/3; 90-95c nested partner -1.79pp, n=4,931, BH q=0.028, 3/3).
- **Independent-pricing benchmark understates joint hit for nested ladders by a large structural margin (no combo ask in extract; benchmark is the product of leg asks):** total same-side nested ladders >=2 legs all-hit **0.8474** vs product of leg asks **0.5942** = **+25.32pp** (corr excess vs pooled empirical marginals +28.19pp, n=780, BH+Bonferroni, 3/3 folds); >=3 legs +25.34pp (n=774); YES ladders +23.46pp (n=389); NO ladders +27.18pp (n=391); NO >=4 legs +27.94pp (n=378). Same-team spread nested ladders >=2 legs all-hit **0.8455** vs price product **0.6680** = **+17.75pp** (corr +25.11pp, n=796, 3/3); >=3 +17.94pp (n=773); NO +17.86pp (n=779). This is mechanical redundancy: if a combo were priced as the product of independent leg prices it would massively underprice these nested ladders; it is not evidence that Kalshi quotes combos at that product, and the legs themselves remain ask-rich.
- **Same-game different-player legs stay near independent across every new cut:** Kalshi teammate same-stat pair corr excess **+0.11pp** (90-95c) / **-0.08pp** (85-90c); opponent same-stat **-0.16pp** / **-0.20pp** (all BH fail, n=4k-6k each). FS band alt same-game diff-player same-stat same-side **+0.11pp** (n=2.87M), same-stat mixed **+0.22pp**, diff-stat same-side **+0.08pp** (n=7.09M), diff-stat mixed **+0.08pp** (all BH fail). FS main-line same-game diff-player same-market same-side **-0.25pp** and mixed **+0.25pp** (n=1.01M each; BH+Bonferroni due to huge n, magnitude tiny) -> practically independent.
- **Same-player correlation is concentrated in PTS+3PM and same-market nested ladders, not in generic same-player pairs:** Kalshi 85-95 same-player diff-stat same-side by market pair: PTS+3PM **+3.85pp** corr (n=1,090, p=0.0025, BH q=0.0095, only 2/2 non-empty folds because one date fold has no pairs -> NOT CONFIRMED folds incomplete); PTS+REB +1.49pp (BH fail), PTS+AST +0.37pp, REB+AST +0.90pp; band splits both90-95 +1.24pp, both85-90 +0.99pp; quote <=60m +1.28pp; width splits ~1.28pp. FS band alt same-player diff-market same-side by market pair: PTS+3PM **+4.68pp** (n=69,031, BH+Bonferroni, 3/3), PTS+REB +1.13pp, REB+AST +0.98pp, REB+3PM +1.05pp, PTS+AST +0.27pp (BH fail), AST+3PM +0.22pp (BH fail). FS alt same-player same-market same-side nested pairs: all alt gap<=1 **+10.38pp** (n=493,104) vs gap>1 **+6.38pp** (n=977,342); band 80-95 gap1 **+8.10pp** (n=101,397) vs gap>=2 **+7.51pp** (n=39,943); band coherent interval negative **-2.38pp** (gap<=8) / **-2.29pp** (gap>8); full-alt coherent opposite **-5.67pp** (n=1,603,853); mutually exclusive opposite pairs n=0 in the FS alt extract. All FS alt rows use synthetic `translated_main_fair` asks for **outcomes only** (no ROI/EDGE claim) and have **no holdout** -> BH+fold positives are INCONCLUSIVE.
- **Real-ticket structural pairs are too sparse to judge:** combined real discovery (10,150 legs, 39,489 same-game pairs) has only 7 nested total pairs, 1 mutually exclusive total pair, 0 same-team spread nested pairs; holdout has 2 nested total pairs, 3 linked pairs, 1 nested spread pair. Cross-team team_total same-side pairs (n=81 discovery, +9.69pp price edge, corr +1.83pp, p=0.84 BH fail; holdout n=3, -16.45pp) are NOT CONFIRMED. All small-n structural real rules are INCONCLUSIVE.
- **Holdout is still small:** 307 NBA holdout legs (250 in 80-95c band), 37 holdout tickets, 968 holdout pairs, 2 dates (2026-12-28/29); the one confirmed rule's 39 holdout pairs fall on a single date cluster. Do not treat a holdout sign flip at n~20-50 as a proven reversal, and do not treat the marginal correlation confirmation as a positive-edge ladder rule.

## Data and method

- **Sport:** NBA only (`sport == "nba"` in real extracts; `sport == "NBA"` in `fs_parlay_legs` / `kalshi_legs_85_95`). No sport pooling.
- **Real combined extract:** `real_distinct_legs.parquet` NBA = 5,782 legs / 374 tickets (Oct 21-Dec 29; holdout 307 legs on Dec 28-29) plus new legs from `real_legs_preholdout.jsonl` NBA (8,050 valid hit/miss rows with non-null ask, 256 tickets, Dec 1-27; 211 of 256 tickets overlap the distinct-legs tickets; 45 tickets are new; 4,368 preholdout leg keys are not present in `real_distinct_legs`). Dedup by (ticket, market_ticker, side), preferring `real_distinct_legs` rows on overlap. Combined = **10,150 NBA legs**, 9,843 discovery legs / 38 dates, 307 holdout legs / 2 dates; 80-95c holdout band = 250 legs. Holdout unchanged (placed/dated on or after 2026-12-28); `real_legs_preholdout` rows are all discovery and never holdout. No raw UTC timestamp slicing; `placed_date` / `date` / `slate_date` are used as supplied. `real_legs_preholdout` was also evaluated separately as a **replication slice** (all 8,050 valid NBA legs, separate ticket features, Dec 1-27, no holdout).
- **Kalshi 85-95 real-ask universe:** `kalshi_legs_85_95.csv.gz` NBA = 13,615 legs, 393 games, 55 dates (2026-10-21..2026-12-26), real bid/ask; 363,847 within-game pairs; 780 total nested ladders and 796 spread nested ladders (774 total ladders with >=3 legs); 0 rows on/after 2026-12-28 (no holdout). Spread same-team pairs use the team parsed from the ticker suffix (team column is only 34% populated for `game_team`); player teammates use the populated player `team` column.
- **Historical FS extract:** `fs_parlay_legs.parquet` NBA = 147,886 main-line rows (`alt_dist==0`, `price_source==consensus_main`, both sides; real-vig; 1,297 games, 615 players, 3 seasons, hit mean 0.5000) plus 631,421 alt-line rows (`translated_main_fair`, synthetic/zero-vig asks; **outcomes only**; 80-95c band = 224,180 rows). No 2026-12-28+ holdout exists in FS.
- **Logical-link classification (new in R3):** pairs within the same game are classified as **nested same-side** (same entity/market, same side, different line: higher threshold implies lower threshold), **coherent interval** (opposite sides with YES at the lower line and NO at the higher line: both hit when the statistic falls between lines), or **mutually exclusive** (opposite sides with NO at the lower line and YES at the higher line). Entities: game total; same-team team total; same-team spread; same-player same-market prop. Cross-team team totals are classified same-side vs mixed-side only.
- **Correlation metric:** pair `corr excess = P(both hit) - P(hit i)*P(hit j)` using pooled empirical marginals in the subset (FS uses season x market x side x alt_dist empirical marginals); `phi` also reported in result JSON. Price-product edge = P(both hit) - mean product of leg asks (independence-priced combo benchmark); both reported separately. Ladder rows use all legs in the maximal same-side nested group within a game/side (or same team+side for spreads) with all-hit vs product of leg asks and vs product of pooled empirical marginals.
- **Clustering / folds:** real rules cluster by `placed_date` and use 3 chronological discovery date folds; Kalshi pairs/legs/ladders cluster by `date` (55 dates) and use 3 date folds; FS clusters by `gid` and uses 3 seasons. Fold stability = same-sign non-empty folds / non-empty folds; verdict requires 3/3. Holdout has only 2 date clusters, so holdout p-values are not decision inputs.
- **Multiple testing:** every variant tested in this pass is in `d_corr_r3_ledger.jsonl` / `.csv`: **118 variants total** (kalshi85_pair 36, fs_hist 20, kalshi85_leg 18, real_pair 15, real_leg 8, real_ticket 8, kalshi85_ladder 8, real_pre 5). BH q=0.10 and Bonferroni (0.10/118 = 8.47e-4; 0.05/118 = 4.24e-4) applied across all 118 discovery p-values.
- **Verdict rule (pre-specified):** CONFIRMED = BH pass + 3/3 same-sign folds + holdout n>=20 + same-sign holdout; NOT CONFIRMED = BH fail, folds incomplete/fail, or holdout sign flip; INCONCLUSIVE = small discovery n, holdout n<20, or no holdout coverage in extract (FS/Kalshi/preholdout slice). Pair verdict primary metric = correlation excess; leg/ticket/ladder = hit - price-product edge (ladders report both).
- **No synthetic-ask ROI claims:** `translated_main_fair` rows in `fs_parlay_legs` are used only for realized pair-correlation outcomes; no taker/maker ROI or EDGE=True claim is made from them. Kalshi 85-95 and real distinct tickets use real asks. No maker-priced ROI/EDGE claim is made in this lane, so the maker-fill adverse-selection simulator is not applicable.

## Diagnostics

- **Real combined:** {real_meta['combined_legs']:,} legs (rd {real_meta['rd_legs']:,} + new preholdout {real_meta['pre_new_legs']:,}), discovery {real_meta['discovery_legs']:,} legs / {real_meta['discovery_dates']} dates, holdout {real_meta['holdout_legs']:,} legs / {real_meta['holdout_tickets']} tickets / {', '.join(real_meta['holdout_dates'])}, holdout band {real_meta['holdout_band_legs']:,} legs; {real_meta['n_pairs']:,} same-game pairs ({real_meta['holdout_pairs']:,} holdout). Preholdout replication slice: {pre_meta['pre_legs']:,} legs, {pre_meta['pre_tickets']} tickets, {pre_meta['pre_dates']} dates, {pre_meta['pre_band_legs']:,} band legs, {pre_meta['pre_pairs']:,} pairs.
- **Kalshi 85-95:** {kalshi_meta['n_legs']:,} legs, {kalshi_meta['games']} games, {kalshi_meta['dates']} dates ({kalshi_meta['date_min']}..{kalshi_meta['date_max']}), {kalshi_meta['n_pairs']:,} within-game pairs; ladders: {kalshi_meta['ladders']['total_ladders']} total, {kalshi_meta['ladders']['spread_ladders']} spread, {kalshi_meta['ladders']['total_len3plus']} total ladders >=3 legs; holdout rows 0.
- **FS:** main rows {fs_meta['main_rows']:,} ({fs_meta['main_games']:,} games, {fs_meta['main_players']} players), alt rows {fs_meta['alt_rows']:,}, band rows {fs_meta['band_rows']:,}; sanity checks: band diff-market same-side market-pair sum n={fs_meta['diag']['diff_market_same_side_pair_sum_n']:,} (matches R2's 487,361); band same-game diff-player same-side partition sum n={fs_meta['diag']['band_same_game_diff_player_same_side_partition_sum_n']:,} all-sides-check; its diff-player components C+D = 2,866,606 + 7,086,947 = 9,953,553, matching R2's same-game diff-player same-side total.
- **Kalshi structural leave-one-date-out (pair corr excess, percentage points):** total same-side raw +6.96pp, 55/55 dates positive (min +6.67, max +7.46); total coherent opposite raw -1.09pp, 0/55 positive (min -1.62, max -0.30); spread same-team same-side raw +8.51pp, 29/29 positive (min +7.95, max +10.20); spread cross-team mixed raw +2.72pp, 15/16 positive (noisy); player same-stat same-side raw +3.99pp, 17/17 positive; player same-stat coherent opposite raw -1.12pp, 0/17 positive; same-player diff-stat same-side raw +1.28pp, 17/17 positive.

## Candidate tables

Legend: hit/price are rates; for pair rows hit = both-hit rate and price = mean product of the two leg asks; for ladder rows hit = all-hit rate and price = mean product of all leg asks; for leg rows hit = leg hit rate and price = mean leg ask. **Corr excess** is vs empirical independence (percentage points). Edge is in percentage points. `BH q` is BH-adjusted discovery q. Holdout `n/a` = no holdout rows.

{table_for(["kalshi85_pair"], "A. Kalshi 85-95 NBA real-ask structural pairs — new gap/coherence/side decompositions (36 variants; no holdout)", "All rows are INCONCLUSIVE or NOT CONFIRMED because the Kalshi extract ends 2026-12-26 and has no 2026-12-28+ holdout rows.")}

{table_for(["kalshi85_ladder"], "B. Kalshi 85-95 NBA real-ask nested ladders — all-hit vs independent product (8 variants; no holdout)", "Ladder primary metric is all-hit minus product of leg asks (edge); corr excess is all-hit minus product of pooled empirical marginals. Mechanical redundancy, not a tradeable combo quote.")}

{table_for(["kalshi85_leg"], "C. Kalshi 85-95 NBA per-leg accuracy by correlation context (18 variants; no holdout)", "Per-leg edge in the 80-95% priority band; all rows use real Kalshi asks. None is a CONFIRMED positive-edge filter.", corr=False)}

{table_for(["real_pair"], "D. Real NBA tickets — new same-game game-line, same-player and cross-team team_total pairs (15 variants; discovery combined + holdout)", "Pair primary metric is correlation excess; price-product edge reported separately. Holdout = placed 2026-12-28/29.")}

{table_for(["real_leg", "real_ticket"], "E. Real NBA tickets — leg and ticket correlation-context variants (16 variants)", "Leg/ticket primary metric is hit minus price-product edge; holdout = placed 2026-12-28/29.", corr=False)}

{table_for(["real_pre"], "F. Replication of prior R2 candidate rules on the independent `real_legs_preholdout` extract (5 variants; no holdout)", "This slice uses all valid NBA rows from `real_legs_preholdout.jsonl` (Dec 1-27, 8,050 legs, 256 tickets) with its own features; it has no holdout, so BH+fold passes are INCONCLUSIVE, not confirmed.", corr=False)}

{table_for(["fs_hist"], "G. Historical `fs_parlay_legs` NBA — new nested-gap, coherent-interval, stat-pair and diff-player splits (20 variants; no holdout)", "Main lines use real-vig `consensus_main`; alt lines use `translated_main_fair` synthetic asks for outcomes only (no ROI/EDGE claim). No 2026-12-28+ holdout exists in FS -> BH+fold positives are INCONCLUSIVE.", corr=True)}

## Variant count and multiple testing

- **118 variants logged** in `d_corr_r3_ledger.jsonl` / `.csv` (`variant_count` in result JSON): kalshi85_pair 36, fs_hist 20, kalshi85_leg 18, real_pair 15, real_leg 8, real_ticket 8, kalshi85_ladder 8, real_pre 5.
- **BH q=0.10 passes: 41/118** (fs_hist 13, kalshi85_pair 10, kalshi85_ladder 8, kalshi85_leg 6, real_pair 2, real_leg 1, real_ticket 1); **Bonferroni p<=0.10: 30/118** (fs_hist 13, kalshi85_pair 8, kalshi85_ladder 8, real_leg 1); **p<=0.05: 30/118**.
- **Held-out verdicts:** **CONFIRMED 1**, **NOT CONFIRMED 56**, **INCONCLUSIVE 61**.
- No prior variant was repeated identically; R3 adds line-gap and coherence decompositions, nested-ladder all-hit tests, per-leg correlation-context leg rules, cross-team team_total pair tests, the preholdout replication slice, and FS gap/coherence/market-pair partitions. Prior reports and ledgers are left untouched; this report is a new versioned file.

## Interpretation and limits

1. **Correlation answer:** Correlation is strongly positive only for logically linked legs: nested same-side ladders (same total, same team spread, same player same market) and same-player PTS+3PM / same-player different-market same-side pairs. Same-game different-player prop legs are near independent (all new cuts within ±0.25pp), and coherent opposite-side intervals carry slightly negative correlation excess (failures sit at opposite tails). Same-player different-market all-price same-side pairs are the one CONFIRMED correlation rule (discovery +6.83pp, holdout +1.97pp, but marginal BH q=0.068, single holdout date cluster, and no positive price edge).
2. **Pricing answer:** The extracts contain per-leg asks, not a quoted combo ask; we used the product-of-leg-asks benchmark as the definition of independent combo pricing. All-hit for nested ladders is far above that product (total ladders +25.3pp, spread ladders +17.8pp; pair-level +5 to +8pp corr excess), so independent leg-price multiplication understates the joint event for nested/coherent structures. For non-linked legs the price-product benchmark matches realized joint hit within noise. Marginal leg overpricing (~-1.2 to -2.6pp in this universe) is separate from correlation and keeps per-leg edge negative even inside linked pairs.
3. **Per-leg 80-95c priority:** The strongest fold-stable measured effect remains ask overpricing of Kalshi 85-95c NBA legs (R2 baseline -1.17pp; R3 nested-partner subsets -1.3 to -2.6pp, 3/3 folds, but no holdout). No new per-leg filter is CONFIRMED. For the 4:30 AM ladder, the safe use of this lane is structural: do not price nested same-side ladders as independent products, and do not treat correlated partner legs as extra independent edge.
4. **No synthetic-ask ROI claims:** `translated_main_fair` rows in `fs_parlay_legs` were used only to estimate realized pair-correlation outcomes; no taker/maker ROI or EDGE=True claim is made from them. Kalshi 85-95 and real distinct tickets use real asks. No maker-priced claim is made, so no maker-fill simulation claim is needed.
5. **Holdout size and limits:** 307 NBA holdout legs (250 band) on 2 dates, 37 holdout tickets, 968 holdout pairs, 11 all-NBA holdout tickets; most new real-ticket rules have holdout n<20 and are INCONCLUSIVE. The confirmed same-player pair rule has 39 holdout pairs on one date cluster (holdout p=1.0). Kalshi/FS/preholdout findings have no 2026-12-28+ holdout and remain INCONCLUSIVE even when BH/Bonferroni and 3/3 folds pass.

## Notes and limits

- No databases were opened; only derived parquet/csv/jsonl extracts under `research/gb200_zero_miss/inputs/` were read. No intermediate prediction dumps were created; only compact JSON/JSONL/CSV results, scripts and this report remain.
- Real pair correlation uses pooled subset marginals (one empirical pi, pj per subset/split), which avoids using prices as if they were calibrated probabilities; it does not model heterogeneous player-level true rates. For FS, q is season x market x side x alt_dist empirical; for Kalshi pairs, pooled subset marginals.
- `real_legs_preholdout.jsonl` is used both for replication and (non-overlapping leg keys, deduped) to expand real-ticket discovery; its holdout columns do not exist (Dec 1-27). Overlap with `real_distinct_legs` is noted (211/256 tickets; 4,368 new leg keys added).
- Spread same-team pairs use the ticker-parsed team; player teammates use the player `team` field. Team-total same-game pairs in real tickets are always cross-team (no team has two team-total lines in the same ticket-game); they are tested as cross-team same-side vs mixed-side.
- Alt-line historical rows are synthetic/zero-vig prices; no ROI/EDGE claim is derived from them. The real-ask Kalshi 85-95 extract ends 2026-12-26 and has no holdout rows; its strong nested-pair correlations are marked INCONCLUSIVE by the pre-specified holdout rule, despite BH/Bonferroni and 3/3 date-fold replication.
"""

REPORT.write_text(report)
print("wrote", REPORT, "bytes", len(report))
