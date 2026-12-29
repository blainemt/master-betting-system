#!/usr/bin/env python3
"""CLA-222 prototype, Python port: QB scramble rate vs man coverage (catalog item NFL-06).

STATUS: NOT EXECUTED. The session that wrote this file refused every Python call, so the
numbers in the CLA-222 report came from the three jq programs beside this file
(stage_a_scramble_twin.jq, stage_b_asof_features.jq, stage_c_shadow_rows.jq), which were
run and tested. This module is a line-for-line port of those programs for the Python
code base. Run test_cla222_scramble_man.py first: it replays the same fixtures and
compares against the jq golden outputs in tests/expected_*.jsonl.

Research and shadow only. Nothing here opens a database, calls an exchange, places a bet
or writes outside the path given with --out. PROMOTED is a constant False and every row
carries p_shift = 0 and stake_delta_usd = 0.

Stages
  A  stage_a(pt_rows, pg_rows)            label-free scramble count per QB-game
  B  stage_b(qg_rows, up_rows, meta)      strictly-prior features, expected starter, kickoff guard
  C  stage_c(feat_rows, coef, meta, ...)  one shadow row per quarterback x rung x side
  L  MAN_LABEL_SQL / write_man_labels()   prior-season man share per defence (needs DuckDB)
"""
from __future__ import annotations

import argparse
import json
import math
import re
from datetime import datetime, timedelta
from statistics import median

SCHEMA = "cla222.nfl06.v1"
FEATURE_SET = "nfl06_qb_scramble_vs_man"
PROMOTED = False

WINDOW = 8                 # games in a window
MIN_GAMES = 4              # games needed before any rate is emitted
MIN_DROPBACKS = 10         # attempts + sacks for a game to enter a QB window
START_MIN_ATT = 10         # attempts for a game to count as a start (defence index only)
START_MIN_SHARE = 0.75     # share of team attempts + sacks for a start
K_SCR, K_DB = 5.0, 100.0   # prior: 5 scrambles per 100 dropbacks
K_DEF = 10.0               # prior expected scrambles for the defence index
ZS_MEAN, ZS_SD = 0.0507, 0.0214
ZO_MEAN, ZO_SD = 1.0, 0.1765
HIGH_SCRAMBLER = 0.0574    # top-third cut of sr8, 2020-2026
LEAKY_DEF = 1.072          # top-third cut of oadj8; display only
YES_CAP = 0.90             # highest rating a QB rushing YES floor may show
NO_LOW_RUNG = 50           # NO ceilings under this rung carry a warning
MAX_WIDTH = 0.05           # quotes this wide or wider are not used as an anchor
STALE_HOURS = 6.0
MAN_PRIOR_PLAYS = 200.0    # shrinkage of a defence's man share toward the league
DEFAULT_RUNGS = (10, 15, 20, 25, 30, 40, 50, 60)
KALSHI_TEAM = {"JAX": "JAC", "LA": "LAR"}
SUFFIXES = {"jr", "sr", "ii", "iii", "iv", "v"}
MONTHS = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
WARN_FLAGS = {"NO_HISTORY", "QB_SPLIT_LAST_GAME", "QB_NOT_PREV_STARTER", "QB_NOT_LISTED",
              "YES_FLOOR_CAPPED_90", "WIDE_QUOTE", "STALE_QUOTE", "NO_CEILING_LOW_RUNG"}
ISO = "%Y-%m-%dT%H:%M:%SZ"


def read_jsonl(path):
    with open(path) as fh:
        return [json.loads(line) for line in fh if line.strip()]


def _n(x):
    """jq `x // 0`."""
    return x if x else 0


