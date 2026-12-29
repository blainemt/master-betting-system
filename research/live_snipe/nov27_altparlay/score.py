#!/usr/bin/env python3
"""Score Nov 27 Kalshi player-prop alts with official model PMF/quantiles + tail_runtime.

Does not invent probabilities or use market-fallback blends. Props only.
"""
import sys, json, math, re, bisect
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo
from collections import Counter

sys.dont_write_bytecode = True
sys.path.insert(0, "/workspace/master-betting")
from spec_helpers import canon, key, dt, ROOT
from engine.tail_runtime import adjust
from research.codex_nov5_best_mix.sources import PROP

PT = ZoneInfo("America/Los_Angeles")
DATE = "2026-11-27"
MIN_PREGAME = 15  # minutes; placement uses a 10-minute hard floor

S = json.load(open("schedules.json"))
mve = json.load(open("mve_collection.json"))
mve_events = set(mve.get("associated_event_tickers") or [])

pred = {
    "nfl": json.load(open(ROOT / "data/predictions/nfl_2026-11-27.json")),
    "nba": json.load(open(ROOT / "data/predictions/nba_2026-11-27.json")),
    "nhl": json.load(open(ROOT / "data/predictions/nhl_2026-11-27.json")),
}
players = {s: {key(p["display"]): p for p in d["players"].values()} for s, d in pred.items()}


def eff_status(i):
    st = (i.get("status") or "")
    c = ((i.get("shortComment") or "") + " " + (i.get("longComment") or "")).lower()
    if st.lower() in {"day-to-day", "day to day", "gtd"}:
        for w, o in (
            ("ruled out", "out"),
            ("doubtful", "doubtful"),
            ("questionable", "questionable"),
            ("probable", "probable"),
            (" out ", "out"),
        ):
            if w in c:
                return o
    return st


inj_by_sport = {}
for sport in ("nfl", "nba", "nhl"):
    blob = json.load(open(f"espn_injuries_{sport}.json"))
    data = blob.get("data") or blob
    mp = {}
    for team in data.get("injuries") or []:
        for inj in team.get("injuries") or []:
            name = (inj.get("athlete") or {}).get("displayName") or ""
            if name:
                mp[key(name)] = {
                    "name": name,
                    "team": team.get("displayName"),
                    "status": eff_status(inj),
                    "short": inj.get("shortComment") or "",
                    "date": inj.get("date"),
                }
    inj_by_sport[sport] = mp

OK_INJ = {"", "not listed", "active", "probable", "none"}
# also treat None-like file blanks as ok

M = json.load(open(sys.argv[1] if len(sys.argv) > 1 else "markets_raw.json"))
now = datetime.now(timezone.utc)
rows = []
rej_counts = {}
unmatched = Counter()


def bump(r, reason):
    r["rej"].append(reason)
    rej_counts[reason] = rej_counts.get(reason, 0) + 1


def raw_over(mm, line):
    pmf = mm.get("pmf")
    if pmf:
        return max(0.0, min(1.0, 1 - sum(pmf[: math.floor(line) + 1])))
    qs = mm.get("quantiles")
    if qs:
        n = len(qs)
        i = bisect.bisect_right(qs, line)
        if i == 0:
            cdf = 0.5 / (n + 1)
        elif i >= n:
            cdf = 1 - 0.5 / (n + 1)
        else:
            lo, hi = qs[i - 1], qs[i]
            fr = (line - lo) / (hi - lo) if hi > lo else 0
            cdf = (i + fr) / (n + 1)
        return max(0.0, min(1.0, 1 - cdf))
    return None


