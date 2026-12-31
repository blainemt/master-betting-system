#!/usr/bin/env python3
"""Write GB200-015 refill2 lane report from saved JSON/CSV results."""
import json
from pathlib import Path
import pandas as pd
import common2 as C

WORK = Path(C.WORK)
OUT = Path(C.ROOT) / "research/gb200_zero_miss/lane_reports/GB200-015_refill2.md"

combined = json.load(open(WORK / "combined_summary_refill2.json"))
rt1 = json.load(open(WORK / "redteam_family1_real.json"))
rts = json.load(open(WORK / "redteam_strength.json"))
rt2 = json.load(open(WORK / "redteam_family2_role.json"))
rt3 = json.load(open(WORK / "redteam_family3_fs.json"))
rt4 = json.load(open(WORK / "redteam_family4_kalshi.json"))
hold = json.load(open(WORK / "holdout_eval_refill2.json"))
frozen = json.load(open(WORK / "frozen_rules_refill2.json"))
prior_frozen = json.load(open("/workspace/master-betting/research/freebuff_runs/gb200_015_refill1_nhl_minutes_rest_work/frozen_rules.json"))
prior_fold = {}
for _x in prior_frozen.get("rules", []):
    _r = _x["rule"].replace(" [mapped]", "")
    if _r not in prior_fold:
        _d = _x.get("discovery", {})
        prior_fold[_r] = f"{_d.get('folds_same_sign','—')}/{_d.get('folds_valid','—')}"

L1 = pd.read_csv(WORK / "ledger_family1_real.csv")
L2 = pd.read_csv(WORK / "ledger_family2_role.csv")
L3 = pd.read_csv(WORK / "ledger_family3_fs.csv")
L4 = pd.read_csv(WORK / "ledger_family4_kalshi.csv")


def pct(x, d=2):
    if x is None or pd.isna(x):
        return "—"
    return f"{100*float(x):.{d}f}%"


def c(x, d=2):
    if x is None or pd.isna(x):
        return "—"
    return f"{100*float(x):+.{d}f}c"


def pf(x, d=4):
    if x is None or pd.isna(x):
        return "—"
    return f"{float(x):.{d}f}"


def top_table(L, n=8):
    Ls = L.sort_values("p_cons").head(n)
    out = ["| Rule | n | hit | price | edge | p_cons | folds | fold_stable | BH |",
           "|---|---|---|---|---|---|---|---|---|"]
    for _, r in Ls.iterrows():
        out.append(f"| {r['rule']} | {int(r['n'])} | {pct(r['hit'])} | {pct(r['price'])} | "
                   f"{c(r['edge'])} | {pf(r['p_cons'])} | {int(r['folds_same_sign'])}/{int(r['folds_valid'])} | "
                   f"{'yes' if r['fold_stable'] else 'no'} | {'yes' if r['bh_pass'] else 'no'} |")
    return "\n".join(out)


# candidate table from holdout eval
cand_rows = []
for r in hold["rules"]:
    if r["role"] != "candidate":
        continue
    d = r["discovery"]
    h = r["holdout"]
    disc = f"{d['n']} / {pct(d['hit'])} / {pct(d['price'])} / {c(d['edge'])}"
    fold = f"{d['folds_same_sign']}/{d['folds_valid']} {'stable' if d['fold_stable'] else 'unstable'}"
    if not r["holdout_scorable"]:
        ho = "— / — / — (not scorable)"
    elif h["n"] == 0:
        ho = "0 / — / — (g=0)"
    else:
        ho = f"{h['n']} / {pct(h['hit'])} / {pct(h['price'])} (g={h['games']})"
    cand_rows.append(f"| NHL | {r['family']} | {r['rule']} | {disc} | {fold} | {ho} | {r['verdict']} |")

# reference holdout table for key new dims
keys = ["subj_win10_bin=hi", "subj_win10_bin=lo", "heavy_fav=yes", "heavy_dog=yes",
        "blowout_prone=yes", "close_game=no", "density7=g7_3+", "density14=g14_6+",
        "rest3_own=rest<3", "tired2=tired2+", "last_result=W", "road_three4=yes",
        "game_blowout_prone=yes", "game_close=no"]