# --------------------------------------------------------------------------- stage A
def stage_a(pt_rows, pg_rows):
    """Scramble twin. scrambles = team qb_dropback - team pass attempts - team sacks,
    floored at 0 and split across the team's quarterbacks by share of attempts + sacks.

    pt_rows: {g, tm, db} one per team-game (data/raw/nfl_v2/v3/pbp_teams.csv).
    pg_rows: weekly player rows {pid, nm, pos, s, w, st, g, tm, opp, att, sk, py, car, ry}.
    Team attempts include non-QB passes. A team-game with no dropback row is dropped."""
    pt = {(r["g"], r["tm"]): r.get("db") for r in pt_rows}
    team, qbs = {}, []
    for r in pg_rows:
        t = team.setdefault((r["g"], r["tm"]), {"att": 0, "sk": 0})
        t["att"] += _n(r.get("att"))
        t["sk"] += _n(r.get("sk"))
        if r.get("pos") == "QB" and _n(r.get("att")) + _n(r.get("sk")) + _n(r.get("car")) > 0:
            qbs.append(r)
    out = []
    for r in qbs:
        key = (r["g"], r["tm"])
        tdb = pt.get(key)
        if tdb is None:
            continue
        t = team[key]
        raw = tdb - t["att"] - t["sk"]
        den = t["att"] + t["sk"]
        sh = (_n(r.get("att")) + _n(r.get("sk"))) / den if den > 0 else 0
        out.append({"pid": r.get("pid"), "nm": r.get("nm"), "s": r.get("s"), "w": r.get("w"),
                    "st": r.get("st"), "g": r.get("g"), "tm": r.get("tm"), "opp": r.get("opp"),
                    "att": _n(r.get("att")), "sk": _n(r.get("sk")), "py": _n(r.get("py")),
                    "car": _n(r.get("car")), "ry": _n(r.get("ry")), "tdb": tdb,
                    "tatt": t["att"], "tsk": t["sk"], "raw": raw, "scr": max(raw, 0) * sh, "sh": sh})
    return out


# --------------------------------------------------------------------------- stage B
def kickoff_utc(day, time_et):
    """Eastern kickoff to UTC. Daylight time from April to the first Sunday of November
    (and from March 15, an approximation that no NFL game date touches)."""
    loc = datetime.strptime(day + "T" + time_et, "%Y-%m-%dT%H:%M")
    year, month, dom = int(day[0:4]), int(day[5:7]), int(day[8:10])
    wd_sunday0 = (datetime(year, 11, 1).weekday() + 1) % 7
    first_sunday = 1 + ((7 - wd_sunday0) % 7)
    dst = (4 <= month <= 10) or (month == 3 and dom >= 15) or (month == 11 and dom < first_sunday)
    return (loc + timedelta(hours=4 if dst else 5)).strftime(ISO)


def _window(rows, t, s):
    h = [x for x in (rows or []) if x["t"] < t and x["s"] >= s - 1 and x["att"] + x["sk"] >= MIN_DROPBACKS]
    return h[-WINDOW:]


def _qfeat(h):
    n = len(h)
    if n < MIN_GAMES:
        return {"nh": n, "sr8": None, "db8": None, "ry8": None, "rymd": None, "car8": None,
                "last_t": h[-1]["t"] if n else None}
    db = [x["att"] + x["sk"] + x["scr"] for x in h]
    ry = [x["ry"] for x in h]
    return {"nh": n, "sr8": (sum(x["scr"] for x in h) + K_SCR) / (sum(db) + K_DB),
            "db8": sum(db) / n, "ry8": sum(ry) / n, "rymd": median(ry),
            "car8": sum(x["car"] for x in h) / n, "last_t": h[-1]["t"]}


def _z(x, mean, sd):
    return None if x is None else (x - mean) / sd


