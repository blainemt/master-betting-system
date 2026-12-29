#!/usr/bin/env python3
"""CLA-251 bench-depth minutes stability: shadow feature builder (prototype).

Research prototype. Reads only JSON / JSONL box-score files, opens no SQLite
database, calls no network or trading API, and writes only the --out file.
Every feature for slate date d uses games with a slate date strictly before d.

Layouts understood
  slim game  {id, dt (UTC ISO), teams:[{a, s, ha}], players:[{t, id, n, s, min}]}
             (research/claude_architect/reports/CLA-147_scripts/g147.jsonl)
  ESPN NBA summary json (data/raw/nba_v2/summary/<event>.json) via load_espn_summary
  NCAAB      CLA-069 pbp_game_2027.jsonl + CLA-044 analysis_2027.jsonl via ncaab_team_rows

CLI
  python3 bench_minutes_stability.py shadow --box g147.jsonl --targets targets.jsonl \
      --slate 2026-12-27 --out shadow.jsonl
  python3 bench_minutes_stability.py selftest --box g147.jsonl --ref nba_bench_state.jsonl
"""
import argparse
import json
import math
import re
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone

SCHEMA = "cla251.bench_minutes_stability.v1"

# ---- frozen constants (CLA-161 section 3; none re-tuned here) -----------------
CFG = {
    "NBA": dict(window=10, min_games=5, blowout=15,
                z=dict(bsd=(13.86, 4.43), bpl=(7.22, 1.44), jac=(0.79, 0.07), stchg=(0.68, 0.43))),
    "NCAAB": dict(window=8, min_games=4, blowout=20,
                  z=dict(bsd=(17.12, 6.52), bpl=(6.08, 1.50), jac=(0.77, 0.09), stchg=(0.50, 0.46))),
}
ROT_MINUTES = 10          # a rotation player played at least this many minutes
PLAYER_WINDOW = 10        # last games the player appeared in
PLAYER_MIN_GAMES = 5
STARTER_RATE = 0.5        # share of window games started
VOL_SD_CUT = 6.0          # sample SD of minutes, flag_vol_starter
DEEP_ROT_CUT = 9.6        # mean count of 10+ minute players, flag_deep_rot
SHORT_GAME_GAP = 8.0      # a window game this far under the window mean is "short"
MIN_DEV_TAG = 4.0         # post-mortem: minutes this far from the window mean
STALE_DAYS = 7            # player state older than this is marked STALE
SLATE_OFFSET_H = 10       # slate date = tip (UTC) minus 10 hours


# ---- small numerics -----------------------------------------------------------
def mean(v):
    return sum(v) / len(v) if v else None


def sd(v):
    """Sample standard deviation; None under two values."""
    if len(v) < 2:
        return None
    m = sum(v) / len(v)
    return math.sqrt(sum((x - m) ** 2 for x in v) / (len(v) - 1))


def median(v):
    if not v:
        return None
    s = sorted(v)
    n = len(s)
    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2


def jaccard(a, b):
    a, b = set(a), set(b)
    u = a | b
    return len(a & b) / len(u) if u else None


def slate_date(dt_iso):
    t = datetime.strptime(dt_iso[:16], "%Y-%m-%dT%H:%M").replace(tzinfo=timezone.utc)
    return (t - timedelta(hours=SLATE_OFFSET_H)).strftime("%Y-%m-%d")


def days_between(a, b):
    fa = datetime.strptime(a, "%Y-%m-%d")
    fb = datetime.strptime(b, "%Y-%m-%d")
    return (fb - fa).days


def name_key(name):
    """Letters-only lowercase key used by the repo's leg panels."""
    return re.sub(r"[^a-z]", "", (name or "").lower())


def kalshi_token(name):
    """First initial + surname, upper case letters only (heuristic; see report 6.4)."""
    parts = [re.sub(r"[^A-Za-z]", "", p) for p in (name or "").split()]
    parts = [p for p in parts if p]
    if len(parts) < 2:
        return None
    last = parts[-1]
    if last.lower() in ("jr", "sr", "ii", "iii", "iv") and len(parts) >= 3:
        last = parts[-2]
    return (parts[0][0] + last).upper()


