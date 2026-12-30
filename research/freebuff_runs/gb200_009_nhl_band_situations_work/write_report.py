#!/usr/bin/env python3
"""Build GB200-009 lane report from frozen outputs/ledgers."""
import json
from pathlib import Path
from collections import Counter
import pandas as pd

BASE = Path("/workspace/master-betting/research/gb200_zero_miss")
WORK = Path("/workspace/master-betting/research/freebuff_runs/gb200_009_nhl_band_situations_work")
OUT = BASE / "lane_reports/GB200-009.md"

frozen = json.loads((WORK / "frozen_rules.json").read_text())
hold = json.loads((WORK / "holdout_eval.json").read_text())
real_meta = json.loads((WORK / "real_scan_meta.json").read_text())["meta"]
kal_meta = json.loads((WORK / "kalshi85_95_meta.json").read_text())
fs_meta = json.loads((WORK / "fs_parlay_meta.json").read_text())
role_meta = json.loads((WORK / "role_scan_meta.json").read_text())

Lr = pd.read_csv(WORK / "real_scan_ledger.csv")
Lk = pd.read_csv(WORK / "kalshi85_95_scan_ledger.csv")
Lf = pd.read_csv(WORK / "fs_parlay_scan_ledger.csv")
Lo = pd.read_csv(WORK / "role_scan_ledger.csv")

def pct(x):
    return "—" if x is None or pd.isna(x) else f"{100*x:.1f}%"
def cents(x):
    return "—" if x is None or pd.isna(x) else f"{100*x:+.2f}c"
def n_or(x):
    return "0" if x is None else str(int(x))
def foldstr(r):
    fv = int(r["folds_valid"]); fs = int(r["folds_same_sign"])
    st = "stable" if r["fold_stable"] else "unstable"
    return f"{fs}/{fv} {st}"

verdicts = Counter(r["verdict"] for r in hold["rules"])

def rule_table(rows):
    out = []
    out.append("| Sport | Rule | Discovery n / hit / price / edge | Fold stability | Holdout n / hit / price / edge | Verdict |")
    out.append("|---|---|---|---|---|---|")
    for r in rows:
        d = r["discovery"]; h = r["holdout"]
        disc = f"{n_or(d['n'])} / {pct(d['hit'])} / {pct(d['price'])} / {cents(d['edge'])} (p={d['p2']})"
        hol = f"{n_or(h['n'])} / {pct(h['hit'])} / {pct(h['price'])} / {cents(h['edge'])} (g={h['games']})"
        out.append(f"| NHL | {r['direction'].upper()}: {r['text']} | {disc} | {foldstr(r)} | {hol} | {r['verdict']} |")
    return "\n".join(out)

def scan_top(L, title, k=None, maxn=12):
    cols = ["rule", "n", "hit", "price", "edge", "p2", "games", "folds_same_sign", "folds_valid",
            "fold_stable", "bh_pass", "bonf_pass", "candidate_pass"]
    top = L.sort_values("p2").head(maxn)
    out = ["| Rule | n | Hit | Price | Edge | Cluster p | Games | Folds (same/valid) | BH | Bonf |",
           "|---|---:|---:|---:|---:|---:|---:|---|---|---|"]
    for _, r in top.iterrows():
        out.append(f"| {r['rule']} | {int(r['n'])} | {pct(r['hit'])} | {pct(r['price'])} | {cents(r['edge'])} | {r['p2']:.4g} | "
                   f"{int(r['games'])} | {int(r['folds_same_sign'])}/{int(r['folds_valid'])} | "
                   f"{'Y' if r['bh_pass'] else 'N'} | {'Y' if r['bonf_pass'] else 'N'} |")
    return "\n".join(out)

# key one-way lookup
def one(L, rule):
    x = L[L.rule == rule]
    return x.iloc[0] if len(x) else None

bd = hold["baseline_discovery"]; bh_ = hold["baseline_holdout"]
comb = hold["combined_policy"]

total_variants = int(real_meta["variants_tested"] + kal_meta["variants_tested"] +
                     fs_meta["variants_tested"] + role_meta["variants_tested"])

md = []
md.append("# GB200-009 — NHL 80–95% band situations: keep / avoid leg filters\n")
md.append("**Lane:** A_band_situations (NHL only) · **Date:** 2026-12-29/30 · **Research only — no bets, no orders, no DB writes.**\n")