def stage_b(qg_rows, up_rows, meta=None):
    """Strictly-prior features. Returns (historical_rows, upcoming_rows).

    A QB window is his last 8 games with attempts + sacks >= 10, order key t = season*100 + week
    strictly below the predicted game, current or previous season; fewer than 4 gives nulls.
    The defence index divides scrambles allowed by the scrambles expected from each opposing
    starter's own as-of rate, over the defence's last 8 eligible starts faced.
    An upcoming game is skipped unless its kickoff is after meta['generated_at_utc'].
    Each team gets a row for the previous game's primary passer (qb_role prev_starter) and one
    for every other quarterback with a 10-dropback game for that team this season (other_qb)."""
    qg = sorted(({**r, "t": r["s"] * 100 + r["w"]} for r in qg_rows), key=lambda r: r["t"])
    byq, bytm = {}, {}
    for r in qg:
        byq.setdefault(r["pid"], []).append(r)
        bytm.setdefault(r["tm"], []).append(r)
    starts = []
    for r in qg:
        if r["att"] >= START_MIN_ATT and r["sh"] >= START_MIN_SHARE:
            f = _qfeat(_window(byq[r["pid"]], r["t"], r["s"]))
            if f["sr8"] is None:
                continue
            starts.append({"pid": r["pid"], "nm": r["nm"], "tm": r["tm"], "opp": r["opp"], "g": r["g"],
                           "s": r["s"], "w": r["w"], "t": r["t"], "tdb": r["tdb"],
                           "scr_t": max(r["raw"], 0), "ex": r["tdb"] * f["sr8"], **f,
                           "y_ry": r["ry"], "y_car": r["car"], "y_scr": r["scr"]})
    byd = {}
    for r in starts:
        byd.setdefault(r["opp"], []).append(r)

    def dfeat(defence, t, s):
        w = [x for x in byd.get(defence, []) if x["t"] < t and x["s"] >= s - 1][-WINDOW:]
        if len(w) >= MIN_GAMES:
            return {"nd": len(w), "oadj8": (sum(x["scr_t"] for x in w) + K_DEF) / (sum(x["ex"] for x in w) + K_DEF)}
        return {"nd": len(w), "oadj8": None}

    def finish(row, up):
        row["zs"] = _z(row["sr8"], ZS_MEAN, ZS_SD)
        row["zo"] = _z(row["oadj8"], ZO_MEAN, ZO_SD)
        row["kind"], row["up"] = "feat", up
        return row

    hist = [finish({**r, **dfeat(r["opp"], r["t"], r["s"])}, 0) for r in starts]
    upcoming = []
    for u in up_rows:
        t = u["s"] * 100 + u["w"]
        ko = kickoff_utc(u["day"], u["time"])
        if meta is not None and not ko > meta["generated_at_utc"]:
            continue
        for tm, opp in ((u["away"], u["home"]), (u["home"], u["away"])):
            tg = [x for x in bytm.get(tm, []) if x["t"] < t]
            if not tg:
                continue
            last_t = max(x["t"] for x in tg)
            q0 = None
            for x in tg:                      # last row wins a tie in share, as jq max_by does
                if x["t"] == last_t and (q0 is None or x["sh"] >= q0["sh"]):
                    q0 = x
            # Other quarterbacks with a 10-dropback game for this team this season also get a
            # row, so a leg on a returning or replacement starter still finds one (stage C
            # keeps such a row only when Kalshi lists a ladder for him).
            others = sorted({x["pid"] for x in tg if x["s"] == u["s"]
                             and x["att"] + x["sk"] >= MIN_DROPBACKS and x["pid"] != q0["pid"]})
            for pid in [q0["pid"]] + others:
                q = [x for x in tg if x["pid"] == pid][-1]
                row = {"pid": pid, "nm": q["nm"], "tm": tm, "opp": opp, "g": u["g"], "s": u["s"],
                       "w": u["w"], "t": t, "day": u["day"], "time": u["time"], "kickoff_utc": ko,
                       "home": tm == u["home"],
                       "qb_role": "prev_starter" if pid == q0["pid"] else "other_qb",
                       "starter_t": last_t, "starter_sh": q0["sh"],
                       "qb_last_team_t": q["t"], "qb_last_sh": q["sh"],
                       **_qfeat(_window(byq[pid], t, u["s"])), **dfeat(opp, t, u["s"])}
                row = finish(row, 1)
                row["generated_at_utc"] = meta.get("generated_at_utc") if meta else None
                row["data_through"] = meta.get("data_through") if meta else None
                upcoming.append(row)
    return hist, upcoming


