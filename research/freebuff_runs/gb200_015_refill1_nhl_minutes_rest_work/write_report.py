#!/usr/bin/env python3
"""Build GB200-015 refill1 lane report from compact JSON outputs (part 1)."""
import json, math
from pathlib import Path
import pandas as pd

ROOT = Path("/workspace/master-betting")
WORK = ROOT / "research/freebuff_runs/gb200_015_refill1_nhl_minutes_rest_work"
REPORT = ROOT / "research/gb200_zero_miss/lane_reports/GB200-015_refill1.md"


def pct(x):
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return "—"
    return f"{100*x:.1f}%"


def cents(x):
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return "—"
    return f"{100*x:+.2f}c"


def hc(h):
    if h["n"] == 0:
        return "0 / — / — / —"
    return f"{h['n']} / {pct(h['hit'])} / {pct(h['price'])} / {cents(h['edge'])}"


def folds(d):
    nv = d.get("folds_valid", 0) or 0
    ns = d.get("folds_same_sign", 0) or 0
    st = "stable" if d.get("fold_stable") else "unstable"
    return f"{ns}/{nv} {st}"


def main():
    ev = json.loads((WORK / "holdout_eval.json").read_text())
    rules = ev["rules"]
    cands = [x for x in rules if x["role"] == "candidate"]
    refs = [x for x in rules if x["role"] == "reference"]
    md = []
    md.append("# GB200-015 — NHL G_minutes_rest — Refill pass 1\n")
    md.append("**Lane:** G_minutes_rest (NHL only) · **Refill pass 1** · **Date:** 2026-12-30 PT · "
              "**Research only — no bets, no orders, no DB writes, no live changes, no git operations.**\n")
    md.append("This is a new versioned report (`GB200-015_refill1.md`). No earlier `GB200-015.md` lane report exists "
              "(the original 015 launch failed with `submit_failed`); no existing `*.md`/`*.json` study file was overwritten or modified.\n")
    md.append("## Summary\n")
    md.append("- **Universe:** distinct real NHL Kalshi ticket legs in the 80–95% price band (`0.80 <= price < 0.95`). "
              "**Discovery** (`is_holdout == 0`, 2026-10-29..2026-12-27): **1,013 legs, 168 games, 23 slate dates**. "
              "**Holdout** (`is_holdout == 1`, 2026-12-28 and 2026-12-29): **42 legs, 17 games, 2 dates**, scored once after rules were frozen.\n")
    md.append("- **Variant count:** **2,663** new discovery variants logged across four families — real NHL legs 680 "
              "(177 fold-stable), role/minutes probe 827 (220 fold-stable), historical real-vig NHL 534 (166 fold-stable), "
              "Kalshi NHL 85–95c universe 622 (98 fold-stable). Plus **72 frozen rules** (39 candidates + 33 references) scored once on the real-leg holdout.\n")
    md.append("- **Multiple testing (BH q=0.10 and Bonferroni):** under the conservative p (`p_cons = max(game-cluster t p, two-sided binomial p vs mean price)`), "
              "**0 of 2,663 variants pass BH q=0.10 and 0 pass Bonferroni in any family**. "
              "Using cluster p alone, 30 (real), 13 (role probe), 0 (historical fs), 34 (Kalshi) pass BH, and 4/9/0/17 pass Bonferroni — "
              "but those cluster-only passes are concentrated in all-hit small cells where cluster residual variance is zero; they are not treated as certified.\n")
    md.append("- **No candidate filter is CONFIRMED on the holdout.** Of 39 frozen candidates: **INCONCLUSIVE = 36, NOT CONFIRMED = 3, CONFIRMED = 0** "
              "(real-rest 17 INCONCLUSIVE / 3 NOT CONFIRMED; role probe 10 INCONCLUSIVE; Kalshi-mapped 9 INCONCLUSIVE). "
              "Holdout BH q=0.10 on `p_cons`: **0 of 72** frozen rules pass. Because no discovery variant passed BH on `p_cons`, "
              "no rule can be CONFIRMED under the pre-declared verdict rule.\n")
    md.append("- **Baseline (80–95% band):** discovery hit **88.94%** vs mean price **87.69%** (edge **+1.26c**, cluster p=0.2722, p_cons=0.2722). "
              "Holdout hit **90.48%** vs price **90.31%** (edge **+0.17c**, p=0.9742, 17 games). No band-level mispricing.\n")
    md.append("- **Rest / three-in-four / four-in-six (new schedule-derived dims, 2026 real legs):** the strongest discovery signals are keep-direction: "
              "`market=prop_pts & rest_adv2=no & price 83–86` (n=117, hit 94.0% vs 84.2%, +9.85c, p_cons=0.0021, 2/2 folds stable), "
              "`four6_own=yes & b2b` (n=69, 98.6% vs 88.0%, +10.55c, p_cons=0.0026), `three4_game=yes & opp_b2b` (n=169, 94.7% vs 87.9%, +6.78c, p_cons=0.0044), "
              "and 1-way `three4_own=yes` (n=185, 94.1% vs 88.0%, +6.09c, p_cons=0.0089, 3/3 folds stable). "
              "**Caveats:** `three4_own=yes` is 101/185 rows (54.6%) on 2026-11-28, 173/185 are player props, excluding 11-28 gives +4.96c (n=84, p=0.076); "
              "and historical real-vig NHL shows the **opposite sign** (`three4_own=yes` n=71, 73.2% vs 87.9%, **-14.66c**, p_cons=0.0091, 2/2 folds). "
              "No rest rule is robust across universes.\n")
    md.append("- **Minutes / role (real ticket probe, Dec 1–27 2026, overlaps discovery, NOT independent/holdout):** new role splits over prior `l10_rate 0.7–0.9` "
              "are strong but small: `roadtrip=road2+ & l10_rate 0.7–0.9` (n=47, all hit, +12.36c, p_cons=0.0032, 23 games), "
              "`l5_18<18 & l10_rate 0.7–0.9` (n=76, 97.4% vs 87.3%, +10.09c, p_cons=0.0050, 3/3 folds), `l5_18<18 & l10_ppp 1–2` (n=59, 96.6%, +8.32c). "
              "Prior `l10_mean>=1` is not fold-stable (H1 +10.1c vs H2 +1.8c, n=20) and is 68/69 points. "
              "The holdout has **zero player props**, so all 10 frozen role candidates are structurally INCONCLUSIVE (n=0).\n")
    md.append("- **Kalshi NHL 85–95c pregame universe (supporting, Oct 21–Dec 26 2026, no holdout):** baseline 2,203 quotes / 373 games, hit 89.24% vs ask 89.62% (-0.38c). "
              "Strong new rest cells: `Spread & any_four6_game & ask 85–88` (n=50, all hit, +13.64c, p_cons=0.00135), `any_four6_game & Spread` (n=91, 97.8%, +9.20c), "
              "`team_four6=yes & Spread` (n=65, 98.5%, +10.25c), `any_b2b_game=yes & Spread` (n=70, 98.6%, +9.49c), `Total & b2b & ask 91–93` (n=43, all hit, +7.56c). "
              "All Spread legs are side=no (320/320); these are supporting-universe hypotheses with no independent holdout.\n")
    md.append("- **Blowout (post-game diagnostic, NOT a filter):** across all four datasets, legs on the **leading** side underperform in blowouts "
              "(2026 real legs: subject led >=2 `-8.14c` n=251 vs trailed `+7.53c` n=253; historical fs: led >=2 `-13.43c` n=129 vs trailed `+1.70c` n=123; "
              "Kalshi: points subject led >=2 `-12.88c` n=338 vs trailed `+7.18c` n=283). "
              "Pregame blowout proxies are weak/unavailable: `abs_spread` is constant (1.5) in real legs; historical `close_ml` blowout rate is 31.2% (<.45) vs 40.6% (.45–.60) vs 37.2% (.60+); "
              "role probe has no pregame spread. Blowout risk is real for props/unders on leading teams but cannot be filtered pregame from these inputs.\n")
    md.append("- **Bottom line for the 4:30 AM NHL ladder:** no NHL minutes/role, rest, back-to-back, three-in-four, four-in-six or blowout filter is **CONFIRMED**. "
              "Rest-density signals (3-in-4, 4-in-6, any-b2b) look positive in 2026 real legs and in the Kalshi 85–95 universe, but they are date-concentrated (2026-11-28), "
              "prop-heavy, opposite in the historical real-vig sample, and too thin on the 42-leg holdout to score. "
              "The band itself is close to fairly priced (+1.26c discovery, +0.17c holdout). Keep these as forward-test candidates only; do not deploy as proven edges.\n")

    md.append("## Data and method\n")
    md.append("- **Sport filter:** `sport == \"nhl\"` only; never pooled with other sports. Real ticket, role probe, historical real-vig and Kalshi universes are reported separately.\n")
    md.append("- **Schedule rest features:** derived from `data/lake/sport=nhl/table=schedule/season=2027/part.parquet` (regular season `R`) for 2026-27, "
              "and seasons 2024/2025/2026 for `fs_parlay_legs`. Team rest = days since previous regular-season game; b2b = rest 1; "
              "three-in-four = >=3 games in the 4-day window ending on game date; four-in-six = >=4 games in the 6-day window; "
              "rest_diff = own rest - opponent rest; roadtrip = consecutive away games ending at this game. "
              "Game keys (`26OCT29BOSSTL`) were parsed to schedule games (100% match in real and Kalshi universes).\n")
    md.append("- **Validation:** real-leg subject-team schedule rest matches supplied `rest_days`, `b2b`, `opp_b2b` on **951/951 = 100%** (the 104 total legs have no team rest; "
              "they get game-level rest features). In historical fs, team mapping via `player_box` + game_id is 426/427 = 99.8%; schedule rest matches `f_rest` 94.4% and `f_b2b` 100%.\n")
    md.append("- **ET slate-date guardrail:** schedule joins use the parsed game key (game slate date), not raw UTC slicing; one holdout leg carrying game key `26DEC28LAVAN` starts 2026-12-29T05:30Z (after ET midnight) and is correctly matched to its 2026-12-28 game. "
              "No `nba_box/*.json` slicing is used.\n")
    md.append("- **Stats:** mean(hit − price) with game-cluster robust t SE (`game_key`); folds are date tertiles on discovery (F1/F2/F3); "
              "fold-stable = >=2 valid folds (n>=10; 8 for the 12-date role probe) all same sign with min |fold edge| >= 0.5c. "
              "`p_binom` is the two-sided exact binomial test against mean price; `p_cons = max(p_game, p_binom)`. BH q=0.10 and Bonferroni 0.05/m are applied per family on `p_cons`. "
              "Cluster-only BH counts are reported separately to show the small all-hit zero-variance effect.\n")
    md.append("- **Holdout discipline:** selection, tuning and rule freezing used discovery outputs only (`frozen_rules.json` written before `holdout_eval.py`). "
              "Holdout was scored once. Verdict rule: INCONCLUSIVE if holdout n<10 or games<3; CONFIRMED requires discovery BH pass on `p_cons` + fold-stable + holdout same sign with |edge|>=0.5c; otherwise NOT CONFIRMED.\n")
    md.append("- **Guardrails:** no synthetic-ask/zero-vig rows: `fs_parlay_legs` was gated to `price_source=book_contract` and `fair < ask` (427/427 real-vig); Kalshi uses real asks; no taker/maker ROI or EDGE=True claim is made and no maker-fill simulation is triggered. "
              "No DB files were opened; local compute only (all scripts <512 MB RAM, no heavy training/join offload needed).\n")

    md.append("## Candidate filters (39 frozen candidates, scored once on holdout)\n")
    md.append("| Sport | Family | Rule | Discovery n / hit / price / edge | Fold stability | Holdout n / hit / price / edge | Verdict |")
    md.append("|---|---|---|---|---|---|---|")
    for x in cands:
        ddx, h = x["discovery"], x["holdout"]
        dd = f"{ddx['n']} / {pct(ddx['hit'])} / {pct(ddx['price'])} / {cents(ddx['edge'])} (p_cons={ddx.get('p_cons', float('nan')):.4f})"
        hh = "0 / — / — / — (g=0)" if h["n"] == 0 else f"{h['n']} / {pct(h['hit'])} / {pct(h['price'])} / {cents(h['edge'])} (g={h['games']})"
        md.append(f"| NHL | {x['family']} | {x['rule']} | {dd} | {folds(ddx)} | {hh} | {x['verdict']} |")

    md.append("\n## Reference rules (33 frozen references, scored once on holdout)\n")
    md.append("| Sport | Family | Rule | Discovery n / hit / price / edge | Fold stability | Holdout n / hit / price / edge | Verdict |")
    md.append("|---|---|---|---|---|---|---|")
    for x in refs:
        ddx, h = x["discovery"], x["holdout"]
        dd = f"{ddx['n']} / {pct(ddx['hit'])} / {pct(ddx['price'])} / {cents(ddx['edge'])}"
        hh = "0 / — / — / — (g=0)" if h["n"] == 0 else f"{h['n']} / {pct(h['hit'])} / {pct(h['price'])} / {cents(h['edge'])} (g={h['games']})"
        md.append(f"| NHL | {x['family']} | {x['rule']} | {dd} | {folds(ddx)} | {hh} | {x['verdict']} |")
    REPORT.write_text("\n".join(md) + "\n")
    print("wrote part 1:", len(md), "lines;", len(cands), "candidates;", len(refs), "refs")


if __name__ == "__main__":
    main()
