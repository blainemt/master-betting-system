#!/usr/bin/env python3
"""Generate GB200-028-R3 NFL D_correlation markdown report from compact ledger/result."""
import json, math
from pathlib import Path
import pandas as pd

ROOT = Path('/workspace/master-betting')
WORK = ROOT / 'research/freebuff_runs/gb200_028_r3_work'
OUT = WORK / 'out'
REPORT = ROOT / 'research/gb200_zero_miss/lane_reports/00_FBQ-GB200-028-R3_nfl_D_correlation.md'
if REPORT.exists():
    raise SystemExit('REFUSING TO OVERWRITE EXISTING REPORT: ' + str(REPORT))

L = pd.read_csv(OUT / 'gb200_028_r3_ledger.csv')
R = json.load(open(OUT / 'gb200_028_r3_result.json'))
S = R['summary']; E = R['extra']


def fin(x):
    try:
        return x is not None and not (isinstance(x, float) and math.isnan(x)) and pd.notna(x)
    except Exception:
        return False


def fp(x, nd=4):
    return f'{x:.{nd}f}' if fin(x) else 'n/a'


def fe(x, pct=True):
    if not fin(x):
        return 'n/a'
    return f'{x*100:+.2f}pp' if pct else f'{x:+.3f}'


def fn(x):
    return str(int(x)) if fin(x) else 'n/a'


def row_md(r):
    univ = r['universe']
    pct = univ != 'real_combo_receipts'
    hit = fp(r['hit']) if fin(r['hit']) else 'n/a'
    price = fp(r['price']) if fin(r['price']) else 'n/a'
    edge = fe(r['edge'], pct=pct)
    fold = str(r['fold_pass']) if fin(r['fold_pass']) or str(r['fold_pass']) not in ('nan', 'None') else 'n/a'
    if str(fold) in ('nan', 'None', ''):
        fold = 'n/a'
    hn = fn(r['holdout_n']) if fin(r['holdout_n']) else 'n/a'
    hh = fp(r['holdout_hit']) if fin(r['holdout_hit']) else 'n/a'
    hp = fp(r['holdout_price']) if fin(r['holdout_price']) else 'n/a'
    he = fe(r['holdout_edge'], pct=pct) if fin(r['holdout_edge']) else 'n/a'
    verdict = str(r['verdict'])
    rule = str(r['rule'])
    return f"| NFL | {rule} | {fn(r['n'])} | {hit} | {price} | {edge} | {fold} | {hn} | {hh} | {hp} | {he} | {verdict} |"


def table_for(uni, title, note=''):
    x = L[L['universe'] == uni].copy()
    x['_p'] = x['p'].fillna(1e9)
    x = x.sort_values(['_p', 'rule'])
    head = ("| Sport | Rule | Disc n | Disc hit | Disc price | Disc edge | Fold stability | Hold n | Hold hit | Hold price | Hold edge | Verdict |\n"
            "|---|---|---|---|---|---|---|---|---|---|---|---|\n")
    body = '\n'.join(row_md(r) for _, r in x.iterrows())
    return f"### {title}\n{note}\n{head}{body}\n"


k_nested = E.get('kalshi_redteam_nested', {})
opp_rt = E.get('real_distinct_opponent_redteam', {})
anc = E.get('anchor_r2_rule', {})
preb = E.get('preholdout_baseline', {})
rc = E.get('receipt_counts', {})

