"""Politely fetch 2026-27 NHL regular-season ESPN summaries (2026-10-01..2026-12-22).

Reuses local scoreboard files in data/raw/nhl_v2/espn/ when present.
Saves compact gzipped JSON under nhl_raw/<event_id>.json.gz (gitignored).
"""
from __future__ import annotations

import concurrent.futures as cf
import datetime as dt
import gzip
import json
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
RAW_DIR = HERE / "nhl_raw"
LOCAL_SB_DIR = HERE.parents[3] / "data" / "raw" / "nhl_v2" / "espn"
START_DATE = dt.date(2026, 10, 1)
END_DATE = dt.date(2026, 12, 22)
UA = "master-betting-research/1.0 (paper-only)"


def fetch_json(url: str, retries: int = 3) -> dict:
    last = None
    for i in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=20) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception as e:
            last = e
            time.sleep(0.8 * (i + 1))
    raise RuntimeError(f"GET failed {url}: {last}")


def collect_events() -> dict[str, dict]:
    events: dict[str, dict] = {}
    d = START_DATE
    while d <= END_DATE:
        ds = d.isoformat()
        local_p = LOCAL_SB_DIR / f"{ds}.json"
        if local_p.exists():
            sb = json.loads(local_p.read_text())
        else:
            url = f"https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/scoreboard?dates={d.strftime('%Y%m%d')}"
            sb = fetch_json(url)
            time.sleep(0.12)
        for ev in sb.get("events", []):
            eid = str(ev.get("id", ""))
            stype = (ev.get("season") or {}).get("type")
            st = ((ev.get("status") or {}).get("type") or {})
            if eid and stype == 2 and st.get("state") == "post" and st.get("completed") is True:
                events[eid] = {"id": eid, "date": ev.get("date"), "sb_day": ds, "shortName": ev.get("shortName")}
        d += dt.timedelta(days=1)
    return events


def trim_summary(data: dict, meta: dict) -> dict:
    hdr = data.get("header") or {}
    comp = ((hdr.get("competitions") or [{}])[0]) or {}
    plays_min = []
    for p in data.get("plays") or []:
        t = p.get("type") or {}
        if not p.get("scoringPlay") and t.get("text") not in ("End Period", "End of Period", "Game Over", "Final"):
            continue
        plays_min.append({
            "period": (p.get("period") or {}).get("number"),
            "period_type": (p.get("period") or {}).get("type"),
            "clock": (p.get("clock") or {}).get("displayValue"),
            "clock_sec": p.get("clock", {}).get("value"),
            "awayScore": p.get("awayScore"),
            "homeScore": p.get("homeScore"),
            "scoringPlay": bool(p.get("scoringPlay")),
            "type": t.get("text"),
            "wallclock": p.get("wallclock"),
            "text": p.get("text"),
        })
    # Also keep last play period/wallclock for game-end check
    all_plays = data.get("plays") or []
    max_p = max(((p.get("period") or {}).get("number") or 0) for p in all_plays) if all_plays else 0
    last_wc = next((p.get("wallclock") for p in reversed(all_plays) if p.get("wallclock")), None)
    return {
        "meta": meta,
        "header_date": comp.get("date"),
        "status": comp.get("status"),
        "competitors": [
            {
                "homeAway": c.get("homeAway"),
                "abbr": (c.get("team") or {}).get("abbreviation"),
                "score": c.get("score"),
                "winner": c.get("winner"),
            }
            for c in comp.get("competitors") or []
        ],
        "n_plays_raw": len(all_plays),
        "max_period_raw": max_p,
        "last_wallclock": last_wc,
        "plays": plays_min,
    }


def fetch_one(meta: dict) -> tuple[str, str]:
    eid = meta["id"]
    out = RAW_DIR / f"{eid}.json.gz"
    if out.exists() and out.stat().st_size > 100:
        return eid, "cached"
    url = f"https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/summary?event={eid}"
    data = fetch_json(url)
    trimmed = trim_summary(data, meta)
    with gzip.open(out, "wt", encoding="utf-8") as fh:
        json.dump(trimmed, fh, separators=(",", ":"))
    time.sleep(0.15)
    return eid, "fetched"


def main() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    events = collect_events()
    print(f"Discovered {len(events)} completed regular-season games ({START_DATE}..{END_DATE})", flush=True)
    index_path = RAW_DIR / "_index.json"
    index_path.write_text(json.dumps(events, indent=2, sort_keys=True))

    fetched = cached = failed = 0
    errs = []
    with cf.ThreadPoolExecutor(max_workers=4) as ex:
        futs = [ex.submit(fetch_one, m) for m in sorted(events.values(), key=lambda x: (x["date"] or "", x["id"]))]
        for idx, fut in enumerate(cf.as_completed(futs), 1):
            try:
                _, st = fut.result()
                if st == "cached":
                    cached += 1
                else:
                    fetched += 1
            except Exception as e:
                failed += 1
                errs.append(str(e))
            if idx % 100 == 0 or idx == len(futs):
                print(f"  progress {idx}/{len(futs)}: fetched={fetched} cached={cached} failed={failed}", flush=True)
    if errs:
        print("Sample errors:", errs[:5], file=sys.stderr)
    print(f"DONE: total={len(events)} fetched={fetched} cached={cached} failed={failed}")


if __name__ == "__main__":
    main()
