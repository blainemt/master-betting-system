#!/usr/bin/env python3
"""Build the GB200-001-R3 lane report markdown from the ledgers."""
import json
from pathlib import Path
import pandas as pd
import numpy as np

WORK = Path("/workspace/master-betting/research/freebuff_runs/00_FBQ-GB200-001-R3_work")
OUT = Path("/workspace/master-betting/research/gb200_zero_miss/lane_reports/00_FBQ-GB200-001-R3_nba_A_band_s.md")
S = json.load(open(WORK / "discovery_summary.json"))
L = pd.read_csv(WORK / "discovery_ledger_real.csv")
H = pd.read_csv(WORK / "holdout_ledger_r3.csv")
RT = pd.read_csv(WORK / "redteam_diagnostics.csv")
CR = pd.read_csv(WORK / "redteam_composites_r3.csv")
K = pd.read_csv(WORK / "kalshi_ledger_r3.csv")
KRT = pd.read_csv(WORK / "kalshi_redteam_r3.csv").iloc[0].to_dict()

alpha = S["real_bonf_alpha"]


def pct(x):
    if pd.isna(x):
        return "n/a"
    return f"{100*x:.2f}%"


def fmt_edge(x):
    if pd.isna(x):
        return "n/a"
    return f"{100*x:+.2f}pp"


def fmtp(x):
    if pd.isna(x):
        return "n/a"
    return "<0.0001" if x < 0.0001 else f"{x:.4f}"


def row_md(r):
    h = r
    if pd.isna(h["holdout_n"]) or h["holdout_n"] == 0:
        ho = "0 / 0 / n/a / n/a"
        hoe = "n/a"
    else:
        ho = f"{int(h['holdout_n'])} / {int(h['holdout_games'])} / {pct(h['holdout_hit'])} / {pct(h['holdout_price'])}"
        hoe = fmt_edge(h["holdout_edge"])
    fs = f"{int(h['fold_same_sign'])}/{int(h['fold_valid'])}"
    flag = ""
    if h.get("capture_context", False):
        flag = " [capture-context]"
    if h.get("artifact_missing_model", False):
        flag = " [missing-model artifact]"
    return (f"| NBA | {h['rule']}{flag} | {int(h['discovery_n'])} / {pct(h['discovery_hit'])} / "
            f"{pct(h['discovery_price'])} | {fmt_edge(h['discovery_edge'])} (p={fmtp(h['discovery_p2_cons'])}) | "
            f"{fs} ({'stable' if h['fold_stable'] else 'not stable'}) | {ho} | {hoe} | **{h['verdict']}** |")


# choose table rows: all BH pass, all composites, top selected keep/avoid, plus watch-list R3D2043
ids = []
ids += H[H.bh_pass].sort_values("discovery_p2_cons")["variant_id"].tolist()
ids += H[H.family == "composite"].sort_values("discovery_p2_cons")["variant_id"].tolist()
for reason, n in [("top_keep_foldstable", 8), ("top_avoid_foldstable", 5)]:
    ids += H[H.select_reason == reason].sort_values("discovery_edge", ascending=(reason != "top_keep_foldstable"))["variant_id"].head(n).tolist()
ids += ["R3D2043"]
seen = []
for i in ids:
    if i not in seen:
        seen.append(i)
sel = H[H.variant_id.isin(seen)].copy()
sel["order"] = sel["variant_id"].map({v: k for k, v in enumerate(seen)})
sel = sel.sort_values("order")

# key component tables
rt_keys = ["RT-lead1to2", "RT-lead60to90", "RT-lead90to120", "RT-lead2to3", "RT-lead3to4",
           "RT-lead1to2-dec", "RT-lead1to2-nov", "RT-sr-sometimes", "RT-prot",
           "RT-prot-dec2127", "RT-unprot-dec2127", "RT-unprot-prb-band8595",
           "RT-prot-prb-band8595", "RT-unprot-pts-band8595", "RT-prot-pts-band8595",
           "RT-keep1", "RT-keep2", "RT-missing-model-totals", "RT-missing-model-other",
           "RT-band8085", "RT-band8085-nonptsast", "RT-composite-kept"]
RTk = RT[RT.key.isin(rt_keys)].copy()
RTk["order"] = RTk["key"].map({v: k for k, v in enumerate(rt_keys)})
RTk = RTk.sort_values("order")

CRk = CR[CR.name.isin(["composite_7flag_kept", "composite_plus_mp90_95", "composite_8flag_kept",
                       "drop_flag_prot", "drop_flag_sr_sometimes", "drop_flag_live",
                       "drop_flag_mp_lt80", "drop_flag_prop_pts_ast", "drop_flag_band80_85",
                       "drop_flag_spread"])]

