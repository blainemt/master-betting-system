#!/usr/bin/env python3
"""CLA-119 prototype: NCAAB tail-total shadow evaluator with KenPom and as-of twin features.

NOT EXECUTED in the research runner (Python was refused there). First test:

    python3 cla119_kenpom_tail_totals_proto.py --selftest      # must print "selftest ok"

Reads CSV / JSON / JSONL files only. Opens no database, sends no order or RFQ, and writes
nothing unless the caller appends the returned rows to a shadow file.

Report: research/claude_architect/reports/cla-119_kenpom_tempo_mismatch_totals_for_ncaab_tail_boosters.md
"""
from __future__ import annotations

import csv
import json
import math
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean
from typing import Any, Dict, Iterable, List, Mapping, Optional, Tuple

HERE = Path(__file__).resolve().parent
LOOKUP_PATH = HERE / "lookup_table.json"

SCHEMA_VERSION = "cla119.v1"
SERIES_PREFIX = "KXNCAAMBTOTAL"
MIN_DISTANCE = 25             # A3
TIER2_DISTANCE = 30
MIN_P_HIT = 0.93              # A4
MIN_P_TABLE_LB = 0.92         # A4
MAX_MID_TABLE_GAP = 0.03      # A5
MAX_ASK_OVER_TABLE = 0.02     # A6
MAX_SIDE_SPREAD = 0.04        # A6 (BP-87 guardrail)
NO_OVER_30_CAP = 0.955        # A7
YES_OVER_SPREAD_VETO = 25.0   # A8
MAX_SHARP_AGE_S = 900         # A2
CLASH_TWIN = 3.5              # possessions per 40, twin scale
SAME_TEMPO_TWIN = 1.0
TWIN_MIN_GAMES = 4


# --------------------------------------------------------------------------- helpers

