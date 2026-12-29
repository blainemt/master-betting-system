#!/usr/bin/env python3
"""CLA-263 by-sport engine: Python port of the executed jq stages A-G.

STATUS: NEVER EXECUTED. python3 was refused in both runner sessions that wrote this file
(2026-12-27, 8:27 and 9:07 AM PT). Every number in the report came from the jq programs saved
beside it (stage_*.jq). Run test_by_sport_engine.py first; it asserts equality with the jq outputs.

The second session desk-checked the first draft against the jq and fixed: a KeyError on legs
with no slate date, the missing g -> gid rename, the missing by_class / by_krec / G fields, and
post-mortem and plan outputs that did not follow the documented schemas. It also ports the v2
class and rule logic (allow-list of game-line series, futures guard, NO side on a protected
series, optional displayed size) and the Stage G pre-bet audit.

Research/shadow only: reads JSONL files, writes JSONL files, stake_usd is always 0.00. It opens
no database, places nothing, and touches no production module.

Short keys follow the jq rows: t ticker, sd side, a ask, b bid, m mid, w width, d slate date,
sp sport, ser series, cls leg class, gk game key, pk player key, bd band, y outcome (1 hit).
"""
import argparse
import calendar
import json
import math
import re
import time
from collections import defaultdict

SCHEMA_LEG = "cla263.by_sport_leg.v1"
SCHEMA_UNIVERSE = "cla263.by_sport_universe.v2"
SCHEMA_POSTMORTEM = "cla263.by_sport_postmortem.v1"
SCHEMA_PLAN = "cla263.by_sport_slate_plan.v1"
SCHEMA_AUDIT = "cla263.by_sport_prebet_audit.v1"

SIX = ("nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb")
SPORT_PREFIX = (("KXNBA", "nba"), ("KXNHL", "nhl"), ("KXNFL", "nfl"), ("KXNCAAF", "ncaaf"),
                ("KXNCAAMB", "ncaab"), ("KXMLB", "mlb"))
PREFIX_RE = re.compile(r"^KX(NBA|NHL|NFL|NCAAF|NCAAMB|MLB)")
# Allow-list of team and game level series suffixes. Anything else is treated as a player market,
# so an unknown series fails closed: its YES side is never rec-ok without a *PROT twin.
LINE_RE = re.compile(r"^((1H|2H|1Q|2Q|3Q|4Q|1P|2P|3P|F5)?(GAME|SPREAD|TOTAL|TEAMTOTAL|TOTALPRECISE|WINMARGIN)"
                     r"|1H|2H|1Q|2Q|3Q|4Q|1P|2P|3P|F5|RACE|OT|FIRSTTDTEAM)$")
DATED_RE = re.compile(r"^[0-9][0-9][A-Z][A-Z][A-Z][0-9][0-9]")
NUM_RE = re.compile(r"^-?[0-9]+(\.[0-9]+)?$")
YES_ONLY = {"KXNBAGAME", "KXNBA1H", "KXNBA1Q", "KXNBARACE", "KXNCAAMB1H", "KXNCAAF",
            "KXNCAAFFINALIST", "KXNCAAFSF"}
PROT_TWIN = {"KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT", "KXNBAPRA", "KXNBASTL", "KXNBABLK",
             "KXNBASTOCK", "KXNBA2D", "KXNBA3D", "KXNFLPASSYDS", "KXNFLPASSTDS", "KXNFLPASSINT",
             "KXNFLREC", "KXNFLRECYDS", "KXNFLRSHYDS", "KXNFLRRYDS", "KXNFLTD"}
PROT_YES_SHIFT = {"nba": -0.4155}   # CLA-205, placed NBA *PROT YES legs through Dec 26
SHRINK_K = 2000.0


def jround(x):
    """jq round: half away from zero."""
    return math.floor(x + 0.5) if x >= 0 else -math.floor(-x + 0.5)


def r4(x):
    return None if x is None else jround(x * 10000) / 10000


def logit(p):
    return math.log(p / (1 - p))


def sigmoid(x):
    return 1 / (1 + math.exp(-x))


def clip(p):
    return min(0.995, max(0.005, p))