md.append("## Summary\n")
md.append(f"- **Universe:** distinct real Kalshi NHL ticket legs in the 80–95% price band (`0.80 <= price < 0.95`). "
          f"**Discovery** (`is_holdout == 0`, 2026-10-29..2026-12-27): **{bd['n']} legs, {bd['games']} games, 23 slate dates.** "
          f"**Holdout** (`is_holdout == 1`, 2026-12-28 and 2026-12-29): **{hold['holdout_rows']} legs, {hold['holdout_games']} games, 2 dates**, scored once after rules were frozen.")
md.append(f"- **Variant count:** **{total_variants:,}** discovery variants logged across four families — "
          f"real NHL legs {real_meta['variants_tested']} (1-way + 2-way; BH q=0.10 → {real_meta['bh_pass']} pass, Bonferroni → {real_meta['bonf_pass']} pass, "
          f"candidate_pass {real_meta['candidate_pass']}), Kalshi NHL 85–95c universe {kal_meta['variants_tested']} "
          f"(BH {kal_meta['bh_pass']}, Bonferroni {kal_meta['bonf_pass']}), "
          f"historical real-vig NHL {fs_meta['variants_tested']} (BH {fs_meta['bh_pass']}, Bonferroni {fs_meta['bonf_pass']}), "
          f"role/minutes real-leg probe {role_meta['variants_tested']} (BH {role_meta['bh_pass']}, Bonferroni {role_meta['bonf_pass']}). "
          f"Plus **29 frozen rules** and 1 combined policy scored once on holdout.")
md.append(f"- **No NHL 80–95% filter is CONFIRMED on holdout.** Of 29 frozen rules: **INCONCLUSIVE = {verdicts.get('INCONCLUSIVE',0)}, "
          f"NOT CONFIRMED = {verdicts.get('NOT CONFIRMED',0)}, CONFIRMED = {verdicts.get('CONFIRMED',0)}.** "
          f"Most rules are INCONCLUSIVE because the 42-row holdout has **no player-prop legs** (holdout is total/team_total/alt_spread/spread only) "
          f"and model coverage is only 4/42 (9.5%).")
md.append(f"- **The band is roughly fairly priced in real NHL ticket legs:** discovery hit {pct(bd['hit'])} vs mean price {pct(bd['price'])} "
          f"(edge **{cents(bd['edge'])}**, game-cluster SE 1.14c, p={bd['p2']}); holdout hit {pct(bh_['hit'])} vs price {pct(bh_['price'])} "
          f"(edge **{cents(bh_['edge'])}**, 17 games). No band-level mispricing.")
md.append(f"- **Strongest discovery keep signals (all player-prop / model-gap, so holdout-INCONCLUSIVE on 0 rows):** "
          f"`market=prop_pts AND model 0.90–0.95` (n=207, hit 95.7% vs 90.1%, +5.53c, 3/3 folds, BH); "
          f"`market=prop_pts AND price 0.83–0.86` (n=127, 92.1% vs 84.1%, +7.99c, 2/2 folds, BH); "
          f"`price 0.86–0.89 AND opponent b2b` (n=46, 97.8% vs 87.1%, +10.72c, 2/2 folds, BH+Bonferroni); "
          f"`price 0.83–0.86 AND b2b` (n=38, +13.32c, BH, fold-invalid). `model−price gap >= 5c` is Bonferroni-significant "
          f"(n=48, 97.9% vs 84.6%, +13.35c) but exists only on 2026-11-21..12-02 and fails fold stability.")
md.append(f"- **Strongest discovery avoid signals (none pass BH; none replicate on holdout):** price 80–83% (-4.41c, p=0.31; only 1/3 folds same sign), "
          f"`prop_ast` (-4.21c, p=0.42, 12 games), live/after-start (-2.56c, p=0.49; holdout n=9, INCONCLUSIVE), "
          f"spread/alt_spread (-6.77c, p=0.29; holdout n=16, -2.13c, **NOT CONFIRMED**), 92–95% band (-0.80c, p=0.67; holdout n=13, -8.62c, **NOT CONFIRMED**).")
md.append(f"- **Back-to-back keep signal is date-concentrated:** own b2b +4.71c (p=0.033, 2/2 folds) and opponent b2b +4.99c (p=0.021, 2/2 folds), "
          f"but 118–119 of 200–204 legs are on 2026-11-28 alone; excluding that date edges are +3.83c / +3.42c. Holdout n=6 / 4 (INCONCLUSIVE).")
