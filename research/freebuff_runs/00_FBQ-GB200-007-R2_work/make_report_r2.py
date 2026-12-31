#!/usr/bin/env python3
"""Assemble GB200-007-R2 lane report from work-dir ledgers (no overwrite)."""
import json
import os
import numpy as np
import pandas as pd

W = "/workspace/master-betting/research/freebuff_runs/00_FBQ-GB200-007-R2_work"
REPORT = "/workspace/master-betting/research/gb200_zero_miss/lane_reports/00_FBQ-GB200-007-R2.md"

disc = pd.read_csv(f"{W}/discovery_ledger.csv")
hold = pd.read_csv(f"{W}/holdout_ledger.csv")
rt = pd.read_csv(f"{W}/redteam_r1_candidates_discovery.csv")
kal = pd.read_csv(f"{W}/kalshi_replication_ledger.csv")
supp = json.load(open(f"{W}/supporting_summary.json"))
ds = json.load(open(f"{W}/discovery_summary.json"))
ho = json.load(open(f"{W}/eval_frozen_holdout.json"))
rv = [json.loads(l) for l in open(f"{W}/real_vig_extension_ledger.jsonl")]


def pct(x):
    return "n/a" if x is None or (isinstance(x, float) and (np.isnan(x))) else f"{100*x:.2f}%"


def cents(x):
    return "n/a" if x is None or (isinstance(x, float) and (np.isnan(x))) else f"{100*x:+.2f}c"


def fnum(x, d=3):
    return "n/a" if x is None or (isinstance(x, float) and np.isnan(x)) else f"{x:.{d}f}"


def fold_str(row):
    parts = []
    for i in (1, 2, 3):
        n = row.get(f"fold{i}_n")
        e = row.get(f"fold{i}_edge")
        if pd.isna(n) or n == 0 or pd.isna(e):
            parts.append(f"F{i} n={int(n) if pd.notna(n) else 0}")
        else:
            parts.append(f"F{i} n={int(n)} {100*e:+.2f}c")
    return f"{int(row['fold_same_sign'])}/{int(row['fold_n_valid'])} same sign ({', '.join(parts)})"


dmap = disc.set_index("variant_id").to_dict("index")
hmap = hold.set_index("id").to_dict("index")

L = []
A = L.append
A("# GB200-007-R2 — Refill pass 2: NBA minutes/role, rest, schedule density and blowout on 80–95% legs\n")
A("**Lane:** G_minutes_rest (NBA only) · **Date:** 2026-12-30 · **Research only — no bets, no orders, no DB/API calls, no git push.**\n")
A("## Summary\n")
A("- **Scope & data:** NBA only (`sport == \"nba\"`), real Kalshi ticket legs in the 80–95% band (`0.80 <= price < 0.95`). "
  f"Discovery (`is_holdout == 0`, 2026-10-21..2026-12-27): **{ds['meta']['n_discovery_band']:,} legs, "
  f"{ds['meta']['n_discovery_games']} games, {ds['meta']['n_discovery_dates']} slate dates** (folds F1/F2/F3 = "
  f"{ds['meta']['fold_counts']['1']:,}/{ds['meta']['fold_counts']['2']:,}/{ds['meta']['fold_counts']['3']:,}). "
  "Holdout (`is_holdout == 1`, 2026-12-28..2026-12-29): **240 legs, 10 games, 2 dates**, scored once after freezing. "
  "Independent quote universe: `kalshi_legs_85_95.csv.gz` NBA **13,615 quotes / 393 games / 55 dates (Oct 21–Dec 26 2026; no holdout rows)**.")
