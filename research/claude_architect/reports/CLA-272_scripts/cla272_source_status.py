#!/usr/bin/env python3
"""CLA-272 source-status sidecar (shadow only): Python port of the jq stages in this folder.

NOT EXECUTED in the research runner (python3 is refused there). Every number in the
CLA-272 report and every fixture under tests/ was produced by the jq stage files
(stage_*.jq), pasted inline. Before any use run:
    python3 cla272_source_status.py --selftest
    python3 -m unittest test_cla272_source_status.py
and expect parity with tests/fixture_expected_*.jsonl.

Read-only: reads JSONL files, writes only the file named by --out. Places no orders,
sends no RFQs. `action` is always "none" and `stake_usd` is always 0.

Stages (same names as the jq files):
  a   normalise_quote       tracker log row -> slim quote row
  a1  asof_inputs           runs + quote rows -> one status-input row per leg at an as-of time
  a2  player_label_rollup   freshest injury label per player applied to all of that player's legs
  b   status_row            status-input row -> cla272.source_status.v3 row (None if non-core sport)
  c   sport_board / player_board
  d   ticket_rollup         status rows of ticket legs -> cla272.ticket_status.v1
  e   postmortem            graded status rows -> cla272.postmortem.v1
"""
import argparse
import json
import math
from datetime import datetime, timezone

SCHEMA = "cla272.source_status.v3"
CORE = ("nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb")
ALIAS = {"cbb": "ncaab", "cfb": "ncaaf"}
# Player-game void probability by tracker injury label, NBA, Dec 3-25 2026,
# shrunk (k + 20*base)/(n + 20): 13/1334, 15/36, 2/11 player-games; base 30/1381.
VOID_TABLE = {"nba": {"Not listed": 0.0099, "Day-To-Day": 0.2756, "Questionable": 0.0785}}
RANK = {"PASS": 0, "UNVERIFIED": 1, "FLAG": 2, "BLOCK": 3}
PM_KEYS = ("any", "GREEN", "AMBER", "RED", "PHASE_LIVE_NO_LIVE_P", "PHASE_TIPPING", "PHASE_UNKNOWN",
           "SPORT_NOT_TRACKED", "LOOK_STALE_90M", "NO_TRACKER_QUOTE", "NO_MODEL_P", "VOID_RISK_INJ",
           "QUOTE_SETTLING", "QUOTE_WIDE_5C", "MODEL_STALE_6H", "QUOTE_UNCHANGED_90M")


# ---------- jq-compatible helpers ----------
def jq_round(x):
    """C round(): half away from zero (Python round() is half-to-even, so it is not used)."""
    f = math.floor(abs(x))
    r = f + 1 if abs(x) - f >= 0.5 else f
    return -r if x < 0 else r


def _num(x):
    """Whole floats print as integers in jq."""
    if isinstance(x, float) and math.isfinite(x) and x == math.floor(x) and abs(x) < 1e17:
        return int(x)
    return x


def rnd(x, k):
    """jq `(. * k | round) / k`, None stays None."""
    return None if x is None else _num(jq_round(x * k) / k)


def alt(x, d=None):
    """jq `x // d`: only null and false count as missing (0 is kept)."""
    return d if x is None or x is False else x