ref_rows = []
for r in hold["rules"]:
    if r["role"] != "reference" or r["family"] != "real_new2_1way":
        continue
    if r["rule"] not in keys:
        continue
    d = r["discovery"]; h = r["holdout"]
    ho = "0 / — / — (g=0)" if h["n"] == 0 else f"{h['n']} / {pct(h['hit'])} / {pct(h['price'])} (g={h['games']}, edge {c(h['edge'])})"
    ref_rows.append(f"| NHL | {r['rule']} | {d['n']} / {pct(d['hit'])} / {pct(d['price'])} / {c(d['edge'])} | "
                    f"{d['folds_same_sign']}/{d['folds_valid']} {'stable' if d['fold_stable'] else 'unstable'} | {ho} | {r['verdict']} |")

# redteam prior rest table
prior_keys = [("three4_own=yes", "prior_three4_own_yes"),
              ("three4_game=yes", "prior_three4_game_yes"),
              ("any_b2b_game=yes", "prior_any_b2b_game_yes"),
              ("opp_b2b=opp_b2b", "prior_opp_b2b_yes"),
              ("b2b=b2b", "prior_b2b_yes"),
              ("four6_own=yes & b2b=b2b", "prior_four6_own_yes_b2b"),
              ("opp_three4=yes", "prior_opp_three4_yes"),
              ("band 86-89 & opp_b2b", "prior_band86_89_opp_b2b")]
prior_rows = []
for lbl, k in prior_keys:
    v = rt1[k]
    ex = v.get("excl_1128", {})
    _rule_for_fold = {"three4_own=yes": "three4_own=yes", "three4_game=yes": "three4_game=yes",
                      "any_b2b_game=yes": "any_b2b_game=yes", "opp_b2b=opp_b2b": "opp_b2b=opp_b2b",
                      "b2b=b2b": "b2b=b2b", "four6_own=yes & b2b=b2b": "four6_own=yes AND b2b=b2b",
                      "opp_three4=yes": "opp_three4=yes",
                      "band 86-89 & opp_b2b": "band5=86-89 AND opp_b2b=opp_b2b"}.get(lbl, lbl)
    _folds = prior_fold.get(_rule_for_fold, "—")
    prior_rows.append(f"| {lbl} | {v['n']} / {pct(v['hit'])} / {pct(v['price'])} / {c(v['edge'])} | "
                      f"{pf(v['p_cons'])} | {_folds} | "
                      f"{c(v['loo_date_edge_minmax'][0])}..{c(v['loo_date_edge_minmax'][1])} (p_max {pf(v['loo_date_p_max'])}) | "
                      f"{ex.get('n','—')} / {c(ex.get('edge'))} / p={pf(ex.get('p_cons'))} | "
                      f"{100*v['date_conc']['max_date_share']:.1f}% ({v['date_conc']['max_date']}) |")

fam = combined["families"]
s = rts["strength_hi"]
s_props = rts["strength_hi_prop_pts"]
s_lo = rts["strength_lo"]

md = []
md.append("# GB200-015 — NHL G_minutes_rest — Refill pass 2\n")
md.append("**Lane:** G_minutes_rest (NHL only) · **Refill pass 2** · **Date:** 2026-12-30 PT · "
          "**Research only — no bets, no orders, no DB writes, no live changes, no git operations.**\n")
md.append("This is a new versioned report (`GB200-015_refill2.md`). No existing study report was overwritten or modified "
          "(the prior pass report `GB200-015_refill1.md` is untouched).\n")

md.append("## Summary\n")
md.append(f"- **Universe:** distinct real NHL Kalshi ticket legs in the 80–95% price band (`0.80 <= price < 0.95`). "
          f"**Discovery** (`is_holdout == 0`, 2026-10-29..2026-12-27): **1,013 legs, 168 games, 23 slate dates**. "
          f"**Holdout** (`is_holdout == 1`, 2026-12-28 and 2026-12-29): **42 legs, 17 games, 2 dates** "
          f"(team_total 17, spread 16, total 9; 33 subject-team rows with pregame strength). Scored once after rules were frozen.\n")
