#!/usr/bin/env python3
"""GB-209: News-latency trigger SHADOW loop (24/7, NEVER places bets, never hands legs to a placer).

Pipeline per cycle (default 120 s):
  1. News: poll ESPN NBA/NHL injury feeds (timestamped 'date' + our first_seen) and read
     data/edge_watch/news_watch.db (read-only) -> detect NEW transitions to OUT/Doubtful.
  2. Board: latest Kalshi listener bronze market_snapshot (live asks) joined to the prewarm pool
     (model_p, player, start time).
  3. Candidates: teammate player-prop legs (NBA *PROT props) on the shocked team, pregame only,
     excluding the injured player; blind KXNBASPREAD fades are hard-blocked.
  4. Gates (all intact): 0.85 <= side ask <= 0.95, then research.live_snipe.mandatory_model_gate.gate_legs
     (model_p >= 0.85 floor, model_p >= ask, side-first, injuries, freshness) with promoted models.
  5. Log every fire: leg, model_p / recal_p, side ask at fire, then side ask +15/+30/+60 min.
  6. Forward grading after settlement (Kalshi lifecycle 'determined' result): hit/miss, fee, CLV.
  7. Daily (>= 06:15 PT) grading of NHL totals + NCAAB spreads shadow log.

Writes only under research/main_line_75/news_shadow/. Lean: duckdb memory_limit 512MB, threads 2.
"""
from __future__ import annotations

import argparse, glob, json, math, os, sqlite3, sys, time, traceback, urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

REPO = Path("/workspace/master-betting")
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

OUT = REPO / "research/main_line_75/news_shadow"
OUT.mkdir(parents=True, exist_ok=True)
STATE = OUT / "state.json"
FIRES = OUT / "fires.jsonl"
EVENTS = OUT / "news_events.jsonl"
STATUS = OUT / "status.json"
GRADES = OUT / "daily_grades.jsonl"
BLOCKED = OUT / "blocked.jsonl"
BRONZE = REPO / "data/lake/layer=bronze/source=kalshi_listener"
POOLS = [REPO / "data/prewarm_pool/latest_pool.json", REPO / "data/prewarm_pool/ncaab_team_legs_separate.json"]
NW_DB = f"file:{REPO / 'data/edge_watch/news_watch.db'}?mode=ro"
SHADOW_R4 = REPO / "research/main_line_75/shadow_log_r4.jsonl"
PT = ZoneInfo("America/Los_Angeles")
from research.live_snipe.mandatory_model_gate import DEFAULT_FLOOR as FLOOR
MAX_ASK = 0.95
HORIZONS = (15, 30, 60)
PROP_SERIES = ("KXNBAPTSPROT", "KXNBAREBPROT", "KXNBAASTPROT", "KXNBA3PTPROT", "KXNBAPRAPROT")
NBA_ABBR = {
    "Atlanta Hawks":"ATL","Boston Celtics":"BOS","Brooklyn Nets":"BKN","Charlotte Hornets":"CHA",
    "Chicago Bulls":"CHI","Cleveland Cavaliers":"CLE","Dallas Mavericks":"DAL","Denver Nuggets":"DEN",
    "Detroit Pistons":"DET","Golden State Warriors":"GSW","Houston Rockets":"HOU","Indiana Pacers":"IND",
    "LA Clippers":"LAC","Los Angeles Clippers":"LAC","Los Angeles Lakers":"LAL","Memphis Grizzlies":"MEM",
    "Miami Heat":"MIA","Milwaukee Bucks":"MIL","Minnesota Timberwolves":"MIN","New Orleans Pelicans":"NOP",
    "New York Knicks":"NYK","Oklahoma City Thunder":"OKC","Orlando Magic":"ORL","Philadelphia 76ers":"PHI",
    "Phoenix Suns":"PHX","Portland Trail Blazers":"POR","Sacramento Kings":"SAC","San Antonio Spurs":"SAS",
    "Toronto Raptors":"TOR","Utah Jazz":"UTA","Washington Wizards":"WAS",
}


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def iso(d: datetime) -> str:
    return d.astimezone(timezone.utc).isoformat()