# ---- loaders ------------------------------------------------------------------
def load_jsonl(path):
    with open(path) as fh:
        return [json.loads(x) for x in fh if x.strip()]


def load_espn_summary(path):
    """ESPN NBA summary json -> slim game dict, or None when the game is not final."""
    with open(path) as fh:
        s = json.load(fh)
    comp = s["header"]["competitions"][0]
    if comp.get("status", {}).get("type", {}).get("name") != "STATUS_FINAL":
        return None
    teams = [{"a": c["team"]["abbreviation"], "tid": c["team"].get("id"),
              "ha": c.get("homeAway"), "s": int(c.get("score") or 0)}
             for c in comp["competitors"]]
    players = []
    for blk in s.get("boxscore", {}).get("players", []):
        ab = blk["team"]["abbreviation"]
        for grp in blk.get("statistics", []):
            names = grp.get("names") or grp.get("labels") or []
            mi = names.index("MIN") if "MIN" in names else 0
            for a in grp.get("athletes", []):
                st = a.get("stats") or []
                try:
                    mins = int(float(st[mi])) if st else 0
                except (ValueError, IndexError):
                    mins = 0
                players.append({"t": ab, "id": str(a["athlete"]["id"]),
                                "n": a["athlete"].get("displayName"),
                                "s": bool(a.get("starter")), "min": mins})
    return {"id": str(s["header"]["id"]), "dt": comp["date"], "teams": teams, "players": players}


def team_game_rows(game):
    """One row per team for one finished slim game."""
    rows = []
    sdt = slate_date(game["dt"])
    for t in game["teams"]:
        opp = [o for o in game["teams"] if o["a"] != t["a"]][0]
        pl = [(str(p["id"]), 1 if p.get("s") else 0, p.get("min") or 0)
              for p in game["players"] if p["t"] == t["a"] and (p.get("min") or 0) > 0]
        rows.append(_row(game["id"], sdt, game["dt"], t["a"], opp["a"], t["s"] - opp["s"], pl))
    return rows


def _row(gid, sdt, order, team, opp, margin, pl):
    return {"g": gid, "sd": sdt, "ord": order, "t": team, "opp": opp, "mar": margin, "pl": pl,
            "bm": sum(m for _, s, m in pl if s == 0),
            "rot": sorted(i for i, _, m in pl if m >= ROT_MINUTES),
            "st": sorted(i for i, s, _ in pl if s == 1)}


def ncaab_team_rows(pbp_rows, analysis_rows):
    """CLA-069 player lists + CLA-044 game table -> team-game rows (Eastern day as slate)."""
    meta = {str(r["id"]): r for r in analysis_rows if r.get("day")}
    out = []
    for g in pbp_rows:
        m = meta.get(str(g["id"]))
        if not m or not g.get("pl"):
            continue
        tids = list(g["pl"].keys())
        if len(tids) != 2:
            continue
        for tid in tids:
            other = [x for x in tids if x != tid][0]
            is_home = str(m.get("h_id")) == str(tid)
            mh = m.get("mh")
            mar = None if mh is None else (mh if is_home else -mh)
            pl = [(str(p[0]), int(p[1]), p[2]) for p in g["pl"][tid] if (p[2] or 0) > 0]
            out.append(_row(str(g["id"]), m["day"], (m.get("dayn"), str(g["id"])), str(tid),
                            str(other), mar, pl))
    return out