md.append(f"- **Variant count:** **{combined['n_variants_total']:,}** new discovery variants across four families — "
          f"real NHL legs {fam['real_new2']['n_variants']:,}, role/minutes probe {fam['role_probe2']['n_variants']:,}, "
          f"historical real-vig NHL {fam['hist_realvig2']['n_variants']:,}, Kalshi NHL 85–95c universe {fam['kalshi_new2']['n_variants']:,}. "
          f"Plus **{hold['n_frozen_rules']} frozen rules** ({sum(1 for x in hold['rules'] if x['role']=='candidate')} candidates + "
          f"{sum(1 for x in hold['rules'] if x['role']=='reference')} references) scored once on the real-leg holdout.\n")
md.append(f"- **Multiple testing (BH q=0.10 and Bonferroni):** under conservative `p_cons = max(game-cluster t p, "
          f"two-sided binomial p vs mean price)`, **0 of {combined['n_variants_total']:,} variants pass BH q=0.10 and 0 pass "
          f"Bonferroni in any family or combined** (combined Bonferroni alpha {combined['combined_bonf_alpha']:.2e}). "
          f"Using cluster p alone, {combined['combined_bh_cluster_only']} pass BH (real {fam['real_new2']['bh_cluster_only']}, "
          f"role {fam['role_probe2']['bh_cluster_only']}, hist {fam['hist_realvig2']['bh_cluster_only']}, "
          f"Kalshi {fam['kalshi_new2']['bh_cluster_only']}) — concentrated in all-hit/small-variance cells and not treated as certified.\n")
md.append(f"- **No candidate filter is CONFIRMED on the holdout.** Of 51 frozen candidates: "
          f"**INCONCLUSIVE = {hold['candidate_verdict_counts'].get('INCONCLUSIVE',0)}, "
          f"NOT CONFIRMED = {hold['candidate_verdict_counts'].get('NOT CONFIRMED',0)}, CONFIRMED = {hold['candidate_verdict_counts'].get('CONFIRMED',0)}** — "
          f"real_new2 19 INCONCLUSIVE / 1 NOT CONFIRMED; role_probe2 10 INCONCLUSIVE (no role cols on holdout); "
          f"hist_realvig2 10 INCONCLUSIVE (historical only); kalshi_mapped2 9 INCONCLUSIVE / 2 NOT CONFIRMED. "
          f"Holdout BH q=0.10 on `p_cons`: **0 of {len(hold['rules'])}** frozen rules pass.\n")
md.append(f"- **Baseline (80–95% band):** discovery hit **88.94%** vs mean price **87.69%** (edge **+1.26c**, p_cons=0.2722, 168 games). "
          f"Holdout hit **90.48%** vs price **90.31%** (edge **+0.17c**, p_cons=1.0, 17 games). No band-level mispricing.\n")
md.append(f"- **NEW strongest discovery signal — strict pregame team strength (`pre_win10 >= 0.65`):** "
          f"real legs n={s['n']}, hit {pct(s['hit'])} vs price {pct(s['price'])} (**{c(s['edge'])}**, p_cons={pf(s['p_cons'])}, "
          f"{s['games']} games, {int(L1[L1.rule=='subj_win10_bin=hi'].iloc[0].folds_same_sign)}/{int(L1[L1.rule=='subj_win10_bin=hi'].iloc[0].folds_valid)} folds stable, {s['n_dates_pos']}/{s['n_dates_total']} dates positive). "
          f"Red-team: leave-one-date-out edges stay {c(s['loo_edge_minmax'][0])}..{c(s['loo_edge_minmax'][1])} (p_max {pf(s['loo_p_max'])}); "
          f"excluding 2026-11-28 gives n={s['excl_1128']['n']}, {c(s['excl_1128']['edge'])}, p_cons={pf(s['excl_1128']['p_cons'])}; "
          f"top team CAR is {s['top_teams']['CAR']}/{s['n']} rows and ex-CAR is +5.63c (n=144, p_cons=0.043); "
          f"adjusted OLS (price, rest, market, venue) = {c(rts['adjusted_ols']['_hi']['coef'])} (p={pf(rts['adjusted_ols']['_hi']['p'])}). "
          f"Role probe confirms: strength_bin=hi n={rt2['new_strength_hi']['n']}, {pct(rt2['new_strength_hi']['hit'])} vs "
          f"{pct(rt2['new_strength_hi']['price'])} (**{c(rt2['new_strength_hi']['edge'])}**, p_cons={pf(rt2['new_strength_hi']['p_cons'])}, "
          f"3/3 folds; OLS {c(rt2['adj_ols_strength_hi']['_hi']['coef'])} p={pf(rt2['adj_ols_strength_hi']['_hi']['p'])}). "
          f"**BUT cross-universe and holdout do not confirm:** Kalshi NHL Points strength_hi +0.37c (n=241, p=1.0) vs strength_lo -4.77c "
          f"(n=191) — direction only, no hi edge; historical real-vig 2023-24 strength_hi -2.52c (n=93, p=0.56); "
          f"holdout n=11, 6 games, 90.91% vs 89.45% (**+1.45c**, same sign, thin). NOT CONFIRMED; forward-test only.\n")