A(f"- **Variant count:** **{ds['meta']['variants_nonempty_tested']} new unique non-empty real-leg discovery variants** "
  f"({ds['meta']['variants_defined']} defined; {ds['meta']['duplicate_masks_skipped']} duplicate masks skipped) across 7 families "
  "(24 schedule-density + 8 game-density + 36 minutes/role + 25 price×role + 59 market×role + 19 blowout + 13 R1 red-team composites). "
  f"BH q=0.10 passes: **{ds['bh_q10_pass_count']}**; Bonferroni (alpha=0.05/184={ds['bonferroni_alpha']:.5f}) passes: **{ds['bonferroni_pass_count']}**; "
  f"fold-stable variants: **{ds['fold_stable_count']}**; frozen candidates: **20**. "
  "Supporting/replication: **61** Kalshi quote-universe variants (0 BH q=0.10, 0 Bonferroni, 15 fold-stable), "
  "**25** FS descriptive synthetic-only variants (labelled; no edge/ROI claim), **22** real-vig consensus rows, "
  "**8** R1 red-team discovery diagnostics + **10** post-game blowout diagnostic rows. "
  "Frozen holdout evaluations: **53 rules** (20 candidates + 33 references), scored once; holdout BH passes: **0/53**.")
A("- **No new candidate is CONFIRMED on holdout.** Of the 20 frozen discovery candidates: "
  "**CONFIRMED = 0, NOT CONFIRMED = 7, INCONCLUSIVE = 13**. No discovery variant passed BH/Bonferroni (smallest BH q = 0.290). "
  "so under the pre-declared verdict rule no candidate can be CONFIRMED regardless of holdout direction.")
A(f"- **Baseline (80–95% band):** discovery hit **{pct(ds['baseline_discovery']['hit'])}** vs price "
  f"**{pct(ds['baseline_discovery']['price'])}** (edge **{cents(ds['baseline_discovery']['edge'])}**, conservative p={ds['baseline_discovery']['p_cons']:.3f}); "
  f"holdout hit **{pct(ho['holdout_baseline']['hit'])}** vs **{pct(ho['holdout_baseline']['price'])}** "
  f"(edge **{cents(ho['holdout_baseline']['edge'])}**, p={ho['holdout_baseline']['p_cons']:.3f}, 10 games).")
A("- **Strongest new discovery signals — all fail multiplicity and/or holdout:**")
A("  - **Unstable/sometimes-starter role (NEW):** `start_rate in (0,0.5] strict` (started some but not most of last 10) was "
  "**83.93%** hit vs **88.68%** price (**−4.75c**, n=585, p_cons=0.0092, 3/3 folds); the 80–85c sub-cell "
  "`P08085 & start_rate in (0,0.5] strict` was **63.92%** vs **82.23%** (**−18.31c**, n=97, p_cons=0.0022, 3/3 folds). "
  "**Holdout reversed** for the full atom (`+5.17pp`, n=23 → NOT CONFIRMED) and had **0 legs** for the 80–85c cell (INCONCLUSIVE). "
  "The strict atom is stronger than R1's `start_rate<=0.5` (−2.89pp, n=865) because excluding never-starters isolates genuinely unstable roles.")
A("  - **Mid-spread prop_pts (NEW):** `abs_spread in [6,12) & prop_pts` was **82.71%** vs **88.41%** (**−5.69c**, n=295, p_cons=0.0098, 3/3 folds); "
  "holdout n=8, 100% vs 89.50% (+10.50pp) → **INCONCLUSIVE** (reversed). `abs_spread [9,12) & prop_ast` was +5.92c (n=107, p=0.057, 3/3 folds), holdout n=2 → INCONCLUSIVE.")
A("  - **Schedule density from ET schedule (NEW):** `three_in_five` (−0.15c, n=2,512), `four_in_seven` (−0.85c, n=2,447), "
  "`rest_adv2` (−2.09c, n=214), `rest_diff>=1` (−0.58c, n=987), `both_three_in_four` (+1.77c, n=457, not fold-stable) are all small/null in real legs. "
  "`next_short` (team plays again next day) was **−2.46c** (n=508, p=0.113, 3/3 folds); holdout n=8 → INCONCLUSIVE. "
  "`away_streak_ge2 & b2b` was +4.30c (n=225, p=0.063, 3/3 folds); holdout n=15, +3.53pp → INCONCLUSIVE (1 game). "
  "Independent Kalshi quote universe replicating the direction: `game any_b2b_road` **−3.30pp vs ask / −2.20pp vs mid** (n=1,878, p=0.005, 3/3 folds), "
  "`game any_b2b` **−2.59pp** (n=2,916, p=0.004, not fold-stable), `rest_diff>=1` −1.93pp (n=1,691, 3/3 folds); however **0/61 pass BH**.")
