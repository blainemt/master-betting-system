"""Deterministic 32GB-ready walk-forward calibration harness for Lane 32.

Pure Python 3 stdlib only. Generates synthetic NHL/NCAAB player-prop rows
strictly before the 2026-12-28 holdout, builds CLA-520..534 transfer features,
runs expanding-window chronological walk-forward evaluation, paired bootstrap
CIs and Benjamini-Hochberg FDR control.
"""

from __future__ import annotations

import argparse
import collections
import csv
import json
import math
import os
import random
from datetime import timedelta

from transfer_features import (
    CORE_SPORTS,
    FEATURE_KEYS,
    HOLDOUT_START,
    PRE_HOLDOUT_START,
    SYNTHETIC_END,
    TRUE_BETA,
    FEATURE_SPECS,
    ComboRuleError,
    arena_scorer_bias,
    bench_depth_continuity_index,
    bench_minutes_stability_rolling,
    empty_net_features,
    foul_bonus_ft_uplift,
    opponent_block_rate_rolling,
    parse_iso_date,
    penalty_draw_rate_rolling,
    possession_length_features,
    pp1_change_delta,
    pp1_toi_share_rolling,
    pp_value_adjustment,
    referee_whistle_rate,
    shot_attempt_conservation,
    shot_conversion_feature,
    tempo_suppression_interaction,
    validate_dabble_16,
    validate_kalshi_combo,
    validate_row,
    validate_sport,
    validate_synthetic_range,
    zone_start_shares_from_counts,
)

# ---------------------------------------------------------------------------
# Constants and predeclared design
# ---------------------------------------------------------------------------

SEED = 320032
N_PER_SPORT = 3600
N_BLOCKS = 8
BOOTSTRAP_REPS = 200
BOOTSTRAP_SEED = 320534
FDR_Q = 0.10
TEMPERATURE_GRID = (0.5, 0.65, 0.8, 0.9, 1.0, 1.1, 1.25, 1.4, 1.6)
BASELINE_SHOT_CLOCK = (0.22, 0.30, 0.28, 0.20)
LEAGUE_AVG_PACE = 70.0
SHOT_CLOCK_LABELS = ("0_6", "7_12", "13_18", "19_24")

NHL_FEATURES = (
    "cla520_shot_conversion",
    "cla521_opp_block_rate",
    "cla522_arena_scorer_bias",
    "cla523_pp1_toi_share",
    "cla524_pp1_change_confirmed",
    "cla525_penalty_draw_rate",
    "cla526_pp_value_sog_uplift",
    "cla527_ref_whistle_rate",
    "cla528_oz_start_share",
    "cla529_empty_net_late_share",
)
NCAAB_FEATURES = (
    "cla530_foul_bonus_ft_uplift",
    "cla531_bench_rotation_index",
    "cla532_bench_stability",
    "cla533_tempo_expected_pace",
    "cla534_transition_frequency",
)

FEATURE_GROUPS = {
    "all15": NHL_FEATURES + NCAAB_FEATURES,
    "nhl10": NHL_FEATURES,
    "ncaab5": NCAAB_FEATURES,
    "shots_520_522": NHL_FEATURES[0:3],
    "pp_523_524": NHL_FEATURES[3:5],
    "discipline_525_527": NHL_FEATURES[5:8],
    "zone_en_528_529": NHL_FEATURES[8:10],
}

FULL_LAMBDA = 0.0005
SHRUNK_LAMBDA = 0.20
SINGLE_LAMBDA = 0.02


def build_variants():
    """Predeclared 30-variant grid (baseline + 29 transfer candidates)."""
    variants = [
        {
            "variant_id": "baseline_no_transfer",
            "family": "baseline",
            "features": [],
            "lam": None,
        }
    ]
    for group_name, features in FEATURE_GROUPS.items():
        for label, lam in (("full", FULL_LAMBDA), ("shrunk", SHRUNK_LAMBDA)):
            variants.append(
                {
                    "variant_id": f"{group_name}_{label}",
                    "family": "transfer_full" if label == "full" else "transfer_shrunk",
                    "features": list(features),
                    "lam": lam,
                }
            )
    for key in FEATURE_KEYS:
        variants.append(
            {
                "variant_id": f"single_{key}",
                "family": "single_transfer",
                "features": [key],
                "lam": SINGLE_LAMBDA,
            }
        )
    return variants


# ---------------------------------------------------------------------------
# Synthetic chronological dataset generator (synthetic data only)
# ---------------------------------------------------------------------------

ARENA_BIASES = tuple(0.85 * math.sin(k * 1.7) for k in range(20))


