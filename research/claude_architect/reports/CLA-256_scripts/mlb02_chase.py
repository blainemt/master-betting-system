#!/usr/bin/env python3
"""CLA-256 prototype: pitch-type chase vs opponent O-swing % (catalog row MLB-02).

SHADOW ONLY. Nothing in this module gates, sizes, places or vetoes a leg.

EXECUTION STATUS (2026-12-27): this file was NOT executed in the authoring
session (the runner refused every python3 form). The executed reference is
the set of jq stage files beside it (stage_a_classify.jq ... stage_e_postmortem.jq).
tests/ holds fixtures and jq-produced goldens; test_mlb02_chase.py asserts that
this port reproduces them. Run the tests before trusting this port.

Pipeline (each function mirrors one jq stage):
  A  classify_pitch      Statcast pitch row -> event row (family, two-strike, chase opportunity, chase)
  T  build_targets       backtest-only: starter + first nine batters from events
  B  build_state         as-of counts: league cells, pitcher cells and mix, batter cells by pitcher hand
  C1 batter_rows         one row per starter x lineup batter (expected chase components)
  C2 shadow_row          one shadow row per starter (schema cla256.mlb02.v1)
  D  tag_legs_asof       as-of thirds of a match score for priced legs (log only)
  E  postmortem          realised vs expected chase per start (schema cla256.mlb02.pm.v1)

As-of rule: build_state keeps only events with date < asof; batter_rows refuses a
target whose slate date is earlier than the state as-of date (status REFUSED_ASOF).
"""
import argparse
import json
import math
import sys

SCHEMA = "cla256.mlb02.v1"
SCHEMA_STATE = "cla256.mlb02.state.v1"
SCHEMA_PM = "cla256.mlb02.pm.v1"
SRC = "pitch_level_v1"

FAMILY = {"FF": "fb", "SI": "fb", "FC": "fb",
          "SL": "br", "ST": "br", "CU": "br", "SV": "br", "KC": "br", "CS": "br",
          "CH": "os", "FS": "os", "FO": "os", "SC": "os", "KN": "os"}
SWING = {"swinging_strike", "swinging_strike_blocked", "foul", "foul_tip", "hit_into_play"}
WHIFF = {"swinging_strike", "swinging_strike_blocked"}
BUNT = {"foul_bunt", "missed_bunt", "bunt_foul_tip"}
CELLS = ["fb2", "fbx", "br2", "brx", "os2", "osx"]

M_PIT = 150      # pseudo out-of-zone pitches, pitcher cell
M_BAT = 100      # pseudo out-of-zone pitches, batter cell (by pitcher hand)
M_LG = 25        # league cell shrink to the flat rate (only matters in thin states)
M_MIX = 100      # pseudo out-of-zone pitches for the pitcher mix by batter side
Q_DEFAULT = {1: 0.288, 2: 0.129}   # flat chase / out-of-zone whiff when the state is empty
SEASON_W = {0: 1.0, 1: 0.5, 2: 0.25}
MIN_OZ_PIT = 150
MIN_OZ_BAT = 60
MIN_KNOWN = 6
SLOT_PA = [4.65, 4.55, 4.45, 4.35, 4.25, 4.13, 4.01, 3.90, 3.77]
TAG_MIN_PRIOR = 150
PM_Z = 1.645
R_IZ = 0.867     # CLA-166 twin: share of in-zone takes called strikes (one-day estimate)


# ---------- numeric helpers (same order of operations as the jq) ----------
def rnd(x, k):
    """jq round(): half away from zero."""
    return math.copysign(math.floor(abs(x) * k + 0.5), x) / k


def lgt(p):
    return math.log(p) - math.log(1 - p)


def ilg(x):
    return 1 / (1 + math.exp(0 - x))


def clip(p):
    return 0.005 if p < 0.005 else (0.995 if p > 0.995 else p)


def shr(x, n, q, m):
    return clip((x + m * q) / (n + m))


