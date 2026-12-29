#!/usr/bin/env python3
"""CLA-227 / catalog NFL-11: receiver drops, contested targets and route role (shadow prototype).

STATUS -- READ FIRST
    This file is a standard-library port of the three jq stages saved beside it
    (stage_a_parse.jq, stage_b_asof.jq, stage_c_shadow.jq). The jq stages were executed
    on 2026-12-27 and produced every number in the report. THIS PYTHON FILE HAS NEVER
    BEEN EXECUTED: the Claude Architect parallel runner refused every python3 form.
    Run `python3 -m unittest test_receiver_role_shadow -v` before any use. The tests
    assert equality with rows the jq stages wrote (tests/expected_*.jsonl).

WHAT IT DOES
    Builds, for every active WR/TE on a slate, box-score "twins" that stand in for
    charted drops, contested targets and route role, from games strictly before the
    slate week; attaches one dated vendor snapshot for display; emits shadow rows
    (schema cla227.nfl11.v1). It never changes a probability, a gate decision or a
    stake: every row carries promoted=False, action="NONE", leg_adjust_pp=0 and
    max_stake_change_usd=0.

WHAT IT NEVER DOES
    Opens no SQLite database, places no bet, sends no RFQ, reads no secret, writes
    nothing outside the path given in --out.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import re
import unicodedata
from collections import OrderedDict, defaultdict
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

SCHEMA_VERSION = "cla227.nfl11.v1"
FEATURE_SET = "nfl11_receiver_drops_contested_route_role"

WINDOW_GAMES = 8
MIN_GAMES = 4
MIN_TARGETS = 15
SHRINK_TGT = 30          # pseudo-targets in croe8 / qcroe8
SHRINK_REC = 15          # pseudo-receptions in yacoe8
MIN_SNAP_ROWS = 3
CURVE_SEASONS_MAX = 2021  # expected-rate curves are frozen on seasons <= 2021 (2020-2021)
ADOT_EDGES = (2, 5, 8, 11, 14, 18)
SF21_CUT = -0.014        # two-team catch-efficiency cut for the game flag (CLA-137 section 8)

# z-score constants for ctw8, measured on 2022 rows only (CLA-137 jr.jsonl row 1). Frozen.
MS = {
    "WR": {"adot": (10.469900877071725, 2.8146771875884355),
           "yacoe": (-0.06464012282371434, 0.995031969631487),
           "croe": (-0.0034256417316104707, 0.04556127049381028)},
    "TE": {"adot": (7.114632072741073, 2.137649748773628),
           "yacoe": (0.12132980304998724, 0.9927157166154853),
           "croe": (0.0017845360894223259, 0.03987784041239079)},
}

APPLIES_TO_PLAYER = ["wr_te_rec_yards_no_ceiling", "wr_te_receptions_no_ceiling",
                     "wr_te_rec_yards_floor", "wr_te_receptions_floor"]
NOTE_PLAYER = ("shadow only; box-score twins stand in for charted drops, contested targets "
               "and routes; charted block is one vendor snapshot for display")
NOTE_GAME = ("shadow only; game-level cell from the validation report, about 2.2 SE at one "
             "leg per game")

KALSHI_TEAM = {"JAX": "JAC", "LA": "LAR"}
PROP_SERIES = ("KXNFLRECYDS", "KXNFLREC")        # longest prefix first


# --------------------------------------------------------------------------- helpers

def name_key(name: str) -> str:
    """Letters-only lowercase key with a trailing generational suffix dropped (jq `nk`)."""
    k = re.sub(r"[^a-z]", "", (name or "").lower())
    return re.sub(r"(jr|sr|iii|ii|iv)$", "", k, count=1)


def dabble_norm(name: str) -> str:
    """Same normalisation as research/dabble_tracking/build_dabble16_v2.py::norm (read 2026-12-27)."""
    s = "".join(c for c in unicodedata.normalize("NFKD", name or "") if not unicodedata.combining(c))
    s = re.sub(r"[.'’]", "", s.lower()).replace("-", " ")
    s = re.sub(r"\b(jr|sr|ii|iii|iv)\b", "", s)
    return " ".join(s.split())


def jq_round(x: Optional[float], k: int) -> Optional[float]:
    """jq `(. * k | round) / k`: round half away from zero; None passes through."""
    if x is None:
        return None
    v = x * k
    a = abs(v)
    f = math.floor(a)
    r = f + 1 if (a - f) >= 0.5 else f
    return (r if v >= 0 else -r) / k


def num(v: Any) -> float:
    if v is None or v == "" or v == "NA":
        return 0.0
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


def adot_bin(depth: float) -> int:
    for i, edge in enumerate(ADOT_EDGES):
        if depth < edge:
            return i
    return len(ADOT_EDGES)


def load_jsonl(path: str) -> List[dict]:
    out = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out


# --------------------------------------------------------------------------- stage A

def parse_weekly_csv(paths: Sequence[str]) -> List[dict]:
    """nflverse weekly player CSVs -> receiver rows (same fields as stage_a_rp.jsonl)."""
    rows = []
    for path in paths:
        with open(path, newline="", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                if r.get("season_type") != "REG" or r.get("position") not in ("WR", "TE", "RB"):
                    continue
                rows.append({
                    "pid": r["player_id"], "nm": r["player_display_name"], "pos": r["position"],
                    "s": int(num(r["season"])), "w": int(num(r["week"])), "g": r["game_id"],
                    "tm": r.get("team") or r.get("recent_team"), "opp": r.get("opponent_team"),
                    "rec": num(r["receptions"]), "tgt": num(r["targets"]),
                    "recy": num(r["receiving_yards"]), "ray": num(r["receiving_air_yards"]),
                    "yac": num(r["receiving_yards_after_catch"]),
                })
    return rows


# --------------------------------------------------------------------------- stage B

def fit_curves(rows: Iterable[Mapping]) -> Dict[str, List[dict]]:
    """Expected catch rate and YAC per reception by position and game depth bin (2020-2021)."""
    acc = defaultdict(lambda: [0.0, 0.0, 0.0])   # (pos, bin) -> rec, tgt, yac
    tot = defaultdict(lambda: [0.0, 0.0, 0.0])
    for r in rows:
        if r["s"] > CURVE_SEASONS_MAX or r.get("yac") is None or r["tgt"] <= 0:
            continue
        b = adot_bin(r["ray"] / r["tgt"])
        for d, key in ((acc, (r["pos"], b)), (tot, r["pos"])):
            d[key][0] += r["rec"]
            d[key][1] += r["tgt"]
            d[key][2] += r["yac"]
    curves = {}
    for pos in ("WR", "TE", "RB"):
        rec, tgt, yac = tot[pos]
        if tgt <= 0 or rec <= 0:
            continue
        c0, y0 = rec / tgt, yac / rec
        curves[pos] = []
        for b in range(len(ADOT_EDGES) + 1):
            brec, btgt, byac = acc[(pos, b)]
            curves[pos].append({"cr": (brec + 20 * c0) / (btgt + 20),
                                "yr": (byac + 10 * y0) / (brec + 10), "n": btgt})
    return curves


class Prepared:
    """Receiver rows with expected catches / YAC, team-game totals and per-player history."""

    def __init__(self, rows: Iterable[Mapping], curves: Mapping[str, Sequence[Mapping]],
                 snaps: Iterable[Mapping] = ()):
        self.curves = curves
        self.snap = {}
        for x in snaps:
            self.snap[(x["g"], x["tm"], x["nk"])] = x.get("op")
        self.rows: List[dict] = []
        for r in rows:
            if r.get("yac") is None or r["tgt"] <= 0:
                continue
            q = dict(r)
            q["t"] = q["s"] * 100 + q["w"]
            q["b"] = adot_bin(q["ray"] / q["tgt"])
            c = curves[q["pos"]][q["b"]]
            q["ex"] = q["tgt"] * c["cr"]
            q["ey"] = q["rec"] * c["yr"]
            self.rows.append(q)
        self.team_game: Dict[Tuple[str, str], List[float]] = defaultdict(lambda: [0.0, 0.0, 0.0])
        for q in self.rows:                       # WR + TE + RB, input order (same as jq)
            t = self.team_game[(q["g"], q["tm"])]
            t[0] += q["rec"]
            t[1] += q["tgt"]
            t[2] += q["ex"]
        self.hist: Dict[str, List[dict]] = defaultdict(list)
        for q in self.rows:
            if q["pos"] != "RB":
                self.hist[q["pid"]].append(q)
        for pid in self.hist:
            self.hist[pid].sort(key=lambda q: q["t"])   # stable, like jq sort_by

    def window_twins(self, pid: str, t: int, season: int) -> dict:
        """Twins from the player's last 8 targeted games with week code < t (as-of guard)."""
        h = [q for q in self.hist.get(pid, []) if q["t"] < t and q["s"] >= season - 1][-WINDOW_GAMES:]
        T = sum(q["tgt"] for q in h)
        R = sum(q["rec"] for q in h)
        out = {"n": len(h), "T": T, "R": R,
               "last_g": h[-1]["g"] if h else None, "last_t": h[-1]["t"] if h else None,
               "ok": len(h) >= MIN_GAMES and T >= MIN_TARGETS}
        if not out["ok"]:
            return out
        assert all(q["t"] < t for q in h), "as-of guard violated"
        m_rec = m_tgt = m_ex = 0.0
        for q in h:
            tg = self.team_game[(q["g"], q["tm"])]
            m_rec += tg[0] - q["rec"]
            m_tgt += tg[1] - q["tgt"]
            m_ex += tg[2] - q["ex"]
        sn = [self.snap.get((q["g"], q["tm"], name_key(q["nm"]))) for q in h]
        sn = [x for x in sn if x is not None and x > 0]
        croe = (R - sum(q["ex"] for q in h)) / (T + SHRINK_TGT)
        qcroe = (m_rec - m_ex) / (m_tgt + SHRINK_TGT)
        out.update({
            "croe": croe, "qcroe": qcroe,
            "yacoe": (sum(q["yac"] for q in h) - sum(q["ey"] for q in h)) / (R + SHRINK_REC),
            "adot": sum(q["ray"] for q in h) / T, "cr": R / T, "sn_n": len(sn),
            "snsh": (sum(sn) / len(sn)) if len(sn) >= MIN_SNAP_ROWS else None,
            "snmin": min(sn[-4:]) if len(sn) >= MIN_SNAP_ROWS else None,
            "crel": croe - qcroe,
        })
        return out

    def slate_rows(self, slate_code: int, season: int) -> List[dict]:
        """One row per WR/TE whose latest targeted game before the slate is in `season`."""
        out = []
        for pid in sorted(self.hist):
            prior = [q for q in self.hist[pid] if q["t"] < slate_code]
            if not prior or prior[-1]["s"] != season:
                continue
            last = prior[-1]
            out.append({"kind": "slate", "pid": pid, "nm": last["nm"], "pos": last["pos"],
                        "tm": last["tm"], "s": season, "w": slate_code % 100, "t": slate_code,
                        "tw": self.window_twins(pid, slate_code, season)})
        return out

    def team_rows(self, slate_code: int, season: int) -> List[dict]:
        """Team catch-efficiency twin over the team's last 8 games (WR + TE only)."""
        by_team: Dict[str, "OrderedDict[str, dict]"] = defaultdict(OrderedDict)
        for q in self.rows:
            if q["pos"] == "RB" or q["t"] >= slate_code or q["s"] < season - 1:
                continue
            g = by_team[q["tm"]].setdefault(q["g"], {"g": q["g"], "t": q["t"], "rec": 0.0,
                                                    "tgt": 0.0, "ex": 0.0})
            g["rec"] += q["rec"]
            g["tgt"] += q["tgt"]
            g["ex"] += q["ex"]
        out = []
        for tm in sorted(by_team):
            w = sorted(by_team[tm].values(), key=lambda g: g["t"])[-WINDOW_GAMES:]
            tgt = sum(g["tgt"] for g in w)
            out.append({"kind": "team", "tm": tm, "t": slate_code, "n": len(w),
                        "last_g": w[-1]["g"], "last_t": w[-1]["t"], "tgt": tgt,
                        "team_croe8": ((sum(g["rec"] for g in w) - sum(g["ex"] for g in w)) / tgt)
                        if len(w) >= MIN_GAMES else None})
        return out


