#!/usr/bin/env python3
"""Score live_p rows against the Kalshi side ask (paper only).  Protocol: PREREG_live_p_scoring_v1.md (frozen).

Read-only on master.db. Outcomes: master.db events final score when the event is known there (NBA/NHL/NFL), else ESPN
public scoreboard for the game date (NCAAB), cached append-only in finals_cache.jsonl.  Leg outcome from the ticker:
  ML  KX*GAME-<dt><teams>-<TEAM>           YES = TEAM wins
  SPR KX*SPREAD-<dt><teams>-<TEAM><N>      YES = TEAM wins by more than N-0.5
  TOT KX*TOTAL-<dt><teams>-<N>             YES = game total > N-0.5
  TT  KX*TEAMTOTAL-<dt><teams>-<TEAM><N>   YES = TEAM points > N-0.5
Anything else (props) is not gradable here (outcome None).
Output: prints a report and writes results/YYYY-MM-DD_HHMMSS.json (new file each run, never overwritten).
"""
from __future__ import annotations
import argparse, json, math, random, sys, urllib.request
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(OUT))
import publish_live_p as pub  # noqa: E402

ET = ZoneInfo("America/New_York")
SEED = 20261209
B = 5000
P_CLIP = (0.001, 0.999)
GATE_MIN_GAMES = 30
GATE_MIN_LEGS = 150
SB = {"cbb": "basketball/mens-college-basketball", "nba": "basketball/nba", "nhl": "hockey/nhl", "nfl": "football/nfl"}


def clip(p):
    return min(max(p, P_CLIP[0]), P_CLIP[1])


def bs(p, y):
    return (p - y) ** 2


def ll(p, y):
    p = clip(p)
    return -(y * math.log(p) + (1 - y) * math.log(1 - p))


def espn_final(lg: str, short: str, considered_iso: str, cache: dict):
    d = datetime.fromisoformat(considered_iso.replace("Z", "+00:00")).astimezone(ET)
    from datetime import timedelta
    for ds in (d.strftime("%Y%m%d"), (d - timedelta(days=1)).strftime("%Y%m%d")):
        key = f"{lg}|{ds}"
        if key not in cache:
            url = f"https://site.api.espn.com/apis/site/v2/sports/{SB[lg]}/scoreboard?dates={ds}" + ("&groups=50&limit=400" if lg == "cbb" else "")
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (paper-research)"})
                js = json.loads(urllib.request.urlopen(req, timeout=30).read())
                evs = {}
                for e in js.get("events", []):
                    c = {x["homeAway"]: x for x in e["competitions"][0]["competitors"]}
                    evs[e["shortName"]] = {"state": e["status"]["type"]["state"], "home": int(c["home"].get("score") or 0),
                                           "away": int(c["away"].get("score") or 0), "h_abbr": c["home"]["team"]["abbreviation"],
                                           "a_abbr": c["away"]["team"]["abbreviation"]}
                cache[key] = evs
                with open(OUT / "finals_cache.jsonl", "a") as f:
                    f.write(json.dumps({"key": key, "events": evs, "fetched": datetime.now(timezone.utc).isoformat()}) + "\n")
            except Exception:  # noqa: BLE001
                cache[key] = {}
        r = cache[key].get(short)
        if r and r["state"] == "post":
            return r
    return None


def leg_outcome(row: dict, fin: dict | None):
    if fin is None:
        return None
    pl = pub.parse_leg({"t": row["ticker"]})
    if not pl:
        return None
    h, a = fin["home"], fin["away"]
    ser = pl["ser"]
    side_yes = None
    if ser.endswith("GAME"):
        s = pub.team_side(pl["team"], fin["a_abbr"], fin["h_abbr"])
        if not s or h == a:
            return None
        side_yes = (h > a) if s == "home" else (a > h)
    elif ser.endswith("SPREAD"):
        s = pub.team_side(pl["team"], fin["a_abbr"], fin["h_abbr"])
        if not s or pl["num"] is None:
            return None
        side_yes = ((h - a) if s == "home" else (a - h)) > pl["num"] - 0.5
    elif ser.endswith("TEAMTOTAL"):
        s = pub.team_side(pl["team"], fin["a_abbr"], fin["h_abbr"])
        if not s or pl["num"] is None:
            return None
        side_yes = (h if s == "home" else a) > pl["num"] - 0.5
    elif ser.endswith("TOTAL"):
        if pl["num"] is None:
            return None
        side_yes = (h + a) > pl["num"] - 0.5
    else:
        return None
    return int(side_yes if row["side"] == "yes" else not side_yes)


def boot(by_game: dict, B=B, seed=SEED):
    rng = random.Random(seed)
    keys = list(by_game)
    if not keys:
        return None
    out = []
    for _ in range(B):
        s = n = 0
        for k in (rng.choice(keys) for _ in keys):
            s += by_game[k][0]; n += by_game[k][1]
        out.append(s / n)
    out.sort()
    q = lambda f: out[min(B - 1, int(f * B))]  # noqa: E731
    return {"lo90": q(.05), "hi90": q(.95), "lo95": q(.025), "hi95": q(.975)}


