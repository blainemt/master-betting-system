#!/usr/bin/env python3
"""In-game state logger (paper only). Public ESPN endpoints only.

Spec: research/live_game/CAPTURE_SPEC.md. Writes append-only, timestamped game-state rows to
research/live_game/capture/YYYY-MM-DD.jsonl (PT date of the fetch).  It NEVER calls Kalshi and never
touches master.db / snapshots.db / the recorder.  Kalshi prices are joined later, read-only from
master.db `quotes`, by join_quotes.py (as-of join, quote age recorded).

Cadence: 45 s while any tracked game is live (or starts within 20 min); 300 s idle (scoreboards only).
Polite: global minimum gap between HTTP requests, summary calls capped per cycle, 429 => long backoff.
Restartable / idempotent: flock on capture.lock, pidfile, and finals are de-duplicated from existing files.
"""
from __future__ import annotations

import argparse, fcntl, json, os, re, signal, sys, time, urllib.request, urllib.error
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
PT = ZoneInfo("America/Los_Angeles")
ET = ZoneInfo("America/New_York")
UTC = timezone.utc
UA = "Mozilla/5.0 (compatible; master-betting-paper-research)"
SB = "https://site.api.espn.com/apis/site/v2/sports/{p}/scoreboard"
SUM = "https://site.api.espn.com/apis/site/v2/sports/{p}/summary?event={e}"
LEAGUES = {
    "nba": ("basketball/nba", {}),
    "nfl": ("football/nfl", {}),
    "nhl": ("hockey/nhl", {}),
    "ncaab": ("basketball/mens-college-basketball", {"groups": "50", "limit": "400"}),
}
SUMMARY_LEAGUES = {"nba", "nfl", "nhl"}  # ncaab = scoreboard-only rows (documented limit)
MIN_GAP = 0.6           # s between any two HTTP requests
MAX_SUMMARY_PER_CYCLE = 24
ACTIVE_SLEEP = 45
IDLE_SLEEP = 300
PRE_WINDOW_MIN = 20
SCHEMA = "live_state_v1"
INJ_RE = re.compile(r"injur|ejected|ejection|leaves the game|limp|helped off|carried off|concussion", re.I)

_last_req = 0.0
_backoff_until = 0.0
STOP = False


def now_utc() -> datetime:
    return datetime.now(UTC)


def iso(dt: datetime) -> str:
    return dt.isoformat(timespec="milliseconds").replace("+00:00", "Z")


def log(msg: str) -> None:
    print(f"{now_utc().astimezone(PT):%Y-%m-%d %H:%M:%S} PT {msg}", flush=True)


def http_json(url: str, timeout: int = 25):
    """GET JSON politely. Returns (obj, err)."""
    global _last_req, _backoff_until
    wait = _backoff_until - time.time()
    if wait > 0:
        return None, f"backoff {wait:.0f}s"
    gap = MIN_GAP - (time.time() - _last_req)
    if gap > 0:
        time.sleep(gap)
    _last_req = time.time()
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8", "replace")), None
    except urllib.error.HTTPError as e:
        if e.code in (429, 503):
            _backoff_until = time.time() + 180
        return None, f"http {e.code}"
    except Exception as e:  # noqa: BLE001
        return None, f"{type(e).__name__}: {e}"[:160]


def clock_sec(disp) -> float | None:
    if disp is None:
        return None
    s = str(disp).strip()
    if not s:
        return None
    try:
        if ":" in s:
            parts = s.split(":")
            return int(parts[0]) * 60 + float(parts[1]) if len(parts) == 2 else None
        return float(s)  # NBA shows "52.5" seconds under a minute
    except ValueError:
        return None


def seconds_remaining(league: str, period: int | None, clk: float | None) -> float | None:
    """Regulation seconds remaining (OT: seconds left in the OT period)."""
    if period is None or clk is None:
        return None
    plen = {"nba": (4, 720), "nfl": (4, 900), "nhl": (3, 1200), "ncaab": (2, 1200)}[league]
    n, length = plen
    if period <= n:
        return (n - period) * length + clk
    return clk