def _ts(stamp):
    """Seconds from the first 19 characters, as the jq stage does (both stamps share an offset)."""
    return calendar.timegm(time.strptime(stamp[:19], "%Y-%m-%dT%H:%M:%S"))


def _count(rows, key):
    out = {}
    for r in rows:
        out[r[key]] = out.get(r[key], 0) + 1
    return out


# ---------------------------------------------------------------- Stage A: labels and rules
def sport_of(series):
    """Six core sports only; anything else returns None and is dropped."""
    for prefix, sport in SPORT_PREFIX:   # KXNCAAF / KXNCAAMB never collide with the others
        if series.startswith(prefix):
            return sport
    return None


def is_line(series):
    return LINE_RE.search(PREFIX_RE.sub("", series, count=1)) is not None


def leg_class(series, side):
    if "PROT" in series and side == "yes":
        return "prot_floor_yes"
    if is_line(series):
        return "game_line"
    return "prop_no_ceiling" if side == "no" else "std_prop_yes"


def band(ask):
    return "a80_85" if ask < 0.85 else "b85_90" if ask < 0.90 else "c90_95" if ask < 0.95 else "d95_98"


def is_dated(parts):
    """True when the second ticker segment starts with a game date such as 26DEC27."""
    return len(parts) > 1 and DATED_RE.match(parts[1]) is not None


def kalshi_rec(sport, series, cls, side, dated=True):
    """First matching reason; 'ok' means the leg may be recommended for a Kalshi parlay."""
    if sport == "ncaab":
        return "ncaab_rule"
    if not dated:
        return "not_single_game"              # season futures such as KXNCAAFSF
    if side == "no" and series in YES_ONLY:
        return "yes_only_event"
    if cls == "std_prop_yes":
        return "yes_prop_use_prot_twin" if series in PROT_TWIN else "yes_prop_no_prot_series"
    if cls == "prop_no_ceiling" and "PROT" in series:
        return "no_side_use_std_series"       # a first-half exit pays the YES side of a *PROT market
    return "ok"


def normalise(row):
    """Stage A. Returns None for unpriced or out-of-scope legs."""
    if row.get("a") is None or row.get("b") is None:
        return None
    r = dict(row)
    if "g" in r:
        r["gid"] = r.pop("g")
    parts = r["t"].split("-")
    series = parts[0]
    sport = sport_of(series)
    if sport is None:
        return None
    a, b = r["a"], r["b"]
    r["m"] = r["m"] if r.get("m") is not None else (a + b) / 2
    r["w"] = r["w"] if r.get("w") is not None else jround((a - b) * 100) / 100
    if r.get("d") is None:
        r["d"] = r["tip"][:10] if r.get("tip") else None
    if r.get("lead") is None:                 # minutes from quote to start
        r["lead"] = jround((_ts(r["tip"]) - _ts(r["lt"])) / 60) if r.get("tip") and r.get("lt") else None
    r["sp_in"] = row.get("sp")
    cls = leg_class(series, r["sd"])
    last = parts[-1]
    rung = None
    if NUM_RE.match(last):                    # plain integers or decimals only
        rung = float(last)
        rung = int(rung) if rung == int(rung) else rung
    if len(parts) >= 4 or (len(parts) == 3 and cls != "game_line"):
        pk = parts[2]
    else:
        pk = None
    size = r["sz"] if r.get("sz") is not None else 5
    r.update(ser=series, sp=sport, cls=cls, gk=parts[1] if len(parts) > 1 else None, pk=pk, rung=rung,
             bd=band(a) if 0.80 <= a <= 0.98 else None,
             elig=(0.80 <= a <= 0.98 and r["w"] <= 0.0501 and size >= 5),
             tier=0.90 if r["m"] >= 0.90 else 0.85 if r["m"] >= 0.85 else None)
    r["krec"] = kalshi_rec(sport, series, cls, r["sd"], is_dated(parts))
    return r


