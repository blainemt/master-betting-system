#!/usr/bin/env python3
"""CLA-834 failure-mode / post-mortem prototype and sport-isolated review.

Research only. Reads the public Kalshi 85-95 pregame CSV.GZ after SHA-256
verification. No database, network, credential, order, or live model is touched.
"""
from __future__ import annotations

import csv
import datetime as dt
import gzip
import hashlib
import math
from collections import defaultdict
from pathlib import Path
from typing import Callable, Sequence

DATASET = Path("data/kalshi_legs/kalshi_legs_85_95_pregame_2025-11-03_2026-12-26.csv.gz")
EXPECTED_SHA256 = "1c2ae1c77fc68815651d1cb57133ef42b8ee41e9ae0ece7c909fb7845d5dca28"
CORE_SPORTS = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")
TICKER_PREFIX = {"NBA": "KXNBA", "NFL": "KXNFL", "NHL": "KXNHL",
                 "NCAAB": "KXNCAAM", "NCAAF": "KXNCAAF", "MLB": "KXMLB"}
MAX_DATE, TRAIN_END, TEST_END = "2026-12-26", "2026-09-30", "2026-11-30"
ASK_MIN, ASK_MAX, SPREAD_MAX = 0.85, 0.95, 0.04
QUOTE_MIN_BASE = 2.0
HAIRCUT_K = 50.0
EFF_WARN, EFF_BLOCK = 0.75, 0.50
SPOF_ASK, SPOF_STAKE_SHARE = 0.80, 0.50
START_GUARD_MIN = 15
DABBLE_LEGS = 16
PROMOTION_STATUS = "NONE"
LIVE_PLACEMENT_PATH = False
DEFAULT_STAKE_DOLLARS = 5.00

VARIANTS = (
    ("BASE_ALL", "baseline", False, "ask 0.85-0.95, spread<=0.04, quote>=2m; diagnostic panel"),
    ("VETO_PLAYER_YES", "prot", True, "drop all player_yes proxy (all under 96c floor)"),
    ("VETO_PLAYER_NO", "ceiling", True, "drop player_no ceilings"),
    ("FLOOR90", "ask", True, "ask>=0.90"),
    ("FLOOR93", "ask", True, "ask>=0.93"),
    ("FLOOR95", "ask", True, "ask>=0.95"),
    ("SPREAD02", "spread", True, "spread<=0.02"),
    ("SPREAD03", "spread", True, "spread<=0.03"),
    ("QUOTE15", "start", True, "quote_minutes_before_start>=15"),
    ("QUOTE30", "start", True, "quote_minutes_before_start>=30"),
    ("NO_PLAYER_YES_SUB93", "prot", True, "drop player_yes proxy with ask<0.93"),
    ("NO_PLAYER_YES_SUB90", "prot", True, "drop player_yes proxy with ask<0.90"),
    ("FIX_GAME_CORE", "fix", True, "game lines only, ask>=0.90, spread<=0.03, quote>=15m"),
    ("FIX_HIGH_ASK", "fix", True, "non-player_yes, ask>=0.93, spread<=0.03, quote>=15m"),
    ("FIX_FLOOR90_TIGHT", "fix", True, "non-player_yes, ask>=0.90, spread<=0.02, quote>=15m"),
    ("FIX_FLOOR93_TIGHT", "fix", True, "non-player_yes, ask>=0.93, spread<=0.02, quote>=15m"),
)
VARIANT_BY_ID = {v[0]: {"id": v[0], "family": v[1], "selectable": v[2], "desc": v[3]} for v in VARIANTS}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def split_of(date: str) -> str:
    return "train" if date <= TRAIN_END else ("test" if date <= TEST_END else "holdout")


def base_all(row: dict) -> bool:
    return (
        row["sport"] in CORE_SPORTS and row["date"] <= MAX_DATE
        and 0.85 - 1e-12 <= row["ask"] <= 0.95 + 1e-12
        and row["spread"] <= SPREAD_MAX + 1e-12
        and row["qb"] >= QUOTE_MIN_BASE
    )


def passes_variant(row: dict, variant: str) -> bool:
    if variant not in VARIANT_BY_ID:
        raise ValueError(f"unknown variant {variant!r}")
    if not base_all(row):
        return False
    if variant == "BASE_ALL":
        return True
    if variant == "VETO_PLAYER_YES":
        return not row["is_player_yes"]
    if variant == "VETO_PLAYER_NO":
        return row["leg_type"] != "player_no"
    if variant == "FLOOR90":
        return row["ask"] >= 0.90 - 1e-12
    if variant == "FLOOR93":
        return row["ask"] >= 0.93 - 1e-12
    if variant == "FLOOR95":
        return row["ask"] >= 0.95 - 1e-12
    if variant == "SPREAD02":
        return row["spread"] <= 0.02 + 1e-12
    if variant == "SPREAD03":
        return row["spread"] <= 0.03 + 1e-12
    if variant == "QUOTE15":
        return row["qb"] >= 15.0
    if variant == "QUOTE30":
        return row["qb"] >= 30.0
    if variant == "NO_PLAYER_YES_SUB93":
        return not (row["is_player_yes"] and row["ask"] < 0.93 - 1e-12)
    if variant == "NO_PLAYER_YES_SUB90":
        return not (row["is_player_yes"] and row["ask"] < 0.90 - 1e-12)
    if variant == "FIX_GAME_CORE":
        return (row["is_game_line"] and row["ask"] >= 0.90 - 1e-12
                and row["spread"] <= 0.03 + 1e-12 and row["qb"] >= 15.0)
    if variant == "FIX_HIGH_ASK":
        return (not row["is_player_yes"] and row["ask"] >= 0.93 - 1e-12
                and row["spread"] <= 0.03 + 1e-12 and row["qb"] >= 15.0)
    if variant == "FIX_FLOOR90_TIGHT":
        return (not row["is_player_yes"] and row["ask"] >= 0.90 - 1e-12
                and row["spread"] <= 0.02 + 1e-12 and row["qb"] >= 15.0)
    if variant == "FIX_FLOOR93_TIGHT":
        return (not row["is_player_yes"] and row["ask"] >= 0.93 - 1e-12
                and row["spread"] <= 0.02 + 1e-12 and row["qb"] >= 15.0)
    raise AssertionError(variant)


