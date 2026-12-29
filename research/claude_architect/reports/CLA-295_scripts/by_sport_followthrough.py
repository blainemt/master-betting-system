#!/usr/bin/env python3
"""CLA-295 by-sport follow-through: Python port of the jq stages H, A (labels), I, J1, J2, J3.

STATUS: NEVER EXECUTED. python3 is refused in the research runner, so every number in the
CLA-295 report came from the inline jq programs saved beside this file (stage_*.jq,
score_*.jq, summary_dec27.jq). This module is a line-by-line port of those programs and has
not been run once. Treat it as untested until test_by_sport_followthrough.py passes on a
box where Python is allowed.

Research only. It reads JSON / JSONL files and writes JSON; it opens no database, makes no
network call, places no order and sends no RFQ. stake_usd is always 0.00.

Stages
  H    pool_legs(), last_pregame()      prewarm pool snapshots -> last pre-game quote per leg
  A    label_pool_row()                 sport / class / kalshi_rec labels (CLA-263 Stage A v2)
  I    full_audit(), audit_tickets()    cla295.by_sport_full_audit.v1 rows
  J1   walk_forward_placed()            as-of logit shifts on unique placed legs (game-dated)
  J2   ticket_forecasts()               ticket-level expected-miss / all-hit scoring
  J3   placed_cell_table()              sport x class cell table as of a slate date

jq semantics that the port keeps on purpose
  * group_by sorts the groups by key and is stable inside a group (group_by()).
  * min of an empty list is null, and `x // 1` then gives 1 (jmin(), alt()).
  * `a // b` treats false as missing, so under_target=false and complete=false are emitted
    as null (alt()).
  * round is half away from zero (jround()), not Python's banker's rounding.
  * sums and products run left to right (jsum(), prod()); Python's built-in sum() on floats
    is compensated in 3.12+ and would differ in the last bit.
  * string + null is the string (sadd()); null compares below every number (jlt(), jge()).

CLI
  python3 by_sport_followthrough.py audit --tickets F [--table F] [--pool F] [--out F]
  python3 by_sport_followthrough.py table --graded F --asof YYYY-MM-DD [--out F]
"""

import argparse
import calendar
import json
import math
import re
import sys
import time

SCHEMA_AUDIT = "cla295.by_sport_full_audit.v1"
SCHEMA_TABLE = "cla263.sport_class_table.v1"

# Results for games on or after this date are not opened for research. The table and the
# walk-forward drop any leg whose game date is on or after it, whatever --asof says.
HOLDOUT_FIRST_DATE = "2026-12-27"

YES_ONLY_SERIES = ("KXNBAGAME", "KXNBA1H", "KXNBA1Q", "KXNBARACE", "KXNCAAMB1H", "KXNCAAF",
                   "KXNCAAFFINALIST", "KXNCAAFSF")
PROT_TWIN_SERIES = ("KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT", "KXNBAPRA", "KXNBASTL",
                    "KXNBABLK", "KXNBASTOCK", "KXNBA2D", "KXNBA3D", "KXNFLPASSYDS",
                    "KXNFLPASSTDS", "KXNFLPASSINT", "KXNFLREC", "KXNFLRECYDS", "KXNFLRSHYDS",
                    "KXNFLRRYDS", "KXNFLTD")

_SPORT_PREFIX = (("KXNBA", "nba"), ("KXNHL", "nhl"), ("KXNFL", "nfl"), ("KXNCAAF", "ncaaf"),
                 ("KXNCAAMB", "ncaab"), ("KXMLB", "mlb"))
_SFX_RE = re.compile(r"^KX(NBA|NHL|NFL|NCAAF|NCAAMB|MLB)")
_LINE_RE = re.compile(
    r"^((1H|2H|1Q|2Q|3Q|4Q|1P|2P|3P|F5)?(GAME|SPREAD|TOTAL|TEAMTOTAL|TOTALPRECISE|WINMARGIN)"
    r"|1H|2H|1Q|2Q|3Q|4Q|1P|2P|3P|F5|RACE|OT|FIRSTTDTEAM)$")
_DATED_RE = re.compile(r"^[0-9][0-9][A-Z][A-Z][A-Z][0-9][0-9]")
_TOKEN_RE = re.compile(r"^(?P<y>[0-9][0-9])(?P<m>[A-Z][A-Z][A-Z])(?P<d>[0-9][0-9])")
_TIP_MIN_RE = re.compile(r"^[0-9-]+T[0-9][0-9]:[0-9][0-9]Z")
_NUM_RE = re.compile(r"^[+-]?([0-9]+\.?[0-9]*|\.[0-9]+)([eE][+-]?[0-9]+)?$")
_MONTHS = {"JAN": "01", "FEB": "02", "MAR": "03", "APR": "04", "MAY": "05", "JUN": "06",
           "JUL": "07", "AUG": "08", "SEP": "09", "OCT": "10", "NOV": "11", "DEC": "12"}


# --------------------------------------------------------------------------------------
# jq-semantics helpers
# --------------------------------------------------------------------------------------

def truthy(v):
    """jq truthiness: only null and false are falsy (0 and "" are truthy)."""
    return v is not None and v is not False


def alt(*vals):
    """jq `a // b // c`: the first value that is neither null nor false, else the last."""
    for v in vals[:-1]:
        if truthy(v):
            return v
    return vals[-1]