A("  - **Minutes trend (NEW):** `min_accel (l5−l10) <= −2` was **+3.39c** (n=314, p=0.061, 3/3 folds; holdout n=8, −4.13pp → INCONCLUSIVE); "
  "`|l5−season| >= 5` was **−3.89c** (n=475, p=0.042, 3/3 folds; holdout n=19, +9.74pp → NOT CONFIRMED). "
  "Role/minutes thresholds remain inconsistent across time folds vs holdout.")
A("  - **Blowout:** pregame spread-size bins are near zero overall (`<=2` +1.68c n=578; `[6,9)` −1.37c n=902; `[9,12)` −0.53c n=729; `>=14` +1.34c n=128). "
  "Post-game diagnostic: props in a 20+ point blowout hit **86.23%** vs 88.72% price (**−2.49c**, n=886; mean actual minutes 25.6 vs 30.4 in non-blowouts); "
  "`prop_pts` −6.60c (n=192). R1 reported holdout blowout props at −12.07c (n=14). Blowouts hurt props, but the pregame spread proxy does not separate it cleanly in real legs.")
A("- **R1 red-team (discovery robustness):** leave-one-game-out / leave-one-date-out keep the sign of the strongest R1 signals "
  "(80–85 & start_rate<=0.5: worst −11.99c / −12.98c; 3-in-4 & rest2: worst +3.09c / +2.50c; prot: worst −3.09c / −3.29c; "
  "min_trend>=+5: worst −3.10c / −2.98c), so they were not single-game/date artifacts in discovery — but all reversed on the Dec 28–29 holdout, "
  "so none is confirmed and they remain risk cautions only.")
A("- **FS multi-season descriptive check (synthetic zero-vig gate):** in `translated_main_fair` (fair==ask, **no ROI/edge claim**), "
  "low-minute/volatile-role proxies are negative in all 3 seasons: `f_pct_min20<0.5` −1.03pp (n=38,555, 3/3 seasons), "
  "`f_pct_min24<0.25` −0.97pp (n=36,159, 3/3), `f_b2b & f_pct_min24<0.5` −1.49pp (n=11,437, 3/3), "
  "`f_three_in_four & f_pct_min24<0.5` −1.18pp (n=18,212, 3/3). These are descriptive structural hit-rate differences only.\n")

A("## Data and method\n")
A("- **Sport filter:** NBA only; no other sport pooled. **Band:** `0.80 <= price < 0.95` (matches GB200-001/007; 0.95 exact excluded).")
A("- **ET slate-date joins:** the 2026-27 regular-season schedule (`data/lake/sport=nba/table=schedule/season=2027/part.parquet`, "
  "1,231 games) was converted from UTC `date` to **America/New_York** `slate_date` before deriving team schedule features and game keys. "
  f"Validation on discovery prop legs: derived `rest_s` matches provided `rest_days` **{100*ds['meta']['schedule_validation']['rest_days_match_rate']:.2f}%** "
  f"(n={ds['meta']['schedule_validation']['n_prop_rest_checked']:,}) and `b2b_s` matches **{100*ds['meta']['schedule_validation']['b2b_match_rate']:.2f}%**; "
  f"derived `three_in_four` count **{ds['meta']['schedule_validation']['three_in_four_derived_count']}** (exactly matches R1).")
A("- **New pregame-knowable features:** schedule density windows ending on the ET slate date (`three_in_five`, `five_in_seven`, `four_in_seven`, `six_in_ten`), "
  "look-ahead schedule (`next_short` = plays again next day, `next7_ge4`, `next4_ge3`), road/travel proxies (`road5_ge3`, `away_streak_ge2`, `b2b_road`, `b2b_home`), "
  "opponent rest (`opp_rested3`, `opp_four_in_five`, `opp_next_short`, `rest_diff`, `rest_adv2`, `rest_disadv2`, `team_b2b_opp_rested`, `both_three_in_four`); "
  "minutes/role derived (`min_accel = l5−l10`, `min_trend_l10 = l10−season`, `|l5−season|`, `l5/season`, finer minute bands, start-rate bands, DNP×role composites); "
  "finer price/x role, market×role, and blowout-spread interactions. All filters use pregame-known inputs only; post-game `act_min`, `blowout20`, `game_margin` are used only in the blowout diagnostic.")