def load_dataset(path: Path = DATASET) -> tuple[list[dict], dict]:
    digest = sha256_file(path)
    if digest != EXPECTED_SHA256:
        raise ValueError(f"dataset SHA-256 mismatch: {digest}")
    rows: list[dict] = []
    raw_n = 0
    excluded = {"non_core_sport": 0, "post_cutoff": 0,
                "ticker_sport_mismatch": 0, "ask_outside_85_95": 0}
    with gzip.open(path, "rt", newline="", encoding="utf-8") as f:
        for raw in csv.DictReader(f):
            raw_n += 1
            sport, date, ticker = raw["sport"].strip().upper(), raw["date"].strip(), raw["kalshi_ticker"].strip()
            ask, bid, hit = float(raw["ask"]), float(raw["bid"]), int(raw["outcome_hit"])
            if sport not in CORE_SPORTS:
                excluded["non_core_sport"] += 1
                continue
            if date > MAX_DATE:
                excluded["post_cutoff"] += 1
                continue
            if not ticker.startswith(TICKER_PREFIX[sport]):
                excluded["ticker_sport_mismatch"] += 1
                continue
            if not (ASK_MIN - 1e-12 <= ask <= ASK_MAX + 1e-12):
                excluded["ask_outside_85_95"] += 1
                continue
            fee = 0.07 * ask * (1.0 - ask)
            mid = (bid + ask) / 2.0
            leg_type = raw["leg_type"].strip()
            row = {
                "row_uid": raw_n, "date": date, "split": split_of(date), "sport": sport,
                "game": raw["game"].strip(), "player": raw["player"].strip(),
                "team": raw["team"].strip(), "stat_family": raw["stat_family"].strip(),
                "leg_type": leg_type, "kalshi_ticker": ticker,
                "side": raw["side"].strip().lower(),
                "bid": bid, "ask": ask, "qb": float(raw["quote_minutes_before_start"]),
                "outcome_hit": hit, "mid": mid, "spread": round(ask - bid, 6),
                "fee": fee, "profit": hit - ask - fee, "gap_ask": hit - ask,
                "brier_mid": (hit - mid) ** 2,
                "is_game_line": leg_type in ("game_total", "game_team"),
                "is_player_yes": leg_type == "player_yes",
                "prot_tag": "", "prot_tag_status": "TAG_UNVERIFIED",
                "protected_picks_enabled": True,
            }
            rows.append(row)
    meta = {"path": str(path), "sha256": digest, "raw_rows": raw_n,
            "kept_rows": len(rows), "excluded": excluded,
            "total_excluded": sum(excluded.values())}
    return rows, meta


def class_of(row: dict) -> str:
    if row["sport"] == "NCAAB":
        return "NCAAB"
    if row["is_player_yes"]:
        return "PROT_YES_SUB96_PROXY"
    if row["leg_type"] == "player_no":
        return "PLAYER_NO_CEIL"
    if row["is_game_line"]:
        return "GAME_YES" if row["side"] == "yes" else "GAME_NO"
    return row["leg_type"]


def _mean(vals: Sequence[float]) -> float:
    return sum(vals) / len(vals) if vals else float("nan")


def cluster_se(rows: Sequence[dict], value_fn: Callable[[dict], float],
               key_fn: Callable[[dict], str]) -> float | None:
    n = len(rows)
    if n == 0:
        return None
    vals = [value_fn(r) for r in rows]
    mean = sum(vals) / n
    sums: dict[str, float] = defaultdict(float)
    for row, value in zip(rows, vals):
        sums[key_fn(row)] += value - mean
    g = len(sums)
    if g <= 1:
        return 0.0
    variance = (g / (g - 1)) * sum(s * s for s in sums.values()) / (n * n)
    return math.sqrt(max(variance, 0.0))


def summarize(rows: Sequence[dict]) -> dict:
    n = len(rows)
    if n == 0:
        return {"n": 0, "games": 0, "dates": 0}
    hit = _mean([r["outcome_hit"] for r in rows])
    ask = _mean([r["ask"] for r in rows])
    profit = _mean([r["profit"] for r in rows])
    se_hg = cluster_se(rows, lambda r: r["outcome_hit"], lambda r: r["game"])
    se_hd = cluster_se(rows, lambda r: r["outcome_hit"], lambda r: r["date"])
    se_pg = cluster_se(rows, lambda r: r["profit"], lambda r: r["game"])
    se_pd = cluster_se(rows, lambda r: r["profit"], lambda r: r["date"])
    se_pm = max(se_pg, se_pd)
    return {
        "n": n, "games": len({r["game"] for r in rows}), "dates": len({r["date"] for r in rows}),
        "hit": hit, "mean_ask": ask, "gap": hit - ask,
        "brier": _mean([r["brier_mid"] for r in rows]),
        "profit": profit, "roi": profit / ask,
        "se_hit_game": se_hg, "se_hit_date": se_hd, "se_hit_max": max(se_hg, se_hd),
        "se_profit_game": se_pg, "se_profit_date": se_pd, "se_profit_max": se_pm,
        "t_profit": profit / se_pm if se_pm > 1e-12 else None,
    }


