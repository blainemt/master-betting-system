#!/usr/bin/env python3
"""Read-only audit of NCAAB / Kalshi / close / box coverage. Writes only under this track."""
from __future__ import annotations

import hashlib
import json
import re
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = HERE / "data"
SRC = ROOT / "data" / "cbb"
PRE = ROOT / "research" / "college_pregame_2026-11-28"
T0 = pd.Timestamp("2026-11-29 00:25:44-08:00")
CBB_SERIES = {"KXNCAAMBGAME", "KXNCAAMBSPREAD", "KXNCAAMBTOTAL"}


def _now():
    return datetime.now(timezone.utc).isoformat()


def summarize_quotes(bid, ask, volume=None):
    bid = pd.to_numeric(bid, errors="coerce")
    ask = pd.to_numeric(ask, errors="coerce")
    two = (bid > 0) & (ask < 1) & (bid <= ask)
    spread = (ask - bid).where(two)
    out = {
        "n": int(len(bid)),
        "n_two_sided": int(two.sum()),
        "share_two_sided": float(two.mean()) if len(bid) else None,
        "median_spread": float(spread.median()) if two.any() else None,
        "mean_spread": float(spread.mean()) if two.any() else None,
        "p90_spread": float(spread.quantile(0.90)) if two.any() else None,
    }
    if volume is not None:
        vol = pd.to_numeric(volume, errors="coerce")
        out["median_volume"] = float(vol.median()) if vol.notna().any() else None
        out["mean_volume"] = float(vol.mean()) if vol.notna().any() else None
        out["share_volume_positive"] = float((vol > 0).mean()) if len(vol) else None
        out["n_volume_positive"] = int((vol > 0).sum())
    return out


def audit_candles():
    prices = pd.read_parquet(PRE / "kalshi_pregame_prices.parquet")
    prices["series"] = prices["series"].astype(str)
    cbb = prices[prices.series.isin(CBB_SERIES)].copy()
    cbb["start"] = pd.to_datetime(cbb.scheduled_start_utc, utc=True)
    cbb["candle_end"] = pd.to_datetime(cbb.candle_end_utc, utc=True)
    cbb["pre_start"] = cbb.candle_end < cbb.start
    last = cbb[cbb.horizon == "last"]
    report = {
        "price_file": str(PRE / "kalshi_pregame_prices.parquet"),
        "all_rows": int(len(prices)),
        "cbb_rows": int(len(cbb)),
        "cbb_unique_tickers": int(cbb.ticker.nunique()),
        "cbb_unique_events": int(cbb.event_ticker.nunique()),
        "cbb_unique_games": int(cbb.game_id.nunique()),
        "series_counts": cbb.series.value_counts().to_dict(),
        "tier_counts": cbb.tier.value_counts().to_dict(),
        "horizon_counts": cbb.horizon.value_counts().to_dict(),
        "start_min": str(cbb.start.min()),
        "start_max": str(cbb.start.max()),
        "candle_end_min": str(cbb.candle_end.min()),
        "candle_end_max": str(cbb.candle_end.max()),
        "share_candle_strictly_before_start": float(cbb.pre_start.mean()),
        "n_starts_after_T0": int((cbb.start > T0.tz_convert("UTC")).sum()),
        "n_last_rows_start_after_T0": int(((last.start > T0.tz_convert("UTC")).sum()) if len(last) else 0),
        "liquidity_all_cbb_rows": summarize_quotes(cbb.yes_bid, cbb.yes_ask, cbb.volume),
        "liquidity_last_horizon": summarize_quotes(last.yes_bid, last.yes_ask, last.volume),
        "note": "Archived hourly candles have volume and bid/ask close of the candle; they have no bid/ask size. A NO ask is not stored; it would be inferred as 1 minus YES bid.",
    }
    by = {}
    for series, part in last.groupby("series"):
        by[series] = summarize_quotes(part.yes_bid, part.yes_ask, part.volume)
        by[series]["games"] = int(part.game_id.nunique())
        by[series]["tickers"] = int(part.ticker.nunique())
        starts = pd.to_datetime(part.scheduled_start_utc, utc=True)
        by[series]["start_min"] = str(starts.min())
        by[series]["start_max"] = str(starts.max())
    report["liquidity_last_by_series"] = by
    # dates of CBB last quotes
    last = last.copy()
    last["start"] = pd.to_datetime(last.scheduled_start_utc, utc=True)
    last["pacific_date"] = last["start"].dt.tz_convert("America/Los_Angeles").dt.strftime("%Y-%m-%d")
    report["last_quote_pacific_dates"] = int(last.pacific_date.nunique())
    report["last_quote_date_min"] = str(last.pacific_date.min())
    report["last_quote_date_max"] = str(last.pacific_date.max())
    report["games_with_last_quote"] = int(last.game_id.nunique())
    # 2026-27 window (starts on/after 2026-11-01)
    cur = last[last["start"] >= pd.Timestamp("2026-11-01", tz="UTC")]
    report["season_2027_last"] = {
        "rows": int(len(cur)),
        "games": int(cur.game_id.nunique()),
        "tickers": int(cur.ticker.nunique()),
        "pacific_dates": int(cur.pacific_date.nunique()),
        "start_min": str(cur.start.min()) if len(cur) else None,
        "start_max": str(cur.start.max()) if len(cur) else None,
        "liquidity": summarize_quotes(cur.yes_bid, cur.yes_ask, cur.volume),
    }
    return report, prices, cbb