# ---------------------------------------------------------------- Stage B: the By-sport table
def universe_table(rows, slate_date=None):
    """Stage B for one slate. rows are Stage A rows of that slate."""
    by_sport = defaultdict(list)
    for r in rows:
        by_sport[r["sp"]].append(r)
    sports = []
    for sport in sorted(by_sport):
        L = by_sport[sport]
        E = [r for r in L if r["elig"] and r["krec"] != "yes_only_event"]   # reference definition
        ok = [r for r in E if r["krec"] == "ok"]
        ok90 = [r for r in ok if r["a"] >= 0.90]
        sports.append({
            "sport": sport, "sides_quoted": len(L), "d80": len(E),
            "d85": sum(r["a"] >= 0.85 for r in E), "d90": sum(r["a"] >= 0.90 for r in E),
            "d95": sum(r["a"] >= 0.95 for r in E),
            "yes80": sum(r["sd"] == "yes" for r in E), "no80": sum(r["sd"] == "no" for r in E),
            "prot_yes80": sum(r["cls"] == "prot_floor_yes" for r in E),
            "prot_yes90": sum(r["cls"] == "prot_floor_yes" and r["a"] >= 0.90 for r in E),
            "prot_yes95": sum(r["cls"] == "prot_floor_yes" and r["a"] >= 0.95 for r in E),
            "games": len({r["gk"] for r in L}),
            "krec80": len(ok), "krec90": len(ok90), "games_krec90": len({r["gk"] for r in ok90}),
            "players_no90": len({r["pk"] for r in ok90 if r["cls"] == "prop_no_ceiling"}),
            "players_prot95": len({r["pk"] for r in E if r["a"] >= 0.95 and r["cls"] == "prot_floor_yes"}),
            "mean_mid90": r4(sum(r["m"] for r in ok90) / len(ok90)) if ok90 else None,
            "by_class": _count(E, "cls"),
            "by_krec": _count([r for r in L if r["elig"]], "krec"),
        })
    if slate_date is None and rows:
        slate_date = rows[0]["d"]
    return {"schema": SCHEMA_UNIVERSE, "slate_date": slate_date, "sports": sports}


# ---------------------------------------------------------------- Stage C: as-of table
def fit_shift(rows):
    """delta solving sum(y - sigmoid(logit(mid) + delta)) = 0; eight Newton steps from 0."""
    lm = [logit(clip(r["m"])) for r in rows]
    sy = sum(r["y"] for r in rows)
    d = 0.0
    for _ in range(8):
        p = [sigmoid(x + d) for x in lm]
        d = d + (sy - sum(p)) / (sum(q * (1 - q) for q in p) + 0.000001)
    return d


def cell_stats(rows):
    n = len(rows)
    hit = sum(r["y"] for r in rows) / n
    mid = sum(r["m"] for r in rows) / n
    by_date = defaultdict(float)
    for r in rows:
        by_date[r["d"]] += r["y"] - r["m"] - (hit - mid)
    D = len(by_date)
    se = math.sqrt(D / (D - 1) * sum(v * v for v in by_date.values())) / n if D > 1 else None
    return {"n": n, "D": D, "G": len({r.get("gx") for r in rows}), "hit": hit, "mid": mid,
            "ask": sum(r["a"] for r in rows) / n, "gap": hit - mid, "se": se, "dl": fit_shift(rows)}


def _simple_cls(market, side):
    if market in ("moneyline", "spread", "total"):
        return "game_line"
    return "prop_no_ceiling" if side == "no" else "std_prop_yes"


def _default_krec(sport, cls):
    if sport == "ncaab":
        return "ncaab_rule"
    if cls == "std_prop_yes":
        return "yes_prop_no_prot_series" if sport == "nhl" else "yes_prop_use_prot_twin"
    return "ok"