def counterfactual(base_rows: Sequence[dict], variant_rows: Sequence[dict]) -> dict:
    base_ids = {r["row_uid"] for r in base_rows}
    var_ids = {r["row_uid"] for r in variant_rows}
    removed = base_rows_by_id = [r for r in base_rows if r["row_uid"] not in var_ids]
    misses_removed = sum(1 for r in removed if r["outcome_hit"] == 0)
    winners_lost = sum(1 for r in removed if r["outcome_hit"] == 1)
    base_hit = _mean([r["outcome_hit"] for r in base_rows]) if base_rows else float("nan")
    var_hit = _mean([r["outcome_hit"] for r in variant_rows]) if variant_rows else float("nan")
    return {
        "base_n": len(base_rows),
        "variant_n": len(variant_rows),
        "misses_removed": misses_removed,
        "winners_lost": winners_lost,
        "net_hits": misses_removed - winners_lost,
        "hit_delta": (var_hit - base_hit) if base_rows and variant_rows else None,
    }


def select_fix(rows: Sequence[dict]) -> dict:
    out = {}
    for sport in CORE_SPORTS:
        base_train = [r for r in rows if r["sport"] == sport and r["split"] == "train" and base_all(r)]
        min_n = max(30, math.ceil(0.05 * len(base_train))) if base_train else 30
        cands = []
        for vid, spec in VARIANT_BY_ID.items():
            if not spec["selectable"]:
                continue
            sub = [r for r in base_train if passes_variant(r, vid)]
            if len(sub) < min_n:
                continue
            cf = counterfactual(base_train, sub)
            s = summarize(sub)
            if cf["hit_delta"] is None or cf["hit_delta"] <= 0:
                continue
            cands.append((cf["hit_delta"], s["hit"], -s["brier"], cf["net_hits"], len(sub), vid))
        if cands:
            cands.sort(reverse=True)
            hit_delta, hit, _, net, n, vid = cands[0]
            out[sport] = {"variant": vid, "fallback": False,
                          "reason": f"training-only hit_rate_delta={hit_delta:+.4f}, hit={hit:.4f}, net_hits={net:+d}, n={n} (min_n={min_n})",
                          "min_train_n": min_n, "base_train_n": len(base_train)}
        else:
            out[sport] = {"variant": "VETO_PLAYER_YES", "fallback": True,
                          "reason": f"pre-specified fallback VETO_PLAYER_YES: no selectable fix met min_n={min_n} on {len(base_train)} base train rows",
                          "min_train_n": min_n, "base_train_n": len(base_train)}
    return out


def ledger_rows(rows: Sequence[dict], selections: dict) -> list[dict]:
    out = []
    for sport in CORE_SPORTS:
        selected = selections[sport]["variant"]
        sport_rows = [r for r in rows if r["sport"] == sport]
        for vid, spec in VARIANT_BY_ID.items():
            rec = {"sport": sport, "variant": vid, "family": spec["family"],
                   "selected": int(vid == selected)}
            for split in ("train", "test", "holdout"):
                base = [r for r in sport_rows if r["split"] == split and base_all(r)]
                sub = [r for r in base if passes_variant(r, vid)]
                s = summarize(sub)
                cf = counterfactual(base, sub)
                t = s.get("t_profit")
                vals = {
                    "n": s["n"],
                    "hit": f"{s['hit']:.4f}" if s["n"] else "",
                    "ask": f"{s['mean_ask']:.4f}" if s["n"] else "",
                    "gap": f"{s['gap']:+.4f}" if s["n"] else "",
                    "brier": f"{s['brier']:.4f}" if s["n"] else "",
                    "profit": f"{s['profit']:+.4f}" if s["n"] else "",
                    "se_max": f"{s['se_profit_max']:.4f}" if s["n"] else "",
                    "t_profit": ("n/a" if t is None else f"{t:+.2f}") if s["n"] else "",
                    "misses_removed": cf["misses_removed"],
                    "winners_lost": cf["winners_lost"],
                    "net_hits": cf["net_hits"],
                    "hit_delta": "" if cf["hit_delta"] is None else f"{cf['hit_delta']:+.4f}",
                }
                for key, val in vals.items():
                    rec[f"{split}_{key}"] = val
            out.append(rec)
    return out


def write_ledger(path: Path, rows: Sequence[dict]) -> None:
    fields = ["sport", "variant", "family", "selected"]
    for split in ("train", "test", "holdout"):
        fields += [f"{split}_{k}" for k in (
            "n", "hit", "ask", "gap", "brier", "profit", "se_max", "t_profit",
            "misses_removed", "winners_lost", "net_hits", "hit_delta",
        )]
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def fit_class_haircuts(rows: Sequence[dict]) -> dict:
    """Fit per-sport per-class haircuts on training rows only (k=50)."""
    grouped: dict[str, dict[str, list[dict]]] = defaultdict(lambda: defaultdict(list))
    for r in rows:
        if r["split"] == "train" and base_all(r):
            grouped[r["sport"]][class_of(r)].append(r)
    out: dict[str, dict[str, dict]] = {}
    for sport in CORE_SPORTS:
        out[sport] = {}
        for cls in sorted(grouped[sport]):
            rs = grouped[sport][cls]
            h = sum(r["outcome_hit"] - r["ask"] for r in rs) / (len(rs) + HAIRCUT_K)
            out[sport][cls] = {"n": len(rs), "h": h}
    return out


def calibrated_prob(ask: float, h: float) -> float:
    return min(max(ask + h, 0.01), 0.995)