# --------------------------------------------------------------------------- thresholds

def _pct(values: Sequence[float], p: float) -> Optional[float]:
    a = sorted(values)
    if not a:
        return None
    return a[int(math.floor((len(a) - 1) * p))]


def fit_thresholds(model_rows: Iterable[Mapping], season: int) -> Dict[str, dict]:
    """Flag cuts for `season` from player-games of EARLIER seasons only (walk-forward).

    model_rows: receiving-yards rows of the leg universe with a usable window, each
    {"s": season, "k": "WR"|"TE", "tw": {"adot", "snsh", "crel", "yacoe", "croe"}}.
    """
    model_rows = list(model_rows)          # iterated once per position
    out = {}
    for pos in ("WR", "TE"):
        b = [r for r in model_rows if r["s"] < season and r["k"] == pos and r.get("tw")]
        out[pos] = {
            "season": season, "pos": pos, "n": len(b),
            "adot_p67": jq_round(_pct([r["tw"]["adot"] for r in b], 0.67), 1000),
            "adot_p33": jq_round(_pct([r["tw"]["adot"] for r in b], 0.33), 1000),
            "snsh_p10": jq_round(_pct([r["tw"]["snsh"] for r in b if r["tw"].get("snsh") is not None], 0.10), 1000),
            "crel_p10": jq_round(_pct([r["tw"]["crel"] for r in b], 0.10), 1000),
            "yacoe_p67": jq_round(_pct([r["tw"]["yacoe"] for r in b], 0.67), 1000),
            "croe_p33": jq_round(_pct([r["tw"]["croe"] for r in b], 0.33), 1000),
        }
    return out


