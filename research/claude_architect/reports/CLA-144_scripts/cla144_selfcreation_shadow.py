#!/usr/bin/env python3
"""CLA-144 prototype: self-creation shadow rows for one slate date.

SHADOW ONLY. Writes JSONL rows; never a probability used by a gate, never a stake,
never an order. Reads pg144.jsonl (player-game counts built by cla144_build.py).
No database, no network, no production import.

Usage
  python3 cla144_selfcreation_shadow.py --selftest
  python3 cla144_selfcreation_shadow.py --date 2026-12-27 --out shadow_2026-12-27.jsonl

Feature definitions (strictly earlier: only games with slate date < --date)
  uas      unassisted share of made field goals, putbacks and tips excluded,
           shrunk with 20 pseudo-makes toward the player's previous-season value
           (if he had 60+ makes) or the league value to date
  sca_sh   estimated self-created share of field-goal attempts (putbacks excluded):
           unassisted makes + sum over misses of u(class, value), over attempts;
           40 pseudo-attempts
  sc_efg   (unassisted 2PM + 1.5 * unassisted 3PM) / estimated self-created attempts;
           60 pseudo-attempts
  scp_sh   points from unassisted field goals / points; 100 pseudo-points
  od_sh    attempts of off-the-dribble shot types (pull-up, step-back, driving,
           turnaround, fadeaway, hook, floater) / attempts; 40 pseudo-attempts
Bands use fixed cut points (cuts144.json; terciles of rotation players before 2026-12-01).
"""
import argparse
import json
import os
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__)) + "/"
SCHEMA = "cla144.self_creation.v1"
KEYS = ("fga", "fgm", "a3", "m3", "fta", "ftm", "um2", "um3", "am2", "am3", "pba", "pbm", "npa", "sca", "oda", "odm",
        "odp", "odu", "pu3a", "pu3m", "dra", "drm", "set3a", "pts", "min")
STAR_MU = 20.0          # points mean (last 20) at or above which the NO-ceiling shadow flag applies


def season_of(sd):
    return "2526" if sd < "2026-08-01" else "2627"


def load_pg(path):
    rows = []
    with open(path) as f:
        for line in f:
            r = json.loads(line)
            if r.get("min") and r["min"] > 0:
                rows.append(r)
    return rows


def state_before(rows, date):
    cur = defaultdict(lambda: {k: 0.0 for k in KEYS + ("gp",)})
    lg = {k: 0.0 for k in KEYS}
    hist = defaultdict(list)
    meta = {}
    for r in sorted(rows, key=lambda r: (r["sd"], r["g"])):
        if r["sd"] >= date:
            continue
        c = cur[(r["se"], r["id"])]
        for k in KEYS:
            c[k] += r[k]
            lg[k] += r[k]
        c["gp"] += 1
        hist[(r["se"], r["id"])].append(r["pts"])
        meta[r["id"]] = {"nm": r.get("nm"), "ta": r.get("ta"), "last_sd": r["sd"]}
    return cur, lg, hist, meta


def league(lg):
    npm = lg["um2"] + lg["um3"] + lg["am2"] + lg["am3"]
    return {"uas": (lg["um2"] + lg["um3"]) / npm if npm > 0 else 0.32,
            "sca_sh": lg["sca"] / lg["npa"] if lg["npa"] > 0 else 0.32,
            "sc_efg": (lg["um2"] + 1.5 * lg["um3"]) / lg["sca"] if lg["sca"] > 0 else 0.50,
            "scp_sh": (2 * lg["um2"] + 3 * lg["um3"]) / lg["pts"] if lg["pts"] > 0 else 0.24,
            "od_sh": lg["oda"] / lg["fga"] if lg["fga"] > 0 else 0.49}


def rate(num, den, k, r0):
    return (num + k * r0) / (den + k)


def player_features(cur, lg, se, pid):
    c = cur.get((se, pid))
    if c is None:
        return None
    pv = cur.get(("2526" if se == "2627" else "0000", pid))
    L = league(lg)
    npm = lambda d: d["um2"] + d["um3"] + d["am2"] + d["am3"]

    def prior(name, num_f, den_f, min_den):
        if pv is not None and den_f(pv) >= min_den:
            return num_f(pv) / den_f(pv)
        return L[name]

    return {"n": int(c["gp"]),
            "uas": rate(c["um2"] + c["um3"], npm(c), 20, prior("uas", lambda d: d["um2"] + d["um3"], npm, 60)),
            "sca_sh": rate(c["sca"], c["npa"], 40, prior("sca_sh", lambda d: d["sca"], lambda d: d["npa"], 150)),
            "sc_efg": rate(c["um2"] + 1.5 * c["um3"], c["sca"], 60, prior("sc_efg", lambda d: d["um2"] + 1.5 * d["um3"], lambda d: d["sca"], 80)),
            "scp_sh": rate(2 * c["um2"] + 3 * c["um3"], c["pts"], 100, prior("scp_sh", lambda d: 2 * d["um2"] + 3 * d["um3"], lambda d: d["pts"], 300)),
            "od_sh": rate(c["oda"], c["fga"], 40, prior("od_sh", lambda d: d["oda"], lambda d: d["fga"], 150)),
            "v_fgm": npm(c), "v_npa": c["npa"], "v_sca": round(c["sca"], 2)}


