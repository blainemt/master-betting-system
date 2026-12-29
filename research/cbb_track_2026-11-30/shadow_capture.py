#!/usr/bin/env python3
"""Paper-only NCAAB shadow capture. Idempotent hourly --once.

Price-free custody: write frozen model p (and fsync) BEFORE any Kalshi GET or
Kalshi book read. Quotes are a second append-only file. Writes only under
research/cbb_track_2026-11-30/shadow/. No bets, no RFQs, no live DBs, no data/cbb writes.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SHADOW = HERE / "shadow"
SRC_CBB = ROOT / "data" / "cbb"
PRE = ROOT / "research" / "college_pregame_2026-11-28"
PT = ZoneInfo("America/Los_Angeles")
KALSHI_API = "https://api.elections.kalshi.com/trade-api/v2"
ESPN_BOARD = "https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/scoreboard"
SERIES = ("KXNCAAMBGAME", "KXNCAAMBSPREAD", "KXNCAAMBTOTAL")
TIMEOUT = 45
MAX_REQUESTS = 80
UA = "CollegeResearch/1.0 public research (paper shadow; no orders)"

# Set True only after forecasts.jsonl for this run has been fsynced.
KALSHI_ALLOWED = False
REQUESTS_USED = 0


def utcnow():
    return datetime.now(timezone.utc)


def run_id_of(now=None):
    t = now or utcnow()
    return t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H")


def must_write_shadow(path: Path):
    path = path.resolve()
    if not path.is_relative_to(SHADOW.resolve()):
        raise SystemExit("refusing to write outside shadow/: " + str(path))
    if path.is_relative_to(SRC_CBB.resolve()):
        raise SystemExit("refusing to write to data/cbb")


def public_get(url, timeout=TIMEOUT, allow_kalshi=None):
    """Timeout-bounded public GET. Cache under shadow/http_cache only.

    Pattern follows research/college_pregame_2026-11-28/collect.py and
    research/offfeed_edges/common_oe.get: no auth headers, no trading paths.
    """
    global REQUESTS_USED
    allow = KALSHI_ALLOWED if allow_kalshi is None else allow_kalshi
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme != "https":
        raise ValueError("https only")
    host = (parsed.hostname or "").lower()
    if "kalshi.com" in host:
        if not allow:
            raise RuntimeError("Kalshi GET blocked until forecasts are written")
        path = parsed.path.lower()
        forbidden = ("/orders", "/rfq", "/portfolio", "/order_groups", "/fills")
        if any(tok in path for tok in forbidden):
            raise RuntimeError("trading endpoint forbidden: " + path)
    REQUESTS_USED += 1
    if REQUESTS_USED > MAX_REQUESTS:
        raise RuntimeError("request budget exhausted")
    cache_dir = SHADOW / "http_cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    must_write_shadow(cache_dir)
    key = hashlib.sha256(url.encode()).hexdigest()
    # Do not reuse Kalshi cache across hours; books move. ESPN boards may reuse same-hour cache.
    hour = run_id_of()
    cache_path = cache_dir / f"{hour}_{key}.json"
    if cache_path.exists() and "kalshi.com" not in host:
        return json.loads(cache_path.read_text())
    if cache_path.exists() and "kalshi.com" in host:
        # same UTC hour retry: reuse to stay idempotent and save budget
        return json.loads(cache_path.read_text())
    last_err = None
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read()
                status = getattr(resp, "status", 200)
            obj = json.loads(raw)
            rec = {"url": url, "fetched_at": utcnow().isoformat(), "sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw), "status": status}
            cache_path.write_text(json.dumps(obj))
            (cache_dir / f"{hour}_{key}.receipt.json").write_text(json.dumps(rec) + "\n")
            return obj
        except Exception as exc:
            last_err = exc
            time.sleep(min(2 ** attempt, 8))
    raise last_err


def append_jsonl(path: Path, rows, key_fields):
    must_write_shadow(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    existing = set()
    if path.exists():
        with path.open() as fh:
            for line in fh:
                if not line.strip():
                    continue
                try:
                    rec = json.loads(line)
                except ValueError:
                    # BUG-046: the Dec 15 restore left forecasts.jsonl cut mid-line; one bad line aborted every run.
                    # Skip it (dedupe only) and report it.
                    print(f"append_jsonl: skipped unreadable line in {path.name}", file=sys.stderr)
                    continue
                existing.add(tuple(rec.get(k) for k in key_fields))
    added = 0
    with path.open("a") as fh:
        if path.exists() and path.stat().st_size:
            with path.open("rb") as rf:
                rf.seek(-1, 2)
                if rf.read(1) != b"\n":
                    # BUG-046: never glue new rows onto a truncated tail
                    fh.write("\n")
        for row in rows:
            key = tuple(row.get(k) for k in key_fields)
            if key in existing:
                continue
            fh.write(json.dumps(row, default=str) + "\n")
            existing.add(key)
            added += 1
        fh.flush()
        os.fsync(fh.fileno())
    return added


def load_frozen():
    path = HERE / "frozen_model.json"
    frozen = json.loads(path.read_text())
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    # refuse to run if fit_eval hash drifted
    expected = frozen["file_sha256"]["fit_eval.py"]
    actual = hashlib.sha256((HERE / "fit_eval.py").read_bytes()).hexdigest()
    if actual != expected:
        raise SystemExit("fit_eval.py hash does not match frozen_model.json; refusing to capture")
    return frozen, digest


def load_games():
    paper = pd.read_parquet(HERE / "data" / "games.parquet")
    pre = pd.read_parquet(PRE / "cbb_games.parquet")
    # union, prefer a final row over a non-final for the same game_id
    both = pd.concat([paper, pre], ignore_index=True)
    both["start_utc"] = pd.to_datetime(both.start_utc, utc=True)
    both = both.sort_values(["final", "start_utc"]).drop_duplicates("game_id", keep="last")
    return both


def fetch_espn_boards(days):
    """Public ESPN GETs into shadow/scoreboards only. Not Kalshi."""
    events = []
    for day in days:
        stamp = day.strftime("%Y%m%d")
        url = ESPN_BOARD + "?dates=" + stamp + "&groups=50&limit=1000"
        try:
            obj = public_get(url, allow_kalshi=False)
        except Exception as exc:
            print("espn board fail", stamp, exc, file=sys.stderr)
            continue
        dest = SHADOW / "scoreboards" / f"scoreboard_cbb_{stamp}.json"
        dest.parent.mkdir(parents=True, exist_ok=True)
        must_write_shadow(dest)
        dest.write_text(json.dumps({"events": obj.get("events", [])}))
        events.extend(obj.get("events", []))
    return events


def boards_to_frame(events):
    sys.path.insert(0, str(ROOT / "research" / "cbb"))
    from prepare import normalize_board
    if not events:
        return pd.DataFrame()
    rows = normalize_board({"events": events})
    frame = pd.DataFrame(rows)
    if frame.empty:
        return frame
    frame["start_utc"] = pd.to_datetime(frame.start_utc, utc=True)
    frame["game_day"] = frame.start_utc.dt.tz_convert(PT).dt.strftime("%Y-%m-%d")
    return frame


def merge_board(games, board):
    if board is None or board.empty:
        return games
    keep = games.copy()
    board = board.copy()
    # do not let a pre board erase a known final
    if "game_id" in board.columns:
        old = keep.set_index("game_id")
        new = board.set_index("game_id")
        shared = new.index.intersection(old.index)
        if len(shared):
            restore = old.loc[shared, "final"].fillna(False).astype(bool) & ~new.loc[shared, "final"].fillna(False).astype(bool)
            for col in set(old.columns) & set(new.columns):
                new.loc[restore[restore].index, col] = old.loc[restore[restore].index, col]
        keep = pd.concat([old.drop(index=new.index, errors="ignore"), new]).reset_index()
    keep["start_utc"] = pd.to_datetime(keep.start_utc, utc=True)
    if "game_day" not in keep.columns or keep.game_day.isna().any():
        keep["game_day"] = keep.start_utc.dt.tz_convert(PT).dt.strftime("%Y-%m-%d")
    return keep


def true_b2b(prev_start, this_start):
    if pd.isna(prev_start) or pd.isna(this_start):
        return 0
    hours = (pd.Timestamp(this_start) - pd.Timestamp(prev_start)).total_seconds() / 3600.0
    return 1 if 0 < hours <= 30 else 0


def in_3_in_5(starts, this_start):
    """Three tips in the 5-day Pacific window ending on this game's Pacific date."""
    this_start = pd.Timestamp(this_start)
    if this_start.tzinfo is None:
        this_start = this_start.tz_localize("UTC")
    end = this_start.tz_convert(PT).date()
    begin = end - timedelta(days=4)
    count = 0
    for s in starts:
        s = pd.Timestamp(s)
        if s.tzinfo is None:
            s = s.tz_localize("UTC")
        d = s.tz_convert(PT).date()
        if begin <= d <= end:
            count += 1
    return 1 if count >= 3 else 0