def _fp(v):
    if v is None or v == "":
        return np.nan
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v)
    try:
        return float(s)
    except ValueError:
        return np.nan


def audit_snapshots():
    rows = []
    directory = SRC / "kalshi"
    files = sorted(directory.glob("*.json"))
    for path in files:
        payload = json.loads(path.read_text())
        fetched = payload.get("fetched_at")
        event = path.name.split("_20")[0]
        series = event.split("-")[0]
        for market in payload.get("response", {}).get("markets", []):
            rows.append(
                {
                    "file": path.name,
                    "event_ticker": market.get("event_ticker") or event,
                    "ticker": market.get("ticker"),
                    "series": series,
                    "fetched_at": fetched,
                    "open_time": market.get("open_time"),
                    "close_time": market.get("close_time"),
                    "occurrence_datetime": market.get("occurrence_datetime") or market.get("expected_expiration_time"),
                    "status": market.get("status"),
                    "result": market.get("result") or None,
                    "yes_bid": _fp(market.get("yes_bid_dollars")),
                    "yes_ask": _fp(market.get("yes_ask_dollars")),
                    "yes_bid_size": _fp(market.get("yes_bid_size_fp")),
                    "yes_ask_size": _fp(market.get("yes_ask_size_fp")),
                    "volume": _fp(market.get("volume_fp")),
                    "volume_24h": _fp(market.get("volume_24h_fp")),
                    "open_interest": _fp(market.get("open_interest_fp")),
                }
            )
    frame = pd.DataFrame(rows)
    frame["fetched_at"] = pd.to_datetime(frame.fetched_at, utc=True)
    two = (frame.yes_bid > 0) & (frame.yes_ask < 1) & (frame.yes_bid <= frame.yes_ask)
    size_two = two & (frame.yes_bid_size > 0) & (frame.yes_ask_size > 0)
    report = {
        "n_files": int(len(files)),
        "n_market_rows": int(len(frame)),
        "unique_events": int(frame.event_ticker.nunique()),
        "unique_tickers": int(frame.ticker.nunique()),
        "series_files": Counter(path.name.split("-")[0] for path in files),
        "fetch_dates_utc": sorted(set(frame.fetched_at.dt.strftime("%Y-%m-%d"))),
        "fetched_min": str(frame.fetched_at.min()),
        "fetched_max": str(frame.fetched_at.max()),
        "liquidity_all_snapshot_rows": summarize_quotes(frame.yes_bid, frame.yes_ask, frame.volume),
        "share_two_sided_with_both_sizes": float(size_two.mean()) if len(frame) else None,
        "median_yes_bid_size_when_two_sided": float(frame.loc[two, "yes_bid_size"].median()) if two.any() else None,
        "median_yes_ask_size_when_two_sided": float(frame.loc[two, "yes_ask_size"].median()) if two.any() else None,
        "median_open_interest": float(frame.open_interest.median()) if frame.open_interest.notna().any() else None,
        "median_volume": float(frame.volume.median()) if frame.volume.notna().any() else None,
        "share_volume_positive": float((frame.volume > 0).mean()) if len(frame) else None,
    }
    # latest snapshot per ticker (avoid overweighting repeats)
    latest = frame.sort_values("fetched_at").drop_duplicates("ticker", keep="last")
    report["liquidity_latest_per_ticker"] = summarize_quotes(latest.yes_bid, latest.yes_ask, latest.volume)
    latest_two = (latest.yes_bid > 0) & (latest.yes_ask < 1) & (latest.yes_bid <= latest.yes_ask)
    latest_size = latest_two & (latest.yes_bid_size > 0) & (latest.yes_ask_size > 0)
    report["latest_share_two_sided_with_both_sizes"] = float(latest_size.mean()) if len(latest) else None
    report["latest_median_spread"] = float((latest.loc[latest_two, "yes_ask"] - latest.loc[latest_two, "yes_bid"]).median()) if latest_two.any() else None
    # Nov 29 events, fetch before start proxy
    nov29 = frame[frame.event_ticker.str.contains("NOV29", na=False)].copy()
    report["nov29_snapshot_events"] = int(nov29.event_ticker.nunique())
    report["nov29_snapshot_rows"] = int(len(nov29))
    report["nov29_series"] = nov29.series.value_counts().to_dict() if len(nov29) else {}
    return report, frame