def jq_key(v):
    """Sort key reproducing jq ordering for the scalar types used here."""
    if v is None:
        return (0, 0)
    if v is False:
        return (1, 0)
    if v is True:
        return (2, 0)
    if isinstance(v, (int, float)):
        return (3, v)
    if isinstance(v, str):
        return (4, v)
    raise TypeError("jq_key: unsupported type %r" % type(v))


def jlt(a, b):
    return jq_key(a) < jq_key(b)


def jle(a, b):
    return jq_key(a) <= jq_key(b)


def jge(a, b):
    return jq_key(a) >= jq_key(b)


def jmin(vals):
    """jq min: null for an empty list; null sorts below numbers."""
    vals = list(vals)
    if not vals:
        return None
    return min(vals, key=jq_key)


def jmax(vals):
    vals = list(vals)
    if not vals:
        return None
    return max(vals, key=jq_key)


def jsum(vals):
    """jq add: left-to-right, null for an empty list."""
    acc = None
    for v in vals:
        acc = v if acc is None else acc + v
    return acc


def prod(vals):
    """jq `reduce .[] as $x (1; . * $x)`."""
    acc = 1
    for v in vals:
        acc = acc * v
    return acc


def sadd(*parts):
    """jq string concatenation where null is the identity."""
    return "".join(p for p in parts if p is not None)


def group_by(rows, keyfn):
    """jq group_by: groups ordered by key, original order kept inside each group."""
    groups = {}
    for r in rows:
        groups.setdefault(keyfn(r), []).append(r)
    return [groups[k] for k in sorted(groups, key=jq_key)]


def jround(x):
    """C round(): half away from zero."""
    ax = abs(x)
    f = math.floor(ax)
    r = f + 1 if (ax - f) >= 0.5 else f
    return math.copysign(float(r), x)


def r2(x):
    return jround(x * 100) / 100


def r4(x):
    return jround(x * 10000) / 10000


def r6(x):
    return jround(x * 1000000) / 1000000


def logit(p):
    return math.log(p / (1 - p))


def sigmoid(x):
    try:
        return 1 / (1 + math.exp(0 - x))
    except OverflowError:          # jq returns 1 / (1 + inf) = 0
        return 0.0


def clip(p):
    if p < 0.005:
        return 0.005
    if p > 0.995:
        return 0.995
    return p


def to_number(s):
    """jq `tonumber? // null` for a ticker fragment: a plain decimal literal or None."""
    if s is None or not _NUM_RE.match(s):
        return None
    v = float(s)
    if math.isinf(v):
        return v
    if v == int(v):
        return int(v)
    return v


def count(rows, pred):
    return sum(1 for r in rows if pred(r))


# --------------------------------------------------------------------------------------
# Stage A labels (CLA-263 stage_a_normalise.jq v2)
# --------------------------------------------------------------------------------------

def sport_of(series):
    for prefix, sport in _SPORT_PREFIX:
        if series.startswith(prefix):
            return sport
    return "out"


def suffix_of(series):
    return _SFX_RE.sub("", series, count=1)


def stat_of(series):
    """Series suffix with the first PROT removed: KXNBAPTSPROT and KXNBAPTS both give PTS."""
    return suffix_of(series).replace("PROT", "", 1)


def is_line(series):
    return _LINE_RE.search(suffix_of(series)) is not None


def leg_class(series, side):
    if "PROT" in series and side == "yes":
        return "prot_floor_yes"
    if is_line(series):
        return "game_line"
    if side == "no":
        return "prop_no_ceiling"
    return "std_prop_yes"


def is_dated(parts):
    token = parts[1] if len(parts) > 1 else None
    return _DATED_RE.search(alt(token, "")) is not None


def kalshi_rec(sport, series, cls, side, parts):
    if sport == "ncaab":
        return "ncaab_rule"
    if not is_dated(parts):
        return "not_single_game"
    if side == "no" and series in YES_ONLY_SERIES:
        return "yes_only_event"
    if cls == "std_prop_yes":
        return "yes_prop_use_prot_twin" if series in PROT_TWIN_SERIES else "yes_prop_no_prot_series"
    if cls == "prop_no_ceiling" and "PROT" in series:
        return "no_side_use_std_series"
    return "ok"


def band(ask):
    if ask < 0.85:
        return "a80_85"
    if ask < 0.90:
        return "b85_90"
    if ask < 0.95:
        return "c90_95"
    return "d95_98"


def token_date(token):
    """'26DEC27INDDEN' -> '2026-12-27'; None when the token does not start with YYMONDD."""
    if token is None:
        return None
    m = _TOKEN_RE.search(token)
    if m is None:
        return None
    return sadd("20", m.group("y"), "-", _MONTHS.get(m.group("m")), "-", m.group("d"))


def _epoch(stamp):
    return calendar.timegm(time.strptime(stamp[0:19], "%Y-%m-%dT%H:%M:%S"))