def training_rows(rows):
    """The row dispatch of stage_c_asof_table.jq, in input order: band legs with a game id in gx.

    rows is the concatenation the jq call reads: tracked panel (has 'ty'), Stage A rows,
    the Dec 26 tracker slice (has 'nf'), Stage A rows of the slate being built.
    """
    gid_map = {}
    for r in rows:
        if "gk" in r and r.get("gid") is not None and re.match("^[0-9]+", str(r["gid"])):
            gid_map[r["gk"]] = r["gid"]
    out = []
    for r in rows:
        if "ty" in r:
            if not (r["post"] == 0 and r["m"] is not None and 0.80 <= r["a"] <= 0.98
                    and (r["a"] - r["m"]) * 2 <= 0.0501):
                continue
            x = {"sp": r["sp"], "cls": _simple_cls(r["ty"], r["sd"]), "sd": r["sd"], "d": r["d"],
                 "gx": r["g"], "a": r["a"], "m": r["m"], "y": r["y"], "src": "trk", "lead": r.get("lead")}
        elif "nf" in r:
            if not (r["y"] is not None and r["a"] is not None and r["b"] is not None and r["lt"] < r["tip"]
                    and 0.80 <= r["a"] <= 0.98 and r["a"] - r["b"] <= 0.0501):
                continue
            x = {"t": r["t"], "sp": r["sp"], "cls": _simple_cls(r["mk"], r["sd"]), "sd": r["sd"], "d": r["d"],
                 "gx": r["g"], "a": r["a"], "m": (r["a"] + r["b"]) / 2, "y": r["y"], "src": "trk26"}
        else:
            if not r.get("elig"):
                continue
            x = {k: r.get(k) for k in ("t", "sp", "cls", "sd", "d", "a", "b", "m", "w", "y", "src", "bd",
                                       "krec", "pk", "rung", "ser", "lead", "tip", "lt", "cp")}
            x["gx"] = gid_map.get(r["gk"], r["gk"])
        if x.get("krec") is None:
            x["krec"] = _default_krec(x["sp"], x["cls"])
        out.append(x)
    return out


def asof_table(graded, slate_date):
    """Stage C. graded: eligible rows with y; only dates before slate_date are used."""
    train = [r for r in graded if r["d"] < slate_date and r.get("y") is not None]
    groups = {"sport": defaultdict(list), "cls": defaultdict(list), "cell": defaultdict(list)}
    for r in train:
        groups["sport"][r["sp"]].append(r)
        groups["cls"][r["cls"] + "|" + r["sd"]].append(r)
        groups["cell"][r["sp"] + "|" + r["cls"] + "|" + r["sd"]].append(r)
    return {"asof": slate_date, "n_train": len(train), "dates_train": len({r["d"] for r in train}),
            "d_pool": fit_shift(train) if train else 0.0,
            "sport": {k: cell_stats(v) for k, v in groups["sport"].items()},
            "cls": {k: cell_stats(v) for k, v in groups["cls"].items()},
            "cell": {k: cell_stats(v) for k, v in groups["cell"].items()}}


# ---------------------------------------------------------------- Stage D: shadow rows
def grade_of(n, D):
    return "A" if n >= 1000 and D >= 10 else "B" if n >= 300 and D >= 7 else "C" if n >= 100 and D >= 4 else "none"


