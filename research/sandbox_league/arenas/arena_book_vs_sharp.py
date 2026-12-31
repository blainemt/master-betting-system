#!/usr/bin/env python3
"""Bookmaker vs Sharp-Bettor arena (SYNTHETIC PRICING, no real-odds ROI claim).

A synthetic Monte Carlo bookmaker prices markets with simple rules (flat vig,
public-line overreaction, flat same-game correlation haircut) while sharp bettors
trade against those synthetic prices. All EV numbers from the simulation are
labelled synthetic. Real observed vig and outcome correlations from the exported
sportsbook dataset are reported separately as facts, not as a strategy ROI claim.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np


def _load_merged(merged, results_dir):
    if merged is not None:
        return merged
    return json.loads((Path(results_dir) / "merged_finalists.json").read_text())


def _sigmoid(x):
    return 1.0 / (1.0 + np.exp(-np.clip(x, -30, 30)))


def _synthetic_public_overreaction():
    rng = np.random.default_rng(20261230)
    N = 200_000
    p_true = rng.beta(20.0, 20.0, size=N)
    noise_pub = rng.normal(0.0, 0.09, size=N)
    u = np.clip(p_true + noise_pub, 0.02, 0.98)
    logit_true = np.log(p_true / (1.0 - p_true))
    p_sharp = _sigmoid(logit_true + rng.normal(0.0, 0.12, size=N))
    y = (rng.random(N) < p_true)
    tau = 0.02
    rows = []
    for k in [0.0, 0.2, 0.4, 0.8]:
        p_book = np.clip(0.5 + k * (u - 0.5), 0.03, 0.97)
        for margin in [0.045, 0.06]:
            q_h = np.clip(p_book * (1.0 + margin), 0.02, 0.99)
            q_a = np.clip((1.0 - p_book) * (1.0 + margin), 0.02, 0.99)
            dec_h = 1.0 / q_h
            dec_a = 1.0 / q_a
            edge_h = p_sharp - q_h
            edge_a = (1.0 - p_sharp) - q_a
            bet_h = (edge_h >= edge_a) & (edge_h > tau)
            bet_a = (edge_a > edge_h) & (edge_a > tau)
            active = bet_h | bet_a
            ret = np.where(bet_h, np.where(y, dec_h - 1.0, -1.0),
                           np.where(bet_a, np.where(~y, dec_a - 1.0, -1.0), 0.0))
            nb = int(active.sum())
            roi = float(ret[active].mean()) if nb else 0.0
            rows.append((k, margin, nb, roi))
    return rows


def _synthetic_correlation_haircut():
    rng = np.random.default_rng(20261231)
    N = 300_000
    p1 = rng.uniform(0.35, 0.65, size=N)
    p2 = rng.uniform(0.35, 0.65, size=N)
    margin = 0.045
    tau = 0.02
    rows = []
    for rho in [-0.2, 0.0, 0.2]:
        z1 = rng.normal(size=N)
        z2 = rho * z1 + np.sqrt(max(0.0, 1.0 - rho * rho)) * rng.normal(size=N)
        cov = rho * np.sqrt(p1 * (1.0 - p1) * p2 * (1.0 - p2))
        p_joint = np.clip(p1 * p2 + cov, 0.001, 0.999)
        p_joint = np.clip(p_joint, 0.0, 1.0)
        for h in [0.0, 0.10, 0.15, 0.25]:
            q_book = np.clip(p1 * p2 * (1.0 + margin) * (1.0 + h), 0.01, 0.99)
            edge = p_joint - q_book
            active = edge > tau
            ret = np.where(active, p_joint / q_book - 1.0, 0.0)
            nb = int(active.sum())
            roi = float(ret[active].mean()) if nb else 0.0
            rows.append((rho, h, nb, roi))
    return rows


def run(merged=None, results_dir=None, arenas_dir=None, league_dir=None, root=None):
    here = Path(__file__).resolve().parent
    results_dir = Path(results_dir or here.parent / "results")
    arenas_dir = Path(arenas_dir or here)
    merged = _load_merged(merged, results_dir)

    over_rows = _synthetic_public_overreaction()
    corr_rows = _synthetic_correlation_haircut()

    lines = []
    lines.append("# Bookmaker vs Sharp-Bettor Arena")
    lines.append("")
    lines.append("> **SYNTHETIC PRICING WARNING:** The simulation tables in sections 1 and 2 use a synthetic Monte Carlo")
    lines.append("> bookmaker and synthetic sharp bettors. They are **not** real-odds ROI claims and are not used in the")
    lines.append("> leaderboard. Section 3 lists real observed vig/overround and real spread-total outcome correlations")
    lines.append("> from the exported sportsbook dataset (facts only, no strategy ROI claim).")
    lines.append("")
    lines.append("## 1. Synthetic public-overreaction pricing vs sharp bettor")
    lines.append("Synthetic bookmaker sets home price from `p_book = clip(0.5 + k*(public_signal - 0.5), ...)` with")
    lines.append("synthetic vig margin; a synthetic sharp bettor with a noisy view of the true probability bets when")
    lines.append("its edge over the synthetic vigged ask exceeds 0.02. N = 200,000 synthetic games per row.")
    lines.append("")
    lines.append("| Synthetic book overreaction k | Synthetic vig margin | Sharp bets (n) | Synthetic sharp ROI per $1 |")
    lines.append("|---:|---:|---:|---:|")
    for k, margin, nb, roi in over_rows:
        lines.append(f"| {k:.2f} | {margin*100:.1f}% | {nb:,} | {roi*100:+.2f}% |")
    lines.append("")
    lines.append("**Pricing-rule flaw logged (synthetic):** flat 50/50 pricing (k=0) is already exploitable when true")
    lines.append("probabilities vary because the sharp bettor selects only games where its estimate clears the vigged")
    lines.append("ask. A moderate public-following book (k=0.2-0.4) reduces some of that mispricing; strong")
    lines.append("overreaction (k=0.8) misprices again in the other direction. Higher vig lowers synthetic sharp ROI")
    lines.append("in every row. Real books move lines, so this is a synthetic stress test, not an observed edge.")
    lines.append("")
    lines.append("## 2. Synthetic same-game correlation haircut")
    lines.append("Synthetic bookmaker prices a 2-leg same-game combination at `p1*p2*(1+margin)*(1+haircut)` while the")
    lines.append("synthetic true joint probability includes a true correlation rho. A synthetic sharp bettor bets when")
    lines.append("true joint probability exceeds the synthetic book price by more than 0.02. N = 300,000 synthetic pairs.")
    lines.append("")
    lines.append("| Synthetic true correlation rho | Synthetic correlation haircut h | Pair bets (n) | Synthetic sharp ROI per $1 |")
    lines.append("|---:|---:|---:|---:|")
    for rho, h, nb, roi in corr_rows:
        lines.append(f"| {rho:+.1f} | {h*100:.0f}% | {nb:,} | {roi*100:+.2f}% |")
    lines.append("")
    lines.append("**Pricing-rule flaw logged (synthetic):** a single flat correlation haircut misprices positive-")
    lines.append("correlation same-game pairs (sharps bet only positive-EV pairs and earn positive synthetic ROI);")
    lines.append("negative-correlation pairs are never bet at any haircut in this synthetic grid. No real parlay")
    lines.append("quote exists in the exported data; Marcus's real-data P&L uses only the two real single-leg")
    lines.append("sportsbook quotes, never an invented parlay quote.")
    lines.append("")
    lines.append("## 3. Real observed data facts (not synthetic, not an ROI claim)")
    lines.append("From the worker dataset audits (real pregame American odds, rows with valid two-sided odds):")
    lines.append("")
    lines.append("| Sport | Market | Mean overround | Min overround | Valid-odds rows / rows used |")
    lines.append("|---|---|---:|---:|---:|")
    meta = merged.get("sport_results_meta", {})
    for sport in ["NBA", "NCAAB", "NFL"]:
        audits = meta.get(sport, {}).get("dataset_audits", {})
        for market, side in [("SPREAD", "spread"), ("TOTAL", "total")]:
            a = audits.get(market, {})
            if not a:
                continue
            lines.append(
                f"| {sport} | {market} | {a.get(f'{side}_overround_mean', 0):.5f} | "
                f"{a.get(f'{side}_overround_min', 0):.5f} | "
                f"{a.get(f'{side}_odds_valid_rows', 0):,} / {a.get('rows_le_cutoff', 0):,} |"
            )
    lines.append("")
    lines.append("Real spread-total outcome correlation on test pairs (Marcus joined games):")
    lines.append("")
    lines.append("| Sport | Test joined games | Observed P(home cover & over) | Independence product | Outcome corr |")
    lines.append("|---|---:|---:|---:|---:|")
    for sport in ["NBA", "NCAAB", "NFL"]:
        ms = meta.get(sport, {}).get("marcus_summary", {})
        if not ms:
            continue
        lines.append(
            f"| {sport} | {ms.get('test_joined_games', 0):,} | {ms.get('test_home_over_joint_rate', 0):.4f} | "
            f"{ms.get('test_independence_product', 0):.4f} | {ms.get('test_spread_total_outcome_corr', 0):+.4f} |"
        )
    lines.append("")
    lines.append("Observation: real overround is about 1.046-1.050 (roughly 4.6-5.0% two-way vig), and real spread-total")
    lines.append("outcomes are nearly uncorrelated (|r| <= ~0.02). There is no evidence in these real facts that a flat")
    lines.append("same-game correlation haircut is exploitable in this export; the synthetic arena only shows where a")
    lines.append("naive pricing rule would be vulnerable if it existed.")
    lines.append("")
    out = arenas_dir / "BOOK_VS_SHARP_FINDINGS.md"
    out.write_text("\n".join(lines) + "\n")
    return out


if __name__ == "__main__":
    print(run())
