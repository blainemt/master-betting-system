#!/usr/bin/env python3
"""CLA-117 garbage-time twin: prototype.

STATUS: NOT EXECUTED. Python was refused in the session that wrote this file, so
nothing below has been run. The jq programs in README.md are the reference
implementation; this file is a line-for-line port of them. Run --selftest first.

Reads ESPN NBA game summaries (data/raw/nba_v2/summary/*.json). Writes two JSONL
tables. Standard library only. No database, no network, no secrets.

  python3 cla117_garbage_twin.py --summary-glob 'data/raw/nba_v2/summary/*.json' \
      --out-dir /tmp/cla117 --selftest research/claude_architect/reports/CLA-117_scripts/stints.jsonl
"""
import argparse
import glob
import json
import os
import sys
from collections import defaultdict

RULE_VERSION = "gt-recall-v1"   # rule recalled from memory, not verified against the vendor
NOT_ON_FLOOR = ("Technical", "Ejection", "Timeout", "Challenge", "Review", "Delay",
                "End Period", "End Game", "Flopping")
LEAGUE_PULL = 0.46              # garbage seconds / score-eligible seconds, 2026-27 to Dec 25
PULL_PSEUDO_SEC = 1500.0


def clock_seconds(display):
    if ":" in display:
        m, s = display.split(":")
        return int(m) * 60 + float(s)
    return float(display)


def elapsed(period, clock):
    if period <= 4:
        return (period - 1) * 720 + 720 - clock
    return 2880 + (period - 5) * 300 + 300 - clock


def period_end(period):
    return period * 720 if period <= 4 else 2880 + (period - 4) * 300


def score_eligible(rem, margin):
    return ((rem > 540 and margin >= 25) or (360 < rem <= 540 and margin >= 20)
            or (rem <= 360 and margin >= 10))


def load_game(path):
    with open(path) as fh:
        d = json.load(fh)
    comp = d["header"]["competitions"][0]
    teams = [{"tid": c["team"]["id"], "a": c["team"]["abbreviation"], "ha": c["homeAway"],
              "s": int(c.get("score") or 0)} for c in comp["competitors"]]
    box = []
    for grp in d.get("boxscore", {}).get("players", []):
        st = grp["statistics"][0]
        im = st["names"].index("MIN")
        for a in st.get("athletes", []):
            stats = a.get("stats") or []
            try:
                mins = float(stats[im]) if len(stats) > im else 0.0
            except ValueError:
                mins = 0.0
            box.append({"t": grp["team"]["id"], "id": a["athlete"]["id"],
                        "n": a["athlete"].get("displayName"), "s": bool(a.get("starter")), "min": mins})
    ev = []
    for p in d.get("plays", []):
        typ = p["type"]["text"]
        kind = 1 if typ == "Substitution" else (2 if any(k in typ for k in NOT_ON_FLOOR) else 0)
        parts = p.get("participants") or []
        ids = [x.get("athlete", {}).get("id") for x in parts[:2]] + [None, None]
        per = p["period"]["number"]
        ev.append((elapsed(per, clock_seconds(p["clock"]["displayValue"])), per,
                   p.get("homeScore"), p.get("awayScore"), kind, ids[0], ids[1]))
    return {"id": d["header"]["id"], "date": comp["date"], "teams": teams, "box": box, "ev": ev}


