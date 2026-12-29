#!/usr/bin/env python3
"""As-of join, source #2: in-game state snapshots (capture/YYYY-MM-DD.jsonl) -> Kalshi SPREAD/TOTAL ladders in
data/snapshots.db table kalshi_ladder_snapshot (recorder "Kalshi ladders").  Paper only.

Why: master.db has no post-tip Kalshi quotes (see NOTES_2026-12-10.md) but the recorder keeps writing in-game ladders to
snapshots.db with event_id='' (kalshi_alt.match_event only matches not-yet-started events) and start_utc NULL.

Read-only on snapshots.db and master.db (mode=ro, query_only). No Kalshi HTTP, no poller. Bounded queries only: always
event_id=<'' or ESPN id> AND a fetched_at range (uses index kalshi_ladder_event_time); never a table scan (db ~45 GB).
Output (new files only, append-only, idempotent):
  joined_ladder/YYYY-MM-DD.jsonl          one row per snapshot (snap_id) with per-market batch ref + age
  joined_ladder/batches_YYYY-MM-DD.jsonl  each referenced ladder batch once, with its rungs (line, yes_bid, yes_ask, ...)
  joined_ladder/mapping.json              ESPN event_id -> kalshi_event per market + method + verification
  joined_ladder/coverage_ladder_latest.json  (only with --report) gate counts
Rule (same as join_v1): snapshot at T uses the LAST batch with batch_ts <= T and batch_ts >= start_utc (at/after tip).
age_s = T - batch_ts.  No look-ahead.  source = "snapshots_ladder".  Existing join_quotes.py / joined/ untouched.
Mapping: (1) pre-tip ladder rows that carry event_id == ESPN id give kalshi_event directly (method "event_id_rows");
(2) otherwise date + team-code match against kalshi_events seen at tip (method "date_team_codes").  Every mapping is
verified: kalshi code == away+home (league alias table) and kalshi date token == ET date of start_utc and master.db events
home/away abbr == capture abbr.
"""
from __future__ import annotations
import argparse, json, re, sqlite3, sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "joined_ladder"
SNAPDB = Path("/workspace/master-betting/data/snapshots.db")
MASTER = Path("/workspace/master-betting/data/master.db")
JOIN_VERSION = "join_ladder_v1"
SOURCE = "snapshots_ladder"
FRESH_S = 180
WINDOW_H = 6   # games end well within 6h of tip
SERIES = {"nba": {"SPREAD": "KXNBASPREAD", "TOTAL": "KXNBATOTAL"},
          "nhl": {"SPREAD": "KXNHLSPREAD", "TOTAL": "KXNHLTOTAL"},
          "nfl": {"SPREAD": "KXNFLSPREAD", "TOTAL": "KXNFLTOTAL"}}
# ESPN abbr -> Kalshi code, only where they differ (NHL codes are identical to ESPN's in the data seen)
ALIAS = {"nba": {"NY": "NYK", "WSH": "WAS", "NO": "NOP", "GS": "GSW", "UTAH": "UTA", "SA": "SAS"},
         "nhl": {}, "nfl": {}}
MON = {m: i + 1 for i, m in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split())}


def ro(p: Path):
    c = sqlite3.connect(f"file:{p}?mode=ro", uri=True, timeout=30)
    c.execute("PRAGMA query_only=ON"); c.execute("PRAGMA busy_timeout=8000")
    return c