md.append(f"- **Red-team of earlier rest / 3-in-4 / 4-in-6 signals:** the refill1 rest signals are **not** explained by team strength "
          f"(adjusted OLS: three4_own +6.29c p=0.0082; any_b2b_game +5.03c p=0.0312; opp_b2b +5.03c p=0.0398; three4_game +5.82c p=0.0113), "
          f"and LOO-date edges stay positive — **but** exclusion of the single date 2026-11-28 (128 legs, 12.6% of discovery) removes "
          f"significance: three4_own +4.96c p_cons=0.183 (n=84), any_b2b_game +3.53c p_cons=0.165 (n=174), opp_b2b +3.42c p_cons=0.399 (n=85). "
          f"Rest cells are 42–61% on 2026-11-28. New extended density dims are weak: density7 +1.14c p=0.372, density14 +0.92c p=0.472, "
          f"tired2 +3.43c p=0.399; rested3+ n=3. No rest rule is robust; holdout density7=g7_3+ n=17, -7.53c.\n")
md.append(f"- **Red-team of the refill1 historical 'opposite sign' claim:** the historical real-vig NHL sample has **427 rows: 413 from 2023-24, "
          f"12 from 2024-25, 2 from 2025-26** (86 dates, 88 games; baseline -3.79c). So `three4_own=yes` opposite sign is effectively a "
          f"**single-season 2023-24** result: 2023-24 n=60, 71.7% vs 88.3% (-16.68c); 2024-25 n=10, 80.0% (-6.05c); 2025-26 n=1. "
          f"Multi-season replication is not possible from this extract. New historical cells: road_three4=yes n=56, 69.6% vs 88.2% "
          f"(-18.50c, p_cons=0.0059, 2/2 folds, 2023-24 heavy); blowout_prone & pp_share 0.50+ n=70, -15.41c p_cons=0.0027; "
          f"blowout_prone & player_points n=243, -7.15c p_cons=0.0084, 3/3 folds (historical only, no holdout).\n")
md.append(f"- **Minutes / role (real ticket probe, Dec 2–27 2026, overlaps discovery, NOT independent/holdout):** new role dims "
          f"`min_gap` (+0.84c), `pp_dep` high (+0.86c p=0.731), `role_stable` (+2.29c p=0.260), `min_gap>1` (+0.84c p=0.632) are not "
          f"fold-stable/significant. Only `strength_bin=hi` (above) and `season_min 15–18 & band 80–85` (n=41, +15.39c, p_cons=0.0065, "
          f"2/2 folds, unstable one-date profile) stand out. Post-game minutes diagnostic: misses did not have lower minutes "
          f"(miss 18.77 vs l5 18.64, +0.12; hit 17.85 vs l5 17.92, -0.07); minutes drop >=3 n=46, +2.35c p=0.814. "
          f"Blowout diagnostic (post-game): subject led by >=2 n=146, 82.9%, -5.52c; trailed by >=2 n=163, 95.1%, +6.94c p=0.0035 — "
          f"real for props/unders on leading teams but post-game-only.\n")