def scoreboard_events(league: str, date_str: str) -> tuple[list, str | None]:
    path, extra = LEAGUES[league]
    q = "&".join(f"{k}={v}" for k, v in {"dates": date_str, **extra}.items())
    d, err = http_json(SB.format(p=path) + "?" + q)
    if d is None:
        return [], err
    out = []
    for e in d.get("events", []):
        try:
            comp = e["competitions"][0]
            st = e["status"]
            cs = {c["homeAway"]: c for c in comp["competitors"]}
            out.append({
                "league": league, "event_id": str(e["id"]), "start_utc": e.get("date"),
                "short": e.get("shortName"), "state": st["type"]["state"], "detail": st["type"].get("detail"),
                "period": st.get("period"), "clock_disp": st.get("displayClock"),
                "home": cs["home"]["team"].get("displayName"), "away": cs["away"]["team"].get("displayName"),
                "home_abbr": cs["home"]["team"].get("abbreviation"), "away_abbr": cs["away"]["team"].get("abbreviation"),
                "home_score": int(cs["home"].get("score") or 0), "away_score": int(cs["away"].get("score") or 0),
                "situation": comp.get("situation"),
                "neutral": comp.get("neutralSite"),
            })
        except Exception:  # noqa: BLE001
            continue
    return out, None


def play_period(p) -> int | None:
    pr = p.get("period") or {}
    return pr.get("number") if isinstance(pr, dict) else None


def parse_summary(league: str, sd: dict, ev: dict) -> dict:
    """Rich state from an ESPN summary payload. Everything here is derived, nothing invented."""
    out: dict = {}
    plays = sd.get("plays") or []
    out["n_plays"] = len(plays)
    comp = (sd.get("header", {}).get("competitions") or [{}])[0]
    id2side = {}
    for c in comp.get("competitors", []):
        id2side[str(c.get("id"))] = c.get("homeAway")
    last = None
    for p in plays:
        if p.get("wallclock"):
            if last is None or p["wallclock"] >= last["wallclock"]:
                last = p
    if last is None and plays:
        last = plays[-1]
    if last:
        per = play_period(last)
        cs = clock_sec((last.get("clock") or {}).get("displayValue"))
        out["pbp_period"] = per
        out["pbp_clock"] = (last.get("clock") or {}).get("displayValue")
        out["pbp_clock_sec"] = cs
        out["pbp_home_score"] = last.get("homeScore")
        out["pbp_away_score"] = last.get("awayScore")
        out["last_play_wallclock"] = last.get("wallclock")
        out["last_play_type"] = (last.get("type") or {}).get("text")
        out["last_play_text"] = (last.get("text") or "")[:120]
    wp = sd.get("winprobability") or []
    if wp:
        out["espn_wp_home"] = wp[-1].get("homeWinPercentage")
    odds = sd.get("odds") or []
    if odds:
        o = odds[0]
        out["espn_odds"] = {"provider": (o.get("provider") or {}).get("name"), "details": o.get("details"),
                            "over_under": o.get("overUnder"), "spread": o.get("spread")}
    if league == "nba":
        fouls = {"home": {}, "away": {}}
        tech = {"home": 0, "away": 0}
        inj = []
        for p in plays:
            t = ((p.get("type") or {}).get("text") or "")
            txt = p.get("text") or ""
            side = id2side.get(str((p.get("team") or {}).get("id")))
            per = play_period(p)
            tl = t.lower()
            if side and per and "foul" in tl and "turnover" not in tl:
                if "technical" in tl or "flagrant" in tl:
                    tech[side] += 1
                else:
                    fouls[side][per] = fouls[side].get(per, 0) + 1
            if INJ_RE.search(txt) or INJ_RE.search(t):
                inj.append({"seq": p.get("sequenceNumber"), "period": per,
                            "clock": (p.get("clock") or {}).get("displayValue"), "text": txt[:100]})
        cur = out.get("pbp_period")
        out["team_fouls_by_period"] = {s: {str(k): v for k, v in fouls[s].items()} for s in fouls}
        out["team_fouls_cur_period"] = {s: fouls[s].get(cur, 0) for s in fouls} if cur else None
        # ESTIMATE: opponent is in the penalty when the other side has >=5 fouls this period
        # (ignores the NBA last-2-minutes rule); raw counts above are the source of truth.
        if cur:
            out["penalty_est"] = {"home": fouls["away"].get(cur, 0) >= 5, "away": fouls["home"].get(cur, 0) >= 5,
                                  "note": "est: opp period fouls>=5; ignores last-2-min rule"}
        out["tech_flag_fouls_pbp"] = tech
        out["injury_ejection_play_flags"] = inj[-6:]
        out["n_injury_ejection_play_flags"] = len(inj)
        # team box + possession estimate: poss = FGA + 0.44*FTA - OREB + TOV
        box = {}
        for t in (sd.get("boxscore") or {}).get("teams", []):
            side = t.get("homeAway") or id2side.get(str((t.get("team") or {}).get("id")))
            st = {s.get("name"): s.get("displayValue") for s in t.get("statistics", [])}

            def num(k, _st=st):
                try:
                    return float(_st.get(k))
                except (TypeError, ValueError):
                    return None
            fg = (st.get("fieldGoalsMade-fieldGoalsAttempted") or "").split("-")
            ft = (st.get("freeThrowsMade-freeThrowsAttempted") or "").split("-")
            try:
                fga, fta = float(fg[1]), float(ft[1])
            except (IndexError, ValueError):
                fga = fta = None
            orb, tov = num("offensiveRebounds"), num("totalTurnovers")
            poss = None if None in (fga, fta, orb, tov) else round(fga + 0.44 * fta - orb + tov, 1)
            box[side] = {"fouls": num("fouls"), "tech": num("totalTechnicalFouls"), "flagrant": num("flagrantFouls"),
                         "fga": fga, "fta": fta, "oreb": orb, "tov": tov, "poss_est": poss}
        out["box"] = box
        out["poss_est_total"] = round(sum(b["poss_est"] for b in box.values() if b.get("poss_est") is not None), 1) if box else None
        out["injuries_listed_out"] = {}
        for t in sd.get("injuries") or []:
            side = id2side.get(str((t.get("team") or {}).get("id")))
            out["injuries_listed_out"][side or str((t.get("team") or {}).get("abbreviation"))] = sum(
                1 for i in t.get("injuries", []) if (i.get("status") or "").lower() == "out")
    if league == "nfl":
        sit = sd.get("situation") or (sd.get("drives") or {}).get("current")
        if isinstance(sit, dict):
            out["nfl_situation"] = {k: sit.get(k) for k in ("down", "distance", "yardLine", "possession",
                                                                "isRedZone", "homeTimeouts", "awayTimeouts",
                                                                "possessionText", "downDistanceText") if k in sit}
    return out