A("- **Inference & multiplicity:** for each variant, edge = mean(hit) − mean(price); game-cluster and date-cluster robust t p plus exact binomial p vs mean price; "
  "`p_cons` = max of the three. BH q=0.10 and Bonferroni (alpha=0.05/m) within each new family. "
  "Discovery folds: F1 2026-10-21..12-03 (n=1,279), F2 12-08..12-18 (n=1,177), F3 12-21..12-27 (n=1,752); fold-stable requires >=2 valid folds (n>=5), all same sign, min |edge|>=0.5c.")
A("- **Frozen selection/verdict:** discovery n>=30, games>=8, |edge|>=1c, fold-stable; top 20 by `p_cons` frozen before holdout "
  f"(SHA-256 `{open(W+'/frozen_rules.sha256').read().strip()}`). Holdout verdict: INCONCLUSIVE if holdout n<10 or games<3; "
  "else CONFIRMED only if discovery BH q<=0.10 pass AND fold-stable AND same sign with |holdout edge|>=0.5c; otherwise NOT CONFIRMED.\n")

A("## Baseline: NBA 80–95% band\n")
A("| Sport | Sample | n | Games | Dates | Hit | Price | Edge | p_cons |\n|---|---|---:|---:|---:|---:|---:|---:|---:|")
b = ds["baseline_discovery"]
hb = ho["holdout_baseline"]
A(f"| NBA | Discovery | {b['n']:,} | {b['games']} | {b['dates']} | {pct(b['hit'])} | {pct(b['price'])} | {cents(b['edge'])} | {b['p_cons']:.3f} |")
A(f"| NBA | Holdout | {hb['n']:,} | {hb['games']} | {hb['dates']} | {pct(hb['hit'])} | {pct(hb['price'])} | {cents(hb['edge'])} | {hb['p_cons']:.3f} |\n")
A("Baseline discovery sub-bands: 80–85 hit 80.15% vs 82.26% price (−2.11c, n=786); 85–90 87.41% vs 87.15% (+0.26c, n=1,430); "
  "90–95 91.92% vs 91.98% (−0.06c, n=1,992). Holdout sub-bands: 80–85 n=7 (+17.71c), 85–90 n=70 (+1.10c), 90–95 n=163 (+1.44c).\n")

A("## Candidate filters (frozen pre-holdout; scored once on holdout)\n")
A("| Sport | Dir | Rule | Discovery n | Discovery hit | Discovery price | Discovery edge | Fold stability (F1 / F2 / F3) | Holdout n | Holdout hit | Holdout price | Holdout edge | Verdict |")
A("|---|---|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---|")
for r in hold[hold.group == "candidate"].to_dict("records"):
    d = dmap[r["id"]]
    st = fold_str(d)
    hn = int(r["holdout_n"])
    hh = pct(r["holdout_hit"]) if hn > 0 else "n/a"
    hp = pct(r["holdout_price"]) if hn > 0 else "n/a"
    he = cents(r["holdout_edge"]) if hn > 0 and pd.notna(r["holdout_edge"]) else "n/a"
    direction = "avoid" if d["edge"] < 0 else "keep"
    A(f"| NBA | {direction} | `{r['rule']}` | {int(r['discovery_n'])} | {pct(r['discovery_hit'])} | {pct(r['discovery_price'])} | "
      f"{cents(r['discovery_edge'])} | {st} | {hn} | {hh} | {hp} | {he} | **{r['verdict']}** |")
cv = ho["candidate_verdict_counts"]
A(f"\nCandidate verdict counts: **CONFIRMED = {cv.get('CONFIRMED',0)}, NOT CONFIRMED = {cv.get('NOT CONFIRMED',0)}, INCONCLUSIVE = {cv.get('INCONCLUSIVE',0)}**. "
  "No candidate passed discovery BH q=0.10 (smallest BH q=0.290), so none can be CONFIRMED under the pre-declared rule. "
  "Holdout n<10 or games<3 is INCONCLUSIVE by rule.\n")