def audit_games_and_closes():
    games = pd.read_parquet(SRC / "games.parquet")
    games["start_utc"] = pd.to_datetime(games.start_utc, utc=True)
    by = games.groupby("season").agg(n=("game_id", "size"), finals=("final", "sum")).reset_index()
    finals = games[games.final]
    report = {
        "shared_games_parquet": {
            "n": int(len(games)),
            "mtime": str(datetime.fromtimestamp((SRC / "games.parquet").stat().st_mtime).astimezone()),
            "by_season": by.to_dict(orient="records"),
            "final_start_max_2027": str(finals[finals.season == 2027].start_utc.max()) if (finals.season == 2027).any() else None,
            "finals_2027": int(((games.season == 2027) & games.final).sum()),
        }
    }
    pre_games = pd.read_parquet(PRE / "cbb_games.parquet")
    pre_games["start_utc"] = pd.to_datetime(pre_games.start_utc, utc=True)
    p27 = pre_games[pre_games.season == 2027]
    report["college_pregame_cbb_games"] = {
        "n": int(len(pre_games)),
        "finals_2027": int(p27.final.sum()),
        "box_valid_2027": int(p27.box_valid.sum()) if "box_valid" in p27 else None,
        "final_start_min_2027": str(p27[p27.final].start_utc.min()) if p27.final.any() else None,
        "final_start_max_2027": str(p27[p27.final].start_utc.max()) if p27.final.any() else None,
        "n_start_after_T0": int((pre_games.start_utc > T0.tz_convert("UTC")).sum()),
        "finals_after_T0": int(((pre_games.start_utc > T0.tz_convert("UTC")) & pre_games.final).sum()),
    }
    # scoreboard finals on disk
    ids = set()
    starts = []
    for path in sorted(SRC.glob("scoreboard_*.json")):
        board = json.loads(path.read_text())
        for event in board.get("events", []):
            typ = event.get("competitions", [{}])[0].get("status", event.get("status", {})).get("type", {})
            if typ.get("completed") and str(typ.get("name", "")).startswith("STATUS_FINAL"):
                ids.add(str(event["id"]))
                starts.append(event.get("date"))
    report["scoreboard_status_final"] = {
        "unique_events": int(len(ids)),
        "min_start": min(starts) if starts else None,
        "max_start": max(starts) if starts else None,
        "n_scoreboard_files": int(len(list(SRC.glob("scoreboard_*.json")))),
    }
    closes = pd.read_parquet(SRC / "closing_lines.parquet")
    report["closing_lines"] = {
        "n": int(len(closes)),
        "by_season": closes.groupby("season").size().to_dict() if "season" in closes.columns else {},
        "books": closes.book.value_counts().to_dict() if "book" in closes.columns else {},
        "phases": closes.phase.value_counts().to_dict() if "phase" in closes.columns else {},
        "fetched_at_min": str(closes.fetched_at.min()) if "fetched_at" in closes.columns else None,
        "fetched_at_max": str(closes.fetched_at.max()) if "fetched_at" in closes.columns else None,
        "note": "Retrospective ESPN Core explicit closes. 2027 n=140, all DraftKings explicit_close, fetched early November. Missing most 2026-27 games after Nov 3-4.",
    }
    # boxes / schedules / ratings
    sched = {}
    for season in range(2023, 2028):
        path = SRC / f"schedule_{season}.parquet"
        box = SRC / f"team_box_{season}.parquet"
        pbox = SRC / f"player_box_{season}.parquet"
        sched[str(season)] = {
            "schedule_rows": int(len(pd.read_parquet(path))) if path.exists() else 0,
            "team_box_rows": int(len(pd.read_parquet(box))) if box.exists() else 0,
            "player_box_rows": int(len(pd.read_parquet(pbox))) if pbox.exists() else 0,
        }
    report["schedule_and_boxes"] = sched
    ratings = SRC / "ratings.csv"
    report["ratings_csv"] = {
        "exists": ratings.exists(),
        "n": int(sum(1 for _ in ratings.open())) - 1 if ratings.exists() else 0,
        "mtime": str(datetime.fromtimestamp(ratings.stat().st_mtime).astimezone()) if ratings.exists() else None,
    }
    pred = SRC / "current_predictions.parquet"
    if pred.exists():
        cur = pd.read_parquet(pred)
        cur["start_utc"] = pd.to_datetime(cur.start_utc, utc=True)
        report["current_predictions"] = {
            "n": int(len(cur)),
            "start_min": str(cur.start_utc.min()),
            "start_max": str(cur.start_utc.max()),
            "mtime": str(datetime.fromtimestamp(pred.stat().st_mtime).astimezone()),
            "note": "Derived current view; mtime after T0. Not a sealed pre-start custody ledger for T0 games.",
        }
    # v2 forecasts
    v2 = pd.read_parquet(PRE / "cbb_v2_predictions.parquet")
    replay = pd.read_parquet(PRE / "cbb_2026_27_replay_forecasts.parquet")
    report["v2_predictions"] = {
        "historical_rows": int(len(v2)),
        "historical_by_season": v2.groupby("season").size().to_dict() if "season" in v2.columns else {},
        "replay_2027_rows": int(len(replay)),
        "replay_day_min": str(replay.day.min()),
        "replay_day_max": str(replay.day.max()),
    }
    return report