def label_pool_row(row):
    """Stage A v2 on one quote row {t, sd, a, b, tip, lt, d, ...}; None when it is dropped."""
    row = dict(row)
    if "g" in row:
        row["gid"] = row.pop("g")
    a, b = row.get("a"), row.get("b")
    if a is None or b is None:
        return None
    tip, lt = row.get("tip"), row.get("lt")
    lead = row.get("lead")
    if not truthy(lead):
        lead = jround((_epoch(tip) - _epoch(lt)) / 60) if (tip is not None and lt is not None) else None
        if lead is not None and lead == int(lead):
            lead = int(lead)
    row.update({
        "m": alt(row.get("m"), (a + b) / 2),
        "w": alt(row.get("w"), jround((a - b) * 100) / 100),
        "d": alt(row.get("d"), tip[0:10] if tip is not None else None),
        "lead": lead,
        "sp_in": alt(row.get("sp"), None),
    })
    parts = row["t"].split("-")
    ser = parts[0]
    sp = sport_of(ser)
    if sp == "out":
        return None
    cls = leg_class(ser, row.get("sd"))
    if len(parts) >= 4:
        pk = parts[2]
    elif len(parts) == 3 and cls != "game_line":
        pk = parts[2]
    else:
        pk = None
    in_band = 0.80 <= a <= 0.98
    row.update({
        "ser": ser, "sp": sp, "cls": cls,
        "gk": parts[1] if len(parts) > 1 else None,
        "pk": pk,
        "rung": to_number(parts[-1]),
        "bd": band(a) if in_band else None,
        "elig": bool(in_band and row["w"] <= 0.0501 and alt(row.get("sz"), 5) >= 5),
        "tier": 0.90 if row["m"] >= 0.90 else (0.85 if row["m"] >= 0.85 else None),
    })
    row["krec"] = kalshi_rec(sp, ser, cls, row.get("sd"), parts)
    return row


# --------------------------------------------------------------------------------------
# Stage H: prewarm pool snapshots -> last pre-game quote per leg
# --------------------------------------------------------------------------------------

def _pt_to_utc(stamp):
    """generated_pt is Pacific Standard Time in these files: add 8 hours."""
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(_epoch(stamp) + 28800))


def _norm_tip(s):
    if s is None:
        return None
    if _TIP_MIN_RE.search(s):
        return s[0:16] + ":00Z"
    return s[0:19] + "Z"


def pool_legs(snapshot):
    """Stage H: one prewarm pool snapshot -> quote rows."""
    g = _pt_to_utc(snapshot["generated_pt"])
    out = []
    for leg in snapshot.get("legs") or []:
        ticker = leg.get("ticker")
        parts = ticker.split("-")
        out.append({
            "t": ticker, "sd": leg.get("side"), "a": leg.get("side_ask"), "b": leg.get("side_bid"),
            "tip": _norm_tip(leg.get("start_utc")), "lt": g,
            "d": token_date(parts[1] if len(parts) > 1 else ""),
            "mp": leg.get("model_p"), "shp": leg.get("sharp_p"), "bp": leg.get("best_p"),
            "rp": leg.get("rank_p"), "lty": leg.get("leg_type"), "pl": leg.get("player"),
            "inj": leg.get("injury_status"), "psrc": leg.get("prob_source"), "src": "pool",
        })
    return out


def last_pregame(rows):
    """Stage H2: per (ticker, side) keep the last quote captured before the start time."""
    out = []
    for grp in group_by(rows, lambda r: sadd(r.get("t"), "|", r.get("sd"))):
        x = [r for r in grp if jlt(r.get("lt"), r.get("tip"))]
        x.sort(key=lambda r: jq_key(r.get("lt")))
        if not x:
            continue
        row = dict(x[-1])
        row.update({"n_snap": len(x), "lt0": x[0].get("lt"), "a0": x[0].get("a")})
        out.append(row)
    return out


def pool_from_snapshots(snapshots):
    """Stage H + H2 + A: labelled pool rows ready for full_audit()."""
    rows = []
    for snap in snapshots:
        rows.extend(pool_legs(snap))
    labelled = (label_pool_row(r) for r in last_pregame(rows))
    return [r for r in labelled if r is not None]


# --------------------------------------------------------------------------------------
# Stage I: full pre-bet audit
# --------------------------------------------------------------------------------------

def grade_of(cell):
    if cell is None:
        return "none"
    n, D = cell.get("n"), cell.get("D")
    if jge(n, 1000) and jge(D, 10):
        return "A"
    if jge(n, 300) and jge(D, 7):
        return "B"
    if jge(n, 100) and jge(D, 4):
        return "C"
    return "none"


def _prot_pool(pool_rows):
    P = []
    for r in pool_rows:
        if truthy(r.get("elig")) and r.get("krec") == "ok" and r.get("cls") == "prot_floor_yes":
            q = dict(r)
            q["st"] = stat_of(q["t"].split("-")[0])
            P.append(q)
    PI = {}
    for p in P:
        PI.setdefault(sadd(p.get("pk"), "|", p["st"]), []).append({"rung": p.get("rung"), "t": p.get("t")})
    return P, PI


def _gkey(leg):
    if leg["pk"] is not None:
        return sadd("P|", leg["pk"], "|", leg["st"])
    parts = leg["t"].split("-")
    frag = alt(parts[2] if len(parts) > 2 else None, "")
    return sadd("L|", leg["ser"], "|", leg["gk"], "|", re.sub(r"[0-9.]", "", frag))


def _mean_r4(vals):
    vals = [v for v in vals if v is not None]
    if not vals:
        return None
    return r4(jsum(vals) / len(vals))