def twin_game(g):
    """Return one row per player with box minutes or reconstructed seconds."""
    home = next(t for t in g["teams"] if t["ha"] == "home")
    away = next(t for t in g["teams"] if t["ha"] == "away")
    team_of = {b["id"]: b["t"] for b in g["box"]}
    starters = {b["id"] for b in g["box"] if b["s"]}

    # First appearance of each player in each period: "in" (entering) or "on".
    first = defaultdict(dict)
    for (_, per, _, _, kind, p0, p1) in g["ev"]:
        if kind == 1:
            if p0 is not None and p0 not in first[per]:
                first[per][p0] = "in"
            if p1 is not None and p1 not in first[per]:
                first[per][p1] = "on"
        elif kind == 0:
            for p in (p0, p1):
                if p is not None and p not in first[per]:
                    first[per][p] = "on"

    st = {"p": 1, "t": 0.0, "hs": 0, "as": 0, "on": set(starters), "g": False, "el": False,
          "gt0": None, "e0": None, "gm": None, "esec": 0.0, "gsec": 0.0, "ngsec": 0.0, "nghm": 0}
    sec, gs, q4, pm = defaultdict(float), defaultdict(float), defaultdict(float), defaultdict(int)

    def credit(dt, period):
        if dt <= 0:
            return
        for k in st["on"]:
            sec[k] += dt
            if st["g"]:
                gs[k] += dt
            if period == 4:
                q4[k] += dt
        if st["g"]:
            st["gsec"] += dt
        else:
            st["ngsec"] += dt
        if st["el"]:
            st["esec"] += dt

    for (el, per, hs, as_, kind, p0, p1) in g["ev"]:
        if per != st["p"]:
            credit(period_end(st["p"]) - st["t"], st["p"])
            st["t"] = period_end(st["p"])
            fa = first.get(per, {})
            prev = sorted(st["on"])                      # jq iterates object keys in sorted order
            new_on = [k for k, v in fa.items() if v == "on"]
            for tid in (home["tid"], away["tid"]):
                n = sum(1 for k in new_on if team_of.get(k) == tid)
                if n < 5:
                    fill = [k for k in prev if team_of.get(k) == tid and k not in fa]
                    new_on += fill[:5 - n]
            st["on"] = set(new_on)
            st["p"] = per
            if per > 4:
                st["g"] = False
                st["el"] = False
        credit(el - st["t"], st["p"])
        if el > st["t"]:
            st["t"] = el
        nh = st["hs"] if hs is None else hs
        na = st["as"] if as_ is None else as_
        dh, da = nh - st["hs"], na - st["as"]
        if (dh or da) and not st["g"]:
            for k in st["on"]:
                pm[k] += (dh - da) if team_of.get(k) == home["tid"] else (da - dh)
            st["nghm"] += dh - da
        st["hs"], st["as"] = nh, na
        if kind == 1:
            if p1 is not None:
                st["on"].discard(p1)
            if p0 is not None:
                st["on"].add(p0)
        if st["p"] == 4:
            rem = 2880 - st["t"]
            margin = abs(st["hs"] - st["as"])
            elg = score_eligible(rem, margin)
            st["el"] = elg
            if elg and st["e0"] is None:
                st["e0"] = st["t"]
            if (not st["g"]) and elg and len(st["on"] & starters) <= 2:
                st["g"] = True
                st["gt0"] = st["t"]
                st["gm"] = st["hs"] - st["as"]
    credit(period_end(st["p"]) - st["t"], st["p"])

    rows = []
    for b in g["box"]:
        if not (b["min"] > 0 or sec.get(b["id"], 0) > 0):
            continue
        is_home = b["t"] == home["tid"]
        sg = 1 if is_home else -1
        rows.append({"g": g["id"], "d": g["date"], "id": b["id"], "n": b["n"],
                     "t": home["a"] if is_home else away["a"], "opp": away["a"] if is_home else home["a"],
                     "st": b["s"], "bmin": b["min"], "sec": sec.get(b["id"], 0.0), "gs": gs.get(b["id"], 0.0),
                     "q4": q4.get(b["id"], 0.0), "pm": pm.get(b["id"], 0), "ngsec": st["ngsec"],
                     "gsec": st["gsec"], "tng": sg * st["nghm"], "gt0": st["gt0"], "e0": st["e0"],
                     "esec": st["esec"], "lead": None if st["gm"] is None else sg * st["gm"],
                     "fm": sg * (home["s"] - away["s"])})
    return rows


def _mean(xs):
    xs = list(xs)
    return sum(xs) / len(xs) if xs else None


def asof_player(hist, b10=None):
    """hist: this player's stint rows with sec > 0 from games that tipped strictly earlier, in date order."""
    if not hist:
        return {"n_prior": 0}
    l10 = hist[-10:]
    ss, sg = sum(r["sec"] for r in hist), sum(r["gs"] for r in hist)
    on = sum(r["sec"] - r["gs"] for r in hist)
    off = sum(r["ngsec"] - (r["sec"] - r["gs"]) for r in hist)
    pmon, pmoff = sum(r["pm"] for r in hist), sum(r["tng"] - r["pm"] for r in hist)
    gt = [r for r in hist if r["gt0"] is not None]
    comp = [r for r in hist if r["gt0"] is None]
    comp10 = comp[-10:]
    m_comp = _mean(r["sec"] / 60 for r in comp)
    return {
        "n_prior": len(hist), "n_gt": len(gt),
        "ng_min10": _mean((r["sec"] - r["gs"]) / 60 for r in l10),
        "comp_min10": _mean(r["sec"] / 60 for r in comp10) if len(comp10) >= 3 else b10,
        "gt_share": sg / ss if ss > 0 else None,
        "q4_share": sum(r["q4"] for r in hist) / ss if ss > 0 else None,
        "gt_min_deficit": (_mean(r["sec"] / 60 for r in gt) - m_comp) if gt and m_comp is not None else None,
        "onoff48": (pmon / on * 2880 - pmoff / off * 2880) if on > 0 and off > 0 else None,
        "onoff_w": (on / 60) / (on / 60 + 600),
    }