def compute_forecasts(games, frozen, frozen_hash, run_id, dry_run=False):
    """Price-free. Must not touch Kalshi."""
    sys.path.insert(0, str(ROOT / "research" / "cbb"))
    sys.path.insert(0, str(PRE))
    sys.path.insert(0, str(HERE))
    from model import RatingEngine, apply_calibrator, gt_probability
    from shadow_cbb_v2 import cbb_v2_shadow
    import fit_eval

    now = utcnow()
    upcoming = games[(~games.final.fillna(False)) & (games.start_utc > pd.Timestamp(now))].copy()
    horizon = pd.Timestamp(now) + pd.Timedelta(hours=48)
    upcoming = upcoming[upcoming.start_utc <= horizon]
    if upcoming.empty:
        return []
    # participation: paper copy if present, else read-only shared file
    part_path = HERE / "data" / "participation.parquet"
    if not part_path.exists():
        part_path = SRC_CBB / "participation.parquet"
    players = pd.read_parquet(part_path)
    if "game_day" not in games.columns:
        games = games.copy()
        games["game_day"] = games.start_utc.dt.tz_convert(PT).dt.strftime("%Y-%m-%d")
    engine = RatingEngine(games, players)
    target_days = sorted(set(upcoming.start_utc.dt.tz_convert(PT).dt.strftime("%Y-%m-%d")))
    # warm prior seasons once
    first_target = target_days[0]
    for season in sorted(int(s) for s in games.season.unique() if int(s) < 2027):
        before = games[(games.season == season) & games.final.fillna(False) & (games.game_day < first_target)]
        if len(before):
            engine.previous = engine.fit(season, first_target, before)
    rows = []
    for target in target_days:
        slate = upcoming[upcoming.start_utc.dt.tz_convert(PT).dt.strftime("%Y-%m-%d") == target]
        if slate.empty:
            continue
        try:
            forecasts = cbb_v2_shadow(engine, games, slate, target)
        except Exception as exc:
            print("v2 shadow omitted", target, exc, file=sys.stderr)
            continue
        for item in forecasts:
            if pd.Timestamp(item["start_utc"]) <= pd.Timestamp(now):
                continue
            rows.append(item)
    if not rows:
        return []
    pred = pd.DataFrame(rows)
    pred["game_id"] = pred.game_id.astype(int)
    # travel residual from frozen coefficients only
    sched = fit_eval.load_schedules()
    gazetteer, _ = fit_eval.load_gazetteer()
    travel_map, _geo, _cov = fit_eval.build_travel(games, sched, gazetteer)
    rest = fit_eval.rest_flags(games)
    trav = pd.DataFrame.from_dict(travel_map, orient="index")
    trav.index.name = "game_id"
    trav = trav.reset_index()
    pred = pred.merge(trav, on="game_id", how="left")
    pred = pred.merge(rest, on="game_id", how="left")
    ridge = frozen["travel_ridge"]
    cols = ridge["feature_cols"]
    frame = pred.copy()
    for col in ["away_travel_miles", "home_travel_miles"]:
        frame[col] = pd.to_numeric(frame.get(col), errors="coerce").fillna(0.0)
    for col in ["away_tz_shift", "home_tz_shift"]:
        frame[col] = pd.to_numeric(frame.get(col), errors="coerce").fillna(0.0)
    for col in ["away_b2b", "home_b2b"]:
        frame[col] = pd.to_numeric(frame.get(col), errors="coerce").fillna(0.0)
    for col in ["away_travel_missing", "home_travel_missing"]:
        frame[col] = frame[col].fillna(True).astype(float) if col in frame.columns else 1.0
    frame["away_travel_log"] = np.log1p(frame.away_travel_miles)
    frame["home_travel_log"] = np.log1p(frame.home_travel_miles)
    X = frame[cols].to_numpy(float)
    scale = np.array(ridge["scaler_scale"], float)
    mean = np.array(ridge["scaler_mean"], float)
    Xs = (X - mean) / np.where(scale == 0, 1.0, scale)
    mcoef = np.array([ridge["margin_coef"][c] for c in cols], float)
    tcoef = np.array([ridge["total_coef"][c] for c in cols], float)
    frame["travel_margin_adj"] = Xs @ mcoef + float(ridge["margin_intercept"])
    frame["travel_total_adj"] = Xs @ tcoef + float(ridge["total_intercept"])
    frame["new_mean_margin"] = frame.mean_margin + frame.travel_margin_adj
    frame["new_mean_total"] = frame.mean_total + frame.travel_total_adj
    frame["p_home_win"] = [float(gt_probability(m, s, 0, no_ties=True)) for m, s in zip(frame.new_mean_margin, frame.sd_margin)]
    # prior starts for flags
    hist = games[["game_id", "home_id", "away_id", "start_utc"]].copy()
    by_team = {}
    for r in hist.itertuples():
        if pd.isna(r.start_utc):
            continue
        by_team.setdefault(int(r.home_id), []).append(r.start_utc)
        if pd.notna(r.away_id):
            by_team.setdefault(int(r.away_id), []).append(r.start_utc)
    out = []
    # map game_id to ids
    meta = games.set_index("game_id")
    for r in frame.itertuples():
        gid = int(r.game_id)
        g = meta.loc[gid]
        hid, aid = int(g.home_id), int(g.away_id) if pd.notna(g.away_id) else None
        home_starts = list(by_team.get(hid, []))
        away_starts = list(by_team.get(aid, [])) if aid is not None else []
        # prior only
        h_prev = [s for s in home_starts if pd.Timestamp(s) < pd.Timestamp(r.start_utc)]
        a_prev = [s for s in away_starts if pd.Timestamp(s) < pd.Timestamp(r.start_utc)]
        h_last = max(h_prev) if h_prev else pd.NaT
        a_last = max(a_prev) if a_prev else pd.NaT
        # include this tip in 3-in-5 window
        rec = {
            "record_type": "forecast",
            "run_id": run_id,
            "model_id": frozen["model_id"],
            "frozen_model_sha256": frozen_hash,
            "observed_at": utcnow().isoformat(),
            "game_id": gid,
            "start_utc": pd.Timestamp(r.start_utc).isoformat(),
            "pacific_date": pd.Timestamp(r.start_utc).tz_convert(PT).strftime("%Y-%m-%d"),
            "home": getattr(r, "home", g.home_name if "home_name" in g else None),
            "away": getattr(r, "away", g.away_name if "away_name" in g else None),
            "home_abbr": None if "home_abbr" not in g else g.home_abbr,
            "away_abbr": None if "away_abbr" not in g else g.away_abbr,
            "p_home_win": float(np.clip(r.p_home_win, 0.001, 0.999)),
            "mean_margin": float(r.new_mean_margin),
            "sd_margin": float(r.sd_margin),
            "mean_total": float(r.new_mean_total),
            "sd_total": float(r.sd_total),
            "v2_mean_margin": float(r.mean_margin),
            "v2_mean_total": float(r.mean_total),
            "travel_margin_adj": float(r.travel_margin_adj),
            "min_prior_games": int(getattr(r, "min_prior_games", getattr(r, "min_games", -1))),
            "home_true_b2b": true_b2b(h_last, r.start_utc),
            "away_true_b2b": true_b2b(a_last, r.start_utc),
            "home_3in5": in_3_in_5(h_prev + [r.start_utc], r.start_utc),
            "away_3in5": in_3_in_5(a_prev + [r.start_utc], r.start_utc),
            "home_prior_games": len(h_prev),
            "away_prior_games": len(a_prev),
            "away_travel_miles": float(r.away_travel_miles),
            "home_travel_miles": float(r.home_travel_miles),
            "dry_run": bool(dry_run),
            "price_free": True,
        }
        rec["min_prior_games"] = int(min(rec["home_prior_games"], rec["away_prior_games"]))
        rec["game_count_bucket"] = (
            "0-2" if rec["min_prior_games"] <= 2 else
            "3-5" if rec["min_prior_games"] <= 5 else
            "6-8" if rec["min_prior_games"] <= 8 else
            "9+"
        )
        out.append(rec)
    return out


