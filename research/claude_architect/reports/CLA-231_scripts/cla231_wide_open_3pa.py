#!/usr/bin/env python3
"""CLA-231 prototype: wide-open 3PA frequency (catalog NBA-04) shadow feed.

STATUS: PYTHON PORT, NEVER EXECUTED in the authoring session (python3 was refused by
the runner). The logic that actually ran is the five jq programs beside this file
(stage_a .. stage_d). This module is a line-for-line port of them; the unittest file
asserts equality with the jq outputs stored in tests/expected_*.jsonl. Run

    python3 -m unittest test_cla231_wide_open_3pa -v

before any other use, and treat a failing parity test as a bug in this port.

Read-only on data/. Opens no database, touches no network, places nothing. Every
row it writes has promoted=false, action="NONE", p_shift=0, stake_delta_usd=0.

Stages
  A  ESPN summary        -> one game row (box line + three-point shot classes)
  B  game rows + slate   -> strictly prior ("as-of") player / opponent features
  C  as-of rows + coef   -> one shadow row per player x rung (1..6) x side
  D  shadow rows + NBA Stats closest-defender snapshots -> exact 6+ ft fields
     (no such snapshot is on disk; stage D is tested on a synthetic fixture only)
"""
from __future__ import annotations

import argparse
import glob
import json
import math
import re
import time
import unicodedata
from datetime import datetime, timezone

SCHEMA_VERSION = "cla231.nba04.v1"
FEATURE_SET = "nba04_wide_open_3pa"

K_SHARE_ATT = 10.0        # pseudo 3PA at the league share
K_RATE_MIN = 100.0        # pseudo minutes at the league per-minute rate
K_FG3_ATT = 30.0          # pseudo 3PA at the league accuracy
K_TEAM_GAMES = 5.0        # pseudo team-games at the league per-game mean
K_TEAM_SHARE_ATT = 100.0  # pseudo 3PA allowed at the league share
MIN_PLAYER_GAMES = 5
MIN_OPP_GAMES = 5
MIN_PROJ_MIN = 12.0
BAND_LO, BAND_HI = 0.02, 0.98
TERCILE_Z = 0.43
TIGHT_WIDTH = 0.05
BP59_NO_PRICE = 0.80      # research/live_snipe/preplacement_gate.py NBA3PT_NO_VETO_PRICE
STALE_GRACE_S = 10800     # a game that tipped 3+ hours ago should have a summary
RUNGS = range(1, 7)
FEATURES = ["dat", "das", "dash", "wo36", "wosh", "o36", "t36", "xwo"]
ZERO = {"t3": 0, "m3": 0, "s3": 0, "s3m": 0, "o3": 0, "pu3": 0, "c3": 0}
SUFFIXES = {"JR", "SR", "II", "III", "IV"}
WARN_FLAGS = {"LOW_SAMPLE_PLAYER", "LOW_SAMPLE_OPP", "LOW_MINUTES", "INJ_LISTED",
              "STALE_BOX_TEAM", "COVERAGE_GAP_TEAM", "OUT_OF_FIT_BAND", "WIDE_QUOTE"}


# ---------------------------------------------------------------- helpers
def name_key(name: str) -> str:
    """jq twin: ascii_downcase | gsub("[^a-z]"; ""). Non-ASCII letters are dropped."""
    return re.sub(r"[^a-z]", "", "".join(c.lower() if "A" <= c <= "Z" else c for c in name))


def name_key_folded(name: str) -> str:
    """Use for ledger / Dabble names that carry diacritics (Doncic vs Dončić)."""
    folded = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode("ascii")
    return name_key(folded)


def kalshi_player_code(name: str) -> str:
    """First initial + surname tokens, as in a Kalshi ticker (LaMelo Ball -> LBALL)."""
    folded = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode("ascii")
    toks = [t for t in re.sub(r"[^A-Z ]", "", folded.upper()).split(" ") if t and t not in SUFFIXES]
    return (toks[0][:1] + "".join(toks[1:])) if toks else ""