def flags_for(tw: Mapping, th: Mapping) -> Optional[dict]:
    """Boolean flags for one usable window. `part` is None when snap share is missing."""
    if not tw or not tw.get("ok"):
        return None
    return {
        "deep": tw["adot"] >= th["adot_p67"],
        "shallow": tw["adot"] < th["adot_p33"],
        "part": None if tw.get("snsh") is None else tw["snsh"] < th["snsh_p10"],
        "lowrel": tw["crel"] < th["crel_p10"],
        "hiyac": tw["yacoe"] >= th["yacoe_p67"],
    }


# --------------------------------------------------------------------------- stage C

def build_shadow_rows(slate: Iterable[Mapping], teams: Iterable[Mapping], roster: Iterable[Mapping],
                      games: Iterable[Mapping], pff: Iterable[Mapping], thresholds: Mapping[str, Mapping],
                      slate_code: int, season: int, generated_at_utc: str,
                      pff_captured_at_utc: str = "2026-12-26T17:25:38Z",
                      pff_snapshot_date: str = "2026-12-26",
                      fit_seasons: str = "2022-2025") -> List[dict]:
    week = slate_code % 100
    SL = {x["pid"]: x for x in slate}
    TM = {x["tm"]: x for x in teams}
    PF: Dict[str, Mapping] = {}
    for x in pff:
        k = "%s|%s" % (x["nk"], x["pos"])
        if k not in PF or (PF[k].get("routes") or 0) < (x.get("routes") or 0):
            PF[k] = x
    RO = [p for p in roster if p.get("src") == "ro" and p.get("status") == "ACT"
          and p.get("pos") in ("WR", "TE")]
    games = list(games)
    out: List[dict] = []

    def base(g, row_type):
        return OrderedDict([
            ("schema_version", SCHEMA_VERSION), ("feature_set", FEATURE_SET), ("row_type", row_type),
            ("mode", "shadow"), ("generated_at_utc", generated_at_utc), ("sport", "NFL"),
            ("game_id", g["g"]), ("season", season), ("week", week), ("gameday", g["gameday"]),
            ("gametime_et", g["gametime_et"]), ("kickoff_utc", g["kickoff_utc"]),
            ("espn_event_id", g["espn"]), ("kalshi_teams", g["kt"])])

    for g in games:
        for tm in (g["away"], g["home"]):
            for p in RO:
                if p["tm"] != tm:
                    continue
                sl = SL.get(p["pid"])
                th = thresholds.get(p["pos"])
                ms = MS[p["pos"]]
                tw = sl["tw"] if sl else None
                ok = bool(tw and tw.get("ok"))
                pf = PF.get("%s|%s" % (name_key(p["nm"]), p["pos"]))
                f = flags_for(tw, th) if ok else None
                fl = f or {}
                row = base(g, "player")
                row.update({
                    "team": tm, "opponent": g["home"] if tm == g["away"] else g["away"],
                    "home_away": "home" if tm == g["home"] else "away",
                    "player_id": p["pid"], "player_name": p["nm"], "player_key": name_key(p["nm"]),
                    "espn_athlete_id": p.get("espn"), "position": p["pos"], "roster_status": p["status"],
                    "status": ("NO_HISTORY" if sl is None else "THIN_WINDOW" if not ok
                               else "OK_TEAM_CHANGED" if sl["tm"] != tm else "OK"),
                    "tier": ("box_twin+charted_display"
                             if pf is not None and pff_captured_at_utc < g["kickoff_utc"] else "box_twin"),
                    "asof_through_week_code": tw.get("last_t") if tw else None,
                    "max_feature_game_id": tw.get("last_g") if tw else None,
                    "asof_ok": (None if not tw or tw.get("last_t") is None else tw["last_t"] < slate_code),
                    "window_games": (tw.get("n") or 0) if tw else 0,
                    "window_targets": (tw.get("T") or 0) if tw else 0,
                    "window_receptions": (tw.get("R") or 0) if tw else 0,
                })
                if ok:
                    ctw = ((tw["adot"] - ms["adot"][0]) / ms["adot"][1]
                           - 0.5 * ((tw["yacoe"] - ms["yacoe"][0]) / ms["yacoe"][1])
                           - 0.5 * ((tw["croe"] - ms["croe"][0]) / ms["croe"][1]))
                    row["features"] = {
                        "croe8": jq_round(tw["croe"], 10000), "qcroe8": jq_round(tw["qcroe"], 10000),
                        "crel8": jq_round(tw["crel"], 10000), "yacoe8": jq_round(tw["yacoe"], 1000),
                        "adot8": jq_round(tw["adot"], 100), "cr8": jq_round(tw["cr"], 10000),
                        "ctw8": jq_round(ctw, 1000), "snsh8": jq_round(tw["snsh"], 1000),
                        "snmin4": jq_round(tw["snmin"], 1000), "snap_games": tw["sn_n"]}
                    row["role"] = {
                        "depth_role": "deep" if f["deep"] else "shallow" if f["shallow"] else "mid",
                        "snap_role": ("unknown" if f["part"] is None
                                      else "part_time" if f["part"] else "full_time")}
                else:
                    row["features"] = None
                    row["role"] = None
                if pf is None:
                    row["charted"] = None
                else:
                    tgt, gp = pf.get("tgt") or 0, pf.get("gp") or 0
                    row["charted"] = {
                        "src": "pff_receiving_summary", "snapshot_date": pff_snapshot_date,
                        "captured_at_utc": pff_captured_at_utc,
                        "before_kickoff": pff_captured_at_utc < g["kickoff_utc"],
                        "use": "display_only_single_snapshot",
                        "drops": pf.get("drops"), "drop_rate": pf.get("droprate"),
                        "contested_targets": pf.get("ctgt"), "contested_catches": pf.get("crec"),
                        "contested_catch_rate": pf.get("ccr"),
                        "contested_share": (jq_round(100 * pf["ctgt"] / tgt, 10)
                                            if tgt > 0 and pf.get("ctgt") is not None else None),
                        "slot_rate": pf.get("slot_rate"), "wide_rate": pf.get("wide_rate"),
                        "inline_rate": pf.get("inline_rate"), "routes": pf.get("routes"),
                        "routes_per_game": jq_round(pf["routes"] / gp, 10) if gp > 0 else None,
                        "targets": pf.get("tgt")}
                part = fl.get("part") is True
                row["flags"] = ([x for c, x in ((fl.get("deep"), "DEEP_ROLE"), (fl.get("shallow"), "SHALLOW_ROLE"),
                                                (part, "PART_TIME"), (fl.get("lowrel"), "LOW_REL_CATCH"),
                                                (fl.get("hiyac"), "HIGH_YAC_PROFILE")) if c]
                                + (["SNAP_SHARE_MISSING"] if ok and tw.get("snsh") is None else []))
                row["notes_by_leg"] = {
                    "NO|rec_yards|ge0.90": [x for c, x in ((fl.get("deep"), "CEIL_DEEP_ROLE"),
                                                           (part, "CEIL_PART_TIME"),
                                                           (fl.get("lowrel"), "CEIL_LOW_REL_CATCH")) if c],
                    "NO|receptions|ge0.90": ["CEIL_PART_TIME"] if part else [],
                    "YES|floor|ge0.90": []}
                row["tie_break"] = {
                    "no_yds_ceiling_order": (sum(1 for c in (fl.get("deep"), part, fl.get("lowrel")) if c is True)
                                             if ok else None),
                    "prefer_other_player": (bool(fl.get("deep") or part) if ok else None),
                    "rung_change": "never"}
                row["thresholds"] = (None if th is None else {
                    "adot_p67": th["adot_p67"], "adot_p33": th["adot_p33"], "snsh_p10": th["snsh_p10"],
                    "crel_p10": th["crel_p10"], "yacoe_p67": th["yacoe_p67"],
                    "fit_seasons": fit_seasons, "fit_rows": th["n"]})
                row.update({"applies_to": list(APPLIES_TO_PLAYER), "promoted": False, "action": "NONE",
                            "leg_adjust_pp": 0, "max_stake_change_usd": 0, "result": None,
                            "notes": NOTE_PLAYER})
                out.append(dict(row))
    for g in games:
        h, a = TM.get(g["home"]) or {}, TM.get(g["away"]) or {}
        hc, ac = h.get("team_croe8"), a.get("team_croe8")
        m = (hc + ac) / 2 if hc is not None and ac is not None else None
        lasts = [x for x in (h.get("last_t"), a.get("last_t")) if x is not None]
        mx = max(lasts) if lasts else None
        row = base(g, "game")
        row.update({
            "home_team": g["home"], "away_team": g["away"], "asof_through_week_code": mx,
            "asof_ok": (mx < slate_code) if mx is not None else None,
            "features": {"team_croe8_home": jq_round(hc, 10000), "team_croe8_away": jq_round(ac, 10000),
                         "two_team_croe8": jq_round(m, 10000), "home_window_games": h.get("n"),
                         "away_window_games": a.get("n"), "cut": SF21_CUT},
            "flags": ["SF21_LOW_CATCH_EFF"] if m is not None and m < SF21_CUT else [],
            "applies_to": ["alt_spread_favourite_ceiling"], "promoted": False, "action": "NONE",
            "leg_adjust_pp": 0, "max_stake_change_usd": 0, "result": None, "notes": NOTE_GAME})
        out.append(dict(row))
    return out