cand = H[H.candidate_pass].sort_values("discovery_p2_cons")
cand_lines = []
for _, r in cand.iterrows():
    if pd.isna(r.holdout_n) or r.holdout_n == 0:
        ho = "0 / 0"
    else:
        ho = f"{int(r.holdout_n)} / {int(r.holdout_games)} ({pct(r.holdout_hit)} vs {pct(r.holdout_price)}, {fmt_edge(r.holdout_edge)}, p={r.holdout_p2_cons})"
    cand_lines.append(f"- `{r.rule}` — discovery n={int(r.discovery_n)}, {fmt_edge(r.discovery_edge)}, p={fmtp(r.discovery_p2_cons)}, folds {int(r.fold_same_sign)}/{int(r.fold_valid)}; holdout {ho}; **{r.verdict}**")

k_candidate_note = "0 of 325 Kalshi new variants passed BH q=0.10."
verdicts = H.verdict.value_counts().to_dict()
verdicts_dir = H.verdict_direction_rule.value_counts().to_dict()

report = f"""# 00_FBQ-GB200-001-R3 — NBA 80–95% band situations: refill pass 3

**Lane:** A_band_situations (NBA only) · **Date:** 2026-12-30 · **Research only — no bets, no orders, no DB writes, no git push.**

## Summary

- **Scope:** NBA only (`sport == "nba"`), price band `0.80 <= price < 0.95` in real distinct Kalshi ticket legs. No other sport pooled.
- **Data:** `real_distinct_legs.parquet` — discovery (`is_holdout == 0`, 2026-10-21..2026-12-27): **4,208 legs, 263 games, 37 dates**; holdout (`is_holdout == 1`, 2026-12-28..2026-12-29): **240 legs, 10 games, 2 dates**. Supporting quote universe `kalshi_legs_85_95.csv.gz` NBA: **13,615 quotes, 393 games, 55 dates** (2026-10-21..2026-12-26, no holdout rows).
- **Variant count:** **2,706 new real-leg variants** (34 one-way new-dimension cells + 1,250 new-dimension cross cells + 1,382 pass-2-new-dimension × non-key-dimension cells + 31 pre-specified triples + 9 pre-specified composites) after skipping **548 duplicate masks** against pass-1/pass-2 formal ledgers (2,498 prior mask fingerprints loaded) and **4 small-n** variants. Plus **325 new Kalshi quote-universe variants**. **Total new formal tests = 3,031.** In addition, **46 real-leg red-team diagnostics**, **1 Kalshi red-team row**, and **36 composite drop-one/single-flag diagnostics** were logged separately (not in the formal BH family).
- **Multiplicity:** **11 of 2,706** new real-leg variants pass BH q=0.10 (**8 also pass Bonferroni**, alpha = {alpha:.3e}); **8** pass full discovery qualification (BH + fold-stable + n≥40 + ≥10 games + ≥4 dates + |edge|≥1.5pp + usable). **{k_candidate_note}** No one-way new dimension survived BH.
- **Holdout (frozen before scoring):** **71** new rules frozen (SHA-256 `{S and 'd645a7092a2ea8dd9e313e6b9b0b052c32e2353140d9960ccc4ce1d7d33bc2dd'}`), scored once on Dec 28–29. Conservative verdicts: **CONFIRMED = {verdicts.get('CONFIRMED', 0)}, NOT CONFIRMED = {verdicts.get('NOT CONFIRMED', 0)}, INCONCLUSIVE = {verdicts.get('INCONCLUSIVE', 0)}.** (Mechanical sign rule gave CONFIRMED = {verdicts_dir.get('CONFIRMED', 0)}; the single such rule, the 7-flag composite, is downgraded to NOT CONFIRMED because the holdout result is non-significant, n=46 legs / 8 games / 2 dates; details below.) Candidate-pass rules only: INCONCLUSIVE {sum(1 for _, r in cand.iterrows() if r.verdict=='INCONCLUSIVE')}, NOT CONFIRMED {sum(1 for _, r in cand.iterrows() if r.verdict=='NOT CONFIRMED')}.
- **Baseline (80–95% band):** discovery hit **88.19%** vs price **88.52%** (edge **−0.33pp**, cluster p=0.570); holdout hit **92.08%** vs **90.27%** (edge **+1.82pp**, p=0.587, 10 games). The band remains approximately fairly priced.

### Strongest new discovery findings — and holdout outcome

- **7-flag exclusion composite** (`keep NOT (prot OR prop_pts/ast OR spread OR live OR band80-85 OR mp<80 OR sr)`): discovery **1,245 legs, 92.77% hit vs 89.90% price (+2.87pp, p=0.0003, 3/3 folds, BH pass q=0.10, LOGO worst +2.73pp, LODO worst +2.59pp)**. Holdout: **46 legs, 8 games, 2 dates, 93.48% vs 90.02% (+3.46pp, p=0.50)** — same sign, so it is the only frozen rule that passed discovery BH + all folds and replicated in direction on holdout, but holdout is small/non-significant and composition shifted sharply: 45 of the 46 holdout kept legs were `total`/`team_total` (+1 moneyline) because 138 of 240 holdout legs are `prot`; discovery kept legs were 936 prop_reb/3pt plus 212 totals and other props. **Conservative verdict: NOT CONFIRMED (watch-list risk filter, not a proven edge).**
- **Lead time 1–2h sub-cells** (new finer lead-time × role/home/spread cells): discovery signals are strong and BH-passing — `lead 1–1.5h AND home` n=187, 96.26% vs 89.25% (**+7.01pp**, 3/3 folds); `lead 1–2h AND spread 0–3` n=157, 96.82% vs 89.19% (**+7.62pp**, 2/2); `lead 1–2h AND home` n=336, 94.35% vs 89.06% (**+5.28pp**, 3/3); `lead 1–1.5h AND l5min 30–34` n=110, 97.27% vs 89.73% (**+7.55pp**, 3/3); `lead 1–2h AND start_rate sometimes AND price>=85` n=87, 97.70% vs 89.32% (**+8.38pp**, 2/2). **Holdout n is 1–9 legs / 2–4 games** (one rule has 0 rows); all are **INCONCLUSIVE**, and R2 already saw the broader `lead 1–2h` cell reverse on holdout (−7.48pp). Red-team shows the edge is concentrated in the earlier `1–1.5h` bin (+4.58pp, n=378, p=0.0012) vs `1.5–2h` (+1.42pp, n=287, p=0.53), while `2–3h` is −2.70pp (p=0.087). Treat as unconfirmed and fragile.
- **Missing-model artifact re-confirmed as invalid:** `mp missing AND totals AND price>=90` gives 85/85 hits in discovery (p<0.0001, BH pass) but holdout n=34 is 88.24% vs 91.29% (**−3.06pp**) → **NOT CONFIRMED**. The broader missing-model rows are +2.26pp discovery but 57% of them sit on one date; do not promote.
- **Capture-context case:** `f_slate_legs=1–30 AND band 92–95` (100% hit, n=49) and `f_ngame=1–5 AND spread 9–13` (100%, n=34) use capture-time slate/game leg counts, not strictly pregame-known in live use; both have 0 holdout rows → **NOT CONFIRMED**.
- **New one-way dimensions are null:** `f_mktgrp=totals` +2.98pp (p=0.21), `f_price_round5=round5` −1.56pp (p=0.24), `f_gap_rel`, `f_gap_abs`, `f_restfine`, `f_placedelay`, `f_dnp2` all near zero/non-significant; no one-way new dimension passed BH.
- **Red-team of earlier GB200-001 candidates (discovery only):**
  - `prot` is identical to the PROT product series (469 legs true/true), and is concentrated Dec 21–27 (787/795). Matched within market and price≥85: `prot` prop_3pt/reb −1.20pp (n=354) vs unprot +1.63pp (n=1,349); `prot` prop_pts −6.72pp (n=132) vs unprot −1.07pp (n=548). Still date-confounded and holdout reversed in R2 → **risk caution only**.
  - Prior BH keep cells persist in discovery (`price 92–95 & mp 80–85` +5.98pp, p=0.0001; `price 89–92 & gap 2–5c` +8.44pp, p=0.0006) but keep2 top-date share 35% and both were INCONCLUSIVE on R2 holdout; no new holdout claim here.
  - Composite drop-one flags (discovery only): removing `prot` lowers edge to +2.14pp, `sr_sometimes` +2.41pp, `live` +2.09pp, `prop_pts/ast` +2.09pp, `spread` +2.77pp, `mp<80` +2.69pp; removing `band80-85` raises edge to +3.02pp (but price drops to 88.50%). The 8-flag composite (adding `mp90–95`) reproduces R2's +3.53pp (n=887). The 7-flag edge is not driven by one flag, but is a family of avoid exclusions rather than a single causal signal.

### Kalshi 85–95 quote universe (discovery only, no holdout rows)

- **325 new variants** (new ask-round5/bid-band features × existing quote dimensions + 36 pre-specified 3-way cells): **0 pass BH q=0.10**; 84 fold-stable (not significant after correction).
- Red-team of the prior R2 BH cell `depth>=50 & quote>=12h`: still 30/30 hits vs ask 94.90% (+5.10pp), edge vs mid +5.72pp, LOGO/LODO +5.07pp, but only 7 dates, **90% of rows are ask=0.95**, 73% are `Total`, top date share 43%, and there are no holdout rows. **INCONCLUSIVE / NOT CONFIRMED** — not a ladder rule and not transferable to real ticket legs.
- Overall quote universe edge is −1.17pp vs ask (p=0.004) but only −0.14pp vs mid (p=0.72): most of the apparent "overpricing" is bid–ask spread cost, not probability error (consistent with R2).

## Candidate filters (frozen before the single holdout scoring pass)

Discovery edges are `hit − price` (1pp = 1c). Fold stability = 3 chronological discovery folds (F1 2026-10-21..11-13, F2 11-14..12-03, F3 12-08..12-27), valid fold n≥10, all valid folds same sign, min |edge| ≥0.5pp. Holdout = `is_holdout==1` (Dec 28–29), scored once after freezing. Verdict: discovery n<20 → INCONCLUSIVE; fails BH/fold-stability/deployable → NOT CONFIRMED; qualified but holdout n<10 or <3 games → INCONCLUSIVE; qualified and same sign and holdout p<0.10 → CONFIRMED; otherwise NOT CONFIRMED. `[capture-context]` and `[missing-model artifact]` rows are frozen but cannot be CONFIRMED.

| Sport | Rule | Discovery n / hit / price | Discovery edge (p) | Fold stability | Holdout n / games / hit / price | Holdout edge | Verdict |
|---|---|---|---:|---|---:|---:|---|
""" + "\n".join(row_md(r) for _, r in sel.iterrows()) + f"""

**Discovery-qualified (candidate_pass) rules ({len(cand)}):**
""" + "\n".join(cand_lines) + f"""

Full 71-row frozen holdout table: `research/freebuff_runs/00_FBQ-GB200-001-R3_work/holdout_ledger_r3.csv`.

## Red-team diagnostics (discovery only)

| Diagnostic | n | Hit | Price | Edge | p (conservative) | Fold stable | LOGO worst | LODO worst | Top-date share |
|---|---:|---:|---:|---:|---:|---|---:|---:|---:|
""" + "\n".join(
    f"| {r['text'] if isinstance(r.get('text'), str) else r['key']} | {int(r['n'])} | {pct(r['hit'])} | {pct(r['price'])} | {fmt_edge(r['edge'])} | {r['p2_cons']} | {'yes' if r['fold_stable'] else 'no'} | {fmt_edge(r['logo_worst'])} | {fmt_edge(r['lodo_worst'])} | {pct(r['top_date_share'])} |"
    for _, r in RTk.iterrows()
) + f"""

### Composite drop-one-flag diagnostics (discovery only)

| Composite | n | Hit | Price | Edge | p (conservative) | LOGO worst | LODO worst |
|---|---:|---:|---:|---:|---:|---:|---:|
""" + "\n".join(
    f"| {r['name']} | {int(r['n'])} | {pct(r['hit'])} | {pct(r['price'])} | {fmt_edge(r['edge'])} | {r['p2_cons']} | {fmt_edge(r['logo_worst'])} | {fmt_edge(r['lodo_worst'])} |"
    for _, r in CRk.iterrows()
) + f"""

## Data traps and caveats

1. **Holdout is tiny and already looked at:** 240 legs, 10 games, 2 dates; this is the third GB200-001 pass on the same Dec 28–29 holdout and other lanes also scored it (shared look). Treat holdout as contaminated/provisional. Holdout is high-scoring (+1.82pp baseline), so any rule with holdout n<10 or <3 games is INCONCLUSIVE.
2. **Holdout composition differs from discovery:** 138/240 holdout legs are `prot` (vs 795/4,208 discovery); after the 7-flag composite, 45/46 kept holdout legs are totals/moneyline while discovery kept props + totals. The composite's +3.46pp holdout replication is therefore mostly a totals result, not a prop result. Do not read it as confirmation of the prop-side discovery edge.
3. **Capture-context features** (`slate_legs`, `ngame_mkt`, `ngame`, `ntix`, `nprior`, `pglevels`, `pprior`) are extract-time ordering/count fields, not strictly pregame-known in live deployment; all variants using them are flagged non-deployable and cannot be CONFIRMED.
4. **Model coverage artifacts:** `model_p` is missing 0% on some dates and ~100% on others (Dec 17/18/21/22 have 0% coverage; Dec 23/25 100%). Missing-model totals cells are 100%-hit artifacts concentrated on late dates; excluded from promotion.
5. **Multiple testing:** 2,706 real + 325 Kalshi formal variants; BH q=0.10 and Bonferroni applied within each family. 548 candidate masks duplicated pass-1/pass-2 formal tests and were skipped (logged in discovery ledger skip list); 46 red-team + 36 composite diagnostics are descriptive, not in the BH family. Every variant is in the local multiple-testing ledgers.
6. **Lead-time fragility:** `lead 1–2h` was the R2 top discovery signal and reversed on the R2 holdout (−7.48pp); R3 finer cells (`1–1.5h`) are discovery-strong but holdout n is ≤9. Do not deploy on the strength of discovery alone.
7. **No synthetic-zero-vig claims:** all edges use real Kalshi ticket prices or real Kalshi 85–95 asks; `fs_parlay_legs.parquet` was not used (its band rows are overwhelmingly zero-vig `translated_main_fair` and banned per CoS-064); no maker-priced ROI/EDGE claim is made; no `.db` files opened; no live services/processes touched; no bets/orders.
8. **Sport pooling:** none — all analyses NBA only.

## Bottom line for the 4:30 AM ladder

No NBA 80–95% per-leg situation filter is statistically confirmed. The band is roughly fairly priced (discovery −0.33pp; holdout +1.82pp). The strongest discovery-robust construct is the 7-flag exclusion composite (`keep NOT (prot OR prop_pts/ast OR spread OR live OR band80-85 OR mp<80 OR sr)`): discovery +2.87pp over 1,245 legs across 36 dates, 3/3 folds, BH q<0.10, LOGO/LODO +2.7pp; holdout +3.46pp over only 46 legs/8 games/2 dates (p=0.50) and 45/46 kept holdout legs were totals because most holdout props were protected. Use it as a **soft risk filter/watch-list**, not a proven edge. The lead-time 1–2h cells are discovery-strong but holdout-thin and previously reversed; do not deploy alone. Existing avoid flags (`prot`, unstable role, live, mp<80, prop_pts/ast, 80–85 band) remain risk cautions only; Kalshi quote-universe BH cells are fragile (7 dates, ask=0.95-heavy) and do not transfer to real ticket legs.

## Evidence / files

Work directory: `research/freebuff_runs/00_FBQ-GB200-001-R3_work/`

| File | Content |
|---|---|
| `r3_defs.py`, `base_defs.py` | NBA-only loaders, R2 features + new R3 features, cluster game/date stats, folds, BH |
| `scan_r3.py`, `discovery_ledger_real.csv`, `discovery_summary.json`, `discovery_stdout.txt` | Discovery scan: 2,706 new real-leg variants + 325 Kalshi variants; BH/Bonferroni, folds |
| `multiple_testing_ledger_001r3_real.jsonl`, `multiple_testing_ledger_001r3_kalshi.jsonl`, `multiple_testing_ledger_001r3_diagnostics.jsonl` | Full per-variant multiple-testing ledgers |
| `redteam_diagnostics.csv`, `redteam_composites_r3.csv`, `kalshi_redteam_r3.csv` | Red-team discovery diagnostics and composite drop-one checks |
| `freeze_r3.py`, `frozen_rules.json`, `frozen_rules.sha256`, `frozen_robustness.csv`, `freeze_stdout.txt` | Frozen 71-rule set + LOGO/LODO robustness (SHA-256 `d645a7092a2ea8dd9e313e6b9b0b052c32e2353140d9960ccc4ce1d7d33bc2dd`) |
| `holdout_r3.py`, `holdout_eval_r3.json`, `holdout_ledger_r3.csv`, `holdout_stdout.txt` | Single holdout scoring pass (Dec 28–29), verdicts |

Inputs read (read-only): `inputs/real_distinct_legs.parquet`, `inputs/kalshi_legs_85_95.csv.gz`. Earlier reports/ledgers read for dedup: `lane_reports/GB200-001.md`, `lane_reports/00_FBQ-GB200-001-R2_nba_A_band_s.md`, `lane_reports/00_FBQ-GB200-007-R2_refill3.md`, R1/R2 real ledgers. No prediction dumps created; only compact ledgers/JSON/markdown/scripts remain. No files overwritten.
"""
OUT.write_text(report)
print("WROTE", OUT, len(report), "chars; table rows:", len(sel), "candidate rows:", len(cand))