# ---- team state ---------------------------------------------------------------
def bench_state(window, sport="NBA"):
    """Team bench-stability state from that team's games, oldest first."""
    cfg = CFG[sport]
    if len(window) < cfg["min_games"]:
        return None
    bm = [w["bm"] for w in window]
    n10 = [len(w["rot"]) for w in window]
    jac = [jaccard(window[k]["rot"], window[k - 1]["rot"]) for k in range(1, len(window))]
    jac = [j for j in jac if j is not None]
    stc = [len(set(window[k]["st"]) - set(window[k - 1]["st"])) for k in range(1, len(window))]
    nb = [w["bm"] for w in window if w["mar"] is not None and abs(w["mar"]) < cfg["blowout"]]
    bench_sds = []
    for pid in sorted({i for w in window for i, _, _ in w["pl"]}):
        seen = [s for w in window for i, s, _ in w["pl"] if i == pid]
        if len(seen) < 3 or sum(seen) / len(seen) >= 0.5:
            continue
        mins = []
        for w in window:
            hit = [m for i, _, m in w["pl"] if i == pid]
            mins.append(hit[0] if hit else 0)
        if sum(mins) / len(mins) >= 5:
            bench_sds.append(sd(mins))
    st = {"n": len(window), "bsd": sd(bm), "bmm": mean(bm),
          "bsdnb": sd(nb) if len(nb) >= 4 else None,
          "n10m": mean(n10), "n10sd": sd(n10), "jac": mean(jac), "stchg": mean(stc),
          "bpl": mean(bench_sds) if bench_sds else None, "nbp": len(bench_sds)}
    st["inst"] = instability_index(st, sport)
    return st


def instability_index(st, sport="NBA"):
    """Mean of four z-scores (bsd, bpl, -jac, stchg); None when any part is missing."""
    z = CFG[sport]["z"]
    parts = []
    for k, sign in (("bsd", 1), ("bpl", 1), ("jac", -1), ("stchg", 1)):
        v = st.get(k)
        if v is None:
            return None
        parts.append(sign * (v - z[k][0]) / z[k][1])
    return sum(parts) / 4


class BoxIndex:
    """As-of lookup over finished games. Build once per slate, query per player."""

    def __init__(self, team_rows, sport="NBA"):
        self.sport = sport
        self.by_team = defaultdict(list)
        self.by_player = defaultdict(list)
        for r in team_rows:
            self.by_team[r["t"]].append(r)
        for t in self.by_team:
            self.by_team[t].sort(key=lambda r: r["ord"])
            for r in self.by_team[t]:
                for pid, s, m in r["pl"]:
                    self.by_player[pid].append((r["sd"], r["t"], s, m, r["mar"], r["g"]))
        for p in self.by_player:
            self.by_player[p].sort(key=lambda h: h[0])
        self.max_slate = max((r["sd"] for r in team_rows), default=None)

    @classmethod
    def from_games(cls, games, sport="NBA"):
        rows = []
        for g in games:
            rows.extend(team_game_rows(g))
        return cls(rows, sport)

    def team_state(self, team, slate):
        """State after the team's last game with slate date < slate."""
        prior = [r for r in self.by_team.get(team, []) if r["sd"] < slate]
        if not prior:
            return None, None
        return bench_state(prior[-CFG[self.sport]["window"]:], self.sport), prior[-1]["sd"]

    def player_state(self, player_id, slate):
        hist = [h for h in self.by_player.get(str(player_id), []) if h[0] < slate]
        if not hist:
            return None
        h10 = hist[-PLAYER_WINDOW:]
        mins = [h[3] for h in h10]
        blow = CFG[self.sport]["blowout"]
        nb = [h[3] for h in h10 if h[4] is not None and abs(h[4]) < blow]
        pmm = mean(mins)
        out = {"team": hist[-1][1], "last_game_sd": hist[-1][0], "games_total": len(hist),
               "pn": len(h10), "psr": mean([h[2] for h in h10]), "pmm": pmm, "pmsd": sd(mins),
               "pmed": median(mins), "pmin_lo": min(mins), "pmin_hi": max(mins),
               "pmm_nb": mean(nb) if len(nb) >= 3 else None, "n_nb": len(nb),
               "n_short": sum(1 for m in mins if m <= pmm - SHORT_GAME_GAP)}
        return out

    def state_as_of(self, player_id, slate, team_hint=None):
        """Player + team state for one player on one slate (strictly earlier games)."""
        ps = self.player_state(player_id, slate)
        team = (ps or {}).get("team") or team_hint
        b, team_last = self.team_state(team, slate) if team else (None, None)
        return ps, b, team, team_last


def flags(ps, b):
    ok = bool(ps and ps["pn"] >= PLAYER_MIN_GAMES and ps["pmsd"] is not None)
    is_starter = bool(ok and ps["psr"] >= STARTER_RATE)
    return {"is_starter": is_starter,
            "flag_vol_starter": bool(is_starter and ps["pmsd"] >= VOL_SD_CUT),
            "flag_deep_rot": bool(b is not None and b["n10m"] >= DEEP_ROT_CUT)}