def band(v, q):
    return "low" if v <= q[0] else ("mid" if v <= q[1] else "high")


def shadow_rows(rows, date, cuts):
    se = season_of(date)
    cur, lg, hist, meta = state_before(rows, date)
    out = []
    for (s, pid), c in cur.items():
        if s != se:
            continue
        f = player_features(cur, lg, se, pid)
        wp = hist[(se, pid)][-20:]
        mu = sum(wp) / len(wp) if wp else None
        b = band(f["sca_sh"], cuts["sca_sh"])
        usable = f["n"] >= 8
        out.append({"schema": SCHEMA, "slate_date": date, "athlete_id": pid, "player": meta[pid]["nm"], "team": meta[pid]["ta"],
                    "games_used": f["n"], "last_game_slate": meta[pid]["last_sd"], "pts_mean20": round(mu, 2) if mu is not None else None,
                    "uas": round(f["uas"], 4), "sca_sh": round(f["sca_sh"], 4), "sc_efg": round(f["sc_efg"], 4), "scp_sh": round(f["scp_sh"], 4),
                    "od_sh": round(f["od_sh"], 4), "v_fgm": f["v_fgm"], "v_npa": f["v_npa"], "v_sca": f["v_sca"],
                    "sca_band": b if usable else None, "sc_efg_band": band(f["sc_efg"], cuts["sc_efg"]) if usable else None,
                    # shadow flags: logged only, never enforced
                    "shadow_star_creator_no_ceiling": bool(usable and b == "high" and mu is not None and mu >= STAR_MU),
                    "shadow_low_creation_floor": bool(usable and b == "low"),
                    "no_ceiling_switch_rank_key": round(f["sca_sh"], 4) if usable else None,
                    "action": "none", "source": "espn_pbp_twin", "feature_asof": "games with slate date < slate_date"})
    return out


def selftest():
    rows = load_pg(HERE + "pg144.jsonl")
    cuts = json.load(open(HERE + "cuts144.json"))
    ref = defaultdict(dict)
    with open(HERE + "feat144.jsonl") as f:
        for line in f:
            r = json.loads(line)
            if r["sd"] in ("2026-12-21", "2026-12-25", "2026-03-10"):
                ref[r["sd"]][r["id"]] = r["f"]
    ok = True
    for d, players in sorted(ref.items()):
        sh = {r["athlete_id"]: r for r in shadow_rows(rows, d, cuts)}
        mx = 0.0
        n = 0
        for pid, f in players.items():
            if f["n"] == 0:
                continue
            s = sh.get(pid)
            if s is None:
                ok = False
                print("missing", d, pid)
                continue
            for k in ("uas", "sca_sh", "sc_efg", "scp_sh", "od_sh"):
                mx = max(mx, abs(s[k] - f[k]))
            n += 1
            if s["games_used"] != f["n"]:
                ok = False
        print("selftest", d, "players compared", n, "max abs difference vs build", "%.6f" % mx)
        if mx > 1e-4 or n == 0:
            ok = False
    print("SELFTEST", "PASS" if ok else "FAIL")
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--date")
    ap.add_argument("--out")
    a = ap.parse_args()
    if a.selftest:
        sys.exit(selftest())
    if not a.date or not a.out:
        ap.error("--date and --out are required")
    out_path = os.path.abspath(a.out)
    if not out_path.startswith(os.path.abspath(HERE)):
        ap.error("--out must be inside the CLA-144_scripts folder")
    rows = load_pg(HERE + "pg144.jsonl")
    cuts = json.load(open(HERE + "cuts144.json"))
    sh = shadow_rows(rows, a.date, cuts)
    with open(out_path, "w") as f:
        for r in sh:
            f.write(json.dumps(r) + "\n")
    print("wrote", len(sh), "shadow rows to", out_path)


if __name__ == "__main__":
    main()