def fp(value):
    try:
        if value is None or value == "":
            return None
        return float(value)
    except (TypeError, ValueError):
        return None


def fetch_open_markets():
    if not KALSHI_ALLOWED:
        raise RuntimeError("Kalshi fetch called before forecasts were written")
    rows = []
    for series in SERIES:
        cursor = ""
        while True:
            params = {"series_ticker": series, "status": "open", "limit": "1000"}
            if cursor:
                params["cursor"] = cursor
            url = KALSHI_API + "/markets?" + urllib.parse.urlencode(params)
            obj = public_get(url, allow_kalshi=True)
            batch = obj.get("markets") or []
            rows.extend(batch)
            cursor = obj.get("cursor") or ""
            if not cursor or not batch:
                break
    return rows


def map_quotes(markets, forecasts, run_id, frozen, frozen_hash, dry_run=False):
    from model import gt_probability
    import re
    fdf = pd.DataFrame(forecasts)
    if fdf.empty:
        return []
    index = {}
    for r in fdf.itertuples():
        day = str(r.pacific_date)
        index.setdefault(day, []).append(r)
    quotes = []
    for m in markets:
        et = m.get("event_ticker") or ""
        ticker = m.get("ticker")
        series = (et.split("-")[0] if et else "")
        token = et.split("-")[1] if "-" in et else ""
        try:
            day = datetime.strptime(token[:7], "%y%b%d").date()
        except ValueError:
            continue
        # ticker date is often the Eastern/listed date; try that date and neighbors in PT index
        candidates = []
        for delta in range(-1, 2):
            d = (day + timedelta(days=delta)).isoformat()
            candidates.extend(index.get(d, []))
        title = str(m.get("yes_sub_title") or "")
        rules = str(m.get("rules_primary") or "")
        matched = []
        def keys(row):
            vals = [getattr(row, "home", ""), getattr(row, "away", ""), getattr(row, "home_abbr", ""), getattr(row, "away_abbr", "")]
            return {re.sub("[^a-z0-9]", "", str(v).lower()) for v in vals if v}
        abbr_blob = re.sub("[^a-z0-9]", "", token[7:].lower()) if len(token) > 7 else ""
        for row in candidates:
            ks = keys(row)
            home_ks = re.sub("[^a-z0-9]", "", str(row.home_abbr or "").lower())
            away_ks = re.sub("[^a-z0-9]", "", str(row.away_abbr or "").lower())
            if home_ks and away_ks and abbr_blob == away_ks + home_ks:
                matched.append(row)
            elif any(k and k in re.sub("[^a-z0-9]", "", (title + " " + rules).lower()) for k in ks if len(k) >= 3):
                # require both teams to appear
                blob = re.sub("[^a-z0-9]", "", (title + " " + rules + " " + str(m.get("title") or "")).lower())
                h = re.sub("[^a-z0-9]", "", str(row.home or "").lower())
                a = re.sub("[^a-z0-9]", "", str(row.away or "").lower())
                if h and a and h in blob and a in blob:
                    matched.append(row)
        uniq = {int(r.game_id): r for r in matched}
        if len(uniq) != 1:
            continue
        row = next(iter(uniq.values()))
        family = "winner" if series.endswith("GAME") else "spread" if series.endswith("SPREAD") else "total" if series.endswith("TOTAL") else "other"
        yes_bid = fp(m.get("yes_bid_dollars"))
        yes_ask = fp(m.get("yes_ask_dollars"))
        mid = None
        if yes_bid is not None and yes_ask is not None and 0 < yes_bid <= yes_ask < 1:
            mid = (yes_bid + yes_ask) / 2.0
        # model p for this contract
        model_p = None
        if family == "winner":
            # YES side is the named team
            team = title
            h = re.sub("[^a-z0-9]", "", str(row.home or "").lower())
            a = re.sub("[^a-z0-9]", "", str(row.away or "").lower())
            t = re.sub("[^a-z0-9]", "", team.lower())
            ha = re.sub("[^a-z0-9]", "", str(row.home_abbr or "").lower())
            aa = re.sub("[^a-z0-9]", "", str(row.away_abbr or "").lower())
            if t and (t == h or t == ha or t in h or h in t):
                model_p = float(row.p_home_win)
            elif t and (t == a or t == aa or t in a or a in t):
                model_p = float(1.0 - row.p_home_win)
        elif family == "total" and m.get("strike_type") == "greater" and fp(m.get("floor_strike")) is not None:
            if re.match(r"^Over\s+", title, re.I):
                model_p = float(gt_probability(row.mean_total, row.sd_total, float(m["floor_strike"])))
        elif family == "spread" and m.get("strike_type") == "greater" and fp(m.get("floor_strike")) is not None:
            team = re.sub(r"\s+wins by\s+(?:over|more than)\s+[-\d.]+\s+points.*$", "", title, flags=re.I)
            t = re.sub("[^a-z0-9]", "", team.lower())
            h = re.sub("[^a-z0-9]", "", str(row.home or "").lower())
            a = re.sub("[^a-z0-9]", "", str(row.away or "").lower())
            direction = None
            if t and (t == h or t in h or h in t):
                direction = 1
            elif t and (t == a or t in a or a in t):
                direction = -1
            if direction is not None:
                model_p = float(gt_probability(direction * row.mean_margin, row.sd_margin, float(m["floor_strike"]), no_ties=True))
        if model_p is not None:
            model_p = float(np.clip(model_p, 0.001, 0.999))
        occ = m.get("occurrence_datetime") or m.get("expected_expiration_time")
        rec = {
            "record_type": "quote",
            "run_id": run_id,
            "model_id": frozen["model_id"],
            "frozen_model_sha256": frozen_hash,
            "observed_at": utcnow().isoformat(),
            "game_id": int(row.game_id),
            "start_utc": row.start_utc,
            "ticker": ticker,
            "event_ticker": et,
            "series": series,
            "family": family,
            "side": "yes",
            "yes_sub_title": title,
            "floor_strike": fp(m.get("floor_strike")),
            "yes_bid": yes_bid,
            "yes_ask": yes_ask,
            "mid": mid,
            "yes_bid_size": fp(m.get("yes_bid_size_fp")),
            "yes_ask_size": fp(m.get("yes_ask_size_fp")),
            "no_bid": fp(m.get("no_bid_dollars")),
            "no_ask": fp(m.get("no_ask_dollars")),
            "volume": fp(m.get("volume_fp")),
            "open_interest": fp(m.get("open_interest_fp")),
            "model_p": model_p,
            "market_status": m.get("status"),
            "occurrence_datetime": occ,
            "dry_run": bool(dry_run),
        }
        quotes.append(rec)
    return quotes


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--once", action="store_true", help="single capture pass (the scheduled entry point)")
    parser.add_argument("--dry-run", action="store_true", help="same capture, tagged dry_run; still writes only under shadow/")
    args = parser.parse_args()
    if not args.once:
        raise SystemExit("Refusing to run without --once (hourly entry point). Do not start a daemon from this script.")
    global KALSHI_ALLOWED
    KALSHI_ALLOWED = False
    SHADOW.mkdir(parents=True, exist_ok=True)
    must_write_shadow(SHADOW / "forecasts.jsonl")
    frozen, frozen_hash = load_frozen()
    run_id = run_id_of()
    now = utcnow()
    # ESPN boards for yesterday through +2 days (finals + slate). Not Kalshi.
    today = now.astimezone(PT).date()
    days = [today + timedelta(days=i) for i in range(-2, 3)]
    events = fetch_espn_boards(days)
    games = load_games()
    board = boards_to_frame(events)
    games = merge_board(games, board)
    forecasts = compute_forecasts(games, frozen, frozen_hash, run_id, dry_run=args.dry_run)
    n_fc = append_jsonl(SHADOW / "forecasts.jsonl", forecasts, ("run_id", "game_id"))
    # custody barrier
    marker = {
        "run_id": run_id,
        "forecasts_written_utc": utcnow().isoformat(),
        "n_forecasts_written": n_fc,
        "n_forecasts_computed": len(forecasts),
        "frozen_model_sha256": frozen_hash,
        "kalshi_fetched": False,
        "dry_run": bool(args.dry_run),
        "requests_used_before_kalshi": REQUESTS_USED,
    }
    mark_path = SHADOW / "runs" / f"{run_id}.json"
    mark_path.parent.mkdir(parents=True, exist_ok=True)
    must_write_shadow(mark_path)
    mark_path.write_text(json.dumps(marker, indent=2) + "\n")
    os.sync()
    KALSHI_ALLOWED = True
    quotes = []
    kalshi_error = None
    try:
        markets = fetch_open_markets()
        quotes = map_quotes(markets, forecasts, run_id, frozen, frozen_hash, dry_run=args.dry_run)
    except Exception as exc:
        kalshi_error = str(exc)
        print("kalshi step failed after forecasts were written:", exc, file=sys.stderr)
    n_q = append_jsonl(SHADOW / "quotes.jsonl", quotes, ("run_id", "ticker", "side")) if quotes else 0
    marker.update({
        "kalshi_fetched": kalshi_error is None,
        "kalshi_error": kalshi_error,
        "n_quotes_written": n_q,
        "n_quotes_mapped": len(quotes),
        "quotes_written_utc": utcnow().isoformat(),
        "requests_used_total": REQUESTS_USED,
    })
    mark_path.write_text(json.dumps(marker, indent=2) + "\n")
    print(json.dumps({
        "run_id": run_id,
        "shadow": str(SHADOW),
        "forecasts_written": n_fc,
        "quotes_written": n_q,
        "requests_used": REQUESTS_USED,
        "frozen_model_sha256": frozen_hash,
        "kalshi_error": kalshi_error,
        "wrote_only_under_shadow": True,
    }, indent=2))


if __name__ == "__main__":
    main()