# ---- shadow rows --------------------------------------------------------------
PLAYER_FIELDS = [
    ("schema", str), ("row_type", str), ("sport", str), ("mode", str), ("action", str),
    ("generated_at_utc", str), ("slate_date", str), ("state_cutoff", (str, type(None))),
    ("cutoff_lag_days", (int, type(None))),
    ("event_id", (str, type(None))), ("tip_utc", (str, type(None))),
    ("player_id", str), ("player_name", (str, type(None))), ("player_key", (str, type(None))),
    ("kalshi_player_token", (str, type(None))), ("team", (str, type(None))),
    ("opponent", (str, type(None))), ("status", str), ("stale_days", (int, type(None))),
    ("last_game_sd", (str, type(None))), ("pn", (int, type(None))),
    ("psr", (float, int, type(None))), ("pmm", (float, int, type(None))),
    ("pmsd", (float, int, type(None))), ("pmed", (float, int, type(None))),
    ("pmin_lo", (float, int, type(None))), ("pmin_hi", (float, int, type(None))),
    ("pmm_nb", (float, int, type(None))), ("n_short", (int, type(None))),
    ("team_games", (int, type(None))), ("team_last_sd", (str, type(None))),
    ("team_stale_days", (int, type(None))),
    ("n10m", (float, int, type(None))), ("n10sd", (float, int, type(None))),
    ("bsd", (float, int, type(None))), ("bsdnb", (float, int, type(None))),
    ("bmm", (float, int, type(None))), ("bpl", (float, int, type(None))),
    ("jac", (float, int, type(None))), ("stchg", (float, int, type(None))),
    ("inst", (float, int, type(None))), ("is_starter", bool),
    ("flag_vol_starter", bool), ("flag_deep_rot", bool), ("vol_starter_fresh", bool),
    ("p_shift", (float, int)), ("stake_shift_usd", (float, int)), ("audit_note", (str, type(None))),
]


def _r(x, k=4):
    return None if x is None else round(x, k)


def cutoff_lag(index, slate):
    """Days between the newest box score in the index and the day before the slate.
    0 means yesterday's games are in; 1 or more means the state may miss games."""
    if index.max_slate is None:
        return None
    return max(0, days_between(index.max_slate, slate) - 1)


def player_row(index, target, slate, generated_at):
    """target: {id, nm, t, opp, g, dt}. Returns one schema row (row_type 'player')."""
    ps, b, team, team_last = index.state_as_of(target["id"], slate, target.get("t"))
    fl = flags(ps, b)
    if ps is None:
        status, stale = "NO_HISTORY", None
    else:
        stale = days_between(ps["last_game_sd"], slate)
        if ps["pn"] < PLAYER_MIN_GAMES:
            status = "THIN_HISTORY"
        elif target.get("t") and ps["team"] != target["t"]:
            status = "TEAM_CHANGED"
        elif stale > STALE_DAYS:
            status = "STALE"
        else:
            status = "OK"
    # flag_vol_starter keeps the frozen CLA-161 definition (its promotion test depends on it).
    # vol_starter_fresh is the same flag restricted to an up-to-date window on the same team.
    fresh = bool(fl["flag_vol_starter"] and status == "OK")
    ps = ps or {}
    b = b or {}
    note = None
    if fl["flag_vol_starter"]:
        note = ("starter, minutes SD %.1f over last %d (mean %.1f, short games: %d): tracked NO legs "
                "at 80c+ ran 5.7 pts under ask, placed NO legs 0.8 under (not significant); log only"
                % (ps["pmsd"], ps["pn"], ps["pmm"], ps["n_short"]))
    return {
        "schema": SCHEMA, "row_type": "player", "sport": index.sport, "mode": "shadow",
        "action": "LOG_ONLY", "generated_at_utc": generated_at, "slate_date": slate,
        "state_cutoff": index.max_slate, "cutoff_lag_days": cutoff_lag(index, slate),
        "event_id": target.get("g"), "tip_utc": target.get("dt"),
        "player_id": str(target["id"]), "player_name": target.get("nm"),
        "player_key": name_key(target.get("nm")), "kalshi_player_token": kalshi_token(target.get("nm")),
        "team": target.get("t") or team, "opponent": target.get("opp"),
        "status": status, "stale_days": stale, "last_game_sd": ps.get("last_game_sd"),
        "pn": ps.get("pn"), "psr": _r(ps.get("psr")), "pmm": _r(ps.get("pmm")),
        "pmsd": _r(ps.get("pmsd")), "pmed": _r(ps.get("pmed")), "pmin_lo": ps.get("pmin_lo"),
        "pmin_hi": ps.get("pmin_hi"), "pmm_nb": _r(ps.get("pmm_nb")), "n_short": ps.get("n_short"),
        "team_games": b.get("n"), "team_last_sd": team_last,
        "team_stale_days": days_between(team_last, slate) if team_last else None,
        "n10m": _r(b.get("n10m")),
        "n10sd": _r(b.get("n10sd")), "bsd": _r(b.get("bsd")), "bsdnb": _r(b.get("bsdnb")),
        "bmm": _r(b.get("bmm")), "bpl": _r(b.get("bpl")), "jac": _r(b.get("jac")),
        "stchg": _r(b.get("stchg")), "inst": _r(b.get("inst")),
        "is_starter": fl["is_starter"], "flag_vol_starter": fl["flag_vol_starter"],
        "flag_deep_rot": fl["flag_deep_rot"], "vol_starter_fresh": fresh,
        "p_shift": 0.0, "stake_shift_usd": 0.0, "audit_note": note,
    }


