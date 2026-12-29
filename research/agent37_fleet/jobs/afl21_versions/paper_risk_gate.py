#!/usr/bin/env python3
"""Standalone, read-only, paper-only pre-placement risk gate (AFL-21).

This module never connects to trading services and never writes files.
The frozen mode reproduces AFL-19. AFL-20 compatibility modes reproduce the
saved AFL-20 slate-cap policies. The combined mode adds the AFL-21 controls.
"""
from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import json
import math
from dataclasses import dataclass, asdict
from pathlib import Path

CUTOFF = "2026-12-26"
CORE = {"NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"}
DYNAMIC = (
    "injury_return", "shrinking_minutes", "missed_>=2_of_last_10",
    "volatile_minutes", "low_minutes_floor", "repeated_low_minutes",
    "foul_trouble", "three_in_four", "four_in_six", "away_b2b",
    "floor_below_threshold", "injury_listed",
)


def num(v):
    try:
        if v is None:
            return math.nan
        return float(v)
    except (TypeError, ValueError):
        return math.nan


def finite(v):
    return math.isfinite(num(v))


def missing(v):
    if v is None:
        return True
    if isinstance(v, float) and math.isnan(v):
        return True
    return type(v).__name__ in ("NAType", "NaTType")


def truth(v):
    if missing(v):
        return False
    if isinstance(v, str):
        return v.strip().lower() in ("true", "1", "yes")
    return bool(v)


def text(v):
    return "" if missing(v) else str(v)


@dataclass(frozen=True)
class Config:
    name: str = "combined_25x"
    frozen_gate: bool = True
    pregame_only: bool = True
    max_bid_ask: float | None = 0.03
    reject_unknown_liquidity: bool = False
    fixed_volatile_minutes: bool = True
    max_tickets_per_game: int | None = 2
    max_tickets_per_leg: int | None = None
    max_legs: int | None = None
    max_multiplier: float | None = 25.0

    def __post_init__(self):
        if self.max_multiplier is not None and not (self.max_multiplier > 0):
            raise ValueError("max_multiplier must be positive")


def compatibility_configs():
    """Exact AFL-20 policies, with no additional AFL-21 restrictions."""
    caps = [("leg1", dict(max_tickets_per_leg=1)), ("leg2", dict(max_tickets_per_leg=2)),
            ("game2", dict(max_tickets_per_game=2)), ("game3", dict(max_tickets_per_game=3)),
            ("legs4", dict(max_legs=4)), ("legs6", dict(max_legs=6)), ("legs8", dict(max_legs=8)),
            ("mult10", dict(max_multiplier=10.0)), ("mult25", dict(max_multiplier=25.0)),
            ("mult50", dict(max_multiplier=50.0))]

    def make(name, gate=False, **kw):
        base = dict(pregame_only=False, max_bid_ask=None, fixed_volatile_minutes=False,
                    max_tickets_per_game=None, max_multiplier=None)
        base.update(kw)
        return Config(name=name, frozen_gate=gate, **base)

    out = [make("baseline"), make("gate", True)]
    for name, kw in caps:
        out.append(make(name, False, **kw))
    for name, kw in caps:
        out.append(make("gate+" + name, True, **kw))
    for k in (1, 2):
        for name, kw in caps[4:]:
            merged = dict(kw)
            merged["max_tickets_per_leg"] = k
            out.append(make(f"gate+leg{k}+{name}", True, **merged))
    return {c.name: c for c in out}


def leg_flags(leg, chosen=()):
    """Return rule names for one leg using only pre-placement fields."""
    if not truth(leg.get("pregame")):
        return set()
    ask = num(leg.get("ask"))
    high = ask >= 0.80 - 1e-12
    kind = text(leg.get("leg_type"))
    prop = kind in ("player_yes", "player_no")
    py = high and kind == "player_yes"
    pp = high and prop
    sport = text(leg.get("sport"))
    f = {}
    f["adverse_sharp_steam"] = high and num(leg.get("steam")) <= -0.02 + 1e-12
    f["blowout"] = py and num(leg.get("pre_spread")) >= 10
    f["bench"] = py and num(leg.get("starter_rate10")) < 0.5
    f["back_to_back"] = py and num(leg.get("is_b2b")) == 1
    f["volatile_minutes"] = py and num(leg.get("minutes_cv_last_10")) >= 0.25

    low = {"NBA": 20.0, "NHL": 12.0, "NFL": 40.0}.get(sport, math.nan)
    scale = {"NBA": 3.0, "NHL": 2.0, "NFL": 10.0}.get(sport, math.nan)
    d = {
        "injury_return": py and num(leg.get("games_since_missed_game")) in (1, 2),
        "shrinking_minutes": py and num(leg.get("minutes_delta_5_vs_20")) <= -scale,
        "missed_>=2_of_last_10": pp and ask >= 0.85 - 1e-12 and num(leg.get("prior_10g_misses")) >= 2,
        "volatile_minutes": f["volatile_minutes"],
        "low_minutes_floor": py and num(leg.get("min_minutes_last_5")) < low,
        "repeated_low_minutes": py and num(leg.get("low_minute_games_last_10")) >= 3,
        "foul_trouble": py and sport == "NBA" and num(leg.get("pf_per_36_last_10")) >= 5,
        "three_in_four": py and num(leg.get("three_in_four")) == 1,
        "four_in_six": py and num(leg.get("four_in_six")) == 1,
        "away_b2b": py and num(leg.get("away_b2b")) == 1,
        "floor_below_threshold": py and num(leg.get("prop_threshold")) > num(leg.get("player_p10_last_10g")),
        "injury_listed": pp and num(leg.get("injury_listed")) == 1,
    }
    out = {k for k, v in f.items() if v}
    for k in chosen:
        if k not in d:
            raise ValueError(f"Unknown frozen daily flag: {k}")
        if d[k]:
            out.add("daily:" + k)
    return out