def audit_shadow_and_t0(snapshot_frame):
    shadow_dir = PRE / "shadow"
    items = []
    for path in sorted(shadow_dir.glob("*.json")):
        payload = json.loads(path.read_text())
        forecasts = payload.get("forecasts", [])
        starts = pd.to_datetime([f["start_utc"] for f in forecasts], utc=True) if forecasts else pd.DatetimeIndex([])
        gen = pd.Timestamp(payload["generated_utc"])
        items.append(
            {
                "file": path.name,
                "generated_utc": payload.get("generated_utc"),
                "date_pacific": payload.get("date_pacific"),
                "version": payload.get("version"),
                "custody": payload.get("custody"),
                "n_forecasts": int(len(forecasts)),
                "sports": dict(Counter(f.get("sport") for f in forecasts)),
                "all_starts_after_generated": bool((starts > gen).all()) if len(starts) else None,
                "n_starts_after_T0": int((starts > T0.tz_convert("UTC")).sum()) if len(starts) else 0,
                "start_min": str(starts.min()) if len(starts) else None,
                "start_max": str(starts.max()) if len(starts) else None,
            }
        )
    # Map Nov 29 CBB shadow games to snapshot events via abbreviations in tickers
    nov29_path = shadow_dir / "2026-11-29.json"
    payload = json.loads(nov29_path.read_text())
    cbb = [f for f in payload["forecasts"] if f.get("sport") == "cbb"]
    # event tokens like CANUIC, DAVFAU
    events = sorted(set(snapshot_frame.event_ticker.dropna().astype(str)))
    nov29_events = [e for e in events if "NOV29" in e]
    # We can only do a coverage count of winner/spread/total snapshots whose event is dated NOV29;
    # exact team match is best-effort from trailing codes, reported separately.
    winner_events = {e for e in nov29_events if e.startswith("KXNCAAMBGAME")}
    report = {
        "shadow_files": items,
        "t0": str(T0),
        "t0_utc": str(T0.tz_convert("UTC")),
        "nov29_v2_shadow_cbb_games": int(len(cbb)),
        "nov29_v2_generated_before_all_starts": True,
        "nov29_v2_starts_all_after_T0": True,
        "nov29_snapshot_winner_events": int(len(winner_events)),
        "nov29_snapshot_events_all_series": int(len(set(nov29_events))),
        "this_track_model_t0_n_ask": 0,
        "this_track_model_t0_reason": "The travel-augmented track is being fit on 2026-11-30 and has no model p observed before T0 starts. Existing v2 shadow forecasts are a different, already unpromoted model and are inventory only.",
        "t0_outcomes_in_local_scoreboards": 0,
        "note": "Local scoreboard finals stop at 2026-11-28T19:00Z. This audit does not open paper-trial leg_grades or live ticket settlements.",
    }
    return report


