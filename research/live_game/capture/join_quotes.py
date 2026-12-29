#!/usr/bin/env python3
"""As-of join: in-game state snapshots (capture/YYYY-MM-DD.jsonl) -> Kalshi game-line quote batches in master.db.

Read-only on master.db (mode=ro, query_only). No Kalshi HTTP. Append-only output joined/YYYY-MM-DD.jsonl,
idempotent by snap_id.  A snapshot at time T is joined, per market (ML/SPREAD/TOTAL), to the LAST Kalshi quote
batch with batch_last_ts <= T and batch_last_ts >= start_utc (after-start only).  quote age = T - batch_last_ts.
`next_batch_in_s` (first batch after T) is diagnostic only and must never be used for scoring (look-ahead).
Only snapshots older than --settle-min minutes are joined (so late-ingested quotes are in the DB).
The join does not select on outcomes or on edge.
"""
from __future__ import annotations
import argparse, json, sqlite3, sys, time
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
MASTER = Path("/workspace/master-betting/data/master.db")
MARKETS = ("ML", "SPREAD", "TOTAL")
JOIN_VERSION = "join_v1"
FRESH_S = 180          # a snapshot counts as "joined fresh" if any market age <= this
BATCH_GAP_S = 3.0


def ro():
    c = sqlite3.connect(f"file:{MASTER}?mode=ro", uri=True, timeout=30)
    c.execute("PRAGMA query_only=ON")
    c.execute("PRAGMA busy_timeout=8000")
    return c