# --------------------------------------------------------------------------- post-mortem

def miss_class(y: int, act: Optional[Mapping], window_targets: float, window_games: int) -> Optional[str]:
    """Why a 0.90+ receiving floor missed (CLA-137 section 7.10). None when the leg hit.

    act = same-game {"tgt", "rec", "ex"} (ex = targets x depth-expected catch rate), or None
    when the player has no stat row.
    """
    if y == 1:
        return None
    if act is None or act["tgt"] == 0:
        return "zero_targets"
    if act["tgt"] <= 2:
        return "low_targets"
    if act["tgt"] < 0.6 * (window_targets / window_games):
        return "volume_short"
    if (act["ex"] - act["rec"]) >= 1:
        return "catch_shortfall"
    return "caught_but_short"


# --------------------------------------------------------------------------- consumer adapters

def validate_row(row: Mapping) -> List[str]:
    """Standing-rule checks every consumer should run before reading a row. Empty list = pass."""
    errs = []
    if row.get("schema_version") != SCHEMA_VERSION:
        errs.append("schema_version")
    if row.get("sport") != "NFL":
        errs.append("sport outside the six core sports feed for this module")
    if row.get("mode") != "shadow" or row.get("promoted") is not False or row.get("action") != "NONE":
        errs.append("row is not shadow-only")
    if row.get("leg_adjust_pp") != 0 or row.get("max_stake_change_usd") != 0:
        errs.append("row carries a probability or dollar change")
    if row.get("asof_ok") is False:
        errs.append("as-of guard failed: a feature game is not before the slate")
    if row.get("row_type") == "player" and row.get("notes_by_leg", {}).get("YES|floor|ge0.90"):
        errs.append("no YES-floor note is validated; the list must be empty")
    return errs