def parse_ts(s):
    if not s:
        return None
    try:
        d = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except Exception:
        return None


def load_json(p: Path, default):
    try:
        return json.loads(p.read_text())
    except Exception:
        return default


def save_json(p: Path, obj):
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=1, default=str))
    os.replace(tmp, p)


def append_jsonl(p: Path, rows):
    if not rows:
        return
    with p.open("a") as f:
        for r in rows:
            f.write(json.dumps(r, default=str) + "\n")


def read_jsonl(p: Path):
    if not p.exists():
        return []
    out = []
    for line in p.read_text().splitlines():
        try:
            out.append(json.loads(line))
        except Exception:
            pass
    return out


def is_out(status: str, comment: str = "") -> bool:
    s = (status or "").strip().lower()
    c = (comment or "").lower()
    if s in ("out", "doubtful"):
        return True
    # ESPN often keeps status 'Day-To-Day' while the note says the player is ruled out for a game.
    if s in ("day-to-day", "questionable", "") and ("ruled out" in c or "will not play" in c or " is out for " in c or " out for " in c):
        return True
    return False


# ---------------------------------------------------------------- news
def poll_espn(state: dict) -> list[dict]:
    seen = state.setdefault("espn_status", {})
    seeded = state.get("espn_seeded", False)
    events = []
    t = now_utc()
    for lg, sport in (("nba", "basketball"), ("nhl", "hockey")):
        url = f"https://site.api.espn.com/apis/site/v2/sports/{sport}/{lg}/injuries"
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            j = json.load(urllib.request.urlopen(req, timeout=20))
        except Exception as e:
            state.setdefault("errors", []).append(f"{iso(t)} espn {lg}: {type(e).__name__}")
            state["errors"] = state["errors"][-20:]
            continue
        for team in j.get("injuries", []) or []:
            tname = team.get("displayName") or ""
            for inj in team.get("injuries", []) or []:
                ath = inj.get("athlete") or {}
                player = ath.get("displayName") or ""
                if not player:
                    continue
                st = str(inj.get("status") or "")
                cm = inj.get("shortComment") or ""
                key = f"{lg}|{tname}|{player}"
                prev = seen.get(key)
                cur_out = is_out(st, cm)
                seen[key] = {"status": st, "out": cur_out}
                if not seeded or prev is None:
                    continue
                prev_out = prev.get("out", False) if isinstance(prev, dict) else is_out(str(prev))
                prev_st = prev.get("status") if isinstance(prev, dict) else str(prev)
                if cur_out and not prev_out:
                    events.append({
                        "source": f"espn_{lg}_injuries", "sport": lg, "team": tname,
                        "team_abbr": NBA_ABBR.get(tname, "") if lg == "nba" else "",
                        "player": player, "prev_status": prev_st, "status": st,
                        "espn_date": inj.get("date"), "first_seen": iso(t),
                        "comment": (inj.get("shortComment") or "")[:160],
                    })
    state["espn_seeded"] = True
    return events


def poll_newswatch(state: dict) -> list[dict]:
    events = []
    try:
        con = sqlite3.connect(NW_DB, uri=True, timeout=5)
        last = int(state.get("nw_last_id", 0))
        mx = con.execute("SELECT COALESCE(MAX(id),0) FROM news").fetchone()[0]
        if last == 0:
            state["nw_last_id"] = int(mx)
            con.close()
            return []
        rows = con.execute(
            "SELECT id, sport, team, player, status, prev_status, espn_date, short_comment, first_seen "
            "FROM news WHERE id > ? ORDER BY id", (last,)).fetchall()
        con.close()
    except Exception as e:
        state.setdefault("errors", []).append(f"{iso(now_utc())} newswatch: {type(e).__name__}")
        return []
    for r in rows:
        state["nw_last_id"] = max(int(state.get("nw_last_id", 0)), int(r[0]))
        if is_out(r[4] or "", r[7] or "") and not is_out(r[5] or ""):
            events.append({
                "source": "news_watch", "sport": r[1], "team": r[2],
                "team_abbr": NBA_ABBR.get(r[2], "") if r[1] == "nba" else "",
                "player": r[3], "prev_status": r[5], "status": r[4], "espn_date": r[6],
                "first_seen": r[8], "comment": (r[7] or "")[:160],
            })
    return events