def pt(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(timezone.utc)


def batches_for(c, event_id: str, start_iso: str) -> dict:
    lo = (pt(start_iso) - timedelta(minutes=1)).strftime("%Y-%m-%dT%H:%M:%S")
    out = {}
    rows = c.execute(
        "select market, fetched_at, count(*) from quotes where event_id=? and book='Kalshi' "
        "and market in ('ML','SPREAD','TOTAL') and fetched_at>=? group by market, fetched_at order by market, fetched_at",
        (event_id, lo)).fetchall()
    per = defaultdict(list)
    for m, f, n in rows:
        per[m].append((pt(f), n))
    for m, lst in per.items():
        bs = []
        for t, n in lst:
            if bs and (t - bs[-1]["last"]).total_seconds() <= BATCH_GAP_S:
                bs[-1]["last"], bs[-1]["n"] = t, bs[-1]["n"] + n
            else:
                bs.append({"first": t, "last": t, "n": n})
        out[m] = bs
    return out


def join_row(r: dict, bat: dict | None, start: datetime | None) -> dict:
    T = pt(r["fetched_at"])
    j = {"snap_id": r["snap_id"], "event_id": r["event_id"], "league": r["league"], "fetched_at": r["fetched_at"],
         "join_version": JOIN_VERSION, "is_final": r.get("is_final"), "status": r.get("status"),
         "markets": {}, "any_fresh": False}
    if bat is None:
        j["join_status"] = "no_kalshi_source_in_master_db"
        return j
    j["join_status"] = "ok" if bat else "no_post_start_quotes"
    for m in MARKETS:
        lst = bat.get(m, [])
        prev = [b for b in lst if b["last"] <= T and (start is None or b["last"] >= start)]
        nxt = [b for b in lst if b["first"] > T]
        if prev:
            b = prev[-1]
            age = round((T - b["last"]).total_seconds(), 1)
            j["markets"][m] = {"batch_ts": b["last"].isoformat(timespec="milliseconds").replace("+00:00", "Z"),
                               "age_s": age, "n_rows": b["n"],
                               "next_batch_in_s_DIAGNOSTIC_ONLY": round((nxt[0]["first"] - T).total_seconds(), 1) if nxt else None}
            if age <= FRESH_S:
                j["any_fresh"] = True
        else:
            j["markets"][m] = None
    return j


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--settle-min", type=float, default=12.0)
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--dates", default="", help="comma list YYYY-MM-DD (PT file dates); default all capture files")
    a = ap.parse_args()
    files = sorted(HERE.glob("20??-??-??.jsonl"))
    if a.dates:
        want = set(a.dates.split(","))
        files = [f for f in files if f.stem in want]
    c = ro()
    cutoff = datetime.now(timezone.utc) - timedelta(minutes=a.settle_min)
    wrote = 0
    cache: dict = {}
    for f in files:
        outp = HERE / "joined" / f.name
        done = set()
        if outp.exists():
            for ln in open(outp, encoding="utf-8"):
                try:
                    done.add(json.loads(ln)["snap_id"])
                except Exception:  # noqa: BLE001
                    pass
        new = []
        for ln in open(f, encoding="utf-8"):
            try:
                r = json.loads(ln)
            except ValueError:
                continue
            if r["snap_id"] in done or r.get("status") == "pre" or pt(r["fetched_at"]) > cutoff:
                continue
            if r["league"] == "ncaab":
                new.append(join_row(r, None, None))
                continue
            key = r["event_id"]
            if key not in cache:
                ev = c.execute("select start_utc from events where event_id=?", (key,)).fetchone()
                start_iso = (ev[0] if ev and ev[0] else r["start_utc"]) or "1970-01-01T00:00:00Z"
                cache[key] = (batches_for(c, key, start_iso), pt(start_iso))
            bat, start = cache[key]
            new.append(join_row(r, bat, start))
        if new:
            with open(outp, "a", encoding="utf-8") as g:
                for j in new:
                    g.write(json.dumps(j, separators=(",", ":")) + "\n")
            wrote += len(new)
    print(f"joined rows written: {wrote}")
    if a.report:
        report(files)
    return 0


def report(files) -> None:
    games = defaultdict(lambda: {"snaps": 0, "fresh": 0, "final": False, "league": None, "summary_ok": 0,
                                 "mkts_fresh": set(), "min_age": None})
    for f in files:
        sj = {}
        jp = HERE / "joined" / f.name
        if jp.exists():
            for ln in open(jp, encoding="utf-8"):
                j = json.loads(ln)
                sj[j["snap_id"]] = j
        for ln in open(f, encoding="utf-8"):
            r = json.loads(ln)
            g = games[r["event_id"]]
            g["league"] = r["league"]; g["short"] = r["short"]
            if r.get("status") != "pre":
                g["snaps"] += 1
            g["final"] |= bool(r.get("is_final"))
            g["summary_ok"] += 1 if r.get("summary_ok") else 0
            j = sj.get(r["snap_id"])
            if j and j["any_fresh"]:
                g["fresh"] += 1
                for m, v in j["markets"].items():
                    if v and v["age_s"] <= FRESH_S:
                        g["mkts_fresh"].add(m)
                        g["min_age"] = v["age_s"] if g["min_age"] is None else min(g["min_age"], v["age_s"])
    out = {"as_of": datetime.now(timezone.utc).isoformat(), "fresh_age_s": FRESH_S, "by_league": {}, "games": {}}
    for eid, g in games.items():
        gj = g["fresh"] > 0 and g["final"] and g["league"] != "ncaab"
        out["games"][eid] = {"league": g["league"], "short": g["short"], "snapshots": g["snaps"], "fresh_joined_snaps": g["fresh"],
                             "final_row": g["final"], "markets_fresh": sorted(g["mkts_fresh"]), "min_age_s": g["min_age"], "game_joined": gj}
        bl = out["by_league"].setdefault(g["league"], {"games_seen": 0, "games_joined": 0})
        bl["games_seen"] += 1; bl["games_joined"] += int(gj)
    (HERE / "joined").mkdir(exist_ok=True)
    (HERE / "joined" / "coverage_latest.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out["by_league"]))
    print("GATE (Dec 15): game_joined = >=1 snapshot with a post-start Kalshi ML/SPREAD/TOTAL quote batch age <= "
          f"{FRESH_S}s AND a final row logged (NBA/NFL/NHL). games_joined total = "
          f"{sum(v['games_joined'] for v in out['by_league'].values())}")


if __name__ == "__main__":
    sys.exit(main())