def game_row(index, event_id, tip_utc, team_a, team_b, slate, generated_at):
    """Game-level row for total and spread legs (row_type 'game')."""
    sa, la = index.team_state(team_a, slate)
    sb, lb = index.team_state(team_b, slate)

    def both(k):
        if not sa or not sb or sa.get(k) is None or sb.get(k) is None:
            return None
        return round((sa[k] + sb[k]) / 2, 4)
    return {"schema": SCHEMA, "row_type": "game", "sport": index.sport, "mode": "shadow",
            "action": "LOG_ONLY", "generated_at_utc": generated_at, "slate_date": slate,
            "state_cutoff": index.max_slate, "cutoff_lag_days": cutoff_lag(index, slate),
            "event_id": event_id, "tip_utc": tip_utc,
            "teams": [team_a, team_b], "team_last_sd": [la, lb],
            "status": "OK" if (sa and sb) else "NO_TEAM_STATE",
            "stchg_game": both("stchg"), "n10m_game": both("n10m"), "inst_game": both("inst"),
            "bsd_game": both("bsd"), "jac_game": both("jac"),
            "p_shift": 0.0, "stake_shift_usd": 0.0}


def validate_row(row):
    """Returns a list of problems (empty when the row is valid)."""
    bad = []
    if row.get("schema") != SCHEMA:
        bad.append("schema")
    if row.get("action") != "LOG_ONLY" or row.get("p_shift") != 0.0 or row.get("stake_shift_usd") != 0.0:
        bad.append("v1 rows must be LOG_ONLY with zero probability and stake shift")
    if row.get("row_type") == "player":
        for k, typ in PLAYER_FIELDS:
            if k not in row:
                bad.append("missing " + k)
            elif not isinstance(row[k], typ):
                bad.append("type " + k)
        if row.get("vol_starter_fresh") and not (row.get("flag_vol_starter") and row.get("status") == "OK"):
            bad.append("vol_starter_fresh without the flag or on a non-OK status")
    elif row.get("row_type") == "game":
        for k in ("event_id", "teams", "stchg_game", "status", "slate_date"):
            if k not in row:
                bad.append("missing " + k)
    else:
        bad.append("row_type")
    return bad


# ---- read-side helpers for the three consumers -----------------------------------
def is_prot_ticker(ticker):
    """True when the Kalshi series token (before the first dash) ends in PROT."""
    return bool(ticker) and ticker.split("-")[0].upper().endswith("PROT")