def summarize(rows: list, ask_key="ask") -> dict:
    if not rows:
        return {"n": 0}
    n = len(rows)
    g = defaultdict(lambda: [0.0, 0])
    gl = defaultdict(lambda: [0.0, 0])
    for r in rows:
        g[r["game"]][0] += bs(r["p"], r["y"]) - bs(r["ask"], r["y"]); g[r["game"]][1] += 1
        gl[r["game"]][0] += ll(r["p"], r["y"]) - ll(r["ask"], r["y"]); gl[r["game"]][1] += 1
    d_b = sum(v[0] for v in g.values()) / n
    d_l = sum(v[0] for v in gl.values()) / n
    return {"n": n, "n_games": len(g), "hit": sum(r["y"] for r in rows) / n, "mean_p": sum(r["p"] for r in rows) / n,
            "mean_ask": sum(r["ask"] for r in rows) / n, "brier_diff_model_minus_ask": d_b, "brier_ci": boot(g),
            "logloss_diff_model_minus_ask": d_l, "logloss_ci": boot(gl)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--include-exposed", action="store_true", help="also report rows with considered_at before the protocol freeze (diagnostic only)")
    a = ap.parse_args()
    cache = {}
    cf = OUT / "finals_cache.jsonl"
    if cf.exists():
        for ln in open(cf):
            j = json.loads(ln); cache[j["key"]] = j["events"]
    c = pub.ro()
    allrows = []
    for f in sorted(OUT.glob("20??-??-??.jsonl")):
        for ln in open(f, encoding="utf-8"):
            allrows.append(json.loads(ln))
    allrows.sort(key=lambda r: (r["considered_at"], r["obs_id"]))
    ev_cache = {}
    prot = pub.utc(pub.RULES["scoring_protocol_frozen_at"])
    scored, unmod = [], []
    for r in allrows:
        fin = None
        if r.get("event_id"):
            if r["event_id"] not in ev_cache:
                e = c.execute("select home_abbr,away_abbr,home_score,away_score,completed from events where event_id=?", (r["event_id"],)).fetchone()
                ev_cache[r["event_id"]] = {"h_abbr": e[0], "a_abbr": e[1], "home": e[2], "away": e[3], "state": "post"} if e and e[4] == 1 and e[2] is not None else None
            fin = ev_cache[r["event_id"]]
        elif r.get("short") and r.get("league") in SB:
            fin = espn_final(r["league"], r["short"], r["considered_at"], cache)
        y = leg_outcome(r, fin)
        ask = r.get("side_ask_pool")
        if ask is None and r.get("mdb_side_quote"):
            ask = r["mdb_side_quote"].get("ask")
        gid = r.get("event_id") or f"{r.get('league')}|{r.get('short')}|{r['considered_at'][:10]}"
        exposed = pub.utc(r["considered_at"]) <= prot
        rec = {"obs": r["obs_id"], "ticker": r["ticker"], "side": r["side"], "series": r["series"], "league": r["league"],
               "game": gid, "y": y, "ask": ask, "p": r.get("model_p"), "rule": r.get("rule_id"), "exposed": exposed,
               "time_bin": (r.get("model_meta") or {}).get("time_bin")}
        (scored if r["status"] == "MODELED" else unmod).append(rec)
    # first observation per (ticker, side) = primary (considered_at order = file order within day; sort by obs time)
    def first_only(rs):
        seen, out = set(), []
        for x in rs:
            k = (x["ticker"], x["side"])
            if k not in seen:
                seen.add(k); out.append(x)
        return out
    rep = {"as_of": datetime.now(timezone.utc).isoformat(timespec="seconds"), "protocol": pub.RULES["scoring_protocol_doc"],
           "protocol_frozen_at": pub.RULES["scoring_protocol_frozen_at"], "rows_total": len(allrows),
           "modeled_rows": len(scored), "unmodeled_rows": len(unmod), "cells": {}}
    ok = lambda x: x["y"] is not None and x["ask"] is not None and x["p"] is not None  # noqa: E731
    for label, flt in (("primary_oos", lambda x: not x["exposed"]), ("exposed_diagnostic_only", lambda x: x["exposed"])):
        sub = [x for x in scored if flt(x) and ok(x)]
        cells = defaultdict(list)
        for x in first_only(sub):
            cells[(x["rule"], x["series"])].append(x)
        rep["cells"][label] = {}
        for (rule, ser), rs in cells.items():
            s = summarize(rs)
            if label == "primary_oos":
                s["gate_pass"] = bool(s["n_games"] >= GATE_MIN_GAMES and s["n"] >= GATE_MIN_LEGS and s["brier_ci"]["hi90"] < 0 and s["logloss_ci"]["hi90"] < 0)
                s["gate_note"] = f"needs >={GATE_MIN_GAMES} games, >={GATE_MIN_LEGS} legs, 90% upper bound < 0 on both Brier and log loss"
            rep["cells"][label][f"{rule}|{ser}"] = s
        rep["cells"][label]["ALL_pooled_informational"] = summarize(first_only(sub)) if sub else {"n": 0}
    # UNMODELED legs: price-only ask calibration (descriptive, no model)
    um = defaultdict(list)
    for x in first_only([u for u in unmod if u["y"] is not None and u["ask"] is not None]):
        um[(x["league"], x["series"])].append(x)
    rep["unmodeled_ask_calibration"] = {f"{k[0]}|{k[1]}": {"n": len(v), "n_games": len({z['game'] for z in v}),
                                        "hit": round(sum(z['y'] for z in v) / len(v), 4), "mean_ask": round(sum(z['ask'] for z in v) / len(v), 4)}
                                        for k, v in sorted(um.items())}
    rep["unmodeled_counts"] = defaultdict(int)
    for r in allrows:
        if r["status"] != "MODELED":
            rep["unmodeled_counts"][f"{r['league']}|{r['series']}|{r['unmodeled_reason']}"] += 1
    rep["unmodeled_counts"] = dict(rep["unmodeled_counts"])
    ts = datetime.now(ZoneInfo("America/Los_Angeles")).strftime("%Y-%m-%d_%H%M%S")
    (OUT / "results").mkdir(exist_ok=True)
    (OUT / "results" / f"score_{ts}.json").write_text(json.dumps(rep, indent=1, default=str))
    print(json.dumps(rep, indent=1, default=str)[:6000])
    return 0


if __name__ == "__main__":
    sys.exit(main())
