#!/usr/bin/env python3
"""CLA-224 prototype: red-zone snap share (catalog NFL-08). Shadow only.

NOT EXECUTED in the CLA-224 session: the runner refused every Python call.
The logic below is a line-for-line port of the jq programs in README.md,
which WERE executed and produced every number in the report. The fixtures in
tests/ carry the jq outputs (tests/expected_*.json), so the first pytest run
is a cross-implementation check. Until that run passes, treat this file as an
executable specification, not as verified code.

Three tiers, always labelled on the output row:
  participation   exact share of offensive snaps inside the 20 / 10 / 5
                  (nflverse participation x play-by-play; 2023-2025 on disk,
                  2026 not yet published)
  playtext_proxy  what can be measured today: red-zone carries + targets from
                  ESPN play text, plus whole-game snap share from the weekly
                  snap counts, combined into an *estimate* of red-zone snaps
  none            no usable history

Read-only on inputs. No database, no network, no trading call.
Core functions use the standard library only; `load_participation_plays`
needs pandas + pyarrow.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

SCHEMA_VERSION = "cla224.nfl08.v1"
PROMOTED = False                      # constant; promotion criteria are in the report, section 7
WINDOW_GAMES = 6                      # team games in the look-back window
MIN_GAMES = 2                         # minimum prior covered team games
SNAP_GAMES = 4                        # player games in the snap-share mean
ZONES = {"rz": 20, "i10": 10, "i5": 5}            # yards-to-end-zone upper bounds (inclusive)
SHRINK = {"rz": 15.0, "i10": 8.0, "i5": 5.0}      # prior weight, in zone plays
TWIN_LAMBDA = 0.5                     # exponent on the concentration ratio; unfitted (report 2.3)
FLAG_LOW_SNAP = 0.35
FLAG_HIGH_SNAP = 0.80
TD_SNAP_OFFSET = {"a": 0.0003, "c": 0.4675, "center": 0.6}   # 2026 fold, trained on 2022-2025
TD_BASE_2026 = [-2.2658, 0.5906, 0.626, 0.4584, 0.3296, 0.2495, -0.1711, 0.0425, 0.0202]  # CLA-134 P5
APPLIES_TO = ["anytime_td_no", "td_2plus_no", "rush_yards_floor", "receiving_yards_floor", "receptions_floor"]
NOTE = "shadow only; proxy from play-text opportunities and whole-game snaps, not measured red-zone snaps"
PLAY_TYPES = {"Rush", "Rushing Touchdown", "Pass Reception", "Pass Incompletion",
              "Passing Touchdown", "Sack", "Pass Interception Return"}
STATUSES = {"OK_EXACT", "OK_PROXY", "OK_PROXY_STALE", "THIN_WINDOW", "NO_SNAP_HISTORY"}
TIERS = {"participation", "playtext_proxy", "none"}
FLAGS = {"LOW_SNAP_SHARE", "HIGH_SNAP_SHARE", "RZ_ROLE_CONCENTRATED", "RZ_ROLE_THIN",
         "GOAL_LINE_ROLE", "STALE_WINDOW", "THIN_WINDOW"}
FEATURE_KEYS = ["snap_share_l4", "snap_games", "snap_share_last", "team_opp_all", "team_opp_rz",
                "team_opp_i10", "team_opp_i5", "opp_all", "opp_rz", "opp_i10", "opp_i5", "opp_share",
                "rz_opp_share", "i10_opp_share", "i5_opp_share", "rz_conc", "i5_conc",
                "rz_snap_share_est", "i5_snap_share_est", "rz_snap_share", "i10_snap_share", "i5_snap_share"]
ROW_KEYS = ["schema_version", "generated_at_utc", "sport", "game_id", "season", "week", "team", "opponent",
            "away_team", "home_team", "espn_event_id", "kalshi_teams", "gameday", "gametime_et", "kickoff_utc",
            "player_id", "player_name", "player_short", "position", "tier", "status", "asof_through_week",
            "snap_through_week", "window_games", "features", "td_shadow", "market", "flags", "applies_to",
            "promoted", "action", "leg_adjust_pp", "max_stake_change_usd", "notes"]

_ELIG = re.compile(r"^.*reported in as eligible\.\s*")
_PAREN = re.compile(r"^(\([^)]*\)\s*)*")
_DIRECT = re.compile(r"^Direct snap to [A-Z][A-Za-z]*\.[A-Za-z'\-]+\.\s*")
_NAME = re.compile(r"^(?P<n>[A-Z][A-Za-z]*\.(St\. )?[A-Za-z'\-]+)")
_TARGET = re.compile(r"pass (incomplete )?(short |deep )?(left |middle |right )?(to|intended for) "
                     r"(?P<n>[A-Z][A-Za-z]*\.(St\. )?[A-Za-z'\-]+)")
_SUFFIX = re.compile(r"(jr|sr|iii|ii|iv)$")


# --------------------------------------------------------------------------- helpers
def name_key(full_name: str) -> str:
    """Letters-only lower-case key with a generational suffix removed ('John Smith Jr.' -> 'johnsmith')."""
    return _SUFFIX.sub("", re.sub(r"[^a-z]", "", full_name.lower()), count=1)


def short_key(short_name: str) -> str:
    """Upper-case letters only ('K.O'Neil' -> 'KONEIL'); matches the Kalshi player code after the team."""
    return re.sub(r"[^A-Z]", "", short_name.upper())


def team_fix(abbr: str) -> str:
    return {"WSH": "WAS", "LAR": "LA"}.get(abbr, abbr)


def _num(v: Any) -> Optional[float]:
    if v is None or v == "" or v == "NA":
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(f) else f


def _r4(v: Optional[float]) -> Optional[float]:
    # half-up, like jq's round on positive values (Python's round() is half-to-even)
    return None if v is None else math.floor(v * 10000 + 0.5) / 10000


def clip01(v: float) -> float:
    return 0.0 if v < 0 else 1.0 if v > 1 else v


# --------------------------------------------------------------------------- tier B, step 1: play text
def parse_play(play: Mapping[str, Any]) -> Optional[Dict[str, Any]]:
    """One ESPN play -> {team_id, y, kind, td, name} or None when the play is not a scrimmage run/pass/sack."""
    typ = ((play.get("type") or {}).get("text")) or ""
    start = play.get("start") or {}
    y = start.get("yardsToEndzone")
    team_id = (start.get("team") or {}).get("id")
    if typ not in PLAY_TYPES or y is None or team_id is None:
        return None
    text = (play.get("text") or "").lstrip()
    kind = "R" if typ.startswith("Rush") else "S" if typ == "Sack" else "P"
    name = None
    if kind == "R":
        t = _ELIG.sub("", text, count=1)          # trap: "X reported in as eligible." names a lineman
        t = _PAREN.sub("", t, count=1)
        t = _DIRECT.sub("", t, count=1)
        m = _NAME.match(t)
        name = m.group("n") if m else None
    elif kind == "P":
        m = _TARGET.search(text)
        name = m.group("n") if m else None
    return {"team_id": team_id, "y": y, "kind": kind, "td": 1 if "Touchdown" in typ else 0, "name": name}


def parse_espn_summary(summary: Mapping[str, Any]) -> List[Dict[str, Any]]:
    """ESPN summary JSON -> one row per team with zone play counts and per-name opportunities (README P1)."""
    header = summary.get("header") or {}
    comps = ((header.get("competitions") or [{}])[0].get("competitors")) or []
    teams = {c["team"]["id"]: team_fix(c["team"]["abbreviation"]) for c in comps}
    plays: List[Dict[str, Any]] = []
    for drive in ((summary.get("drives") or {}).get("previous")) or []:
        for raw in drive.get("plays") or []:
            p = parse_play(raw)
            if p is not None:
                p["tm"] = teams.get(p["team_id"])
                plays.append(p)
    out = []
    for tm in sorted({p["tm"] for p in plays}, key=lambda s: (s is None, s or "")):
        tp = [p for p in plays if p["tm"] == tm]
        names = sorted({p["name"] for p in tp if p["name"] is not None})
        pls = []
        for n in names:
            mine = [p for p in tp if p["name"] == n]
            def c(kind: str, ymax: int = 10 ** 6) -> int:
                return sum(1 for p in mine if p["kind"] == kind and p["y"] <= ymax)
            pls.append({"n": n, "car": c("R"), "tgt": c("P"), "rzc": c("R", 20), "rzt": c("P", 20),
                        "xc": c("R", 10), "xt": c("P", 10), "vc": c("R", 5), "vt": c("P", 5),
                        "td": sum(p["td"] for p in mine),
                        "rztd": sum(1 for p in mine if p["td"] == 1 and p["y"] <= 20)})
        out.append({"gid": header.get("id"), "w": header.get("week"), "st": (header.get("season") or {}).get("type"),
                    "tm": tm, "tp": len(tp),
                    "trz": sum(1 for p in tp if p["y"] <= 20), "t10": sum(1 for p in tp if p["y"] <= 10),
                    "t5": sum(1 for p in tp if p["y"] <= 5),
                    "trzr": sum(1 for p in tp if p["y"] <= 20 and p["kind"] == "R"),
                    "noname": sum(1 for p in tp if p["name"] is None and p["kind"] != "S"),
                    "pls": pls})
    return out


def attach_ids(team_rows: Iterable[Mapping[str, Any]], weekly: Iterable[Mapping[str, Any]]) -> List[Dict[str, Any]]:
    """Join play-text names to player ids through the weekly stat file (README P3).

    weekly rows need: pid, sn (short name), pos, w, tm, g, car, tgt. Match on week|team|short name, then on
    first initial + surname. Unmatched names keep pid None and still count in the team totals.
    """
    def nrm(sn: str) -> str:
        return sn[0:1] + "." + ".".join(sn.split(".")[1:])
    exact, loose, team_week = {}, {}, {}
    for r in weekly:
        exact[(r["w"], r["tm"], r["sn"])] = r
        loose[(r["w"], r["tm"], nrm(r["sn"]))] = r
        tw = team_week.setdefault((r["w"], r["tm"]), {"car": 0, "tgt": 0, "g": None})
        tw["car"] += r.get("car", 0); tw["tgt"] += r.get("tgt", 0); tw["g"] = r.get("g")
    seen, out = set(), []
    for e in team_rows:
        key = (e["gid"], e["tm"])
        if key in seen:
            continue
        seen.add(key)
        tw = team_week.get((e["w"], e["tm"]))
        pls = []
        for p in e["pls"]:
            m = exact.get((e["w"], e["tm"], p["n"])) or loose.get((e["w"], e["tm"], nrm(p["n"])))
            pls.append({**p, "pid": m["pid"] if m else None, "pos": m["pos"] if m else None})
        out.append({"gid": e["gid"], "g": tw["g"] if tw else None, "w": e["w"], "tm": e["tm"], "tp": e["tp"],
                    "trz": e["trz"], "t10": e["t10"], "t5": e["t5"],
                    "ecar": sum(p["car"] for p in pls), "etgt": sum(p["tgt"] for p in pls),
                    "wcar": tw["car"] if tw else None, "wtgt": tw["tgt"] if tw else None,
                    "erz": sum(p["rzc"] + p["rzt"] for p in pls), "e10": sum(p["xc"] + p["xt"] for p in pls),
                    "e5": sum(p["vc"] + p["vt"] for p in pls), "pls": pls})
    return out


# --------------------------------------------------------------------------- tier B, step 2: as-of rows
def twin(snap_share: Optional[float], zone_share: float, opp_share: float, lam: float = TWIN_LAMBDA) -> Optional[float]:
    """Estimated zone snap share = snap share x (zone opportunity share / overall opportunity share)^lam, in [0, 1].

    lam = 1 assumes the player's opportunities per snap are the same inside and outside the zone.
    lam = 0 returns the whole-game snap share. The default 0.5 is a prior, not a fit (report 2.3).
    """
    if snap_share is None or opp_share is None or opp_share <= 0:
        return None
    return clip01(snap_share * (zone_share / opp_share) ** lam)


def asof_proxy_rows(team_games: Iterable[Mapping[str, Any]], snaps: Iterable[Mapping[str, Any]],
                    id_names: Mapping[str, str], targets: Iterable[Mapping[str, Any]],
                    window: int = WINDOW_GAMES, min_games: int = MIN_GAMES, snap_games: int = SNAP_GAMES,
                    lam: float = TWIN_LAMBDA) -> List[Dict[str, Any]]:
    """Strictly-prior features for every (target game, team, player seen in the window). README F2.

    team_games: attach_ids() rows. snaps: {tm, nk, w, op, os} rows of one season. id_names: pid -> full name.
    targets: schedule rows {g, w, gameday, away, home}. Only team games with week < target week are read.
    """
    by_team: Dict[str, List[Mapping[str, Any]]] = defaultdict(list)
    for tg in team_games:
        by_team[tg["tm"]].append(tg)
    for v in by_team.values():
        v.sort(key=lambda r: r["w"])
    snap_ix: Dict[Tuple[str, str], List[Mapping[str, Any]]] = defaultdict(list)
    for s in snaps:
        snap_ix[(s["tm"], s["nk"])].append(s)
    out: List[Dict[str, Any]] = []
    for gm in targets:
        for tm in (gm["away"], gm["home"]):
            hist = [r for r in by_team.get(tm, []) if r["w"] < gm["w"]][-window:]
            if len(hist) < min_games:
                continue
            assert all(r["w"] < gm["w"] for r in hist)                 # point-in-time guard
            t_all = sum(r["ecar"] + r["etgt"] for r in hist)
            t_rz, t_10, t_5 = (sum(r[k] for r in hist) for k in ("erz", "e10", "e5"))
            if t_all <= 0:
                continue
            agg: Dict[str, Dict[str, Any]] = {}
            for r in hist:
                for p in r["pls"]:
                    if p.get("pid") is None:
                        continue
                    a = agg.setdefault(p["pid"], {"n": p["n"], "pos": p.get("pos"), "gp": 0,
                                                  "pall": 0, "prz": 0, "p10": 0, "p5": 0})
                    a["gp"] += 1
                    a["pall"] += p["car"] + p["tgt"]
                    a["prz"] += p["rzc"] + p["rzt"]
                    a["p10"] += p["xc"] + p["xt"]
                    a["p5"] += p["vc"] + p["vt"]
            for pid in sorted(agg):
                a = agg[pid]
                nm = id_names.get(pid)
                sh = sorted((s for s in snap_ix.get((tm, name_key(nm)), []) if s["w"] < gm["w"]),
                            key=lambda s: s["w"])[-snap_games:] if nm else []
                sn4 = sum(s["op"] for s in sh) / len(sh) if sh else None
                ash = a["pall"] / t_all
                rzs = (a["prz"] + SHRINK["rz"] * ash) / (t_rz + SHRINK["rz"])
                s10 = (a["p10"] + SHRINK["i10"] * ash) / (t_10 + SHRINK["i10"])
                s5 = (a["p5"] + SHRINK["i5"] * ash) / (t_5 + SHRINK["i5"])
                out.append({"g": gm["g"], "w": gm["w"], "gameday": gm.get("gameday"), "tm": tm,
                            "opp": gm["home"] if tm == gm["away"] else gm["away"],
                            "pid": pid, "sn": a["n"], "nm": nm, "pos": a["pos"],
                            "z": {"ng": len(hist), "lastw": hist[-1]["w"], "gp": a["gp"], "Tall": t_all,
                                  "Trz": t_rz, "T10": t_10, "T5": t_5, "pall": a["pall"], "prz": a["prz"],
                                  "p10": a["p10"], "p5": a["p5"], "ash": ash, "rzs": rzs, "s10": s10, "s5": s5,
                                  "conc": rzs / ash, "conc5": s5 / ash, "sn4": sn4, "sn_n": len(sh),
                                  "sn1": sh[-1]["op"] if sh else None, "sn_lastw": sh[-1]["w"] if sh else None,
                                  "rz_snap_est": twin(sn4, rzs, ash, lam), "i5_snap_est": twin(sn4, s5, ash, lam)}})
    return out


# --------------------------------------------------------------------------- tier A: exact snaps
def zone_counts_from_participation(plays: Iterable[Mapping[str, Any]]) -> Tuple[Dict, Dict]:
    """Exact snap counts by zone. plays: nflverse play-by-play rows already joined to participation.

    Needs game_id, posteam, play_type, yardline_100, qb_kneel, qb_spike, two_point_attempt, offense_players
    (';'-separated GSIS ids). A play with no participation record is dropped from numerator AND denominator.
    Returns (player[(game_id, team, gsis_id)], team[(game_id, team)]) -> Counter(all, rz, i10, i5).
    """
    team: Dict[Tuple[str, str], Counter] = defaultdict(Counter)
    player: Dict[Tuple[str, str, str], Counter] = defaultdict(Counter)
    for p in plays:
        if p.get("play_type") not in ("run", "pass"):
            continue
        if any((_num(p.get(k)) or 0) == 1 for k in ("qb_kneel", "qb_spike", "two_point_attempt")):
            continue
        y, tm, op = _num(p.get("yardline_100")), p.get("posteam"), p.get("offense_players")
        if y is None or not tm or not isinstance(op, str):
            continue
        ids = [x.strip() for x in op.split(";") if x.strip()]
        if not ids:
            continue
        zs = ["all"] + [z for z, ymax in ZONES.items() if y <= ymax]
        for z in zs:
            team[(p["game_id"], tm)][z] += 1
        for pid in ids:
            for z in zs:
                player[(p["game_id"], tm, pid)][z] += 1
    return dict(player), dict(team)


def exact_asof(player: Mapping, team_counts: Mapping, team_game_order: Sequence[str], team: str,
               target_index: int, window: int = WINDOW_GAMES, min_games: int = MIN_GAMES) -> List[Dict[str, Any]]:
    """Shrunk exact shares for the game at team_game_order[target_index], from earlier games only."""
    hist = list(team_game_order[max(0, target_index - window):target_index])
    if len(hist) < min_games:
        return []
    tsum: Counter = Counter()
    for g in hist:
        tsum.update(team_counts.get((g, team), {}))
    if not tsum["all"]:
        return []
    hset = set(hist)
    psum: Dict[str, Counter] = defaultdict(Counter)
    for (g, tm, pid), c in player.items():
        if tm == team and g in hset:
            psum[pid].update(c)
    rows = []
    for pid in sorted(psum):
        c = psum[pid]
        gs = c["all"] / tsum["all"]
        row: Dict[str, Any] = {"player_id": pid, "window_games": len(hist), "all": c["all"], "game_snap_share": gs}
        for z in ZONES:
            share = (c[z] + SHRINK[z] * gs) / (tsum[z] + SHRINK[z])
            row.update({z: c[z], f"{z}_team_snaps": tsum[z], f"{z}_snap_share": share, f"{z}_snap_tilt": share - gs})
        rows.append(row)
    return rows


def load_participation_plays(pbp_csv_gz: str, participation_parquet: str) -> List[Dict[str, Any]]:
    """pandas loader for one season (2023-2025 files are on disk). Not exercised in CLA-224."""
    import pandas as pd  # local import: the core stays standard-library only
    cols = ["game_id", "play_id", "season", "week", "posteam", "yardline_100", "play_type",
            "qb_kneel", "qb_spike", "two_point_attempt"]
    pbp = pd.read_csv(pbp_csv_gz, usecols=cols, low_memory=False)
    part = pd.read_parquet(participation_parquet)
    gid = "nflverse_game_id" if "nflverse_game_id" in part.columns else "game_id"
    assert "offense_players" in part.columns, list(part.columns)[:20]
    part = part.rename(columns={gid: "game_id"})[["game_id", "play_id", "offense_players"]]
    df = pbp.merge(part.drop_duplicates(["game_id", "play_id"]), on=["game_id", "play_id"], how="left")
    df = df.astype(object).where(df.notna(), None)
    return df.to_dict("records")


def twin_fidelity(pairs: Iterable[Tuple[float, float]]) -> Dict[str, Any]:
    """Pearson r between the proxy estimate and the exact share on the same player-games (promotion test P1)."""
    kept = [(a, b) for a, b in pairs if a is not None and b is not None]
    n = len(kept)
    if n < 3:
        return {"n": n, "r": None}
    xs, ys = [a for a, _ in kept], [b for _, b in kept]
    mx, my = sum(xs) / n, sum(ys) / n
    sxy = sum((a - mx) * (b - my) for a, b in zip(xs, ys))
    sxx, syy = sum((a - mx) ** 2 for a in xs), sum((b - my) ** 2 for b in ys)
    return {"n": n, "r": sxy / math.sqrt(sxx * syy) if sxx > 0 and syy > 0 else None}


# --------------------------------------------------------------------------- shadow rows
def td_snap_adjust(p_base: Optional[float], snap_share: Optional[float]) -> Optional[float]:
    """Research-only offset: logit(p) + a + c * (snap share - 0.6). Does not beat the baseline on Brier (report 5.2)."""
    if p_base is None or snap_share is None or not 0 < p_base < 1:
        return None
    z = math.log(p_base / (1 - p_base)) + TD_SNAP_OFFSET["a"] + TD_SNAP_OFFSET["c"] * (snap_share - TD_SNAP_OFFSET["center"])
    return 1 / (1 + math.exp(-z))


def flags_for(z: Mapping[str, Any], week: int) -> List[str]:
    f = []
    if z.get("sn4") is not None and z.get("sn_n", 0) >= 2 and z["sn4"] < FLAG_LOW_SNAP:
        f.append("LOW_SNAP_SHARE")
    if z.get("sn4") is not None and z["sn4"] >= FLAG_HIGH_SNAP:
        f.append("HIGH_SNAP_SHARE")
    if z["conc"] >= 1.25 and z["prz"] >= 4:
        f.append("RZ_ROLE_CONCENTRATED")
    if z["conc"] <= 0.75 and z["pall"] >= 15:
        f.append("RZ_ROLE_THIN")
    if z["p5"] >= 3 and z["s5"] >= 0.25:
        f.append("GOAL_LINE_ROLE")
    if z["lastw"] < week - 1:
        f.append("STALE_WINDOW")
    if z["ng"] < 4:
        f.append("THIN_WINDOW")
    return f


def status_for(z: Mapping[str, Any], week: int) -> str:
    if z.get("sn4") is None:
        return "NO_SNAP_HISTORY"
    if z["ng"] < 4:
        return "THIN_WINDOW"
    return "OK_PROXY_STALE" if z["lastw"] < week - 1 else "OK_PROXY"


def kickoff_utc(gameday: str, gametime_et: str, utc_offset_hours: int = -5) -> datetime:
    """Eastern kickoff -> UTC. The default offset is standard time (November to March); pass -4 in daylight time."""
    local = datetime.strptime(f"{gameday}T{gametime_et}", "%Y-%m-%dT%H:%M")
    return (local - timedelta(hours=utc_offset_hours)).replace(tzinfo=timezone.utc)


def make_shadow_row(r: Mapping[str, Any], game: Mapping[str, Any], generated_at: datetime,
                    p_td_base: Optional[float] = None, prior_games: Optional[int] = None,
                    implied_team_total: Optional[float] = None, quote: Optional[Mapping[str, Any]] = None,
                    espn_event_id: Optional[str] = None, kalshi_teams: Optional[str] = None,
                    exact: Optional[Mapping[str, Any]] = None) -> Optional[Dict[str, Any]]:
    """One asof_proxy_rows() row -> one schema row, or None when the game has already kicked off."""
    ko = kickoff_utc(game["gameday"], game["gametime_et"])
    if ko <= generated_at:
        return None
    z = r["z"]
    q = td_snap_adjust(p_td_base, z.get("sn4"))
    iso = "%Y-%m-%dT%H:%M:%SZ"
    row = {
        "schema_version": SCHEMA_VERSION, "generated_at_utc": generated_at.strftime(iso), "sport": "NFL",
        "game_id": r["g"], "season": int(str(r["g"])[0:4]), "week": r["w"], "team": r["tm"], "opponent": r["opp"],
        "away_team": game["away"], "home_team": game["home"], "espn_event_id": espn_event_id,
        "kalshi_teams": kalshi_teams, "gameday": game["gameday"], "gametime_et": game["gametime_et"],
        "kickoff_utc": ko.strftime(iso), "player_id": r["pid"], "player_name": r.get("nm"),
        "player_short": r["sn"], "position": r.get("pos"),
        "tier": "participation" if exact else "playtext_proxy",
        "status": "OK_EXACT" if exact else status_for(z, r["w"]),
        "asof_through_week": z["lastw"], "snap_through_week": z.get("sn_lastw"), "window_games": z["ng"],
        "features": {
            "snap_share_l4": _r4(z.get("sn4")), "snap_games": z.get("sn_n", 0), "snap_share_last": z.get("sn1"),
            "team_opp_all": z["Tall"], "team_opp_rz": z["Trz"], "team_opp_i10": z["T10"], "team_opp_i5": z["T5"],
            "opp_all": z["pall"], "opp_rz": z["prz"], "opp_i10": z["p10"], "opp_i5": z["p5"],
            "opp_share": _r4(z["ash"]), "rz_opp_share": _r4(z["rzs"]), "i10_opp_share": _r4(z["s10"]),
            "i5_opp_share": _r4(z["s5"]), "rz_conc": _r4(z["conc"]), "i5_conc": _r4(z["conc5"]),
            "rz_snap_share_est": _r4(z.get("rz_snap_est")), "i5_snap_share_est": _r4(z.get("i5_snap_est")),
            "rz_snap_share": _r4(exact["rz_snap_share"]) if exact else None,
            "i10_snap_share": _r4(exact["i10_snap_share"]) if exact else None,
            "i5_snap_share": _r4(exact["i5_snap_share"]) if exact else None,
        },
        "td_shadow": {"p_td_base": _r4(p_td_base), "p_td_snap": _r4(q),
                      "no_td_p_snap": _r4(1 - q) if q is not None else None,
                      "implied_team_total": implied_team_total, "prior_games": prior_games},
        "market": None if not quote else {
            "td1_ticker": quote["ticker"], "td1_yes_bid": quote["yb"], "td1_yes_ask": quote["ya"],
            "td1_no_ask": quote["na"], "td1_no_mid": _r4(1 - (quote["yb"] + quote["ya"]) / 2),
            "quote_fetched_at": quote.get("ft")},
        "flags": flags_for(z, r["w"]), "applies_to": list(APPLIES_TO),
        "promoted": PROMOTED, "action": "NONE", "leg_adjust_pp": 0.0, "max_stake_change_usd": 0.0, "notes": NOTE,
    }
    validate_shadow_row(row)
    return row


def validate_shadow_row(row: Mapping[str, Any]) -> None:
    """Raise ValueError on any row a consumer must not trust. Called on write; consumers should call it on read."""
    if list(row.keys()) != ROW_KEYS:
        raise ValueError(f"key set or order differs: {sorted(set(row) ^ set(ROW_KEYS))}")
    if row["schema_version"] != SCHEMA_VERSION or row["sport"] != "NFL":
        raise ValueError("wrong schema version or sport (six core sports only; this feed is NFL)")
    if row["promoted"] is not False or row["action"] != "NONE":
        raise ValueError("shadow rows must carry promoted=false and action=NONE")
    if row["leg_adjust_pp"] != 0 or row["max_stake_change_usd"] != 0:
        raise ValueError("shadow rows must not move a probability or a dollar stake")
    if row["tier"] not in TIERS or row["status"] not in STATUSES:
        raise ValueError("unknown tier or status")
    if not set(row["flags"]) <= FLAGS:
        raise ValueError(f"unknown flag: {sorted(set(row['flags']) - FLAGS)}")
    if list(row["features"].keys()) != FEATURE_KEYS:
        raise ValueError("feature key set differs")
    if row["kickoff_utc"] <= row["generated_at_utc"]:
        raise ValueError("row written for a game that has kicked off")
    if row["tier"] != "participation" and any(row["features"][k] is not None
                                               for k in ("rz_snap_share", "i10_snap_share", "i5_snap_share")):
        raise ValueError("exact snap shares may only be filled on the participation tier")
    for k, v in row["features"].items():
        if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
            raise ValueError(f"non-finite feature {k}")
        if k.endswith(("_share", "_share_l4", "_share_last", "_est")) and v is not None and not 0 <= v <= 1:
            raise ValueError(f"share out of range: {k}={v}")


def rank_alternatives(rows: Iterable[Mapping[str, Any]], game_id: str,
                      exclude_player_ids: Iterable[str] = ()) -> List[Mapping[str, Any]]:
    """Other players in the same game for a NO-touchdown leg, best shadow NO probability first.

    For the exposure-cap rule: when a player's safer rung is capped, the builder switches to a different player
    from this list. It never returns a tighter rung on the same player. Ordering only; it selects nothing.
    """
    skip = set(exclude_player_ids)
    cand = [r for r in rows if r["game_id"] == game_id and r["player_id"] not in skip
            and r["td_shadow"]["no_td_p_snap"] is not None and "STALE_WINDOW" not in r["flags"]]
    return sorted(cand, key=lambda r: (-r["td_shadow"]["no_td_p_snap"], r["player_id"]))


# --------------------------------------------------------------------------- CLI
def _read_jsonl(path: str) -> List[Dict[str, Any]]:
    with open(path) as fh:
        return [json.loads(line) for line in fh if line.strip()]


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="CLA-224 red-zone snap share prototype (shadow only)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("parse", help="ESPN summaries -> team-game rows (JSONL)")
    a.add_argument("--summaries", nargs="+", required=True)
    a.add_argument("--out", required=True)
    b = sub.add_parser("asof", help="team-game rows + snaps + names + schedule -> as-of rows (JSONL)")
    for name in ("team-games", "snaps", "weekly", "schedule", "out"):
        b.add_argument(f"--{name}", required=True)
    args = ap.parse_args(argv)
    if args.cmd == "parse":
        rows = [r for p in args.summaries for r in parse_espn_summary(json.loads(Path(p).read_text()))]
    else:
        weekly = _read_jsonl(args.weekly)
        rows = asof_proxy_rows(_read_jsonl(args.team_games), _read_jsonl(args.snaps),
                               {r["pid"]: r["nm"] for r in weekly if r.get("pid") and r.get("nm")},
                               _read_jsonl(args.schedule))
    with open(args.out, "w") as fh:
        for r in rows:
            fh.write(json.dumps(r, allow_nan=False) + "\n")
    print(f"wrote {len(rows)} rows to {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