def asof_team(hist):
    """hist: one row per earlier game of this team (any player row carries the game fields)."""
    n = len(hist)
    if n == 0:
        return {"n": 0}
    won = [r for r in hist if r["fm"] > 0]
    lost = [r for r in hist if r["fm"] < 0]

    def pull(rs):
        return (sum(r["gsec"] for r in rs) + LEAGUE_PULL * PULL_PSEUDO_SEC) / (sum(r["esec"] for r in rs) + PULL_PSEUDO_SEC)

    return {"n": n,
            "gt_rate": sum(1 for r in hist if r["gt0"] is not None) / n,
            "gt_lead_rate": sum(1 for r in hist if r["gt0"] is not None and r["lead"] > 0) / n,
            "gt_trail_rate": sum(1 for r in hist if r["gt0"] is not None and r["lead"] < 0) / n,
            "gt_min_pg": sum(r["gsec"] for r in hist) / n / 60,
            "elig_min_pg": sum(r["esec"] for r in hist) / n / 60,
            "pull_lead": pull(won), "pull_trail": pull(lost)}


def flags(player_feat, team_feat):
    return {"flag_gt_team_trail25": bool(team_feat.get("n", 0) >= 5 and team_feat.get("gt_trail_rate", 0) >= 0.25),
            "flag_gt_player_dependent": bool((player_feat.get("gt_share") or 0) >= 0.03)}


def selftest(rows, ref_path):
    ref = {}
    with open(ref_path) as fh:
        for line in fh:
            r = json.loads(line)
            ref[(r["g"], r["id"])] = r
    bad = 0
    for r in rows:
        q = ref.get((r["g"], r["id"]))
        if q is None or any(abs(float(r[k]) - float(q[k])) > 1e-6 for k in ("sec", "gs", "q4", "pm")):
            bad += 1
    print(f"selftest: {len(rows)} rows, {len(ref)} reference rows, {bad} mismatches")
    return bad == 0 and len(rows) == len(ref)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--summary-glob", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--selftest")
    a = ap.parse_args()
    os.makedirs(a.out_dir, exist_ok=True)
    stints = []
    for path in sorted(glob.glob(a.summary_glob)):
        if path.endswith(".receipt.json"):
            continue
        stints.extend(twin_game(load_game(path)))
    with open(os.path.join(a.out_dir, "stints.jsonl"), "w") as fh:
        for r in stints:
            fh.write(json.dumps(r) + "\n")

    # As-of features for every player-game: strictly earlier tips only.
    by_player, by_team = defaultdict(list), defaultdict(dict)
    for r in stints:
        if r["sec"] > 0:
            by_player[r["id"]].append(r)
        by_team[r["t"]].setdefault(r["g"], r)
    with open(os.path.join(a.out_dir, "asof_features.jsonl"), "w") as fh:
        for r in stints:
            ph = sorted((x for x in by_player[r["id"]] if x["d"] < r["d"]), key=lambda x: x["d"])
            th = sorted((x for x in by_team[r["t"]].values() if x["d"] < r["d"]), key=lambda x: x["d"])
            oh = sorted((x for x in by_team[r["opp"]].values() if x["d"] < r["d"]), key=lambda x: x["d"])
            pf, tf, of = asof_player(ph), asof_team(th), asof_team(oh)
            row = {"game_id": r["g"], "tip_utc": r["d"], "team": r["t"], "opp": r["opp"], "player_id": r["id"],
                   "player": r["n"], "asof_max_tip_utc": max((x["d"] for x in ph), default=None),
                   "twin_rule_version": RULE_VERSION, "player_feat": pf, "team_feat": tf, "opp_feat": of}
            row.update(flags(pf, tf))
            assert row["asof_max_tip_utc"] is None or row["asof_max_tip_utc"] < r["d"], "as-of leak"
            fh.write(json.dumps(row) + "\n")
    if a.selftest:
        sys.exit(0 if selftest(stints, a.selftest) else 1)


if __name__ == "__main__":
    main()