def parse_ts(value: str) -> datetime:
    """ISO-8601 to an aware UTC datetime."""
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def wilson_lb(hits: int, n: int, z: float = 1.96) -> float:
    if n <= 0:
        return 0.0
    p = hits / n
    centre = p + z * z / (2 * n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (centre - half) / (1 + z * z / n)


def _num(value: Any) -> Optional[float]:
    """Vendor cells: 'NA', 'NULL' and blanks are null, never zero."""
    if value is None:
        return None
    text = str(value).strip().strip('"')
    if text in ("", "NA", "NULL", "null"):
        return None
    try:
        return float(text)
    except ValueError:
        return None


# --------------------------------------------------------------------------- vendor feed

def load_kenpom(snapshot_dir: Path, crosswalk_jsonl: Path) -> Dict[str, Any]:
    """Return {'captured_at': datetime, 'league': {...}, 'teams': {espn_id: {...}}}.

    crosswalk_jsonl: rows with TeamName and espn_id (CLA-051_scripts/kenpom_wide_<date>.jsonl).
    Join on ESPN id only; a display-name match loses about 15% of lined games.
    """
    manifest = json.loads((snapshot_dir / "manifest.json").read_text())
    captured = parse_ts(manifest["captured_at_utc"])
    name_to_id: Dict[str, str] = {}
    with crosswalk_jsonl.open() as fh:
        for line in fh:
            row = json.loads(line)
            if row.get("espn_id"):
                name_to_id[row["TeamName"]] = str(row["espn_id"])
    summary = sorted(snapshot_dir.glob("summary*.csv"))[0]
    teams: Dict[str, Dict[str, Any]] = {}
    with summary.open(newline="") as fh:
        for row in csv.DictReader(fh):
            t, o, d = _num(row.get("AdjTempo")), _num(row.get("AdjOE")), _num(row.get("AdjDE"))
            espn_id = name_to_id.get(row["TeamName"])
            if espn_id is None or t is None or o is None or d is None:
                continue
            teams[espn_id] = {"name": row["TeamName"], "AdjTempo": t, "AdjOE": o, "AdjDE": d}
    all_rows = list(teams.values())
    league = {"T": mean(r["AdjTempo"] for r in all_rows), "E": mean(r["AdjOE"] for r in all_rows)}
    return {"captured_at": captured, "league": league, "teams": teams,
            "snapshot_id": f"kenpom/{snapshot_dir.name}"}


def kp_features(home: Mapping[str, float], away: Mapping[str, float],
                league: Mapping[str, float]) -> Dict[str, float]:
    pace = home["AdjTempo"] * away["AdjTempo"] / league["T"]
    total = pace * (home["AdjOE"] * away["AdjDE"] + away["AdjOE"] * home["AdjDE"]) / (league["E"] * 100.0)
    return {"kp_adjt_home": home["AdjTempo"], "kp_adjt_away": away["AdjTempo"],
            "kp_pace_exp": pace,
            "kp_tempo_mismatch": abs(home["AdjTempo"] - away["AdjTempo"]),
            "kp_total": total}


# --------------------------------------------------------------------------- as-of twin

class AsOfTwin:
    """Ridge opponent-adjusted tempo / offence / defence from games on earlier dates only.

    game dict: home, away (ESPN ids), pace40, eff_home, eff_away, site (1 = home site, 0 = neutral).
    pace40 = possessions * 40 / minutes; possessions = mean over teams of FGA - OREB + TOV + 0.475*FTA.
    The site term is too large in early season (it absorbs schedule strength). It cancels in totals.
    Do not use this class for margins without fixing it.
    """

    def __init__(self) -> None:
        self.t: Dict[str, float] = {}
        self.o: Dict[str, float] = {}
        self.d: Dict[str, float] = {}
        self.n: Dict[str, int] = {}
        self.hc = 1.5
        self.mu_t = 68.5
        self.mu_e = 105.0
        self.asof_date: Optional[str] = None

    def fit(self, games: Iterable[Mapping[str, Any]], sweeps: int = 6,
            k_t: float = 2.5, k_e: float = 4.0) -> "AsOfTwin":
        games = list(games)
        if not games:
            return self
        self.mu_t = mean(g["pace40"] for g in games)
        self.mu_e = mean((g["eff_home"] + g["eff_away"]) / 2.0 for g in games)
        by_team: Dict[str, List[Tuple[str, float, float, float, int]]] = defaultdict(list)
        for g in games:
            by_team[g["home"]].append((g["away"], g["pace40"], g["eff_home"], g["eff_away"], g["site"]))
            by_team[g["away"]].append((g["home"], g["pace40"], g["eff_away"], g["eff_home"], -g["site"]))
        self.n = {team: len(rows) for team, rows in by_team.items()}
        for sweep in range(sweeps):
            for team, rows in by_team.items():
                n = len(rows)
                self.t[team] = sum(p - self.mu_t - self.t.get(o, 0.0) for o, p, f, a, s in rows) / (n + k_t)
                self.o[team] = sum(f - self.mu_e - s * self.hc - self.d.get(o, 0.0)
                                   for o, p, f, a, s in rows) / (n + k_e)
                self.d[team] = sum(a - self.mu_e + s * self.hc - self.o.get(o, 0.0)
                                   for o, p, f, a, s in rows) / (n + k_e)
            if sweep == sweeps // 2 - 1:
                resid = [s * (f - self.mu_e - self.o.get(team, 0.0) - self.d.get(o, 0.0))
                         for team, rows in by_team.items() for o, p, f, a, s in rows if s != 0]
                if len(resid) > 50:
                    self.hc = mean(resid)
        self.asof_date = max(str(g.get("date", "")) for g in games) or None
        return self

    def features(self, home_id: str, away_id: str) -> Dict[str, Any]:
        nh, na = self.n.get(home_id, 0), self.n.get(away_id, 0)
        out: Dict[str, Any] = {"tw_asof_date": self.asof_date, "tw_n_home": nh, "tw_n_away": na,
                               "tw_pace_exp": None, "tw_tempo_mismatch": None, "tw_total": None,
                               "tw_t_home": None, "tw_t_away": None}
        if nh < TWIN_MIN_GAMES or na < TWIN_MIN_GAMES:
            return out
        th, ta = self.t[home_id], self.t[away_id]
        pace = self.mu_t + th + ta
        eff = 2 * self.mu_e + self.o[home_id] + self.d[away_id] + self.o[away_id] + self.d[home_id]
        out.update({"tw_pace_exp": pace, "tw_tempo_mismatch": abs(th - ta),
                    "tw_total": pace * eff / 100.0, "tw_t_home": th, "tw_t_away": ta})
        return out


# --------------------------------------------------------------------------- lookup

class Lookup:
    """Line-relative table: P(NO Over hits) and P(YES Over hits) by whole-point distance."""

    def __init__(self, path: Path = LOOKUP_PATH) -> None:
        raw = json.loads(path.read_text())
        self.n = int(raw["n_games"])
        self.version = raw.get("source", "")
        self.rows = {int(r["k"]): r for r in raw["rows"]}
        self.k_min, self.k_max = min(self.rows), max(self.rows)

    def cell(self, side: str, distance: float) -> Tuple[float, float, int]:
        """(p_table, p_table_lb, n). Distance is floored; outside the table it is clamped,
        and below the table's first row the leg is given probability 0 so it can never pass."""
        k = int(math.floor(distance))
        if k < self.k_min:
            return 0.0, 0.0, self.n
        row = self.rows[min(k, self.k_max)]
        if side == "no":
            return float(row["no_p"]), float(row["no_lb"]), self.n
        return float(row["yes_p"]), float(row["yes_lb"]), self.n


# --------------------------------------------------------------------------- evaluator

def evaluate_candidate(leg: Mapping[str, Any], sharp: Mapping[str, Any], lookup: Lookup,
                       kp: Optional[Mapping[str, Any]] = None, twin: Optional[AsOfTwin] = None,
                       now_utc: Optional[datetime] = None) -> Dict[str, Any]:
    """Apply rules A1-A11 of the report and return one shadow row.

    leg:   series, event_ticker, market_ticker, side ('no'|'yes' on the Over contract), rung, bid, ask,
           quote_ts_utc, espn_event_id, home_espn_id, away_espn_id, neutral, tip_utc,
           ticket_has_same_game_leg (bool, optional), prod_cal_p (optional)
    sharp: book, total, ts_utc, total_open (optional), spread_fav
    """
    now = now_utc or datetime.now(timezone.utc)
    reasons: List[str] = []
    side = leg["side"]
    quote_ts = parse_ts(leg["quote_ts_utc"])
    dist = (leg["rung"] - sharp["total"]) if side == "no" else (sharp["total"] - leg["rung"])

    if not str(leg["series"]).startswith(SERIES_PREFIX):
        reasons.append("A1_series")
    if (quote_ts - parse_ts(sharp["ts_utc"])).total_seconds() > MAX_SHARP_AGE_S:
        reasons.append("A2_sharp_total_stale")
    if dist < MIN_DISTANCE:
        reasons.append("A3_distance_lt_25")

    p_tab, p_lb, n_tab = lookup.cell(side, dist)
    mid = (leg["bid"] + leg["ask"]) / 2.0
    p_hit = min(p_tab, mid)
    if side == "no" and dist >= TIER2_DISTANCE:
        p_hit = min(p_hit, NO_OVER_30_CAP)
    if p_hit < MIN_P_HIT or p_lb < MIN_P_TABLE_LB:
        reasons.append("A4_probability")
    if abs(mid - p_tab) > MAX_MID_TABLE_GAP:
        reasons.append("A5_mid_table_disagree")
    if leg["ask"] > p_tab + MAX_ASK_OVER_TABLE:
        reasons.append("A6_ask_rich")
    if leg["ask"] - leg["bid"] > MAX_SIDE_SPREAD + 1e-9:
        reasons.append("A6_spread_gt_4c")
    if side == "yes" and sharp.get("spread_fav") is not None and sharp["spread_fav"] >= YES_OVER_SPREAD_VETO:
        reasons.append("A8_yes_over_blowout_spread")
    if leg.get("ticket_has_same_game_leg"):
        reasons.append("A9_same_game")

    total_move = None
    if sharp.get("total_open") is not None:
        total_move = sharp["total"] - sharp["total_open"]

    row: Dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "candidate_id": f"{leg['market_ticker']}|{side}|{leg['quote_ts_utc']}",
        "logged_at_utc": now.isoformat(),
        "slate_date": leg.get("slate_date"),
        "series": leg["series"], "event_ticker": leg.get("event_ticker"),
        "market_ticker": leg["market_ticker"], "side": side, "rung": leg["rung"],
        "espn_event_id": leg.get("espn_event_id"), "home_espn_id": leg.get("home_espn_id"),
        "away_espn_id": leg.get("away_espn_id"), "neutral": leg.get("neutral"), "tip_utc": leg.get("tip_utc"),
        "quote_ts_utc": leg["quote_ts_utc"], "bid": leg["bid"], "ask": leg["ask"], "mid": mid,
        "side_spread": leg["ask"] - leg["bid"],
        "sharp_book": sharp.get("book"), "sharp_total": sharp["total"], "sharp_total_ts_utc": sharp["ts_utc"],
        "sharp_total_open": sharp.get("total_open"), "total_move": total_move,
        "sharp_spread_fav": sharp.get("spread_fav"),
        "distance": dist, "tier": 2 if dist >= TIER2_DISTANCE else 1,
        "p_table": p_tab, "p_table_lb": p_lb, "table_n": n_tab, "table_version": lookup.version,
        "p_hit": p_hit, "prod_cal_p": leg.get("prod_cal_p"),
        "kp_snapshot_id": None, "kp_captured_at_utc": None, "kp_snapshot_eligible": False,
        "kp_adjt_home": None, "kp_adjt_away": None, "kp_pace_exp": None, "kp_tempo_mismatch": None,
        "kp_total": None, "kp_total_gap": None,
        "flag_tempo_clash": None, "flag_same_tempo_pair": None,
        "flag_line_fell": (total_move is not None and total_move <= -1.0),
    }

    # Vendor fields: only from a snapshot captured before the quote and before tip. Logged, never gating.
    if kp is not None:
        row["kp_snapshot_id"] = kp.get("snapshot_id")
        row["kp_captured_at_utc"] = kp["captured_at"].isoformat()
        tip = parse_ts(leg["tip_utc"]) if leg.get("tip_utc") else None
        eligible = kp["captured_at"] < quote_ts and (tip is None or kp["captured_at"] < tip)
        home = kp["teams"].get(str(leg.get("home_espn_id")))
        away = kp["teams"].get(str(leg.get("away_espn_id")))
        row["kp_snapshot_eligible"] = bool(eligible)
        if eligible and home and away:
            feats = kp_features(home, away, kp["league"])
            row.update(feats)
            row["kp_total_gap"] = feats["kp_total"] - sharp["total"]

    # Twin fields and the two tempo flags (twin scale).
    if twin is not None:
        tw = twin.features(str(leg.get("home_espn_id")), str(leg.get("away_espn_id")))
        th, ta = tw.pop("tw_t_home"), tw.pop("tw_t_away")
        row.update(tw)
        row["tw_total_gap"] = None if tw["tw_total"] is None else tw["tw_total"] - sharp["total"]
        if th is not None and ta is not None:
            row["flag_tempo_clash"] = abs(th - ta) >= CLASH_TWIN
            row["flag_same_tempo_pair"] = (min(th, ta) >= SAME_TEMPO_TWIN) or (max(th, ta) <= -SAME_TEMPO_TWIN)

    row["veto_reasons"] = reasons
    row["decision"] = "shadow_pass" if not reasons else "shadow_reject"
    row["would_stake_usd"] = 0.00   # CoS-037: every NCAAB leg is refused by the placement gate
    return row