md = f"""# 00_FBQ-GB200-028-R3 — NFL D_correlation (Refill Pass 3)

**Report ID:** `00_FBQ-GB200-028-R3_nfl_D_correlation`
**Lane:** GB200-028 (NFL D_correlation) · **Refill pass 3** · **Sport:** NFL only — never pooled with other sports
**Date:** 2026-12-30 PT
**Status:** Research only. No bets, no orders, no DB access/writes, no live-system edits, no git commit/push.
**Prior work read:** `lane_reports/GB200-028.md` (pass 1, 250 variants), `lane_reports/00_FBQ-GB200-028-R2_nfl_D_correlation.md` (pass 2, 75 variants), sibling D_correlation R3 reports (`00_FBQ-GB200-004-R3_nba_D_correlation.md`, `00_FBQ-GB200-012-R3_nhl_D_correl.md`), NFL lane reports `GB200-026-R1/R2`, `GB200-027.md`, `GB200-027-R2.md`, `GB200-029_refill1.md`, and sweep ledgers `outputs/leg_filter_scan_nfl.csv`, `outputs/leg_filter_stability_discovery.csv`, `outputs/leg_filter_eval.json`, `outputs/wave9_16/summary.json`, and the NFL runpod wave T1–T7 ledgers (checked so no variant repeats an identical tested rule).
**Compute:** Offloaded to Runpod via the automatic fleet router (provider=runpod, 8 GB; job wall 198 s, total 214 s, estimated cost $0.0499; batch_id `bfce171f90b54ae5b8517f897001a463`; Runpod used first per CoS-108). Script `research/freebuff_runs/gb200_028_r3_work/analyze_r3.py`; prep `prep_extract_r3.py`; compact results `out/gb200_028_r3_ledger.csv` / `.jsonl`, `out/gb200_028_r3_result.json`; report generator `make_report_r3.py`; `agent37_run.log`.

## Summary

- **Variant count.** **103 NEW tested variants** (no identical R1/R2/wave test repeated). Ledger has **118 rows**: 103 tested, 11 small-cell/untested (`INCONCLUSIVE`), 1 R2 replication anchor, 3 descriptive posted-price checks. **BH q=0.10 passes 4/103**; **Bonferroni 0.10/103=0.000971 passes 2**, **0.05/103=0.000485 passes 2**. Verdicts: **2 CONFIRMED (both sign-only, 1-date receipt holdout) / 101 NOT CONFIRMED / 11 INCONCLUSIVE / 3 DESCRIPTIVE / 1 ANCHOR**. Cumulative GB200-028 lane variants: **250 (R1) + 75 (R2) + 103 (R3) = 428**.
- **Same-game different-player correlation is independence, including new team/role/alt/triple splits.** New FS historical splits (team inferred per season from schedule gids; 96.96% row coverage): same-team diff-player same-side main **−0.21pp** (n=197,786, phi −0.008, p=0.065, folds 2/3), alt **−0.27pp** (n=447,298, phi −0.009, p=0.045, folds 3/3); opponent diff-player same-side main **+0.05pp**, alt **−0.01pp**; all **BH fail**. Role pairs are tiny: main same-team RB-WR **−0.42pp** (p=0.040), RB-RB **−0.80pp** (p=0.053), alt WR-WR **−0.79pp** (p=0.039) — all BH fail (q≥0.224) and 2/3 or 3/3 folds. Alt 3-leg triples: same-team **−0.77pp** (n=443,206, p=0.015, BH fail), mixed-team **+0.06pp**. Kalshi 85-95: same-game diff-player opp-side **+1.74 to +2.35pp** (n=17k–38k, p=0.15–0.27, BH fail); cross-stat same-side **−0.11pp** (n=71,649, p=0.94); same-team/opponent same-side 90-95 **−1.27 / −1.41pp** (p=0.36/0.31). Preholdout Dec 6-27: opponent same-side **−0.31pp** (p=0.96), cross-stat same-side **−0.28pp** (p=0.96), same-game diff-player triples **+1.85pp** (n=122,315, p=0.75). Real-ticket **ticket-level joint all-hit vs product of leg prices** is negative across all multi-leg tickets (**−7.97pp**, n=95, p=0.068; same-game only **−14.70pp**, n=42, p=0.036, folds 3/3, BH fail q=0.224; cross-game **−2.63pp**, n=53, p=0.63) — the deviation is not specific to same-game correlation and is not confirmed.
- **Same-player / nested-line correlation is strong and structural, not a per-leg edge.** NEW Kalshi game-line nested structures replicate the nested-ladder pattern: totals same-side pairs n=182, joint **90.11%** vs ask product **82.67%** (**+7.44pp**, phi 0.784, p=0.025, BH fail q=0.224, folds 1/1), gap>3 n=57 **+10.55pp** (p=0.0026, BH pass q=0.068, folds 1/1); spreads same-team same-side n=529, joint **87.52%** vs **81.72%** (**+5.80pp**, phi 0.736, p=0.221, folds 1/1). But the joint equals the harder leg's hit on **100% of pairs** (identity gap 0), and joint vs harder-leg ask is **+1.59pp** (totals, p=0.63) / **−0.83pp** (spreads, p=0.86) — the binding leg's own ask is near-joint; product pricing is the wrong benchmark for monotone nesting. No holdout (Kalshi extract ends 2026-12-26) and folds fail -> **NOT CONFIRMED**. Kalshi same-player diff-stat pair rec×rush same-side **−3.99pp** (n=2,088, p=0.072, folds 3/3) and opp-side **+3.67pp** (n=593, p=0.124, 2/3), all BH fail.
- **R2 Kalshi same-player nested-ladder red-team:** R2 base spss nested rule (n=3,366 pairs, 69 games, 29 dates) has corr excess **+5.49pp**, top-date share **8.3%** (`{k_nested.get('top_date')}`), top-game share **2.4%**, leave-one-date-out **+5.08 to +6.18pp**, **{k_nested.get('n_dates_positive')}/{k_nested.get('n_dates')}** dates positive -> not a single-date artifact, but still **0 holdout rows** (Kalshi ends Dec 26) so remains **INCONCLUSIVE**, not confirmed.
- **Posted combo pricing treats correlated legs as independent — exactly.** For all NFL-involving receipt tickets with complete leg asks, `posted_mult × prod(side_ask)` has median **1.00000000** and max deviation **9.1e-5**: all **n=103**, same-game subset **n=75**, same-player subset **n=40**. There is **no correlation adjustment** in the posted multiple. **Actual fills are below that independent posted product**, and two NEW frozen subsets confirm the direction on the single-date holdout:
  - `r3:receipts:log_ratio_below_0_same_game_subset`: discovery **n=57**, mean log(fill/posted) **−1.211**, p=8.5e-11, BH q=8.7e-9, folds 3/3; holdout **n=27**, mean **−1.028** (same sign). **CONFIRMED (sign only; 1 date Dec 28)**.
  - `r3:receipts:log_ratio_below_0_same_player_subset`: discovery **n=34**, mean **−1.273**, p=1.6e-7, BH q=8.2e-6, folds 3/3; holdout **n=14**, mean **−1.346** (same sign). **CONFIRMED (sign only; 1 date Dec 28)**.
  - These confirm only that fills are discounted below the independent product; they are **not** a correlation-specific discount and carry **no ROI/EDGE claim**. New controlled pricing models all fail BH: same-game × log_n_legs interaction **−0.824** (p=0.029, q=0.224), `n_games` **−0.022** (p=0.051, q=0.224), same-game+same-player `has_same_game` **−0.495** (p=0.054, q=0.224), date-clustered `has_same_game` **−0.543** (p=0.105, q=0.265).
- **Red-team of R2's only CONFIRMED rule `r2:band_colleague_opponent` (real 80-95 band, anchor n=440, hit 0.8205, price 0.8751, edge −5.46pp, folds 3/3, holdout n=21 edge −0.90pp) does not support it as a correlation/incremental rule:**
  - Discovery baseline band edge **−4.42pp** (n=582); complement of the rule (`has_opponent==0`, n=142) edge **{opp_rt.get('complement_edge',0)*100:+.2f}pp**; treated vs complement DID **−4.29pp** (p=0.287, folds 2/3). On holdout treated edge **−0.90pp** vs complement n=7 edge **{opp_rt.get('holdout_complement_edge',0)*100:+.2f}pp** -> relative **+1.10pp (opposite sign)**.
  - Matched on date/mtype/side/5c price bin: paired residual **+9.33pp** (p=0.255, folds 1/3, opposite sign); within-ticket paired control **+8.90pp** (p=0.478, folds 2/3, opposite sign).
  - Discovery LOO by date is negative in **16/16** dates (−3.88 to −6.73pp), so the raw discovery edge is not one date, but it does not survive controlled/holdout comparison. New slice `r3:band_opponent_prot` is BH pass in discovery (n=96, edge −15.31pp, p=0.0026, folds 2/2) but **holdout n=16 edge +2.50pp (sign flip)** -> NOT CONFIRMED. All other opponent slices fail BH (q≥0.122) and most have no holdout rows.
  - Independent preholdout Dec 6-27 band baseline **{preb.get('n')} legs, hit {preb.get('hit',0):.4f}, price {preb.get('price',0):.4f}, edge {preb.get('edge',0)*100:+.2f}pp**; opponent-partner n=610 edge **−8.80pp**, complement n=20; **relative DID −0.05pp (p=0.997, folds 2/3)**; teammate DID −1.42pp (p=0.79). Colleague-opponent presence adds **zero** incremental information on the independent extract — its edge is entirely the band's overpricing.
  - **Conclusion:** R2's `r2:band_colleague_opponent` is **NOT CONFIRMED as a correlation-specific/incremental rule** on R3 red-team. It is a slice of the persistently overpriced 80-95 band; at most a weak AVOID flag, not a certified edge.
- **80-95% per-leg accuracy (priority): no new confirmed positive KEEP rule for NFL.** Real_distinct band baseline discovery **582 legs / 68 games, hit 82.99% vs price 87.41% (−4.42pp)**; holdout **28 legs / 1 game, hit 89.29% vs price 90.46% (−1.18pp)**. Preholdout band baseline **630 legs / 15 games / 5 dates, hit 80.32% vs price 89.13% (−8.81pp)**. New Kalshi per-leg variants are all near zero and BH fail: nested same-player partner 90-95 **−0.64pp** (n=2,496, p=0.40), same-player diff-stat opp partner **+1.05pp** (n=746, p=0.41), partner ask >/< own **−0.19 / −0.40pp** (n=5,146 / 5,490), ≥5 same-game legs **−0.22pp** (n=5,906). Historical FS correlation does not create a per-leg edge. Measured progress toward 75%+ main-line accuracy: band hit rates are 80–89% but remain **below** real asks; no new frozen rule is confirmed.
- **Holdout limits.** `real_distinct` holdout = **31 legs / 28 in band / 12 tickets / 1 game (26DEC28NYGDET, 2026-12-28)**; receipt holdout = **30 tickets on 2026-12-28, 0 NFL on 2026-12-29**; FS historical ends 2026-01-04, Kalshi 85-95 ends 2026-12-26, preholdout ends 2026-12-27 -> **zero holdout rows** in those three universes. All holdout confirmations here are sign-only across one game/date and are weak.

## Data and method

- **Sport:** NFL only. Derived extracts read-only; no database opens/writes. Inputs: `real_distinct_legs.parquet` NFL **985 legs** (discovery 954 / 18 dates; band discovery 582, holdout 28), `fs_parlay_legs.parquet` NFL **82,076 legs** (32,792 main / 49,284 alt; 3 seasons 2023-24..2025-26; no Dec-28+ rows), `kalshi_legs_85_95.csv.gz` NFL **5,910 legs / 111 games / 41 dates** (2026-09-27..2026-12-26; no holdout), `real_legs_preholdout.jsonl` NFL **859 legs / 85 tickets / 8 dates** (2026-12-06..2026-12-27; no holdout), `data/real_kalshi_combos.jsonl` NFL receipts **112 posted-multiple tickets** (82 discovery 2026-11-21..12-27 / 30 holdout 2026-12-28; 0 on 12-29).
- **New R3 methods (not repeated from R1/R2):** FS player-team inferred per season from schedule gid team codes (team/opponent and role-pair splits, alt lines, alt rec-yds triples); Kalshi game-line nested total/spread parsing (`KXNFLTOTAL-*`, `KXNFLSPREAD-<TEAM><line>`), NEW same-player diff-stat pair-type splits, same-game diff-player opp-side/cross-stat/90-95 splits, new correlation-partner per-leg features; real_distinct R2-rule concentration/LOO/matched/within-ticket/DID red-team, 18 new 80-95 rule slices, and ticket-level all-hit-vs-price-product tests; preholdout independent opponent/teammate replication + event-level triples + new pair/leg rules; receipts posted-product subset checks, interaction OLS, date-clustered OLS, and subset mean tests.
- **Inference:** cluster-robust p by game (pairs/legs/tickets by game), ticket (within-ticket paired), game/event (preholdout pairs/triples); receipt OLS plain (plus one date-clustered variant). Folds: 3 seasons (FS), 3 chronological date folds by discovery rows (Kalshi real preholdout; receipt subsets 3 date folds); no holdout used for tuning. BH q=0.10 and Bonferroni over all finite-p new tested variants. Discovery-qualified requires n/game minimums + BH pass + ≥2/2 same-sign folds (receipt regressions use BH+n minimum, no fold requirement). Holdout scored **once** on frozen discovery-qualified rules only; CONFIRMED requires holdout n≥10 and same sign.
- **Guardrails:** NFL only; no pooling; no synthetic-ask ROI/EDGE claims; `fs_parlay_legs` `fair` used only as an independence baseline (real-vig main, ~0.50 alt); no maker-fill claims; no UTC timestamp slicing (provided slate/placed dates used); no live-system or DB edits; no existing report overwritten (target report checked not git-tracked and absent before creation).

## Candidate filters and test results

Edge is in probability points (`hit − price`) for pair/leg/ticket rules; for receipt rows edge is mean log-ratio or OLS coefficient (log units); DID rows report the treated-minus-control edge difference (pp). `n/a` = not available/not scored. Holdout columns are filled only for frozen discovery-qualified rules; the R2 anchor is shown for reference.

""" + table_for('real_distinct', 'A. Real-ticket 80-95 band filters and ticket-level tests (`real_distinct`, NFL)',
    'Anchor `r2:band_colleague_opponent` is R2 replication, excluded from R3 BH family. Ticket-joint rows are one observation per ticket (all-hit minus product of leg prices).') \
