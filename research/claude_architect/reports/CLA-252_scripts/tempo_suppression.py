#!/usr/bin/env python3
"""CLA-252 prototype: NCAAB tempo suppression, pace control and the steal-rate shadow flag.

STATUS: NOT EXECUTED. Python is refused in the research runner that wrote this file.
The logic below is a line-for-line port of four jq programs that DID run
(stage_a_games.jq, stage_b_asof.jq, stage_c_shadow.jq, stage_d_postmortem.jq).
The unit tests in test_tempo_suppression.py assert equality with the jq outputs
saved under tests/. Run them before any use:

    python3 -m unittest test_tempo_suppression -v

Research only. Reads JSON / JSONL files, writes JSONL. No database, no network,
no orders, no production import.

Stages
  A  extract_game(summary)            ESPN summary  -> one game row
  B  build_asof(games)                game rows     -> as-of feature rows + team state
  C  emit_shadow(state, slate, legs)  state + slate -> shadow rows (schema cla252.tempo_shadow.v1)
  D  grade(shadow_rows, finals)       shadow + finals -> post-mortem rows
"""
import argparse
import glob
import json
import math
import sys
from datetime import datetime, timezone

SCHEMA_STATE = "cla252.tempo_state.v1"
SCHEMA_SHADOW = "cla252.tempo_shadow.v1"

RIDGE_APL = 3.0        # games of prior on the possession-length effects O and D
RIDGE_TEMPO = 2.5      # games of prior on the tempo effect T
PRIOR_POSS = 700.0     # possessions of league prior on steal and turnover rates
PACE_CTRL_RIDGE = 20.0  # ridge on the pace-control slope
TOL = 1e-9             # Gauss-Seidel stop: largest change in any effect
MAX_SWEEPS = 400
DEFAULT_MU = {"apl": 16.5, "stl": 0.095, "nst": 0.08, "tempo": 68.5}

DEFAULT_CFG = {
    "steal_cut": 0.10333,   # frozen in CLA-162: 67th percentile of games before 2026-12-03
    "min_prior": 4,         # both teams need this many earlier games
    "dist_lo": 15,          # YES Over rung at least this far below the close (inclusive)
    "dist_hi": 25,          # and closer than this (exclusive)
    "haircut": 0.033,       # shadow-only probability haircut on vetoed legs
    "max_state_age": 7,     # days; older state is marked stale
}
TIGHT_WIDTH = 0.045         # "quote width under 5 cents" with float slack
VETO_REASON = "NCAAB04_STEAL_UNDER"


# ----------------------------------------------------------------------------
# helpers
# ----------------------------------------------------------------------------
def _g(obj, *keys):
    """Nested lookup that returns None on any missing step (jq path semantics)."""
    cur = obj
    for k in keys:
        if isinstance(k, int):
            if not isinstance(cur, list) or k >= len(cur):
                return None
            cur = cur[k]
        else:
            if not isinstance(cur, dict):
                return None
            cur = cur.get(k)
        if cur is None:
            return None
    return cur


def _num(v):
    """jq `num`: strip '+', 'o', 'u' and parse; None when it does not parse."""
    if v is None:
        return None
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return v
    s = str(v).replace("+", "").replace("o", "").replace("u", "")
    try:
        return float(s)
    except ValueError:
        return None


def _round_half_away(x):
    return math.copysign(math.floor(abs(x) + 0.5), x)


def r6(x):
    """jq `r6`: round to six decimals, halves away from zero."""
    if x is None:
        return None
    return _round_half_away(x * 1000000.0) / 1000000.0


def _jnum(x):
    """Number to text the way jq `tostring` prints it for the values used here."""
    if isinstance(x, float) and x.is_integer():
        return str(int(x))
    return repr(x) if isinstance(x, float) else str(x)


def _day_string(dayn):
    return datetime.fromtimestamp(dayn * 86400, tz=timezone.utc).strftime("%Y-%m-%d")