md.append(f"- **Blowout pregame proxy:** strict pregame `abs(gd_gap)` did **not** validate as a blowout predictor in the 2026 data: "
          f"real legs high bin actual margin>=3 share 37.3% vs low 49.4% vs mid 26.1% (non-monotonic; role probe 2026 same pattern: "
          f"even gd_gap games had 87.8% margin>=3 on 8 games). Kalshi same non-monotonic (low 56.7%, high 33.9%). Only historical "
          f"2023-24 fs is monotonic (heavy_fav 47.4%, heavy_dog 42.9%, fav 33.3%, dog 30.2%, even 17.0%). Thus no reliable pregame "
          f"blowout filter exists from these 2026 inputs; `blowout_prone=yes` was -7.15c in 2023-24 fs but +0.86c p=0.564 in 2026 real legs "
          f"and -0.15c on holdout.\n")
md.append(f"- **Kalshi NHL 85–95c supporting universe (2,203 quotes / 373 games / 51 dates, Oct 21–Dec 26 2026, no holdout):** baseline "
          f"hit 89.24% vs ask 89.62% (-0.38c, p=0.635). New top rule `team_last_result=W & Spread` n=148, 94.59% vs 88.18% (+6.41c, "
          f"p_cons=0.0147, 3/3 folds); `team_rest3=rest<3 & Spread` n=231, +4.74c p_cons=0.0236, 3/3. Prior refill1 Spread rest cells hold "
          f"under leave-one-date-out: `Spread & any_four6` n=91, 97.80% vs 88.60% (+9.20c, LOO edges +8.98..+10.31c, p_max=0.0054, "
          f"33 dates, max-date share 8.8%); `Spread & any_b2b` n=70, +9.49c, LOO p_max=0.0128. These are more date-robust within Kalshi "
          f"than the real-leg rest cells, but all Spread legs are side=no and there is no independent holdout coverage (holdout spread "
          f"rules scored n<=13).\n")
md.append("- **Bottom line for the 4:30 AM NHL ladder:** no NHL minutes/role, rest, back-to-back, three-in-four, four-in-six or blowout "
          "filter is **CONFIRMED** after refill2. The new strict pregame team-strength signal (`pre_win10>=0.65`) is the most date-robust "
          "2026 discovery candidate (positive across every leave-one-date-out fold, survives price/rest/market adjustment), but it fails "
          "BH on p_cons, shows no high-bin edge on Kalshi Points or historical 2023-24, and the holdout is too thin (n=11, +1.45c). "
          "Rest-density signals are still 2026-11-28-dependent and opposite in 2023-24 fs. Keep the band as near fair "
          "(+1.26c discovery, +0.17c holdout) and treat all signals as forward-test candidates only; do not deploy as proven edges.\n")

md.append("## Data and method\n")
md.append("- **Sport filter:** `sport == \"nhl\"` only; never pooled with other sports. Real ticket, role probe, historical real-vig "
          "and Kalshi universes are reported separately.\n")
md.append("- **Schedule rest features:** derived from `data/lake/sport=nhl/table=schedule/season=2027/part.parquet` (regular season `R`) "
          "for 2026-27, and seasons 2024/2025/2026 for `fs_parlay_legs`. Team rest = days since previous regular-season game; b2b = rest 1; "
          "three-in-four = >=3 games in the 4-day window ending on game date; four-in-six = >=4 games in the 6-day window; "
          "**NEW density7 = >=3 games in the 7-day window; density14 = >=6 games in the 14-day window; rest_diff = own rest - opponent rest "
          "with new magnitudes tired2+ (<=-2) and rested3+ (>=3); road_b2b, road_three4, home_four6, rested_vs_b2b, b2b_vs_rested, both_three4.** "
          "Game keys (`26OCT29BOSSTL`) were parsed to schedule games (100% match in real and Kalshi universes).\n")