md.append(f"- **Supporting Kalshi NHL 85–95c pregame universe** (`kalshi_legs_85_95.csv.gz`, 2,203 quotes, 373 games, Oct 21–Dec 26 2026, no holdout): "
          f"hit {pct(kal_meta['baseline']['hit'])} vs ask {pct(kal_meta['baseline']['price'])} (edge **{cents(kal_meta['baseline']['edge'])}**, p={kal_meta['baseline']['p2']}). "
          f"3 of 169 variants pass BH/Bonferroni: `side=yes & month=2026-10` (n=33, all hit; 1 valid fold, artifact) and "
          f"`Spread & ask 91–93` (n=35, all hit, +7.54c, 3/3 folds, n<40 candidate threshold). No BH-passing avoid cell; "
          f"93–95c ask is -3.34c (p=0.058, 2/3 folds).")
md.append(f"- **Supporting historical real-vig check** (`fs_parlay_legs.parquet`, NHL 80–95, `price_source=book_contract`, fair<ask; NOT Kalshi, mostly 2023-24): "
          f"427 legs, 88 games; hit {pct(fs_meta['baseline']['hit'])} vs ask {pct(fs_meta['baseline']['price'])} (edge **{cents(fs_meta['baseline']['edge'])}**, p={fs_meta['baseline']['p2']}; "
          f"vs fair {cents(fs_meta['baseline']['edge_fair'])}). 0 of 709 variants pass BH/Bonferroni. Largest uncorrected, fold-stable avoid hints: "
          f"`pp_share>=0.50` (n=118, -8.80c, p=0.018, 3/3 folds), `rate_prior>=2` (n=233, -6.31c, p=0.015, 3/3), `close_ml<0.45` (n=64, -16.92c, p=0.011, 3/3, 14 games).")
md.append(f"- **Role/minutes probe** (recent real ticket legs Dec 1–27, deduped; overlaps discovery, NOT independent/holdout): 621 legs, 71 games, "
          f"hit {pct(role_meta['baseline']['hit'])} vs price {pct(role_meta['baseline']['price'])} ({cents(role_meta['baseline']['edge'])}). "
          f"246 variants, 7 BH / 5 Bonferroni: strongest 1-way `l10_rate 0.7–0.9` +5.03c (n=154, p=0.027, 3/3 folds, not BH) and "
          f"`l10_mean>=1.0` +7.68c (n=69, p=0.007, 2/3 folds, not BH); candidate `band 90–95 & l10_rate 0.7–0.9` n=43 all hit (+8.40c, 2/2 folds). "
          f"Small all-hit cells are overfit-prone; treat as hypotheses only.")
md.append(f"- **Bottom line for the 4:30 AM NHL ladder:** no 80–95% NHL situation filter is confirmed. The most defensible risk cautions are "
          f"spread/alt_spread and 92–95c legs (negative in discovery and holdout, but holdout n=16/13 and NOT CONFIRMED), live/after-start legs, "
          f"prop_ast, and the 80–83c sub-band. The most promising discovery keep signals are prop_pts at 83–86c or model 90–95, "
          f"opponent-b2b spots, and positive model-minus-price gaps, but they are uncorrected or model-coverage-dependent and cannot be confirmed on the current holdout. "
          f"Do not deploy them as proven edges; treat them as candidate filters for forward testing.\n")