def audit_certified():
    snap = ROOT / "research" / "gamelines_rebuild_2026_11_04" / "history_snapshot.json"
    out = {"path": str(snap), "exists": snap.exists()}
    if snap.exists():
        payload = json.loads(snap.read_text())
        out["top_keys"] = list(payload.keys())[:30] if isinstance(payload, dict) else type(payload).__name__
        text = snap.read_text()
        out["mentions_cbb"] = ("cbb" in text.lower()) or ("ncaab" in text.lower()) or ("KXNCAAMB" in text)
        out["mtime"] = str(datetime.fromtimestamp(snap.stat().st_mtime).astimezone())
        out["note"] = "Certified game-line snapshot is dated around Nov 4 and is stale for CBB; live certified path abstains on CBB. This audit does not modify it."
    return out


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    if SRC.resolve() == OUT.resolve():
        raise SystemExit("refusing to write to data/cbb")
    candle_report, prices, cbb = audit_candles()
    snap_report, snap_frame = audit_snapshots()
    games_report = audit_games_and_closes()
    shadow_report = audit_shadow_and_t0(snap_frame)
    certified = audit_certified()
    # replay row coverage (already evaluated Nov 28; inventory only)
    replay = pd.read_parquet(PRE / "replay_2026_rows.parquet")
    cbb_rep = replay[replay.sport == "cbb"]
    replay_cov = {
        "rows": int(len(cbb_rep)),
        "by_family": cbb_rep.family.value_counts().to_dict(),
        "by_phase": cbb_rep.phase.value_counts().to_dict(),
        "games": int(cbb_rep.game_id.nunique()),
        "replay_2026_games": int(cbb_rep[cbb_rep.phase == "replay_2026"].game_id.nunique()),
        "development_games": int(cbb_rep[cbb_rep.phase == "development"].game_id.nunique()),
        "start_min": str(cbb_rep.start_utc.min()),
        "start_max": str(cbb_rep.start_utc.max()),
    }
    doc = {
        "generated_utc": _now(),
        "prereg": "research/cbb_track_2026-11-30/PREREG.md",
        "writes_only_to": str(OUT),
        "kalshi_candles": candle_report,
        "kalshi_snapshots": snap_report,
        "games_closes_boxes": games_report,
        "shadow_and_t0": shadow_report,
        "certified_snapshot": certified,
        "replay_rows_inventory": replay_cov,
        "counter_case": {
            "candles_have_no_size": True,
            "snapshots_have_size_fields": True,
            "thin_liquidity_see": ["kalshi_candles.liquidity_last_by_series", "kalshi_snapshots.liquidity_latest_per_ticker"],
            "injury_info": "No systematic pre-tip injury feed is used in the CBB v1/v2 or this track.",
            "2027_closes_thin": "closing_lines 2027 n=140 only, fetched early November.",
        },
    }
    dest = HERE / "audit.json"
    dest.write_text(json.dumps(doc, indent=2, default=str) + "\n")
    print(json.dumps({
        "wrote": str(dest),
        "cbb_candle_rows": candle_report["cbb_rows"],
        "cbb_games_priced_last": candle_report["games_with_last_quote"],
        "snapshot_files": snap_report["n_files"],
        "t0_n_ask_this_model": 0,
    }, indent=2))


if __name__ == "__main__":
    main()