md.append("- **NEW strict pregame team-strength / blowout proxies:** for each team-game, `pre_win10` and `pre_gd10` (win rate and goal "
          "differential over the last 10 games) and `pre_win5/pre_gd5/pre_win_st/pre_gd_st/pre_last_win` use only games dated strictly before "
          "the current game (`shift(1)` inside team before rolling/expanding). `gd_gap = pre_gd10 - opp_pre_gd10`; `win_gap = pre_win10 - "
          "opp_pre_win10`; bins: heavy_dog <=-0.8, dog -0.8..-0.2, even -0.2..0.2, fav 0.2..0.8, heavy_fav >=0.8; blowout_prone = |gd_gap|>=0.8; "
          "close_game = |gd_gap|<=0.25; hot_form = pre_win5 - pre_win10. No post-game leakage.\n")
md.append("- **Validation:** real-leg subject-team schedule rest matches supplied `rest_days`, `b2b`, `b2b` on **951/951 = 100%**; pregame "
          "strength is non-null for all 1,055 band rows (951 subject-team rows + 104? game-level rows; 95 total/spread legs use game-level "
          "strength). Historical fs: 426/427 rows team-mapped and 426/427 strength-joined. Kalshi: 2,203/2,203 game strength joined, "
          "1,379/2,203 team-mapped (all Points + Spread).\n")
md.append("- **Holdout discipline:** selection, tuning and rule freezing used discovery outputs only (`frozen_rules_refill2.json` written "
          "before `holdout_eval_refill2.py`). Holdout was scored once. Verdict rule: INCONCLUSIVE if holdout n<10 or games<3 or rule not "
          "holdout-scorable; CONFIRMED requires discovery BH pass on `p_cons` + fold-stable + holdout same sign with |edge|>=0.5c; "
          "otherwise NOT CONFIRMED.\n")
md.append("- **Guardrails:** no synthetic-ask/zero-vig rows: `fs_parlay_legs` was gated to `price_source=book_contract` and `fair < ask` "
          "(427/427 real-vig); Kalshi uses real asks; no taker/maker ROI or EDGE=True claim is made and no maker-fill simulation is triggered. "
          "No DB files were opened; local compute only (all scripts <512 MB RAM, no heavy training/join offload needed).\n")

md.append("## Variant count and multiple-testing summary\n")
md.append("| Family | Variants | Fold-stable (n>=40, |edge|>=1.5c) | BH q=0.10 on p_cons | Bonferroni on p_cons | Cluster-only BH | Min p_cons (rule) |")
md.append("|---|---|---|---|---|---|---|---|")
for famname in ["real_new2", "role_probe2", "hist_realvig2", "kalshi_new2"]:
    f = fam[famname]
    md.append(f"| {famname} | {f['n_variants']} | {f['fold_stable_big']} | {f['bh_p_cons']} | {f['bonf_p_cons']} | "
              f"{f['bh_cluster_only']} | {pf(f['min_p_cons'])} ({f['min_p_cons_rule']}) |")
md.append(f"| **Combined** | **{combined['n_variants_total']}** | — | **{combined['combined_bh_p_cons']}** | "
          f"**{combined['combined_bonf_p_cons']}** | **{combined['combined_bh_cluster_only']}** | alpha={combined['combined_bonf_alpha']:.2e} |\n")
md.append("Full per-variant ledger: `research/freebuff_runs/gb200_015_refill2_nhl_minutes_rest_work/multiple_testing_ledger_refill2.csv` "
          "(and family ledgers `ledger_family1_real.csv`, `ledger_family2_role.csv`, `ledger_family3_fs.csv`, `ledger_family4_kalshi.csv`).\n")

md.append("## Red-team of refill1 rest candidates (real 2026 discovery)\n")
md.append("| Rule | Discovery n / hit / price / edge | p_cons | Folds | LOO-date edge range (p_max) | Excl 2026-11-28 | Max-date share |")
md.append("|---|---|---|---|---|---|---|")
md.extend(prior_rows)
md.append("\n- Adjusted OLS (cluster-robust by game; controls price, gd_gap, venue, market): three4_own **+6.29c** (se 2.34c, p=0.0082); "
          "any_b2b_game **+5.03c** (se 2.31c, p=0.0312); opp_b2b **+5.03c** (se 2.42c, p=0.0398); three4_game **+5.82c** (se 2.27c, p=0.0113). "
          "Rest groups are not stronger teams (three4_own=yes mean gd_gap -0.14 vs -? +0.18 for no; mean pre_win10 0.491 vs 0.504), so the "
          "signals are not team-strength confounding; date concentration on 2026-11-28 is the main failure.\n")
