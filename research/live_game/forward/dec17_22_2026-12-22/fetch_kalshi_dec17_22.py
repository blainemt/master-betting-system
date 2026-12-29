#!/usr/bin/env python3
"""Fetch 3 Dec 22 PT ESPN summaries (401910169..401910171) and public Kalshi market lists +
1-min candlesticks for the 42 newly settled NBA games (401910130..401910171, Dec 17-22 2026 PT).

Uses verified batch endpoint GET /trade-api/v2/markets/candlesticks (exact match checked on
KXNBASPREAD-26DEC16WASBOS: 6785/6785 matched, 0 quote mismatches; event candlesticks endpoint
truncates at adjusted_end_ts so we do NOT use it).

Checks data/snapshots.db http_backoff (read-only) before calling Kalshi.
Paces >= 0.6s between HTTP calls, backs off on 429/503.
Never writes to data/raw/, master.db, or snapshots.db. Paper only.
"""
import collections
import gzip
import json
import sqlite3
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
L15 = HERE.parent / "ladder_2026-12-15"
sys.path.insert(0, str(L15))
import evaluate_forward_ladder_multi_v1 as ev  # noqa: E402

H = HERE / "kalshi_hist"
MK = H / "markets"
CD = H / "candles"
SUM = HERE / "espn_summary"
RAW_SUM = ROOT / "data" / "raw" / "nba_v2" / "summary"
for d in (MK, CD, SUM):
    d.mkdir(parents=True, exist_ok=True)

KALSHI_BASE = "https://api.elections.kalshi.com/trade-api/v2"
ESPN_SUM_URL = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event={eid}"
EIDS = [str(i) for i in range(401910130, 401910172)]
ET = ZoneInfo("America/New_York")
PT = ZoneInfo("America/Los_Angeles")
UA = "master-betting-paper-research"
PACE_S = 0.65
stats = collections.Counter()
consec_429 = 0


def check_backoff():
    db = ROOT / "data" / "snapshots.db"
    if not db.exists():
        print("http_backoff: snapshots.db missing, proceeding cautiously", flush=True)
        return
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    rows = con.execute("SELECT * FROM http_backoff").fetchall()
    con.close()
    now_iso = datetime.now(timezone.utc).isoformat()
    for r in rows:
        txt = " ".join(str(x) for x in r)
        if "kalshi" in txt.lower():
            print(f"BLOCKED? http_backoff row: {r} (now={now_iso})", flush=True)
            sys.exit(2)
    print(f"http_backoff OK: {len(rows)} rows, no Kalshi block", flush=True)