def eastern_dayn(iso_utc):
    """Integer date in US Eastern standard time (UTC-5) from an ESPN 'YYYY-MM-DDTHH:MMZ' stamp."""
    ts = datetime.strptime(iso_utc[0:16] + ":00", "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc).timestamp()
    return int(math.floor((ts - 18000) / 86400))


# ----------------------------------------------------------------------------
# Stage A: one game row from an ESPN summary
# ----------------------------------------------------------------------------
def _clock_seconds(play):
    disp = _g(play, "clock", "displayValue") or "0:00"
    parts = disp.split(":")

    def tn(s):
        try:
            return float(s)
        except ValueError:
            return 0.0
    if len(parts) == 2:
        return tn(parts[0]) * 60 + tn(parts[1])
    return tn(parts[0])


def _elapsed(play):
    p = _g(play, "period", "number") or 1
    c = _clock_seconds(play)
    if p <= 2:
        return (p - 1) * 1200 + 1200 - c
    return 2400 + (p - 3) * 300 + 300 - c


def _period_start(p):
    if p <= 2:
        return (p - 1) * 1200
    return 2400 + (p - 3) * 300


def _kind(play):
    t = _g(play, "type", "text") or ""
    if "FreeThrow" in t:
        return "F"
    if "Shot" in t and t != "Block Shot":
        return "S"
    if "Turnover" in t:
        return "T"
    if t == "Offensive Rebound":
        return "O"
    if t == "Defensive Rebound":
        return "D"
    if t == "Steal":
        return "L"
    return "-"


def possession_aggregates(plays):
    """Per team: n possessions, ls/ln length sum and count (0..60 s only), sL possessions begun by a steal."""
    ev = []
    for pl in plays or []:
        k = _kind(pl)
        x = _g(pl, "team", "id")
        if k == "-" or x is None:
            continue
        ev.append({"k": k, "x": x, "t": _elapsed(pl), "p": _g(pl, "period", "number") or 1,
                   "sc": bool(pl.get("scoringPlay") or False)})
    # ESPN lists the steal before the turnover it caused; put the turnover first
    for i in range(len(ev)):
        if i + 1 < len(ev) and ev[i]["k"] == "L" and ev[i + 1]["k"] == "T" and ev[i]["t"] == ev[i + 1]["t"]:
            ev[i], ev[i + 1] = ev[i + 1], ev[i]

    agg = {}
    s = {"cur": None, "per": 0, "start": 0, "st": "P", "last": 0, "lk": "-"}

    def close():
        if s["cur"] is None:
            return
        length = s["last"] - s["start"]
        a = agg.setdefault(s["cur"], {"n": 0, "ls": 0, "ln": 0, "sL": 0})
        a["n"] += 1
        if 0 <= length <= 60:
            a["ls"] += length
            a["ln"] += 1
        if s["st"] == "L":
            a["sL"] += 1

    for e in ev:
        if s["cur"] is None or e["p"] != s["per"] or e["x"] != s["cur"]:
            close()
            prev_per, prev_lk, prev_last = s["per"], s["lk"], s["last"]
            s["cur"] = e["x"]
            if e["p"] != prev_per:
                s["st"], s["start"] = "P", _period_start(e["p"])
            elif e["k"] == "D":
                s["st"], s["start"] = "D", e["t"]
            elif e["k"] == "L":
                s["st"], s["start"] = "L", e["t"]
            elif prev_lk == "M":
                s["st"], s["start"] = "M", prev_last
            else:
                s["st"], s["start"] = "X", prev_last
            s["per"] = e["p"]
        s["last"] = e["t"]
        if e["k"] in ("S", "F"):
            s["lk"] = "M" if e["sc"] else "m"
        else:
            s["lk"] = e["k"]
    close()
    return agg


def _stat(team_box, name):
    for st in (team_box.get("statistics") or []):
        if st.get("name") == name:
            return st.get("displayValue")
    return None


def _pair_second(team_box, name):
    s = _stat(team_box, name) or ""
    parts = s.split("-") if s else []
    vals = []
    for p in parts:
        try:
            vals.append(float(p))
        except ValueError:
            vals.append(None)
    return vals[1] if len(vals) > 1 else None


def _box(teams, team_id):
    tb = {}
    for t in teams or []:
        if _g(t, "team", "id") == team_id:
            tb = t
            break
    tov = _stat(tb, "totalTurnovers")
    if tov is None:
        tov = _stat(tb, "turnovers")
    return {"fga": _pair_second(tb, "fieldGoalsMade-fieldGoalsAttempted"),
            "fta": _pair_second(tb, "freeThrowsMade-freeThrowsAttempted"),
            "orb": _num(_stat(tb, "offensiveRebounds")),
            "tov": _num(tov),
            "stl": _num(_stat(tb, "steals"))}


def extract_game(summary):
    """Stage A. Returns None unless the game is final."""
    comp = _g(summary, "header", "competitions", 0) or {}
    if _g(comp, "status", "type", "name") != "STATUS_FINAL":
        return None
    comps = comp.get("competitors") or []
    h = next((c for c in comps if c.get("homeAway") == "home"), None) or {}
    a = next((c for c in comps if c.get("homeAway") == "away"), None) or {}
    picks = sorted(summary.get("pickcenter") or [],
                   key=lambda p: (_g(p, "provider", "priority") if _g(p, "provider", "priority") is not None else 99))
    p = picks[0] if picks else {}
    teams = _g(summary, "boxscore", "teams") or []
    agg = possession_aggregates(summary.get("plays"))
    hid, aid = _g(h, "team", "id"), _g(a, "team", "id")
    return {
        "id": _g(summary, "header", "id"), "dt": comp.get("date"), "dayn": eastern_dayn(comp.get("date")),
        "hi": hid, "ai": aid,
        "hab": _g(h, "team", "abbreviation"), "aab": _g(a, "team", "abbreviation"),
        "d1h": _g(h, "team", "groups", "parent", "id") == "50",
        "d1a": _g(a, "team", "groups", "parent", "id") == "50",
        "neutral": bool(comp.get("neutralSite") or False),
        "sh": _num(h.get("score")), "sa": _num(a.get("score")),
        "np": len(h.get("linescores") or []),
        "ou": p.get("overUnder"),
        "ou_open": _num(_g(p, "total", "over", "open", "line")),
        "sp_home": p.get("spread"),
        "prov": _g(p, "provider", "name"),
        "bh": _box(teams, hid), "ba": _box(teams, aid),
        "ah": agg.get(hid), "aa": agg.get(aid),
    }


# ----------------------------------------------------------------------------
# Stage B: as-of features (walk-forward by Eastern date) and the final team state
# ----------------------------------------------------------------------------
def _prep(g):
    if not (g.get("d1h") and g.get("d1a") and g.get("sh") is not None and g.get("sa") is not None):
        return None
    ah, aa = g.get("ah"), g.get("aa")
    bh, ba = g.get("bh") or {}, g.get("ba") or {}
    ok = (ah is not None and aa is not None and ah["ln"] > 0 and aa["ln"] > 0 and
          all(bh.get(k) is not None and ba.get(k) is not None for k in ("fga", "fta", "orb", "tov")))
    mins = 40 + 5 * max(g["np"] - 2, 0)
    row = {"id": g["id"], "dt": g["dt"], "dayn": g["dayn"], "day": _day_string(g["dayn"]),
           "hi": g["hi"], "ai": g["ai"], "hab": g.get("hab"), "aab": g.get("aab"),
           "neutral": g.get("neutral"), "ou": g.get("ou"), "ou_open": g.get("ou_open"),
           "sp_home": g.get("sp_home"), "tot": g["sh"] + g["sa"], "ot": g["np"] > 2,
           "lined": g.get("ou") is not None, "ok": ok}
    if ok:
        poss_h = bh["fga"] - bh["orb"] + bh["tov"] + 0.475 * bh["fta"]
        poss_a = ba["fga"] - ba["orb"] + ba["tov"] + 0.475 * ba["fta"]
        row.update({"t40": (poss_h + poss_a) / 2 * 40 / mins,
                    "aph": ah["ls"] / ah["ln"], "apa": aa["ls"] / aa["ln"],
                    "ph": ah["n"], "pa": aa["n"], "tvh": bh["tov"], "tva": ba["tov"],
                    "slh": ah["sL"], "sla": aa["sL"]})
    return row


class _State(object):
    def __init__(self):
        self.L = {}      # team -> list of earlier-game logs
        self.AB = {}
        self.sA = self.nA = self.sS = self.sT = self.sP = self.sT40 = 0.0
        self.nG = 0
        self.O, self.D, self.T = {}, {}, {}
        self.last = 0
        self.k = 0

    def mus(self):
        return {"a": self.sA / self.nA if self.nA > 0 else DEFAULT_MU["apl"],
                "s": self.sS / self.sP if self.sP > 0 else DEFAULT_MU["stl"],
                "n": (self.sT - self.sS) / self.sP if self.sP > 0 else DEFAULT_MU["nst"],
                "t": self.sT40 / self.nG if self.nG > 0 else DEFAULT_MU["tempo"]}

    def solve(self, mu_a, mu_t):
        """Gauss-Seidel to the ridge fixed point, warm-started from the previous solution."""
        dl, k = 1.0, 0
        while not (dl < TOL or k >= MAX_SWEEPS):
            dl = 0.0
            for i, g in self.L.items():
                n = len(g)
                o = sum(r["ao"] - mu_a - self.D.get(r["o"], 0.0) for r in g) / (n + RIDGE_APL)
                d = sum(r["ad"] - mu_a - self.O.get(r["o"], 0.0) for r in g) / (n + RIDGE_APL)
                t = sum(r["t"] - mu_t - self.T.get(r["o"], 0.0) for r in g) / (n + RIDGE_TEMPO)
                dl = max(dl, abs(o - self.O.get(i, 0.0)), abs(d - self.D.get(i, 0.0)), abs(t - self.T.get(i, 0.0)))
                self.O[i], self.D[i], self.T[i] = o, d, t
            k += 1
        self.k = k
        return k


def team_features(logs, mu_s, mu_n, mu_t, t_eff):
    """Shrunk steal / turnover rates, pace-control slope and raw-minus-adjusted tempo for one team."""
    g = logs or []
    n = len(g)
    if n == 0:
        return {"n": 0, "rawT": None, "stf": mu_s, "sta": mu_s, "nstf": mu_n, "nsta": mu_n, "c": 0, "sch": 0}
    raw_t = sum(r["t"] for r in g) / n
    s_op = sum(r["op"] for r in g)
    s_p = sum(r["p"] for r in g)
    out = {"n": n, "rawT": raw_t,
           "stf": (sum(r["sf"] for r in g) + mu_s * PRIOR_POSS) / (s_op + PRIOR_POSS),
           "sta": (sum(r["sa"] for r in g) + mu_s * PRIOR_POSS) / (s_p + PRIOR_POSS),
           "nstf": (sum(r["otv"] - r["sf"] for r in g) + mu_n * PRIOR_POSS) / (s_op + PRIOR_POSS),
           "nsta": (sum(r["tv"] - r["sa"] for r in g) + mu_n * PRIOR_POSS) / (s_p + PRIOR_POSS),
           "c": sum(r["res"] * r["x"] for r in g) / (sum(r["x"] * r["x"] for r in g) + PACE_CTRL_RIDGE)}
    out["sch"] = raw_t - (mu_t + t_eff)
    return out


def expected_steal_rate(H, A, mu_s):
    return (H["stf"] + A["sta"] + A["stf"] + H["sta"]) / 2 - mu_s


def build_asof(games, steal_cut=DEFAULT_CFG["steal_cut"], min_prior=DEFAULT_CFG["min_prior"]):
    """Stage B. Features for a date are written BEFORE that date's games enter the state."""
    rows = [r for r in (_prep(g) for g in games) if r is not None]
    rows.sort(key=lambda r: r["dayn"])          # stable: input order kept inside a date
    st = _State()
    out = []
    i = 0
    while i < len(rows):
        j = i
        while j < len(rows) and rows[j]["dayn"] == rows[i]["dayn"]:
            j += 1
        day = rows[i:j]
        mu = st.mus()
        st.solve(mu["a"], mu["t"])
        for g in day:
            th, ta = st.T.get(g["hi"], 0.0), st.T.get(g["ai"], 0.0)
            H = team_features(st.L.get(g["hi"]), mu["s"], mu["n"], mu["t"], th)
            A = team_features(st.L.get(g["ai"]), mu["s"], mu["n"], mu["t"], ta)
            Oh, Dh = st.O.get(g["hi"], 0.0), st.D.get(g["hi"], 0.0)
            Oa, Da = st.O.get(g["ai"], 0.0), st.D.get(g["ai"], 0.0)
            P = mu["t"] + th + ta
            sx = expected_steal_rate(H, A, mu["s"])
            fok = H["n"] >= min_prior and A["n"] >= min_prior
            r = dict(g)
            r.update({"typ": "g", "n_h": H["n"], "n_a": A["n"], "mu_apl": mu["a"], "mu_stl": mu["s"],
                      "mu_nst": mu["n"], "mu_tempo": mu["t"], "T_h": th, "T_a": ta, "exp_pace": P,
                      "O_h": Oh, "D_h": Dh, "O_a": Oa, "D_a": Da,
                      "xapl_h": mu["a"] + Oh + Da, "xapl_a": mu["a"] + Oa + Dh,
                      "dsup": Dh + Da, "osl": Oh + Oa, "ixT": th * ta,
                      "c_h": H["c"], "c_a": A["c"], "cx": (H["c"] - A["c"]) * (th - ta) / 2,
                      "stf_h": H["stf"], "sta_h": H["sta"], "stf_a": A["stf"], "sta_a": A["sta"],
                      "sx": sx,
                      "nx": (H["nstf"] + A["nsta"] + A["nstf"] + H["nsta"]) / 2 - mu["n"],
                      "sch_h": H["sch"], "sch_a": A["sch"],
                      "features_ok": fok, "steal_under_flag": bool(fok and sx >= steal_cut),
                      "sweeps": st.k,
                      "pres": (g["t40"] - P) if g["ok"] else None,
                      "r": (g["tot"] - g["ou"]) if g["lined"] else None})
            out.append(r)
        # only now do the date's finished games enter the state (T effects frozen at the pre-date solve)
        pre_t = dict(st.T)
        for g in day:
            if not g["ok"]:
                continue
            th, ta = pre_t.get(g["hi"], 0.0), pre_t.get(g["ai"], 0.0)
            P = mu["t"] + th + ta
            st.L.setdefault(g["hi"], []).append(
                {"o": g["ai"], "t": g["t40"], "ao": g["aph"], "ad": g["apa"], "sf": g["slh"], "sa": g["sla"],
                 "p": g["ph"], "op": g["pa"], "tv": g["tvh"], "otv": g["tva"],
                 "res": g["t40"] - P, "x": (th - ta) / 2})
            st.L.setdefault(g["ai"], []).append(
                {"o": g["hi"], "t": g["t40"], "ao": g["apa"], "ad": g["aph"], "sf": g["sla"], "sa": g["slh"],
                 "p": g["pa"], "op": g["ph"], "tv": g["tva"], "otv": g["tvh"],
                 "res": g["t40"] - P, "x": (ta - th) / 2})
            st.AB[g["hi"]], st.AB[g["ai"]] = g["hab"], g["aab"]
            st.sA += g["aph"] + g["apa"]
            st.nA += 2
            st.sS += g["slh"] + g["sla"]
            st.sT += g["tvh"] + g["tva"]
            st.sP += g["ph"] + g["pa"]
            st.sT40 += g["t40"]
            st.nG += 1
            st.last = g["dayn"]
        i = j
    mu = st.mus()
    st.solve(mu["a"], mu["t"])
    teams = {}
    for tid, logs in st.L.items():
        tf = team_features(logs, mu["s"], mu["n"], mu["t"], st.T.get(tid, 0.0))
        tf.update({"ab": st.AB.get(tid), "T": st.T.get(tid, 0.0), "O": st.O.get(tid, 0.0), "D": st.D.get(tid, 0.0)})
        teams[tid] = tf
    state = {"typ": "state", "schema": SCHEMA_STATE, "asof_dayn": st.last + 1,
             "asof_day": _day_string(st.last + 1), "n_games": st.nG, "sweeps": st.k,
             "mu": {"apl": mu["a"], "stl": mu["s"], "nst": mu["n"], "tempo": mu["t"]}, "teams": teams}
    return out, state


# ----------------------------------------------------------------------------
# Stage C: shadow rows for a slate
# ----------------------------------------------------------------------------
def emit_shadow(state, slate, legs=None, cfg=None):
    """One shadow row per slate game. Nothing here changes a probability used for sizing."""
    cf = dict(DEFAULT_CFG)
    cf.update(cfg or {})
    mu = state["mu"]
    dflt = {"n": 0, "rawT": None, "stf": mu["stl"], "sta": mu["stl"], "nstf": mu["nst"], "nsta": mu["nst"],
            "c": 0, "sch": 0, "T": 0, "O": 0, "D": 0}
    by_event = {}
    for l in legs or []:
        by_event.setdefault(l["event_id"], []).append(l)
    out = []
    for g in slate:
        H0, A0 = state["teams"].get(g["hi"]), state["teams"].get(g["ai"])
        H, A = (H0 or dflt), (A0 or dflt)
        age = g["dayn"] - state["asof_dayn"]
        noleak = age >= 0
        fok = bool(H0 is not None and A0 is not None and H["n"] >= cf["min_prior"] and
                   A["n"] >= cf["min_prior"] and noleak)
        sx = expected_steal_rate(H, A, mu["stl"])
        flag = bool(fok and sx >= cf["steal_cut"])
        lined = g.get("ou") is not None
        legs0 = []
        for l in by_event.get(g["id"], []):
            thr, ask, bid, cal = l.get("thr"), l.get("ask"), l.get("bid"), l.get("cal_p")
            dist = (g["ou"] - thr) if (lined and thr is not None) else None
            in_scope = bool(l.get("side") == "yes" and dist is not None and cf["dist_lo"] <= dist < cf["dist_hi"])
            two = ask is not None and bid is not None
            mid = (ask + bid) / 2 if two else None
            cands = [v for v in (cal, mid) if v is not None]
            anc = min(cands) if cands else None
            base = mid if mid is not None else cal
            veto = bool(flag and in_scope)
            if base is None:
                p_shadow = None
            elif veto:
                p_shadow = r6(base - cf["haircut"])
            else:
                p_shadow = r6(base)
            legs0.append({"ticker": l.get("ticker"), "side": l.get("side"), "thr": thr, "dist_from_close": dist,
                          "ask": ask, "bid": bid, "mid": r6(mid), "width": r6(ask - bid) if two else None,
                          "tight_quote": bool(two and (ask - bid) < TIGHT_WIDTH),
                          "cal_p": cal, "quote_utc": l.get("quote_utc"),
                          "in_scope": in_scope, "would_veto": veto,
                          "veto_reason": VETO_REASON if veto else None,
                          "p_anchor": r6(anc), "p_shadow": p_shadow,
                          "replacement_rule": "different_game" if veto else None,
                          "placed": bool(l.get("placed") or False)})
        # the single pre-registered forward-test leg: in scope, tight quote, nearest 20 below the close
        elig = [x for x in legs0 if x["in_scope"] and x["tight_quote"]]
        ftl = None
        if elig:
            best = elig[0]
            for x in elig[1:]:                       # strict '<' keeps the first on ties, like jq min_by
                if abs(x["dist_from_close"] - 20) < abs(best["dist_from_close"] - 20):
                    best = x
            ftl = best["ticker"]
        legs_out = []
        for x in legs0:
            y = dict(x)
            y["forward_test_leg"] = bool(ftl is not None and x["ticker"] == ftl)
            legs_out.append(y)
        line = ("NCAAB-04 " + (g.get("hab") or "?") + " v " + (g.get("aab") or "?") +
                " sx=" + _jnum(r6(sx)) + " cut=" + _jnum(cf["steal_cut"]) +
                (" NO_FEATURES" if not fok else (" FLAG" if flag else " clear")) +
                ((" yes-over window (" + _jnum(float(g["ou"] - cf["dist_hi"])) + "," +
                  _jnum(float(g["ou"] - cf["dist_lo"])) + "]") if (flag and lined) else ""))
        out.append({
            "schema": SCHEMA_SHADOW, "catalog_id": "NCAAB-04", "sport": "ncaab",
            "state_asof_day": state["asof_day"], "state_asof_dayn": state["asof_dayn"],
            "state_games": state["n_games"], "state_age_days": age,
            "leak_guard": "ok" if noleak else "state_newer_than_slate",
            "stale_state": age > cf["max_state_age"],
            "event_id": g["id"], "tip_utc": g.get("dt"), "slate_dayn": g["dayn"],
            "home_id": g["hi"], "away_id": g["ai"], "home_ab": g.get("hab"), "away_ab": g.get("aab"),
            "neutral": g.get("neutral"),
            "n_prior_home": H["n"], "n_prior_away": A["n"], "features_ok": fok,
            "mu_tempo": r6(mu["tempo"]), "tempo_eff_home": r6(H["T"]), "tempo_eff_away": r6(A["T"]),
            "exp_pace": r6(mu["tempo"] + H["T"] + A["T"]),
            "apl_league": r6(mu["apl"]),
            "apl_off_home": r6(H["O"]), "apl_def_home": r6(H["D"]),
            "apl_off_away": r6(A["O"]), "apl_def_away": r6(A["D"]),
            "exp_apl_home": r6(mu["apl"] + H["O"] + A["D"]), "exp_apl_away": r6(mu["apl"] + A["O"] + H["D"]),
            "def_suppression_sum": r6(H["D"] + A["D"]),
            "pace_control_home": r6(H["c"]), "pace_control_away": r6(A["c"]),
            "pace_control_term": r6((H["c"] - A["c"]) * (H["T"] - A["T"]) / 2),
            "raw_minus_adj_tempo_home": r6(H["sch"]), "raw_minus_adj_tempo_away": r6(A["sch"]),
            "stl_forced_home": r6(H["stf"]), "stl_allowed_home": r6(H["sta"]),
            "stl_forced_away": r6(A["stf"]), "stl_allowed_away": r6(A["sta"]),
            "exp_steal_rate": r6(sx),
            "exp_nonsteal_tov_rate": r6((H["nstf"] + A["nsta"] + A["nstf"] + H["nsta"]) / 2 - mu["nst"]),
            "steal_cut": cf["steal_cut"], "steal_under_flag": flag,
            "close_total": g.get("ou"), "open_total": g.get("ou_open"),
            "home_spread": g.get("sp_home"), "line_provider": g.get("prov"),
            "veto_window": ({"market": "KXNCAAMBTOTAL", "side": "yes",
                             "thr_min_excl": g["ou"] - cf["dist_hi"],
                             "thr_max_incl": g["ou"] - cf["dist_lo"]} if (flag and lined) else None),
            "action": "shadow_only",
            "consumers": {
                "parlay_builder": {"p_adjust": 0, "shadow_veto": flag,
                                   "veto_reason": VETO_REASON if flag else None,
                                   "replacement_rule": "different_game_never_tighter_rung",
                                   "applies_to_player_props": False},
                "dabble16": {"p_adjust": 0, "action": "none"},
                "prebet_audit": {"line": line,
                                 "legs_in_flagged_game": sum(1 for x in legs_out if x["would_veto"])}},
            "legs": legs_out,
            "graded": {"final_total": None, "graded_utc": None},
        })
    return out


def choose_replacement(vetoed_event_id, candidates):
    """Standing rule: a vetoed leg is replaced by a leg from a DIFFERENT game, never a tighter rung
    on the same game. `candidates` are dicts with event_id, would_veto, p_shadow, at_exposure_cap.
    Returns the highest-p_shadow candidate that is in another game, not vetoed and not at its cap,
    or None. (Python only; no jq twin.)"""
    pool = [c for c in candidates
            if c.get("event_id") != vetoed_event_id and not c.get("would_veto")
            and not c.get("at_exposure_cap") and c.get("p_shadow") is not None]
    if not pool:
        return None
    return max(pool, key=lambda c: c["p_shadow"])


# ----------------------------------------------------------------------------
# Stage D: post-mortem grading
# ----------------------------------------------------------------------------
def grade(shadow_rows, finals):
    """`finals` maps event id -> final combined score, or is a list of rows with id, sh, sa."""
    if not isinstance(finals, dict):
        finals = {r["id"]: r["sh"] + r["sa"] for r in finals
                  if r.get("sh") is not None and r.get("sa") is not None}
    out = []
    for row in shadow_rows:
        r = dict(row)
        tot = finals.get(r["event_id"])
        res = (tot - r["close_total"]) if (tot is not None and r.get("close_total") is not None) else None
        r["graded"] = {"final_total": tot, "resid_vs_close": res,
                       "finished_under": None if res is None else res < 0,
                       "ref_yes_m15_hit": None if res is None else res >= -15,
                       "ref_yes_m20_hit": None if res is None else res >= -20}
        legs = []
        for l in r.get("legs") or []:
            if tot is None or l.get("thr") is None:
                hit = None
            elif l.get("side") == "yes":
                hit = tot > l["thr"]
            else:
                hit = tot < l["thr"]
            if hit is not False:
                tag = None
            elif l.get("would_veto"):
                tag = "NCAAB04_FLAGGED_IN_SCOPE_MISS"
            elif l.get("in_scope"):
                tag = "IN_SCOPE_UNFLAGGED_MISS"
            else:
                tag = "OUT_OF_SCOPE_MISS"
            m = dict(l)
            m.update({"hit": hit, "miss_tag": tag})
            legs.append(m)
        r["legs"] = legs
        t = next((l for l in legs if l.get("forward_test_leg")), None)
        r["postmortem"] = {
            "graded": tot is not None, "n_legs": len(legs),
            "vetoed": sum(1 for l in legs if l["would_veto"]),
            "vetoed_missed": sum(1 for l in legs if l["would_veto"] and l["hit"] is False),
            "in_scope_kept": sum(1 for l in legs if l["in_scope"] and not l["would_veto"]),
            "in_scope_kept_missed": sum(1 for l in legs if l["in_scope"] and not l["would_veto"] and l["hit"] is False),
            "test_leg": None if t is None else {"ticker": t["ticker"], "ask": t["ask"], "mid": t["mid"],
                                                "hit": t["hit"], "flagged": t["would_veto"]}}
        out.append(r)
    return out


# ----------------------------------------------------------------------------
# CLI
# ----------------------------------------------------------------------------
def _read_jsonl(path):
    with open(path) as fh:
        return [json.loads(line) for line in fh if line.strip()]


def _write_jsonl(path, rows):
    with open(path, "w") as fh:
        for r in rows:
            fh.write(json.dumps(r, separators=(",", ":")) + "\n")


def main(argv=None):
    ap = argparse.ArgumentParser(description="CLA-252 tempo suppression shadow prototype (research only)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("extract", help="stage A: ESPN summaries -> game rows")
    a.add_argument("--summaries", required=True, help="glob, e.g. 'data/cbb/summaries/*.json'")
    a.add_argument("--out", required=True)
    b = sub.add_parser("asof", help="stage B: game rows -> as-of rows and state")
    b.add_argument("--games", required=True)
    b.add_argument("--before-dayn", type=int, default=None, help="use only games before this Eastern date")
    b.add_argument("--out-rows", required=True)
    b.add_argument("--out-state", required=True)
    c = sub.add_parser("shadow", help="stage C: state + slate (+ legs) -> shadow rows")
    c.add_argument("--state", required=True)
    c.add_argument("--slate", required=True)
    c.add_argument("--legs", default=None)
    c.add_argument("--out", required=True)
    d = sub.add_parser("grade", help="stage D: shadow rows + finals -> post-mortem rows")
    d.add_argument("--shadow", required=True)
    d.add_argument("--finals", required=True)
    d.add_argument("--out", required=True)
    args = ap.parse_args(argv)

    if args.cmd == "extract":
        rows = []
        for path in sorted(glob.glob(args.summaries)):
            if path.endswith(".receipt.json"):
                continue
            with open(path) as fh:
                row = extract_game(json.load(fh))
            if row is not None:
                rows.append(row)
        _write_jsonl(args.out, rows)
    elif args.cmd == "asof":
        games = _read_jsonl(args.games)
        if args.before_dayn is not None:
            games = [g for g in games if g["dayn"] < args.before_dayn]
        rows, state = build_asof(games)
        _write_jsonl(args.out_rows, rows)
        _write_jsonl(args.out_state, [state])
    elif args.cmd == "shadow":
        state = _read_jsonl(args.state)[-1]
        slate_rows = _read_jsonl(args.slate)
        cfg = {}
        for r in slate_rows:
            if r.get("typ") == "cfg":
                cfg.update({k: v for k, v in r.items() if k != "typ"})
        legs = [r for r in slate_rows if r.get("typ") == "leg"]
        if args.legs:
            legs += [r for r in _read_jsonl(args.legs) if r.get("typ") == "leg"]
        slate = [r for r in slate_rows if r.get("typ") == "slate"]
        _write_jsonl(args.out, emit_shadow(state, slate, legs, cfg))
    elif args.cmd == "grade":
        _write_jsonl(args.out, grade(_read_jsonl(args.shadow), _read_jsonl(args.finals)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