# --------------------------------------------------------------------------- stage C
def kalshi_team(team):
    return KALSHI_TEAM.get(team, team)


def kalshi_name(name):
    """First initial + surname, letters only, upper case, generational suffix dropped."""
    tokens = [t for t in name.split(" ") if re.sub("[^a-z]", "", t.lower()) not in SUFFIXES]
    return re.sub("[^A-Z]", "", tokens[0].upper())[0:1] + re.sub("[^A-Z]", "", "".join(tokens[1:]).upper())


def event_code(day, game_id):
    parts = game_id.split("_")
    return day[2:4] + MONTHS[int(day[5:7]) - 1] + day[8:10] + kalshi_team(parts[2]) + kalshi_team(parts[3])


def ladder_p(b, k, ry8, rymd, car8):
    """Base P(QB rushing yards >= k). No scramble or coverage term (rejected in CLA-132)."""
    if ry8 is None:
        return None
    lr = math.log((k + 3) / (max(ry8, 0) + 3))
    lm = math.log((k + 3) / (max(rymd, 0) + 3))
    lk = math.log(k / 25)
    c8 = math.log(1 + car8) - 1.45
    z = b[0] + b[1] * lr + b[2] * lr * lr + b[3] * lm + b[4] * c8 + b[5] * lk + b[6] * lr * lk
    return 1 / (1 + math.exp(-z))


def man_multiplier(def_man_rate, n_lab, lg_man_rate, lg_ratio):
    """(shrunk man share, expected scramble-rate multiplier) from prior-season labels.
    rate is proportional to 1 + (ratio - 1) * man share; divide by the same at the league share."""
    m = (def_man_rate * n_lab + MAN_PRIOR_PLAYS * lg_man_rate) / (n_lab + MAN_PRIOR_PLAYS)
    return m, (1 + (lg_ratio - 1) * m) / (1 + (lg_ratio - 1) * lg_man_rate)