# ---------------------------------------------------------------- board
def duck():
    import duckdb
    con = duckdb.connect()
    con.execute("SET memory_limit='512MB'; SET threads=2;")
    return con


def latest_snapshot() -> dict:
    fs = sorted(glob.glob(str(BRONZE / "stream=market_snapshot/**/*.zst"), recursive=True))[-3:]
    if not fs:
        return {}
    con = duck()
    rows = con.execute(
        "SELECT ticker, series, yes_ask, no_ask, status, snap_ms FROM read_json_auto(?, union_by_name=true, format='newline_delimited') "
        "WHERE series IN ('KXNBAPTSPROT','KXNBAREBPROT','KXNBAASTPROT','KXNBA3PTPROT','KXNBAPRAPROT','KXNHLTOTAL','KXNCAAMBSPREAD') "
        "QUALIFY ROW_NUMBER() OVER (PARTITION BY ticker ORDER BY snap_ms DESC) = 1", [fs]).fetchall()
    con.close()
    return {r[0]: {"series": r[1], "yes_ask": r[2], "no_ask": r[3], "status": r[4], "snap_ms": r[5]} for r in rows}


def load_pool() -> dict:
    legs = {}
    for p in POOLS:
        o = load_json(p, None)
        arr = o.get("legs", o) if isinstance(o, dict) else o
        if isinstance(arr, list):
            for l in arr:
                tk = l.get("ticker")
                if tk:
                    legs[(tk, str(l.get("side") or "yes").lower())] = l
    return legs


def side_ask(snap: dict, side: str):
    v = snap.get("yes_ask") if side == "yes" else snap.get("no_ask")
    try:
        return float(v) if v is not None else None
    except Exception:
        return None


def leg_team_from_ticker(tk: str) -> str:
    parts = tk.split("-")
    return parts[2][:len(parts[2])] if len(parts) >= 3 else ""