def annotate_leg(leg, row):
    """leg: {ticker, side, market, ask, venue}. Never blocks and never moves a price."""
    out = {"schema": SCHEMA, "action": "LOG_ONLY", "p_shift": 0.0, "notes": [],
           "flag_vol_starter": False, "flag_deep_rot": False, "prot_ok": None,
           "swap_policy": "SWITCH_PLAYER_KEEP_RUNG_CLASS"}
    side = (leg.get("side") or "").lower()
    venue = (leg.get("venue") or "kalshi").lower()
    ask = leg.get("ask") if leg.get("ask") is not None else leg.get("side_ask")
    if venue == "kalshi" and side == "yes" and leg.get("kind", "player_prop") == "player_prop":
        # same test as research/live_snipe/tail_total_boosters.py is_prot()
        out["prot_ok"] = bool(leg.get("protected_picks") is True or is_prot_ticker(leg.get("ticker")))
        if not out["prot_ok"]:
            out["notes"].append("RULE: YES player prop must use the *PROT series")
    if row is None or row.get("status") in (None, "NO_HISTORY"):
        out["notes"].append("no bench-stability state for this player")
        return out
    out["status"] = row["status"]
    if side in ("no", "less", "under") and row.get("flag_vol_starter"):
        out["flag_vol_starter"] = True
        out["notes"].append(row.get("audit_note"))
    if side in ("yes", "more", "over") and row.get("flag_deep_rot") and (ask or 0) >= 0.90:
        out["flag_deep_rot"] = True
        out["notes"].append("deep-rotation team (n10m %.1f): rejected lead, logged for a forward count"
                            % row["n10m"])
    return out


def index_rows(rows):
    """Lookup for consumers. Keys: player_id, 'name:<player_key>' and 'tok:<TEAM>|<TOKEN>'.
    A Kalshi token shared by two players of one team maps to None (no match)."""
    out = {}
    for r in rows:
        if r.get("row_type") != "player":
            continue
        out[str(r["player_id"])] = r
        if r.get("player_key"):
            out.setdefault("name:" + r["player_key"], r)
        if r.get("team") and r.get("kalshi_player_token"):
            k = "tok:%s|%s" % (r["team"], r["kalshi_player_token"])
            out[k] = None if k in out else r
    return out


def find_row(leg, lookup):
    """Row for a leg: by player_id, else by the leg's player name (Dabble rows carry names)."""
    pid = leg.get("player_id")
    if pid is not None and str(pid) in lookup:
        return lookup[str(pid)]
    if leg.get("player"):
        return lookup.get("name:" + name_key(leg["player"]))
    return None


def audit_ticket(legs, rows_by_player, venue):
    """Pre-bet audit of one ticket. Standing rules are violations; bench flags are advisory."""
    res = {"venue": venue, "n_legs": len(legs), "violations": [], "advisories": [],
           "n_flag_vol_starter": 0, "n_flag_deep_rot": 0, "block_from_bench_flags": False}
    if venue == "dabble" and len(legs) != 16:
        res["violations"].append("Dabble slip must be exactly 16 legs, got %d" % len(legs))
    for leg in legs:
        a = annotate_leg(dict(leg, venue=venue), find_row(leg, rows_by_player))
        if a["prot_ok"] is False:
            res["violations"].append("%s: YES player prop without *PROT" % leg.get("ticker"))
        res["n_flag_vol_starter"] += int(a["flag_vol_starter"])
        res["n_flag_deep_rot"] += int(a["flag_deep_rot"])
        for n in a["notes"]:
            if n and not n.startswith("RULE"):
                res["advisories"].append("%s: %s" % (leg.get("ticker") or leg.get("player_id"), n))
    return res


def pick_replacement(leg, candidates, on_ticket_players, capped_keys=(), ask_tol=0.02):
    """Switch-player rule. Returns a candidate for a DIFFERENT player in the same market and
    side whose ask is within ask_tol, that is not flagged, not capped and not already on the
    ticket; None when there is none (then drop the leg, never tighten the rung)."""
    best = None
    for c in candidates:
        if str(c["player_id"]) == str(leg["player_id"]) or str(c["player_id"]) in on_ticket_players:
            continue
        if c.get("market") != leg.get("market") or c.get("side") != leg.get("side"):
            continue
        if (c.get("player_id"), c.get("rung")) in capped_keys or c.get("flag_vol_starter"):
            continue
        if abs(c["ask"] - leg["ask"]) > ask_tol:
            continue
        key = (c.get("p_true", c["ask"]), -abs(c["ask"] - leg["ask"]))
        if best is None or key > best[0]:
            best = (key, c)
    return best[1] if best else None