def stage_c(feat_rows, coef, meta=None, kx_rows=(), man_rows=(), man_lg_rows=()):
    """One row per quarterback x rung x side for every upcoming feature row."""
    meta = meta or {}
    lg = {str(r["season"]): r for r in man_lg_rows}
    man = {(str(r["season"]), r["defteam"]): r for r in man_rows}
    kx = {}
    for q in kx_rows:
        p = q["tk"].split("-")
        player = re.match("^[A-Z]+", p[2]).group(0)
        slot = "prot" if p[0].endswith("PROT") else "plain"
        kx.setdefault(p[1] + "|" + player, {}).setdefault(p[3], {})[slot] = {"tk": q["tk"], "yb": q["yb"], "ya": q["ya"]}
    qage = None
    if meta.get("quote_ts_utc") and meta.get("generated_at_utc"):
        qage = (datetime.strptime(meta["generated_at_utc"], ISO) - datetime.strptime(meta["quote_ts_utc"], ISO)).total_seconds() / 3600
    feats = [f for f in feat_rows if f.get("kind") == "feat" and f.get("up") == 1]

    def ladof(f):
        return kx.get(event_code(f["day"], f["g"]) + "|" + kalshi_team(f["tm"]) + kalshi_name(f["nm"]), {})

    listed = {(f["g"], f["tm"]) for f in feats if ladof(f)}   # teams with a ladder for a known QB
    out = []
    for f in feats:
        lad = ladof(f)
        role = f.get("qb_role") or "prev_starter"
        if role != "prev_starter" and not lad:
            continue                                          # unlisted non-starter: no rows
        rungs = sorted(set(DEFAULT_RUNGS) | {int(k) for k in lad})
        prev = str(f["s"] - 1)
        L, M = lg.get(prev), man.get((prev, f["opp"]))
        msh = mult = None
        if L is not None and M is not None:
            msh, mult = man_multiplier(M["man_rate"], M["n_lab"], L["man_rate"], L["ratio"])
        sr8 = f.get("sr8")
        xs = None if sr8 is None else sr8 * f["db8"]
        starter_sh = f.get("starter_sh")
        for k in rungs:
            py = ladder_p(coef, k, f.get("ry8"), f.get("rymd"), f.get("car8"))
            Q = lad.get(str(k), {})
            for side in ("yes", "no"):
                q = (Q.get("prot") or Q.get("plain")) if side == "yes" else Q.get("plain")
                wd = None if q is None else q["ya"] - q["yb"]
                qok = q is not None and q["yb"] > 0 and q["ya"] > 0 and wd < MAX_WIDTH
                p = None if py is None else (py if side == "yes" else 1 - py)
                ask = None if q is None else (q["ya"] if side == "yes" else 1 - q["yb"])
                mid = None if q is None else ((q["yb"] + q["ya"]) / 2 if side == "yes" else 1 - (q["yb"] + q["ya"]) / 2)
                pcap = None if p is None else (min(p, YES_CAP) if side == "yes" else p)
                pref = None if pcap is None else (min(pcap, mid) if qok else pcap)
                no_prot = side == "yes" and Q.get("prot") is None
                flags = []
                if sr8 is None:
                    flags.append("NO_HISTORY")
                if sr8 is not None and sr8 >= HIGH_SCRAMBLER:
                    flags.append("HIGH_SCRAMBLER")
                if f.get("oadj8") is not None and f["oadj8"] >= LEAKY_DEF:
                    flags.append("LEAKY_DEF_DISPLAY")
                if (1 if starter_sh is None else starter_sh) < START_MIN_SHARE:
                    flags.append("QB_SPLIT_LAST_GAME")
                if role != "prev_starter":
                    flags.append("QB_NOT_PREV_STARTER")
                if not lad and (f["g"], f["tm"]) in listed:
                    flags.append("QB_NOT_LISTED")
                if no_prot:
                    flags.append("YES_NO_PROT_TICKER")
                if side == "yes" and p is not None and p > YES_CAP:
                    flags.append("YES_FLOOR_CAPPED_90")
                if side == "no" and k < NO_LOW_RUNG:
                    flags.append("NO_CEILING_LOW_RUNG")
                if q is not None and not qok:
                    flags.append("WIDE_QUOTE")
                if q is not None and qage is not None and qage > STALE_HOURS:
                    flags.append("STALE_QUOTE")
                if mult is None:
                    flags.append("MAN_LABELS_MISSING")
                if no_prot:
                    audit = "BLOCK_YES_NO_PROT"
                else:
                    audit = "WARN" if WARN_FLAGS.intersection(flags) else "INFO"
                out.append({
                    "schema_version": SCHEMA, "feature_set": FEATURE_SET, "mode": "shadow",
                    "generated_at_utc": meta.get("generated_at_utc"), "data_through": meta.get("data_through"),
                    "sport": "NFL", "game_id": f["g"], "season": f["s"], "week": f["w"],
                    "gameday": f["day"], "kickoff_et": f["time"], "kickoff_utc": f.get("kickoff_utc"),
                    "team": f["tm"], "opponent": f["opp"], "player_id": f["pid"], "player_name": f["nm"],
                    "qb_role": role,
                    "qb_source": "previous_game_primary_passer" if role == "prev_starter" else "kalshi_listed_other_qb",
                    "starter_t": f.get("starter_t"), "starter_sh": starter_sh,
                    "qb_last_team_t": f.get("qb_last_team_t"),
                    "status": "NO_HISTORY" if sr8 is None else "OK",
                    "market": "qb_rush_yds", "rung": k, "line_equiv": k - 0.5, "side": side,
                    "leg_key": "NFL|qb_rush_yds|%s|%d|%s" % (f["pid"], k, side),
                    "kalshi_ticker": (Q.get("plain") or {}).get("tk"),
                    "kalshi_ticker_prot": (Q.get("prot") or {}).get("tk"),
                    "prot_required": side == "yes",
                    "kalshi_placeable": (Q.get("prot") is not None) if side == "yes" else (Q.get("plain") is not None),
                    "yes_bid": None if q is None else q["yb"], "yes_ask": None if q is None else q["ya"],
                    "quote_width": wd, "quote_ok": qok,
                    "quote_ts_utc": None if q is None else meta.get("quote_ts_utc"),
                    "quote_age_h": None if q is None else qage,
                    "ask": ask, "mid": mid, "p_base": p, "p_cap": pcap, "p_ref": pref,
                    "gap_to_ask": None if (pcap is None or ask is None) else pcap - ask,
                    "sr8": sr8, "zs": f.get("zs"), "db8": f.get("db8"), "ry8": f.get("ry8"),
                    "rymd": f.get("rymd"), "car8": f.get("car8"), "nh": f.get("nh"),
                    "oadj8": f.get("oadj8"), "zo": f.get("zo"), "nd": f.get("nd"), "exp_scr": xs,
                    "def_man_rate_prev": None if M is None else M["man_rate"],
                    "def_man_n_prev": None if M is None else M["n_lab"],
                    "def_man_rate_shrunk": msh,
                    "lg_man_rate_prev": None if L is None else L["man_rate"],
                    "lg_man_zone_scr_ratio": None if L is None else L["ratio"],
                    "man_mult": mult,
                    "exp_scr_man_adj": None if (xs is None or mult is None) else xs * mult,
                    "man_source": "unavailable" if mult is None else "participation_prior_season",
                    "scramble_source": "twin_dropback_identity", "vintage_safe": True,
                    "flags": flags, "applies_to": ["qb_rush_yds"],
                    "promoted": PROMOTED, "action": "NONE", "p_shift": 0, "stake_delta_usd": 0,
                    "audit_status": audit, "outcome": None, "graded_utc": None})
    return out