def check_cutoff(records):
    for r in records:
        for c in ("game_date", "date_min", "date_max", "placed_date", "eval_date", "history_date"):
            v = r.get(c)
            if not missing(v) and str(v)[:10] > CUTOFF:
                raise ValueError(f"Sealed date in {c}: {v}")


def replay(tickets, legs, daily_flags, config=Config()):
    """Replay tickets chronologically. Settlement fields are never read."""
    tickets = list(tickets)
    legs = list(legs)
    check_cutoff(tickets)
    check_cutoff(legs)
    by_ticket = collections.defaultdict(list)
    for leg in legs:
        if text(leg.get("sport")) not in CORE:
            raise ValueError(f"Unsupported sport: {leg.get('sport')}")
        by_ticket[text(leg["combo"])].append(leg)

    indexed = list(enumerate(tickets))
    ids = [text(t["combo"]) for t in tickets]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate ticket identifiers")

    def order(item):
        i, t = item
        pt = num(t.get("placed_t"))
        return (text(t.get("placed_date")), not math.isfinite(pt),
                pt if math.isfinite(pt) else 0.0, i)

    indexed.sort(key=order)
    game_counts = collections.Counter()
    leg_counts = collections.Counter()
    ticket_triggers = collections.Counter()
    leg_triggers = collections.Counter()
    first_triggers = collections.Counter()
    coverage = collections.Counter()
    decisions = []

    frozen_base = ("adverse_sharp_steam", "same_player", "blowout", "bench", "back_to_back")
    for _, t in indexed:
        c = text(t["combo"])
        ls = by_ticket.get(c, [])
        day = text(t.get("placed_date"))
        eval_date = text(t.get("eval_date")) or min(day, text(t.get("date_min")))
        chosen = tuple(daily_flags.get(eval_date, ()))
        counts = collections.Counter()
        seen_players = set()
        placed = num(t.get("placed_t"))

        for leg in ls:
            flags = leg_flags(leg, chosen)
            pre = truth(leg.get("pregame"))
            player = text(leg.get("player"))
            if pre and text(leg.get("leg_type")) in ("player_yes", "player_no") and player:
                key = (text(leg.get("sport")), text(leg.get("game_key")), player)
                if key in seen_players:
                    flags.add("same_player")
                seen_players.add(key)

            if config.pregame_only:
                live = not pre or truth(t.get("ticket_in_game"))
                tip = num(leg.get("tipoff"))
                quote = num(leg.get("t"))
                if math.isfinite(tip):
                    if math.isfinite(placed) and placed >= tip:
                        live = True
                    if math.isfinite(quote) and quote >= tip:
                        live = True
                if math.isfinite(placed) and math.isfinite(quote) and quote > placed + 1e-6:
                    counts["post_placement_information"] += 1
                if live:
                    flags.add("not_pregame")

            spread = num(leg.get("bid_ask_spread"))
            if math.isfinite(spread):
                if config.max_bid_ask is not None and (spread > config.max_bid_ask + 1e-9 or spread < -1e-9):
                    # Preserve AFL-19's liquidity scope: high-probability pregame legs.
                    if pre and num(leg.get("ask")) >= 0.80 - 1e-12:
                        flags.add("wide_bid_ask")
            else:
                coverage["legs_missing_bid_ask"] += 1
                if config.max_bid_ask is not None and config.reject_unknown_liquidity:
                    flags.add("unknown_bid_ask")

            for flag in flags:
                counts[flag] += 1

        active = collections.OrderedDict()
        if config.frozen_gate:
            for k in frozen_base:
                if counts[k]:
                    active[k] = counts[k]
            for k in sorted(counts):
                if k.startswith("daily:"):
                    active[k] = counts[k]
        if config.pregame_only:
            if not ls:
                active["missing_legs"] = 1
            for k in ("not_pregame", "post_placement_information"):
                if counts[k]:
                    active[k] = counts[k]
        if config.max_bid_ask is not None:
            for k in ("wide_bid_ask", "unknown_bid_ask"):
                if counts[k]:
                    active[k] = counts[k]
        if config.fixed_volatile_minutes and counts["volatile_minutes"]:
            active["volatile_minutes"] = counts["volatile_minutes"]

        if config.max_legs is not None:
            n = num(t.get("n_legs"))
            if not math.isfinite(n) or n > config.max_legs:
                active["max_legs"] = 1
        if config.max_multiplier is not None:
            m = num(t.get("posted_mult"))
            if not math.isfinite(m):
                active["missing_multiplier"] = 1
            elif m > config.max_multiplier:
                active["max_multiplier"] = 1

        games = {text(l.get("cluster_game")) if not missing(l.get("cluster_game"))
                 else text(l.get("sport")) + ":" + text(l.get("game_key")) for l in ls}
        contracts = {text(l.get("ticker")) + "|" + text(l.get("side")).lower() for l in ls}
        if config.max_tickets_per_game is not None or config.max_tickets_per_leg is not None:
            if not math.isfinite(placed) or not contracts:
                active["missing_exposure_time_or_legs"] = 1
            else:
                if config.max_tickets_per_leg is not None and any(
                        leg_counts[(day, x)] >= config.max_tickets_per_leg for x in contracts):
                    active["slate_leg_cap"] = 1
                if config.max_tickets_per_game is not None and any(
                        game_counts[(day, x)] >= config.max_tickets_per_game for x in games):
                    active["slate_game_cap"] = 1

        keep = not active
        for k, v in active.items():
            ticket_triggers[k] += 1
            leg_triggers[k] += v
        if active:
            first_triggers[next(iter(active))] += 1
        if keep:
            for x in contracts:
                leg_counts[(day, x)] += 1
            for x in games:
                game_counts[(day, x)] += 1
        sports = text(t.get("sports"))
        decisions.append(dict(combo=c, placed_date=day, keep=keep,
                              action="paper_keep" if keep else "paper_skip",
                              triggers=list(active), shadow="NCAAB" in sports.split(",")))

    payload = dict(paper_only=True, config=asdict(config), tickets=len(decisions),
                   retained=sum(d["keep"] for d in decisions),
                   skipped=sum(not d["keep"] for d in decisions),
                   ticket_trigger_counts=dict(sorted(ticket_triggers.items())),
                   leg_trigger_counts=dict(sorted(leg_triggers.items())),
                   exclusive_first_trigger_counts=dict(sorted(first_triggers.items())),
                   coverage=dict(coverage), decisions=decisions)
    payload["sha256"] = hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    ).hexdigest()
    return payload