def iso(t):
    """jq `floor | todate`."""
    if t is None:
        return None
    return datetime.fromtimestamp(math.floor(t), tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _naive(s):
    return int(datetime.strptime(s[0:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc).timestamp())


def ep(s):
    """Stage A time parse: first 19 characters as UTC, then the +HH / -HH offset from the last six."""
    if s is None:
        return None
    e, o = _naive(s), s[-6:]
    if o[0:1] == "-":
        return e + int(o[1:3]) * 3600
    if o[0:1] == "+":
        return e - int(o[1:3]) * 3600
    return e


def _nn(xs):
    return [x for x in xs if x is not None]


def _min(xs):
    return min(xs) if xs else None


def _max(xs):
    return max(xs) if xs else None


def _group(rows, key):
    """jq group_by: groups sorted by key, original order kept inside a group."""
    out = {}
    for r in sorted(rows, key=key):
        out.setdefault(key(r), []).append(r)
    return list(out.values())


def _nk(x):
    """Sort key putting None first, as jq does."""
    return (0, "") if x is None else (1, x)


# ---------- stage A ----------
def normalise_quote(r):
    return {"l": r.get("leg"), "tk": r.get("ticker"), "s": r.get("sport"), "m": r.get("market"),
            "sd": r.get("side"), "thr": r.get("threshold"), "g": r.get("game_id"), "pl": r.get("player"),
            "tm": r.get("team"), "tip": ep(r.get("tip")), "t": ep(r.get("logged_at")),
            "mg": ep(r.get("model_generated")), "a": r.get("ask"), "b": r.get("bid"), "cp": r.get("cal_p"),
            "mp": r.get("model_p"), "inj": r.get("injury"), "pmn": r.get("proj_min")}


# ---------- stage A1 ----------
def _slim(r):
    return {k: r.get(k) for k in ("t", "a", "b", "cp", "mp", "mg", "inj")}


def asof_inputs(rows, asof):
    """rows: runs.jsonl rows and stage A rows, in file order. asof: epoch seconds.
    Logger run stamps are naive Pacific Standard Time strings, hence the +28800 (as in the jq)."""
    runs, S, M = [], {}, {}
    for r in rows:
        if "run_at" in r:
            runs.append({"t": _naive(r["run_at"]) + 28800, "sp": sorted(r["by_sport"].keys())})
        else:
            M[r["l"]] = {k: r.get(k) for k in ("tk", "s", "m", "sd", "thr", "tip", "pl", "tm")}
            if r["t"] <= asof:
                S[r["l"]] = {"prev": (S.get(r["l"]) or {}).get("cur"), "cur": _slim(r)}
    out = []
    for leg, v in M.items():
        s = S.get(leg) or {}
        looks = [x["t"] for x in runs if x["t"] <= asof and v["s"] in x["sp"]]
        out.append({"leg": leg, "tk": v["tk"], "sd": v["sd"], "s": v["s"], "m": v["m"], "thr": v["thr"],
                    "player": v["pl"], "team": v["tm"], "tip": v["tip"], "asof": asof,
                    "cur": s.get("cur"), "prev": s.get("prev"), "look": _max(looks),
                    "live_p": None, "live_label": False, "tag": None, "ask_paid": None})
    return out


# ---------- stage A2 ----------
def player_key(tk):
    g = tk.split("-")
    return g[1] + "-" + g[2] if len(g) >= 4 else None


def player_label_rollup(rows):
    """For each (asof, player-game) take the label on the most recently changed row and attach it
    to every leg of that player as pinj = {label, t}. Ties on t go to the later row (jq max_by)."""
    rows = [dict(r, pg=player_key(r["tk"])) for r in rows]
    out = []
    for g in _group(rows, lambda r: (r["asof"], _nk(r["pg"]))):
        best = None
        if g[0]["pg"] is not None:
            for r in g:
                c = r.get("cur")
                if c is not None and c.get("inj") is not None and (best is None or c["t"] >= best["t"]):
                    best = {"label": c["inj"], "t": c["t"]}
        for r in g:
            out.append(dict(r, pinj=best))
    return out


# ---------- stage B ----------
def _mid(x):
    if x is None or x.get("a") is None:
        return None
    b = x.get("b")
    return (x["a"] + b) / 2 if (b is not None and b > 0) else x["a"]


def status_row(r, void_table=VOID_TABLE):
    sp = ALIAS.get(r.get("s"), r.get("s"))
    if sp not in CORE:
        return None
    c, p = r.get("cur"), r.get("prev")
    seg = r["tk"].split("-")
    prot = "PROT" in seg[0]
    if len(seg) >= 4:
        cls = "floor" if r.get("sd") == "yes" else "ceil"
    elif "TOTAL" in seg[0]:
        cls = "tot"
    elif "SPREAD" in seg[0]:
        cls = "spr"
    else:
        cls = "ml"
    pk = seg[1] + "-" + seg[2] if len(seg) >= 4 else None
    tip, asof, look = r.get("tip"), r["asof"], r.get("look")
    mtt = None if tip is None else (tip - asof) / 60
    phase = "unknown" if mtt is None else ("pre" if mtt >= 0 else ("tipping" if mtt >= -15 else "live"))
    ca = None if c is None else (asof - c["t"]) / 60
    la = None if look is None else (asof - look) / 60
    mage = None if (c is None or c.get("mg") is None) else (asof - c["mg"]) / 3600
    mid, pm = _mid(c), _mid(p)
    w = None if (c is None or c.get("a") is None or c.get("b") is None or c["b"] <= 0) else c["a"] - c["b"]
    if c is None:
        kind = None
    elif p is None:
        kind = "first"
    elif p.get("a") == c.get("a") and p.get("b") == c.get("b"):
        kind = "model_only"
    elif mid is None or pm is None or mid == pm:
        kind = "px_flat"
    elif mid > pm:
        kind = "px_up"
    else:
        kind = "px_dn"
    pinj = r.get("pinj")
    if pinj is not None:
        inj, injt = pinj["label"], pinj["t"]
    else:
        inj = None if c is None else c.get("inj")
        injt = c["t"] if (c is not None and c.get("inj") is not None) else None
    listed = inj is not None and inj != "Not listed"
    vt = void_table.get(sp) or {}
    vp = None if inj is None else alt(vt.get(inj), alt(vt.get("Day-To-Day")) if listed else None)
    live = (r.get("live_p") is not None) or (r.get("live_label") is True)
    untracked = la is None or la > 1440

    flags = []
    if phase == "live" and not live:
        flags.append("PHASE_LIVE_NO_LIVE_P")
    if phase == "tipping":
        flags.append("PHASE_TIPPING")
    if phase == "unknown":
        flags.append("PHASE_UNKNOWN")
    if untracked:
        flags.append("SPORT_NOT_TRACKED")
    if (not untracked) and la > 90:
        flags.append("LOOK_STALE_90M")
    if c is None and not untracked:
        flags.append("NO_TRACKER_QUOTE")
    if c is not None and c.get("cp") is None:
        flags.append("NO_MODEL_P")
    if listed:
        flags.append("VOID_RISK_INJ")
    tel = []
    if ca is not None and ca <= 35 and kind in ("px_dn", "first"):
        tel.append("QUOTE_SETTLING")
    if w is not None and w >= 0.045:
        tel.append("QUOTE_WIDE_5C")
    if mage is not None and mage >= 6:
        tel.append("MODEL_STALE_6H")
    if ca is not None and ca > 90 and (not untracked) and la <= 90:
        tel.append("QUOTE_UNCHANGED_90M")

    status = "RED" if "PHASE_LIVE_NO_LIVE_P" in flags else ("AMBER" if flags else "GREEN")
    if status == "RED":
        audit = "BLOCK"
    elif "VOID_RISK_INJ" in flags or "PHASE_TIPPING" in flags:
        audit = "FLAG"
    elif status == "AMBER":
        audit = "UNVERIFIED"
    else:
        audit = "PASS"
    if status == "RED":
        hint = "exclude"
    elif listed and cls in ("floor", "ceil"):
        hint = "swap_player"
    elif audit == "UNVERIFIED":
        hint = "unverified"
    else:
        hint = "ok"
    slate = alt(r.get("d"), None if tip is None else
                datetime.fromtimestamp(math.floor(tip - 28800), tz=timezone.utc).strftime("%Y-%m-%d"))
    return {
        "schema": SCHEMA, "asof_utc": iso(asof), "slate": slate, "leg": r.get("leg"), "ticker": r["tk"],
        "sport": sp, "side": r.get("sd"), "cls": cls, "prot": prot, "prot_required": cls == "floor",
        "player_key": pk, "player": alt(r.get("player")), "team": alt(r.get("team")),
        "ticket": alt(r.get("ticket")), "ticket_tag": alt(r.get("tag")), "venue": alt(r.get("venue"), "kalshi"),
        "tip_utc": iso(tip), "min_to_tip": rnd(mtt, 10), "phase": phase,
        "quote_changed_utc": None if c is None else iso(c["t"]), "quote_change_age_min": rnd(ca, 10),
        "last_look_utc": iso(look), "look_age_min": rnd(la, 10),
        "model_generated_utc": None if c is None else iso(c.get("mg")), "model_age_h": rnd(mage, 100),
        "ask_paid": alt(r.get("ask_paid")), "trk_ask": None if c is None else c.get("a"),
        "trk_bid": None if c is None else c.get("b"), "width": rnd(w, 10000), "p_ref": rnd(mid, 10000),
        "p_model": None if c is None else c.get("cp"), "p_live": alt(r.get("live_p")),
        "p_use": None if status == "RED" else rnd(mid, 10000), "last_change_kind": kind,
        "d_mid": None if (mid is None or pm is None) else rnd(mid - pm, 10000),
        "inj_label": inj,
        "inj_label_src": None if inj is None else ("player_latest" if pinj is not None else "own_row"),
        "inj_label_age_min": None if injt is None else rnd((asof - injt) / 60, 10),
        "void_p": vp, "flags": flags, "telemetry": tel, "status": status, "audit_check": audit,
        "builder_hint": hint, "action": "none", "stake_usd": 0,
        "placed_stake_usd": alt(r.get("stake")), "ticket_price": alt(r.get("price")),
        "ticket_n_legs": alt(r.get("n")), "void": alt(r.get("void")), "result": alt(r.get("y")),
    }


def adapt_history(r):
    """adapter_hist.jq: tracker result -> y / void / d for the T-60 history rows."""
    if r.get("r") in ("yes", "no"):
        y = 1 if r["r"] == r.get("sd") else 0
    else:
        y = r.get("y26")
    d = datetime.fromtimestamp(math.floor(r["tip"] - 28800), tz=timezone.utc).strftime("%Y-%m-%d")
    return dict(r, y=y, void=(r.get("r") == "scalar"), d=d)


# ---------- stage C ----------
def sport_board(rows):
    asof = rows[0]["asof_utc"] if rows else None
    out = []
    for sp in CORE:
        L = [r for r in rows if r["sport"] == sp]
        P = [r for r in L if r["player_key"] is not None]
        names = sorted({t for r in L for t in r["telemetry"]})
        tel = {n: sum(1 for r in L for t in r["telemetry"] if t == n) for n in names} or None
        look = _min(_nn([r["look_age_min"] for r in L]))
        lab = sum(1 for r in P if r["inj_label"] is not None)
        vr = [r for r in L if "VOID_RISK_INJ" in r["flags"]]
        if not L:
            bs = "NOT_TRACKED"
        elif alt(look, 99999) > 90:
            bs = "LOOK_STALE"
        elif P and lab == 0:
            bs = "NO_INJURY_LABELS"
        else:
            bs = "OK"
        out.append({
            "schema": "cla272.source_board.v1", "asof_utc": asof, "sport": sp, "n_legs": len(L),
            "n_games": len({r["ticker"].split("-")[1] for r in L}),
            "n_players": len({r["player_key"] for r in P}),
            "last_look_utc": _max(_nn([r["last_look_utc"] for r in L])), "look_age_min": look,
            "model_generated_utc": _max(_nn([r["model_generated_utc"] for r in L])),
            "model_age_h_min": _min(_nn([r["model_age_h"] for r in L])),
            "model_age_h_max": _max(_nn([r["model_age_h"] for r in L])),
            "first_tip_utc": _min(_nn([r["tip_utc"] for r in L])),
            "min_to_first_tip": _min(_nn([r["min_to_tip"] for r in L])),
            "n_green": sum(1 for r in L if r["status"] == "GREEN"),
            "n_amber": sum(1 for r in L if r["status"] == "AMBER"),
            "n_red": sum(1 for r in L if r["status"] == "RED"),
            "n_live": sum(1 for r in L if r["phase"] == "live"),
            "n_tipping": sum(1 for r in L if r["phase"] == "tipping"),
            "n_no_quote": sum(1 for r in L if r["trk_ask"] is None),
            "n_no_model_p": sum(1 for r in L if r["p_model"] is None),
            "n_void_risk_legs": len(vr), "n_void_risk_players": len({r["player_key"] for r in vr}),
            "inj_label_coverage": rnd(lab / len(P), 1000) if P else None,
            "telemetry": tel, "board_status": bs,
        })
    return out


def player_board(rows):
    rows = [r for r in rows if r["player_key"] is not None]
    out = []
    for g in _group(rows, lambda r: (r["sport"], r["player_key"])):
        h = g[0]
        listed = any("VOID_RISK_INJ" in r["flags"] for r in g)
        red = any(r["status"] == "RED" for r in g)
        amber = any(r["status"] == "AMBER" for r in g)
        out.append({
            "schema": "cla272.player_status.v1", "asof_utc": h["asof_utc"], "slate": h["slate"],
            "sport": h["sport"], "player_key": h["player_key"], "player": h["player"], "team": h["team"],
            "game": h["ticker"].split("-")[1], "tip_utc": h["tip_utc"], "min_to_tip": h["min_to_tip"],
            "inj_label": h["inj_label"], "inj_label_src": h["inj_label_src"],
            "inj_label_age_min": h["inj_label_age_min"], "void_p": h["void_p"], "n_legs": len(g),
            "n_floor": sum(1 for r in g if r["cls"] == "floor"),
            "n_ceil": sum(1 for r in g if r["cls"] == "ceil"),
            "status": "RED" if red else ("AMBER" if (listed or amber) else "GREEN"),
            "builder_hint": "exclude" if red else ("swap_player" if listed else h["builder_hint"]),
            "action": "none",
        })
    return out


# ---------- stage D ----------
def ticket_rollup(rows):
    rows = [r for r in rows if r.get("ticket") is not None]
    out = []
    for L in _group(rows, lambda r: r["ticket"]):
        h, n = L[0], len(L)
        vp = [_max(_nn([r["void_p"] for r in g]))
              for g in _group([r for r in L if r["player_key"] is not None], lambda r: r["player_key"])]
        known = _nn(vp)
        pnv = 1
        for x in known:
            pnv = pnv * (1 - x)
        nyp = sum(1 for r in L if r["cls"] == "floor" and not r["prot"])
        rf = []
        if h["venue"] == "dabble" and n != 16:
            rf.append("DABBLE_NOT_16")
        if h["venue"] == "kalshi" and nyp > 0:
            rf.append("YES_PROP_NOT_PROT")
        if h["ticket_n_legs"] is not None and h["ticket_n_legs"] != n:
            rf.append("LEG_COUNT_MISMATCH")
        audit = L[0]["audit_check"]
        for r in L:
            if RANK[r["audit_check"]] >= RANK[audit]:
                audit = r["audit_check"]
        n_red = sum(1 for r in L if r["status"] == "RED")
        n_amber = sum(1 for r in L if r["status"] == "AMBER")
        graded = all(r["result"] is not None for r in L)
        out.append({
            "schema": "cla272.ticket_status.v1", "ticket": h["ticket"], "ticket_tag": h["ticket_tag"],
            "venue": h["venue"], "slate": _max(_nn([r["slate"] for r in L])),
            "asof_utc": _max(_nn([r["asof_utc"] for r in L])), "n_legs": n,
            "n_legs_declared": h["ticket_n_legs"],
            "n_green": sum(1 for r in L if r["status"] == "GREEN"), "n_amber": n_amber, "n_red": n_red,
            "n_tipping": sum(1 for r in L if "PHASE_TIPPING" in r["flags"]),
            "n_unverified": sum(1 for r in L if r["audit_check"] == "UNVERIFIED"),
            "n_void_risk": sum(1 for r in L if "VOID_RISK_INJ" in r["flags"]),
            "n_players": len(vp), "n_players_void_p_unknown": len(vp) - len(known),
            "exp_void_players": rnd(sum(known) if known else 0, 10000), "p_no_void": rnd(pnv, 10000),
            "n_yes_prop": sum(1 for r in L if r["cls"] == "floor"), "n_yes_prop_not_prot": nyp,
            "sports": sorted({r["sport"] for r in L}),
            "dabble_16_ok": (n == 16) if h["venue"] == "dabble" else None,
            "rule_flags": rf, "rule_check": "BLOCK" if rf else "PASS",
            "worst_status": "RED" if n_red > 0 else ("AMBER" if n_amber > 0 else "GREEN"),
            "audit_check": audit, "action": "none", "stake_usd": 0,
            "placed_stake_usd": h["placed_stake_usd"], "ticket_price": h["ticket_price"],
            "won": all(r["result"] == 1 for r in L) if graded else None,
            "n_miss": sum(1 for r in L if r["result"] == 0),
            "n_miss_red": sum(1 for r in L if r["result"] == 0 and r["status"] == "RED"),
        })
    return out


# ---------- stage E ----------
def _cl(rows, f):
    """Mean of f and its slate-clustered standard error, both in percentage points."""
    g = [(len(v), sum(f(r) for r in v)) for v in _group(rows, lambda r: _nk(r.get("slate")))]
    N = sum(n for n, _ in g)
    e = sum(s for _, s in g) / N
    D = len(g)
    se = None
    if D > 1:
        ss = sum((s - e * n) * (s - e * n) for n, s in g)
        se = _num(jq_round(math.sqrt(ss * D / (D - 1)) / N * 10000) / 100)
    return [_num(jq_round(e * 10000) / 100), se]


def _brier(rows, f):
    return _num(jq_round(sum(f(r) * f(r) for r in rows) / len(rows) * 100000) / 100000)


def _pm_row(rows, scope, key):
    g = [r for r in rows if r.get("result") is not None and r.get("p_ref") is not None]
    o = [r for r in rows if r.get("result") is not None or r.get("void") is True]
    m = [r for r in g if r.get("p_model") is not None]
    gap = _cl(g, lambda r: r["result"] - r["p_ref"]) if g else [None, None]
    nv = sum(1 for r in o if r.get("void") is True)
    return {
        "schema": "cla272.postmortem.v1", "scope": scope, "key": key, "n_rows": len(rows), "n_graded": len(g),
        "p_ref_mean": rnd(sum(r["p_ref"] for r in g) / len(g), 1000) if g else None,
        "hit": rnd(sum(r["result"] for r in g) / len(g), 1000) if g else None,
        "gap_pp": gap[0], "gap_se_pp": gap[1],
        "brier_p_ref": _brier(g, lambda r: r["result"] - r["p_ref"]) if g else None,
        "n_model": len(m),
        "brier_p_model": _brier(m, lambda r: r["result"] - r["p_model"]) if m else None,
        "brier_p_ref_model_rows": _brier(m, lambda r: r["result"] - r["p_ref"]) if m else None,
        "n_outcome": len(o), "n_void": nv, "void_rate": rnd(nv / len(o), 1000) if o else None,
    }


def postmortem(rows, min_n=30):
    out = []
    for sc in ("ALL", "HI"):
        s1 = [r for r in rows if r.get("p_ref") is not None and r["p_ref"] >= 0.9] if sc == "HI" else rows
        for sp in ("all",) + CORE:
            s2 = s1 if sp == "all" else [r for r in s1 if r["sport"] == sp]
            for k in PM_KEYS:
                if k == "any":
                    s3 = s2
                elif k in ("GREEN", "AMBER", "RED"):
                    s3 = [r for r in s2 if r["status"] == k]
                else:
                    s3 = [r for r in s2 if k in (r["flags"] + r["telemetry"])]
                if len(s3) >= min_n:
                    out.append(_pm_row(s3, sc + "|" + sp, k))
    return out


# ---------- CLI ----------
def _read(path):
    with open(path) as fh:
        return [json.loads(x) for x in fh if x.strip()]


def _write(path, rows):
    with open(path, "w") as fh:
        for r in rows:
            fh.write(json.dumps(r, separators=(",", ":")) + "\n")


def selftest():
    T = 1798426800
    A = T - 7200

    def q(t, a, b, cp=0.9, inj="Not listed"):
        return {"t": t, "a": a, "b": b, "cp": cp, "mp": cp, "mg": A - 10800, "inj": inj}

    def row(tk, sd, asof, cur, prev=None, look=A - 900, s="nba", tip=T, **kw):
        base = {"leg": tk + ":" + sd, "tk": tk, "sd": sd, "s": s, "tip": tip, "asof": asof, "cur": cur,
                "prev": prev, "look": look, "live_p": None, "live_label": False, "tag": None, "ask_paid": None}
        base.update(kw)
        return base

    P = "KXNBAREB-26DEC27AAABBB-AAAPLAYER"
    r = status_row(row(P + "1-10", "no", A, q(A - 6300, 0.92, 0.90), q(A - 8100, 0.93, 0.91)))
    assert r["status"] == "GREEN" and r["telemetry"] == ["QUOTE_UNCHANGED_90M"] and r["p_ref"] == 0.91, r
    r = status_row(row("KXNBAREBPROT-26DEC27AAABBB-AAAPLAYER13-4", "yes", T + 2400, q(T - 1800, 0.93, 0.91)))
    assert r["status"] == "RED" and r["audit_check"] == "BLOCK" and r["p_use"] is None and r["prot"], r
    r = status_row(row(P + "14-10", "no", T + 2400, q(T - 1800, 0.91, 0.89), live_p=0.97))
    assert r["status"] == "GREEN", r
    rows = player_label_rollup([row(P + "17-8", "no", A, q(A - 12000, 0.95, 0.93, inj="Day-To-Day")),
                                row(P + "17-10", "no", A, q(A - 1800, 0.91, 0.89))])
    assert all(status_row(x)["inj_label"] == "Not listed" for x in rows), rows
    rows = player_label_rollup([row(P + "18-8", "no", A, q(A - 10800, 0.95, 0.93)),
                                row(P + "18-4", "yes", A, q(A - 1500, 0.91, 0.89, inj="Questionable"))])
    st = [status_row(x) for x in rows]
    assert all(x["builder_hint"] == "swap_player" and x["void_p"] == 0.0785 for x in st), st
    assert status_row(row("KXEPLGAME-26DEC27GGGHHH-GGG", "yes", A, q(A - 3000, 0.9, 0.88), s="soccer")) is None
    r = status_row(row("KXNFLRSHYDS-26DEC27CCCDDD-CCCPLAYER8-60", "yes", A, None, look=None, s="nfl"))
    assert r["flags"] == ["SPORT_NOT_TRACKED"] and r["audit_check"] == "UNVERIFIED", r
    assert jq_round(2.5) == 3 and jq_round(-2.5) == -3 and rnd(0.06000000000000005, 10000) == 0.06
    assert alt(0, 5) == 0 and alt(False, 5) == 5 and alt(None, 5) == 5
    legs = [dict(status_row(row(P + str(100 + i) + "-8", "no", A, q(A - 3000, 0.91, 0.89),
                                ticket="DAB", venue="dabble", n=16))) for i in range(15)]
    t = ticket_rollup(legs)[0]
    assert t["rule_flags"] == ["DABBLE_NOT_16", "LEG_COUNT_MISMATCH"] and t["dabble_16_ok"] is False, t
    assert t["action"] == "none" and t["stake_usd"] == 0
    print("selftest ok")


def main():
    ap = argparse.ArgumentParser(description="CLA-272 source-status sidecar (shadow only)")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--stage", choices=["a", "a1", "a2", "b", "c_sport", "c_player", "d", "e"])
    ap.add_argument("--in", dest="inp", nargs="+", help="input JSONL file(s); for a1 pass runs.jsonl then the stage A file")
    ap.add_argument("--out")
    ap.add_argument("--asof", help="a1 only: decision time, ISO-8601 with offset or Z")
    ap.add_argument("--history", action="store_true", help="b only: apply the history adapter first")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if not (a.stage and a.inp and a.out):
        ap.error("--stage, --in and --out are required")
    rows = [r for p in a.inp for r in _read(p)]
    if a.stage == "a":
        out = [normalise_quote(r) for r in rows]
    elif a.stage == "a1":
        if not a.asof:
            ap.error("--asof is required for stage a1")
        out = asof_inputs(rows, ep(a.asof))
    elif a.stage == "a2":
        out = player_label_rollup(rows)
    elif a.stage == "b":
        if a.history:
            rows = [adapt_history(r) for r in rows]
        out = [x for x in (status_row(r) for r in rows) if x is not None]
    elif a.stage == "c_sport":
        out = sport_board(rows)
    elif a.stage == "c_player":
        out = player_board(rows)
    elif a.stage == "d":
        out = ticket_rollup(rows)
    else:
        out = postmortem(rows)
    _write(a.out, out)
    print(json.dumps({"stage": a.stage, "rows_in": len(rows), "rows_out": len(out), "out": a.out}))


if __name__ == "__main__":
    main()
