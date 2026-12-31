#!/usr/bin/env python3
"""CLA-829 failure-mode postmortem and counterfactuals for CLA-803.

Research/spec/prototype only. Standard library only. No database/network/bets.
"""
from __future__ import annotations

import csv
import gzip
import hashlib
import math
import random
from collections import Counter, defaultdict
from pathlib import Path
from statistics import NormalDist, mean

ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = Path(__file__).resolve().parent
DATA_NAME = "kalshi_legs_85_95_pregame_2025-11-03_2026-12-26.csv.gz"
EXPECTED_SHA = "1c2ae1c77fc68815651d1cb57133ef42b8ee41e9ae0ece7c909fb7845d5dca28"
LEDGER_PATH = OUT_DIR / "variant_ledger.csv"

CORE_SPORTS = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")
SPORT_PREFIXES = {
    "NBA": ("KXNBA",), "NFL": ("KXNFL",), "NHL": ("KXNHL",),
    "NCAAB": ("KXNCAAMB",), "NCAAF": ("KXNCAAF",), "MLB": ("KXMLB",),
}
MAX_DATE = "2026-12-26"
TRAIN_END = "2026-09-30"
TEST_END = "2026-11-30"
FEE_RATE = 0.07
MID_FLOOR = 0.90
WIDTH_GUARD_C = 5.0
FRESH_PROP_MIN = 30.0
FRESH_GAME_MIN = 120.0
PROT_FLOOR_MID = 0.955
DABBLE_LEGS = 16
PAPER_STAKE = 1.0
AUTO_CASH_OUT = False
EXPOSURE_CAPS = {
    "per_ticket_dollars": 1.00,
    "per_player_dollars": 1.00,
    "per_game_dollars": 2.00,
    "per_sport_dollars": 10.00,
    "per_slate_dollars": 20.00,
    "total_open_dollars": 50.00,
}
LAMBDA_TABLE = {
    "NBA": {"lam": 0.0, "rho_ot": 0.0},
    "NHL": {"lam": 0.55, "rho_ot": -0.21},
    "NFL": {"lam": 0.43, "rho_ot": -0.28},
    "NCAAB": {"lam": 0.0, "rho_ot": 0.0},
    "NCAAF": {"lam": 0.0, "rho_ot": 0.0},
    "MLB": {"lam": 0.0, "rho_ot": 0.0},
}
LAMBDA_PROVENANCE = {
    "NBA": "walk-forward failed both panels; retired to 0",
    "NHL": "tracker all games G=109, points-NO dominated; shrink .6->.55",
    "NFL": "placed G=12, provisional; no public confirmation",
    "NCAAB": "not measured; research only",
    "NCAAF": "not measured; no player props",
    "MLB": "off-season; not measured",
}
QUAD_N = 25
_NORMAL = NormalDist()
_Z_GRID = [_NORMAL.inv_cdf((i + 0.5) / QUAD_N) for i in range(QUAD_N)]
_Z_WEIGHT = 1.0 / QUAD_N

LEDGER_FIELDS = [
    "variant_id", "variant_label", "kind", "sport", "split",
    "n", "n_games", "n_dates", "hit_rate", "mean_p", "calib_gap",
    "brier", "ece", "mean_ask", "net_profit",
    "se_gap_game", "se_gap_date", "se_gap_max", "t_gap",
    "se_profit_game", "se_profit_date", "se_profit_max", "t_profit",
    "p_factor_mean", "factor_ratio_mean", "swap_legs", "wipe_before",
    "wipe_after", "ewins_delta_pct", "selected_on_train", "verdict", "notes",
]


def locate_dataset() -> Path:
    candidates = [ROOT / "inbox" / DATA_NAME, ROOT / "data" / "kalshi_legs" / DATA_NAME]
    candidates.extend(sorted(ROOT.glob(f"outputs/*/data/{DATA_NAME}")))
    candidates.extend(sorted(ROOT.glob(f".daex/worktrees/*/inbox/{DATA_NAME}")))
    candidates.extend(sorted(ROOT.glob(f".daex/worktrees/*/data/kalshi_legs/{DATA_NAME}")))
    for p in candidates:
        if p.is_file() and hashlib.sha256(p.read_bytes()).hexdigest() == EXPECTED_SHA:
            return p
    raise FileNotFoundError(f"{DATA_NAME} with SHA {EXPECTED_SHA} not found")


def split_for_date(day: str) -> str:
    if day <= TRAIN_END:
        return "train"
    if day <= TEST_END:
        return "test"
    return "holdout"


def ticker_matches_sport(sport: str, ticker: str) -> bool:
    return any(ticker.startswith(p) for p in SPORT_PREFIXES.get(sport, ()))


def fee_dollars(price: float) -> float:
    if not (0.0 < price < 1.0):
        raise ValueError("price must be in (0,1)")
    return FEE_RATE * price * (1.0 - price)


def leg_profit(y: float, ask: float) -> float:
    if y not in (0.0, 1.0):
        raise ValueError("outcome must be 0/1")
    return y - ask - fee_dollars(ask)


def is_fresh(row: dict) -> bool:
    limit = FRESH_PROP_MIN if row["leg_type"].startswith("player_") else FRESH_GAME_MIN
    return row["age"] <= limit


def load_rows(path: Path):
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest != EXPECTED_SHA:
        raise ValueError("SHA mismatch")
    with gzip.open(path, "rt", encoding="utf-8", newline="") as handle:
        raw = list(csv.DictReader(handle))
    rows = []
    for rid, r in enumerate(raw):
        x = dict(r)
        for k in ("bid", "ask", "outcome_hit", "quote_minutes_before_start"):
            x[k] = float(r[k])
        x["age"] = x["quote_minutes_before_start"]
        x["mid"] = (x["bid"] + x["ask"]) / 2.0
        x["width_c"] = round(100.0 * (x["ask"] - x["bid"]), 6)
        x["fee"] = fee_dollars(x["ask"]) if 0 < x["ask"] < 1 else float("nan")
        x["profit"] = leg_profit(x["outcome_hit"], x["ask"]) if 0 < x["ask"] < 1 else float("nan")
        x["split"] = split_for_date(x["date"])
        x["rid"] = rid
        x["series"] = x["kalshi_ticker"].split("-")[0]
        x["ticker_ok"] = ticker_matches_sport(x["sport"], x["kalshi_ticker"])
        x["two_sided"] = 0.0 < x["bid"] < x["ask"] < 1.0
        x["prot_ok"] = not (x["leg_type"] == "player_yes" and not x["kalshi_ticker"].endswith("*PROT"))
        x["base_eligible"] = (
            x["sport"] in CORE_SPORTS and x["date"] <= MAX_DATE and x["ticker_ok"]
            and x["two_sided"] and x["prot_ok"] and 0.85 <= x["ask"] <= 0.95
            and x["outcome_hit"] in (0.0, 1.0) and x["age"] > 0
        )
        x["research_eligible"] = (
            x["sport"] in CORE_SPORTS and x["date"] <= MAX_DATE and x["ticker_ok"]
            and x["two_sided"] and 0.85 <= x["ask"] <= 0.95
            and x["outcome_hit"] in (0.0, 1.0) and x["age"] > 0
        )
        x["is_floor"] = (
            x["leg_type"] == "player_yes" and x["kalshi_ticker"].endswith("*PROT")
            and x["mid"] >= PROT_FLOOR_MID
        )
        x["gate_ref"] = bool(x["base_eligible"] and x["mid"] >= MID_FLOOR and x["width_c"] <= WIDTH_GUARD_C)
        rows.append(x)
    conflicts = defaultdict(set)
    for r in rows:
        conflicts[(r["date"], r["kalshi_ticker"])].add(r["side"])
    ck = {k for k, v in conflicts.items() if len(v) > 1}
    audit = {
        "path": str(path), "sha256": digest, "raw_rows": len(raw),
        "sports": Counter(r["sport"] for r in rows),
        "min_date": min(r["date"] for r in rows), "max_date": max(r["date"] for r in rows),
        "out_of_core": sum(r["sport"] not in CORE_SPORTS for r in rows),
        "after_cutoff": sum(r["date"] > MAX_DATE for r in rows),
        "ticker_mismatch": sum(not r["ticker_ok"] for r in rows),
        "yes_props": sum(r["leg_type"] == "player_yes" for r in rows),
        "yes_missing_prot": sum(r["leg_type"] == "player_yes" and not r["kalshi_ticker"].endswith("*PROT") for r in rows),
        "prot_tickers": sum(r["kalshi_ticker"].endswith("*PROT") for r in rows),
        "one_sided": sum(not r["two_sided"] for r in rows),
        "ask_outside": sum(not (0.85 <= r["ask"] <= 0.95) for r in rows),
        "nonpositive_age": sum(r["age"] <= 0 for r in rows),
        "conflicts": len(ck), "conflict_rows": sum((r["date"], r["kalshi_ticker"]) in ck for r in rows),
        "base": sum(r["base_eligible"] for r in rows),
        "gate_ref": sum(r["gate_ref"] for r in rows),
        "yes_by_sport": Counter(r["sport"] for r in rows if r["leg_type"] == "player_yes"),
        "yes_by_split": Counter(r["split"] for r in rows if r["leg_type"] == "player_yes"),
    }
    return rows, audit