def kalshi_player_code(row: Mapping) -> str:
    """Team + first initial + surname letters as used in Kalshi NFL prop tickers (79 of 79 on 2026-12-26 quotes)."""
    name = re.sub(r" (Jr\.|Sr\.|III|II|IV)$", "", row["player_name"])
    parts = name.split(" ")
    up = lambda s: re.sub(r"[^A-Z]", "", s.upper())
    return KALSHI_TEAM.get(row["team"], row["team"]) + up(parts[0])[:1] + up("".join(parts[1:]))


def parse_kalshi_ticker(ticker: str) -> Optional[dict]:
    """KXNFLRECYDSPROT-26DEC27TBATL-TBCGODWIN14-50 -> series, family, teams, player code, rung."""
    parts = ticker.split("-")
    if len(parts) != 4:
        return None
    series, ev, player, rung = parts
    m = re.match(r"^\d{2}[A-Z]{3}\d{2}(?:\d{4})?([A-Z]+)$", ev)
    stem = series[:-4] if series.endswith("PROT") else series
    if not m or stem not in PROP_SERIES:
        return None
    return {"series": series, "is_prot": series.endswith("PROT"),
            "family": "rec_yards" if stem == "KXNFLRECYDS" else "receptions",
            "kalshi_teams": m.group(1), "player_code": re.sub(r"\d+$", "", player),
            "rung": int(rung)}