md.append("## Data and method\n")
md.append("- Sport: `sport == \"nhl\"` only; never pooled with other sports. Price band `0.80 <= price < 0.95` (0.95 exact excluded from real legs; Kalshi universe includes ask=0.95).")
md.append("- Holdout discipline: all selection/tuning used `is_holdout == 0` only. The 29 rule predicates were written to `frozen_rules.json` before `holdout_eval.json` was computed; holdout was read once.")
md.append("- Time folds on discovery by unique `placed_date` tertiles: **F1** 2026-10-29..2026-11-21 (n=154, 55 games), **F2** 2026-11-22..2026-12-08 (n=471, 69 games), **F3** 2026-12-11..2026-12-27 (n=388, 44 games). `fold_stable` requires >=2 folds with n>=10, all valid folds same sign as discovery edge, and min |fold edge| >= 0.5c.")
md.append("- Test: mean `(hit − price)` with game-cluster robust SE (`game_key`) and two-sided t p-value; date-cluster p also logged in `real_scan_ledger.csv`. BH q=0.10 and Bonferroni 0.05/m per family. Two-way cells require n>=30 and >=5 games.")
md.append("- Features are pregame/placement-time only: market type (`mtype2`), side, price sub-band, live vs pregame, hours before start (`lead_h`), rest/b2b/opp_b2b, home/away, model band and model-minus-price gap (`mp = cal_p.fillna(model_p)`).")
md.append("- **Dimensions not testable in real legs:** `prot` is False on all 1,445 NHL rows; `period` is always `full`; `abs_spread` is 1.5 on 1,049/1,055 rows (0.0 on 6); player role/minutes (`base_l5_min`, `base_start_rate_l10`, etc.) are **all null for NHL** in `real_distinct_legs.parquet`. Role/minutes are covered only by the `real_legs_preholdout.jsonl` probe and the historical `fs_parlay_legs.parquet` scan.")
md.append("- **Gap binning trap:** `gap == 0` occurs on **274 discovery rows, all in F3, all from `cal_p` equal to price** (a calibration fallback). The corrected scan keeps `gap == 0` in its own level; three frozen rules defined as `gap >= 0` include those rows, which weakens their predicate discovery stats (see notes in tables).")
md.append("- **Holdout distribution shift:** the 42 holdout legs contain **zero player props** (team_total 17, alt_spread 15, total 9, spread 1) and `mp` is non-null on only 4/42. Prop and model-gap rules are therefore structurally INCONCLUSIVE on this holdout.\n")

md.append("## Baseline: NHL 80–95% band\n")
md.append("| Sample | n | Hit | Price | Edge | Cluster p | Games | Notes |")
md.append("|---|---:|---:|---:|---:|---:|---:|---|")
md.append(f"| Real legs — discovery (Oct 29–Dec 27) | {bd['n']} | {pct(bd['hit'])} | {pct(bd['price'])} | {cents(bd['edge'])} | {bd['p2']} | {bd['games']} | 23 dates; date-cluster p=0.270 |")
md.append(f"| Real legs — holdout (Dec 28–29) | {bh_['n']} | {pct(bh_['hit'])} | {pct(bh_['price'])} | {cents(bh_['edge'])} | {bh_['p2']} | {bh_['games']} | 2 dates; mp coverage 9.5% |")
md.append(f"| Kalshi NHL 85–95c universe (Oct 21–Dec 26) | {kal_meta['rows']} | {pct(kal_meta['baseline']['hit'])} | {pct(kal_meta['baseline']['price'])} | {cents(kal_meta['baseline']['edge'])} | {kal_meta['baseline']['p2']} | {kal_meta['games']} | quote universe; no holdout rows |")
md.append(f"| Historical real-vig NHL 80–95 (book_contract) | {fs_meta['rows']} | {pct(fs_meta['baseline']['hit'])} | {pct(fs_meta['baseline']['price'])} | {cents(fs_meta['baseline']['edge'])} | {fs_meta['baseline']['p2']} | {fs_meta['gids']} | mostly 2023-24; vs fair {cents(fs_meta['baseline']['edge_fair'])} |")
md.append(f"| Role/minutes probe (Dec 1–27, deduped) | {role_meta['rows']} | {pct(role_meta['baseline']['hit'])} | {pct(role_meta['baseline']['price'])} | {cents(role_meta['baseline']['edge'])} | {role_meta['baseline']['p2']} | {role_meta['games']} | overlaps discovery; not independent |")
md.append("")
md.append("Real-leg discovery by price sub-band (one-way, cluster by game):\n")
md.append("| Sub-band | n | Hit | Price | Edge | Cluster p | Folds |")
md.append("|---|---:|---:|---:|---:|---:|---|")
for rule, lab in [("f_band=[0.8, 0.83)", "0.80–0.83"), ("f_band=[0.83, 0.86)", "0.83–0.86"),
                  ("f_band=[0.86, 0.89)", "0.86–0.89"), ("f_band=[0.89, 0.92)", "0.89–0.92"),
                  ("f_band=[0.92, 0.95)", "0.92–0.95")]:
    r = one(Lr, rule)
    md.append(f"| {lab} | {int(r.n)} | {pct(r.hit)} | {pct(r.price)} | {cents(r.edge)} | {r.p2} | {int(r.folds_same_sign)}/{int(r.folds_valid)} |")