def _full_audit(ticket, table, P, PI):
    cells = (table or {}).get("cell") or {}
    anc = alt((table or {}).get("anchor"), "mid")

    # leg labels
    L = []
    for raw in ticket.get("legs") or []:
        if raw.get("t") is None:
            continue
        leg = dict(raw)
        parts = leg["t"].split("-")
        ser = parts[0]
        sp = sport_of(ser)
        sd = leg.get("sd")
        cls = leg_class(ser, sd)
        a, b = leg.get("a"), leg.get("b")
        if a is None:
            m = None
        elif b is not None:
            m = r4((a + b) / 2)
        else:
            m = a
        leg.update({
            "ser": ser, "sp": sp, "sd": sd, "a": a, "cls": cls,
            "gk": parts[1] if len(parts) > 1 else None,
            "st": stat_of(ser),
            "pk": parts[2] if len(parts) >= 4 else None,
            "rung": to_number(parts[-1]),
            "m": m,
        })
        leg["krec"] = "out_of_scope" if sp == "out" else kalshi_rec(sp, ser, cls, sd, parts)

        # cell evidence and shadow probability
        ck = sadd(sp, "|", cls, "|", sd)
        cell = cells.get(ck)
        g = grade_of(cell)
        z = cell.get("z") if cell is not None else None
        shift = cell.get("shift") if cell is not None else None
        base = a if anc == "ask" else m
        if g in ("A", "B") and z is not None and z <= -2 and shift is not None and base is not None:
            pc = r4(sigmoid(logit(clip(base)) + shift))
        else:
            pc = m
        cz = alt(z, None)
        leg.update({"ck": ck, "gr": g, "cz": cz, "pc": pc})

        fl = []
        if cls == "prot_floor_yes" and a is not None and a < 0.95:
            fl.append("prot_under95")
        if cls == "prot_floor_yes" and sp == "nfl" and "YDS" in leg["st"] and a is not None and a < 0.90:
            fl.append("nfl_prot_yds_under90")
        if leg["krec"] == "no_side_use_std_series":
            fl.append("no_on_prot")
        if g == "none":
            fl.append("cell_none")
        if g in ("A", "B") and cz is not None and cz <= -2:
            fl.append("cell_warn")
        leg["fl"] = fl
        L.append(leg)

    held = set(sadd(l["t"], "|", l["sd"]) for l in L)
    held_players = set(l["pk"] for l in L)

    # safer protected rung quoted in the pool and not on the ticket
    for l in L:
        saf = 0
        if l["cls"] == "prot_floor_yes" and l["pk"] is not None and l["rung"] is not None:
            for cand in alt(PI.get(sadd(l["pk"], "|", l["st"])), []):
                if cand["rung"] is None or not (cand["rung"] < l["rung"]):
                    continue
                if sadd(cand["t"], "|yes") not in held:
                    saf += 1
        l["saf"] = saf

    Lp = [l for l in L if l["m"] is not None]

    # collapse nested rungs and corridors of one player-stat (or one line family)
    GR = []
    for grp in group_by(Lp, _gkey):
        py = alt(jmin(l["m"] for l in grp if l["sd"] == "yes"), 1)
        pn = alt(jmin(l["m"] for l in grp if l["sd"] == "no"), 1)
        hy = alt(jmin(l["pc"] for l in grp if l["sd"] == "yes"), 1)
        hn = alt(jmin(l["pc"] for l in grp if l["sd"] == "no"), 1)
        GR.append({"n": len(grp), "sp": grp[0]["sp"], "py": py, "pn": pn, "hy": hy, "hn": hn,
                   "p": max(py + pn - 1, 0.0001), "ph": max(hy + hn - 1, 0.0001)})

    G = [len(g) for g in group_by([l for l in L if l["sp"] != "out" and l["gk"] is not None],
                                  lambda l: l["gk"])]
    g_max = alt(jmax(G), 0)

    def has_flag(name):
        return lambda l: name in l["fl"]

    by_sport = {}
    for grp in group_by([l for l in L if l["sp"] != "out"], lambda l: l["sp"]):
        s = grp[0]["sp"]
        g = [x for x in GR if x["sp"] == s]
        games = len(set(l["gk"] for l in grp))
        by_sport[s] = {
            "legs": len(grp),
            "games": games,
            "same_game_extra_legs": len(grp) - games,
            "groups": len(g),
            "mean_ask": _mean_r4(l["a"] for l in grp),
            "mean_mid": _mean_r4(l["m"] for l in grp),
            "exp_miss": r4(alt(jsum(1 - x["p"] for x in g), 0)),
            "exp_miss_shadow": r4(alt(jsum(1 - x["ph"] for x in g), 0)),
            "p_allhit": r4(prod(x["p"] for x in g)),
            "prot_legs": count(grp, lambda l: l["cls"] == "prot_floor_yes"),
            "prot_under95": count(grp, has_flag("prot_under95")),
            "no_ceiling_legs": count(grp, lambda l: l["cls"] == "prop_no_ceiling"),
            "no_on_prot": count(grp, has_flag("no_on_prot")),
            "line_legs": count(grp, lambda l: l["cls"] == "game_line"),
            "cell_none_legs": count(grp, lambda l: l["gr"] == "none"),
            "cell_warn_legs": count(grp, has_flag("cell_warn")),
        }

    pa = prod(l["m"] for l in Lp)
    pcx = prod(x["p"] for x in GR)
    phx = prod(x["ph"] for x in GR)
    fm = alt(ticket.get("filled_mult"), ticket.get("fill_multiple"), None)
    ftf = alt(ticket.get("fill_to_fair"), None)

    F = [l for l in L if l["krec"] not in ("ok", "out_of_scope", "no_side_use_std_series")]
    n_out = count(L, lambda l: l["sp"] == "out")
    n_nop = count(L, has_flag("no_on_prot"))

    W = []
    if n_nop > 0:
        W.append("no_on_prot")
    if g_max > 1:
        W.append("same_game_legs")
    if count(L, has_flag("nfl_prot_yds_under90")) > 0:
        W.append("nfl_prot_yds_under90")
    if count(L, has_flag("cell_warn")) > 0:
        W.append("cell_warn")
    if ftf is not None and ftf < 0.6:
        W.append("fill_under_60pct_of_fair")

    if len(P) > 0:
        unused = [p for p in P if jge(p.get("a"), 0.90) and p.get("d") == ticket.get("d")]
        unused = [p for p in unused if p.get("pk") not in held_players]
        depth = {grp[0].get("sp"): len(set(p.get("pk") for p in grp))
                 for grp in group_by(unused, lambda p: p.get("sp"))}
    else:
        depth = None

    if len(F) > 0 or n_out > 0:
        verdict = "FAIL"
    elif len(W) > 0:
        verdict = "WARN"
    else:
        verdict = "PASS"

    leg_keys = ("t", "sd", "sp", "cls", "krec", "gk", "pk", "st", "rung", "a", "m", "ck", "gr",
                "cz", "pc", "saf", "fl")
    legs_out = []
    for l in L:
        row = {k: l.get(k) for k in leg_keys}
        row["o"] = alt(l.get("o"), None)
        legs_out.append(row)

    return {
        "schema": SCHEMA_AUDIT,
        "ticket": ticket.get("ticket"),
        "kind": "kalshi",
        "slate_date": alt(ticket.get("d"), None),
        "n_legs": len(L),
        "n_priced": len(Lp),
        "price_basis": "mid" if count(L, lambda l: l.get("b") is not None) == len(L) else "ask",
        "rule": {
            "status": "FAIL" if len(F) > 0 else "PASS",
            "n_fail": len(F),
            "by_reason": {grp[0]["krec"]: len(grp) for grp in group_by(F, lambda l: l["krec"])},
            "n_no_on_prot": n_nop,
        },
        "scope": {"status": "FAIL" if n_out > 0 else "PASS", "n_dropped": n_out},
        "independence": {
            "status": "WARN" if g_max > 1 else "PASS",
            "games": len(G),
            "games_multi": count(G, lambda n: n > 1),
            "max_legs_per_game": g_max,
            "same_game_extra_legs": alt(jsum(n - 1 for n in G), 0),
        },
        "by_sport": by_sport,
        "cell": {
            "table_basis": alt((table or {}).get("basis"), "tracked_quotes" if table is not None else None),
            "table_anchor": anc if table is not None else None,
            "table_asof": alt((table or {}).get("asof"), None),
            "by_grade": {grp[0]["gr"]: len(grp) for grp in group_by(L, lambda l: l["gr"])},
            "n_warn": count(L, has_flag("cell_warn")),
        },
        "prot": {
            "n": count(L, lambda l: l["cls"] == "prot_floor_yes"),
            "under95": count(L, has_flag("prot_under95")),
            "under90": count(L, lambda l: l["cls"] == "prot_floor_yes" and l["a"] is not None and l["a"] < 0.90),
            "nfl_under95": count(L, lambda l: l["sp"] == "nfl" and "prot_under95" in l["fl"]),
            "nfl_yds_under90": count(L, has_flag("nfl_prot_yds_under90")),
            "tier95": count(L, lambda l: l["cls"] == "prot_floor_yes" and l["a"] is not None and l["a"] >= 0.95),
        },
        "switch": {
            "multi_rung_groups": count(GR, lambda x: x["n"] > 1),
            "nested_redundant_legs": len(Lp) - len(GR),
            "corridor_groups": count(GR, lambda x: x["py"] < 1 and x["pn"] < 1),
            "players_multi_stat": count(
                group_by([l for l in L if l["pk"] is not None], lambda l: l["pk"]),
                lambda grp: len(set(l["st"] for l in grp)) > 1),
            "tighter_while_safer_quoted": count(L, lambda l: l["saf"] > 0),
            "pool_prot_rows": len(P),
            "depth_prot90_unused": depth,
        },
        "value": {
            "groups": len(GR),
            "exp_miss": r4(alt(jsum(1 - x["p"] for x in GR), 0)),
            "exp_miss_shadow": r4(alt(jsum(1 - x["ph"] for x in GR), 0)),
            "p_all_product": pa,
            "p_all_collapsed": pcx,
            "p_all_shadow": phx,
            "net_multiple": fm,
            "fill_to_fair": ftf,
            "under_target": alt(ticket.get("under_target"), None),
            "value_ratio_mid": r4(fm * pcx) if fm is not None else None,
            "value_ratio_shadow": r4(fm * phx) if fm is not None else None,
        },
        "verdict": verdict,
        "warn_reasons": W,
        "stake_usd": 0.00,
        "legs": legs_out,
        "result": alt(ticket.get("result"), None),
        "complete": alt(ticket.get("complete"), None),
    }