def index_for_parlay_builder(rows: Iterable[Mapping]) -> Dict[Tuple[str, str], Mapping]:
    return {(r["kalshi_teams"], kalshi_player_code(r)): r for r in rows if r.get("row_type") == "player"}


def lookup_leg(index: Mapping[Tuple[str, str], Mapping], ticker: str, side: str) -> dict:
    """What the parlay builder / pre-bet audit may read for one leg. Never a veto, never a price."""
    t = parse_kalshi_ticker(ticker)
    side = side.lower()
    out = {"ticker": ticker, "side": side, "matched": False, "notes": [], "action": "NONE",
           "leg_adjust_pp": 0, "max_stake_change_usd": 0, "prot_rule_ok": None, "status": "UNVERIFIED"}
    if t is None:
        return out
    # Standing rule: every YES player prop must be on the *PROT series.
    out["prot_rule_ok"] = (side != "yes") or t["is_prot"]
    row = index.get((t["kalshi_teams"], t["player_code"]))
    if row is None:
        return out
    key = ("YES|floor|ge0.90" if side == "yes"
           else "NO|rec_yards|ge0.90" if t["family"] == "rec_yards" else "NO|receptions|ge0.90")
    out.update({"matched": True, "notes": list(row["notes_by_leg"][key]), "player_id": row["player_id"],
                "feed_status": row["status"], "tie_break": row["tie_break"],
                "status": "FLAG" if row["notes_by_leg"][key] else "PASS"})
    if out["prot_rule_ok"] is False:
        out["status"] = "BLOCK"      # the standing rule blocks, not this module's features
    return out