def dlt(x, n, q, m):
    return lgt(shr(x, n, q, m)) - lgt(q)


def cell(e):
    return e["f"] + ("2" if e["k2"] == 1 else "x")


# ---------- stage A ----------
def _g(row, slim, raw):
    v = row.get(slim)
    if v is None:
        v = row.get(raw)
    return "" if v is None else v


def classify_pitch(row):
    """Accepts the slim extract keys (pt, d, z, s, tb, ...) or raw Statcast column names."""
    d = _g(row, "d", "description")
    z_raw = _g(row, "z", "zone")
    z = None if z_raw == "" else int(float(z_raw))
    f = FAMILY.get(_g(row, "pt", "pitch_type"), "xx")
    sw = d in SWING
    wh = d in WHIFF
    bunt = d in BUNT
    oz = z is not None and 11 <= z <= 14
    ok = z is not None and f != "xx" and not bunt and d != "pitchout"
    top = _g(row, "tb", "inning_topbot") == "Top"
    home, away = _g(row, "home", "home_team"), _g(row, "away", "away_team")
    return {
        "gp": int(_g(row, "gp", "game_pk")), "dt": _g(row, "dt", "game_date")[:10],
        "ab": int(_g(row, "ab", "at_bat_number")), "pn": int(_g(row, "pn", "pitch_number")),
        "pit": int(_g(row, "pit", "pitcher")), "bat": int(_g(row, "bat", "batter")),
        "pth": _g(row, "pth", "p_throws"), "st": _g(row, "st", "stand"),
        "bt": away if top else home, "ft": home if top else away,
        "inn": int(_g(row, "inn", "inning")), "pt": _g(row, "pt", "pitch_type"), "f": f,
        "k2": 1 if str(_g(row, "s", "strikes")) == "2" else 0,
        "trk": 1 if z is not None else 0, "ok": 1 if ok else 0, "oz": 1 if oz else 0,
        "opp": 1 if (ok and oz) else 0, "sw": 1 if sw else 0,
        "ch": 1 if (ok and oz and sw) else 0, "owh": 1 if (ok and oz and wh) else 0,
        "ev": _g(row, "ev", "events"),
    }


# ---------- stage T (backtests only; production takes projected lineups) ----------
def build_targets(events):
    out = []
    by_gp = {}
    for e in events:
        by_gp.setdefault(e["gp"], []).append(e)
    for gp in sorted(by_gp):
        g = sorted(by_gp[gp], key=lambda e: (e["ab"], e["pn"]))
        for ft in sorted({e["ft"] for e in g}):
            r = [e for e in g if e["ft"] == ft]
            f0 = r[0]
            lu = []
            for e in r:
                if all(b["bat"] != e["bat"] for b in lu):
                    lu.append({"bat": e["bat"], "st": e["st"]})
            lu = [dict(b, slot=i + 1, w=SLOT_PA[i]) for i, b in enumerate(lu[:9])]
            own = [e for e in r if e["pit"] == f0["pit"]]
            out.append({"gp": f0["gp"], "dt": f0["dt"], "pit": f0["pit"], "pth": f0["pth"],
                        "team": ft, "opp": f0["bt"], "lineup_src": "actual_first9",
                        "n_pitch": len(own), "max_inn": max(e["inn"] for e in own),
                        "game_max_inn": max(e["inn"] for e in g), "lineup": lu})
    return out


# ---------- stage B ----------
def _add3(d, key, w, e):
    v = d.get(key) or [0, 0, 0]
    d[key] = [v[0] + w, v[1] + w * e["ch"], v[2] + w * e["owh"]]