def pt(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(timezone.utc)


def qs(d: datetime) -> str:           # lexical-compare-safe prefix for fetched_at strings
    return d.strftime("%Y-%m-%dT%H:%M:%S")


def code_date(ke: str):
    m = re.match(r"^KX[A-Z]+-(\d\d)([A-Z]{3})(\d\d)([A-Z]+)$", ke)
    if not m:
        return None, None
    return (2000 + int(m[1]), MON[m[2]], int(m[3])), m[4]


def verify(league, r, ke, mdb):
    exp = ALIAS[league].get(r["away_abbr"], r["away_abbr"]) + ALIAS[league].get(r["home_abbr"], r["home_abbr"])
    d, code = code_date(ke)
    start = pt(r["start_utc"])
    et = start - timedelta(hours=5)    # EST (Dec)
    ok_code = code == exp
    ok_date = d == (et.year, et.month, et.day)
    ok_master = None
    if mdb is not None:
        ev = mdb.execute("select home_abbr, away_abbr, start_utc from events where event_id=?", (r["event_id"],)).fetchone()
        ok_master = bool(ev and ev[0] == r["home_abbr"] and ev[1] == r["away_abbr"] and pt(ev[2]) == start) if ev else None
    return {"code_match": ok_code, "date_match": ok_date, "master_events_match": ok_master, "expected_code": exp}


def map_game(sc, mdb, r):
    """returns {market: kalshi_event}, method, verification"""
    league, eid = r["league"], r["event_id"]
    start = pt(r["start_utc"])
    mk = {}
    ser = SERIES[league]
    for m, s in ser.items():
        row = sc.execute("select kalshi_event, count(*) from kalshi_ladder_snapshot where event_id=? and fetched_at>=? and fetched_at<? "
                         "and series=? group by kalshi_event order by 2 desc",
                         (eid, qs(start - timedelta(days=4)), qs(start + timedelta(hours=WINDOW_H)), s)).fetchall()
        if row:
            mk[m] = row[0][0]
    method = "event_id_rows"
    if len(mk) < 2:                      # fallback: date + team codes among kalshi_events seen near tip
        method = "date_team_codes" if not mk else "event_id_rows+date_team_codes"
        for m, s in ser.items():
            if m in mk:
                continue
            ev = sc.execute("select distinct kalshi_event from kalshi_ladder_snapshot where event_id='' and fetched_at>=? and fetched_at<? and series=?",
                            (qs(start - timedelta(hours=1)), qs(start + timedelta(hours=1)), s)).fetchall()
            exp = ALIAS[league].get(r["away_abbr"], r["away_abbr"]) + ALIAS[league].get(r["home_abbr"], r["home_abbr"])
            et = start - timedelta(hours=5)
            for (ke,) in ev:
                d, code = code_date(ke)
                if code == exp and d == (et.year, et.month, et.day):
                    mk[m] = ke
    ver = {m: verify(league, r, ke, mdb) for m, ke in mk.items()}
    return mk, (method if mk else "unmapped"), ver


def fetch_batches(sc, league, start, mk):
    """{market: [ {ts, ke, rungs:[...]} sorted ]} for batches with fetched_at >= start (at/after tip)."""
    out = {}
    lo, hi = qs(start), qs(start + timedelta(hours=WINDOW_H))
    for m, ke in mk.items():
        s = SERIES[league][m]
        rows = {}
        for eid_key in ("",):            # post-tip rows are stored with event_id=''
            for t, tk, ln, fs, yb, ya, nb, na, lp in sc.execute(
                    "select fetched_at, ticker, line, floor_strike, yes_bid, yes_ask, no_bid, no_ask, last_price from kalshi_ladder_snapshot "
                    "where event_id=? and fetched_at>=? and fetched_at<? and series=? and kalshi_event=? order by fetched_at, id",
                    (eid_key, lo, hi, s, ke)):
                rows.setdefault(t, {})[tk] = {"ticker": tk, "line": ln, "floor_strike": fs, "yes_bid": yb, "yes_ask": ya,
                                              "no_bid": nb, "no_ask": na, "last": lp}
        out[m] = [{"ts": pt(t), "ts_raw": t, "ke": ke, "rungs": list(v.values())} for t, v in sorted(rows.items())]
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--settle-min", type=float, default=12.0)
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--dates", default="")
    a = ap.parse_args()
    OUT.mkdir(exist_ok=True)
    files = sorted(HERE.glob("20??-??-??.jsonl"))
    if a.dates:
        want = set(a.dates.split(","))
        files = [f for f in files if f.stem in want]
    cutoff = datetime.now(timezone.utc) - timedelta(minutes=a.settle_min)
    sc, mdb = ro(SNAPDB), ro(MASTER)
    mp_path = OUT / "mapping.json"
    mapping = json.loads(mp_path.read_text()) if mp_path.exists() else {}
    wrote = nb = 0
    for f in files:
        outp, bp = OUT / f.name, OUT / f"batches_{f.name}"
        done = set(json.loads(l)["snap_id"] for l in open(outp)) if outp.exists() else set()
        bdone = set(json.loads(l)["batch_id"] for l in open(bp)) if bp.exists() else set()
        pend = defaultdict(list)
        for ln in open(f, encoding="utf-8"):
            try:
                r = json.loads(ln)
            except ValueError:
                continue
            if r["league"] not in SERIES or r.get("status") == "pre" or r["snap_id"] in done or pt(r["fetched_at"]) > cutoff:
                continue
            pend[r["event_id"]].append(r)
        new, newb = [], []
        for eid, snaps in pend.items():
            r0 = snaps[0]; league = r0["league"]
            start_iso = r0["start_utc"]
            ev = mdb.execute("select start_utc from events where event_id=?", (eid,)).fetchone()
            if ev and ev[0]:
                start_iso = ev[0]
            r0 = dict(r0, start_utc=start_iso)
            start = pt(start_iso)
            if eid not in mapping or not mapping[eid].get("kalshi_event"):
                mk, method, ver = map_game(sc, mdb, r0)
                mapping[eid] = {"league": league, "short": r0["short"], "start_utc": start_iso, "kalshi_event": mk,
                                "method": method, "verification": ver}
            mk = mapping[eid]["kalshi_event"]
            bat = fetch_batches(sc, league, start, mk) if mk else {}
            for r in sorted(snaps, key=lambda x: x["fetched_at"]):
                T = pt(r["fetched_at"])
                j = {"snap_id": r["snap_id"], "event_id": eid, "league": league, "fetched_at": r["fetched_at"],
                     "join_version": JOIN_VERSION, "source": SOURCE, "is_final": r.get("is_final"), "status": r.get("status"),
                     "kalshi_event": mk, "markets": {"ML": None}, "any_fresh": False}
                if not mk:
                    j["join_status"] = "no_ladder_mapping"
                    new.append(j); continue
                j["join_status"] = "ok" if any(bat.get(m) for m in mk) else "no_post_start_ladder"
                for m in ("SPREAD", "TOTAL"):
                    prev = [b for b in bat.get(m, []) if b["ts"] <= T]     # bat already restricted to >= start
                    if not prev:
                        j["markets"][m] = None; continue
                    b = prev[-1]
                    bid = f"{b['ke']}|{b['ts_raw']}"
                    age = round((T - b["ts"]).total_seconds(), 1)
                    j["markets"][m] = {"batch_id": bid, "batch_ts": b["ts"].isoformat(timespec="milliseconds").replace("+00:00", "Z"),
                                       "age_s": age, "n_rungs": len(b["rungs"]), "source": SOURCE}
                    if age <= FRESH_S:
                        j["any_fresh"] = True
                    if bid not in bdone:
                        bdone.add(bid)
                        newb.append({"batch_id": bid, "source": SOURCE, "league": league, "event_id": eid, "market": m,
                                     "kalshi_event": b["ke"], "batch_ts": j["markets"][m]["batch_ts"], "rungs": b["rungs"]})
                new.append(j)
        if new:
            with open(outp, "a", encoding="utf-8") as g:
                for j in new:
                    g.write(json.dumps(j, separators=(",", ":")) + "\n")
            wrote += len(new)
        if newb:
            with open(bp, "a", encoding="utf-8") as g:
                for b in newb:
                    g.write(json.dumps(b, separators=(",", ":")) + "\n")
            nb += len(newb)
    mp_path.write_text(json.dumps(mapping, indent=1, sort_keys=True))
    print(f"ladder joined rows written: {wrote}; new batches: {nb}")
    if a.report:
        report(files)
    return 0


def pct(v, q):
    v = sorted(v)
    return v[min(len(v) - 1, int(q * len(v)))] if v else None


def report(files):
    # master.db-source coverage recomputed read-only from existing joined/*.jsonl (join_v1 rows)
    games = {}
    for f in files:
        sj = {}
        for base, tag in ((HERE / "joined", "m"), (OUT, "l")):
            p = base / f.name
            if p.exists():
                for ln in open(p, encoding="utf-8"):
                    j = json.loads(ln); sj[(tag, j["snap_id"])] = j
        for ln in open(f, encoding="utf-8"):
            r = json.loads(ln)
            if r["league"] not in SERIES:
                continue
            g = games.setdefault(r["event_id"], {"league": r["league"], "short": r["short"], "snaps": 0, "final": False,
                                                 "m_strict": 0, "l_strict": 0, "l_any": 0, "ages": [], "m_any": 0, "file": f.stem,
                                                 "l_cons": 0, "first_in": None})
            if r.get("status") != "pre":
                g["snaps"] += 1
            g["final"] |= bool(r.get("is_final"))
            if r.get("status") == "in" and g["first_in"] is None:
                g["first_in"] = pt(r["fetched_at"])
            jm = sj.get(("m", r["snap_id"]))
            if jm:
                g["m_strict"] += int(bool(jm["any_fresh"]))
                g["m_any"] += int(any(v for v in jm["markets"].values()))
            jl = sj.get(("l", r["snap_id"]))
            if jl:
                g["l_strict"] += int(jl["any_fresh"])
                # conservative: fresh batch must also be at/after the first snapshot ESPN showed in-play (guards against
                # batches between scheduled start and actual tip)
                if g["first_in"] is not None and any(v and v["age_s"] <= FRESH_S and pt(v["batch_ts"]) >= g["first_in"] for v in jl["markets"].values()):
                    g["l_cons"] += 1
                have = [v for v in jl["markets"].values() if v]
                g["l_any"] += int(bool(have))
                g["ages"] += [v["age_s"] for v in have]
    by = {}
    for eid, g in games.items():
        L = by.setdefault(g["league"], {"games_seen": 0, "games_with_final": 0, "master_strict": 0, "ladder_strict": 0,
                                        "ladder_loose": 0, "ladder_strict_conservative": 0, "union_strict": 0, "union_loose": 0})
        L["games_seen"] += 1; L["games_with_final"] += int(g["final"])
        ms, ls = g["m_strict"] > 0 and g["final"], g["l_strict"] > 0 and g["final"]
        ll = g["l_any"] > 0 and g["final"]; ml = g["m_any"] > 0 and g["final"]
        L["ladder_strict_conservative"] += int(g["l_cons"] > 0 and g["final"]); L["master_strict"] += int(ms); L["ladder_strict"] += int(ls); L["ladder_loose"] += int(ll)
        L["union_strict"] += int(ms or ls); L["union_loose"] += int(ms or ml or ll)
        g.update(ms=ms, ls=ls, ll=ll)
    ages = [x for g in games.values() for x in g["ages"]]
    fresh = {"n_market_attachments": len(ages), "le_180": sum(x <= 180 for x in ages), "le_300": sum(x <= 300 for x in ages),
             "le_600": sum(x <= 600 for x in ages), "p50": pct(ages, .5), "p90": pct(ages, .9), "max": max(ages) if ages else None}
    out = {"as_of": datetime.now(timezone.utc).isoformat(), "fresh_age_s": FRESH_S, "by_league": by, "freshness_ladder": fresh,
           "games": {k: {x: v[x] for x in ("league", "short", "file", "snaps", "final", "m_strict", "l_strict", "l_cons", "l_any", "ms", "ls", "ll")}
                     for k, v in games.items()}}
    (OUT / "coverage_ladder_latest.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(by)); print(json.dumps(fresh))
    tot = {k: sum(v[k] for v in by.values()) for k in ("master_strict", "ladder_strict", "ladder_strict_conservative", "ladder_loose", "union_strict", "union_loose")}
    print("GATE totals (NBA/NFL/NHL, final row required):", json.dumps(tot))


if __name__ == "__main__":
    sys.exit(main())