# --------------------------------------------------------------------------- consumers
def _norm(name):
    tokens = [t for t in name.split(" ") if re.sub("[^a-z]", "", t.lower()) not in SUFFIXES]
    return re.sub("[^a-z]", "", "".join(tokens).lower())


class ShadowIndex:
    """Read-only lookups for the parlay builder, the Dabble 16-leg builder and the pre-bet audit.
    A miss returns None; a caller must treat None as "no shadow row", never as a pass."""

    def __init__(self, rows):
        self.by_key = {r["leg_key"]: r for r in rows}
        self.by_ticker, self.by_name = {}, {}
        for r in rows:
            if r["kalshi_ticker"]:
                self.by_ticker[(r["kalshi_ticker"], r["side"])] = r
            if r["kalshi_ticker_prot"] and r["side"] == "yes":
                self.by_ticker[(r["kalshi_ticker_prot"], "yes")] = r
            self.by_name[(_norm(r["player_name"]), r["line_equiv"], r["side"])] = r

    def for_kalshi(self, ticker, side):
        return self.by_ticker.get((ticker, side))

    def for_dabble(self, player_name, line, direction):
        """direction 'over' maps to the YES row at rung line + 0.5; 'under' to the NO row."""
        return self.by_name.get((_norm(player_name), line, "yes" if direction == "over" else "no"))


def audit_line(row, kalshi_ticker=None):
    """Pre-bet audit verdict for one candidate leg. Display only: never returns a probability change."""
    if row is None:
        return {"status": "NO_ROW", "reasons": ["no cla222 shadow row for this leg"]}
    reasons = list(row["flags"])
    status = row["audit_status"]
    if row["side"] == "yes" and kalshi_ticker is not None and not kalshi_ticker.split("-")[0].endswith("PROT"):
        status, reasons = "BLOCK_YES_NO_PROT", reasons + ["YES player prop must use the protected series"]
    return {"status": status, "reasons": reasons, "p_base": row["p_base"], "p_cap": row["p_cap"],
            "p_ref": row["p_ref"], "ask": row["ask"], "p_shift": 0, "stake_delta_usd": 0}