def build_state(events, asof):
    cur = int(asof[:4])
    ev = [e for e in events if e["dt"] < asof and e["opp"] == 1]
    S = {"lg": {}, "lgmix": {}, "p": {}, "b": {}}
    for e in ev:
        c = cell(e)
        w = SEASON_W.get(cur - int(e["dt"][:4]), 0)
        p, b = str(e["pit"]), str(e["bat"])
        _add3(S["lg"], c, w, e)
        m = S["lgmix"].setdefault(e["st"], {})
        m[c] = m.get(c, 0) + w
        P = S["p"].setdefault(p, {})
        P["pth"] = e["pth"]
        _add3(P.setdefault("c", {}), c, w, e)
        pm = P.setdefault("mix", {}).setdefault(e["st"], {})
        pm[c] = pm.get(c, 0) + w
        _add3(S["b"].setdefault(b, {}).setdefault(e["pth"], {}), c, w, e)
    S.update({"schema": SCHEMA_STATE, "asof": asof, "n_opp": len(ev),
              "n_dates": len({e["dt"] for e in ev})})
    return S


# ---------- stage C1 ----------
def flat(S, i):
    n = sum(v[0] for v in S["lg"].values())
    x = sum(v[i] for v in S["lg"].values())
    return clip(x / n) if n > 0 else Q_DEFAULT[i]


def q(S, c, i):
    v = S["lg"].get(c) or [0, 0, 0]
    return shr(v[i], v[0], flat(S, i), M_LG)


def mixof(M, G, m):
    gn = sum(G.values())
    mn = sum(M.values())
    return {c: ((M.get(c, 0) + m * ((G.get(c, 0) / gn) if gn > 0 else (1 / 6))) / (mn + m))
            for c in CELLS}


def batter_rows(S, T):
    if T["dt"] < S["asof"]:
        return [{"gp": T["gp"], "pit": T["pit"], "dt": T["dt"], "asof": S["asof"], "refused": 1}]
    p, h = str(T["pit"]), T["pth"]
    pc = (S["p"].get(p) or {}).get("c") or {}
    P = {}
    for c in CELLS:
        v = pc.get(c) or [0, 0, 0]
        qc, qw = q(S, c, 1), q(S, c, 2)
        P[c] = {"q": qc, "qw": qw, "oz": v[0], "osw": v[1], "owh": v[2],
                "d": dlt(v[1], v[0], qc, M_PIT), "dw": dlt(v[2], v[0], qw, M_PIT)}
    rows = []
    for b in T["lineup"]:
        G = S["lgmix"].get(b["st"]) or {}
        U = mixof(((S["p"].get(p) or {}).get("mix") or {}).get(b["st"]) or {}, G, M_MIX)
        UG = mixof({}, G, 1)
        bc = (S["b"].get(str(b["bat"])) or {}).get(h) or {}
        B = {}
        for c in CELLS:
            v = bc.get(c) or [0, 0, 0]
            B[c] = {"oz": v[0], "d": dlt(v[1], v[0], P[c]["q"], M_BAT),
                    "dw": dlt(v[2], v[0], P[c]["qw"], M_BAT)}
        rows.append({
            "gp": T["gp"], "pit": T["pit"], "dt": T["dt"], "asof": S["asof"], "pth": h,
            "team": T.get("team"), "opp": T.get("opp"), "lineup_src": T.get("lineup_src"),
            "ozp": sum(P[c]["oz"] for c in CELLS), "oswp": sum(P[c]["osw"] for c in CELLS),
            "q_flat": flat(S, 1), "bat": b["bat"], "slot": b["slot"], "st": b["st"], "w": b["w"],
            "oz_b": sum(B[c]["oz"] for c in CELLS),
            "base": sum(U[c] * P[c]["q"] for c in CELLS),
            "lgbase": sum(UG[c] * P[c]["q"] for c in CELLS),
            "full": sum(U[c] * ilg(lgt(P[c]["q"]) + P[c]["d"] + B[c]["d"]) for c in CELLS),
            "ponly": sum(U[c] * ilg(lgt(P[c]["q"]) + P[c]["d"]) for c in CELLS),
            "bonly": sum(U[c] * ilg(lgt(P[c]["q"]) + B[c]["d"]) for c in CELLS),
            "wbase": sum(U[c] * P[c]["qw"] for c in CELLS),
            "wfull": sum(U[c] * ilg(lgt(P[c]["qw"]) + P[c]["dw"] + B[c]["dw"]) for c in CELLS),
            "k2": U["fb2"] + U["br2"] + U["os2"], "fb": U["fb2"] + U["fbx"],
            "br": U["br2"] + U["brx"], "os": U["os2"] + U["osx"],
        })
    return rows