md.append("")

md.append("## Candidate filters (29 frozen rules, scored once on holdout)\n")
md.append("Verdict rule: **INCONCLUSIVE** if holdout n<10 or games<3 (or n=0); **CONFIRMED** if holdout holds, same sign as discovery, discovery `fold_stable`, and discovery uncorrected p<0.05; otherwise **NOT CONFIRMED**. "
          "BH/Bonferroni status is reported in the scan section. Four frozen rules match BH-passing scan cells exactly (`prop_pts & model 90–95`, `prop_pts & 83–86`, `no_b2b & gap<-5c`, `band 86–89 & opp_b2b`); "
          "the three `gap >= 0` rules include `gap == 0` rows and do not pass BH as frozen predicates.\n")
md.append(rule_table(hold["rules"]))
md.append("")
md.append("**Notes on frozen-rule discovery stats:** three scan-origin rules were defined with `gap >= 0` and therefore include the 274 F3 `gap == 0` (`cal_p == price`) rows: "
          "`keep_prop_pts_gap0_2` (predicate n=226, +3.25c, p=0.132 vs strict-gap scan cell n=174, +5.33c, p=0.0034, BH), "
          "`keep_gap0_2_model90_95` (predicate n=231, +1.59c, p=0.458 vs strict-gap n=75, +6.17c, p=0.0023, BH), "
          "`keep_rest3d_gap0_2` (predicate n=121, +3.71c, p=0.133 vs strict-gap n=45, +9.18c, p=0.0007, BH). "
          "All three have holdout n=0 (INCONCLUSIVE), so the issue does not change any verdict.\n")
md.append(f"**Combined avoid policy** (drop any leg flagged by the 7 frozen avoid rules): discovery kept n={comb['discovery_kept']['n']} "
          f"(hit {pct(comb['discovery_kept']['hit'])} vs price {pct(comb['discovery_kept']['price'])}, edge {cents(comb['discovery_kept']['edge'])}, p={comb['discovery_kept']['p2']}) "
          f"vs dropped n={comb['discovery_dropped']['n']} ({cents(comb['discovery_dropped']['edge'])}). "
          f"Holdout kept n={comb['holdout_kept']['n']} (hit {pct(comb['holdout_kept']['hit'])}, edge {cents(comb['holdout_kept']['edge'])}) vs dropped n={comb['holdout_dropped']['n']} "
          f"(hit {pct(comb['holdout_dropped']['hit'])}, edge {cents(comb['holdout_dropped']['edge'])}). "
          f"The policy cuts ~55% of discovery legs and only 2/42 holdout legs; the direction is **NOT CONFIRMED** on holdout.\n")

md.append(f"## Discovery scan — real NHL 80–95% legs ({real_meta['variants_tested']} variants, BH/Bonferroni applied)\n")
md.append(f"Family multiple-testing: {real_meta['variants_tested']} variants, BH q=0.10 → **{real_meta['bh_pass']} pass**, Bonferroni alpha {real_meta['bonferroni_alpha']:.2e} → **{real_meta['bonf_pass']} pass**, candidate_pass (BH + fold-stable + usable + |edge|>=1.5c + n>=40 + games>=10) → **{real_meta['candidate_pass']}**.\n")
md.append("Top cells by cluster p (all BH-passing cells are keep; **no avoid cell passes BH**):\n")
md.append(scan_top(Lr, "real", maxn=15))
md.append("")
md.append("**Avoid-side top cells (uncorrected, sorted by edge; none pass BH):**\n")
av = Lr[Lr.usable_feature & (Lr.direction == "avoid")].sort_values("edge").head(12)
md.append(scan_top(av, "avoid", maxn=12))
md.append("")

md.append(f"## Supporting Kalshi NHL 85–95c all-quote universe ({kal_meta['variants_tested']} variants)\n")
md.append("Separate universe (all quotes, not ticket legs); no holdout rows (ends 2026-12-26). Cluster by game; 3 time folds; BH q=0.10 / Bonferroni.\n")
md.append(scan_top(Lk, "kalshi", maxn=15))
md.append("")
md.append("One-way cells of interest: ask 93–95c -3.34c (n=268, p=0.058, 2/3 folds); width 2c -1.59c (n=693, p=0.203, 3/3 folds); "
          "NHL Points -0.89c (n=1,059); Total -0.79c (n=824); Spread +2.36c (n=320, p=0.177, 3/3 folds); side=no -0.39c; side=yes -0.32c. "
          "The two Spread & 91–93 exact entities (`stat=Spread AND band=91-93` / `legtype=game_team AND band=91-93`) are 35/35 hit (+7.54c, 3/3 folds) "
          "but n=35 < 40 so do not pass the n>=40 candidate threshold; treat as a small-sample curiosity.\n")