def iso_to_epoch(s: str) -> int:
    dt = datetime.strptime(s[:16] + ":00", "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc)
    return int(dt.timestamp())


def epoch_to_iso(e: float) -> str:
    return datetime.fromtimestamp(int(e), tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def pacific_date(e: float) -> str:
    """Fixed UTC-8 slate date, as in the jq programs (tips never fall near midnight PT)."""
    return datetime.fromtimestamp(int(e) - 28800, tz=timezone.utc).strftime("%Y-%m-%d")


def _num(v) -> float:
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


def _r5(x):
    if x is None:
        return None
    return math.copysign(math.floor(abs(x) * 100000 + 0.5), x) / 100000


def sig(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-x))


def lgt(p: float) -> float:
    return math.log(p / (1.0 - p))


def pge(mu: float, k: int) -> float:
    """P(Poisson(mu) >= k)."""
    s, t = 0.0, math.exp(-mu)
    for j in range(k):
        s += t
        t = t * mu / (j + 1)
    return 1.0 - s


def clock_seconds(play: dict) -> float:
    v = (play.get("clock") or {}).get("displayValue") or "0"
    if ":" in v:
        m, s = v.split(":", 1)
        return float(m) * 60 + float(s)
    return _num(v)


# ---------------------------------------------------------------- stage A
def _agg(shots: list) -> dict:
    return {"t3": len(shots), "m3": sum(s["m"] for s in shots),
            "s3": sum(1 for s in shots if s["set"]),
            "s3m": sum(s["m"] for s in shots if s["set"]),
            "o3": sum(1 for s in shots if s["set"] and (s["c"] or s["tr"] or s["k"])),
            "pu3": sum(1 for s in shots if s["pu"]), "c3": sum(1 for s in shots if s["c"])}


def stage_a(summary: dict):
    """One ESPN summary -> one game row, or None if the game is not final."""
    comp = summary["header"]["competitions"][0]
    if comp["status"]["type"]["name"] != "STATUS_FINAL":
        return None
    plays = summary.get("plays") or []
    tip = iso_to_epoch(comp["date"])
    teams = [{"tid": c["team"]["id"], "a": c["team"]["abbreviation"], "ha": c["homeAway"],
              "s": _num(c.get("score"))} for c in comp["competitors"]]
    shots = []
    for i, s in enumerate(plays):
        part = (s.get("participants") or [{}])[0].get("athlete") or {}
        if not (s.get("shootingPlay") is True and s.get("pointsAttempted") == 3 and part.get("id")):
            continue
        ty = (s.get("type") or {}).get("text") or ""
        if re.search(r"Heave|No Shot", ty):
            continue
        q = plays[i - 1] if i > 0 else None
        t = clock_seconds(s)
        same = q is not None and (q.get("period") or {}).get("number") == (s.get("period") or {}).get("number")
        dt = (clock_seconds(q) - t) if same else 99
        qt = ((q or {}).get("type") or {}).get("text") or ""
        q_tm = ((q or {}).get("team") or {}).get("id")
        s_tm = (s.get("team") or {}).get("id")
        y = (s.get("coordinate") or {}).get("y")
        shots.append({
            "id": part["id"], "tm": s_tm, "m": 1 if s.get("scoringPlay") else 0,
            "set": ty in ("Jump Shot", "Jump Shot Bank"),
            "pu": bool(re.search(r"Pullup|Step Back", ty)),
            "c": (99 if y is None else y) <= 9,
            "tr": ("Defensive Rebound" in qt and q_tm == s_tm and dt <= 7)
                  or ("Turnover" in qt and q_tm != s_tm and dt <= 7),
            "k": "Offensive Rebound" in qt and q_tm == s_tm and dt <= 5})
    by_p, by_t = {}, {}
    for s in shots:
        by_p.setdefault(s["id"], []).append(s)
        by_t.setdefault(s["tm"], []).append(s)
    T = []
    for t in teams:
        o = next(x for x in teams if x["tid"] != t["tid"])
        T.append({**t, "o": o["a"], "f": _agg(by_t.get(t["tid"], [])) if t["tid"] in by_t else dict(ZERO),
                  "al": _agg(by_t.get(o["tid"], [])) if o["tid"] in by_t else dict(ZERO)})
    P = []
    for grp in (summary.get("boxscore") or {}).get("players") or []:
        st = (grp.get("statistics") or [{}])[0]
        keys = st.get("keys") or []
        for a in st.get("athletes") or []:
            if a.get("didNotPlay"):
                continue
            m = dict(zip(keys, a.get("stats") or []))
            mins = _num(m.get("minutes"))
            if mins <= 0:
                continue
            tp = (m.get("threePointFieldGoalsMade-threePointFieldGoalsAttempted") or "0-0").split("-")
            pid = a["athlete"]["id"]
            row = {"id": pid, "n": a["athlete"]["displayName"], "t": grp["team"]["abbreviation"],
                   "st": bool(a.get("starter")), "min": mins, "pts": _num(m.get("points")),
                   "tpm": _num(tp[0]), "tpa": _num(tp[1])}
            row.update(_agg(by_p[pid]) if pid in by_p else ZERO)
            P.append(row)
    return {"gid": summary["header"]["id"], "date": pacific_date(tip), "tip": tip, "T": T, "P": P}


# ---------------------------------------------------------------- stage B
def _sm(rows, f) -> float:
    return sum(f(r) for r in rows)


def _features(h: list, og: list, L: dict, T: dict) -> dict:
    """h = the player's prior game rows, og = the opponent's prior team rows."""
    lsh, lst, lpu = L["s3"] / L["t3"], L["o3"] / L["t3"], L["pu3"] / L["t3"]
    tls, tlt, tlsh = T["as3"] / T["g"], T["at3"] / T["g"], T["as3"] / T["at3"]
    m, t = _sm(h, lambda r: r["min"]), _sm(h, lambda r: r["t3"])
    s, o = _sm(h, lambda r: r["s3"]), _sm(h, lambda r: r["o3"])
    pu, mk = _sm(h, lambda r: r["pu3"]), _sm(h, lambda r: r["tpm"])
    last5 = h[-5:]
    pm = _sm(last5, lambda r: r["min"]) / len(last5)
    r3 = (mk + K_RATE_MIN * L["m3"] / L["min"]) / (m + K_RATE_MIN)
    n = len(og)
    as3, at3 = _sm(og, lambda r: r["al"]["s3"]), _sm(og, lambda r: r["al"]["t3"])
    return {"hg": len(h), "pmin": m, "pt3": t, "pm": pm, "r3": r3, "mu3": pm * r3,
            "wosh": (s + K_SHARE_ATT * lsh) / (t + K_SHARE_ATT),
            "wost": (o + K_SHARE_ATT * lst) / (t + K_SHARE_ATT),
            "push": (pu + K_SHARE_ATT * lpu) / (t + K_SHARE_ATT),
            "wo36": 36 * (s + K_RATE_MIN * L["s3"] / L["min"]) / (m + K_RATE_MIN),
            "o36": 36 * (o + K_RATE_MIN * L["o3"] / L["min"]) / (m + K_RATE_MIN),
            "t36": 36 * (t + K_RATE_MIN * L["t3"] / L["min"]) / (m + K_RATE_MIN),
            "fg3": (mk + K_FG3_ATT * L["m3"] / L["t3"]) / (_sm(h, lambda r: r["tpa"]) + K_FG3_ATT),
            "lsh": lsh, "dg": n,
            "das": (as3 + K_TEAM_GAMES * tls) / (n + K_TEAM_GAMES) / tls - 1,
            "dat": (at3 + K_TEAM_GAMES * tlt) / (n + K_TEAM_GAMES) / tlt - 1,
            "dash": (as3 + K_TEAM_SHARE_ATT * tlsh) / (at3 + K_TEAM_SHARE_ATT) - tlsh}


def _flatten(games: list):
    PR, TR = [], []
    for g in games:
        for p in g["P"]:
            o = next(t["a"] for t in g["T"] if t["a"] != p["t"])
            PR.append({**p, "gid": g["gid"], "date": g["date"], "tip": g["tip"], "o": o})
        for t in g["T"]:
            TR.append({"gid": g["gid"], "date": g["date"], "tip": g["tip"], "t": t["a"],
                       "o": t["o"], "f": t["f"], "al": t["al"]})
    return PR, TR


def _league(PR: list, TR: list):
    L = {k: _sm(PR, lambda r, k=k: r[k]) for k in ("min", "t3", "s3", "o3", "pu3")}
    L["m3"] = _sm(PR, lambda r: r["tpm"])
    T = {"g": len(TR), "as3": _sm(TR, lambda r: r["al"]["s3"]), "at3": _sm(TR, lambda r: r["al"]["t3"])}
    return L, T


def stage_b_upcoming(games: list, scoreboards: list, injuries, now: int, horizon_s: int = 86400) -> list:
    """Rows for every rostered player in a game tipping in (now, now + horizon]. Only game
    rows with tip < now are read; an event that has already tipped gets no row."""
    G = [g for g in games if g["tip"] < now]
    have = {g["gid"] for g in G}
    EV = {}
    for sb in scoreboards:
        for e in sb.get("events") or []:
            if ((e.get("season") or {}).get("type") or 2) != 2:
                continue
            comp = e["competitions"][0]
            odds = (comp.get("odds") or [{}])[0]
            EV.setdefault(e["id"], {"gid": e["id"], "tip": iso_to_epoch(e["date"]),
                                    "c": [{"a": c["team"]["abbreviation"], "ha": c["homeAway"]}
                                          for c in comp["competitors"]],
                                    "ou": odds.get("overUnder"), "spd": odds.get("details")})
    events = [EV[k] for k in sorted(EV)]
    slate = [e for e in events if now < e["tip"] <= now + horizon_s]
    miss = {}
    for e in sorted((e for e in events if e["tip"] < now - STALE_GRACE_S), key=lambda e: e["tip"]):
        for c in e["c"]:
            d = miss.setdefault(c["a"], {"sched": 0, "missing": 0, "last_missing": False})
            d["sched"] += 1
            d["missing"] += 0 if e["gid"] in have else 1
            d["last_missing"] = e["gid"] not in have
    PR, TR = _flatten(G)
    L, T = _league(PR, TR)
    BT, BP = {}, {}
    for r in sorted(TR, key=lambda r: r["tip"]):
        BT.setdefault(r["t"], []).append(r)
    for r in sorted(PR, key=lambda r: r["tip"]):
        BP.setdefault(r["id"], []).append(r)
    inj = {}
    for team in (injuries or {}).get("injuries") or []:
        for it in team.get("injuries") or []:
            inj[name_key(it["athlete"]["displayName"])] = it.get("status")
    out = []
    for e in slate:
        for tm in e["c"]:
            opp = next(c["a"] for c in e["c"] if c["a"] != tm["a"])
            recent = {r["gid"] for r in BT.get(tm["a"], [])[-3:]}
            og = BT.get(opp, [])
            for pid in sorted(BP):
                h = BP[pid]
                last = h[-1]
                if last["t"] != tm["a"] or last["gid"] not in recent:
                    continue
                row = {"slate": pacific_date(e["tip"]), "gid": e["gid"], "tip": e["tip"], "t": tm["a"],
                       "o": opp, "ha": tm["ha"], "id": last["id"], "n": last["n"], "st_last": last["st"],
                       "last": last["date"], "last_tip": last["tip"]}
                row.update(_features(h, og, L, T))
                row.update({"inj": inj.get(name_key(last["n"])) or "Not listed",
                            "inj_ts": (injuries or {}).get("timestamp"), "miss_t": miss.get(tm["a"]),
                            "miss_o": miss.get(opp), "ou": e["ou"], "spd": e["spd"], "now": now})
                assert row["last_tip"] < now < row["tip"], "as-of guard"
                out.append(row)
    return out


def stage_b_history(games: list) -> list:
    """Walk-forward twin of stage_b_upcoming: one row per played player-game from his second
    game on, built only from rows with an earlier Pacific date, plus the outcome."""
    PR, TR = _flatten(games)
    BT, BP = {}, {}
    for r in sorted(TR, key=lambda r: r["date"]):
        BT.setdefault(r["t"], []).append(r)
    for r in sorted(PR, key=lambda r: r["date"]):
        BP.setdefault(r["id"], []).append(r)
    out = []
    for pid in sorted(BP):
        g = BP[pid]
        for i in range(1, len(g)):
            r, h = g[i], g[:i]
            L, T = _league([x for x in PR if x["date"] < r["date"]], [x for x in TR if x["date"] < r["date"]])
            if not (L["t3"] > 0 and T["g"] > 0):
                continue
            og = [x for x in BT.get(r["o"], []) if x["date"] < r["date"]]
            row = {"gid": r["gid"], "date": r["date"], "id": r["id"], "n": r["n"], "t": r["t"],
                   "o": r["o"], "st": r["st"], "last": h[-1]["date"]}
            row.update(_features(h, og, L, T))
            row.update({"y3": r["tpm"], "ymin": r["min"], "ytpa": r["tpa"], "ys3": r["s3"]})
            out.append(row)
    return out


# ---------------------------------------------------------------- stage C
def stage_c(asof_rows: list, coef: dict, quotes=()) -> list:
    """One row per player x rung x side. quotes use the forward-tracker layout
    (market, game_id, player, threshold, side, ask, bid, ticker, logged_at)."""
    Q = {}
    for q in quotes:
        if q.get("market") == "player_threes":
            Q[(q["game_id"], name_key(q["player"]), int(q["threshold"]), q["side"])] = q
    Z, w0, w1, d_das = coef["Z"], coef["w0"], coef["w1"], coef["dd"][1][1]
    out = []
    for r in asof_rows:
        mu = r["pm"] * r["t36"] / 36 * r["fg3"]
        zdat = (r["dat"] - Z["dat"]["m"]) / Z["dat"]["s"]
        zdas = (r["das"] - Z["das"]["m"]) / Z["das"]["s"]
        zwo = (r["wo36"] - Z["wo36"]["m"]) / Z["wo36"]["s"]
        elig = r["hg"] >= MIN_PLAYER_GAMES and r["dg"] >= MIN_OPP_GAMES and r["pm"] >= MIN_PROJ_MIN
        mt, mo = r.get("miss_t") or {}, r.get("miss_o") or {}
        pf = []
        if r["hg"] < MIN_PLAYER_GAMES: pf.append("LOW_SAMPLE_PLAYER")
        if r["dg"] < MIN_OPP_GAMES: pf.append("LOW_SAMPLE_OPP")
        if r["pm"] < MIN_PROJ_MIN: pf.append("LOW_MINUTES")
        if r["inj"] == "Out": pf.append("INJ_OUT")
        elif r["inj"] != "Not listed": pf.append("INJ_LISTED")
        if mt.get("last_missing"): pf.append("STALE_BOX_TEAM")
        if mo.get("last_missing"): pf.append("STALE_BOX_OPP")
        if (mt.get("sched") or 0) > 0 and mt["missing"] / mt["sched"] > 0.25: pf.append("COVERAGE_GAP_TEAM")
        if zdat > TERCILE_Z: pf.append("OPP_3PA_LEAKY")
        elif zdat <= -TERCILE_Z: pf.append("OPP_3PA_STINGY")
        if zwo > TERCILE_Z: pf.append("WO_VOLUME_HIGH")
        for k in RUNGS:
            P = pge(mu, k)
            band = BAND_LO <= P <= BAND_HI
            rated = elig and band
            x = lgt(min(max(P, BAND_LO), BAND_HI))
            pb = sig(w0[0] + w0[1] * x)
            po = sig(w1[0] + w1[1] * x + w1[2] * zdat)
            pw = sig(w1[0] + w1[1] * x + w1[2] * zdat + d_das * zdas)
            for side in ("yes", "no"):
                q = Q.get((r["gid"], name_key(r["n"]), k, side))
                pp = [P, pb, po, pw] if side == "yes" else [1 - P, 1 - pb, 1 - po, 1 - pw]
                has_q = q is not None and q.get("ask") is not None and q.get("bid") is not None
                mid = (q["ask"] + q["bid"]) / 2 if has_q else None
                wd = (q["ask"] - q["bid"]) if has_q else None
                qok = has_q and wd < TIGHT_WIDTH
                fl = list(pf)
                if not band: fl.append("OUT_OF_FIT_BAND")
                if side == "yes": fl.append("PROT_REQUIRED")
                if rated and side == "yes" and pp[2] >= 0.90: fl.append("YES_FLOOR_90")
                if rated and side == "no" and pp[2] >= 0.90: fl.append("NO_CEILING_90")
                if side == "no" and (((q or {}).get("ask") or 0) >= BP59_NO_PRICE or (mid or 0) >= BP59_NO_PRICE):
                    fl.append("BP59_NO_REFUSED")
                elif side == "no" and q is None and rated and pp[2] >= BP59_NO_PRICE:
                    fl.append("BP59_NO_LIKELY_REFUSED")
                if q is None: fl.append("NO_QUOTE")
                elif not qok: fl.append("WIDE_QUOTE")
                status = ("BLOCK_INJ_OUT" if "INJ_OUT" in fl
                          else "WARN" if WARN_FLAGS.intersection(fl) else "INFO")
                out.append({
                    "schema_version": SCHEMA_VERSION, "feature_set": FEATURE_SET, "mode": "shadow",
                    "generated_at_utc": epoch_to_iso(r["now"]), "data_through": coef.get("dmax"),
                    "sport": "NBA", "slate_date": r["slate"], "game_id": r["gid"],
                    "tip_utc": epoch_to_iso(r["tip"]), "team": r["t"], "opponent": r["o"],
                    "home_away": r["ha"], "player_id": r["id"], "player_name": r["n"],
                    "player_key": name_key(r["n"]), "market": "player_threes", "rung": k,
                    "line_equiv": k - 0.5, "side": side,
                    "dabble_side": "more" if side == "yes" else "less",
                    "leg_key": f"NBA|player_threes|{r['id']}|{k}|{side}",
                    "kalshi_series": "KXNBA3PTPROT" if side == "yes" else "KXNBA3PT",
                    "prot_required": side == "yes", "kalshi_ticker": (q or {}).get("ticker"),
                    "source": "espn_pbp_twin", "is_true_tracking": False,
                    "wo3a_freq_exact": None, "wo3a_per36_exact": None, "opp_wo3a_allowed_exact": None,
                    "prior_games": r["hg"], "prior_min": r["pmin"], "prior_3pa": r["pt3"],
                    "player_last_game": r["last"], "proj_min": _r5(r["pm"]), "mu3": _r5(mu),
                    "wo_share": _r5(r["wosh"]), "wo_strict_share": _r5(r["wost"]),
                    "pullup_share": _r5(r["push"]), "wo36": _r5(r["wo36"]),
                    "wo_strict36": _r5(r["o36"]), "tpa36": _r5(r["t36"]), "fg3_shrunk": _r5(r["fg3"]),
                    "opp_prior_games": r["dg"], "opp_wo_allowed": _r5(r["das"]),
                    "opp_3pa_allowed": _r5(r["dat"]), "opp_wo_share_allowed": _r5(r["dash"]),
                    "z_opp_3pa": _r5(zdat), "z_opp_wo": _r5(zdas), "z_wo36": _r5(zwo), "rated": rated,
                    "p_poisson": _r5(pp[0]) if rated else None, "p_base": _r5(pp[1]) if rated else None,
                    "p_opp": _r5(pp[2]) if rated else None, "p_wo": _r5(pp[3]) if rated else None,
                    "ask": (q or {}).get("ask"), "bid": (q or {}).get("bid"), "mid": _r5(mid),
                    "quote_width": _r5(wd), "quote_ok": bool(qok), "quote_ts": (q or {}).get("logged_at"),
                    "p_ref": _r5(min(pp[2], mid)) if (rated and qok) else None,
                    "gap_to_ask": _r5(pp[2] - q["ask"]) if (rated and q is not None and q.get("ask") is not None) else None,
                    "injury_status": r["inj"], "injury_ts": r.get("inj_ts"),
                    "team_games_sched": mt.get("sched"), "team_games_missing": mt.get("missing"),
                    "team_last_game_missing": mt.get("last_missing") is True, "opp_games_missing": mo.get("missing"),
                    "dk_total": r.get("ou"), "dk_spread": r.get("spd"), "flags": fl,
                    "applies_to": ["player_threes"], "promoted": False, "action": "NONE",
                    "p_shift": 0, "stake_delta_usd": 0, "audit_status": status,
                    "outcome": None, "graded_utc": None})
    return out


# ---------------------------------------------------------------- stage D
def stage_d(rows: list, snapshots: list) -> list:
    """Merge NBA Stats closest-defender snapshots (CloseDefDistRange '6+ Feet - Wide Open').
    A snapshot is used only if date_to < slate_date and it was captured before tip."""
    X, XO = {}, {}
    for s in snapshots:
        if s.get("src") == "nba_stats_ptshot":
            X.setdefault(name_key(s["player_name"]), []).append(s)
        elif s.get("src") == "nba_stats_oppptshot":
            XO.setdefault(s["team"], []).append(s)
    out = []
    for r in rows:
        ok = lambda s: s["date_to"] < r["slate_date"] and s["captured_at_utc"] < r["tip_utc"]
        cand = X.get(r["player_key"], [])
        good = [s for s in cand if ok(s)]
        x = max(good, key=lambda s: s["date_to"]) if good else None
        bad = len(cand) - len(good)
        good_o = [s for s in XO.get(r["opponent"], []) if ok(s)]
        xo = max(good_o, key=lambda s: s["date_to"]) if good_o else None
        row = dict(r)
        if x is not None and (x.get("fg3a_total") or 0) > 0:
            row.update({"wo3a_freq_exact": x["fg3a_wide_open"] / x["fg3a_total"],
                        "wo3a_per36_exact": (36 * x["fg3a_wide_open"] / x["min_total"]) if (x.get("min_total") or 0) > 0 else None,
                        "source": "nba_stats_ptshot", "is_true_tracking": True, "exact_date_to": x["date_to"]})
        else:
            row["exact_date_to"] = None
        if xo is not None and (xo.get("gp") or 0) > 0:
            row["opp_wo3a_allowed_exact"] = xo["fg3a_wide_open"] / xo["gp"]
        row["flags"] = r["flags"] + (["EXACT_SNAPSHOT_NOT_ASOF"] if bad > 0 else []) + (["EXACT_MISSING"] if x is None else [])
        out.append(row)
    return out


# ---------------------------------------------------------------- consumers
class ShadowIndex:
    """Read-only lookups for the three consumers. A miss returns None; None is never a pass."""

    def __init__(self, rows: list):
        self.rows = rows
        self.by_game = {(r["game_id"], r["player_key"], r["rung"], r["side"]): r for r in rows}
        self.by_code, self.by_name, dup_c, dup_n = {}, {}, set(), set()
        for r in rows:
            kc = (r["slate_date"], kalshi_player_code(r["player_name"]), r["rung"], r["side"])
            kn = (r["slate_date"], name_key_folded(r["player_name"]), r["rung"], r["side"])
            for idx, key, dup in ((self.by_code, kc, dup_c), (self.by_name, kn, dup_n)):
                if key in idx and idx[key]["player_id"] != r["player_id"]:
                    dup.add(key)
                idx[key] = r
        for k in dup_c: self.by_code.pop(k, None)   # two players share initial + surname
        for k in dup_n: self.by_name.pop(k, None)

    def for_tracker_leg(self, game_id: str, player: str, threshold: int, side: str):
        return self.by_game.get((game_id, name_key(player), int(threshold), side))

    def for_kalshi_ticker(self, ticker: str, side: str):
        """KXNBA3PT[PROT]-26DEC21PHXMIN-MINLBALL1-2 -> row; date, code and rung come from the ticker."""
        m = re.match(r"^KXNBA3PT(PROT)?-(\d{2})([A-Z]{3})(\d{2})[A-Z]+-([A-Z]{3})([A-Z]+)\d*-(\d+)$", ticker)
        if not m:
            return None
        mon = {"OCT": "10", "NOV": "11", "DEC": "12", "JAN": "01", "FEB": "02", "MAR": "03",
               "APR": "04", "MAY": "05", "JUN": "06"}.get(m.group(3))
        if mon is None or (side == "yes" and not m.group(1)):
            return None                      # a YES leg on the plain series is not placeable
        return self.by_code.get((f"20{m.group(2)}-{mon}-{m.group(4)}", m.group(6), int(m.group(7)), side))

    def for_dabble_leg(self, slate_date: str, player: str, line: float, side: str):
        """Dabble 'more 1.5' is the YES row at rung 2; 'less 1.5' is the NO row at rung 2."""
        s = {"more": "yes", "over": "yes", "less": "no", "under": "no"}.get(side.lower())
        return None if s is None else self.by_name.get((slate_date, name_key_folded(player), int(line + 0.5), s))

    def swap_candidates(self, capped_leg_key: str) -> list:
        """Exposure-cap rule: when a rung is capped, offer OTHER players on the same side at the
        same or a safer reference probability. Never another rung of the capped player."""
        cap = next((r for r in self.rows if r["leg_key"] == capped_leg_key), None)
        if cap is None or cap["p_opp"] is None:
            return []
        c = [r for r in self.rows if r["side"] == cap["side"] and r["player_id"] != cap["player_id"]
             and r["rated"] and r["audit_status"] != "BLOCK_INJ_OUT" and r["p_opp"] >= cap["p_opp"]]
        return sorted(c, key=lambda r: -r["p_opp"])


def audit_line(row) -> dict:
    """What the pre-bet audit prints beside a threes leg. Never changes a probability or a stake."""
    if row is None:
        return {"status": "NO_ROW", "reasons": ["player or rung not in shadow file"], "p_shift": 0, "stake_delta_usd": 0}
    reasons = [f for f in row["flags"] if f in WARN_FLAGS or f in ("INJ_OUT", "BP59_NO_REFUSED", "EXACT_SNAPSHOT_NOT_ASOF")]
    return {"status": row["audit_status"], "reasons": reasons, "p_base": row["p_base"], "p_opp": row["p_opp"],
            "p_ref": row["p_ref"], "ask": row["ask"], "gap_to_ask": row["gap_to_ask"], "wo36": row["wo36"],
            "wo3a_per36_exact": row["wo3a_per36_exact"], "z_opp_3pa": row["z_opp_3pa"],
            "prot_required": row["prot_required"], "p_shift": 0, "stake_delta_usd": 0}


# ---------------------------------------------------------------- CLI
def _read_jsonl(path: str) -> list:
    with open(path, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--summaries", default="data/raw/nba_v2/summary/*.json")
    ap.add_argument("--scoreboards", default="data/raw/nba_v2/scoreboard/2026-1*.json")
    ap.add_argument("--injuries", default=None)
    ap.add_argument("--coef", required=True, help="coef231.json (walk-forward final fit)")
    ap.add_argument("--quotes", default=None, help="forward-tracker style JSONL, optional")
    ap.add_argument("--out", required=True)
    ap.add_argument("--now", type=int, default=None, help="epoch seconds; default = wall clock")
    a = ap.parse_args(argv)
    now = a.now or int(time.time())
    games = []
    for p in sorted(glob.glob(a.summaries)):
        with open(p, encoding="utf-8") as fh:
            g = stage_a(json.load(fh))
        if g:
            games.append(g)
    sbs = []
    for p in sorted(glob.glob(a.scoreboards)):
        with open(p, encoding="utf-8") as fh:
            sbs.append(json.load(fh))
    inj = None
    if a.injuries:
        with open(a.injuries, encoding="utf-8") as fh:
            inj = json.load(fh)
    with open(a.coef, encoding="utf-8") as fh:
        coef = json.load(fh)
    rows = stage_c(stage_b_upcoming(games, sbs, inj, now), coef, _read_jsonl(a.quotes) if a.quotes else ())
    assert all(r["p_shift"] == 0 and r["stake_delta_usd"] == 0 and not r["promoted"] for r in rows)
    with open(a.out, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, separators=(",", ":")) + "\n")
    print(f"wrote {len(rows)} rows for {len({r['game_id'] for r in rows})} games to {a.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