def load_records(path):
    p = Path(path)
    name = p.name.lower()
    protected = ("master.db", "pm.db", "snapshots.db", "odds_hist.db", "checkpoint.sqlite")
    if any(x in name for x in protected) or name.endswith(("-wal", "-shm", ".db", ".sqlite", ".sqlite3")):
        raise ValueError("Only exported research files may be read")
    if name.endswith(".csv"):
        with p.open(newline="") as f:
            return list(csv.DictReader(f))
    if name.endswith(".jsonl"):
        with p.open() as f:
            return [json.loads(line) for line in f if line.strip()]
    if name.endswith(".json"):
        with p.open() as f:
            return json.load(f)
    if name.endswith(".parquet"):
        import pandas as pd
        return pd.read_parquet(p).to_dict("records")
    raise ValueError(f"Unsupported input format: {p.suffix}")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--tickets", required=True)
    ap.add_argument("--legs", required=True)
    ap.add_argument("--daily-flags", required=True)
    ap.add_argument("--max-multiplier", type=float, default=25.0, help="For example 10 or 25")
    ap.add_argument("--max-tickets-per-game", type=int, default=2)
    ap.add_argument("--reject-unknown-liquidity", action="store_true")
    ap.add_argument("--afl20-policy", help="Replay an exact AFL-20 compatibility policy")
    args = ap.parse_args()
    if args.afl20_policy:
        cfg = compatibility_configs()[args.afl20_policy]
    else:
        cfg = Config(name=f"combined_{args.max_multiplier:g}x", max_multiplier=args.max_multiplier,
                     max_tickets_per_game=args.max_tickets_per_game,
                     reject_unknown_liquidity=args.reject_unknown_liquidity)
    result = replay(load_records(args.tickets), load_records(args.legs),
                    load_records(args.daily_flags), cfg)
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