# ---------- stage C2 ----------
def shadow_row(rows):
    f = rows[0]
    if f.get("refused") == 1:
        return {"schema": SCHEMA, "src": SRC, "status": "REFUSED_ASOF", "asof": f["asof"],
                "slate_date": f["dt"], "game_pk": f["gp"], "pitcher_id": f["pit"],
                "tag": None, "tilt_logit_k": 0, "tilt_logit_bb": None, "action": "none"}
    W = sum(r["w"] for r in rows)

    def wm(k):
        return sum(r["w"] * r[k] for r in rows) / W

    known = sum(1 for r in rows if r["oz_b"] >= MIN_OZ_BAT)
    ozlu = sum(r["oz_b"] for r in rows)
    base, full, wbase, wfull = wm("base"), wm("full"), wm("wbase"), wm("wfull")
    if f["ozp"] == 0 and ozlu == 0:
        status = "NO_PRIOR"
    elif f["ozp"] < MIN_OZ_PIT:
        status = "THIN_PITCHER"
    elif known < MIN_KNOWN:
        status = "THIN_LINEUP"
    else:
        status = "OK"
    return {
        "schema": SCHEMA, "src": SRC, "asof": f["asof"], "slate_date": f["dt"],
        "game_pk": f["gp"], "pitcher_id": f["pit"], "p_throws": f["pth"], "team": f["team"],
        "opp_team": f["opp"], "lineup_src": f["lineup_src"], "n_lineup": len(rows),
        "n_lu_known": known, "oz_p": f["ozp"], "oz_lu": ozlu, "q_flat": rnd(f["q_flat"], 1e5),
        "chase_p_raw": rnd(f["oswp"] / f["ozp"], 1e5) if f["ozp"] > 0 else None,
        "chase_base": rnd(base, 1e5), "chase_x": rnd(full, 1e5),
        "chase_x_rel": rnd(full - base, 1e5), "pit_part": rnd(wm("ponly") - base, 1e5),
        "lu_part": rnd(wm("bonly") - base, 1e5), "mix_part": rnd(base - wm("lgbase"), 1e5),
        "whiff_base": rnd(wbase, 1e5), "oz_whiff_x": rnd(wfull, 1e5),
        "oz_whiff_x_rel": rnd(wfull - wbase, 1e5), "k2_share": rnd(wm("k2"), 1e5),
        "fam_mix": {"fb": rnd(wm("fb"), 1e5), "br": rnd(wm("br"), 1e5), "os": rnd(wm("os"), 1e5)},
        "batters": [{"bat": r["bat"], "slot": r["slot"], "st": r["st"], "w": r["w"],
                     "oz_b": r["oz_b"], "q_hat": rnd(r["full"], 1e5),
                     "d_b": rnd(r["bonly"] - r["base"], 1e5)} for r in rows],
        "status": status, "tag": None, "tilt_logit_k": 0, "tilt_logit_bb": None, "action": "none",
    }


def shadow_feed(S, targets):
    return [shadow_row(batter_rows(S, T)) for T in targets]