def full_audit(ticket, table=None, pool_rows=()):
    """Stage I on one ticket {ticket, d, legs:[{t, sd, a, b, o?}], filled_mult?, ...}.

    table      a cla263.sport_class_table.v1 object or None (no cell evidence, no haircut)
    pool_rows  Stage-A-labelled pool rows or () (switch line reports pool_prot_rows 0)
    """
    P, PI = _prot_pool(pool_rows)
    return _full_audit(ticket, table, P, PI)


def audit_tickets(tickets, table=None, pool_rows=()):
    P, PI = _prot_pool(pool_rows)
    return [_full_audit(t, table, P, PI) for t in tickets]


# --------------------------------------------------------------------------------------
# Stage J: walk-forward on placed legs
# --------------------------------------------------------------------------------------

def fit_shift(rows):
    """One-parameter offset-logit shift: 8 Newton steps from 0, clipped to +/-8.

    rows: dicts with l (offset logit of the anchor price) and y (1 hit, 0 miss).
    """
    rows = list(rows)
    dl = 0
    for _ in range(8):
        s0 = None
        s1 = None
        for r in rows:
            p = sigmoid(r["l"] + dl)
            s0 = (r["y"] - p) if s0 is None else s0 + (r["y"] - p)
            s1 = (p * (1 - p)) if s1 is None else s1 + (p * (1 - p))
        if s1 is not None and s1 > 0.000001:
            dl = dl + (s0 / s1)
        if dl > 8:
            dl = 8
        elif dl < -8:
            dl = -8
    return dl