# ---------------------------------------------------------------- fires
def evaluate_shocks(shocks: list[dict], fires: list[dict]) -> list[dict]:
    nba = [s for s in shocks if s.get("sport") == "nba" and s.get("team_abbr")]
    if not nba:
        return []
    snap = latest_snapshot()
    pool = load_pool()
    t = now_utc()
    fired = {(f["ticker"], f["side"]) for f in fires}
    cands, meta = [], {}
    for (tk, side), leg in pool.items():
        if not tk.startswith(PROP_SERIES) or tk.startswith("KXNBASPREAD"):
            continue
        parts = tk.split("-")
        gk = parts[1][7:] if len(parts) > 1 else ""
        pseg = parts[2] if len(parts) > 2 else ""
        shock = next((s for s in nba if s["team_abbr"] in gk and pseg.startswith(s["team_abbr"])), None)
        if not shock:
            continue
        if str(leg.get("player") or "").strip().lower() == str(shock["player"]).strip().lower():
            continue
        start = parse_ts(leg.get("game_tip_utc") or leg.get("start_utc"))
        if start and start <= t:
            continue
        s = snap.get(tk)
        ask = side_ask(s, side) if s else None
        if ask is None:
            ask = leg.get("side_ask")
        if ask is None or not (FLOOR <= float(ask) <= MAX_ASK):
            continue
        if (tk, side) in fired:
            continue
        c = dict(leg)
        c["side_ask"] = float(ask)
        if side == "yes":
            c["yes_ask"] = float(ask)
        else:
            c["no_ask"] = float(ask)
        cands.append(c)
        meta[(tk, side)] = (shock, float(ask), start)
    if not cands:
        return []
    from research.live_snipe import mandatory_model_gate as mmg
    g = mmg.gate_legs(cands, floor=FLOOR, path="news_latency_shadow", log=False)
    kept = g.get("kept", []) if isinstance(g, dict) else []
    kept_keys = {(l.get("ticker"), str(l.get("side") or "yes").lower()) for l in kept}
    blocked = []
    for v in (g.get("rejected", []) if isinstance(g, dict) else []):
        k = (v.get("ticker"), str(v.get("side") or "yes").lower())
        if k in kept_keys:
            continue
        shock = meta.get(k, (None,))[0]
        blocked.append({"logged_at": iso(t), "ticker": k[0], "side": k[1], "reasons": v.get("reasons"),
                        "shock_player": shock.get("player") if shock else None})
    if blocked:
        prev = {(b.get("ticker"), b.get("side"), b.get("shock_player")) for b in read_jsonl(BLOCKED)[-2000:]}
        append_jsonl(BLOCKED, [b for b in blocked if (b["ticker"], b["side"], b["shock_player"]) not in prev])
    out = []
    for l in kept:
        tk, side = l.get("ticker"), str(l.get("side") or "yes").lower()
        shock, ask, start = meta.get((tk, side), (None, None, None))
        mg = l.get("model_gate") or {}
        out.append({
            "fire_id": f"{tk}|{side}|{iso(t)}", "mode": "SHADOW_NO_PLACEMENT",
            "fire_ts": iso(t), "ticker": tk, "side": side, "player": l.get("player"),
            "series": tk.split("-")[0], "ask_at_fire": ask,
            "model_p": mg.get("model_p", l.get("model_p")), "recal_p": mg.get("recal_p"),
            "model_source": l.get("model_source"), "start_utc": iso(start) if start else None,
            "shock": {k: shock.get(k) for k in ("source", "team", "team_abbr", "player", "prev_status", "status", "first_seen", "espn_date")} if shock else None,
            "gates": {"floor_87": True, "ask_cap_95": True, "model_gate": True, "side_first": True},
            "ask_15m": None, "ask_30m": None, "ask_60m": None, "close_ask": None,
            "result": None, "hit": None, "graded_at": None,
        })
    return out


def quote_at(ticker: str, side: str, target: datetime, tol_min: float = 12.0):
    """Side ask from bronze ticker stream nearest to target (within +/- tol)."""
    ms = int(target.timestamp() * 1000)
    hours = {(target + timedelta(hours=h)).astimezone(timezone.utc) for h in (-1, 0, 1)}
    fs = []
    for h in hours:
        fs += glob.glob(str(BRONZE / f"stream=ticker/date={h:%Y-%m-%d}/hour={h:%H}/*.zst"))
    if not fs:
        return None
    try:
        con = duck()
        r = con.execute(
            "SELECT yes_bid, yes_ask, recv_ms FROM read_json_auto(?, union_by_name=true, format='newline_delimited') "
            "WHERE ticker = ? AND ABS(recv_ms - ?) <= ? ORDER BY ABS(recv_ms - ?) LIMIT 1",
            [sorted(fs), ticker, ms, int(tol_min * 60000), ms]).fetchone()
        con.close()
    except Exception:
        return None
    if not r:
        return None
    yb, ya = r[0], r[1]
    if side == "yes":
        return float(ya) if ya is not None else None
    return round(1.0 - float(yb), 4) if yb is not None else None