def shadow_row(leg, table, built_at_utc):
    """Stage D. leg is an eligible Stage A row (or a training_rows row); table is asof_table()."""
    lm, dp = logit(clip(leg["m"])), table["d_pool"]
    s = table["sport"].get(leg["sp"])
    key = leg["sp"] + "|" + leg["cls"] + "|" + leg["sd"]
    c = table["cell"].get(key)
    ok_s = s is not None and s["n"] >= 300 and s["D"] >= 4
    ok_c = c is not None and c["n"] >= 100 and c["D"] >= 4
    p_sport = sigmoid(lm + (s["dl"] if ok_s else dp))
    p_sc = sigmoid(lm + ((dp + c["n"] / (c["n"] + SHRINK_K) * (c["dl"] - dp)) if ok_c else dp))
    hair = PROT_YES_SHIFT.get(leg["sp"]) if leg["cls"] == "prot_floor_yes" else None
    p_class = sigmoid(logit(clip(leg["a"])) + hair) if hair is not None else leg["m"]
    z = c["gap"] / c["se"] if c and c["se"] else None
    grade = grade_of(c["n"], c["D"]) if c else "none"
    parts = leg["t"].split("-")
    game_key = parts[1] if len(parts) > 1 else None
    return {
        "schema": SCHEMA_LEG, "built_at_utc": built_at_utc, "quote_logged_at": leg.get("lt"),
        "slate_date": leg.get("d"), "ticker": leg["t"], "side": leg["sd"], "sport": leg["sp"],
        "series": leg["ser"], "leg_class": leg["cls"], "game_key": game_key,
        "game_id": leg.get("gx") or leg.get("gid") or game_key, "player_key": leg["pk"],
        "rung": leg["rung"], "ask": leg["a"], "bid": leg["b"], "mid": leg["m"], "width": leg["w"],
        "band": leg["bd"], "tier": 0.90 if leg["m"] >= 0.90 else 0.85 if leg["m"] >= 0.85 else None,
        "lead_min": leg.get("lead"), "booster_eligible": True, "kalshi_rec": leg["krec"],
        "kalshi_rec_ok": leg["krec"] == "ok", "dabble_sport_ok": True, "p_mid": leg["m"],
        "p_pool": r4(sigmoid(lm + dp)), "p_sport": r4(p_sport), "p_sport_class": r4(p_sc),
        "p_class": r4(p_class), "p_leg_shadow": r4(min(leg["m"], p_sc, p_class)), "d_pool": r4(dp),
        "d_sport": r4(s["dl"]) if ok_s else None, "d_sport_class": r4(c["dl"]) if ok_c else None,
        "fb_sport": not ok_s, "fb_cell": not ok_c, "cell_key": key,
        "cell_n": c["n"] if c else 0, "cell_dates": c["D"] if c else 0,
        "cell_hit": r4(c["hit"]) if c else None, "cell_mid": r4(c["mid"]) if c else None,
        "cell_gap": r4(c["gap"]) if c else None, "cell_se": r4(c["se"]) if c else None,
        "cell_z": jround(z * 100) / 100 if z is not None else None, "evidence_grade": grade,
        "sport_cell_warn": grade in ("A", "B") and z is not None and z <= -2,
        "nhl_no_prop_flag": (leg["sp"] == "nhl" and leg["sd"] == "no" and leg["cls"] == "prop_no_ceiling"
                             and leg["w"] <= 0.0401 and leg["ser"] == "KXNHLPTS"),
        "prot_tier90_ok": leg["cls"] == "prot_floor_yes" and leg["a"] >= 0.95 and leg["w"] <= 0.0401,
        "rank_key": "mid", "stake_usd": 0.00, "y": None, "graded_at_utc": None}


# ---------------------------------------------------------------- Stage E: post-mortem
def _st(rows, cluster):
    n = len(rows)
    gap = sum(r["y"] - r["m"] for r in rows) / n
    acc = defaultdict(float)
    for r in rows:
        acc[cluster(r)] += r["y"] - r["m"] - gap
    D = len(acc)
    se = math.sqrt(D / (D - 1) * sum(v * v for v in acc.values())) / n if D > 1 else None
    return {"hit": r4(sum(r["y"] for r in rows) / n), "p": r4(sum(r["m"] for r in rows) / n),
            "gap": r4(gap), "se": r4(se)}


def postmortem(rows, slate_date):
    """Stage E. rows: graded rows with sp, cls, sd, d, m, y and a game id in gx."""
    L = [r for r in rows if r["d"] == slate_date and r.get("y") is not None]
    N, M = len(L), sum(1 - r["y"] for r in L)

    def block(key_fn, label):
        groups = defaultdict(list)
        for r in L:
            groups[key_fn(r)].append(r)
        out = []
        for k in sorted(groups):
            G = groups[k]
            miss = sum(1 - r["y"] for r in G)
            row = {label: k, "n": len(G), "games": len({r["gx"] for r in G}), "misses": miss,
                   "share_legs": r4(len(G) / N), "share_misses": r4(miss / M) if M else None}
            if label == "cell":
                row["brier_mid"] = r4(sum((r["m"] - r["y"]) * (r["m"] - r["y"]) for r in G) / len(G))
            row.update(_st(G, lambda r: r["gx"]))
            out.append(row)
        return out

    return {"schema": SCHEMA_POSTMORTEM, "slate_date": slate_date, "legs": N, "misses": M,
            "hit": r4((N - M) / N) if N else None,
            "rows": block(lambda r: r["sp"] + "|" + r["cls"] + "|" + r["sd"], "cell"),
            "by_sport": block(lambda r: r["sp"], "sport")}


