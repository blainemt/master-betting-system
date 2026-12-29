#!/usr/bin/env python3
"""CLA-145 self-created attempt share twin: prototype port of the jq passes.

NOT EXECUTED in the research runner (python3 is refused there). Research and
shadow use only: reads ESPN NBA summary JSON files, writes nothing unless
--out is given, touches no database and no production module.

Definitions (see the CLA-145 report, section 3):
  u[type]  = unassisted share of made shots of an ESPN shot type, league-wide,
             using only games on earlier Pacific dates (fallback 0.30 until the
             type has 30 makes)
  sc(game) = unassisted non-tip makes + sum over non-tip misses of u[type]
  scs      = sum sc / sum FGA over the player's previous 20 games
  um       = unassisted non-tip makes / non-tip makes (free proxy)
  scm      = estimated self-created misses / non-tip misses
"""
import argparse
import glob
import json
from collections import defaultdict
from datetime import datetime, timedelta

TIP = ("Tip", "Putback")
SKIP = ("Heave", "No Shot")
FALLBACK_U = 0.30
MIN_TYPE_MAKES = 30
WINDOW = 20
MIN_PRIOR_GAMES = 8
MIN_MEAN_MINUTES = 15.0
MIN_WINDOW_FGA = 60
CUTS = (0.19, 0.34)  # fixed tercile cuts of scs used in the report


def pacific_date(iso_utc):
    dt = datetime.strptime(iso_utc[:16], "%Y-%m-%dT%H:%M") - timedelta(hours=8)
    return dt.strftime("%Y-%m-%d")


def shots(summary):
    """Yield one dict per player field-goal attempt."""
    for p in summary.get("plays") or []:
        if not p.get("shootingPlay"):
            continue
        text = p.get("text") or ""
        pa = p.get("pointsAttempted")
        if pa is None:
            pa = 1 if "free throw" in text else 3 if "three point" in text else 2
        if pa < 2:
            continue
        parts = p.get("participants") or []
        shooter = ((parts[0].get("athlete") or {}).get("id")) if parts else None
        ty = (p.get("type") or {}).get("text") or ""
        if shooter is None or any(s in ty for s in SKIP):
            continue
        made = bool(p.get("scoringPlay"))
        yield {
            "id": shooter,
            "type": ty,
            "three": pa == 3,
            "made": made,
            "assisted": made and " assists" in text,
            "tip": any(s in ty for s in TIP),
        }


def box_rows(summary):
    """Yield (athlete_id, name, minutes, points) for players who played."""
    for team in (summary.get("boxscore") or {}).get("players") or []:
        stats = (team.get("statistics") or [{}])[0]
        names = stats.get("names") or []
        for a in stats.get("athletes") or []:
            vals = dict(zip(names, a.get("stats") or []))
            try:
                minutes = float(vals.get("MIN") or 0)
                points = float(vals.get("PTS") or 0)
            except ValueError:
                continue
            if minutes > 0:
                ath = a.get("athlete") or {}
                yield ath.get("id"), ath.get("displayName"), minutes, points


def load_games(summary_dir):
    games = []
    for path in sorted(glob.glob(summary_dir.rstrip("/") + "/*.json")):
        with open(path) as fh:
            s = json.load(fh)
        comp = s["header"]["competitions"][0]
        games.append({
            "g": s["header"]["id"],
            "dt": comp["date"],
            "d": pacific_date(comp["date"]),
            "shots": list(shots(s)),
            "box": list(box_rows(s)),
        })
    games.sort(key=lambda g: g["dt"])
    return games


def league_rates_asof(games):
    """date -> {type: unassisted share of makes} from strictly earlier dates."""
    acc = defaultdict(lambda: [0, 0])  # type -> [makes, assisted makes]
    out = {}
    by_date = defaultdict(list)
    for g in games:
        by_date[g["d"]].append(g)
    for d in sorted(by_date):
        out[d] = {t: (m - a) / m for t, (m, a) in acc.items() if m >= MIN_TYPE_MAKES}
        for g in by_date[d]:
            for s in g["shots"]:
                if s["made"] and not s["tip"]:
                    acc[s["type"]][0] += 1
                    acc[s["type"]][1] += 1 if s["assisted"] else 0
    return out