md.append("- Date profile (all discovery dates): 2026-11-28 has 128 legs / 13 games, 78.9% three4_own share, 92.2% b2b share, edge +5.75c. "
          "Other high-rest dates did not repeat: 2026-12-04 36 legs / 58.3% three4 share / edge +0.61c; 2026-12-11 99 legs / 18.2% three4 "
          "share / edge -1.43c. Largest non-rest dates are mixed (2026-12-21 135 legs / edge -1.36c; 2026-11-21 72 legs / -5.14c).\n")

md.append("## New strongest discovery cells by family (top 8 by p_cons; full ledgers in work dir)\n")
md.append("### Family 1 — real 2026 NHL legs, new schedule + pregame-strength dims\n")
md.append(top_table(L1, 8) + "\n")
md.append("### Family 2 — real ticket minutes/role probe (Dec 2–27 2026; overlaps discovery, not independent)\n")
md.append(top_table(L2, 8) + "\n")
md.append("### Family 3 — historical real-vig NHL 80–95 (2023-24 carries 413/427 rows)\n")
md.append(top_table(L3, 8) + "\n")
md.append("### Family 4 — Kalshi NHL 85–95c pregame universe (supporting; no independent holdout)\n")
md.append(top_table(L4, 8) + "\n")

md.append("## Pre-frozen reference rules: holdout outcomes for key new dims\n")
md.append("| Sport | Rule | Discovery n / hit / price / edge | Fold stability | Holdout n / hit / price | Verdict |")
md.append("|---|---|---|---|---|---|")
md.extend(ref_rows)
md.append("\n- Reference holdout notes: `subj_win10_bin=hi` repeats direction on only 11 holdout legs (+1.45c); "
          "`subj_win10_bin=lo` 5 legs all hit; `density7=g7_3+` flips sign on holdout (-7.53c, n=17); `heavy_dog=yes` -10.80c on 10 legs. "
          "None of these are confirmable at this holdout size.\n")

md.append("## Candidate filters (51 frozen candidates, scored once on holdout)\n")
md.append("| Sport | Family | Rule | Discovery n / hit / price / edge | Fold stability | Holdout n / hit / price | Verdict |")
md.append("|---|---|---|---|---|---|---|")
md.extend(cand_rows)
md.append("\n- Skipped Kalshi rules unmappable to real-leg fields: " + ", ".join(frozen.get("skipped_unmappable_kalshi", [])) + ".\n")
md.append(f"- Candidate verdict counts: {hold['candidate_verdict_counts']}; by family: {hold['candidate_verdict_counts_by_family']}.\n")
md.append("- Reason code for every NOT CONFIRMED candidate: discovery BH on `p_cons` was not passed (0 passes in all families), so CONFIRMED "
          "was impossible under the pre-declared rule, even when holdout edge was positive (e.g. R2-007 `subj_win10_bin=hi` holdout +1.45c) "
          "or negative (R2-045/R2-046 `rest3_own=rest<3 & Spread` holdout -4.77c). The two NOT CONFIRMED Kalshi-mapped rules are evaluable "
          "on holdout because spread legs exist, but both have opposite holdout sign.\n")

md.append("## Role/minutes and blowout diagnostics detail\n")
d2 = rt2["diagnostics"]
md.append(f"- **Role probe universe:** {rt2['n']} legs, {rt2['games']} games, {rt2['dates']} dates; baseline {pct(rt2['baseline']['hit'])} vs "
          f"{pct(rt2['baseline']['price'])} ({c(rt2['baseline']['edge'])}, p_cons={pf(rt2['baseline']['p_cons'])}); markets {rt2['market_mix']}; "
          f"role fields non-null on {rt2['role_fields_nonnull']} rows, strength non-null {rt2['strength_nonnull']}.\n")