# --------------------------------------------------------------------------- man labels
MAN_LABEL_SQL = """
with pbp as (
    select game_id, play_id, season, week, defteam,
           cast(qb_scramble as int) as scr
    from read_csv_auto('{pbp_glob}', union_by_name = true)
    where qb_dropback = 1 and season_type = 'REG'),
lab as (
    select p.*, case when upper(x.defense_man_zone_type) like 'MAN%' then 1
                     when upper(x.defense_man_zone_type) like 'ZONE%' then 0 end as man
    from pbp p
    left join read_parquet('{part_glob}', union_by_name = true) x
      on x.nflverse_game_id = p.game_id and x.play_id = p.play_id)
select 'man' as src, season, defteam,
       avg(man) as man_rate, count(man) as n_lab, count(*) as n_dropbacks,
       null::double as ratio, null::double as scr_rate_man, null::double as scr_rate_zone
from lab group by season, defteam
union all
select 'man_lg', season, null,
       avg(man), count(man), count(*),
       (sum(scr) filter (where man = 1) * 1.0 / nullif(count(*) filter (where man = 1), 0)) /
       nullif(sum(scr) filter (where man = 0) * 1.0 / nullif(count(*) filter (where man = 0), 0), 0),
       sum(scr) filter (where man = 1) * 1.0 / nullif(count(*) filter (where man = 1), 0),
       sum(scr) filter (where man = 0) * 1.0 / nullif(count(*) filter (where man = 0), 0)
from lab group by season
order by 1, 2, 3
"""


def write_man_labels(pbp_glob, part_glob, out_path):
    """Label job. Column names follow the nflverse dictionary cited in the catalog and were not
    checked in the build session: assert them on first run. In-memory DuckDB only."""
    import duckdb  # imported here so the rest of the module needs only the standard library

    con = duckdb.connect(":memory:")
    cur = con.execute(MAN_LABEL_SQL.format(pbp_glob=pbp_glob, part_glob=part_glob))
    cols = [c[0] for c in cur.description]
    with open(out_path, "w") as fh:
        for rec in cur.fetchall():
            row = {k: v for k, v in zip(cols, rec) if v is not None}
            fh.write(json.dumps(row) + "\n")


# --------------------------------------------------------------------------- CLI
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    run = sub.add_parser("run", help="stages A to C; writes shadow rows")
    run.add_argument("--pt", required=True)
    run.add_argument("--pg", required=True)
    run.add_argument("--up", required=True)
    run.add_argument("--meta", required=True)
    run.add_argument("--coef", required=True)
    run.add_argument("--kx")
    run.add_argument("--man", help="output of the labels command (optional)")
    run.add_argument("--out", required=True)
    lab = sub.add_parser("labels", help="prior-season man share per defence (needs DuckDB)")
    lab.add_argument("--pbp", required=True)
    lab.add_argument("--participation", required=True)
    lab.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    if a.cmd == "labels":
        write_man_labels(a.pbp, a.participation, a.out)
        return
    meta = read_jsonl(a.meta)[0]
    coef = read_jsonl(a.coef)[0]["b"]
    qg = stage_a(read_jsonl(a.pt), read_jsonl(a.pg))
    _, upcoming = stage_b(qg, read_jsonl(a.up), meta)
    labels = read_jsonl(a.man) if a.man else []
    rows = stage_c(upcoming, coef, meta, read_jsonl(a.kx) if a.kx else [],
                   [r for r in labels if r.get("src") == "man"],
                   [r for r in labels if r.get("src") == "man_lg"])
    with open(a.out, "w") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")


if __name__ == "__main__":
    main()