# ---------------- factor model / quadrature ----------------
def phi(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def _leg_dir(leg: dict) -> int:
    return 1 if (leg["side"] == "yes" or leg["leg_type"] == "player_yes") else -1


def _ticket_factor_stats(legs: list[dict], sport: str) -> tuple[float, float]:
    """Return (p_all_hit, variance_of_miss_count) under the team factor model."""
    table = LAMBDA_TABLE[sport]
    lam, rho = table["lam"], table["rho_ot"]
    player_games = defaultdict(list)
    independent_p = 1.0
    independent_var = 0.0
    for leg in legs:
        if leg["player"] and leg["leg_type"].startswith("player_"):
            player_games[leg["game"]].append(leg)
        else:
            independent_p *= leg["mid"]
            independent_var += leg["mid"] * (1.0 - leg["mid"])
    p_all = independent_p
    var_miss = independent_var
    for game, glegs in player_games.items():
        if lam == 0.0 or len(glegs) == 0:
            for leg in glegs:
                p_all *= leg["mid"]
                var_miss += leg["mid"] * (1.0 - leg["mid"])
            continue
        teams = sorted({x["team"] for x in glegs if x["team"]})
        if len(teams) <= 1:
            team_map = {teams[0] if teams else "": 0}
            use_rho = False
        else:
            team_map = {teams[0]: 0, teams[1]: 1}
            use_rho = True
        prod_sum = 0.0
        ev_sum = 0.0
        ev2_sum = 0.0
        evar_sum = 0.0
        sqrt_lam = math.sqrt(max(0.0, 1.0 - lam * lam))
        cvals = []
        for leg in glegs:
            p = min(0.999999, max(0.000001, leg["mid"]))
            cvals.append((_NORMAL.inv_cdf(1.0 - p), _leg_dir(leg), team_map.get(leg["team"], 0)))
        rho_factor = math.sqrt(max(0.0, 1.0 - rho * rho)) if use_rho else 0.0
        for z1 in _Z_GRID:
            t1 = z1
            for z2 in _Z_GRID:
                t2 = rho * z1 + rho_factor * z2 if use_rho else 0.0
                ts = (t1, t2)
                prodq = 1.0
                esum = 0.0
                evar = 0.0
                for c, sign, tidx in cvals:
                    q = phi((lam * sign * ts[tidx] - c) / sqrt_lam)
                    prodq *= q
                    esum += q
                    evar += q * (1.0 - q)
                w = _Z_WEIGHT * _Z_WEIGHT
                prod_sum += w * prodq
                ev_sum += w * esum
                ev2_sum += w * esum * esum
                evar_sum += w * evar
        p_all *= prod_sum
        var_miss += evar_sum + max(0.0, ev2_sum - ev_sum * ev_sum)
    return p_all, var_miss


def ticket_p_factor(legs: list[dict], sport: str) -> float:
    return _ticket_factor_stats(legs, sport)[0]


def joint_hit_prob(leg1: dict, leg2: dict, sport: str) -> float:
    """Joint hit probability for two player legs in the same game."""
    table = LAMBDA_TABLE[sport]
    lam, rho = table["lam"], table["rho_ot"]
    if lam == 0.0:
        return leg1["mid"] * leg2["mid"]
    teams = sorted({leg1["team"], leg2["team"]})
    same_team = leg1["team"] == leg2["team"]
    tmap = {teams[0]: 0, teams[1]: 1} if len(teams) > 1 else {teams[0]: 0}
    sqrt_lam = math.sqrt(1.0 - lam * lam)
    c1 = _NORMAL.inv_cdf(1.0 - leg1["mid"])
    c2 = _NORMAL.inv_cdf(1.0 - leg2["mid"])
    s1, s2 = _leg_dir(leg1), _leg_dir(leg2)
    i1, i2 = tmap.get(leg1["team"], 0), tmap.get(leg2["team"], 0)
    rho_factor = math.sqrt(max(0.0, 1.0 - rho * rho)) if not same_team else 0.0
    total = 0.0
    for z1 in _Z_GRID:
        t1 = z1
        for z2 in _Z_GRID:
            t2 = rho * z1 + rho_factor * z2 if not same_team else t1
            ts = (t1, t2)
            q1 = phi((lam * s1 * ts[i1] - c1) / sqrt_lam)
            q2 = phi((lam * s2 * ts[i2] - c2) / sqrt_lam)
            total += _Z_WEIGHT * _Z_WEIGHT * q1 * q2
    return total


def leg_var_cov(leg1: dict, leg2: dict, sport: str) -> float:
    return joint_hit_prob(leg1, leg2, sport) - leg1["mid"] * leg2["mid"]


# ---------------- metrics ----------------
def cluster_se(vals, clusters):
    n = len(vals)
    if n < 2:
        return float("nan")
    mu = sum(vals) / n
    sums = defaultdict(float)
    for v, c in zip(vals, clusters):
        sums[c] += v - mu
    g = len(sums)
    if g < 2:
        return float("nan")
    return math.sqrt((g / (g - 1)) * sum(x * x for x in sums.values()) / (n * n))


def ece_score(rows):
    if not rows:
        return float("nan")
    bins = defaultdict(list)
    for r in rows:
        idx = max(0, min(9, int(math.floor((r["mid"] - 0.85) / 0.01 + 1e-12))))
        bins[idx].append(r)
    n = len(rows)
    return sum(len(b) / n * abs(mean(x["outcome_hit"] for x in b) - mean(x["mid"] for x in b)) for b in bins.values())


def compute_metrics(rows):
    n = len(rows)
    if n == 0:
        return {"n": 0}
    y = [r["outcome_hit"] for r in rows]
    p = [r["mid"] for r in rows]
    gap = [a - b for a, b in zip(y, p)]
    profit = [r["profit"] for r in rows]
    gc = [(r["sport"], r["game"], r["date"]) for r in rows]
    dc = [r["date"] for r in rows]
    sg, sd = cluster_se(gap, gc), cluster_se(gap, dc)
    pg, pd = cluster_se(profit, gc), cluster_se(profit, dc)
    finite_sg = [x for x in (sg, sd) if not math.isnan(x)]
    finite_pg = [x for x in (pg, pd) if not math.isnan(x)]
    sgmax = max(finite_sg) if finite_sg else float("nan")
    pgmax = max(finite_pg) if finite_pg else float("nan")
    avg_g, avg_p = mean(gap), mean(profit)

    def t(avg, se):
        return avg / se if se and not math.isnan(se) and se > 1e-12 else float("nan")

    return {
        "n": n, "n_games": len(set(gc)), "n_dates": len(set(dc)),
        "hit_rate": mean(y), "mean_p": mean(p), "calib_gap": avg_g,
        "brier": mean((a - b) ** 2 for a, b in zip(y, p)), "ece": ece_score(rows),
        "mean_ask": mean(r["ask"] for r in rows), "net_profit": avg_p,
        "se_gap_game": sg, "se_gap_date": sd, "se_gap_max": sgmax, "t_gap": t(avg_g, sgmax),
        "se_profit_game": pg, "se_profit_date": pd, "se_profit_max": pgmax, "t_profit": t(avg_p, pgmax),
    }


def fmt(v, d=6):
    if v is None:
        return ""
    if isinstance(v, bool):
        return "True" if v else "False"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        return "" if math.isnan(v) else f"{v:.{d}f}"
    return str(v)


# ---------------- coupling pair analysis ----------------
def build_coupling_panel(rows):
    groups = defaultdict(list)
    for r in rows:
        if (
            r["research_eligible"] and r["player"] and r["team"]
            and r["leg_type"].startswith("player_")
        ):
            groups[(r["sport"], r["date"], r["game"], r["player"], r["side"])].append(r)
    selected = []
    for key, grp in groups.items():
        selected.append(min(grp, key=lambda x: (abs(x["mid"] - 0.90), x["kalshi_ticker"], x["outcome_hit"])))
    return selected


def pair_ratio_stats(panel):
    """Return per (sport,split) pair counts and bootstrap SEs by game/date clusters."""
    out = {}
    for sport in CORE_SPORTS:
        for split in ("train", "test", "holdout"):
            rows = [r for r in panel if r["sport"] == sport and r["split"] == split]
            if len(rows) < 4:
                continue
            by_game = defaultdict(list)
            for r in rows:
                by_game[(r["game"], r["date"])].append(r)
            per_game = []
            for (game, date), legs in by_game.items():
                n = len(legs)
                if n < 2:
                    continue
                M = sum(1 for x in legs if x["outcome_hit"] == 0.0)
                rate = M * (M - 1) / (n * (n - 1)) if n > 1 else 0.0
                cats = {k: [0, 0.0, 0] for k in ("SS", "SO", "OT", "OD")}
                for i in range(n):
                    a = legs[i]
                    for j in range(i + 1, n):
                        b = legs[j]
                        if a["team"] == b["team"]:
                            cat = "SS" if a["side"] == b["side"] else "SO"
                        else:
                            cat = "OT" if a["side"] == b["side"] else "OD"
                        cats[cat][0] += 1
                        cats[cat][1] += rate
                        cats[cat][2] += int(a["outcome_hit"] == 0.0 and b["outcome_hit"] == 0.0)
                per_game.append({"game": game, "date": date, "cats": cats})
            if not per_game:
                continue
            result = {"legs": len(rows), "games": len({g["game"] for g in per_game})}
            for cat in ("SS", "SO", "OT", "OD"):
                pairs = sum(g["cats"][cat][0] for g in per_game)
                exp = sum(g["cats"][cat][1] for g in per_game)
                obs = sum(g["cats"][cat][2] for g in per_game)
                ratio = obs / exp if exp > 0 else float("nan")
                # deterministic cluster bootstrap (game and date clusters; report larger SE)
                def boot_se(cluster_field, seed):
                    rng = random.Random(seed)
                    by_cluster = defaultdict(lambda: [0.0, 0.0])
                    for g in per_game:
                        key = g[cluster_field]
                        by_cluster[key][0] += g["cats"][cat][1]
                        by_cluster[key][1] += g["cats"][cat][2]
                    clusters = list(by_cluster.values())
                    if len(clusters) < 2 or exp <= 0:
                        return float("nan")
                    vals = []
                    for _ in range(400):
                        e = o = 0.0
                        for __ in range(len(clusters)):
                            pick = clusters[rng.randrange(len(clusters))]
                            e += pick[0]
                            o += pick[1]
                        if e > 0:
                            vals.append(o / e)
                    if len(vals) < 2:
                        return float("nan")
                    mu = sum(vals) / len(vals)
                    return math.sqrt(sum((x - mu) ** 2 for x in vals) / (len(vals) - 1))
                se_game = boot_se("game", 8291 + sum(map(ord, sport + split + cat)))
                se_date = boot_se("date", 8292 + sum(map(ord, sport + split + cat)))
                fin = [x for x in (se_game, se_date) if not math.isnan(x)]
                se = max(fin) if fin else float("nan")
                result[cat] = {
                    "pairs": pairs, "expected": exp, "observed": obs, "ratio": ratio,
                    "se_max": se, "z": (ratio - 1.0) / se if se and not math.isnan(se) and se > 1e-12 else float("nan"),
                    "se_game": se_game, "se_date": se_date,
                }
            out[(sport, split)] = result
    return out


# ---------------- ticket builders and counterfactuals ----------------
def independent_pick(legs, key_fn, max_n=None, per_game_cap=2, max_boosters=None):
    picked = []
    per_game = defaultdict(int)
    per_game_level = defaultdict(int)
    players = set()
    tickers = set()
    boosters = 0
    for leg in sorted(legs, key=key_fn):
        if leg["kalshi_ticker"] in tickers:
            continue
        if leg["player"] and leg["player"] in players:
            continue
        if per_game[leg["game"]] >= per_game_cap:
            continue
        if leg["leg_type"] in ("game_team", "game_total") and per_game_level[leg["game"]] >= 1:
            continue
        if max_boosters is not None and (leg["leg_type"] == "game_total" and leg["side"] == "no") and boosters >= max_boosters:
            continue
        picked.append(leg)
        tickers.add(leg["kalshi_ticker"])
        per_game[leg["game"]] += 1
        if leg["leg_type"] in ("game_team", "game_total"):
            per_game_level[leg["game"]] += 1
        if leg["player"]:
            players.add(leg["player"])
        if leg["leg_type"] == "game_total" and leg["side"] == "no":
            boosters += 1
        if max_n is not None and len(picked) >= max_n:
            break
    return picked


def ticket_metrics(legs, stake=PAPER_STAKE):
    if not legs:
        raise ValueError("empty ticket")
    if len({r["sport"] for r in legs}) != 1:
        raise ValueError("cross-sport ticket rejected")
    if len({r["date"] for r in legs}) != 1:
        raise ValueError("cross-date ticket rejected")
    if not isinstance(stake, (int, float)) or isinstance(stake, bool) or not math.isfinite(stake) or stake <= 0:
        raise ValueError("stake must be positive finite dollars")
    if len({r["kalshi_ticker"] for r in legs}) != len(legs):
        raise ValueError("duplicate ticker")
    ask = math.prod(r["ask"] for r in legs)
    mid = math.prod(r["mid"] for r in legs)
    fee = fee_dollars(ask)
    hit = 1.0 if all(r["outcome_hit"] == 1.0 for r in legs) else 0.0
    p_factor, var_miss = _ticket_factor_stats(legs, legs[0]["sport"])
    return {
        "sport": legs[0]["sport"], "date": legs[0]["date"], "leg_count": len(legs),
        "hit": hit, "product_ask": ask, "product_mid": mid, "ticket_fee": fee,
        "pnl": (stake / (ask + fee)) * (hit - ask - fee), "p_factor": p_factor,
        "var_miss_factor": var_miss, "mult_fair": 1.0 / ask,
    }


def ticket_metrics_summary(tickets):
    if not tickets:
        return {"n": 0}
    y = [t["hit"] for t in tickets]
    p = [t["product_mid"] for t in tickets]
    pf = [t["p_factor"] for t in tickets]
    pnl = [t["pnl"] for t in tickets]
    dates = [t["date"] for t in tickets]
    gap = [a - b for a, b in zip(y, p)]
    sg, sp = cluster_se(gap, dates), cluster_se(pnl, dates)

    def t(avg, se):
        return avg / se if se and not math.isnan(se) and se > 1e-12 else float("nan")

    return {
        "n": len(tickets), "n_games": 0, "n_dates": len(set(dates)),
        "hit_rate": mean(y), "mean_p": mean(p), "calib_gap": mean(gap),
        "brier": mean((a - b) ** 2 for a, b in zip(y, p)), "ece": float("nan"),
        "mean_ask": mean(t["product_ask"] for t in tickets),
        "net_profit": mean(pnl), "p_factor_mean": mean(pf),
        "factor_ratio_mean": mean(a / b for a, b in zip(pf, p) if b > 0),
        "mean_mult_fair": mean(t["mult_fair"] for t in tickets),
        "se_gap_game": float("nan"), "se_gap_date": sg, "se_gap_max": sg,
        "t_gap": t(mean(gap), sg),
        "se_profit_game": float("nan"), "se_profit_date": sp, "se_profit_max": sp,
        "t_profit": t(mean(pnl), sp),
    }


def build_tickets(rows, filter_fn, size, per_game_cap=2):
    by_day = defaultdict(list)
    for r in rows:
        if filter_fn(r):
            by_day[(r["sport"], r["date"])].append(r)
    tickets = {}
    for (sport, day), legs in sorted(by_day.items()):
        picked = independent_pick(
            legs, lambda x: (-x["mid"], x["width_c"], x["age"], x["kalshi_ticker"]),
            max_n=size, per_game_cap=per_game_cap,
        )
        if len(picked) == size:
            tickets[day] = {"legs": picked, "metrics": ticket_metrics(picked)}
    return tickets


def ticket_cf(ref, var):
    matched = sorted(set(ref) & set(var))
    if not matched:
        return {"matched": 0, "ref_hit": float("nan"), "var_hit": float("nan"), "delta": float("nan")}
    rh = mean(ref[d]["metrics"]["hit"] for d in matched)
    vh = mean(var[d]["metrics"]["hit"] for d in matched)
    return {"matched": len(matched), "ref_hit": rh, "var_hit": vh, "delta": vh - rh}


# ---------------- exposure cap prototype / wave replay ----------------
def exposure_cap(tickets, share=0.5, min_tickets=3):
    """S762-5 / S803-5 flag-only cap proposal.

    tickets: list of dicts with 'units' list (one per leg) and 'legs' list.
    Returns swap proposals without mutating input.
    """
    n = len(tickets)
    if n == 0:
        return []
    cap = max(min_tickets, math.ceil(share * n))
    unit_counts = Counter()
    swaps = []
    for ti, ticket in enumerate(tickets):
        for li, (unit, leg) in enumerate(zip(ticket["units"], ticket["legs"])):
            if unit is None:
                continue
            if unit_counts[unit] >= cap:
                swaps.append({"ticket": ti, "leg_index": li, "unit": unit, "ticker": leg["kalshi_ticker"]})
        # only non-swapped occurrences count as carried
        swapped_indexes = {s["leg_index"] for s in swaps if s["ticket"] == ti}
        for li, unit in enumerate(ticket["units"]):
            if unit is not None and li not in swapped_indexes:
                unit_counts[unit] += 1
    return swaps


def leg_unit(leg):
    if not (leg["player"] and leg["leg_type"].startswith("player_")):
        return None
    sign = 1 if (leg["side"] == "yes" or leg["leg_type"] == "player_yes") else -1
    return (leg["date"], leg["game"], leg["team"], sign)


def build_wave_tickets(rows, sport, date, n_tickets=8, size=5):
    pool = [r for r in rows if r["sport"] == sport and r["date"] == date and r["gate_ref"]]
    if len(pool) < size:
        return []
    pool = sorted(pool, key=lambda x: (-x["mid"], x["width_c"], x["age"], x["kalshi_ticker"]))
    tickets = []
    for ti in range(n_tickets):
        offset = (ti * 2) % len(pool)
        rotated = pool[offset:] + pool[:offset]
        picked = independent_pick(
            rotated, lambda x: (-x["mid"], x["width_c"], x["age"], x["kalshi_ticker"]),
            max_n=size, per_game_cap=2,
        )
        if len(picked) == size:
            tickets.append({
                "legs": picked,
                "units": [leg_unit(x) for x in picked],
                "p": math.prod(x["mid"] for x in picked),
            })
    return tickets


def evaluate_cap_wave(tickets, share=0.5, min_tickets=3, swap_cost=0.01):
    if not tickets:
        return None
    n = len(tickets)
    e_no = sum(t["p"] for t in tickets)
    swaps = exposure_cap(tickets, share, min_tickets)
    swapped_by_ticket = defaultdict(set)
    for s in swaps:
        swapped_by_ticket[s["ticket"]].add(s["leg_index"])
    e_cap = 0.0
    unit_counts_after = Counter()
    unit_counts_before = Counter()
    for ti, t in enumerate(tickets):
        p = 1.0
        for li, leg in enumerate(t["legs"]):
            if li in swapped_by_ticket[ti]:
                p *= max(0.01, leg["mid"] - swap_cost)
            else:
                p *= leg["mid"]
        e_cap += p
        seen = set()
        for li, unit in enumerate(t["units"]):
            if unit is None:
                continue
            if unit not in seen:
                unit_counts_before[unit] += 1
                seen.add(unit)
            if li not in swapped_by_ticket[ti] and unit not in seen:
                pass
        # Count after-cap carried units
        carried_units = {
            unit for li, unit in enumerate(t["units"])
            if unit is not None and li not in swapped_by_ticket[ti]
        }
        for unit in carried_units:
            unit_counts_after[unit] += 1
    wipe_before = max(unit_counts_before.values(), default=0) / n
    wipe_after = max(unit_counts_after.values(), default=0) / n
    return {
        "n_tickets": n, "swaps": len(swaps),
        "e_no": e_no, "e_cap": e_cap,
        "delta_pct": (e_cap - e_no) / e_no * 100.0 if e_no > 0 else float("nan"),
        "wipe_before": wipe_before, "wipe_after": wipe_after,
    }


# ---------------- pre-bet audit / shadow schemas ----------------
def wave_exposure_audit(tickets, share=0.5, min_tickets=3, swap_cost=0.01):
    ev = evaluate_cap_wave(tickets, share=share, min_tickets=min_tickets, swap_cost=swap_cost)
    swaps = exposure_cap(tickets, share=share, min_tickets=min_tickets)
    n = len(tickets)
    cap = max(min_tickets, math.ceil(share * n)) if n else 0
    return {
        "schema": "cla829.wave_exposure_audit.v1",
        "n_tickets": n, "cap_share": share, "cap_min": min_tickets,
        "cap_tickets_per_unit": cap, "n_swap_legs": len(swaps),
        "swaps": swaps,
        "wipe_before": ev["wipe_before"] if ev else None,
        "wipe_after": ev["wipe_after"] if ev else None,
        "ewins_delta_pct": ev["delta_pct"] if ev else None,
        "action": "FLAG_ONLY", "selection_effect": "none_shadow_only",
        "would_order": False, "promotion_status": "NOT_PROMOTED",
    }


def parse_ticker(ticker: str, sport: str, leg_type: str, side: str, live_ticket: bool = True) -> dict:
    flags = []
    if sport not in CORE_SPORTS:
        flags.append("NON_CORE_SPORT")
    if sport == "NCAAB" and live_ticket:
        flags.append("NCAAB_LIVE_BLOCKED")
    if leg_type == "player_yes":
        if ticker.endswith("*PROT"):
            cls = "PROT_FLOOR_YES"
        else:
            cls = "STD_PROP_YES"
            flags.append("YES_PLAYER_PROP_WITHOUT_PROT")
    elif leg_type == "player_no":
        cls = "PROP_CEILING_NO"
    elif any(token in ticker for token in ("TOTAL", "SPREAD", "GAME")):
        cls = "GAME_LEVEL"
    else:
        cls = "OTHER"
    return {"class_canon": cls, "flags": sorted(set(flags))}


def prebet_audit(row: dict, *, live_ticket: bool = True) -> dict:
    flags = []
    if row["sport"] not in CORE_SPORTS:
        flags.append("NON_CORE_SPORT")
    if row["sport"] == "NCAAB" and live_ticket:
        flags.append("NCAAB_LIVE_BLOCKED")
    if row["leg_type"] == "player_yes" and not row["kalshi_ticker"].endswith("*PROT"):
        flags.append("YES_PLAYER_PROP_WITHOUT_PROT")
    if row["leg_type"] == "player_yes" and row["kalshi_ticker"].endswith("*PROT") and row["mid"] < PROT_FLOOR_MID:
        flags.append("PROT_BELOW_955_SWAP_PLAYER")
    if not ticker_matches_sport(row["sport"], row["kalshi_ticker"]):
        flags.append("TICKER_SPORT_MISMATCH")
    if row["date"] > MAX_DATE:
        flags.append("DATE_AFTER_CUTOFF")
    if not (0 < row["bid"] < row["ask"] < 1):
        flags.append("ONE_SIDED_REQUOTE")
    if not is_fresh(row):
        flags.append("STALE_REQUOTE")
    if row["width_c"] > WIDTH_GUARD_C and not row["is_floor"]:
        flags.append("WIDTH_GT_5")
    if row["mid"] < MID_FLOOR and not row["is_floor"]:
        flags.append("MID_BELOW_90")
    hard = any(f in flags for f in (
        "NON_CORE_SPORT", "NCAAB_LIVE_BLOCKED", "YES_PLAYER_PROP_WITHOUT_PROT",
        "TICKER_SPORT_MISMATCH", "DATE_AFTER_CUTOFF",
    ))
    requote = any("REQUOTE" in f for f in flags)
    if hard:
        action = "DROP"
    elif requote:
        action = "REQUOTE"
    elif "PROT_BELOW_955_SWAP_PLAYER" in flags:
        action = "SWAP_PLAYER"
    elif any(f in flags for f in ("WIDTH_GT_5", "MID_BELOW_90")):
        action = "EXCLUDE"
    else:
        action = "KEEP"
    return {"action": action, "flags": sorted(set(flags))}


def shadow_leg_record(row: dict, *, live_ticket: bool = True) -> dict:
    audit = prebet_audit(row, live_ticket=live_ticket)
    parsed = parse_ticker(row["kalshi_ticker"], row["sport"], row["leg_type"], row["side"], live_ticket)
    fee = fee_dollars(row["ask"])
    return {
        "schema": "cla829.prebet_audit.v1",
        "sport": row["sport"], "date": row["date"], "game": row["game"],
        "ticker": row["kalshi_ticker"], "side": row["side"], "leg_type": row["leg_type"],
        "class_canon": parsed["class_canon"], "flags": sorted(set(audit["flags"] + parsed["flags"])),
        "ask": row["ask"], "bid": row["bid"], "mid": row["mid"], "p_leg": row["mid"],
        "width_c": row["width_c"], "quote_age_min": row["age"],
        "action": audit["action"], "selection_effect": "none_shadow_only",
        "would_order": False, "fee": fee, "y": row["outcome_hit"],
        "d": row["outcome_hit"] - row["ask"] - fee,
    }


def ticket_factor_audit(legs: list[dict], sport: str) -> dict:
    tm = ticket_metrics(legs, PAPER_STAKE)
    return {
        "schema": "cla829.ticket_factor_audit.v1",
        "sport": sport, "date": tm["date"], "n_legs": tm["leg_count"],
        "p_indep": tm["product_mid"], "p_factor": tm["p_factor"],
        "factor_ratio": tm["p_factor"] / tm["product_mid"] if tm["product_mid"] > 0 else None,
        "var_miss_factor": tm["var_miss_factor"],
        "use": "AUDIT_DISPLAY_ONLY", "selection_effect": "none_shadow_only",
        "would_order": False, "y": tm["hit"], "d": tm["pnl"],
    }


def validate_ticket(legs, *, platform, protected_picks=None, auto_cash_out=AUTO_CASH_OUT,
                    stake_dollars=PAPER_STAKE, per_game_cap=2):
    if platform not in ("kalshi", "dabble"):
        raise ValueError("platform must be kalshi or dabble")
    if auto_cash_out is not False:
        raise ValueError("auto cash-out must be locked OFF")
    if not isinstance(stake_dollars, (int, float)) or isinstance(stake_dollars, bool) or not math.isfinite(stake_dollars) or stake_dollars <= 0:
        raise ValueError("stake must be positive finite dollars")
    if platform == "kalshi" and protected_picks is not True:
        raise ValueError("Kalshi requires protected_picks=True")
    if platform == "kalshi" and len(legs) > 120:
        raise ValueError("ladder exceeds absolute cap")
    if platform == "dabble" and len(legs) != DABBLE_LEGS:
        raise ValueError("Dabble slips require exactly 16 legs")
    if not legs:
        raise ValueError("empty ticket")
    if len({r["sport"] for r in legs}) != 1 or next(iter({r["sport"] for r in legs})) not in CORE_SPORTS:
        raise ValueError("cross-sport or non-core ticket rejected")
    if platform == "dabble" and same_team_opposite_pairs(legs) > 0:
        raise ValueError("Dabble SO pair rejected (S762-6)")
    if len({r["date"] for r in legs}) != 1 or any(r["date"] > MAX_DATE for r in legs):
        raise ValueError("cross-date or after-cutoff ticket rejected")
    seen_t, seen_p = set(), set()
    per_game = Counter()
    per_game_level = Counter()
    per_series = Counter()
    for r in legs:
        if not ticker_matches_sport(r["sport"], r["kalshi_ticker"]):
            raise ValueError("ticker/sport mismatch")
        if r["leg_type"] == "player_yes":
            if not r["kalshi_ticker"].endswith("*PROT"):
                raise ValueError("YES prop missing *PROT")
            if r["mid"] < PROT_FLOOR_MID:
                raise ValueError("PROT YES below 0.955 mid")
        if not r["is_floor"] and (r["mid"] < MID_FLOOR or r["width_c"] > WIDTH_GUARD_C):
            raise ValueError("ordinary leg below mid or width gate")
        if r["kalshi_ticker"] in seen_t:
            raise ValueError("duplicate ticker")
        seen_t.add(r["kalshi_ticker"])
        if r["player"]:
            if r["player"] in seen_p:
                raise ValueError("duplicate player")
            seen_p.add(r["player"])
        per_game[r["game"]] += 1
        if per_game[r["game"]] > per_game_cap:
            raise ValueError("per-game cap exceeded")
        if r["leg_type"] in ("game_team", "game_total"):
            per_game_level[r["game"]] += 1
            if per_game_level[r["game"]] > 1:
                raise ValueError("more than one game-level leg per game")
        if not r["player"]:
            per_series[(r["game"], r["series"])] += 1
            if per_series[(r["game"], r["series"])] > 1:
                raise ValueError("more than one non-player leg per game/series")


def same_team_opposite_pairs(legs):
    pairs = 0
    for i in range(len(legs)):
        for j in range(i + 1, len(legs)):
            a, b = legs[i], legs[j]
            if not (a["player"] and b["player"]) or a["team"] != b["team"]:
                continue
            if _leg_dir(a) != _leg_dir(b):
                pairs += 1
    return pairs


def dabble16_factor(rows, sport, date, *, reject_so=True, per_game_cap=2):
    pool = [r for r in rows if r["sport"] == sport and r["date"] == date and r["gate_ref"]]
    # S762-6 SO ban: reject any slip containing same-team opposite-direction pair.
    # Build greedily and, if reject_so, search rotations for a clean 16.
    base_sorted = sorted(pool, key=lambda x: (-x["mid"], x["width_c"], x["age"], x["kalshi_ticker"]))
    chosen = None
    for shift in range(max(1, len(base_sorted))):
        rotated = base_sorted[shift:] + base_sorted[:shift]
        picked = independent_pick(rotated, lambda x: (-x["mid"], x["width_c"], x["age"], x["kalshi_ticker"]),
                                  max_n=DABBLE_LEGS, per_game_cap=per_game_cap)
        if len(picked) != DABBLE_LEGS:
            continue
        if reject_so and same_team_opposite_pairs(picked) > 0:
            continue
        chosen = picked
        break
    if chosen is None:
        return {"schema": "cla829.dabble16_factor.v1", "status": "NOT_BUILDABLE",
                "n_legs": 0, "sport": sport, "date": date,
                "promotion_status": "SHADOW_ONLY", "selection_effect": "none_shadow_only",
                "would_order": False}
    tm = ticket_metrics(chosen, PAPER_STAKE)
    validate_ticket(chosen, platform="dabble", stake_dollars=PAPER_STAKE, per_game_cap=per_game_cap)
    return {
        "schema": "cla829.dabble16_factor.v1", "status": "BUILT",
        "sport": sport, "date": date, "n_legs": len(chosen),
        "expected_hits": sum(r["mid"] for r in chosen),
        "p_all16_indep": tm["product_mid"], "p_all16_factor": tm["p_factor"],
        "factor_ratio": tm["p_factor"] / tm["product_mid"] if tm["product_mid"] > 0 else None,
        "rejected_same_team_opp_dir": same_team_opposite_pairs(chosen),
        "legs": [r["kalshi_ticker"] for r in chosen],
        "promotion_status": "SHADOW_ONLY", "selection_effect": "none_shadow_only",
        "would_order": False,
    }


# ---------------- ledger ----------------
def make_ledger_row(vid, label, kind, sport, split, metrics, *, note="", verdict="",
                    selected=False, extra=None):
    row = {k: "" for k in LEDGER_FIELDS}
    row.update(variant_id=vid, variant_label=label, kind=kind, sport=sport, split=split,
               notes=note, verdict=verdict, selected_on_train=selected)
    if metrics.get("n", 0) == 0:
        row["n"] = 0
        if extra:
            for k, v in extra.items():
                if k in row:
                    row[k] = fmt(v, 4)
        return row
    row["n"] = metrics["n"]
    row["n_games"] = metrics.get("n_games", 0)
    row["n_dates"] = metrics.get("n_dates", 0)
    for key in ("hit_rate", "mean_p", "calib_gap", "brier", "ece", "mean_ask",
                "net_profit", "se_gap_game", "se_gap_date", "se_gap_max", "t_gap",
                "se_profit_game", "se_profit_date", "se_profit_max", "t_profit",
                "p_factor_mean", "factor_ratio_mean"):
        if key in metrics:
            row[key] = fmt(metrics[key])
    if extra:
        for k, v in extra.items():
            if k in row:
                row[k] = fmt(v, 4)
            else:
                row["notes"] = f"{row['notes']} {k}={fmt(v,4)}".strip()
    return row


def leg_cf(ref_rows, var_rows):
    ref_ids = {r["rid"] for r in ref_rows}
    var_by = {r["rid"]: r for r in var_rows}
    all_by = {r["rid"]: r for r in ref_rows}
    all_by.update(var_by)
    removed_m = sum(1 for rid in ref_ids - set(var_by) if all_by[rid]["outcome_hit"] == 0.0)
    removed_w = sum(1 for rid in ref_ids - set(var_by) if all_by[rid]["outcome_hit"] == 1.0)
    added_w = sum(1 for rid in set(var_by) - ref_ids if var_by[rid]["outcome_hit"] == 1.0)
    added_m = sum(1 for rid in set(var_by) - ref_ids if var_by[rid]["outcome_hit"] == 0.0)
    return removed_m, removed_w, added_w, added_m


RULE_VARIANTS = [
    ("REF_GATE", "public gate proxy (mid>=.90 width<=5, base)", lambda r: r["gate_ref"]),
    ("FIX_FRESH", "REF plus freshness props<=30m/games<=120m", lambda r: r["gate_ref"] and is_fresh(r)),
    ("FIX_WIDTH3", "REF plus width<=3c", lambda r: r["gate_ref"] and r["width_c"] <= 3),
    ("LOOSEN_NO_WIDTH", "REF without width cap", lambda r: r["base_eligible"] and r["mid"] >= MID_FLOOR),
    ("LOOSEN_MID85", "REF lowered to mid>=.85", lambda r: r["base_eligible"]),
]
SELECTABLE_RULE_IDS = {v[0] for v in RULE_VARIANTS}


def select_on_train(base: list[dict], sport: str):
    train = [r for r in base if r["sport"] == sport and r["split"] == "train"]
    if not train:
        return None
    ref = [r for r in train if r["gate_ref"]]
    ref_m = compute_metrics(ref)
    if ref_m.get("n", 0) == 0:
        return None
    candidates = []
    for vid, label, fn in RULE_VARIANTS:
        if vid not in SELECTABLE_RULE_IDS:
            continue
        sub = [r for r in train if fn(r)]
        m = compute_metrics(sub)
        if m["n"] < 200 or m["n_dates"] < 20 or m["n_games"] < 50 or m["calib_gap"] <= 0:
            continue
        if m["brier"] > ref_m["brier"]:
            continue
        candidates.append((vid, m))
    if not candidates:
        return None
    candidates.sort(key=lambda x: (-x[1]["calib_gap"], x[1]["brier"], -x[1]["net_profit"], x[0]))
    return {"variant_id": candidates[0][0], "metrics": candidates[0][1]}


def main():
    path = locate_dataset()
    rows, audit = load_rows(path)
    base = [r for r in rows if r["base_eligible"]]
    research = [r for r in rows if r["research_eligible"]]
    print(f"data_path={path}")
    print(f"sha256={audit['sha256']} raw={audit['raw_rows']} base={audit['base']} gate_ref={audit['gate_ref']}")
    print(f"dates={audit['min_date']}..{audit['max_date']} sports={dict(audit['sports'])}")
    for k in ("out_of_core", "after_cutoff", "ticker_mismatch", "yes_props", "yes_missing_prot",
              "prot_tickers", "one_sided", "ask_outside", "nonpositive_age", "conflicts", "conflict_rows"):
        print(f"  {k}={audit[k]}")
    print(f"  yes_by_sport={dict(audit['yes_by_sport'])} yes_by_split={dict(audit['yes_by_split'])}")
    for sport in CORE_SPORTS:
        print(f"  base {sport}: " + " ".join(
            f"{sp}:{sum(1 for r in base if r['sport'] == sport and r['split'] == sp)}"
            for sp in ("train", "test", "holdout")
        ))

    # Pair coupling analysis (public research panel, one leg per player/direction closest to .90).
    panel = build_coupling_panel(rows)
    pair_stats = pair_ratio_stats(panel)
    print(f"\ncoupling panel legs={len(panel)}")
    for (sport, split), st in sorted(pair_stats.items()):
        print(f"  {sport} {split} legs={st['legs']} games={st['games']}")
        for cat in ("SS", "SO", "OT", "OD"):
            x = st[cat]
            if x["pairs"] > 0:
                print(f"    {cat}: pairs={x['pairs']} exp={x['expected']:.1f} obs={x['observed']} "
                      f"ratio={x['ratio']:.3f} se_max={x['se_max']:.3f} z={x['z']:+.2f}")

    # Factor sanity / marginals.
    print("\nlambda table:", LAMBDA_TABLE)

    # Ticket cohorts and two-sided rule counterfactuals.
    ref_rows = [r for r in base if r["gate_ref"]]
    variants = RULE_VARIANTS + [
        ("RESEARCH_YES_MISSING_PROT", "research: YES props missing *PROT admitted",
         lambda r: r["research_eligible"] and r["leg_type"] == "player_yes"),
    ]
    selections = {s: select_on_train(base, s) for s in CORE_SPORTS}
    print("\ntrain selections:")
    for s in CORE_SPORTS:
        sel = selections[s]
        if sel:
            print(f"  {s}: {sel['variant_id']}")
            print(f"    {sel['metrics']}")
        else:
            print(f"  {s}: NONE")
    ledger = []
    print("\nleg rule metrics and two-sided reference deltas (test + holdout):")
    for vid, label, fn in variants:
        is_research = vid == "RESEARCH_YES_MISSING_PROT"
        vrows = [r for r in (research if is_research else base) if fn(r)]
        for sport in CORE_SPORTS:
            sel_id = selections[sport]["variant_id"] if selections.get(sport) else None
            for split in ("train", "test", "holdout"):
                sub = [r for r in vrows if r["sport"] == sport and r["split"] == split]
                m = compute_metrics(sub)
                if is_research:
                    ref_sub = [r for r in base if r["sport"] == sport and r["split"] == split and r["gate_ref"]]
                    cf = leg_cf(ref_sub, ref_sub + sub)
                    note = "FORBIDDEN research counterfactual; standing *PROT mandatory"
                else:
                    ref_sub = [r for r in base if r["sport"] == sport and r["split"] == split and r["gate_ref"]]
                    var_sub = [r for r in base if r["sport"] == sport and r["split"] == split and fn(r)]
                    cf = leg_cf(ref_sub, var_sub)
                    note = ""
                selected = (sel_id == vid)
                verdict = "RESEARCH_ONLY" if is_research else "POSTMORTEM_RULE"
                if selected:
                    verdict = "TRAIN_SELECTED_RESEARCH_ONLY" if split == "train" else "TRAIN_SELECTED_OOS_RESEARCH_ONLY"
                ledger.append(make_ledger_row(
                    vid, label, "leg_rule", sport, split, m,
                    note=f"cf removed_misses={cf[0]} removed_winners={cf[1]} added_winners={cf[2]} added_misses={cf[3]} {note}".strip(),
                    verdict=verdict, selected=selected,
                ))
                if vid in ("REF_GATE", "FIX_FRESH", "FIX_WIDTH3", "LOOSEN_NO_WIDTH", "LOOSEN_MID85") and split in ("test", "holdout") and m.get("n", 0) >= 50:
                    print(f"  {vid:20s} {sport:5s} {split:7s} n={m['n']:5d} hit={m['hit_rate']:.4f} "
                          f"p={m['mean_p']:.4f} gap={m['calib_gap']*100:+.2f}pp brier={m['brier']:.4f} "
                          f"profit={m['net_profit']*100:+.2f}pp tprof={m['t_profit']:+.2f} "
                          f"rmiss={cf[0]} rwin={cf[1]} awin={cf[2]} amiss={cf[3]}")

    # Family slices (boosters, floors, right-tail proxy).
    family_defs = [
        ("PROP_CEILING_NO", "player NO props", "base", lambda r: r["leg_type"] == "player_no"),
        ("TAIL_TOTAL_NO", "tail-total NO boosters", "base", lambda r: r["leg_type"] == "game_total" and r["side"] == "no"),
        ("ALT_SPREAD_NO", "alt-spread NO boosters", "base", lambda r: r["leg_type"] == "game_team" and r["stat_family"] == "Spread" and r["side"] == "no"),
        ("PROT_YES_MISSING", "YES props missing *PROT research", "research", lambda r: r["leg_type"] == "player_yes"),
        ("PROT_FLOOR_RESEARCH", "PROT floor research (mid>=.955)", "research", lambda r: r["leg_type"] == "player_yes" and r["kalshi_ticker"].endswith("*PROT") and r["mid"] >= PROT_FLOOR_MID),
        ("RIGHT_TAIL_RESEARCH", "right-tail breakout YES research", "research", lambda r: r["leg_type"] == "player_yes" and r["mid"] >= PROT_FLOOR_MID),
    ]
    print("\nfamily slices (test + holdout, n>=30):")
    for vid, label, uname, fn in family_defs:
        univ = research if uname == "research" else base
        for sport in CORE_SPORTS:
            for split in ("train", "test", "holdout"):
                sub = [r for r in univ if r["sport"] == sport and r["split"] == split and fn(r)]
                m = compute_metrics(sub)
                ledger.append(make_ledger_row(
                    vid, label, "family", sport, split, m,
                    note="standing gates still mandatory" if uname == "research" else "",
                    verdict="RESEARCH_ONLY" if uname == "research" else "POSTMORTEM_FAMILY",
                ))
                if split in ("test", "holdout") and m.get("n", 0) >= 30:
                    print(f"  {vid:20s} {sport:5s} {split:7s} n={m['n']:5d} hit={m['hit_rate']:.4f} "
                          f"p={m['mean_p']:.4f} gap={m['calib_gap']*100:+.2f}pp brier={m['brier']:.4f} "
                          f"profit={m['net_profit']*100:+.2f}pp tprof={m['t_profit']:+.2f}")

    # Ticket proxy cohorts (5-leg Kalshi, fixes/counterfactuals).
    ticket_defs = [
        ("T_REF_5LEG", "gate_ref 5-leg Kalshi proxy", lambda r: r["gate_ref"], 2),
        ("T_FRESH_5LEG", "gate_ref+fresh 5-leg proxy", lambda r: r["gate_ref"] and is_fresh(r), 2),
        ("T_WIDTH3_5LEG", "gate_ref+width<=3 5-leg proxy", lambda r: r["gate_ref"] and r["width_c"] <= 3, 2),
        ("T_CAP3_5LEG", "gate_ref cap3/game 5-leg proxy", lambda r: r["gate_ref"], 3),
        ("T_UNCAPPED_5LEG", "gate_ref no per-game cap 5-leg proxy", lambda r: r["gate_ref"], 16),
    ]
    print("\n5-leg ticket proxies (test + holdout):")
    ref_tickets_by_split = {}
    for vid, label, fn, cap in ticket_defs:
        for sport in CORE_SPORTS:
            for split in ("train", "test", "holdout"):
                subset = [r for r in base if r["sport"] == sport and r["split"] == split]
                tickets = build_tickets(subset, fn, 5, per_game_cap=cap)
                m = ticket_metrics_summary([v["metrics"] for v in tickets.values()])
                if vid == "T_REF_5LEG":
                    ref_tickets_by_split[(sport, split)] = tickets
                cf = ticket_cf(ref_tickets_by_split.get((sport, split), {}), tickets) if tickets else {}
                note = f"matched={cf.get('matched', 0)} ref_hit={cf.get('ref_hit', '')} var_hit={cf.get('var_hit', '')} delta={cf.get('delta', '')}"
                ledger.append(make_ledger_row(vid, label, "ticket_proxy", sport, split, m,
                                              note=note, verdict="TICKET_POSTMORTEM"))
                if split in ("test", "holdout") and m.get("n", 0) >= 3:
                    print(f"  {vid:18s} {sport:5s} {split:7s} n={m['n']:3d} hit={m['hit_rate']:.4f} "
                          f"p={m['mean_p']:.4f} pfactor={m['p_factor_mean']:.4f} profit={m['net_profit']*100:+.2f}pp "
                          f"tprof={m['t_profit']:+.2f} matched={cf.get('matched', 0)}")

    # Ticket size / multiplier efficiency.
    size_rows = []
    for size in (2, 3, 4, 5, 6, 8, 10, 16):
        for sport in CORE_SPORTS:
            for split in ("train", "test", "holdout"):
                subset = [r for r in base if r["sport"] == sport and r["split"] == split]
                tickets = build_tickets(subset, lambda r: r["gate_ref"], size, per_game_cap=2)
                m = ticket_metrics_summary([v["metrics"] for v in tickets.values()])
                ledger.append(make_ledger_row(
                    f"SIZE_{size}", f"gate_ref {size}-leg combos", "multiplier_efficiency", sport, split, m,
                    verdict="MULTIPLIER_DIAGNOSTIC", note="product ask/fee and factor p"))
    print("\nmultiplier efficiency (NCAAB test/holdout examples):")
    for row in ledger:
        if row["kind"] == "multiplier_efficiency" and row["sport"] == "NCAAB" and row["split"] in ("test", "holdout") and row["n"] not in ("", "0"):
            print(f"  {row['variant_id']:8s} {row['split']:7s} n={row['n']} hit={row['hit_rate']} "
                  f"p={row['mean_p']} pfactor={row['p_factor_mean']} profit={row['net_profit']}")

    # Dabble 16-leg proxies (with/without per-game cap; p_factor exact).
    dabble_defs = [
        ("D16_REF_CAP2_SO", "Dabble S762-6 exact16 cap<=2/game no SO pair", 2, True),
        ("D16_CAP3", "Dabble exact16 cap<=3/game comparator", 3, True),
        ("D16_CAP1", "Dabble exact16 cap<=1/game comparator", 1, True),
        ("D16_UNCAPPED", "Dabble exact16 uncapped per-game comparator", 16, False),
    ]
    print("\nDabble 16-leg proxies (test + holdout):")
    d16_ref = {}
    for vid, label, cap, reject_so in dabble_defs:
        for sport in CORE_SPORTS:
            for split in ("train", "test", "holdout"):
                tickets = []
                statuses = []
                for date in sorted({r["date"] for r in base if r["sport"] == sport and r["split"] == split}):
                    rec = dabble16_factor(base, sport, date, reject_so=reject_so, per_game_cap=cap)
                    statuses.append(rec["status"])
                    if rec["status"] == "BUILT":
                        legs = [r for r in base if r["sport"] == sport and r["date"] == date and r["gate_ref"] and r["kalshi_ticker"] in set(rec["legs"])]
                        # preserve record order: map ticker to row
                        by_t = {r["kalshi_ticker"]: r for r in base if r["sport"] == sport and r["date"] == date and r["gate_ref"]}
                        legs = [by_t[t] for t in rec["legs"]]
                        tickets.append(ticket_metrics(legs, PAPER_STAKE))
                m = ticket_metrics_summary(tickets)
                if vid == "D16_REF_CAP2_SO":
                    d16_ref[(sport, split)] = {
                        "dates": set(t["date"] for t in tickets),
                        "hits": {t["date"]: t["hit"] for t in tickets},
                    }
                note = f"built={len(tickets)} not_buildable={statuses.count('NOT_BUILDABLE')}"
                ledger.append(make_ledger_row(vid, label, "dabble_proxy", sport, split, m,
                                              note=note, verdict="DABBLE_SHADOW_ONLY"))
                if split in ("test", "holdout") and m.get("n", 0) >= 1:
                    print(f"  {vid:18s} {sport:5s} {split:7s} n={m['n']:3d} hit={m['hit_rate']:.4f} "
                          f"p={m['mean_p']:.4f} pfactor={m['p_factor_mean']:.4f} profit={m['net_profit']*100:+.2f}pp")

    # Exposure cap public wave replay (8 overlapping 5-leg tickets per sport/date).
    print("\nS803-5 cap replay (public proxy waves; exact independent E[wins]):")
    cap_policy = (0.5, 3)
    cap_by_sport_split = defaultdict(list)
    for sport in CORE_SPORTS:
        for split in ("train", "test", "holdout"):
            waves = []
            for date in sorted({r["date"] for r in base if r["sport"] == sport and r["split"] == split}):
                ts = build_wave_tickets(base, sport, date, n_tickets=8, size=5)
                if len(ts) >= 4:
                    waves.append(ts)
            for cost in (0.0, 0.01, 0.02):
                evals = [evaluate_cap_wave(ts, share=0.5, min_tickets=3, swap_cost=cost) for ts in waves]
                evals = [e for e in evals if e]
                swaps = sum(e["swaps"] for e in evals)
                if not evals:
                    continue
                ew_no = sum(e["e_no"] for e in evals)
                ew_cap = sum(e["e_cap"] for e in evals)
                delta_pct = (ew_cap - ew_no) / ew_no * 100 if ew_no > 0 else float("nan")
                wb = mean(e["wipe_before"] for e in evals)
                wa = mean(e["wipe_after"] for e in evals)
                cap_by_sport_split[(sport, split, cost)] = (len(evals), swaps, delta_pct, wb, wa)
                ledger.append(make_ledger_row(
                    f"S803_CAP_0.5_3_COST_{int(cost*100)}C",
                    f"S803-5 cap 0.5/3 swap cost {int(cost*100)}c", "exposure_cap_replay",
                    sport, split,
                    {"n": len(evals), "n_games": 0, "n_dates": len(evals)},
                    note=f"waves={len(evals)} swap_legs={swaps} wipe_before={wb:.3f} wipe_after={wa:.3f}",
                    verdict="CAP_DIAGNOSTIC",
                    extra={"swap_legs": swaps, "wipe_before": wb, "wipe_after": wa, "ewins_delta_pct": delta_pct},
                ))
                if split in ("test", "holdout") and cost == 0.01 and len(evals) >= 1:
                    print(f"  {sport:5s} {split:7s} waves={len(evals):2d} swaps={swaps:4d} "
                          f"dEwins={delta_pct:+.2f}% wipe {wb:.3f}->{wa:.3f} (1c)")

    # Selection on train only for leg rule variants.
    print("\nbase pre-bet audit actions and sample shadow:")
    for row in base:
        pass
    actions = Counter(prebet_audit(r)["action"] for r in base)
    flags = Counter()
    for r in base:
        for f in prebet_audit(r)["flags"]:
            flags[f] += 1
    print(f"  base actions={dict(actions)} flags={dict(flags)}")
    ex = next((r for r in base if r["split"] == "test" and r["gate_ref"] and prebet_audit(r)["action"] == "KEEP"), base[0])
    print(shadow_leg_record(ex))
    if base:
        sample_t = build_tickets([r for r in base if r["sport"] == "NBA" and r["split"] == "holdout"], lambda r: r["gate_ref"], 5)
        if sample_t:
            dt = sorted(sample_t)[0]
            print(ticket_factor_audit(sample_t[dt]["legs"], "NBA"))

    # Ticket factor / dispersion summary on reference 5-leg tickets.
    print("\nreference 5-leg ticket postmortem by sport/split:")
    for sport in CORE_SPORTS:
        for split in ("train", "test", "holdout"):
            subset = [r for r in base if r["sport"] == sport and r["split"] == split]
            tickets = build_tickets(subset, lambda r: r["gate_ref"], 5, per_game_cap=2)
            if not tickets:
                continue
            ts = [v["metrics"] for v in tickets.values()]
            obs_miss = sum(1 - t["hit"] for t in ts)
            exp_miss = sum(sum(1 - leg["mid"] for leg in v["legs"]) for v in tickets.values())
            var_indep = sum(sum(leg["mid"] * (1 - leg["mid"]) for leg in v["legs"]) for v in tickets.values())
            var_factor = sum(t["var_miss_factor"] for t in ts)
            m = ticket_metrics_summary(ts)
            ledger.append(make_ledger_row(
                "T_REF_POSTMORTEM_MODEL", "reference ticket miss dispersion and factor check",
                "ticket_model_check", sport, split, m,
                note=f"obs_misses={obs_miss:.0f} exp_misses={exp_miss:.1f} var_indep={var_indep:.1f} var_factor={var_factor:.1f}",
                verdict="POSTMORTEM_MODEL_CHECK",
            ))
            print(f"  {sport:5s} {split:7s} n={len(ts):3d} hit={m['hit_rate']:.4f} p={m['mean_p']:.4f} "
                  f"p_factor={m['p_factor_mean']:.4f} obs_miss={obs_miss:.0f} exp={exp_miss:.1f} "
                  f"var_ind={var_indep:.1f} var_fac={var_factor:.1f}")

    # Add exposure caps note ledger row? already S803 cap rows.
    with LEDGER_PATH.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=LEDGER_FIELDS, lineterminator="\n")
        writer.writeheader()
        for r in ledger:
            writer.writerow(r)
    print(f"\nwrote {LEDGER_PATH} rows={len(ledger)}")


if __name__ == "__main__":
    main()