def calibration_eval(rows: Sequence[dict], haircuts: dict) -> list[dict]:
    out = []
    for sport in CORE_SPORTS:
        for split in ("train", "test", "holdout"):
            base = [r for r in rows if r["sport"] == sport and r["split"] == split and base_all(r)]
            if not base:
                out.append({"sport": sport, "split": split, "n": 0})
                continue
            ask_brier = _mean([(r["outcome_hit"] - r["ask"]) ** 2 for r in base])
            cal_vals = []
            for r in base:
                h = haircuts[sport].get(class_of(r), {}).get("h", 0.0)
                cal_vals.append(calibrated_prob(r["ask"], h))
            cal_brier = _mean([(r["outcome_hit"] - p) ** 2 for r, p in zip(base, cal_vals)])
            out.append({
                "sport": sport, "split": split, "n": len(base),
                "hit": _mean([r["outcome_hit"] for r in base]),
                "mean_ask": _mean([r["ask"] for r in base]),
                "mean_cal": _mean(cal_vals),
                "brier_ask": ask_brier, "brier_cal": cal_brier,
                "delta_brier": cal_brier - ask_brier,
            })
    return out


def prot_proxy_bands(rows: Sequence[dict]) -> list[dict]:
    out = []
    bands = (("85-89", 0.85, 0.90), ("90-92", 0.90, 0.93), ("93-95", 0.93, 0.96))
    for sport in CORE_SPORTS:
        for split in ("train", "test", "holdout"):
            base = [r for r in rows if r["sport"] == sport and r["split"] == split and base_all(r) and r["is_player_yes"]]
            for label, lo, hi in bands:
                sub = [r for r in base if lo - 1e-12 <= r["ask"] < hi - 1e-12]
                if not sub:
                    continue
                out.append({
                    "sport": sport, "split": split, "band": label, "n": len(sub),
                    "hit": _mean([r["outcome_hit"] for r in sub]),
                    "ask": _mean([r["ask"] for r in sub]),
                    "gap": _mean([r["outcome_hit"] - r["ask"] for r in sub]),
                    "brier": _mean([r["brier_mid"] for r in sub]),
                })
    return out


def fill_efficiency(fill_multiple: float, asks: Sequence[float]) -> dict:
    if not asks:
        return {"ask_joint": 1.0, "eff": fill_multiple, "flags": [], "ev_ask_bound": fill_multiple - 1.0}
    ask_joint = math.prod(asks)
    eff = fill_multiple * ask_joint
    flags = []
    if eff < EFF_BLOCK:
        flags.append("EFF_BLOCK")
    elif eff < EFF_WARN:
        flags.append("EFF_WARN")
    return {"ask_joint": ask_joint, "eff": eff, "flags": flags, "ev_ask_bound": eff - 1.0}


def dominated_rungs(rungs: Sequence[dict]) -> list[dict]:
    """rungs: [{'tag','legs','fill_multiple'}]; dominated if sibling <= legs and >= multiple."""
    out = []
    for r in rungs:
        for other in rungs:
            if other["tag"] == r["tag"]:
                continue
            no_more_legs = other["legs"] <= r["legs"]
            at_least_mult = other["fill_multiple"] >= r["fill_multiple"]
            strictly = other["legs"] < r["legs"] or other["fill_multiple"] > r["fill_multiple"]
            if no_more_legs and at_least_mult and strictly:
                out.append({"tag": r["tag"], "by": other["tag"]})
                break
    return out


def wave_features(rungs: Sequence[dict]) -> dict:
    """rungs: [{'tag','stake_usd','legs':[{'ticker','ask'}]}]; shared + SPOF + ceiling."""
    if not rungs:
        return {"unique_legs": 0, "legs_on_all": 0, "wave_ceiling_ask": 0.0,
                "single_points_of_failure": [], "dominated_rungs": []}
    leg_sets = []
    leg_ask = {}
    for r in rungs:
        s = set()
        for leg in r.get("legs", []):
            ticker = leg["ticker"]
            s.add(ticker)
            leg_ask[ticker] = leg["ask"]
        leg_sets.append(s)
    all_shared = set.intersection(*leg_sets) if leg_sets else set()
    ceiling = math.prod(leg_ask[t] for t in all_shared) if all_shared else 0.0
    total_stake = sum(r.get("stake_usd", 0.0) for r in rungs)
    spof = []
    for ticker in sorted(leg_ask):
        ask = leg_ask[ticker]
        if ask >= SPOF_ASK:
            continue
        usd_killed = sum(r.get("stake_usd", 0.0) for r, s in zip(rungs, leg_sets) if ticker in s)
        if total_stake > 0 and usd_killed >= SPOF_STAKE_SHARE * total_stake:
            spof.append({"leg": ticker, "ask": ask, "usd_killed": usd_killed})
    spof.sort(key=lambda x: x["usd_killed"], reverse=True)
    return {"unique_legs": len(leg_ask), "legs_on_all": len(all_shared),
            "wave_ceiling_ask": ceiling, "single_points_of_failure": spof,
            "dominated_rungs": dominated_rungs(rungs)}


def parse_ts(value: str) -> dt.datetime:
    text = value.strip().replace("Z", "+00:00")
    parsed = dt.datetime.fromisoformat(text)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=dt.timezone(dt.timedelta(hours=-8)))
    return parsed


def start_guard(start_utc: str, fill_ts: str) -> dict:
    lead = math.floor((parse_ts(start_utc) - parse_ts(fill_ts)).total_seconds() / 60.0)
    if lead < 0:
        return {"lead_min": lead, "flag": "STARTED_BEFORE_FILL", "veto": True}
    if lead < START_GUARD_MIN:
        return {"lead_min": lead, "flag": "START_GUARD", "veto": False}
    return {"lead_min": lead, "flag": None, "veto": False}


def held_ticket_won(leg_results: Sequence[bool]) -> bool:
    return bool(leg_results) and all(bool(x) for x in leg_results)