for m in M:
    series = m["ticker"].split("-")[0]
    sport = next((s for s in ("nba", "nhl", "nfl") if series.startswith("KX" + s.upper())), None)
    if not sport:
        continue
    fx = m["event_ticker"].split("-")[1][7:]
    g = S.get(sport + "|" + fx)
    if not g or g["date"] != DATE:
        continue
    start = dt(g["start_utc"])
    mins = (start - now).total_seconds() / 60
    if g["state"] != "pre" or mins < MIN_PREGAME:
        continue
    if m["event_ticker"] not in mve_events:
        continue
    prop = PROP.get(series)
    if not prop:
        continue
    line = m.get("floor_strike")
    if line is None:
        continue
    line = float(line)
    ask = float(m.get("yes_ask_dollars") or 0)
    name = (m.get("title") or "").split(":")[0].strip()
    if not name:
        continue
    pl = players[sport].get(key(name))
    if not pl or prop not in (pl.get("markets") or {}):
        unmatched[sport] += 1
        continue
    pteam = canon(sport, pl.get("team") or pl.get("team_name") or "")
    r = dict(
        ticker=m["ticker"],
        event=m["event_ticker"],
        series=series,
        sport=sport,
        event_id=g["event_id"],
        game=g["game"],
        start_utc=g["start_utc"],
        tip_pt=g["start_pt"],
        leg=m["title"],
        line=line,
        selection="yes",
        price=ask,
        ask_now=ask,
        bid_now=float(m.get("yes_bid_dollars") or 0),
        ask_size=float(m.get("yes_ask_size_fp") or 0),
        bid_size=float(m.get("yes_bid_size_fp") or 0),
        status=m["status"],
        kind="PROP",
        market=prop,
        certified=False,
        player=name,
        team=pteam,
        mins_to_start=mins,
        rej=[],
    )
    if pteam not in (g["home"], g["away"]):
        bump(r, "team_mismatch")
    if sport == "nba" and str(pl.get("event_id")) != str(g["event_id"]):
        bump(r, "game_mismatch")
    mm = pl["markets"][prop]
    if sport == "nfl" and mm.get("unconfirmed"):
        bump(r, "unconfirmed")
        r["eligible"] = False
        rows.append(r)
        continue
    raw = raw_over(mm, line)
    if raw is None:
        bump(r, "no_dist")
        r["eligible"] = False
        rows.append(r)
        continue
    espn = inj_by_sport[sport].get(key(name))
    file_inj = pl.get("injury_status")
    live_inj = espn["status"] if espn else file_inj
    # Official Model % via tail_runtime; never pass market price (no market blend)
    try:
        a = adjust(sport, prop, "over", raw, injury_status=live_inj)
    except Exception:
        a = None
    if not a or a.get("p_if_plays") is None:
        bump(r, "no_official")
        r["raw_p"] = raw
        r["eligible"] = False
        rows.append(r)
        continue
    p = a["p_if_plays"]
    r.update(
        raw_p=raw,
        p=p,
        p_method=a.get("method"),
        injury=live_inj,
        injury_file=file_inj,
        cold_start=pl.get("cold_start"),
        proj_min=pl.get("projected_minutes_adjusted"),
        probability_source=(
            "official "
            + (pred[sport].get("model_version") or "")
            + " exact dist + tail_runtime.adjust; no price input"
        ),
    )
    st = str(live_inj or "Not listed").strip().lower()
    if st in {"none"}:
        st = "not listed"
    if st not in OK_INJ:
        bump(r, "injury")
    if sport == "nba" and (pl.get("cold_start") or (pl.get("projected_minutes_adjusted") or 0) < 25):
        bump(r, "minutes")
    r["edge"] = p - ask
    if m["status"] != "active":
        bump(r, "inactive")
    r["eligible"] = not r["rej"]
    rows.append(r)

json.dump(rows, open("scored.json", "w"), indent=1)
E = [r for r in rows if r["eligible"]]
print("scored", len(rows), "eligible (pre-threshold)", len(E))
print("rejection counts", json.dumps(rej_counts, sort_keys=True))
print("unmatched name/market", dict(unmatched))
print("eligible by game:", Counter(r["game"] for r in E))
print("eligible by sport/market", Counter((r["sport"], r["market"]) for r in E))
# High-p snapshot
for thresh in (0.85, 0.80, 0.75):
    H = [r for r in E if r["p"] >= thresh and 0.75 <= r["ask_now"] <= 0.95 and r["ask_now"] <= r["p"] and (r["p"] - r["ask_now"]) < 0.08 and r["ask_size"] >= 1]
    print(f"yes-qualify p>={thresh:.2f} ask 0.75-0.95 ask<=p gap<8pp", len(H), "games", len({r["game"] for r in H}), "players", len({r["player"] for r in H}))