A("## Key new discovery variants (all new relative to R1; selected atoms/composites)\n")
sel_rules = [
    "start_rate in (0,0.5] strict",
    "P08085 & start_rate in (0,0.5] strict",
    "P83085 & start_rate<=0.5",
    "P08085 & (start<=0.5 & l5<25) double-low role",
    "bench high minutes: start<=0.5 & l5>=25",
    "min_abs_shift |l5-season| >= 5",
    "min_accel (l5-l10) <= -2",
    "min_accel (l5-l10) >= 4",
    "base_l5_min in [20,25)",
    "base_l5_min in [25,28)",
    "base_l5_min >= 33",
    "base_season_min < 20",
    "base_n <= 5 (tiny history sample)",
    "three_in_five (team 3+ games in 5 days)",
    "four_in_seven (team 4+ games in 7 days)",
    "next_short (team plays again next day)",
    "next7_ge4 (team 4+ games in next 7 days)",
    "road5_ge3 (team 3+ road games in last 5 days)",
    "away_streak_ge2 & b2b",
    "rest_adv2 (team rest >= opp rest + 2)",
    "rest_diff>=1 (team more rested than opp)",
    "both_three_in_four (both teams 3-in-4)",
    "game any_b2b (either team b2b)",
    "game any_b2b_road",
    "abs_spread <= 2",
    "abs_spread in [6,9)",
    "abs_spread in [9,12)",
    "abs_spread >= 14",
    "abs_spread in [6,12) & prop_pts",
    "abs_spread [9,12) & prop_ast",
    "abs_spread >= 12 & base_l5_min<25",
    "all props & start_rate<=0.5",
    "all props & next_short",
    "prop_pts & start_rate<=0.5",
    "RT: price<0.85 & low role (start<=0.5 or l5<25)",
    "RT: three_in_four & rest2 & props",
    "RT: prot & pts/ast",
]
A("| Rule | Family | Discovery n | Games | Hit | Price | Edge | p_cons | BH q | Fold stable |")
A("|---|---|---:|---:|---:|---:|---:|---:|---:|---|")
for rule in sel_rules:
    m = disc[disc.rule == rule]
    if len(m) == 0:
        continue
    r = m.iloc[0]
    A(f"| `{rule}` | {r['family']} | {int(r['n'])} | {int(r['games'])} | {pct(r['hit'])} | {pct(r['price'])} | "
      f"{cents(r['edge'])} | {r['p_cons']:.4f} | {r['bh_q']:.3f} | {'yes' if r['fold_stable'] else 'no'} |")
A("\nAll 184 discovery variants: 0 BH q=0.10 passes, 0 Bonferroni passes (alpha=0.000272), 59 fold-stable. "
  "The 7 family sizes sum to 184; details in `discovery_ledger.csv`.\n")