def audit_context(rows: Iterable[Mapping], source: str = "") -> Dict[str, dict]:
    """Shape for research/preflight/prebet_audit.py: keyed "nfl:<espn_event_id>" like load_context()."""
    out: Dict[str, dict] = {}
    for r in rows:
        k = "nfl:%s" % r["espn_event_id"]
        d = out.setdefault(k, {"as_of": r["generated_at_utc"], "source": source, "game": None, "players": {}})
        if r["row_type"] == "game":
            d["game"] = {"flags": r["flags"], "features": r["features"]}
        else:
            d["players"][r["player_key"]] = {
                "player_name": r["player_name"], "status": r["status"], "flags": r["flags"],
                "notes_by_leg": r["notes_by_leg"], "role": r["role"], "features": r["features"],
                "charted": r["charted"]}
    return out


def index_for_dabble(rows: Iterable[Mapping]) -> Dict[Tuple[str, str], Mapping]:
    """Keyed (event_id, norm(name)) like build_dabble16_v2.py's roster index."""
    return {(str(r["espn_event_id"]), dabble_norm(r["player_name"])): r
            for r in rows if r.get("row_type") == "player"}


def dabble_slip_ok(legs: Sequence[Any]) -> bool:
    """Standing rule: a Dabble slip is always exactly 16 legs."""
    return len(legs) == 16