def player_game_rows(games):
    rows = []
    for g in games:
        per = defaultdict(lambda: {"fa": 0, "ta": 0, "nm": 0, "um": 0, "mx": defaultdict(int)})
        for s in g["shots"]:
            r = per[s["id"]]
            r["fa"] += 1
            if s["tip"]:
                r["ta"] += 1
            elif s["made"]:
                r["nm"] += 1
                r["um"] += 0 if s["assisted"] else 1
            else:
                r["mx"][s["type"]] += 1
        for pid, name, minutes, points in g["box"]:
            r = per.get(pid) or {"fa": 0, "ta": 0, "nm": 0, "um": 0, "mx": {}}
            rows.append({"g": g["g"], "dt": g["dt"], "d": g["d"], "id": pid, "nm": name,
                         "min": minutes, "pts": points, "fa": r["fa"], "ta": r["ta"],
                         "nmk": r["nm"], "um": r["um"], "mx": dict(r["mx"])})
    return rows


def weighted_misses(mx, u):
    return sum(n * u.get(t, FALLBACK_U) for t, n in mx.items())


def features(rows, rates):
    """Strictly-prior features for every player-game that qualifies."""
    by_player = defaultdict(list)
    for r in rows:
        by_player[r["id"]].append(r)
    out = []
    for pid, hist in by_player.items():
        hist.sort(key=lambda r: r["dt"])
        for i, cur in enumerate(hist):
            prior = hist[:i]
            if len(prior) < MIN_PRIOR_GAMES:
                continue
            w = prior[-WINDOW:]
            fa = sum(r["fa"] for r in w)
            mins = sum(r["min"] for r in w)
            if mins / len(w) < MIN_MEAN_MINUTES or fa < MIN_WINDOW_FGA:
                continue
            u = rates.get(cur["d"], {})
            um = sum(r["um"] for r in w)
            sx = sum(weighted_misses(r["mx"], u) for r in w)
            nmk = sum(r["nmk"] for r in w)
            ta = sum(r["ta"] for r in w)
            misses = fa - ta - nmk
            scs = (um + sx) / fa
            out.append({
                "g": cur["g"], "d": cur["d"], "id": pid, "nm": cur["nm"],
                "n20": len(w), "fa20": fa, "min20": mins / len(w),
                "m20": sum(r["pts"] for r in w) / len(w),
                "scs": scs,
                "um": (um / nmk) if nmk else None,
                "scm": (sx / misses) if misses > 0 else None,
                "sc36": 36.0 * (um + sx) / mins,
                "tier": "low" if scs < CUTS[0] else "high" if scs >= CUTS[1] else "mid",
            })
    return out


def shadow_row(feat, leg):
    """Shadow record for one candidate leg. Never changes a probability or a gate."""
    return {
        "schema": "cla145_self_created_shadow_v1",
        "slate_date": feat["d"], "event_id": feat["g"], "athlete_id": feat["id"],
        "player": feat["nm"], "ticker": leg.get("ticker"), "side": leg.get("side"),
        "rung": leg.get("rung"), "ask": leg.get("ask"), "model_p": leg.get("model_p"),
        "scs20": round(feat["scs"], 4),
        "um20": None if feat["um"] is None else round(feat["um"], 4),
        "scm20": None if feat["scm"] is None else round(feat["scm"], 4),
        "sc36": round(feat["sc36"], 3), "fa20": feat["fa20"], "n20": feat["n20"],
        "tier": feat["tier"],
        "p_adjust": 0.0, "gate_effect": "none",
        "result": None, "actual": None,
    }


def selftest():
    u = {"Jump Shot": 0.03, "Pullup Jump Shot": 0.52}
    assert abs(weighted_misses({"Jump Shot": 10, "Pullup Jump Shot": 5}, u) - 2.9) < 1e-9
    assert abs(weighted_misses({"Unknown": 2}, u) - 0.6) < 1e-9
    assert pacific_date("2026-12-26T03:00Z") == "2026-12-25"
    print("selftest ok")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--summary-dir", default="data/raw/nba_v2/summary")
    ap.add_argument("--out")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        selftest()
        return
    games = load_games(args.summary_dir)
    feats = features(player_game_rows(games), league_rates_asof(games))
    if args.out:
        with open(args.out, "w") as fh:
            for f in feats:
                fh.write(json.dumps(f) + "\n")
    print(json.dumps({"games": len(games), "feature_rows": len(feats)}))


if __name__ == "__main__":
    main()