def postmortem_tags(leg, row, minutes, margin, sport="NBA"):
    """Tags for a graded leg. minutes/margin are tonight's realised values (may be None)."""
    tags = []
    if row is None or row.get("pmm") is None:
        return ["NO_STATE"]
    if minutes is not None:
        dev = minutes - row["pmm"]
        if dev >= MIN_DEV_TAG:
            tags.append("MIN_HIGH")
        elif dev <= -MIN_DEV_TAG:
            tags.append("MIN_LOW")
        else:
            tags.append("MIN_NORMAL")
    if margin is not None and abs(margin) >= CFG[sport]["blowout"]:
        tags.append("BLOWOUT")
    if row.get("flag_vol_starter"):
        tags.append("VOL_STARTER")
    if row.get("flag_deep_rot"):
        tags.append("DEEP_ROT")
    side = (leg.get("side") or "").lower()
    if leg.get("hit") == 0:
        if side in ("no", "less", "under") and "MIN_HIGH" in tags:
            tags.append("MISS_CEILING_ON_EXTRA_MINUTES")
        if side in ("yes", "more", "over") and "MIN_LOW" in tags:
            tags.append("MISS_FLOOR_ON_SHORT_MINUTES")
    return tags


# ---- CLI ----------------------------------------------------------------------
def build_shadow(index, targets, slate, generated_at):
    rows, seen_games = [], {}
    for t in targets:
        rows.append(player_row(index, t, slate, generated_at))
        if t.get("g") and t.get("t") and t.get("opp"):
            seen_games.setdefault(t["g"], (t.get("dt"), tuple(sorted([t["t"], t["opp"]]))))
    for gid, (dt, (a, b)) in sorted(seen_games.items()):
        rows.append(game_row(index, gid, dt, a, b, slate, generated_at))
    return rows


def selftest(index, ref_path):
    bad = n = 0
    for ref in load_jsonl(ref_path):
        rows = index.by_team[ref["t"]]
        i = [k for k, r in enumerate(rows) if r["g"] == ref["g"]][0]
        w = CFG[index.sport]["window"]
        for blk, got in (("post", bench_state(rows[max(0, i - w + 1): i + 1], index.sport)),
                         ("pre", bench_state(rows[max(0, i - w): i], index.sport) if i else None)):
            want = ref.get(blk)
            n += 1
            if (got is None) != (want is None):
                bad += 1
                continue
            if got is None:
                continue
            for k in ("n", "bsd", "bmm", "bsdnb", "n10m", "n10sd", "jac", "stchg", "bpl", "nbp"):
                a, b = got.get(k), want.get(k)
                if (a is None) != (b is None) or (a is not None and abs(a - b) > 1e-9):
                    bad += 1
                    break
    print("selftest: %d state blocks compared, %d mismatches" % (n, bad))
    return bad == 0


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["shadow", "selftest"])
    ap.add_argument("--box", required=True)
    ap.add_argument("--targets")
    ap.add_argument("--slate")
    ap.add_argument("--out")
    ap.add_argument("--ref")
    ap.add_argument("--generated-at")
    a = ap.parse_args(argv)
    index = BoxIndex.from_games(load_jsonl(a.box), "NBA")
    if a.cmd == "selftest":
        return 0 if selftest(index, a.ref) else 1
    gen = a.generated_at or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    rows = build_shadow(index, load_jsonl(a.targets), a.slate, gen)
    probs = [p for r in rows for p in validate_row(r)]
    if probs:
        print("schema problems:", probs[:5])
        return 1
    with open(a.out, "w") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")
    print("wrote %d rows (%d player, %d game)" % (
        len(rows), sum(r["row_type"] == "player" for r in rows),
        sum(r["row_type"] == "game" for r in rows)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