def order_no_ceiling_candidates(cands: Sequence[Mapping]) -> List[Mapping]:
    """Display-only ordering among NO yardage ceilings: rating to the nearest point first,
    then fewer shadow notes. cands: {"player_id", "p", "note_count"}. Not promoted (gate G1)."""
    return sorted(cands, key=lambda c: (-round(c["p"], 2), c.get("note_count") or 0, -c["p"]))


def next_player_when_capped(cands: Sequence[Mapping], capped_player_ids: Iterable[str]) -> Optional[Mapping]:
    """Standing rule: when the safer rung is at its exposure cap, move to a different player,
    never to a tighter rung of the same player."""
    capped = set(capped_player_ids)
    for c in order_no_ceiling_candidates(cands):
        if c["player_id"] not in capped:
            return c
    return None


# --------------------------------------------------------------------------- CLI

def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="CLA-227 NFL-11 shadow feed (never changes a bet)")
    ap.add_argument("--rp", required=True, help="receiver rows JSONL (stage_a_rp.jsonl)")
    ap.add_argument("--snaps", required=True, help="snap rows JSONL (g, tm, nk, op)")
    ap.add_argument("--curves", help="frozen curves JSON (curves_frozen.json); fitted on 2020-2021 if omitted")
    ap.add_argument("--roster", required=True)
    ap.add_argument("--games", required=True)
    ap.add_argument("--pff", required=True)
    ap.add_argument("--thresholds", required=True, help="thresholds_wf.jsonl")
    ap.add_argument("--season", type=int, required=True)
    ap.add_argument("--week", type=int, required=True)
    ap.add_argument("--generated-at", required=True, help="UTC timestamp written on every row")
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    rp = load_jsonl(a.rp)
    curves = load_jsonl(a.curves)[0]["E"] if a.curves else fit_curves(rp)
    prep = Prepared(rp, curves, [x for x in load_jsonl(a.snaps) if x.get("src") == "sn"])
    code = a.season * 100 + a.week
    th = {x["pos"]: x for x in load_jsonl(a.thresholds) if x.get("season") == a.season}
    rows = build_shadow_rows(prep.slate_rows(code, a.season), prep.team_rows(code, a.season),
                             load_jsonl(a.roster), [g for g in load_jsonl(a.games) if g.get("src") == "gm"],
                             [x for x in load_jsonl(a.pff) if x.get("src") == "pff"], th, code, a.season,
                             a.generated_at)
    bad = [e for r in rows for e in validate_row(r)]
    if bad:
        raise SystemExit("refusing to write: %s" % sorted(set(bad)))
    with open(a.out, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")
    print("wrote %d shadow rows to %s (every row: promoted=false, $0 change)" % (len(rows), a.out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