A("## Red-team of R1 top candidates (discovery robustness)\n")
A("| R1 rule | n | Hit | Price | Edge | p_cons | LOGO worst | LODO worst | Top game share | Top date share | Prop edge | Game-line edge |")
A("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
for r in rt.to_dict("records"):
    A(f"| `{r['rule']}` | {int(r['n'])} | {pct(r['hit'])} | {pct(r['price'])} | {cents(r['edge'])} | {r['p_cons']:.4f} | "
      f"{cents(r['logo_worst'])} | {cents(r['lodo_worst'])} | {100*r['top_game_share']:.1f}% | {100*r['top_date_share']:.1f}% | "
      f"{cents(r['prop_edge'])} | {cents(r['game_edge'])} |")
A("\nRed-team reading: the R1 80–85c low-role signals, `prot`, `min_trend>=+5`, `3-in-4 & rest2`, and `b2b & opp_b2b` are not driven by one game or one date in discovery "
  "(LOGO/LODO worst edges keep sign; top-date shares 15–40%). The R1 `three_in_four & rest2` effect is present in both props (+3.11c) and game lines (+4.76c), "
  "and persists as `RT: three_in_four & rest2 & props` (+3.11c, n=530, 3/3 folds, p=0.022) — but holdout reversed it to −3.12pp (n=33, 4 games) → NOT CONFIRMED. "
  "`prot & pts/ast` is strongly negative in discovery (−7.38c, n=282) but fold-unstable (1 valid fold) and prot only exists late in the window; not a deployable pregame rule.\n")

A("## Supporting independent replication: Kalshi 85–95 NBA quote universe\n")
km = supp["kalshi_universe"]["meta"]
kb = supp["kalshi_universe"]["baseline_all"]
kbm = supp["kalshi_universe"]["baseline_all_mid"]
kt = supp["kalshi_universe"]["baseline_team_known"]
ktm = supp["kalshi_universe"]["baseline_team_known_mid"]
A(f"- **Baseline (all 13,615 NBA quotes, 393 games, 55 dates, Oct 21–Dec 26 2026, no holdout):** hit **{pct(kb['hit'])}** vs ask **{pct(kb['price'])}** "
  f"(**{cents(kb['edge'])}**, p={kb['p_cons']:.3f}); vs mid **{cents(kbm['edge'])}** (p={kbm['p_cons']:.3f}). "
  "Most of the vs-ask overpricing is bid–ask spread cost. Team-feature subset (props + team-side spreads, n=7,249; 53.2% of quotes): "
  f"ask edge {cents(kt['edge'])}, mid edge {cents(ktm['edge'])}.")
A(f"- **{supp['kalshi_universe']['variants_tested']} schedule/rest variants** tested with ET-slate schedule joins: "
  f"**0 BH q=0.10 passes**, 0 Bonferroni (alpha={supp['kalshi_universe']['bonferroni_alpha']:.4f}), {supp['kalshi_universe']['fold_stable_count']} fold-stable. "
  "Direction is consistently negative for b2b/dense-schedule rows, echoing the real-leg caution, but no variant survives multiplicity.")
A("\n| Rule | n | Games | Hit | Ask | Edge vs ask | Edge vs mid | p_cons (ask) | p_cons (mid) | Fold stable |")
A("|---|---:|---:|---:|---:|---:|---:|---:|---:|---|")
for r in kal.sort_values("p_cons").head(10).to_dict("records"):
    A(f"| `{r['rule']}` | {int(r['n'])} | {int(r['games'])} | {pct(r['hit'])} | {pct(r['price'])} | {cents(r['edge'])} | "
      f"{cents(r['edge_mid'])} | {r['p_cons']:.4f} | {r['p_cons_mid']:.4f} | {'yes' if r['fold_stable'] else 'no'} |")
A("\nFold-stable top Kalshi cells: `game any_b2b_road` (n=1,878, −3.30pp ask / −2.20pp mid, 3/3 folds, p=0.005), "
  "`rest_diff>=1` (n=1,691, −1.93pp ask / −0.77pp mid, 3/3 folds, p=0.023), `opp_three_in_four` (n=1,466, −1.59pp, 3/3), "
  "`K props & rest_adv2` (n=214, −3.17pp, 2/2), `K: rest_disadv2` (n=228, −6.41pp, 2/2). These are independent-universe observations only (no holdout rows).\n")

A("## Supporting descriptive: fs_parlay_legs multi-season (SYNTHETIC ZERO-VIG — no edge/ROI claims)\n")
A("**Guardrail (CoS-064):** `translated_main_fair` rows have `fair == ask` (zero-vig synthetic). They are used only for descriptive structural hit-rate comparisons; "
  "no taker/maker ROI or EDGE=True claim is made from them. Band n=224,180 (3 seasons: 2023-24/2024-25/2025-26), hit 86.94% vs synthetic 87.69%. "
  "Six of 25 new descriptive splits pass BH q=0.10 *within this descriptive family only* (not tradable edges):")
A("\n| Descriptive rule (synthetic) | n | Hit | Hit diff vs complement | p (game-cluster) | Seasons same sign | BH q (descriptive) | BH pass |")
A("|---|---:|---:|---:|---:|---|---:|---|")
for r in supp["fs_parlay_legs"]["top_abs_hit_diff"]:
    A(f"| `{r['rule']}` | {int(r['n']):,} | {pct(r['hit'])} | {100*r['hit_diff_vs_comp']:+.2f}pp | {r['p_game_cluster_diff']:.5g} | "
      f"{r['season_same_sign']}/{r['season_valid']} | {r['bh_q_descriptive']:.4f} | {'yes' if r['bh_pass_descriptive'] else 'no'} |")
A("\nAll-3-season negative structural splits include `f_pct_min20<0.5` (−1.03pp), `f_pct_min24<0.25` (−0.97pp), "
  "`f_b2b==1 & f_pct_min24<0.5` (−1.49pp), `f_three_in_four & f_pct_min24<0.5` (−1.18pp); `f_min_mean>=33` is +0.78pp. "
  "These are consistent in sign with the real-leg low-role caution, but synthetic and descriptive only.\n")
A("**Real-vig `consensus_main` (reported separately):** in the 0.80–0.95 band n=206, hit 77.67% vs ask 82.71% (−5.04pp), "
  "too narrow for rest/role validation. Extra-band 0.70–0.80 real-vig extension (OUTSIDE primary band, n=1,247, hit 69.37% vs ask 72.14%, −2.77pp) "
  "shows b2b +3.46pp (n=188) and `3-in-4 & min>=30` +6.09pp (n=52) — opposite sign to the band and not a band rule; 0/20 supporting splits pass BH q=0.10.\n")

A("## Post-game blowout diagnostic (not a pregame filter)\n")
A("| Segment | blowout20 | n | Hit | Price | Edge | Mean actual minutes |")
A("|---|---|---:|---:|---:|---:|---:|")
for r in supp["postgame_blowout_discovery"]:
    A(f"| {r['segment']} | {r['blowout20']} | {int(r['n'])} | {pct(r['hit'])} | {pct(r['price'])} | {cents(r['edge'])} | {fnum(r['mean_act_min'],1)} |")
A("\n`blowout20` = |game margin| >= 20 and is known only after the game; it is not in any filter. It confirms props lose accuracy and minutes in blowouts "
  "(props −2.49c overall, `prop_pts` −6.60c), while `prop_3pt` is unaffected (+1.17c). R1's holdout diagnostic showed props −12.07c (n=14). "
  "Pregame spread alone is not a reliable blowout filter in this sample.\n")

A("## Multiple-testing ledger and variant count\n")
A("- **Formal new real-leg discovery family:** 184 unique non-empty variants (193 defined, 8 duplicate masks skipped) — **0 BH q=0.10**, **0 Bonferroni** (alpha=0.000272), "
  "59 fold-stable, 20 frozen candidates. Families: schedule_density 24, schedule_game_density 8, minutes_role_r2 36, price_x_role_r2 25, "
  "mtype_x_role_r2 59, blowout_r2 19, redteam_composite_r2 13.")
A("- **Supporting/replication ledger:** Kalshi independent universe 61 variants (0 BH q=0.10, 0 Bonferroni, 15 fold-stable); "
  "FS synthetic descriptive 25 variants (6 BH-pass within descriptive family only; no edge/ROI claims); real-vig consensus 22 rows "
  "(11 in-band + 11 extension rows; 0/20 non-baseline supporting splits BH-pass); R1 red-team discovery diagnostics 8; post-game blowout diagnostic rows 10.")
A("- **Frozen holdout pass:** 53 rules scored once (20 candidates + 33 references); holdout BH q=0.10 pass **0/53**; "
  "candidate verdicts 0 CONFIRMED / 7 NOT CONFIRMED / 13 INCONCLUSIVE; references 0 CONFIRMED / 17 NOT CONFIRMED / 16 INCONCLUSIVE.")
A("- **Total logged variant/test rows:** 300 in `multiple_testing_ledger_r2.jsonl` (184 real discovery + 61 Kalshi + 25 FS descriptive + 22 real-vig + 8 red-team diagnostics) "
  "plus 10 post-game diagnostic rows and 53 frozen holdout evaluations. No `.db` file was opened; all inputs were derived extracts read-only.\n")

A("## Bottom line for the 4:30 AM ladder\n")
A("No NBA minutes/role, rest, back-to-back, three-in-four, schedule-density, or blowout filter is **CONFIRMED** after refill pass 2. "
  "The 80–95% band remains close to fairly priced in discovery (−0.33c) and scored high on the tiny 10-game holdout (+1.82c). "
  "The only new discovery signals that merit caution labels (not proven edges) are: (1) **unstable sometimes-starter roles** "
  "(`0 < base_start_rate_l10 <= 0.5`, especially in the 80–85c sub-band) — strongest discovery signal but reversed on 23 holdout legs and absent in the 80–85c holdout cell; "
  "(2) **mid-spread `prop_pts`** (`abs_spread 6–12`) — −5.69c discovery, but only 8 holdout legs and reversed; "
  "(3) **dense-schedule / b2b road spots** — small negative in real legs and independently negative in the Kalshi quote universe, but 0/61 BH passes; "
  "(4) **blowout risk for props is real post-game** (prop_pts −6.60c in 20+ pt blowouts), but the pregame spread proxy does not separate it cleanly. "
  "Treat all four as soft risk cautions, never as proven keep/avoid rules; do not deploy any frozen R2 candidate as a hard filter for the 4:30 AM ladder.\n")

A("## Evidence / files\n")
A("Work directory: `research/freebuff_runs/00_FBQ-GB200-007-R2_work/`\n")
A("| File | Content |\n|---|---|")
for fn, desc in [
    ("common_r2.py", "NBA-only loaders, ET schedule-density feature builder, cluster stats, fold/BH helpers"),
    ("variants_r2.py", "New real-leg (193 defined) and Kalshi (61) variant masks"),
    ("discovery_r2.py", "Discovery-only scan of 184 real-leg variants, BH/Bonferroni, folds, R1 red-team diagnostics"),
    ("discovery_ledger.csv", "184 real-leg discovery variants with edges, p_cons, BH q, folds"),
    ("discovery_summary.json", "Discovery metadata, baseline, BH/top lists, red-team summary"),
    ("real_variants_ledger.jsonl", "JSONL copy of discovery ledger"),
    ("freeze_r2.py", "Frozen candidate/reference selector (discovery only)"),
    ("frozen_rules.json / frozen_rules.sha256", "20 frozen candidates + 33 references and SHA-256"),
    ("holdout_r2.py", "Single frozen-rule holdout scoring pass"),
    ("holdout_ledger.csv / eval_frozen_holdout.json", "Holdout scoring results and verdicts"),
    ("supporting_r2.py", "Kalshi independent replication, FS descriptive, real-vig, blowout diagnostic"),
    ("supporting_summary.json", "Supporting results summary"),
    ("kalshi_replication_ledger.csv", "61 Kalshi quote-universe variants (ask and mid edges, BH)"),
    ("fs_descriptive_ledger.jsonl", "25 FS synthetic descriptive variants (banned for edge/ROI claims)"),
    ("real_vig_extension_ledger.jsonl", "22 real-vig consensus rows (band + out-of-band extension)"),
    ("redteam_r1_candidates_discovery.csv", "R1 red-team LOGO/LODO/decomposition diagnostics"),
    ("multiple_testing_ledger_r2.jsonl", "Combined 300-row ledger for all tested variants/checks"),
]:
    A(f"| `{fn}` | {desc} |")
A("\nInputs read-only: `inputs/real_distinct_legs.parquet`, `inputs/fs_parlay_legs.parquet`, `inputs/kalshi_legs_85_95.csv.gz`, "
  "`data/lake/sport=nba/table=schedule/season=2027/part.parquet`. No DB opens, no live services/processes touched, no bets/orders, no commits/pushes.\n")

txt = "\n".join(L)
if os.path.exists(REPORT):
    raise SystemExit(f"Refusing to overwrite existing report: {REPORT}")
with open(REPORT, "w") as f:
    f.write(txt)
print("wrote", REPORT, len(txt), "chars")