def _placed_legs(graded_rows, before):
    """Graded ticket legs -> one row per ticket-leg, dated by the game token of the ticker."""
    flat = []
    for row in graded_rows:
        for leg in row.get("legs") or []:
            if leg.get("a") is None or leg.get("o") not in ("hit", "miss") or leg.get("sp") == "out":
                continue
            d = token_date(alt(leg.get("gk"), ""))
            if d is None or not (d < before):
                continue
            flat.append({"t": leg.get("t"), "sd": leg.get("sd"), "sp": leg.get("sp"),
                         "cls": leg.get("cls"), "gk": leg.get("gk"), "a": leg.get("a"),
                         "y": 1 if leg.get("o") == "hit" else 0, "d": d})
    return flat


def _unique_legs(flat, with_copies):
    U = []
    for grp in group_by(flat, lambda x: sadd(x["t"], "|", x["sd"])):
        x = dict(grp[0])
        if with_copies:
            x["copies"] = len(grp)
        if 0.5 <= x["a"] <= 0.995:
            x["l"] = logit(clip(x["a"]))
            x["ck"] = sadd(x["sp"], "|", x["cls"], "|", x["sd"])
            U.append(x)
    return U


def _st(rows, keyfn):
    """Mean gap of outcome minus ask with a cluster-robust standard error."""
    n = len(rows)
    r = jsum(x["y"] - x["a"] for x in rows) / n
    c = [jsum(x["y"] - x["a"] - r for x in grp) for grp in group_by(rows, keyfn)]
    D = len(c)
    se = r4(math.sqrt((D / (D - 1)) * jsum(v * v for v in c)) / n) if D > 1 else None
    return {"n": n, "cl": D, "hit": r4(jsum(x["y"] for x in rows) / n),
            "ask": r4(jsum(x["a"] for x in rows) / n), "gap": r4(r), "se": se}


def _grade_nd(n, D):
    if n >= 1000 and D >= 10:
        return "A"
    if n >= 300 and D >= 7:
        return "B"
    if n >= 100 and D >= 4:
        return "C"
    return "none"


def placed_cell_table(graded_rows, asof):
    """Stage J3: sport x class x side table on unique placed legs with game date before asof.

    graded_rows  CLA-263 Stage G rows (audit_tickets_graded.jsonl): labelled legs with a and o
    asof         slate date the table serves; legs dated asof or later are never used, and
                 nothing dated HOLDOUT_FIRST_DATE or later is used whatever asof is.
    """
    cut = min(asof, HOLDOUT_FIRST_DATE)
    U = _unique_legs(_placed_legs(graded_rows, cut), with_copies=False)
    sport = {}
    for grp in group_by(U, lambda u: u["sp"]):
        sport[grp[0]["sp"]] = {"n": len(grp), "D": len(set(u["d"] for u in grp)),
                               "shift": r4(fit_shift(grp))}
    cell = {}
    for grp in group_by(U, lambda u: u["ck"]):
        n = len(grp)
        D = len(set(u["d"] for u in grp))
        b = [u for u in grp if 0.80 <= u["a"] <= 0.98]
        sb = _st(b, lambda u: u["gk"]) if b else None
        if sb is not None and sb["se"] is not None and sb["se"] > 0:
            z = jround(sb["gap"] / sb["se"] * 100) / 100
        else:
            z = None
        cell[grp[0]["ck"]] = {
            "n": n, "D": D, "G": len(set(u["gk"] for u in grp)),
            "shift": r4(fit_shift(grp)),
            "shrunk_w": r4(n / (n + 2000)),
            "n_band": len(b),
            "hit": alt(sb["hit"], None) if sb else None,
            "ask": alt(sb["ask"], None) if sb else None,
            "gap": alt(sb["gap"], None) if sb else None,
            "se": alt(sb["se"], None) if sb else None,
            "se_date": _st(b, lambda u: u["d"])["se"] if b else None,
            "z": z,
            "grade": _grade_nd(n, D),
        }
    return {
        "schema": SCHEMA_TABLE, "basis": "placed_legs", "anchor": "ask", "asof": asof,
        "max_leg_date": jmax(u["d"] for u in U),
        "n_train": len(U),
        "dates_train": len(set(u["d"] for u in U)),
        "d_pool": r4(fit_shift(U)),
        "sport": sport,
        "cell": cell,
    }


def _use_sport(s):
    return s is not None and s["n"] >= 300 and s["D"] >= 4


def _use_cell(c):
    return c is not None and c["n"] >= 100 and c["D"] >= 4