md.append(f"- New role candidates: `min_gap` (l5_min - l10_mean) lt/gt bins no edge; `pp_dep=high` n={rt2['new_pp_dep_high']['n']} "
          f"{c(rt2['new_pp_dep_high']['edge'])} p_cons={pf(rt2['new_pp_dep_high']['p_cons'])}; `pp_dep=zero` n={rt2['new_pp_dep_zero']['n']} "
          f"{c(rt2['new_pp_dep_zero']['edge'])}; `role_stable` n={rt2['new_role_stable']['n']} {c(rt2['new_role_stable']['edge'])} "
          f"p_cons={pf(rt2['new_role_stable']['p_cons'])}; `role_shift` n={rt2['new_role_shift']['n']}. Prior role checks: "
          f"`l10_rate 0.7-0.9` n={rt2['prior_l10_rate_07_09']['n']} {c(rt2['prior_l10_rate_07_09']['edge'])} p_cons={pf(rt2['prior_l10_rate_07_09']['p_cons'])}; "
          f"`l5_18<18 & l10_rate 0.7-0.9` n={rt2['prior_l5_18_lt18_rate']['n']} {c(rt2['prior_l5_18_lt18_rate']['edge'])} "
          f"p_cons={pf(rt2['prior_l5_18_lt18_rate']['p_cons'])}; `l10_mean 1.0+` n={rt2['prior_l10_mean_ge1']['n']} "
          f"{c(rt2['prior_l10_mean_ge1']['edge'])} p_cons={pf(rt2['prior_l10_mean_ge1']['p_cons'])} (not fold-stable).\n")
md.append(f"- **Post-game minutes:** missing props do not have lower minutes than their l5 baseline (miss mean minutes "
          f"{d2['actual_minutes_mean_miss']} vs l5 diff {d2['actual_vs_l5_mean_miss']:+.2f}; hits {d2['actual_minutes_mean_hit']} vs l5 diff "
          f"{d2['actual_vs_l5_mean_hit']:+.2f}); minutes drop >=3 share {pct(d2['minutes_drop3_share'])} with {c(d2['minutes_drop3_hit']['edge'])} "
          f"(n={d2['minutes_drop3_hit']['n']}, p_cons={pf(d2['minutes_drop3_hit']['p_cons'])}).\n")
if "led2" in d2:
    md.append(f"- **Blowout (post-game only, NOT filter):** subject led by >=2 n={d2['led2']['n']} hit {pct(d2['led2']['hit'])} "
              f"edge {c(d2['led2']['edge'])} (p_cons={pf(d2['led2']['p_cons'])}, mean minutes-vs-l5 {d2['led2']['mean_minus_l5']}); "
              f"trailed by >=2 n={d2['trailed2']['n']} hit {pct(d2['trailed2']['hit'])} edge {c(d2['trailed2']['edge'])} "
              f"(p_cons={pf(d2['trailed2']['p_cons'])}); margin>=3 n={d2['margin_ge3']['n']} edge {c(d2['margin_ge3']['edge'])}; "
              f"margin<=1 n={d2['margin_le1']['n']} edge {c(d2['margin_le1']['edge'])}.\n")

md.append("## Data files / reproducibility\n")
md.append("- Work dir: `research/freebuff_runs/gb200_015_refill2_nhl_minutes_rest_work/` (scripts `common2.py`, `sched2.py`, "
          "`scan_family1_real.py`, `scan_family2_role.py`, `scan_family3_fs.py`, `scan_family4_kalshi.py`, `redteam_strength.py`, "
          "`freeze_rules_refill2.py`, `holdout_eval_refill2.py`, `combine_ledgers.py`, `write_report.py`; outputs ledgers, redteam JSONs, "
          "`frozen_rules_refill2.json`, `holdout_eval_refill2.json`, `combined_summary_refill2.json`). No raw prediction dumps were "
          "created, so no dump deletion was needed; shared input parquets and other studies' files were not touched.\n")
md.append("- No database files were opened; no credential files read; no git commit/push; no bets or trading APIs called.\n")

text = "\n".join(md) + "\n"
if OUT.exists():
    alt = OUT.with_name("GB200-015_refill2_v2.md")
    alt.write_text(text)
    print("target existed; wrote", alt)
else:
    OUT.write_text(text)
    print("wrote", OUT, len(text), "chars")