md.append(f"## Historical real-vig check — fs_parlay_legs.parquet NHL 80–95 ({fs_meta['variants_tested']} variants)\n")
md.append("All 427 rows have `price_source=book_contract` and `fair < ask` (real vig; **not** zero-vig `translated_main_fair` and **not** Kalshi). "
          "413/427 rows are 2023-24; game cluster (`gid`); 3 date folds within 2023-24. **0 of 709 variants pass BH/Bonferroni.**\n")
md.append("| Rule (1-way / top) | n | Hit | Ask | Edge vs ask | Edge vs fair | Cluster p | GIDs | Folds (same/valid) | BH |")
md.append("|---|---:|---:|---:|---:|---:|---:|---:|---|---|")
for rule in ["pp_share=0.50+", "rate_prior=2+", "close_ml=<.45", "band=85-90", "toi=<16",
             "ga10=hi", "shifts=19-23", "rest=2d", "gf10=hi", "backup=no", "ga10=lo", "toi=20+"]:
    r = one(Lf, rule)
    if r is None:
        continue
    md.append(f"| {rule} | {int(r.n)} | {pct(r.hit)} | {pct(r.price)} | {cents(r.edge)} | {cents(r.edge_fair)} | {r.p2} | "
              f"{int(r.gids)} | {int(r.folds_same_sign)}/{int(r.folds_valid)} | {'Y' if r.bh_pass else 'N'} |")
md.append("")
md.append("The 2024-25+2025-26 rows (n=14) are also negative (-7.15c vs ask, p=0.59). The consistent directional story is mild overpricing of "
          "80–95% NO player-points legs vs book ask, larger for high PP share, high prior scoring rate, and low-moneyline-favorite contexts; "
          "it does not survive multiple testing and is not directly comparable to Kalshi ticket legs.\n")

md.append(f"## Role/minutes probe — recent real ticket legs Dec 1–27 ({role_meta['variants_tested']} variants)\n")
md.append("Deduped by ticker (`real_legs_preholdout.jsonl`, 621 legs, 71 games, 12 dates). **Overlaps discovery dates and is not independent; no holdout rows.** "
          "Cluster by game (`event_id`, fallback game code from ticker); 3 date folds; BH q=0.10 / Bonferroni.\n")
md.append(scan_top(Lo, "role", maxn=15))
md.append("")
md.append("One-way role/minutes cells: `l10_mean>=1.0` +7.68c (n=69, 36 games, p=0.007, 2/3 folds, not BH); `l10_rate 0.7–0.9` +5.03c "
          "(n=154, 46 games, p=0.027, 3/3 folds, not BH); `l5_min<15` +4.41c (n=87, p=0.150); `l5_min 15–17` +2.01c (n=122, p=0.432); "
          "`l5_min 20+` -1.12c (n=145, p=0.726); `n_prior 20–30` +3.26c (n=195, p=0.115, 3/3 folds). Market: KXNHLPTS +1.84c, KXNHLGOAL +2.16c, "
          "KXNHLTOTAL +5.95c (n=42), KXNHLAST -4.05c (n=63), KXNHLSPREAD -7.97c (n=37). In-game placement -4.49c (n=53, 3/3 folds, p=0.386). "
          "The BH/Bonferroni cells are mostly small all-hit combinations; treat them as overfit-prone.\n")