+ "\n" + table_for('real_preholdout', 'B. Independent preholdout replication (`real_legs_preholdout`, Dec 6-27, 2026; NFL)',
    'No holdout rows in this extract (ends 2026-12-27). Band baseline: n=630, hit 0.8032, price 0.8912, edge -8.81pp (15 games / 5 dates).') \
+ "\n" + table_for('real_combo_receipts', 'C. Combo receipts pricing (`real_kalshi_combos`, NFL-involving tickets)',
    'Posted-product checks are descriptive (median of posted_mult × prod(side_ask), target 1.0). Regression/subset edges are log(fill_mult/posted_mult); negative = fills below posted.') \
+ "\n" + table_for('kalshi85', 'D. Kalshi 85-95 correlation and per-leg variants (`kalshi_legs_85_95`, NFL)',
    'No holdout rows (extract ends 2026-12-26). Nested-vs-harder rows compare joint hit to the harder leg ask; nested identity gap is 0.00000.') \
+ "\n" + table_for('hist_new', 'E. Historical FS new structure tests (`fs_parlay_legs`, NFL, 3 seasons)',
    'Fair-product independence baseline; no holdout rows in extract. Team inferred per season from schedule gids (96.96% row coverage).') + f"""

## Red-team detail (R2 candidates)

1. **`r2:band_colleague_opponent` (R2 CONFIRMED sign-only).** Anchor replication: discovery n=440, 53 games, hit 0.8205, price 0.8751, edge −5.46pp (p=0.0098, folds 3/3); holdout n=21, 1 game, hit 0.9048, price 0.9138, edge −0.90pp. New relative/composition tests:
   - Band baseline edge −4.42pp (n=582); complement edge −1.17pp (n=142). Treated-vs-complement DID −4.29pp (cluster p=0.287, folds 2/3); holdout relative +1.10pp (treated −0.90 vs complement −2.00, n=7) -> opposite sign.
   - Matched date/mtype/side/5c-price-bin control: paired residual +9.33pp (n=182, p=0.255, folds 1/3). Within-ticket paired control: +8.90pp (n=213, 30 tickets, p=0.478, folds 2/3). Both opposite sign to the raw discovery rule edge.
   - Concentration: 16 discovery dates; top date 2026-11-29 = 17.0% of rows; top ticket 9.1%; leave-one-date-out edge −6.73 to −3.88pp, negative in 16/16 dates. So the raw discovery sign is broad across dates, but relative/matched/holdout comparisons do not confirm it.
   - New slices: opponent_prot BH pass discovery (n=96, −15.31pp, p=0.0026, folds 2/2) but holdout n=16 +2.50pp sign flip -> NOT CONFIRMED; opponent_props n=413 −5.71pp (p=0.0064, folds 3/3, BH fail q=0.122); opponent_side_yes n=152 −11.52pp (p=0.0071, folds 3/3, q=0.122); opponent_price_80_85 n=125 −7.74pp (p=0.034, folds 3/3, q=0.224); opponent_price_90_95 n=161 −2.09pp (p=0.45, folds 2/3); opponent_side_no n=288 −2.27pp (p=0.17, folds 3/3). All fail BH or holdout.
   - Independent preholdout Dec 6-27: band baseline n=630 edge −8.81pp; opponent-partner n=610 edge −8.80pp, complement n=20; DID −0.05pp (p=0.997, folds 2/3); teammate DID −1.42pp (p=0.79). Opponent status adds no incremental edge over the band baseline.
2. **R2 Kalshi same-player nested ladder (`k85:spss_pass1_statfamily_anchor` / nested same-stat same-side).** Red-team on the 85-95 extract: n=3,366 pairs, 69 games, 29 dates, corr excess +5.49pp; top-date share 8.3%, top-game share 2.4%; leave-one-date-out +5.08 to +6.18pp; positive in 23/29 dates. Stable across dates, but 0 rows on/after 2026-12-28 -> remains INCONCLUSIVE (no holdout coverage). New Kalshi game-line nested totals/spreads confirm the same deterministic nesting structure, with the harder-leg ask near joint (totals +1.59pp, p=0.63; spreads −0.83pp, p=0.86) and folds 1/1 due to 39-game concentration -> NOT CONFIRMED.

## Multiple-testing ledger

- File: `research/freebuff_runs/gb200_028_r3_work/out/gb200_028_r3_ledger.csv` / `.jsonl` — **118 rows, 103 new tested variants** (1 R2 anchor, 3 descriptive, 11 small-cell/untested).
- New tested variants by universe: {json.dumps(S.get('tested_by_universe', {}))}; by family: {json.dumps(S.get('family_counts', {}))}.
- BH q=0.10 across the 103 new tested p-values: **4 pass**; Bonferroni 0.10/103=0.000971: **2 pass**; 0.05/103=0.000485: **2 pass**. Verdicts: **2 CONFIRMED / 101 NOT CONFIRMED / 11 INCONCLUSIVE / 3 DESCRIPTIVE / 1 ANCHOR**.
- The 4 BH passes: `r3:receipts:log_ratio_below_0_same_game_subset` (CONFIRMED sign-only), `r3:receipts:log_ratio_below_0_same_player_subset` (CONFIRMED sign-only), `r3:k85:pair_total_nested_same_side_gap_gt3` (NOT CONFIRMED, folds 1/1, no holdout), `r3:band_opponent_prot` (NOT CONFIRMED, holdout sign flip).
- Relevant earlier tests (R1 250, R2 75) were not re-counted as new; the single R2 rule replication anchor is excluded from BH.

## Interpretation and limits

1. **Correlation vs independence (NFL answer).** Same-game different-player legs are effectively independent across every new cut tested here: same-team vs opponent, role pairs, main vs alt lines, same-player vs diff-stat, 3-leg triples, preholdout tickets, and 85-95 Kalshi pairs. The small same-team prop correlations (e.g., WR-WR −0.79pp alt, RB-WR −0.42pp main) are tiny versus fair-product values, fail BH, and do not replicate on holdout. Same-player legs are strongly positively dependent, but the dependence is concentrated in monotone/nested ladders (same-player same-market/same-series, nested game totals/spreads), where the joint equals the harder-leg hit and the harder-leg ask is the right benchmark; product pricing understates the joint by construction and is not evidence that combos are mispriced. Same-player different-market pairs remain moderately positive/negative by side (Kalshi rec×rush −3.99pp same-side, +3.67pp opp-side, BH fail).
2. **Does combo pricing treat correlated legs as independent?** Posted combo multiples do: `posted_mult × prod(side_ask)` is exactly 1.000000 (max deviation 9.1e-5) for all complete-ask receipts, including same-game (n=75) and same-player (n=40) subsets. For same-game different-player legs that is empirically correct (independence). For nested ladders the product understates the joint, but the harder-leg ask is near-joint, so no correlation adjustment is needed to price the binding leg. Actual fills sit well below the posted independent product for same-game and same-player tickets (new subsets CONFIRMED sign-only on Dec 28 holdout), but new controlled models (leg-count interaction, n_games, same-game+same-player, date-clustered) all fail BH; a correlation-specific fill discount remains **NOT CONFIRMED**.
3. **Per-leg accuracy 80-95% (Blaine priority).** No new confirmed positive NFL rule. The real band is overpriced vs ask in both discovery (−4.42pp) and preholdout (−8.81pp) and slightly on the 1-game holdout (−1.18pp); Kalshi 85-95 per-leg variants are all near zero vs ask. The R2 colleague-opponent rule is mostly the band baseline; its relative effect flips sign on holdout, matched/within-ticket controls, and is zero on the independent preholdout extract. Treat colleague presence as at most a weak AVOID tag, not a certified edge. No per-leg KEEP rule is confirmed.
4. **What is confirmed in R3.** Only two receipt-fill subset signs: same-game tickets (discovery mean log ratio −1.211, holdout n=27 mean −1.028) and same-player tickets (discovery −1.273, holdout n=14 mean −1.346) fill below their posted independent product. Both holdouts are one date (2026-12-28) and reflect ticket-size/pricing/fee effects, not a correlation-specific edge; no ROI/EDGE claim is made.
5. **Holdout caution and limits.** Real-ticket holdout is 31 legs / 28 band legs / 12 tickets / 1 game (DET-NYG); receipt holdout is 30 tickets on 1 date (0 NFL on Dec 29); Kalshi, FS and preholdout have zero rows on/after 2026-12-28. Sign-only confirmations across one game are weak. Kalshi game-line nested pairs exist only on 39 games concentrated in one date fold, so fold stability is 1/1 and they cannot be confirmed without more dates/holdout. Real_distinct `live` slices are tiny (n=32, 3 games) and untested. FS alt `fair` is ~0.50 and used only as an independence baseline. Ticket-level joint prices multiply leg asks and ignore ticket-level fee/vig structure; interpret ticket edges as descriptive calibration, not tradeable ROI. BH/Bonferroni over 103 new variants follows the pass-1/pass-2 convention and does not re-adjust the cumulative 428-variant lane family.
6. **Guardrails:** NFL only; derived extracts read-only; no DB opens; no synthetic-ask ROI/EDGE claims; no maker-fill claims; no new holdout tuning; no over-writing of prior reports. Disk hygiene: only script, compact ledger/JSON, report generator, prep script, and logs remain; no raw prediction dumps created (compact input copies removed after run).
"""
REPORT.write_text(md)
print('wrote', REPORT, len(md), 'chars')