def update_horizons(fires: list[dict]) -> bool:
    t = now_utc()
    changed = False
    for f in fires:
        ft = parse_ts(f["fire_ts"])
        start = parse_ts(f.get("start_utc"))
        for h in HORIZONS:
            k = f"ask_{h}m"
            if f.get(k) is None and not f.get(k + "_done") and t >= ft + timedelta(minutes=h + 3):
                tgt = ft + timedelta(minutes=h)
                if start and tgt >= start:
                    f[k + "_done"] = "after_start"
                else:
                    f[k] = quote_at(f["ticker"], f["side"], tgt)
                    f[k + "_done"] = True
                changed = True
        if f.get("close_ask") is None and not f.get("close_done") and start and t >= start + timedelta(minutes=3):
            f["close_ask"] = quote_at(f["ticker"], f["side"], start - timedelta(minutes=1), tol_min=30)
            f["close_done"] = True
            changed = True
    return changed


def results_map(tickers: set) -> dict:
    if not tickers:
        return {}
    fs = sorted(glob.glob(str(BRONZE / "stream=lifecycle/**/*.zst"), recursive=True))
    if not fs:
        return {}
    con = duck()
    rows = con.execute(
        "SELECT market_ticker, result FROM read_json_auto(?, union_by_name=true, format='newline_delimited') "
        "WHERE result IN ('yes','no')", [fs]).fetchall()
    con.close()
    return {r[0]: r[1] for r in rows if r[0] in tickers}


def fee(p: float) -> float:
    return math.ceil(0.07 * p * (1 - p) * 100 - 1e-9) / 100.0


def grade_fires(fires: list[dict]) -> bool:
    pend = [f for f in fires if f.get("result") is None]
    res = results_map({f["ticker"] for f in pend})
    changed = False
    for f in pend:
        r = res.get(f["ticker"])
        if r is None:
            continue
        f["result"] = r
        f["hit"] = int((r == "yes") == (f["side"] == "yes"))
        a = f.get("ask_at_fire")
        f["fee"] = fee(a) if a is not None else None
        f["pnl_per_contract"] = round((1.0 if f["hit"] else 0.0) - a - (f["fee"] or 0), 4) if a is not None else None
        f["clv"] = round(f["close_ask"] - a, 4) if (f.get("close_ask") is not None and a is not None) else None
        f["graded_at"] = iso(now_utc())
        changed = True
    return changed


def wilson_low(k: int, n: int, z: float = 1.645) -> float:
    if n == 0:
        return 0.0
    ph = k / n
    d = 1 + z * z / n
    c = ph + z * z / (2 * n)
    m = z * math.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n))
    return (c - m) / d


def promotion_status(fires: list[dict]) -> dict:
    g = [f for f in fires if f.get("hit") is not None and f.get("ask_at_fire") is not None]
    n = len(g)
    k = sum(f["hit"] for f in g)
    be = sum(f["ask_at_fire"] + (f.get("fee") or 0) for f in g) / n if n else None
    clvs = [f["clv"] for f in g if f.get("clv") is not None]
    mclv = sum(clvs) / len(clvs) if clvs else None
    lb = wilson_low(k, n) if n else None
    ok = bool(n >= 60 and be is not None and lb is not None and lb > be and mclv is not None and mclv > 0)
    return {"graded_fires": n, "hits": k, "hit_rate": round(k / n, 4) if n else None,
            "breakeven_ask_plus_fee": round(be, 4) if be is not None else None,
            "wilson95_one_sided_low": round(lb, 4) if lb is not None else None,
            "mean_clv": round(mclv, 4) if mclv is not None else None, "n_clv": len(clvs),
            "rule": "N>=60 graded fires AND wilson_low(hit_rate) > mean(ask+fee) AND mean CLV > 0",
            "promote_to_live": ok}