md.append("## Data traps and caveats\n")
md.append("1. **Tiny holdout and different market mix:** 42 legs / 17 games / 2 dates; no player props and model coverage 4/42. Most discovery keep signals cannot be scored on holdout; their INCONCLUSIVE verdict is structural, not evidence against them.")
md.append("2. **Date/player concentration:** b2b/opp_b2b discovery edges are dominated by 2026-11-28 (118–119 rows); `gap>=5c` occurs only 2026-11-21..12-02 (prop_pts); `gap==0` occurs only in F3 via `cal_p == price` (274 rows). These are not stable situational edges.")
md.append("3. **Model coverage changes over time:** `model_p` null on 340/388 F3 rows; `cal_p` fills prop_goal/prop_ast but equals price on 274 F3 rows. Any model-gap rule must gate on a valid model value, not the fallback.")
md.append("4. **Small avoid samples:** prop_ast (62 legs, 12 games), spread/alt_spread (48 legs), team_total (10 discovery legs), live (66 legs, 16 games). Holdout tests of spread/alt_spread (n=16) and 92–95c (n=13) went negative but are far from significant and are NOT CONFIRMED.")
md.append("5. **Multiple testing:** 1,569 logged variants plus 29 frozen rules. Only 17/445 real-leg, 3/169 Kalshi, 0/709 historical, 7/246 role variants pass BH; almost all real-leg BH cells are player-prop/model-gap combinations with limited coverage. No avoid signal passes BH anywhere.")
md.append("6. **No sport pooling:** all analyses are NHL only; Kalshi/historical/role universes are reported separately and never pooled with real leg fills.")
md.append("7. **Protected flag / spread size / period untestable:** `prot` is always False in NHL real legs; `abs_spread` is almost constant; `period` is always full. Role/minutes are all null in `real_distinct_legs.parquet`.\n")

md.append("## Evidence / files\n")
md.append("Work directory (scripts, ledgers, frozen rules, holdout eval): `research/freebuff_runs/gb200_009_nhl_band_situations_work/`\n")
md.append("| File | Content |")
md.append("|---|---|")
md.append(f"| `scan_real.py`, `real_scan_ledger.csv`, `real_scan_meta.json` | Discovery scan: {real_meta['variants_tested']} real-leg NHL 80–95% variants, cluster-robust p, date-cluster p, folds, BH/Bonferroni |")
md.append("| `freeze_and_holdout.py`, `frozen_rules.json`, `holdout_eval.json` | 29 frozen rules + combined avoid policy; single holdout scoring pass |")
md.append(f"| `kalshi_scan.py`, `kalshi85_95_scan_ledger.csv`, `kalshi85_95_meta.json` | Supporting Kalshi NHL 85–95c universe: {kal_meta['variants_tested']} variants, BH/Bonferroni |")
md.append(f"| `hist_scan.py`, `fs_parlay_scan_ledger.csv`, `fs_parlay_meta.json` | Historical real-vig NHL 80–95 scan: {fs_meta['variants_tested']} variants, BH/Bonferroni |")
md.append(f"| `role_scan.py`, `role_scan_ledger.csv`, `role_scan_meta.json` | Role/minutes probe Dec 1–27: {role_meta['variants_tested']} variants, BH/Bonferroni |")
md.append("| `real_scan.out`, `holdout.out`, `kalshi_scan.out`, `hist_scan.out`, `role_scan.out` | Printed summaries |")
md.append("")
md.append("Inputs read (read-only): `inputs/real_distinct_legs.parquet`, `inputs/kalshi_legs_85_95.csv.gz`, `inputs/fs_parlay_legs.parquet`, `inputs/real_legs_preholdout.jsonl` (NHL rows only). "
          "No `.db` files opened, no live services or running processes touched, no bets/orders, no commits, no existing reports overwritten.\n")

md.append("## Recommended next steps\n")
md.append("1. Retest the discovery keep candidates (`prop_pts` at 83–86c / model 90–95, opponent-b2b, strict positive gap, `l10_rate 0.7–0.9`) on a holdout that actually contains player props and fresh model coverage; the current 2-day holdout is mostly game-level markets.")
md.append("2. Keep `spread`/`alt_spread`, `92–95c`, `prop_ast`, `live/after-start`, and `80–83c` on a watch list as risk cautions only; none is statistically confirmed.")
md.append("3. Gate model-gap rules on a valid model value and never treat `cal_p == price` (gap=0) as a positive model gap.")
md.append("4. Track b2b/opponent-b2b forward without the 2026-11-28 slate dominating; require multi-slate replication before using it as a keep filter.")
md.append("5. For role/minutes, validate `l10_mean>=1.0` and `l10_rate 0.7–0.9` in a larger independent sample; the historical real-vig scan points the opposite way for high PP share / high prior rate, so do not combine these signals without reconciliation.")

OUT.write_text("\n".join(md) + "\n")
print("WROTE", OUT, len("\n".join(md)), "chars")
print("variants total", total_variants, "verdicts", dict(verdicts))
