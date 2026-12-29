#!/usr/bin/env python3
"""Counts-only A2+A3 converter & gate checker for quant_eq_r2 (ZERO outcomes read).

Reads archive/*.jsonl (and optionally archive_backfill/*.jsonl), applies:
  - Addendum A2: last snapshot per (contract_id, side) with 30 <= mins_before_tip <= 90
  - Addendum A3: market_type mapping, nearest-half-integer main_threshold (raw float kept),
                 exact algebraic NHL away-team spread mapping to home_handicap,
                 non-interior ask exclusion, conservative ask_size tracking
  - Prereg embargo filters: NBA tip PT < 2026-12-18, NCAAB team_total tip PT < 2026-12-17
  - Prereg gates:
      Beta-binomial team totals: >= 500 binary rows in [0.70, 0.90), >= 100 games, >= 30 PT dates
      Skellam NHL game spreads:  >= 300 binary rows in [0.70, 0.90), >= 75 games,  >= 30 PT dates
Never reads outcomes, settlements, expiration_value, hit rates, Brier, log loss, or ROI.
"""
from __future__ import annotations

import argparse
import collections
import json
import math
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
PT = ZoneInfo("America/Los_Angeles")
START_PT = date(2026, 12, 12)
NBA_EMBARGO_BEFORE = date(2026, 12, 18)
NCAAB_TT_EMBARGO_BEFORE = date(2026, 12, 17)

BB_GATE = {"rows": 500, "games": 100, "dates": 30}
SK_GATE = {"rows": 300, "games": 75, "dates": 30}


def parse_ts(s: str) -> datetime:
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    return datetime.fromisoformat(s)


def round_half_integer(x: float) -> float:
    """Map continuous float x deterministically onto [k, k+1) -> k + 0.5."""
    return math.floor(x) + 0.5


def resolve_home_away(game_id: str, teams: set[str]) -> tuple[str, str] | None:
    """Resolve (away, home) from Kalshi event suffix like '26DEC16NYRPHI' using team codes."""
    if len(game_id) <= 7:
        return None
    suffix = game_id[7:]
    matches = []
    for a in teams:
        for h in teams:
            if a != h and (a + h) == suffix:
                matches.append((a, h))
    if len(matches) == 1:
        return matches[0]
    return None


def map_nhl_spread_row(rec: dict, away_team: str, home_team: str) -> dict:
    """Map Kalshi 'TEAM wins by over s' contract to home-handicap Skellam convention."""
    s = float(rec["alt_threshold"])
    t = rec["team_id"]
    side = rec["side"]
    if t == home_team:
        home_handicap = -s
        mapped_side = side
    elif t == away_team:
        home_handicap = s
        mapped_side = "no" if side == "yes" else "yes"
    else:
        raise ValueError(f"team_id {t} not in ({away_team}, {home_team}) for {rec['game_id']}")
    return {
        "home_team": home_team,
        "away_team": away_team,
        "home_handicap": home_handicap,
        "side": mapped_side,
        "quote_side": mapped_side,
        "orig_contract_team": t,
        "orig_contract_side": side,
    }