# ---------------------------------------------------------------- daily shadow grading (NHL totals, NCAAB spreads)
def daily_shadow_grade(state: dict) -> dict | None:
    t_pt = now_utc().astimezone(PT)
    day = t_pt.strftime("%Y-%m-%d")
    if t_pt.hour < 6 or (t_pt.hour == 6 and t_pt.minute < 15) or state.get("last_daily_grade") == day:
        return None
    rows = read_jsonl(SHADOW_R4)
    res = results_map({r.get("ticker") for r in rows})
    summ = {}
    for r in rows:
        m = r.get("shadow_model")
        out = res.get(r.get("ticker"))
        if out is None:
            continue
        side = str(r.get("side") or "yes").lower()
        hit = int((out == "yes") == (side == "yes"))
        s = summ.setdefault(m, {"graded": 0, "hits": 0, "sum_shadow_p": 0.0, "sum_ask": 0.0})
        s["graded"] += 1
        s["hits"] += hit
        s["sum_shadow_p"] += float(r.get("shadow_p") or 0)
        s["sum_ask"] += float(r.get("ask") or 0)
    for m, s in summ.items():
        s["hit_rate"] = round(s["hits"] / s["graded"], 4) if s["graded"] else None
        s["avg_shadow_p"] = round(s.pop("sum_shadow_p") / s["graded"], 4) if s["graded"] else None
        s["avg_ask"] = round(s.pop("sum_ask") / s["graded"], 4) if s["graded"] else None
    rec = {"graded_day_pt": day, "graded_at": iso(now_utc()), "shadow_rows": len(rows), "by_model": summ,
           "fires_promotion": promotion_status(read_jsonl(FIRES))}
    append_jsonl(GRADES, [rec])
    state["last_daily_grade"] = day
    return rec


# ---------------------------------------------------------------- loop
def cycle(state: dict) -> dict:
    shocks = poll_espn(state) + poll_newswatch(state)
    # de-dup same player across sources within the cycle
    uniq, seen = [], set()
    for s in shocks:
        k = (s.get("team"), s.get("player"))
        if k not in seen:
            seen.add(k)
            uniq.append(s)
    append_jsonl(EVENTS, [dict(s, logged_at=iso(now_utc())) for s in uniq])
    pend = state.setdefault("active_shocks", [])
    pend += uniq
    cutoff = now_utc() - timedelta(hours=6)
    pend = [s for s in pend if (parse_ts(s.get("first_seen")) or now_utc()) >= cutoff]
    state["active_shocks"] = pend

    fires = read_jsonl(FIRES)
    new = evaluate_shocks(pend, fires) if pend else []
    if new:
        append_jsonl(FIRES, new)
        fires += new
    changed = update_horizons(fires)
    changed = grade_fires(fires) or changed
    if changed:
        tmp = FIRES.with_suffix(".tmp")
        tmp.write_text("".join(json.dumps(f, default=str) + "\n" for f in fires))
        os.replace(tmp, FIRES)
    daily = daily_shadow_grade(state)
    save_json(STATE, state)
    st = {"mode": "SHADOW_NO_PLACEMENT", "updated_at": iso(now_utc()), "pid": os.getpid(),
          "cycles": state.get("cycles", 0) + 1, "new_shocks": len(uniq), "active_shocks": len(pend),
          "new_fires": len(new), "total_fires": len(fires), "promotion": promotion_status(fires),
          "daily_grade": daily, "errors": state.get("errors", [])[-5:]}
    state["cycles"] = st["cycles"]
    save_json(STATE, state)
    save_json(STATUS, st)
    return st


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--loop", action="store_true")
    ap.add_argument("--interval", type=int, default=120)
    ap.add_argument("--once", action="store_true")
    a = ap.parse_args()
    state = load_json(STATE, {})
    while True:
        try:
            st = cycle(state)
            print(json.dumps({k: st[k] for k in ("updated_at", "cycles", "new_shocks", "active_shocks", "new_fires", "total_fires")}), flush=True)
        except Exception:
            print(iso(now_utc()), "cycle error:", traceback.format_exc()[-800:], flush=True)
        if not a.loop or a.once:
            break
        time.sleep(max(30, a.interval))


if __name__ == "__main__":
    main()