def http_get_json(url, timeout=30, max_tries=6):
    global consec_429
    for i in range(max_tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                stats["ok"] += 1
                consec_429 = 0
                body = json.loads(r.read())
                time.sleep(PACE_S)
                return body, 200
        except urllib.error.HTTPError as e:
            stats[f"http_{e.code}"] += 1
            time.sleep(PACE_S)
            if e.code == 404:
                return None, 404
            if e.code == 400:
                return None, 400
            if e.code in (429, 503):
                consec_429 += 1
                wait = min(120, 15 * (i + 1))
                print(f"HTTP {e.code} on {url[:90]}... backing off {wait}s (consec={consec_429})", flush=True)
                if consec_429 >= 6:
                    print("ABORTING: repeated 429/503 responses", flush=True)
                    sys.exit(3)
                time.sleep(wait)
            else:
                time.sleep(3 * (i + 1))
        except Exception as exc:
            stats["err"] += 1
            print(f"ERR on {url[:90]}...: {exc}", flush=True)
            time.sleep(3 * (i + 1))
    stats["failed"] += 1
    return None, -1


def load_summary(eid):
    raw_p = RAW_SUM / f"{eid}.json"
    if raw_p.exists():
        return json.loads(raw_p.read_text()), str(raw_p)
    gz_p = SUM / f"{eid}.json.gz"
    if gz_p.exists():
        return json.loads(gzip.open(gz_p, "rt").read()), str(gz_p)
    url = ESPN_SUM_URL.format(eid=eid)
    d, code = http_get_json(url)
    if d is None:
        raise RuntimeError(f"Failed to fetch ESPN summary {eid}: HTTP {code}")
    with gzip.open(gz_p, "wt") as f:
        json.dump(d, f)
    print(f"Fetched ESPN summary {eid} -> {gz_p.name}", flush=True)
    return d, str(gz_p)


def fetch_batch_candles(tickers, start_ts, end_ts, series):
    """Fetch 1-min candlesticks via batch endpoint; split recursively if HTTP 400."""
    out = {}
    if not tickers:
        return out
    tstr = ",".join(tickers)
    url = f"{KALSHI_BASE}/markets/candlesticks?market_tickers={tstr}&start_ts={int(start_ts)}&end_ts={int(end_ts)}&period_interval=1"
    body, code = http_get_json(url)
    if body is not None:
        for m in body.get("markets", []):
            out[m["market_ticker"]] = m.get("candlesticks", [])
        return out
    if code == 400 and len(tickers) > 1:
        mid = len(tickers) // 2
        out.update(fetch_batch_candles(tickers[:mid], start_ts, end_ts, series))
        out.update(fetch_batch_candles(tickers[mid:], start_ts, end_ts, series))
        return out
    # Single-ticker fallback (narrow window)
    for tk in tickers:
        mid_ts = int((start_ts + end_ts) / 2)
        for s_ts, e_ts in ((start_ts, end_ts), (mid_ts - 7200, end_ts)):
            u2 = f"{KALSHI_BASE}/series/{series}/markets/{tk}/candlesticks?start_ts={int(s_ts)}&end_ts={int(e_ts)}&period_interval=1"
            b2, _ = http_get_json(u2)
            if b2 is not None:
                out[tk] = b2.get("candlesticks", [])
                break
        else:
            stats["single_failed"] += 1
    return out


def event_suffix_candidates(comp):
    dt = datetime.fromisoformat(comp["date"].replace("Z", "+00:00"))
    dt_et = dt.astimezone(ET)
    teams = {x["homeAway"]: x["team"]["abbreviation"] for x in comp["competitors"]}
    ak, hk = ev.kcode(teams["away"]), ev.kcode(teams["home"])
    dstr = dt_et.strftime("%y%b%d").upper()
    cands = [f"{dstr}{ak}{hk}"]
    # Adjacent ET date fallback just in case
    from datetime import timedelta
    for delta in (-1, 1):
        d2 = (dt_et + timedelta(days=delta)).strftime("%y%b%d").upper()
        cands.append(f"{d2}{ak}{hk}")
    return cands, dt_et.strftime("%Y-%m-%d"), dt.astimezone(PT).strftime("%Y-%m-%d"), teams


def main():
    check_backoff()
    manifest = {}
    missing_events = []
    t0 = time.time()

    for idx, eid in enumerate(EIDS, 1):
        s, src = load_summary(eid)
        comp = s["header"]["competitions"][0]
        if not comp.get("status", {}).get("type", {}).get("completed"):
            print(f"SKIP {eid}: not completed ({comp.get('status', {}).get('type', {}).get('name')})", flush=True)
            continue
        g = ev.Game(eid, s)
        tip_ts = datetime.fromisoformat(comp["date"].replace("Z", "+00:00")).timestamp()
        last_ts = g.t[-1]
        # 4h before tip through 30m after last play — covers pregame baseline + full regulation/OT
        start_ts = int(tip_ts - 4 * 3600)
        end_ts = int(last_ts + 1800)

        cands, et_date, pt_date, teams = event_suffix_candidates(comp)
        game_info = {
            "event_id": eid,
            "summary_src": src,
            "start_utc": comp["date"],
            "et_date": et_date,
            "pt_date": pt_date,
            "away": teams["away"],
            "home": teams["home"],
            "away_k": ev.kcode(teams["away"]),
            "home_k": ev.kcode(teams["home"]),
            "final_home_away": list(g.scores),
            "plays": len(g.plays),
            "last_play_utc": datetime.fromtimestamp(last_ts, timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
            "kalshi_events": {},
        }

        chosen_suf = None
        for ser in ("KXNBASPREAD", "KXNBATOTAL", "KXNBAGAME"):
            mf_gz = None
            data = None
            ke = None
            try_sufs = [chosen_suf] if chosen_suf else cands
            for suf in try_sufs:
                ke_try = f"{ser}-{suf}"
                p_gz = MK / f"{ke_try}.json.gz"
                if p_gz.exists():
                    data = json.loads(gzip.open(p_gz, "rt").read())
                    ke = ke_try
                    mf_gz = p_gz
                    chosen_suf = suf
                    break
                body, code = http_get_json(f"{KALSHI_BASE}/events/{ke_try}")
                if body is not None:
                    with gzip.open(p_gz, "wt") as f:
                        json.dump(body, f)
                    data = body
                    ke = ke_try
                    mf_gz = p_gz
                    chosen_suf = suf
                    break
            if data is None:
                missing_events.append(f"{eid}:{ser}:{try_sufs}")
                print(f"MISSING {eid} {ser} tried={try_sufs}", flush=True)
                continue

            game_info["kalshi_events"][ser] = ke
            ms = data.get("markets") or data.get("event", {}).get("markets", [])
            to_fetch = []
            for m in ms:
                tk = m["ticker"]
                cp = CD / f"{tk}.json"
                if not cp.exists():
                    to_fetch.append(tk)
            # Chunk size 12 tickers (~12 * ~350-420 mins = ~4500-5000 candles < 10k cap)
            chunk_sz = 12
            fetched_c = 0
            for i in range(0, len(to_fetch), chunk_sz):
                chunk = to_fetch[i:i + chunk_sz]
                res = fetch_batch_candles(chunk, start_ts, end_ts, ser)
                for tk in chunk:
                    cs = res.get(tk, [])
                    (CD / f"{tk}.json").write_text(json.dumps(cs))
                    fetched_c += len(cs)
            game_info[f"{ser}_markets"] = len(ms)
            game_info[f"{ser}_fetched_tickers"] = len(to_fetch)

        manifest[eid] = game_info
        elapsed = time.time() - t0
        print(f"[{idx}/{len(EIDS)}] {eid} ({pt_date} PT) {teams['away']}@{teams['home']} suf={chosen_suf} "
              f"ev={list(game_info['kalshi_events'].keys())} stats={dict(stats)} elapsed={elapsed:.1f}s", flush=True)

    (HERE / "manifest.json").write_text(json.dumps({"games": manifest, "missing_events": missing_events, "stats": dict(stats)}, indent=1))
    print(f"DONE games={len(manifest)} missing_events={len(missing_events)} stats={dict(stats)} elapsed={time.time()-t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