def walk_forward_placed(graded_rows, min_train=500, min_dates=10):
    """Stage J1: per test date, shifts fitted on earlier game dates only, then leg forecasts.

    Returns the rows of wf_plc.jsonl: one {kind: "tab"} row per test date followed by that
    date's {kind: "leg"} rows with p_pool, p_sp, p_sc (shrunk cell) and p_scu (unshrunk cell).
    """
    U = _unique_legs(_placed_legs(graded_rows, HOLDOUT_FIRST_DATE), with_copies=True)
    out = []
    for d in sorted(set(u["d"] for u in U)):
        tr = [u for u in U if u["d"] < d]
        if not (len(tr) >= min_train and len(set(u["d"] for u in tr)) >= min_dates):
            continue
        dp = fit_shift(tr)
        ds = {}
        for grp in group_by(tr, lambda u: u["sp"]):
            ds[grp[0]["sp"]] = {"n": len(grp), "D": len(set(u["d"] for u in grp)), "s": fit_shift(grp)}
        dc = {}
        for grp in group_by(tr, lambda u: u["ck"]):
            dc[grp[0]["ck"]] = {
                "n": len(grp), "D": len(set(u["d"] for u in grp)),
                "G": len(set(u["gk"] for u in grp)), "s": fit_shift(grp),
                "hit": jsum(u["y"] for u in grp) / len(grp),
                "ask": jsum(u["a"] for u in grp) / len(grp),
            }
        out.append({"kind": "tab", "d": d, "n": len(tr), "dp": dp, "ds": ds, "dc": dc})
        for u in U:
            if u["d"] != d:
                continue
            s = ds.get(u["sp"])
            c = dc.get(u["ck"])
            row = dict(u)
            row.update({
                "kind": "leg",
                "p_pool": sigmoid(u["l"] + dp),
                "p_sp": sigmoid(u["l"] + s["s"]) if _use_sport(s) else sigmoid(u["l"] + dp),
                "p_sc": (sigmoid(u["l"] + dp + ((c["n"] / (c["n"] + 2000)) * (c["s"] - dp)))
                         if _use_cell(c) else sigmoid(u["l"] + dp)),
                "p_scu": sigmoid(u["l"] + c["s"]) if _use_cell(c) else sigmoid(u["l"] + dp),
            })
            out.append(row)
    return out


def _cse(rows, f):
    """Mean of f with a standard error clustered by slate date."""
    n = len(rows)
    m = jsum(f(r) for r in rows) / n
    c = [jsum(f(r) - m for r in grp) for grp in group_by(rows, lambda r: r["d"])]
    D = len(c)
    se = r4(math.sqrt((D / (D - 1)) * jsum(v * v for v in c)) / n) if D > 1 else None
    return {"mean": r4(m), "se": se, "D": D}


_ARMS = (("ask", "ea", "wa"), ("pool", "ep", "wp"), ("sport", "es", "ws"),
         ("cell", "ec", "wc"), ("cell_u", "eu", "wu"))


def _ticket_block(T):
    if not T:
        return None
    n = len(T)
    base = jsum(t["win"] for t in T) / n
    brier = {name: r6(jsum((t[w] - t["win"]) * (t[w] - t["win"]) for t in T) / n) for name, _, w in _ARMS}
    brier["base_rate"] = r6(jsum((base - t["win"]) * (base - t["win"]) for t in T) / n)
    mse_ask = jsum((t["miss"] - t["ea"]) * (t["miss"] - t["ea"]) for t in T) / n
    return {
        "tickets": n,
        "dates": len(set(t["d"] for t in T)),
        "legs": jsum(t["n"] for t in T),
        "miss_mean": r4(jsum(t["miss"] for t in T) / n),
        "e_mean": {name: r4(jsum(t[e] for t in T) / n) for name, e, _ in _ARMS},
        "gap": {name: _cse(T, lambda t, e=e: t["miss"] - t[e]) for name, e, _ in _ARMS},
        "rmse": {name: r4(math.sqrt(jsum((t["miss"] - t[e]) * (t["miss"] - t[e]) for t in T) / n))
                 for name, e, _ in _ARMS},
        "mse_over_indep_var": r4(mse_ask / (jsum(t["v"] for t in T) / n)),
        "wins": jsum(t["win"] for t in T),
        "sum_p_all": {name: r4(jsum(t[w] for t in T)) for name, _, w in _ARMS},
        "brier_all_hit": brier,
    }