def settlement_row(candidate: Mapping[str, Any], final_total: int, overtime: bool,
                   graded_at_utc: str) -> Dict[str, Any]:
    side, rung = candidate["side"], candidate["rung"]
    hit = (final_total < rung) if side == "no" else (final_total > rung)
    return {"schema_version": SCHEMA_VERSION, "row_type": "settlement",
            "candidate_id": candidate["candidate_id"], "final_total": final_total,
            "overtime": overtime, "hit": int(hit), "graded_at_utc": graded_at_utc}


# --------------------------------------------------------------------------- self-test

def selftest() -> None:
    # Golden values from the report, section 9 (vendor snapshot of 2026-12-26; arithmetic check only).
    league = {"T": 68.42685068493148, "E": 107.7009369863014}
    asu = {"AdjTempo": 65.8145, "AdjOE": 114.991, "AdjDE": 100.356}
    idaho = {"AdjTempo": 66.7259, "AdjOE": 107.491, "AdjDE": 112.283}
    f = kp_features(asu, idaho, league)
    assert abs(f["kp_pace_exp"] - 64.1785) < 1e-3, f
    assert abs(f["kp_tempo_mismatch"] - 0.9114) < 1e-4, f
    assert abs(f["kp_total"] - 141.2206) < 1e-3, f

    assert abs(wilson_lb(257, 269) - 0.9237) < 1e-4
    assert abs(wilson_lb(2084, 2230) - 0.9235) < 1e-4

    lk = Lookup()
    assert lk.n == 2230
    assert lk.cell("no", 25)[:2] == (0.9345, 0.9235)
    assert lk.cell("yes", 30)[:2] == (0.9682, 0.96)
    assert lk.cell("no", 30)[:2] == (0.9596, 0.9507)
    assert lk.cell("no", 5)[0] == 0.0

    # Twin: two-team toy league, symmetric schedule, must recover the sign of the tempo effects.
    games = []
    for i in range(6):
        games.append({"home": "A", "away": "B", "pace40": 72.0, "eff_home": 105.0, "eff_away": 100.0,
                      "site": 0, "date": f"2027-01-{i + 1:02d}"})
        games.append({"home": "C", "away": "D", "pace40": 64.0, "eff_home": 104.0, "eff_away": 103.0,
                      "site": 0, "date": f"2027-01-{i + 1:02d}"})
    tw = AsOfTwin().fit(games)
    assert tw.t["A"] > 0 > tw.t["C"], tw.t
    assert tw.features("A", "C")["tw_tempo_mismatch"] > 0

    leg = {"series": "KXNCAAMBTOTAL", "event_ticker": "KXNCAAMBTOTAL-27JAN03XXXYYY",
           "market_ticker": "KXNCAAMBTOTAL-27JAN03XXXYYY-172", "side": "no", "rung": 171.5,
           "bid": 0.93, "ask": 0.95, "quote_ts_utc": "2027-01-03T23:10:00Z", "tip_utc": "2027-01-04T00:00:00Z",
           "home_espn_id": "A", "away_espn_id": "C"}
    sharp = {"book": "draftkings", "total": 145.5, "ts_utc": "2027-01-03T23:05:00Z",
             "total_open": 147.5, "spread_fav": 6.5}
    row = evaluate_candidate(leg, sharp, lk, twin=tw)
    assert row["distance"] == 26 and row["tier"] == 1, row
    assert row["decision"] == "shadow_pass", row["veto_reasons"]
    assert row["flag_line_fell"] is True and row["would_stake_usd"] == 0.0
    near = dict(leg, rung=160.5, bid=0.80, ask=0.82)
    assert "A3_distance_lt_25" in evaluate_candidate(near, sharp, lk)["veto_reasons"]
    blow = dict(leg, side="yes", rung=119.5)
    assert "A8_yes_over_blowout_spread" in evaluate_candidate(blow, dict(sharp, spread_fav=27.5), lk)["veto_reasons"]
    assert settlement_row(row, 150, False, "2027-01-04T03:00:00Z")["hit"] == 1
    print("selftest ok")


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        selftest()
    else:
        print(__doc__)