def build_row(league: str, ev: dict, sd: dict | None, fetched_at: datetime, is_final: bool, err: str | None) -> dict:
    row = {
        "schema": SCHEMA, "snap_id": f"{ev['event_id']}|{iso(fetched_at)}", "fetched_at": iso(fetched_at),
        "league": league, "event_id": ev["event_id"], "start_utc": ev["start_utc"], "short": ev["short"],
        "home": ev["home"], "away": ev["away"], "home_abbr": ev["home_abbr"], "away_abbr": ev["away_abbr"],
        "status": ev["state"], "status_detail": ev["detail"], "is_final": is_final,
        "sb_period": ev["period"], "sb_clock": ev["clock_disp"],
        "sb_home_score": ev["home_score"], "sb_away_score": ev["away_score"],
        "sb_situation": ev.get("situation") if league == "nfl" else None,
    }
    per, cs = ev["period"], clock_sec(ev["clock_disp"])
    row["period"], row["clock_sec"] = per, cs
    row["sec_remaining"] = seconds_remaining(league, per, cs)
    row["home_score"], row["away_score"] = ev["home_score"], ev["away_score"]
    row["margin_home"] = ev["home_score"] - ev["away_score"]
    row["total"] = ev["home_score"] + ev["away_score"]
    row["summary_ok"] = sd is not None
    if err:
        row["summary_err"] = err
    if sd is not None:
        s = parse_summary(league, sd, ev)
        row.update(s)
        lw = s.get("last_play_wallclock")
        if lw:
            try:
                row["last_play_age_s"] = round((fetched_at - datetime.fromisoformat(lw.replace("Z", "+00:00"))).total_seconds(), 1)
            except ValueError:
                pass
        # score/clock disagreement between scoreboard and PBP is logged, not hidden
        if s.get("pbp_home_score") is not None:
            row["score_mismatch_sb_vs_pbp"] = (s["pbp_home_score"], s["pbp_away_score"]) != (ev["home_score"], ev["away_score"])
    return row


def daily_path(dt: datetime) -> Path:
    return HERE / f"{dt.astimezone(PT):%Y-%m-%d}.jsonl"