def load_decision_rows(include_backfill: bool) -> tuple[list[dict], dict]:
    sources = [HERE / "archive"]
    if include_backfill and (HERE / "archive_backfill").exists():
        sources.append(HERE / "archive_backfill")

    best: dict[tuple[str, str], tuple[datetime, dict]] = {}
    game_teams: dict[str, set[str]] = collections.defaultdict(set)
    counts = collections.Counter()

    for src in sources:
        for p in sorted(src.glob("*.jsonl")):
            with p.open() as fh:
                for line in fh:
                    if not line.strip():
                        continue
                    r = json.loads(line)
                    counts["raw_archived_rows"] += 1
                    if r.get("sport") == "nhl":
                        game_teams[r["game_id"]].add(r["team_id"])
                    dec = parse_ts(r["decision_at"])
                    tip = parse_ts(r["tip_at"])
                    mins = (tip - dec).total_seconds() / 60.0
                    if mins < 30.0:
                        counts["dropped_lt_30min"] += 1
                        continue
                    if mins > 90.0:
                        counts["dropped_gt_90min"] += 1
                        continue
                    key = (r["contract_id"], r["side"])
                    if key not in best or dec > best[key][0]:
                        best[key] = (dec, r)

    out: list[dict] = []
    for (_cid, _side), (_dec, r) in sorted(best.items()):
        tip_dt = parse_ts(r["tip_at"])
        pt_date = tip_dt.astimezone(PT).date()
        if pt_date < START_PT:
            counts["excl_before_dec12"] += 1
            continue
        ask = r.get("side_ask")
        if ask is None or not (0.0 < float(ask) < 1.0):
            counts["excl_non_interior_ask"] += 1
            continue
        p_asof = float(r["model_p_asof"])
        if not (0.0 < p_asof < 1.0):
            counts["excl_non_interior_p"] += 1
            continue
        in_p_band = 0.70 <= p_asof < 0.90
        ask_size_raw = r.get("ask_size")
        has_ask_size = ask_size_raw is not None and float(ask_size_raw) >= 1.0

        if r["market_type"] == "team_total_alt":
            if r["sport"] == "nba" and pt_date < NBA_EMBARGO_BEFORE:
                counts["excl_nba_embargo"] += 1
                continue
            if r["sport"] == "ncaab" and pt_date < NCAAB_TT_EMBARGO_BEFORE:
                counts["excl_ncaab_embargo"] += 1
                continue
            main_raw = r.get("main_team_total_at_decision")
            if main_raw is None:
                counts["excl_missing_main"] += 1
                continue
            mapped = dict(
                capture_id=r["capture_id"],
                protected_cohort_id="",
                record_kind="single_contract",
                sport=r["sport"],
                market_type="team_total",
                game_id=r["game_id"],
                event_id=r["game_id"],
                contract_id=r["contract_id"],
                team_id=r["team_id"],
                direction=r["direction"],
                side=r["side"],
                quote_side=r["side"],
                threshold=float(r["alt_threshold"]),
                main_threshold=round_half_integer(float(main_raw)),
                main_team_total_raw=float(main_raw),
                main_line_asof_at=r["decision_at"],
                decision_at=r["decision_at"],
                tip_at=r["tip_at"],
                pt_date=pt_date.isoformat(),
                model_p_asof=p_asof,
                model_p_asof_at=r["model_p_asof_at"],
                model_version=r["model_version"],
                side_ask=float(ask),
                side_ask_at=r["side_ask_at"],
                ask_size=0.0 if ask_size_raw is None else float(ask_size_raw),
                ask_size_missing=(ask_size_raw is None),
                in_p_band=in_p_band,
                executable_ask=has_ask_size,
                backfilled_from_raw=bool(r.get("backfilled_from_raw", False)),
            )
            out.append(mapped)
        elif r["market_type"] == "nhl_spread":
            teams = game_teams.get(r["game_id"], set())
            pair = resolve_home_away(r["game_id"], teams)
            if pair is None:
                counts["excl_nhl_pair_unresolved"] += 1
                continue
            away_t, home_t = pair
            sp = map_nhl_spread_row(r, away_t, home_t)
            mapped = dict(
                capture_id=r["capture_id"],
                protected_cohort_id="",
                record_kind="single_contract",
                sport="nhl",
                market_type="game_spread",
                game_id=r["game_id"],
                event_id=r["game_id"],
                contract_id=r["contract_id"],
                decision_at=r["decision_at"],
                tip_at=r["tip_at"],
                pt_date=pt_date.isoformat(),
                model_p_asof=p_asof,
                model_p_asof_at=r["model_p_asof_at"],
                model_version=r["model_version"],
                side_ask=float(ask),
                side_ask_at=r["side_ask_at"],
                ask_size=0.0 if ask_size_raw is None else float(ask_size_raw),
                ask_size_missing=(ask_size_raw is None),
                in_p_band=in_p_band,
                executable_ask=has_ask_size,
                backfilled_from_raw=bool(r.get("backfilled_from_raw", False)),
                **sp,
            )
            out.append(mapped)
    return out, dict(counts)


def summarize(rows: list[dict], counts: dict, label: str) -> dict:
    def stats(sub: list[dict], gate: dict) -> dict:
        in_band = [x for x in sub if x["in_p_band"]]
        games = {x["game_id"] for x in in_band}
        dates = {x["pt_date"] for x in in_band}
        exec_band = [x for x in in_band if x["executable_ask"]]
        exec_games = {x["game_id"] for x in exec_band}
        by_sport = collections.Counter(x["sport"] for x in in_band)
        ready = (
            len(in_band) >= gate["rows"]
            and len(games) >= gate["games"]
            and len(dates) >= gate["dates"]
        )
        return {
            "status": "GATE_MET_NEEDS_SETTLE_CHECK" if ready else "WAITING_FOR_DATES",
            "total_eligible_all_p": len(sub),
            "in_p_band_70_90": len(in_band),
            "games_in_band": len(games),
            "pt_dates_in_band": len(dates),
            "dates_list": sorted(dates),
            "by_sport_in_band": dict(sorted(by_sport.items())),
            "exec_ask_in_band": len(exec_band),
            "exec_games_in_band": len(exec_games),
            "ask_size_missing_in_band": sum(1 for x in in_band if x["ask_size_missing"]),
            "backfilled_in_band": sum(1 for x in in_band if x["backfilled_from_raw"]),
            "gate": gate,
        }

    bb = [x for x in rows if x["market_type"] == "team_total"]
    sk = [x for x in rows if x["market_type"] == "game_spread"]
    return {
        "mode": label,
        "exclusions_and_drops": counts,
        "beta_binomial_team_totals": stats(bb, BB_GATE),
        "skellam_nhl_spreads": stats(sk, SK_GATE),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--status", action="store_true", help="Print counts-only gate status")
    ap.add_argument("--strict-archive-only", action="store_true", help="Exclude archive_backfill/")
    args = ap.parse_args()
    if args.strict_archive_only:
        rows, counts = load_decision_rows(include_backfill=False)
        print(json.dumps(summarize(rows, counts, "strict_archive_only"), indent=2))
    else:
        r_strict, c_strict = load_decision_rows(include_backfill=False)
        r_comb, c_comb = load_decision_rows(include_backfill=True)
        print(
            json.dumps(
                {
                    "strict_archive_only": summarize(r_strict, c_strict, "strict_archive_only"),
                    "archive_plus_backfill": summarize(r_comb, c_comb, "archive_plus_backfill"),
                },
                indent=2,
            )
        )


if __name__ == "__main__":
    main()