# ---------------------------------------------------------------- Stage F: zero-dollar plans
def _best_per_game(pool):
    best = {}
    for r in pool:                               # jq max_by keeps the last of equal maxima
        cur = best.get(r["game_id"])
        if cur is None or r["p_mid"] >= cur["p_mid"]:
            best[r["game_id"]] = r
    return [best[g] for g in sorted(best)]


def _plan(picks, name):
    p_mid = p_shadow = mult = 1.0
    for r in picks:
        p_mid *= r["p_mid"]
        p_shadow *= r["p_leg_shadow"]
        mult /= r["ask"]
    n = len(picks)
    return {"rule": name, "n_legs": n, "sports": _count(picks, "sport"),
            "games": len({r["game_id"] for r in picks}),
            "mean_mid": r4(sum(r["p_mid"] for r in picks) / n) if n else None,
            "mean_ask": r4(sum(r["ask"] for r in picks) / n) if n else None,
            "p_all_hit_mid": r4(p_mid), "p_all_hit_shadow": r4(p_shadow), "posted_multiplier": r4(mult),
            "stake_usd": 0.00,
            "legs": [{"ticker": r["ticker"], "side": r["side"], "sport": r["sport"], "leg_class": r["leg_class"],
                      "ask": r["ask"], "mid": r["p_mid"], "p_leg_shadow": r["p_leg_shadow"]} for r in picks]}


def slate_plans(shadow_rows, slate_date, n_legs=8, min_mid=0.90):
    """Stage F. One leg per game, ranked by mid; the round-robin is kept only as the rejected arm."""
    pool = [r for r in shadow_rows if r["kalshi_rec_ok"] and r["p_mid"] >= min_mid]
    legs = _best_per_game(pool)
    top = sorted(legs, key=lambda x: -x["p_mid"])[:n_legs]
    by_sport = defaultdict(list)
    for r in legs:
        by_sport[r["sport"]].append(r)
    ranked = []
    for sport in sorted(by_sport):
        for i, r in enumerate(sorted(by_sport[sport], key=lambda x: -x["p_mid"])):
            ranked.append((i, r))
    rr = [r for _, r in sorted(ranked, key=lambda x: (x[0], -x[1]["p_mid"]))][:n_legs]
    pool_by_sport = {}
    for sport in sorted({r["sport"] for r in pool}):
        P = [r for r in pool if r["sport"] == sport]
        pool_by_sport[sport] = {"legs": len(P), "games": len({r["game_id"] for r in P}),
                                "players": len({r["player_key"] for r in P})}
    return {"schema": SCHEMA_PLAN, "slate_date": slate_date, "pool_legs": len(pool),
            "pool_games": len({r["game_id"] for r in pool}), "pool_by_sport": pool_by_sport,
            "plans": [_plan(top, "top8_mid_one_per_game"), _plan(rr, "top8_sport_round_robin")]}


# ---------------------------------------------------------------- Stage G: pre-bet audit
def label_leg(leg, kind="kalshi"):
    """Sport, class and rule reason for one ticket leg. No price is needed."""
    r = dict(leg)
    if kind == "dabble":
        league = (r.get("league") or "").lower()
        r["sp"] = league if league in SIX else "out"
        r["ser"], r["cls"], r["gk"] = None, "dabble_leg", r.get("event")
        r["krec"] = "out_of_scope" if r["sp"] == "out" else "ok"     # Kalshi rules do not apply
        return r
    parts = r["t"].split("-")
    sport = sport_of(parts[0])
    r["ser"], r["sp"] = parts[0], sport or "out"
    r["cls"] = leg_class(parts[0], r["sd"])
    r["gk"] = parts[1] if len(parts) > 1 else None
    r["krec"] = ("out_of_scope" if sport is None
                 else kalshi_rec(sport, parts[0], r["cls"], r["sd"], is_dated(parts)))
    return r


def dabble_slip_ok(legs):
    """Dabble slips are always exactly 16 legs."""
    return len(legs) == 16