def append_row(row: dict, dt: datetime) -> None:
    p = daily_path(dt)
    line = json.dumps(row, separators=(",", ":"), ensure_ascii=False) + "\n"
    fd = os.open(p, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
    try:
        os.write(fd, line.encode("utf-8"))
    finally:
        os.close(fd)


def load_state() -> tuple[set, set]:
    """finals already logged, events seen live (from today's and yesterday's files)."""
    finals, seen = set(), set()
    now = now_utc()
    for d in (now, now - timedelta(days=1)):
        p = daily_path(d)
        if not p.exists():
            continue
        with open(p, "r", encoding="utf-8") as f:
            for ln in f:
                try:
                    r = json.loads(ln)
                except ValueError:
                    continue
                seen.add(r["event_id"])
                if r.get("is_final"):
                    finals.add(r["event_id"])
    return finals, seen


def date_strs() -> list[str]:
    et = now_utc().astimezone(ET)
    ds = [et.strftime("%Y%m%d")]
    if et.hour < 7:
        ds.append((et - timedelta(days=1)).strftime("%Y%m%d"))
    return ds


def cycle(args, finals: set, seen: set, last_live_cycle: dict) -> tuple[bool, dict]:
    """One pass. Returns (any_active, stats)."""
    stats = {"rows": 0, "finals": 0, "sb_err": 0, "sum_err": 0, "live": 0}
    events: dict[tuple, dict] = {}
    for lg in args.leagues:
        for ds in date_strs():
            evs, err = scoreboard_events(lg, ds)
            if err:
                stats["sb_err"] += 1
                log(f"scoreboard {lg} {ds}: {err}")
            for e in evs:
                events[(lg, e["event_id"])] = e
    any_active = False
    n_sum = 0
    now = now_utc()
    for (lg, eid), ev in sorted(events.items(), key=lambda kv: (kv[0][0] != "nba", kv[0][0], kv[0][1])):
        st = ev["state"]
        if st == "pre":
            try:
                start = datetime.fromisoformat(ev["start_utc"].replace("Z", "+00:00"))
                if timedelta(0) <= start - now <= timedelta(minutes=PRE_WINDOW_MIN) or (now - start) > timedelta(0):
                    any_active = True
            except Exception:  # noqa: BLE001
                pass
            continue
        is_final = st == "post"
        if is_final and (eid in finals or eid not in seen):
            continue  # trailing final snapshot only for games we saw live; never re-log
        if st == "in":
            any_active = True
            stats["live"] += 1
        sd, err = None, None
        if lg in SUMMARY_LEAGUES and n_sum < MAX_SUMMARY_PER_CYCLE:
            sd, err = http_json(SUM.format(p=LEAGUES[lg][0], e=eid))
            n_sum += 1
            if err:
                stats["sum_err"] += 1
        fetched = now_utc()  # stamped after the response, i.e. when the state is actually known
        row = build_row(lg, ev, sd, fetched, is_final, err)
        append_row(row, fetched)
        stats["rows"] += 1
        seen.add(eid)
        if is_final:
            finals.add(eid)
            stats["finals"] += 1
    return any_active, stats


def handle(sig, frm):  # noqa: ARG001
    global STOP
    STOP = True


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--leagues", default="nba,ncaab,nfl,nhl")
    ap.add_argument("--once", action="store_true", help="single cycle then exit (testing)")
    ap.add_argument("--pidfile", default=str(HERE / "capture.pid"))
    ap.add_argument("--lock", default=str(HERE / "capture.lock"))
    args = ap.parse_args()
    args.leagues = [x for x in args.leagues.split(",") if x in LEAGUES]
    lockf = open(args.lock, "w")
    try:
        fcntl.flock(lockf, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        print("another capture_ingame.py holds the lock; exiting (idempotent)", flush=True)
        return 0
    Path(args.pidfile).write_text(str(os.getpid()) + "\n")
    signal.signal(signal.SIGTERM, handle)
    signal.signal(signal.SIGINT, handle)
    finals, seen = load_state()
    log(f"start pid={os.getpid()} leagues={args.leagues} finals_known={len(finals)} seen={len(seen)}")
    try:
        while not STOP:
            t0 = time.time()
            try:
                active, stats = cycle(args, finals, seen, {})
            except Exception as e:  # noqa: BLE001
                active, stats = False, {"error": repr(e)[:200]}
                log(f"cycle error {e!r}")
            if stats.get("rows") or stats.get("error"):
                log(f"cycle {stats}")
            if args.once:
                break
            sleep = ACTIVE_SLEEP if active else IDLE_SLEEP
            sleep = max(5, sleep - (time.time() - t0))
            end = time.time() + sleep
            while time.time() < end and not STOP:
                time.sleep(1)
    finally:
        try:
            if Path(args.pidfile).read_text().strip() == str(os.getpid()):
                Path(args.pidfile).unlink()
        except OSError:
            pass
        log("stopped")
    return 0


if __name__ == "__main__":
    sys.exit(main())