def ticket_forecasts(wf_rows, audit_rows):
    """Stage J2: score ticket-level expected misses and all-hit forecasts.

    wf_rows     output of walk_forward_placed() (only the tab rows are used)
    audit_rows  graded full-audit rows (full_audit_graded.jsonl)
    Each ticket uses the tab row dated its slate date, so no leg of the ticket and no later
    game is in the fit. Tickets with a null ask on a graded leg or an unfinalized leg are
    left out.
    """
    tb = {}
    for r in wf_rows:
        if r.get("kind") == "tab":
            tb[r["d"]] = r
    T = []
    for t in audit_rows:
        if t.get("kind") != "kalshi" or t.get("slate_date") is None:
            continue
        tab = tb.get(t["slate_date"])
        if tab is None:
            continue
        legs = t.get("legs") or []
        g = [l for l in legs if l.get("o") in ("hit", "miss")]
        if not g or any(l.get("a") is None for l in g) or any(l.get("o") == "unfinalized" for l in legs):
            continue
        dp = tab["dp"]
        q = []
        for l in g:
            s = tab["ds"].get(l.get("sp"))
            c = tab["dc"].get(l.get("ck"))
            a = clip(l["a"])
            lo = logit(a)
            q.append({
                "sp": l.get("sp"), "cls": l.get("cls"), "y": 1 if l["o"] == "hit" else 0, "a": a,
                "pp": sigmoid(lo + dp),
                "ps": sigmoid(lo + s["s"]) if _use_sport(s) else sigmoid(lo + dp),
                "pc": (sigmoid(lo + dp + ((c["n"] / (c["n"] + 2000)) * (c["s"] - dp)))
                       if _use_cell(c) else sigmoid(lo + dp)),
                "pu": sigmoid(lo + c["s"]) if _use_cell(c) else sigmoid(lo + dp),
            })
        miss = jsum(1 - x["y"] for x in q)
        bs = {}
        for grp in group_by(q, lambda x: x["sp"]):
            bs[grp[0]["sp"]] = {
                "n": len(grp), "miss": jsum(1 - x["y"] for x in grp),
                "ea": jsum(1 - x["a"] for x in grp), "es": jsum(1 - x["ps"] for x in grp),
                "ec": jsum(1 - x["pc"] for x in grp), "eu": jsum(1 - x["pu"] for x in grp),
            }
        T.append({
            "k": t.get("ticket"), "d": t["slate_date"], "n": len(q), "miss": miss,
            "win": 1 if miss == 0 else 0,
            "ea": jsum(1 - x["a"] for x in q), "ep": jsum(1 - x["pp"] for x in q),
            "es": jsum(1 - x["ps"] for x in q), "ec": jsum(1 - x["pc"] for x in q),
            "eu": jsum(1 - x["pu"] for x in q),
            "v": jsum(x["a"] * (1 - x["a"]) for x in q),
            "wa": prod(x["a"] for x in q), "wp": prod(x["pp"] for x in q),
            "ws": prod(x["ps"] for x in q), "wc": prod(x["pc"] for x in q),
            "wu": prod(x["pu"] for x in q),
            "bs": bs,
        })

    flat = []
    for t in T:
        for sp in sorted(t["bs"], key=jq_key):
            row = {"sp": sp, "d": t["d"]}
            row.update(t["bs"][sp])
            flat.append(row)
    by_sport = []
    for grp in group_by(flat, lambda r: r["sp"]):
        legs = jsum(r["n"] for r in grp)
        by_sport.append({
            "sp": grp[0]["sp"], "tickets": len(grp), "ticket_legs": legs,
            "miss": jsum(r["miss"] for r in grp),
            "e_ask": r4(jsum(r["ea"] for r in grp)), "e_sport": r4(jsum(r["es"] for r in grp)),
            "e_cell": r4(jsum(r["ec"] for r in grp)), "e_cell_u": r4(jsum(r["eu"] for r in grp)),
            "miss_rate": r4(jsum(r["miss"] for r in grp) / legs),
            "ask_rate": r4(jsum(r["ea"] for r in grp) / legs),
            "gap_per_ticket_ask": _cse(grp, lambda r: r["miss"] - r["ea"]),
            "gap_per_ticket_sport": _cse(grp, lambda r: r["miss"] - r["es"]),
            "gap_per_ticket_cell_u": _cse(grp, lambda r: r["miss"] - r["eu"]),
        })
    return {
        "all": _ticket_block(T),
        "le16": _ticket_block([t for t in T if t["n"] <= 16]),
        "n17_40": _ticket_block([t for t in T if 16 < t["n"] <= 40]),
        "gt40": _ticket_block([t for t in T if t["n"] > 40]),
        "by_sport": by_sport,
        "winners": [{"k": t["k"][0:28] if t["k"] is not None else None, "d": t["d"], "n": t["n"],
                     "wa": r4(t["wa"]), "wc": r4(t["wc"])} for t in T if t["win"] == 1],
    }


# --------------------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------------------

def read_jsonl(path):
    with open(path, "r", encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def read_json(path):
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def _dump(obj):
    return json.dumps(obj, separators=(",", ":"), ensure_ascii=False)


def _emit(lines, out_path):
    text = "\n".join(lines) + "\n"
    if out_path:
        with open(out_path, "w", encoding="utf-8") as fh:
            fh.write(text)
    else:
        sys.stdout.write(text)


def main(argv=None):
    ap = argparse.ArgumentParser(description="CLA-295 by-sport full audit and placed-leg cell table (research only)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    a = sub.add_parser("audit", help="Stage I: one cla295.by_sport_full_audit.v1 row per ticket")
    a.add_argument("--tickets", required=True, help="JSONL of tickets {ticket, d, legs:[{t, sd, a, b}]}")
    a.add_argument("--table", help="cla263.sport_class_table.v1 JSON (optional)")
    a.add_argument("--pool", help="JSONL of pool rows; Stage H2 rows without labels are labelled here (optional)")
    a.add_argument("--out", help="output JSONL (default: stdout)")

    t = sub.add_parser("table", help="Stage J3: placed-leg sport x class table")
    t.add_argument("--graded", required=True, help="JSONL of graded ticket rows with labelled legs")
    t.add_argument("--asof", required=True, help="slate date YYYY-MM-DD the table serves")
    t.add_argument("--out", help="output JSON (default: stdout)")

    args = ap.parse_args(argv)
    if args.cmd == "audit":
        table = read_json(args.table) if args.table else None
        pool = []
        if args.pool:
            for row in read_jsonl(args.pool):
                if "krec" not in row:
                    row = label_pool_row(row)
                if row is not None:
                    pool.append(row)
        rows = audit_tickets(read_jsonl(args.tickets), table, pool)
        _emit([_dump(r) for r in rows], args.out)
    elif args.cmd == "table":
        if not re.match(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$", args.asof):
            ap.error("--asof must be YYYY-MM-DD")
        _emit([_dump(placed_cell_table(read_jsonl(args.graded), args.asof))], args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