# ---------- stage D ----------
def tag_legs_asof(legs, key="ch_sum", min_prior=TAG_MIN_PRIOR):
    """As-of thirds: cut points come from starts on earlier dates only (one value per start)."""
    out, prior = [], []
    for date in sorted({l["date"] for l in legs}):
        day = [l for l in legs if l["date"] == date]
        s = sorted(prior)
        n = len(s)
        cut = [s[n // 3], s[(2 * n) // 3]] if n >= min_prior else None
        for l in day:
            v = l[key]
            tag = "warmup" if cut is None else ("lo" if v <= cut[0] else ("hi" if v > cut[1] else "mid"))
            out.append(dict(l, n_prior=n, cut=cut, tag=tag))
        seen = {}
        for l in day:
            seen.setdefault((l["game_pk"], l["pitcher"]), l[key])
        prior.extend(seen.values())
    return out


# ---------- stage E ----------
def pm_tag(z):
    return "CHASE_SHORTFALL" if z <= -PM_Z else ("CHASE_SURPLUS" if z >= PM_Z else "CHASE_IN_RANGE")


def postmortem(events, targets):
    opp = [e for e in events if e["opp"] == 1]
    LG = {}
    for e in opp:
        v = LG.setdefault(cell(e), [0, 0])
        v[0] += 1
        v[1] += e["ch"]
    out = []
    for t in targets:
        own = [e for e in opp if e["pit"] == t["pit"] and e["gp"] == t["gp"]]
        oc = {}
        for e in own:
            v = oc.setdefault(cell(e), [0, 0])
            v[0] += 1
            v[1] += e["ch"]
        exp = var = 0.0
        for c, (n, x) in oc.items():
            qq = (LG[c][1] - x) / (LG[c][0] - n)      # league cell rate without his own pitches
            exp += n * qq
            var += n * qq * (1 - qq)
        oz, osw = len(own), sum(e["ch"] for e in own)
        z = (osw - exp) / math.sqrt(var)
        pa = [e for e in events if e["pit"] == t["pit"] and e["gp"] == t["gp"]
              and e["ev"] not in ("", "truncated_pa")]
        out.append({"schema": SCHEMA_PM, "slate_date": t["dt"], "game_pk": t["gp"],
                    "pitcher_id": t["pit"], "opp_team": t["opp"], "oz": oz, "osw": osw,
                    "chase_act": rnd(osw / oz, 1e4), "chase_exp": rnd(exp / oz, 1e4),
                    "z_chase": rnd(z, 1e4), "bf": len(pa),
                    "k": sum(1 for e in pa if e["ev"] in ("strikeout", "strikeout_double_play")),
                    "bb": sum(1 for e in pa if e["ev"] == "walk"), "pm_tag": pm_tag(z)})
    return out


# ---------- CLA-166 twin (fallback source "twin_v1" when only pitcher-game counts exist) ----------
def osw_hat(swing, iz_pitch, iz_called, r=R_IZ):
    """Out-of-zone swings implied by aggregate counts; see the CLA-166 report section 2.1."""
    return swing - (iz_pitch - iz_called / r)


def dev(x, n, q0, m):
    return lgt(shr(x, n, q0, m)) - lgt(q0)


# ---------- CLI ----------
def _read_jsonl(path):
    with open(path) as fh:
        return [json.loads(line) for line in fh if line.strip()]


def main(argv=None):
    ap = argparse.ArgumentParser(description="CLA-256 MLB-02 shadow feed (log only)")
    ap.add_argument("--events", required=True, help="stage A events JSONL (or raw rows with --classify)")
    ap.add_argument("--targets", required=True, help="targets JSONL: gp, dt, pit, pth, team, opp, lineup[]")
    ap.add_argument("--asof", required=True, help="YYYY-MM-DD; only events before this date are used")
    ap.add_argument("--classify", action="store_true")
    ap.add_argument("--out", default="-")
    a = ap.parse_args(argv)
    ev = _read_jsonl(a.events)
    if a.classify:
        ev = [classify_pitch(r) for r in ev]
    rows = shadow_feed(build_state(ev, a.asof), _read_jsonl(a.targets))
    fh = sys.stdout if a.out == "-" else open(a.out, "w")
    for r in rows:
        fh.write(json.dumps(r) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