def lint_dabble_slip(legs: Sequence[dict], game_cap: int = 3) -> list[str]:
    errors = []
    if len(legs) != DABBLE_LEGS:
        errors.append(f"LEG_COUNT_{len(legs)}_NOT_16")
    per_game = defaultdict(int)
    for leg in legs:
        sport = leg.get("sport", "").upper()
        if sport not in CORE_SPORTS:
            errors.append(f"NON_CORE_SPORT:{sport}")
        if sport == "NCAAB":
            errors.append(f"NCAAB_LEG:{leg.get('ticker', '?')}")
        if leg.get("leg_type") == "player_no":
            errors.append(f"PLAYER_NO_CEIL_WARN:{leg.get('ticker', '?')}")
        if leg.get("undisclosed_prot_yes"):
            errors.append(f"UNVERIFIED_PROT_YES:{leg.get('ticker', '?')}")
        per_game[leg.get("game", "")] += 1
    for game, count in sorted(per_game.items()):
        if count > game_cap:
            errors.append(f"GAME_CAP:{game}:{count}")
    return errors


def _table(headers: Sequence[str], rows: Sequence[Sequence[object]]) -> list[str]:
    out = ["| " + " | ".join(headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
    out += ["| " + " | ".join(str(x) for x in row) + " |" for row in rows]
    return out


def _ft(t: float | None) -> str:
    return "n/a" if t is None else f"{t:+.2f}"


def build_report(rows: Sequence[dict], meta: dict, selections: dict,
                 ledger: Sequence[dict] | None = None) -> str:
    if ledger is None:
        ledger = ledger_rows(rows, selections)
    base_rows = [r for r in rows if base_all(r)]
    base_analysis = summarize(base_rows)
    L: list[str] = [
        "Historical results can only KILL an idea or NOMINATE it for a forward paper test. Nothing goes live without Blaine's approval.",
        "",
        "# CLA-834 - Failure-mode and post-mortem review: follow-through on CLA-798 (pass 3)",
        "",
        "Research/spec/prototype only. No bets, RFQs, database access, production edits, commits or pushes. Auto cash-out stays locked OFF. Stakes are plainly in dollars. All historical results are sport-isolated; no real out-of-sample edge is claimed.",
        "",
        "## 0. Bottom line",
        "",
        f"- **Data:** full public Kalshi 85-95 pregame export, SHA-256 verified (`{meta['sha256']}`); {meta['raw_rows']:,} raw rows, {meta['kept_rows']:,} kept, {meta['total_excluded']} excluded. No fallback. MLB has 0 rows. No SQLite/database, network, recorder or live model was touched.",
        f"- **Diagnostic baseline (not a live gate):** {base_analysis['n']:,} rows pass `BASE_ALL` (ask 0.85-0.95, spread<=0.04, quote>=2m): hit {base_analysis['hit']:.4f}, mean ask {base_analysis['mean_ask']:.4f}, gap {base_analysis['gap']:+.4f}, Brier(mid) {base_analysis['brier']:.4f}, mean profit {base_analysis['profit']:+.4f} per $1 after fee. All `player_yes` rows are `TAG_UNVERIFIED` proxies for the `*PROT` under-96 problem; production still vetoes unverified YES player props.",
        "- **No promotion.** The counterfactual fixes below are training-selected shadow candidates; no finite test/holdout evidence reaches the +3 promotion bar and nothing goes live without Blaine's approval. The public export lacks *PROT/protected-picks, fill multiple/payout, wave/rung, start time, and settled-sale labels, so CLA-798 structural failure modes are prototype-checked, not reconstructed.",
        "- **Two-sided counterfactual finding:** every veto/floor trade removes misses but also gives up winners. The report shows both sides explicitly per sport and split; hit-rate gains can come from shrinking the denominator, so net hits and winners lost are reported alongside hit delta. No cherry-picked fix is promoted.",
        "- **Progress toward 75%+ main-line / near-perfect alt lines:** baseline hit is above 75% only because these are high-ask favorite legs (mean ask ~0.90); this is quote calibration, not a 75%+ model main-line accuracy proof, and near-perfect alt lines are not demonstrated. No predictive edge is established.",
        "",
        "## 1. Data audit and strict sport isolation",
        "",
        "Every kept ticker begins with its sport prefix (NBA `KXNBA`, NFL `KXNFL`, NHL `KXNHL`, NCAAB `KXNCAAM`, NCAAF `KXNCAAF`, MLB `KXMLB`). Splits: train <=2026-09-30, test 2026-10-01..2026-11-30, holdout 2026-12-01..2026-12-26. No row overlaps a later split; no cross-sport fitting, calibration, ranking, pooling or backtest.",
        "",
    ]
    L += _table(["Check", "Result"], [
        ["Raw rows / kept", f"{meta['raw_rows']:,} / {meta['kept_rows']:,}"],
        ["Non-core sport excluded", meta["excluded"]["non_core_sport"]],
        ["Date > 2026-12-26 excluded", meta["excluded"]["post_cutoff"]],
        ["Ticker/sport mismatch excluded", meta["excluded"]["ticker_sport_mismatch"]],
        ["Ask outside 0.85-0.95 excluded", meta["excluded"]["ask_outside_85_95"]],
        ["Row-level *PROT tags present", "0 (column absent; TAG_UNVERIFIED)"],
    ])
    prof = []
    for sport in CORE_SPORTS:
        rs = [r for r in rows if r["sport"] == sport]
        bs = [r for r in rs if base_all(r)]
        prof.append([sport, len(rs), len(bs),
                     len([r for r in bs if r["split"] == "train"]),
                     len([r for r in bs if r["split"] == "test"]),
                     len([r for r in bs if r["split"] == "holdout"]),
                     len({r["game"] for r in bs}), len({r["date"] for r in bs})])
    L += ["", ]
    L += _table(["Sport", "Rows", "Base rows", "Train", "Test", "Holdout", "Games", "Dates"], prof)
    L += [
        "",
        "**Split-composition finding:** NBA and NHL have 0 train rows; NFL train/test are player props while NFL holdout is game lines; NCAAF has 0 holdout; MLB has 0 rows. All findings are per sport; no cross-sport pooling is used.",
        "",
        "## 2. Features, classes, outcome math and diagnostic baseline",
        "",
        "- `ask`, `bid`, `mid=(bid+ask)/2`, `spread=ask-bid`; `leg_type` in game_total/game_team/player_no/player_yes; `side` yes/no; `qb=quote_minutes_before_start`.",
        "- `fee = 0.07*ask*(1-ask)`; `profit = outcome_hit - ask - fee`; `gap = hit - ask`; `Brier(mid)=mean((hit-mid)^2)`; fees are never multiplied by 100.",
        "- Classes for the CLA-798 haircut diagnostic (fit per sport only): NCAAB all rows -> `NCAAB`; otherwise `player_yes` -> `PROT_YES_SUB96_PROXY` (all 85-95, tag unverified); `player_no` -> `PLAYER_NO_CEIL`; game lines -> `GAME_YES`/`GAME_NO`.",
        "- `hp_c = sum(y-ask)/(n+50)` fit on training rows only per sport and class; `cal_p = clip(ask + hp_c, 0.01, 0.995)`. Clustered SE uses `sqrt((G/(G-1))*sum_g(S_g-n_g*m)^2/n^2)` over games and dates; `SE_max` is the larger.",
        "",
        "### Baseline by sport and split",
        "",
    ]
    base_tbl = []
    for sport in CORE_SPORTS:
        for split in ("train", "test", "holdout"):
            sub = [r for r in rows if r["sport"] == sport and r["split"] == split and base_all(r)]
            s = summarize(sub)
            if s["n"] == 0:
                base_tbl.append([sport, split, 0, "-", "-", "-", "-", "-", "-", "-", "-"])
            else:
                base_tbl.append([sport, split, s["n"], s["games"], s["dates"],
                                 f"{s['hit']:.4f}", f"{s['mean_ask']:.4f}", f"{s['gap']:+.4f}",
                                 f"{s['brier']:.4f}", f"{s['profit']:+.4f}",
                                 f"{s['se_profit_max']:.4f}", _ft(s["t_profit"])])
    L += _table(["Sport", "Split", "n", "Games", "Dates", "Hit", "Ask", "Gap", "Brier", "Profit", "SE_profit_max", "t_profit"], base_tbl)
    L += [
        "",
        "## 3. Failure-mode review: protected proxies, player ceilings and start lead",
        "",
        "**PROT_YES_SUB96 proxy ask bands (all player_yes rows; exact *PROT is unavailable and all asks <=0.95):**",
        "",
    ]
    bands = prot_proxy_bands(rows)
    band_rows = []
    for rec in bands:
        if rec["split"] in ("test", "holdout"):
            band_rows.append([rec["sport"], rec["split"], rec["band"], rec["n"],
                              f"{rec['hit']:.4f}", f"{rec['ask']:.4f}", f"{rec['gap']:+.4f}", f"{rec['brier']:.4f}"])
    L += _table(["Sport", "Split", "Ask band", "n", "Hit", "Ask", "Gap", "Brier"], band_rows) if band_rows else ["No player_yes test/holdout rows."]
    L += [
        "",
        "Read this as a proxy failure-mode check, not a *PROT verdict: the public export has no *PROT tag, no 96c+ rows, and no sub-80c rows (min ask 0.85); CLA-798's sub-80 warning and 96c+ anchor evidence remain prior-report findings to test on tagged data. Player NO ceilings are shown in the class-haircut table; the standing live trap ban remains.",
        "",
        "**Quote-lead start guard proxy:** `qb<15` versus `qb>=15` is a proxy because the export has lead time, not start/fill timestamps. `QUOTE15` rejects short-lead legs; `START_GUARD` in the prototype flags `0<=lead<15m` and vetoes `lead<0` when actual `start_utc` and `fill_ts` are supplied (worked example §6).",
        "",
        "## 4. Two-sided counterfactuals: misses removed versus winners lost",
        "",
        "For every variant: `misses_removed` = baseline misses rejected; `winners_lost` = baseline winners rejected; `net_hits` = misses_removed - winners_lost; `hit_delta` = variant hit rate - baseline hit rate. A hit-rate rise is not automatically a win: the denominator shrinks. Ledger records every variant per sport and split.",
        "",
    ]
    cf_rows = []
    for sport in CORE_SPORTS:
        vid = selections[sport]["variant"]
        for split in ("train", "test", "holdout"):
            base = [r for r in rows if r["sport"] == sport and r["split"] == split and base_all(r)]
            sub = [r for r in base if passes_variant(r, vid)]
            b = summarize(base)
            s = summarize(sub)
            cf = counterfactual(base, sub)
            if s["n"] == 0:
                cf_rows.append([sport, split, vid, 0, "-", cf["misses_removed"], cf["winners_lost"], cf["net_hits"], "-", "-"])
            else:
                cf_rows.append([sport, split, vid, s["n"], f"{s['hit']:.4f}", cf["misses_removed"],
                                cf["winners_lost"], cf["net_hits"],
                                "" if cf["hit_delta"] is None else f"{cf['hit_delta']:+.4f}",
                                f"{s['profit']:+.4f}"])
    L += _table(["Sport", "Split", "Selected fix", "n", "Hit", "Misses removed", "Winners lost", "Net hits", "Hit delta", "Profit"], cf_rows)
    L += [
        "",
        "Selection rule (training only): eligible variants need train support >=max(30, 5% of that sport's baseline train rows) and positive train hit delta; choose highest train hit delta, tie-break higher hit, lower Brier, larger net hits/n. If none qualifies (or zero train rows), fallback is pre-specified `VETO_PLAYER_YES` (the CLA-798 under-96 protected proxy failure). NBA/NHL/MLB use the fallback. No test/holdout outcome enters selection.",
        "",
        "**Full ledger:** 16 variants x 6 sports = 96 rows in `variant_ledger.csv`. The variants span protected proxies, player ceilings, ask floors 90/93/95, spread caps 2/3c, quote lead 15/30m, and four combined fixes. The counterfactual table is the place to see both sides: a fix that looks good on hit rate but loses more winners than misses is explicitly identified by negative `net_hits`.",
        "",
        "## 5. Per-sport class-haircut walk-forward diagnostic (CLA-798 §4.2)",
        "",
        "Haircuts are fit per sport and class on training rows only with k=50; no cross-sport pooling. `cal_p` is clipped to [0.01,0.995]. Brier is compared on every split.",
        "",
    ]
    haircuts = fit_class_haircuts(rows)
    hrows = []
    for sport in CORE_SPORTS:
        for cls, rec in haircuts[sport].items():
            hrows.append([sport, cls, rec["n"], f"{rec['h']:+.4f}"])
    L += _table(["Sport", "Class", "Train n", "Haircut h"], hrows) if hrows else ["No train haircuts."]
    L += ["", ]
    ce = calibration_eval(rows, haircuts)
    cerows = []
    for rec in ce:
        if rec.get("n", 0) == 0:
            cerows.append([rec["sport"], rec["split"], 0, "-", "-", "-", "-", "-", "-"])
        else:
            cerows.append([rec["sport"], rec["split"], rec["n"], f"{rec['hit']:.4f}",
                           f"{rec['mean_ask']:.4f}", f"{rec['mean_cal']:.4f}",
                           f"{rec['brier_ask']:.4f}", f"{rec['brier_cal']:.4f}",
                           f"{rec['delta_brier']:+.4f}"])
    L += _table(["Sport", "Split", "n", "Hit", "Mean ask", "Mean cal_p", "Brier ask", "Brier cal_p", "Delta cal-ask"], cerows)
    L += [
        "",
        "Reading: the haircut is a small calibration correction, not a rescue; negative delta means cal_p improves Brier. With one dense class or no train rows (NBA/NHL/MLB), cal_p equals ask. This is a shadow diagnostic only; no class haircut is promoted.",
        "",
        "## 6. Structural CLA-798 failure modes: prototype checks and worked examples",
        "",
        "The public export has no fills, rungs, waves, start timestamps or sale labels, so these are exact prototype functions unit-tested on synthetic inputs and specified as shadow gates, not claimed as historical reconstruction:",
        "",
        "- **Fill efficiency:** `ask_joint=prod(ask)`, `eff=fill_multiple*ask_joint`, `ev_ask_bound=eff-1`; `<0.50` -> `EFF_BLOCK`, `<0.75` -> `EFF_WARN`. Worked example: ten legs each ask 0.97 -> ask_joint 0.7374; fill multiple 1.00 -> eff 0.7374 (`EFF_WARN`, EV ceiling -26.3%); fill multiple 0.50 -> eff 0.3687 (`EFF_BLOCK`, EV ceiling -63.1%).",
        "- **Dominated rungs:** rung A is dominated if a sibling has <= legs and >= fill multiple with one strict. Worked example: rungs W_100X(11 legs, 100x), W_250X(13, 250x), W_500X(15, 148x) -> W_500X dominated by W_250X. Prototype `dominated_rungs` returns this list; never promote a dominated rung.",
        "- **Wave ceiling and single points of failure:** `wave_ceiling_ask=prod(shared legs on all rungs)`; a SPOF leg has ask<0.80 and sits on >=50% of wave stake. Worked example: three rungs share 11 legs, ten at 0.97 and one at 0.66 -> ceiling `0.97^10*0.66 = 0.4738`; the 0.66 leg is SPOF and kills all three stakes; builder switches player at the same tier, never tighter rung.",
        "- **Start guard:** `lead_min=floor((start_utc-fill_ts)/60)`. `lead<0` -> `STARTED_BEFORE_FILL` (veto); `0<=lead<15` -> `START_GUARD` (warn). Worked example: fill 12:35 PT (20:35Z), start 20:40Z -> lead 5, `START_GUARD`; start 20:30Z -> lead -6, `STARTED_BEFORE_FILL`. This reproduces the CLA-798 OKC@HOU timing example.",
        "- **Held-ticket label fix:** `held_ticket_won(results) = all(results)`; a sale price or `ticket_won` flag never overrides a missed leg. Worked example: 44/45 legs hit -> held false even if sold for $99.74; 10/10 -> true. Post-mortem uses held-to-settlement legs only.",
        "- **Dabble 16 lint:** exactly 16 legs; NCAAB, non-core sports, unverified/protected YES issues and game caps are reported; game cap is a parameter (default 3) not a tested value. Fewer than 16 returns `LEG_COUNT_15_NOT_16`, never pads.",
        "",
        "## 7. Pre-bet/post-mortem prototype and shadow schema",
        "",
        "**Pre-bet:** compute `eff`, `EFF_WARN/EFF_BLOCK`, dominated rungs, wave ceiling, SPOF list, class haircut/cal_p, and start guard on the dry-run candidate before acceptance. A SPOF or capped safer rung switches to a different player at the same tier; never a tighter rung. **Post-mortem:** count unique legs once, use held-to-settlement labels (not sale flags), split by sport, class, action, and failure reason; report hit, ask, calibration gap, Brier, mean profit after fee, n, game/date clustered SE and the larger SE; never pool sports.",
        "",
        "```text",
        "cla834.leg.v1: schema, snapshot_utc, sport, game, ticker, side, leg_type, class, ask, bid, mid, spread, quote_minutes_before_start, start_utc, fill_ts, lead_min, cal_p, haircut_h, flags[], veto, ticket_tag",
        "cla834.ticket.v1: schema, snapshot_utc, ticket_tag, wave, sport, n_legs, stake_usd, payout_usd, fill_multiple, ask_joint, cal_joint, eff, eff_flags[], ev_ask_bound, start_flags[], n_veto_legs, held_won, leg_results[]",
        "cla834.wave.v1: schema, snapshot_utc, wave, sport, rungs[], stake_usd, unique_legs, legs_on_all, wave_ceiling_ask, dominated_rungs[], single_points_of_failure[], top_kill_legs[]",
        "```",
        "",
        "**Pseudocode:**",
        "",
        "```text",
        "for candidate in dry_run:  # pre-bet",
        "    t = ticket_features(candidate)  # ask_joint, eff, ev_ask_bound, start_guard, cal_p",
        "    if any leg.veto: mark REBUILD",
        "    if EFF_BLOCK in eff_flags: mark REQUOTE_OR_SKIP",
        "    if any leg.flag in (START_GUARD, STARTED_BEFORE_FILL): START_GUARD / veto",
        "for wave in waves:",
        "    for spof in wave.single_points_of_failure: builder.swap_player_same_tier(spof)",
        "    for rung in wave.dominated_rungs: drop_or_requote(rung)",
        "post_mortem: unique legs; held_won = all(leg_results); score by sport/class/action; report n, hit, ask, gap, Brier, profit, SE_max",
        "```",
        "",
        "## 8. Promotion criteria, risks and recommended next tests",
        "",
        "- **Promotion bar:** forward walk-forward t>=3 on a pre-registered metric with larger game/date clustered SE, one untouched holdout, every variant counted, Blaine's approval. Current status: **0 promotions**; `PROMOTION_STATUS = NONE`.",
        "- **Process gates:** exact *PROT on every YES player prop; Protected Picks enabled; Dabble exactly 16 legs; same-tier player switch when a safer rung is capped; no live placement path in this prototype.",
        "- **Risks:** (1) Public export has no *PROT, fill/payout/rung/wave, start timestamps or sale labels; structural gates are prototype-tested only. (2) All player_yes rows are below 96c and untagged, so the protected failure mode is represented only by a proxy. (3) Train/test composition shifts by sport and NBA/NHL/MLB have no training rows; fallback selection is not fitted. (4) Hit-rate counterfactuals can improve by discarding volume while losing winners; always report misses_removed, winners_lost and net_hits together. (5) Fill efficiency is an arithmetic EV ceiling only when asks are >= true p and legs independent; correlation can worsen it.",
        "",
        "**Recommended next tests:** (T1) join the safety export to real fills/rungs/waves and reproduce fill-eff, dominated-rung and wave-ceiling flags on the next 10 slates. (T2) forward paper-log `cla834.*` shadow records and verify SPOF/eff flags against held-to-settlement outcomes with t>=3. (T3) collect tagged *PROT YES rows at 96c+ and below 96/80c per sport; test the sub-80 warning and 96c floor before any veto loosens. (T4) measure actual start-source error against ESPN/Odds commence and replace the 15-minute placeholder. (T5) run per-sport class-haircut walk-forward on real ticket legs once tag/status fields exist; require t>=3 and no cross-sport pooling. (T6) audit Dabble 16-leg slips with `lint_dabble_slip` on real Dabble legs and test exact-16/game-cap behavior. (T7) post-mortem freeze any class/sport calibration cell whose residual exceeds 2pp for two consecutive weeks.",
        "",
        "## 9. Limitations",
        "",
        "- All historical metrics are from the public Kalshi 85-95 pregame export; no real market data beyond it, no database, no network. Synthetic prototype tests are not historical findings. No real out-of-sample edge, no 75%+ model accuracy proof and no near-perfect alt-line claim are made.",
        "- `BASE_ALL` is a diagnostic panel, not a live ticket gate: it includes untagged player_yes proxy rows and omits the 96c+ anchor band, so it cannot authorize live selection. Live rules still require Protected Picks, exact *PROT, core-6, dollar stakes, dates <=2026-12-26 and no live placement.",
        "",
    ]
    return "\n".join(L) + "\n"


def main() -> int:
    rows, meta = load_dataset()
    selections = select_fix(rows)
    out_dir = Path(__file__).resolve().parent
    ledger = ledger_rows(rows, selections)
    write_ledger(out_dir / "variant_ledger.csv", ledger)
    (out_dir / "report.md").write_text(build_report(rows, meta, selections, ledger), encoding="utf-8", newline="\n")
    print("DATA", meta["path"], meta["sha256"], f"rows={meta['kept_rows']}", f"excluded={meta['total_excluded']}")
    base = [r for r in rows if base_all(r)]
    print("BASE", summarize(base))
    for sport in CORE_SPORTS:
        sel = selections[sport]
        print(f"{sport}: selected={sel['variant']} fallback={sel['fallback']} reason={sel['reason']}")
        base_train = [r for r in rows if r["sport"] == sport and r["split"] == "train" and base_all(r)]
        print(f"  base_train_n={len(base_train)}")
    print("HAIRCUTS", fit_class_haircuts(rows))
    print("WROTE", out_dir / "report.md", out_dir / "variant_ledger.csv")
    for name in ("analyze.py", "test_analyze.py", "report.md", "variant_ledger.csv"):
        path = out_dir / name
        if path.exists():
            blob = path.read_bytes()
            print("FILE", name, "bytes", len(blob), "sha256", hashlib.sha256(blob).hexdigest(), "crlf", blob.count(b"\r\n"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