def _date_for_index(i, n):
    span = (SYNTHETIC_END - PRE_HOLDOUT_START).days
    if n <= 1:
        return PRE_HOLDOUT_START
    return PRE_HOLDOUT_START + timedelta(days=(i * span) // (n - 1))


def _round_counts_from_shares(shares, total=100):
    raw = [s * total for s in shares]
    counts = [int(math.floor(x)) for x in raw]
    remainder = total - sum(counts)
    order = sorted(range(len(raw)), key=lambda i: (-(raw[i] - counts[i]), i))
    for i in range(remainder):
        counts[order[i % len(order)]] += 1
    return counts


def _perturbed_shares(base_shares, rng, noise):
    vals = [max(0.01, b * (1.0 + rng.gauss(0.0, noise))) for b in base_shares]
    total = sum(vals)
    return [v / total for v in vals]


def _generate_nhl_raw(rng, n):
    rows = []
    base_rotation_weights = (0.20, 0.17, 0.15, 0.13, 0.11, 0.08, 0.07, 0.05, 0.04)
    for i in range(n):
        d = _date_for_index(i, n)
        team_idx = i % 32
        opp_idx = (team_idx + 1 + (i // 32) % 31) % 32
        player_idx = i % 150
        arena_idx = i % 20
        crew_idx = i % 25
        skill = 0.06 * math.sin(player_idx * 0.37)
        attempts = rng.randint(4, 12)
        conv_p = max(0.18, min(0.72, 0.44 + skill + rng.gauss(0.0, 0.04)))
        sog = max(0, min(attempts, int(round(attempts * conv_p))))
        remaining = attempts - sog
        blocked = max(0, min(remaining, int(round(remaining * rng.uniform(0.35, 0.65)))))
        missed = remaining - blocked
        total_pp_toi = round(rng.uniform(2.5, 8.0), 2)
        raw_share = max(0.10, min(0.95, 0.55 + skill + rng.gauss(0.0, 0.06)))
        pp1_toi = round(total_pp_toi * raw_share, 2)
        total_toi = round(rng.uniform(12.0, 21.5), 2)
        injured = False
        if rng.random() < 0.025:
            injured = True
            total_toi = round(rng.uniform(4.0, 7.0), 2)
            pp1_toi = round(min(pp1_toi, total_pp_toi * 0.4, total_toi), 2)
        else:
            pp1_toi = round(min(pp1_toi, total_pp_toi, total_toi), 2)
        projected_change = rng.choice([-0.25, -0.15, -0.08, 0.0, 0.0, 0.08, 0.15, 0.25])
        change_confirmed = rng.random() < 0.45
        penalties_drawn = rng.choice([0, 0, 0, 1, 1, 2, 3])
        bias = ARENA_BIASES[arena_idx]
        home_residual = round(0.5 * bias + rng.gauss(0.0, 0.80), 4)
        away_residual = round(-0.5 * bias + rng.gauss(0.0, 0.80), 4)
        oz_starts = rng.randint(4, 14)
        nz_starts = rng.randint(10, 24)
        dz_starts = rng.randint(4, 14)
        en_toi = round(rng.uniform(0.0, min(2.5, total_toi * 0.25)), 2)
        late_total_toi = round(rng.uniform(max(3.0, total_toi * 0.45), total_toi), 2)
        late_en_toi = round(rng.uniform(0.0, min(en_toi, late_total_toi)), 2)
        rows.append(
            {
                "row_id": f"NHL-{i:05d}",
                "sport": "NHL",
                "game_date": d.isoformat(),
                "game_id": f"NHLG-{i:05d}",
                "player_id": f"NHLP{player_idx:03d}",
                "team_id": f"NHLT{team_idx:02d}",
                "opponent_id": f"NHLT{opp_idx:02d}",
                "arena_id": f"ARENA{arena_idx:02d}",
                "side": "home" if i % 2 == 0 else "away",
                "ref_crew": f"CREW{crew_idx:02d}",
                "attempts": attempts,
                "sog": sog,
                "blocked": blocked,
                "missed": missed,
                "total_pp_toi": total_pp_toi,
                "pp1_toi": pp1_toi,
                "total_toi": total_toi,
                "injured": injured,
                "pp1_projected_change": projected_change,
                "pp1_change_confirmed": change_confirmed,
                "penalties_drawn": penalties_drawn,
                "toi_minutes": total_toi,
                "home_residual": home_residual,
                "away_residual": away_residual,
                "oz_starts": oz_starts,
                "nz_starts": nz_starts,
                "dz_starts": dz_starts,
                "en_toi": en_toi,
                "late_en_toi": late_en_toi,
                "late_total_toi": late_total_toi,
                "base_sog_rate": round(rng.uniform(1.0, 2.5), 3),
                "base_goal_rate": round(rng.uniform(0.05, 0.28), 3),
                "penalties_called": rng.randint(3, 8),
                "baseline_logit": rng.gauss(0.05, 0.55),
            }
        )
    return rows


def _generate_ncaab_raw(rng, n):
    rows = []
    base_weights = (0.20, 0.17, 0.15, 0.13, 0.11, 0.08, 0.07, 0.05, 0.04)
    for i in range(n):
        d = _date_for_index(i, n)
        team_idx = i % 60
        opp_idx = (team_idx + 1 + (i // 60) % 59) % 60
        player_idx = i % 180
        team_players = [f"NC{team_idx:02d}P{k}" for k in range(9)]
        bench_players = team_players[5:]
        prev_weights = [w * max(0.2, 1.0 + rng.gauss(0.0, 0.18)) for w in base_weights]
        curr_weights = [w * max(0.2, 1.0 + rng.gauss(0.0, 0.28)) for w in base_weights]
        if rng.random() < 0.25:
            starter = rng.randrange(0, 5)
            bench = rng.randrange(5, 9)
            curr_weights[starter] *= 0.4
            curr_weights[bench] *= 1.8
        prev_rotation = {p: round(w, 4) for p, w in zip(team_players, prev_weights)}
        curr_rotation = {p: round(w, 4) for p, w in zip(team_players, curr_weights)}
        team_pace_base = 66.0 + 8.0 * ((team_idx * 7) % 10) / 9.0
        opp_pace_base = 66.0 + 8.0 * ((opp_idx * 7) % 10) / 9.0
        team_pace = round(team_pace_base + rng.gauss(0.0, 1.2), 3)
        opp_pace = round(opp_pace_base + rng.gauss(0.0, 1.2), 3)
        style_shift = 0.06 * math.sin(team_idx * 1.3)
        raw_shares = [
            BASELINE_SHOT_CLOCK[0] + style_shift + rng.gauss(0.0, 0.02),
            BASELINE_SHOT_CLOCK[1] - 0.5 * style_shift + rng.gauss(0.0, 0.02),
            BASELINE_SHOT_CLOCK[2] - 0.3 * style_shift + rng.gauss(0.0, 0.02),
            BASELINE_SHOT_CLOCK[3] - 0.2 * style_shift + rng.gauss(0.0, 0.02),
        ]
        clipped = [max(0.03, x) for x in raw_shares]
        share_total = sum(clipped)
        raw_shares = [x / share_total for x in clipped]
        bucket_counts = _round_counts_from_shares(raw_shares, 100)
        margin = rng.gauss(0.0, 11.0)
        bench_base = 44.0 + 6.0 * math.sin(team_idx * 1.1)
        bench_noise = 6.0 if abs(margin) < 15.0 else 12.0
        bench_minutes = max(5.0, bench_base + (8.0 if abs(margin) >= 15.0 else 0.0) + rng.gauss(0.0, bench_noise))
        rows.append(
            {
                "row_id": f"NCAAB-{i:05d}",
                "sport": "NCAAB",
                "game_date": d.isoformat(),
                "game_id": f"NCAABG-{i:05d}",
                "player_id": f"NCAABP{player_idx:03d}",
                "team_id": f"NCAABT{team_idx:02d}",
                "opponent_id": f"NCAABT{opp_idx:02d}",
                "arena_id": f"ARENA-NC{i % 16:02d}",
                "team_fouls_drawn": round(rng.uniform(15.0, 25.0), 3),
                "opp_foul_rate": round(rng.uniform(15.0, 25.0), 3),
                "team_fta_rate": round(rng.uniform(16.0, 30.0), 3),
                "prev_rotation": prev_rotation,
                "curr_rotation": curr_rotation,
                "bench_players": bench_players,
                "bench_minutes": round(bench_minutes, 3),
                "score_margin": round(margin, 3),
                "team_pace": team_pace,
                "opp_pace": opp_pace,
                "pregame_bucket_counts": dict(zip(SHOT_CLOCK_LABELS, bucket_counts)),
                "baseline_logit": rng.gauss(0.0, 0.55),
            }
        )
    return rows


def _append_history(histories, row):
    if row["sport"] == "NHL":
        histories["nhl_player"][row["player_id"]].append(row)
        histories["nhl_team"][row["team_id"]].append(row)
        histories["nhl_arena"][row["arena_id"]].append(row)
        histories["nhl_crew"][row["ref_crew"]].append(row)
    else:
        histories["ncaab_team"][row["team_id"]].append(row)


def generate_synthetic_dataset(seed=SEED, n_per_sport=N_PER_SPORT):
    """Generate deterministic chronological synthetic NHL+NCAAB prop rows."""
    rng = random.Random(seed)
    raw_rows = _generate_nhl_raw(rng, n_per_sport) + _generate_ncaab_raw(rng, n_per_sport)
    raw_rows.sort(key=lambda r: (r["game_date"], r["sport"], r["row_id"]))
    histories = {
        "nhl_player": collections.defaultdict(list),
        "nhl_team": collections.defaultdict(list),
        "nhl_arena": collections.defaultdict(list),
        "nhl_crew": collections.defaultdict(list),
        "ncaab_team": collections.defaultdict(list),
    }
    rows = []
    for row in raw_rows:
        date_str = row["game_date"]
        d = validate_synthetic_range(date_str)
        validate_sport(row["sport"])
        features = {}
        if row["sport"] == "NHL":
            sh = shot_attempt_conservation(
                row["sog"], row["blocked"], row["missed"], attempts=row["attempts"]
            )
            assert sh["residual"] == 0.0
            conv = shot_conversion_feature(
                histories["nhl_player"][row["player_id"]],
                date_str,
                window=10,
                prior_rate=0.45,
                prior_strength=5.0,
            )
            opp_block = opponent_block_rate_rolling(
                histories["nhl_team"][row["opponent_id"]],
                date_str,
                window=20,
                prior_rate=0.30,
                prior_strength=20.0,
            )
            arena_bias = arena_scorer_bias(
                histories["nhl_arena"][row["arena_id"]],
                row["arena_id"],
                date_str,
                prior_strength=10.0,
            )
            pp1_roll = pp1_toi_share_rolling(
                histories["nhl_player"][row["player_id"]],
                date_str,
                window=10,
                prior_share=0.55,
                shock_drop=0.5,
            )
            change = pp1_change_delta(
                row["pp1_projected_change"], row["pp1_change_confirmed"], gate="confirmed"
            )
            pen = penalty_draw_rate_rolling(
                histories["nhl_player"][row["player_id"]],
                date_str,
                window=20,
                prior_rate=1.5,
                prior_strength=3.0,
                exposure_divisor=60.0,
            )
            pp_val = pp_value_adjustment(
                row["base_goal_rate"],
                row["base_sog_rate"],
                pp1_roll["share"],
                pen["rate"],
                reference_pp_share=0.55,
                reference_penalty_rate=1.5,
                goal_uplift_per_unit=0.12,
                sog_uplift_per_unit=0.10,
            )
            assign_day = (d - timedelta(days=1)).isoformat()
            ref = referee_whistle_rate(
                histories["nhl_crew"][row["ref_crew"]],
                row["ref_crew"],
                date_str,
                assignment_time=f"{assign_day}T12:00:00",
                game_time=f"{date_str}T19:00:00",
                prior_rate=5.0,
                prior_strength=10.0,
            )
            zone = zone_start_shares_from_counts(
                row["oz_starts"], row["nz_starts"], row["dz_starts"]
            )
            empty_net = empty_net_features(
                row["en_toi"], row["total_toi"], row["late_en_toi"], row["late_total_toi"]
            )
            features = {
                "cla520_shot_conversion": conv["conversion_rate"],
                "cla521_opp_block_rate": opp_block["shrunk_rate"],
                "cla522_arena_scorer_bias": arena_bias["bias"],
                "cla523_pp1_toi_share": pp1_roll["share"],
                "cla524_pp1_change_confirmed": change["delta"],
                "cla525_penalty_draw_rate": pen["rate"],
                "cla526_pp_value_sog_uplift": pp_val["sog_uplift"],
                "cla527_ref_whistle_rate": ref["whistle_rate"],
                "cla528_oz_start_share": zone["oz_share"],
                "cla529_empty_net_late_share": empty_net["late_en_share"],
            }
        else:
            foul = foul_bonus_ft_uplift(
                row["team_fta_rate"],
                row["team_fouls_drawn"],
                row["opp_foul_rate"],
                bonus_threshold=7,
                half_fraction=0.35,
                ft_uplift_per_bonus=0.35,
            )
            rot = bench_depth_continuity_index(
                row["prev_rotation"],
                row["curr_rotation"],
                bench_players=row["bench_players"],
                max_rotation_size=9,
            )
            stability = bench_minutes_stability_rolling(
                histories["ncaab_team"][row["team_id"]],
                date_str,
                team_id=row["team_id"],
                window=12,
                blowout_margin_threshold=15.0,
            )
            tempo = tempo_suppression_interaction(
                row["team_pace"],
                row["opp_pace"],
                LEAGUE_AVG_PACE,
                suppression_strength=0.15,
            )
            possession = possession_length_features(
                row["pregame_bucket_counts"], baseline_shares=BASELINE_SHOT_CLOCK
            )
            features = {
                "cla530_foul_bonus_ft_uplift": foul["ft_uplift"],
                "cla531_bench_rotation_index": rot["index"],
                "cla532_bench_stability": stability["stability"],
                "cla533_tempo_expected_pace": tempo["expected_pace"],
                "cla534_transition_frequency": possession["transition_frequency"],
            }
        row["features"] = features
        latent = float(row["baseline_logit"])
        for key, value in features.items():
            spec = FEATURE_SPECS[key]
            z = (value - spec["center"]) / spec["scale"]
            latent += TRUE_BETA[key] * z
        latent += rng.gauss(0.0, 0.30)
        p = sigmoid(latent)
        row["y"] = 1 if rng.random() < p else 0
        row["baseline_prob"] = sigmoid(row["baseline_logit"])
        _append_history(histories, row)
        rows.append(row)
    metadata = {
        "seed": seed,
        "n_rows": len(rows),
        "n_per_sport_requested": n_per_sport,
        "n_by_sport": dict(collections.Counter(r["sport"] for r in rows)),
        "min_date": min(r["game_date"] for r in rows),
        "max_date": max(r["game_date"] for r in rows),
        "holdout_rows": sum(1 for r in rows if parse_iso_date(r["game_date"]) >= HOLDOUT_START),
        "sports": sorted({r["sport"] for r in rows}),
        "n_features": len(FEATURE_KEYS),
        "synth_date_span": [PRE_HOLDOUT_START.isoformat(), SYNTHETIC_END.isoformat()],
        "holdout_window_rejected": [HOLDOUT_START.isoformat(), "2027-02-25"],
        "outcome_positive_rate": sum(r["y"] for r in rows) / len(rows),
        "true_beta_standardized": dict(TRUE_BETA),
        "feature_specs": {k: dict(v) for k, v in FEATURE_SPECS.items()},
    }
    return rows, metadata


# ---------------------------------------------------------------------------
# Walk-forward splits, logistic fit, calibration
# ---------------------------------------------------------------------------


def make_chronological_blocks(rows, n_blocks=N_BLOCKS):
    """Split rows into contiguous date blocks; never split a calendar date."""
    dates = sorted({parse_iso_date(r["game_date"]) for r in rows})
    if len(dates) < n_blocks:
        raise ValueError("not enough distinct dates for requested blocks")
    date_to_block = {}
    date_bounds = []
    for b in range(n_blocks):
        lo = (b * len(dates)) // n_blocks
        hi = ((b + 1) * len(dates)) // n_blocks
        chunk = dates[lo:hi]
        for d in chunk:
            date_to_block[d] = b
        date_bounds.append((chunk[0].isoformat(), chunk[-1].isoformat()))
    blocks = [[] for _ in range(n_blocks)]
    for row in rows:
        blocks[date_to_block[parse_iso_date(row["game_date"])]].append(row)
    return blocks, date_bounds


def sigmoid(z):
    if z >= 0:
        ez = math.exp(-min(z, 60.0))
        return 1.0 / (1.0 + ez)
    ez = math.exp(max(z, -60.0))
    return ez / (1.0 + ez)


def _clamp_prob(p):
    return max(1e-7, min(1.0 - 1e-7, p))


def _logloss(y, p):
    p = _clamp_prob(p)
    return -(y * math.log(p) + (1.0 - y) * math.log(1.0 - p))


def fit_logistic_newton(X, y, offset, lam, max_iter=12, tol=1e-7):
    """L2-penalized logistic regression with baseline-logit offset (Newton)."""
    n = len(y)
    d = len(X[0]) if n and X else 0
    theta = [0.0] * (d + 1)
    if n == 0:
        return theta
    for _ in range(max_iter):
        grad = [0.0] * (d + 1)
        hess = [[0.0] * (d + 1) for _ in range(d + 1)]
        for i in range(n):
            xi = X[i]
            z = offset[i] + theta[0]
            for j in range(d):
                z += theta[j + 1] * xi[j]
            p = sigmoid(z)
            err = p - y[i]
            wt = max(1e-9, p * (1.0 - p))
            grad[0] += err
            hess[0][0] += wt
            for j in range(d):
                xj = xi[j]
                grad[j + 1] += err * xj
                wxj = wt * xj
                hess[0][j + 1] += wxj
                hess[j + 1][0] += wxj
                row_j = hess[j + 1]
                for k in range(j + 1):
                    row_j[k + 1] += wxj * xi[k]
        inv_n = 1.0 / n
        for a in range(d + 1):
            grad[a] *= inv_n
            for b in range(a + 1):
                val = hess[a][b] * inv_n
                hess[a][b] = val
                hess[b][a] = val
        for j in range(d):
            grad[j + 1] += lam * theta[j + 1]
            hess[j + 1][j + 1] += lam
        delta = _solve_linear(hess, grad)
        max_step = 0.0
        for a in range(d + 1):
            theta[a] -= delta[a]
            max_step = max(max_step, abs(delta[a]))
        if max_step < tol:
            break
    return theta


def _solve_linear(A, b):
    """Gaussian elimination with partial pivoting for small dense systems."""
    n = len(b)
    M = [list(A[i]) + [b[i]] for i in range(n)]
    for col in range(n):
        pivot = max(range(col, n), key=lambda r: abs(M[r][col]))
        if abs(M[pivot][col]) < 1e-12:
            M[pivot][col] = 1e-12
        if pivot != col:
            M[col], M[pivot] = M[pivot], M[col]
        pv = M[col][col]
        for r in range(col + 1, n):
            factor = M[r][col] / pv
            if factor == 0.0:
                continue
            for c in range(col, n + 1):
                M[r][c] -= factor * M[col][c]
    x = [0.0] * n
    for r in range(n - 1, -1, -1):
        s = M[r][n]
        for c in range(r + 1, n):
            s -= M[r][c] * x[c]
        x[r] = s / M[r][r]
    return x


def _feature_stats(rows, feature_names):
    stats = {}
    for key in feature_names:
        vals = [float(r["features"][key]) for r in rows if key in r["features"]]
        if not vals:
            stats[key] = (0.0, 1.0)
            continue
        mean = sum(vals) / len(vals)
        var = sum((v - mean) ** 2 for v in vals) / len(vals)
        std = math.sqrt(var)
        stats[key] = (mean, std if std > 1e-12 else 1.0)
    return stats


def build_design_matrix(rows, feature_names, stats):
    matrix = []
    for row in rows:
        fmap = row["features"]
        vec = []
        for key in feature_names:
            if key in fmap:
                mean, std = stats[key]
                vec.append((float(fmap[key]) - mean) / std)
            else:
                vec.append(0.0)
        matrix.append(vec)
    return matrix


def choose_temperature(logits, y, grid=TEMPERATURE_GRID):
    best_alpha = 1.0
    best_ll = float("inf")
    for alpha in grid:
        ll = 0.0
        for z, yi in zip(logits, y):
            ll += _logloss(yi, sigmoid(alpha * z))
        ll /= max(1, len(y))
        if ll < best_ll:
            best_ll = ll
            best_alpha = alpha
    return best_alpha


def _predict_logits(theta, X, offset):
    out = []
    d = len(theta) - 1
    for i, xi in enumerate(X):
        z = offset[i] + theta[0]
        for j in range(d):
            z += theta[j + 1] * xi[j]
        out.append(z)
    return out


# ---------------------------------------------------------------------------
# Metrics, bootstrap, BH FDR
# ---------------------------------------------------------------------------


def _quantile_bin_indices(probs, n_bins=10):
    n = len(probs)
    order = sorted(range(n), key=lambda i: (probs[i], i))
    bins = [0] * n
    for rank, idx in enumerate(order):
        bins[idx] = min(n_bins - 1, (rank * n_bins) // max(1, n))
    return bins


def _tail_flags(probs, pct):
    n = len(probs)
    k = max(1, int(math.ceil(pct * n)))
    order = sorted(range(n), key=lambda i: (-probs[i], i))
    flags = [False] * n
    for i in order[:k]:
        flags[i] = True
    return flags


def _ece_from_bins(y, p, bin_idx, n_bins=10):
    n = len(y)
    bin_diff = [0.0] * n_bins
    for i in range(n):
        bin_diff[bin_idx[i]] += y[i] - p[i]
    return sum(abs(x) for x in bin_diff) / max(1, n)


def compute_metrics(y, p):
    n = len(y)
    if n == 0:
        raise ValueError("cannot compute metrics on empty set")
    brier = sum((pi - yi) ** 2 for yi, pi in zip(y, p)) / n
    logloss = sum(_logloss(yi, pi) for yi, pi in zip(y, p)) / n
    bin_idx = _quantile_bin_indices(p, 10)
    ece = _ece_from_bins(y, p, bin_idx, 10)
    out = {"brier": brier, "logloss": logloss, "ece": ece}
    for label, pct in (("tail90", 0.10), ("tail95", 0.05)):
        flags = _tail_flags(p, pct)
        ys = [y[i] for i in range(n) if flags[i]]
        ps = [p[i] for i in range(n) if flags[i]]
        hit = sum(ys) / len(ys)
        mean_pred = sum(ps) / len(ps)
        out[f"{label}_hit_rate"] = hit
        out[f"{label}_mean_pred"] = mean_pred
        out[f"{label}_error"] = abs(hit - mean_pred)
    return out


def paired_bootstrap(y, baseline_preds, variant_preds, reps=BOOTSTRAP_REPS, seed=BOOTSTRAP_SEED):
    """Paired row bootstrap for Brier/logloss improvements and calibration deltas."""
    n = len(y)
    variant_ids = list(variant_preds.keys())

    def _prep(p):
        se = [(pi - yi) ** 2 for yi, pi in zip(y, p)]
        ll = [_logloss(yi, pi) for yi, pi in zip(y, p)]
        signed = [yi - pi for yi, pi in zip(y, p)]
        return {
            "se": se,
            "ll": ll,
            "signed": signed,
            "bin": _quantile_bin_indices(p, 10),
            "tail90": _tail_flags(p, 0.10),
            "tail95": _tail_flags(p, 0.05),
        }

    base = _prep(baseline_preds)
    prepared = {}
    for vid in variant_ids:
        vp = _prep(variant_preds[vid])
        prepared[vid] = {
            "brier_impr": [base["se"][i] - vp["se"][i] for i in range(n)],
            "ll_impr": [base["ll"][i] - vp["ll"][i] for i in range(n)],
            "signed": vp["signed"],
            "bin": vp["bin"],
            "tail90": vp["tail90"],
            "tail95": vp["tail95"],
        }
    rng = random.Random(seed)
    deltas = {
        vid: {
            "brier_improvement": [],
            "logloss_improvement": [],
            "ece_change": [],
            "tail90_error_change": [],
            "tail95_error_change": [],
        }
        for vid in variant_ids
    }
    for _ in range(reps):
        idx = [rng.randrange(n) for _ in range(n)]
        b_bins = [0.0] * 10
        b_t90 = 0.0
        b_c90 = 0
        b_t95 = 0.0
        b_c95 = 0
        base_signed = base["signed"]
        base_bin = base["bin"]
        base_t90 = base["tail90"]
        base_t95 = base["tail95"]
        for i in idx:
            s = base_signed[i]
            b_bins[base_bin[i]] += s
            if base_t90[i]:
                b_t90 += s
                b_c90 += 1
            if base_t95[i]:
                b_t95 += s
                b_c95 += 1
        base_ece = sum(abs(x) for x in b_bins) / n
        base_t90_err = abs(b_t90) / b_c90 if b_c90 else 0.0
        base_t95_err = abs(b_t95) / b_c95 if b_c95 else 0.0
        for vid in variant_ids:
            pr = prepared[vid]
            bi = pr["brier_impr"]
            li = pr["ll_impr"]
            sg = pr["signed"]
            bn = pr["bin"]
            t90 = pr["tail90"]
            t95 = pr["tail95"]
            brier_sum = 0.0
            ll_sum = 0.0
            bins = [0.0] * 10
            t90_sum = 0.0
            c90 = 0
            t95_sum = 0.0
            c95 = 0
            for i in idx:
                brier_sum += bi[i]
                ll_sum += li[i]
                s = sg[i]
                bins[bn[i]] += s
                if t90[i]:
                    t90_sum += s
                    c90 += 1
                if t95[i]:
                    t95_sum += s
                    c95 += 1
            ece = sum(abs(x) for x in bins) / n
            t90_err = abs(t90_sum) / c90 if c90 else 0.0
            t95_err = abs(t95_sum) / c95 if c95 else 0.0
            d = deltas[vid]
            d["brier_improvement"].append(brier_sum / n)
            d["logloss_improvement"].append(ll_sum / n)
            d["ece_change"].append(ece - base_ece)
            d["tail90_error_change"].append(t90_err - base_t90_err)
            d["tail95_error_change"].append(t95_err - base_t95_err)
    return deltas


def _percentile(sorted_values, q):
    m = len(sorted_values)
    if m == 0:
        return float("nan")
    if m == 1:
        return sorted_values[0]
    pos = (m - 1) * q
    lo = int(math.floor(pos))
    hi = min(m - 1, lo + 1)
    frac = pos - lo
    return sorted_values[lo] * (1.0 - frac) + sorted_values[hi] * frac


def bootstrap_summary(deltas):
    out = {}
    for vid, metrics in deltas.items():
        item = {}
        for name, values in metrics.items():
            ordered = sorted(values)
            item[name] = {
                "ci95": [_percentile(ordered, 0.025), _percentile(ordered, 0.975)],
            }
            if name in ("brier_improvement", "logloss_improvement"):
                worse_or_zero = sum(1 for v in values if v <= 0.0)
                item[name]["p_one_sided"] = (1.0 + worse_or_zero) / (len(values) + 1.0)
        out[vid] = item
    return out


def benjamini_hochberg(p_values, q=FDR_Q):
    """BH step-up adjusted p-values (q-values) and reject flags."""
    m = len(p_values)
    if m == 0:
        return {"q": q, "m": 0, "adjusted_p": [], "reject": [], "n_survivors": 0}
    for p in p_values:
        if p < 0 or p > 1 or not math.isfinite(p):
            raise ValueError("p-values must be finite in [0, 1]")
    order = sorted(range(m), key=lambda i: (p_values[i], i))
    adjusted = [1.0] * m
    running = 1.0
    for rank in range(m, 0, -1):
        idx = order[rank - 1]
        val = p_values[idx] * m / rank
        running = min(running, val)
        adjusted[idx] = min(1.0, running)
    reject = [a <= q for a in adjusted]
    return {
        "q": q,
        "m": m,
        "adjusted_p": adjusted,
        "reject": reject,
        "n_survivors": sum(reject),
    }


# ---------------------------------------------------------------------------
# Full benchmark
# ---------------------------------------------------------------------------


def _fold_info(blocks, date_bounds):
    folds = []
    for test_block in range(2, len(blocks)):
        val_block = test_block - 1
        train_rows = [r for b in range(0, val_block) for r in blocks[b]]
        val_rows = blocks[val_block]
        test_rows = blocks[test_block]
        train_max = max(r["game_date"] for r in train_rows)
        val_min = min(r["game_date"] for r in val_rows)
        val_max = max(r["game_date"] for r in val_rows)
        test_min = min(r["game_date"] for r in test_rows)
        test_max = max(r["game_date"] for r in test_rows)
        strictly_ordered = train_max < val_min and val_max < test_min
        if not strictly_ordered:
            raise RuntimeError("chronological ordering violated")
        if test_max >= HOLDOUT_START.isoformat():
            raise RuntimeError("holdout leakage in test fold")
        folds.append(
            {
                "fold": test_block - 1,
                "train_blocks": [0, val_block - 1],
                "val_block": val_block,
                "test_block": test_block,
                "train_rows": train_rows,
                "val_rows": val_rows,
                "test_rows": test_rows,
                "info": {
                    "fold": test_block - 1,
                    "train_n": len(train_rows),
                    "val_n": len(val_rows),
                    "test_n": len(test_rows),
                    "train_start": min(r["game_date"] for r in train_rows),
                    "train_end": train_max,
                    "val_start": val_min,
                    "val_end": val_max,
                    "test_start": test_min,
                    "test_end": test_max,
                    "strictly_ordered": strictly_ordered,
                },
            }
        )
    return folds


def run_benchmark(seed=SEED, n_per_sport=N_PER_SPORT, n_blocks=N_BLOCKS, bootstrap_reps=BOOTSTRAP_REPS):
    rows, metadata = generate_synthetic_dataset(seed=seed, n_per_sport=n_per_sport)
    blocks, date_bounds = make_chronological_blocks(rows, n_blocks=n_blocks)
    folds = _fold_info(blocks, date_bounds)
    variants = build_variants()
    variant_ids = [v["variant_id"] for v in variants if v["family"] != "baseline"]
    variant_by_id = {v["variant_id"]: v for v in variants}

    pooled_test_rows = []
    baseline_preds = []
    variant_preds = {vid: [] for vid in variant_ids}
    fold_details = []

    for fold in folds:
        train_rows = fold["train_rows"]
        val_rows = fold["val_rows"]
        test_rows = fold["test_rows"]
        y_val = [r["y"] for r in val_rows]
        y_test = [r["y"] for r in test_rows]
        offset_val_base = [float(r["baseline_logit"]) for r in val_rows]
        offset_test_base = [float(r["baseline_logit"]) for r in test_rows]
        base_alpha = choose_temperature(offset_val_base, y_val)
        fold_base_test = [sigmoid(base_alpha * z) for z in offset_test_base]
        baseline_preds.extend(fold_base_test)
        pooled_test_rows.extend(test_rows)

        offset_train = [float(r["baseline_logit"]) for r in train_rows]
        y_train = [r["y"] for r in train_rows]

        # Fit each predeclared variant family/group with train-only standardization.
        unique_groups = {}
        for vid in variant_ids:
            v = variant_by_id[vid]
            key = tuple(v["features"])
            unique_groups.setdefault(key, []).append(vid)
        for feature_tuple, vids in unique_groups.items():
            feature_names = list(feature_tuple)
            stats = _feature_stats(train_rows, feature_names)
            X_train = build_design_matrix(train_rows, feature_names, stats)
            X_val = build_design_matrix(val_rows, feature_names, stats)
            X_test = build_design_matrix(test_rows, feature_names, stats)
            for vid in vids:
                lam = float(variant_by_id[vid]["lam"])
                theta = fit_logistic_newton(X_train, y_train, offset_train, lam)
                val_logits = _predict_logits(theta, X_val, offset_val_base)
                alpha = choose_temperature(val_logits, y_val)
                test_logits = _predict_logits(theta, X_test, offset_test_base)
                preds = [sigmoid(alpha * z) for z in test_logits]
                variant_preds[vid].extend(preds)
        fold_details.append(fold["info"])

    y_pool = [r["y"] for r in pooled_test_rows]
    base_metrics = compute_metrics(y_pool, baseline_preds)
    deltas = paired_bootstrap(
        y_pool, baseline_preds, variant_preds, reps=bootstrap_reps, seed=BOOTSTRAP_SEED
    )
    boot = bootstrap_summary(deltas)

    variant_table = []
    for vid in variant_ids:
        v = variant_by_id[vid]
        metrics = compute_metrics(y_pool, variant_preds[vid])
        delta = {
            "brier_improvement": base_metrics["brier"] - metrics["brier"],
            "logloss_improvement": base_metrics["logloss"] - metrics["logloss"],
            "ece_change": metrics["ece"] - base_metrics["ece"],
            "tail90_error_change": metrics["tail90_error"] - base_metrics["tail90_error"],
            "tail95_error_change": metrics["tail95_error"] - base_metrics["tail95_error"],
        }
        b = boot[vid]
        variant_table.append(
            {
                "variant_id": vid,
                "family": v["family"],
                "features": list(v["features"]),
                "n_features": len(v["features"]),
                "lambda": v["lam"],
                "metrics": metrics,
                "delta_vs_baseline": delta,
                "bootstrap": {
                    "brier_improvement_ci95": b["brier_improvement"]["ci95"],
                    "brier_improvement_p_one_sided": b["brier_improvement"]["p_one_sided"],
                    "logloss_improvement_ci95": b["logloss_improvement"]["ci95"],
                    "logloss_improvement_p_one_sided": b["logloss_improvement"]["p_one_sided"],
                    "ece_change_ci95": b["ece_change"]["ci95"],
                    "tail90_error_change_ci95": b["tail90_error_change"]["ci95"],
                    "tail95_error_change_ci95": b["tail95_error_change"]["ci95"],
                },
            }
        )

    brier_p = [row["bootstrap"]["brier_improvement_p_one_sided"] for row in variant_table]
    logloss_p = [row["bootstrap"]["logloss_improvement_p_one_sided"] for row in variant_table]
    bh_brier = benjamini_hochberg(brier_p, q=FDR_Q)
    bh_logloss = benjamini_hochberg(logloss_p, q=FDR_Q)
    for idx, row in enumerate(variant_table):
        row["bh"] = {
            "brier_q_value": bh_brier["adjusted_p"][idx],
            "brier_survivor": bh_brier["reject"][idx],
            "logloss_q_value": bh_logloss["adjusted_p"][idx],
            "logloss_survivor": bh_logloss["reject"][idx],
        }

    brier_survivors = [
        variant_table[i]["variant_id"] for i in range(len(variant_table)) if bh_brier["reject"][i]
    ]
    logloss_survivors = [
        variant_table[i]["variant_id"] for i in range(len(variant_table)) if bh_logloss["reject"][i]
    ]

    # Explicit combo guard smoke checks (synthetic examples, no real bets).
    combo_example_legs = [
        {"market_type": "player_prop", "side": "YES", "ticker": "KX-NHL-SOG-P1*PROT"},
        {"market_type": "team", "side": "NO", "ticker": "KX-NHL-TEAM-1"},
    ]
    kalshi_check = validate_kalshi_combo(
        combo_example_legs, protected_picks_enabled=True, stake={"amount": 25.0, "currency": "USD"}
    )
    dabble_legs = [
        {"event_id": f"SYNTH-EVENT-{i}", "independence_flag": True} for i in range(16)
    ]
    dabble_check = validate_dabble_16(dabble_legs)
    combo_guards = {
        "kalshi_protected_picks_required": True,
        "kalshi_yes_player_prop_star_prot_required": True,
        "kalshi_dollar_only_stakes": True,
        "kalshi_example_valid": kalshi_check["valid"],
        "kalshi_example_stake": kalshi_check["stake"],
        "dabble_16_leg_independence_flags_required": True,
        "dabble_example_valid": dabble_check["valid"],
        "dabble_example_all_independent": dabble_check["all_independent"],
    }

    summary = {
        "lane": "lane32",
        "generated_by": "walkforward_harness.py",
        "config": {
            "seed": seed,
            "n_per_sport": n_per_sport,
            "n_blocks": n_blocks,
            "bootstrap_reps": bootstrap_reps,
            "bootstrap_seed": BOOTSTRAP_SEED,
            "fdr_q": FDR_Q,
            "full_lambda": FULL_LAMBDA,
            "shrunk_lambda": SHRUNK_LAMBDA,
            "single_lambda": SINGLE_LAMBDA,
            "temperature_grid": list(TEMPERATURE_GRID),
            "core_sports_allowed": list(CORE_SPORTS),
            "train_val_test_protocol": "expanding train blocks < val block < test block; date blocks never split",
        },
        "dataset": metadata,
        "walkforward": {
            "n_folds": len(fold_details),
            "pooled_test_rows": len(y_pool),
            "folds": fold_details,
            "strict_order_checks_passed": all(f["strictly_ordered"] for f in fold_details),
            "holdout_rows_used": 0,
        },
        "baseline_metrics": base_metrics,
        "n_variants_including_baseline": len(variants),
        "n_bh_tests": len(variant_table),
        "variant_table": variant_table,
        "bh": {
            "primary_metric": "brier_improvement_one_sided_p",
            "q": FDR_Q,
            "m": len(variant_table),
            "brier_survivors": brier_survivors,
            "n_brier_survivors": len(brier_survivors),
            "secondary_metric": "logloss_improvement_one_sided_p",
            "logloss_survivors": logloss_survivors,
            "n_logloss_survivors": len(logloss_survivors),
        },
        "combo_guards": combo_guards,
        "notes": [
            "Synthetic data only; no database, network, secrets, push or PR.",
            "All rows are strictly before 2026-12-28; holdout 2026-12-28..2027-02-25 rejected.",
            "Baseline and transfer models both use validation-fold temperature calibration only.",
            "Bootstrap is paired over pooled OOF test rows; p-values are one-sided for improvement.",
            "BH FDR is applied across all predeclared non-baseline variants at q=0.10.",
        ],
    }
    return summary


def _round_floats(obj, digits=6):
    if isinstance(obj, float):
        return round(obj, digits)
    if isinstance(obj, dict):
        return {k: _round_floats(v, digits) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_round_floats(v, digits) for v in obj]
    if isinstance(obj, tuple):
        return [_round_floats(v, digits) for v in obj]
    return obj


def write_outputs(summary, output_dir):
    os.makedirs(output_dir, exist_ok=True)
    rounded = _round_floats(summary, 6)
    json_path = os.path.join(output_dir, "results_summary.json")
    with open(json_path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(rounded, fh, indent=2, sort_keys=True)
        fh.write("\n")
    csv_path = os.path.join(output_dir, "results_variants.csv")
    rows = summary["variant_table"]
    fields = [
        "variant_id",
        "family",
        "n_features",
        "lambda",
        "brier",
        "logloss",
        "ece",
        "tail90_hit_rate",
        "tail90_mean_pred",
        "tail90_error",
        "tail95_hit_rate",
        "tail95_mean_pred",
        "tail95_error",
        "brier_improvement",
        "brier_ci_lo",
        "brier_ci_hi",
        "brier_p",
        "brier_bh_q",
        "brier_bh_survivor",
        "logloss_improvement",
        "logloss_ci_lo",
        "logloss_ci_hi",
        "logloss_p",
        "logloss_bh_q",
        "logloss_bh_survivor",
        "ece_change",
        "ece_change_ci_lo",
        "ece_change_ci_hi",
        "tail90_error_change",
        "tail90_change_ci_lo",
        "tail90_change_ci_hi",
        "tail95_error_change",
        "tail95_change_ci_lo",
        "tail95_change_ci_hi",
    ]
    with open(csv_path, "w", encoding="utf-8", newline="\n") as fh:
        writer = csv.writer(fh, lineterminator="\n")
        writer.writerow(fields)
        for row in rows:
            m = row["metrics"]
            d = row["delta_vs_baseline"]
            b = row["bootstrap"]
            bh = row["bh"]
            writer.writerow(
                [
                    row["variant_id"],
                    row["family"],
                    row["n_features"],
                    row["lambda"],
                    round(m["brier"], 6),
                    round(m["logloss"], 6),
                    round(m["ece"], 6),
                    round(m["tail90_hit_rate"], 6),
                    round(m["tail90_mean_pred"], 6),
                    round(m["tail90_error"], 6),
                    round(m["tail95_hit_rate"], 6),
                    round(m["tail95_mean_pred"], 6),
                    round(m["tail95_error"], 6),
                    round(d["brier_improvement"], 6),
                    round(b["brier_improvement_ci95"][0], 6),
                    round(b["brier_improvement_ci95"][1], 6),
                    round(b["brier_improvement_p_one_sided"], 6),
                    round(bh["brier_q_value"], 6),
                    int(bh["brier_survivor"]),
                    round(d["logloss_improvement"], 6),
                    round(b["logloss_improvement_ci95"][0], 6),
                    round(b["logloss_improvement_ci95"][1], 6),
                    round(b["logloss_improvement_p_one_sided"], 6),
                    round(bh["logloss_q_value"], 6),
                    int(bh["logloss_survivor"]),
                    round(d["ece_change"], 6),
                    round(b["ece_change_ci95"][0], 6),
                    round(b["ece_change_ci95"][1], 6),
                    round(d["tail90_error_change"], 6),
                    round(b["tail90_error_change_ci95"][0], 6),
                    round(b["tail90_error_change_ci95"][1], 6),
                    round(d["tail95_error_change"], 6),
                    round(b["tail95_error_change_ci95"][0], 6),
                    round(b["tail95_error_change_ci95"][1], 6),
                ]
            )
    return json_path, csv_path


def main(argv=None):
    parser = argparse.ArgumentParser(description="Lane 32 walk-forward transfer harness")
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--n-per-sport", type=int, default=N_PER_SPORT)
    parser.add_argument("--blocks", type=int, default=N_BLOCKS)
    parser.add_argument("--bootstrap", type=int, default=BOOTSTRAP_REPS)
    parser.add_argument(
        "--output-dir", default=os.path.dirname(os.path.abspath(__file__))
    )
    args = parser.parse_args(argv)
    summary = run_benchmark(
        seed=args.seed,
        n_per_sport=args.n_per_sport,
        n_blocks=args.blocks,
        bootstrap_reps=args.bootstrap,
    )
    json_path, csv_path = write_outputs(summary, args.output_dir)
    base = summary["baseline_metrics"]
    print(
        f"rows={summary['dataset']['n_rows']} folds={summary['walkforward']['n_folds']} "
        f"baseline_brier={base['brier']:.6f} baseline_logloss={base['logloss']:.6f}"
    )
    print(
        f"bh_brier_survivors={summary['bh']['n_brier_survivors']} "
        f"bh_logloss_survivors={summary['bh']['n_logloss_survivors']}"
    )
    print(f"wrote {json_path}")
    print(f"wrote {csv_path}")


if __name__ == "__main__":
    main()