def prebet_audit(ticket):
    """Stage G. ticket: {ticket, kind: 'kalshi' | 'dabble', d, legs: [...]}. Read-only verdict."""
    kind = ticket["kind"]
    L = [label_leg(x, kind) for x in ticket["legs"]]
    F = [x for x in L if x["krec"] not in ("ok", "out_of_scope")]
    O = [x for x in L if x["sp"] == "out"]
    per_game = _count([x for x in L if x["sp"] != "out" and x["gk"] is not None], "gk")
    G = list(per_game.values())
    gmax = max(G) if G else 0
    dab = ("PASS" if dabble_slip_ok(L) else "FAIL") if kind == "dabble" else "NA"
    sport_mix = {}
    for sport in sorted({x["sp"] for x in L if x["sp"] != "out"}):
        S = [x for x in L if x["sp"] == sport]
        sport_mix[sport] = {"legs": len(S), "by_class": _count(S, "cls")}
    if F or O or dab == "FAIL":
        verdict = "FAIL"
    elif gmax > 1:
        verdict = "WARN"
    else:
        verdict = "PASS"
    return {
        "schema": SCHEMA_AUDIT, "ticket": ticket.get("ticket"), "kind": kind, "slate_date": ticket.get("d"),
        "n_legs": len(L),
        "rule": {"status": "FAIL" if F else "PASS", "n_fail": len(F), "by_reason": _count(F, "krec"),
                 "fails": [{"t": x.get("t"), "sd": x.get("sd"), "krec": x["krec"]} for x in F]},
        "scope": {"status": "FAIL" if O else "PASS", "n_dropped": len(O),
                  "dropped": [x.get("t") or x.get("league") for x in O]},
        "independence": {"status": "WARN" if gmax > 1 else "PASS", "games": len(G),
                         "games_multi": sum(g > 1 for g in G), "max_legs_per_game": gmax,
                         "same_game_extra_legs": sum(g - 1 for g in G)},
        "sport_mix": sport_mix, "dabble_len": dab, "verdict": verdict, "stake_usd": 0.00,
        "legs": [{"t": x.get("t"), "sd": x.get("sd"), "sp": x["sp"], "cls": x["cls"], "krec": x["krec"],
                  "gk": x["gk"], "a": x.get("a"), "o": x.get("o")} for x in L],
        "result": ticket.get("result"), "complete": ticket.get("complete")}


# ---------------------------------------------------------------- CLI
def read_jsonl(path):
    with open(path) as fh:
        return [json.loads(line) for line in fh if line.strip()]


def main():
    ap = argparse.ArgumentParser(description="CLA-263 by-sport shadow rows and pre-bet audit (zero-dollar)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sh = sub.add_parser("shadow", help="write shadow leg rows for one slate")
    sh.add_argument("--legs", required=True, help="JSONL of quoted legs: t, sd, a, b, tip, lt")
    sh.add_argument("--graded", required=True, help="JSONL of graded Stage A rows (elig, y, d)")
    sh.add_argument("--slate-date", required=True)
    sh.add_argument("--built-at-utc", required=True)
    sh.add_argument("--out", required=True)
    au = sub.add_parser("audit", help="write one audit row per ticket")
    au.add_argument("--tickets", required=True, help="JSONL of tickets: ticket, kind, d, legs")
    au.add_argument("--out", required=True)
    args = ap.parse_args()
    if args.cmd == "audit":
        rows = [prebet_audit(t) for t in read_jsonl(args.tickets)]
        with open(args.out, "w") as fh:
            for row in rows:
                fh.write(json.dumps(row) + "\n")
        print(json.dumps({"tickets": len(rows), "verdicts": _count(rows, "verdict")}))
        return
    legs = [x for x in (normalise(r) for r in read_jsonl(args.legs)) if x and x["elig"]]
    table = asof_table([r for r in read_jsonl(args.graded) if r.get("elig")], args.slate_date)
    with open(args.out, "w") as fh:
        for leg in legs:
            fh.write(json.dumps(shadow_row(leg, table, args.built_at_utc)) + "\n")
    print(json.dumps({"rows": len(legs), "universe": universe_table(legs, args.slate_date)}))


if __name__ == "__main__":
    main()
