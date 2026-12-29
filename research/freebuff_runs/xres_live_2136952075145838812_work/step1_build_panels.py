#!/usr/bin/env python3
"""XRES-LIVE-2136952075145838812 step 1: build compact aligned panels.

Read-only sources:
  - work/pm_copy.db (a byte copy of data/pm.db; pm.db itself is never opened)
  - data/odds_api_historical/events + game_snapshots parquet (The Odds API historical)
  - data/raw/grading/espn_*.json (final scores)
  - research/live_game/capture/2026-12-*.jsonl (team abbr -> full name map)
  - research/freebuff_runs/xres2136_work/kalshi_ingame.parquet (2026-27 Kalshi 1-min)

Writes compact parquet extracts to this work dir:
  kalshi_min.parquet, odds_min.parquet, pm_trades.parquet, event_meta.parquet,
  build_summary.json
"""
from __future__ import annotations

import collections
import datetime
import glob
import json
import os
import re
import sqlite3
import time
from zoneinfo import ZoneInfo

import duckdb
import pandas as pd

T0 = time.time()
ROOT = "/workspace/master-betting"
HERE = os.path.dirname(os.path.abspath(__file__))
ET = ZoneInfo("America/New_York")

ODDS_EVENTS = f"{ROOT}/data/odds_api_historical/events/sport=*/*.parquet"
ODDS_SNAPS = f"{ROOT}/data/odds_api_historical/game_snapshots/sport=*/*.parquet"
KALSHI_2026 = f"{ROOT}/research/freebuff_runs/xres2136_work/kalshi_ingame.parquet"
GRADING_GLOB = f"{ROOT}/data/raw/grading/espn_*.json"
CAPTURE_GLOB = f"{ROOT}/research/live_game/capture/2026-12-*.jsonl"
PM_COPY = f"{HERE}/pm_copy.db"

SHARP = ("pinnacle", "betonlineag", "lowvig", "circasports")
MAIN_MKTS = ("h2h", "spreads", "totals")
CAP_MIN = {"nba": 170, "nhl": 180, "nfl": 240, "ncaab": 165, "ncaaf": 240}
K2E = {"nba": {"GSW": "GS", "NOP": "NO", "NYK": "NY", "SAS": "SA", "UTA": "UTAH", "WAS": "WSH"},
       "nhl": {}, "nfl": {"JAC": "JAX", "WAS": "WSH"}}
MON = {m: i + 1 for i, m in enumerate(
    ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"])}
SPORT_MAP = {"NBA": "nba", "NHL": "nhl", "NFL": "nfl", "NCAAB": "ncaab", "NCAAF": "ncaaf"}


def log(m):
    print(f"[{time.time()-T0:6.1f}s] {m}", flush=True)


def norm_name(s):
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def name_tokens(s):
    return {t for t in re.findall(r"[a-z0-9]+", (s or "").lower()) if len(t) >= 4}


def team_name_match(a, b):
    x, y = norm_name(a), norm_name(b)
    if not x or not y:
        return False
    if x == y or x.startswith(y) or y.startswith(x):
        return True
    ta, tb = re.findall(r"[a-z0-9]+", (a or "").lower()), re.findall(r"[a-z0-9]+", (b or "").lower())
    common = name_tokens(a) & name_tokens(b)
    if any(len(t) >= 5 for t in common) or len(common) >= 2:
        return True
    # nickname (last word) equality, e.g. "Heat" vs "Miami Heat"
    if ta and tb and len(ta[-1]) >= 4 and ta[-1] == tb[-1]:
        return True
    return False


def build_team_maps():
    espn = collections.defaultdict(dict)
    for p in sorted(glob.glob(CAPTURE_GLOB)):
        with open(p) as fh:
            for line in fh:
                try:
                    d = json.loads(line)
                except Exception:
                    continue
                if d.get("home_abbr") and d.get("home"):
                    espn[d["league"]][d["home_abbr"]] = d["home"]
                    espn[d["league"]][d["away_abbr"]] = d["away"]
    k2e = {}
    for lg, mp in K2E.items():
        inv = collections.defaultdict(set)
        for e in espn.get(lg, {}):
            inv[e].add(e)
        for k, e in mp.items():
            inv[k].add(e)
        k2e[lg] = dict(inv)
    return espn, k2e


def resolve_abbr(ab, lg, espn, k2e):
    out = set()
    for e in k2e.get(lg, {}).get(ab, set()):
        if e in espn.get(lg, {}):
            out.add(espn[lg][e])
    return out


def split_teams(code, lg, espn, k2e):
    pool = set(espn.get(lg, {})) | set(k2e.get(lg, {}))
    out = []
    for i in range(2, len(code) - 1):
        a, b = code[:i], code[i:]
        if a in pool and b in pool:
            out.append((a, b))
    return out


def main():
    espn, k2e = build_team_maps()
    log(f"team maps espn={ {k: len(v) for k, v in espn.items()} }")

    du = duckdb.connect()
    du.execute("SET memory_limit='1200MB'")
    du.execute("SET threads=2")

    # ---------------- odds events
    odds_ev = du.execute(f"""
        SELECT sport, event_id, commence_time, home_team, away_team
        FROM read_parquet('{ODDS_EVENTS}')
    """).fetchdf()
    odds_ev["commence_dt"] = pd.to_datetime(odds_ev["commence_time"], utc=True, errors="coerce")
    odds_ev["et_date"] = odds_ev["commence_dt"].dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    odds_ev["commence_epoch"] = odds_ev["commence_dt"].map(lambda x: int(x.timestamp()) if pd.notna(x) else None)
    ev_idx = collections.defaultdict(list)
    for r in odds_ev.itertuples(index=False):
        ev_idx[(r.sport, r.et_date)].append(r)
    log(f"odds events={len(odds_ev)}")

    # ---------------- grading finals -> outcome table (2026-27)
    finals = []
    for f in sorted(glob.glob(GRADING_GLOB)):
        try:
            d = json.load(open(f))
            h = d.get("header", {})
            lg = SPORT_MAP.get((h.get("league") or {}).get("abbreviation", "").upper())
            comp = (h.get("competitions") or [{}])[0]
            dt = pd.Timestamp(comp.get("date"))
            if dt.tzinfo is None:
                dt = dt.tz_localize("UTC")
            etd = dt.tz_convert(ET).strftime("%Y-%m-%d")
            status = ((comp.get("status") or {}).get("type") or {}).get("name", "")
            comps = comp.get("competitors") or []
            if not lg or len(comps) < 2:
                continue
            home = away = None
            hs = as_ = None
            for c in comps:
                nm = (c.get("team") or {}).get("displayName")
                sc = c.get("score")
                try:
                    sc = int(sc)
                except Exception:
                    sc = None
                if c.get("homeAway") == "home":
                    home, hs = nm, sc
                else:
                    away, as_ = nm, sc
            if home and away:
                finals.append(dict(league=lg, et_date=etd, home=home, away=away,
                                   home_score=hs, away_score=as_, status=status))
        except Exception:
            continue
    log(f"grading finals rows={len(finals)}")

    # match finals to odds event ids (sport+ET date +-1 day)
    final_by_event = {}
    for g in finals:
        dt0 = datetime.date.fromisoformat(g["et_date"])
        hit = None
        for delta in (0, -1, 1):
            d2 = (dt0 + datetime.timedelta(days=delta)).isoformat()
            cands = []
            for r in ev_idx.get((g["league"], d2), []):
                if (team_name_match(g["home"], r.home_team) and team_name_match(g["away"], r.away_team)) or \
                   (team_name_match(g["home"], r.away_team) and team_name_match(g["away"], r.home_team)):
                    cands.append(r)
            if len(cands) == 1:
                hit = cands[0]
                break
        if hit is not None:
            final_by_event[hit.event_id] = g
    log(f"grading finals matched to odds events={len(final_by_event)}")

    # ---------------- 2026-27 Kalshi 1-min from candle caches (already parsed by xres2136)
    k26 = du.execute(f"""
        SELECT league, et_date, event_id, commence, side_k, market, floor,
               odds_outcome, odds_point, ts, bid, ask, mid, vol, spread, src
        FROM read_parquet('{KALSHI_2026}')
    """).fetchdf()
    k26["commence_dt"] = pd.to_datetime(k26["commence"], utc=True, errors="coerce")
    k26["commence_epoch"] = k26["commence_dt"].map(lambda x: int(x.timestamp()) if pd.notna(x) else None)
    k26 = k26[k26["event_id"].isin(ev_idx_flat := {r.event_id for r in odds_ev.itertuples(index=False)})].copy()
    # keep only in-game window 0..cap (+2 min slack for bar close)
    cap = k26["league"].map(CAP_MIN).fillna(170)
    k26 = k26[(k26["ts"] >= k26["commence_epoch"]) & (k26["ts"] <= k26["commence_epoch"] + cap * 60 + 120)].copy()
    k26["season"] = "26-27"
    log(f"kalshi 2026-27 in-game rows={len(k26)} events={k26['event_id'].nunique()}")
    keep26 = ["league", "season", "et_date", "event_id", "market", "odds_outcome", "side_k",
              "odds_point", "ts", "bid", "ask", "mid", "vol"]
    k26 = k26[keep26].copy()

    # ---------------- pm copy: Kalshi 1-min bars for 2024-25 / 2025-26
    con = sqlite3.connect(f"file:{PM_COPY}?mode=ro", uri=True)
    con.execute("PRAGMA query_only=ON")
    kmkt = con.execute("""
        SELECT DISTINCT m.market_id, m.event_id, m.sport, m.team, m.result, m.season
        FROM pm_markets m JOIN pm_prices p ON p.venue=m.venue AND p.market_id=m.market_id
        WHERE p.venue='kalshi' AND p.interval=1 AND m.kind='outcome'
    """).fetchall()
    kmkt = [r for r in kmkt if re.match(r"^KX(NBA|NHL|NFL)GAME-", r[0])]
    log(f"pm kalshi bar markets={len(kmkt)}")

    # group into kalshi events
    kev = collections.defaultdict(list)
    for mid, eid, sp, team, res, sea in kmkt:
        kev[(SPORT_MAP.get(sp, sp.lower()), eid)].append((mid, team, res))

    # match kalshi events -> odds event (sport + ET date +-1, ticker abbr split)
    k_match = {}
    match_stats = collections.Counter()
    for (lg, eid), v in kev.items():
        m = re.match(r"^KX(?:NBA|NHL|NFL)GAME-(\d{2})([A-Z]{3})(\d{2})", eid)
        if not m:
            continue
        dt = datetime.date(2000 + int(m.group(1)), MON[m.group(2)], int(m.group(3)))
        code = eid.split("-")[1][7:]
        splits = split_teams(code, lg, espn, k2e)
        hit = None
        for delta in (0, -1, 1):
            d2 = (dt + datetime.timedelta(days=delta)).isoformat()
            cands = []
            for r in ev_idx.get((lg, d2), []):
                ok = False
                if splits:
                    a, b = splits[0]
                    na, nb = resolve_abbr(a, lg, espn, k2e), resolve_abbr(b, lg, espn, k2e)
                    if na and nb and ((any(team_name_match(x, r.home_team) for x in na) and any(team_name_match(x, r.away_team) for x in nb)) or
                                      (any(team_name_match(x, r.away_team) for x in na) and any(team_name_match(x, r.home_team) for x in nb))):
                        ok = True
                if not ok:
                    teams = [t for _, t, _ in v if t]
                    if len(teams) >= 2 and ((team_name_match(teams[0], r.home_team) and team_name_match(teams[1], r.away_team)) or
                                            (team_name_match(teams[0], r.away_team) and team_name_match(teams[1], r.home_team))):
                        ok = True
                if ok:
                    cands.append(r)
            if len(cands) >= 1:
                hit = cands[0]
                break
        if hit is not None:
            k_match[(lg, eid)] = hit
            match_stats["matched"] += 1
        else:
            match_stats["unmatched"] += 1
    log(f"pm kalshi events matched={dict(match_stats)}")

    # pull in-game bars for matched markets
    rows = []
    for (lg, eid), hit in k_match.items():
        comm = int(hit.commence_epoch)
        cap_s = CAP_MIN[lg] * 60 + 120
        parts = kev[(lg, eid)]
        for mid, team, res in parts:
            ok = con.execute(
                "SELECT ts, yes_bid, yes_ask, last, volume FROM pm_prices WHERE venue='kalshi' AND market_id=? AND interval=1 AND ts>=? AND ts<=? ORDER BY ts",
                (mid, comm - 60, comm + cap_s),
            ).fetchall()
            if not ok:
                continue
            # side outcome mapping
            ab = mid.rsplit("-", 1)[-1]
            names = resolve_abbr(ab, lg, espn, k2e) | ({team} if team else set())
            outcom = None
            for nm in names:
                if team_name_match(nm, hit.home_team):
                    outcom = hit.home_team
                    break
                if team_name_match(nm, hit.away_team):
                    outcom = hit.away_team
                    break
            if outcom is None or not team_name_match(team or "", outcom):
                if team_name_match(team or "", hit.home_team):
                    outcom = hit.home_team
                elif team_name_match(team or "", hit.away_team):
                    outcom = hit.away_team
            if outcom is None:
                continue
            r_yes = None if res not in ("yes", "no") else (1 if res == "yes" else 0)
            # pm.db Kalshi candle scale: almost all rows are stored at prob/100 (two sides sum ~0.01);
            # a few markets are already at 1x. Detect per market from max ask.
            asks = [x[2] for x in ok if x[2] is not None]
            scale = 100.0 if (asks and max(asks) <= 0.02) else 1.0
            hdt = datetime.date.fromisoformat(hit.et_date)
            if lg in ("nba", "nhl"):
                season = "24-25" if hdt < datetime.date(2025, 7, 1) else ("25-26" if hdt < datetime.date(2026, 7, 1) else "26-27")
            else:
                season = "25-26" if hdt < datetime.date(2026, 2, 15) else "26-27"
            for ts, b, a, last, vol in ok:
                if b is not None:
                    b = min(1.0, max(0.0, b * scale))
                if a is not None:
                    a = min(1.0, max(0.0, a * scale))
                if last is not None:
                    last = min(1.0, max(0.0, last * scale))
                midv = None
                if b is not None and a is not None:
                    midv = (b + a) / 2.0
                elif last is not None:
                    midv = last
                rows.append((lg, season, hit.et_date, hit.event_id, "h2h", outcom, ab, None,
                             int(ts), b, a, midv, vol))
    k25 = pd.DataFrame(rows, columns=keep26)
    k25 = k25.dropna(subset=["mid"])
    log(f"kalshi 2024-26 in-game rows={len(k25)} events={k25['event_id'].nunique()}")

    # results for k25: map (event_id, odds_outcome) -> result via k_match and pm result
    res_map = {}
    for (lg, eid), hit in k_match.items():
        for mid, team, res in kev[(lg, eid)]:
            if res not in ("yes", "no"):
                continue
            ab = mid.rsplit("-", 1)[-1]
            names = resolve_abbr(ab, lg, espn, k2e) | ({team} if team else set())
            outcom = None
            for nm in names:
                if team_name_match(nm, hit.home_team):
                    outcom = hit.home_team
                    break
                if team_name_match(nm, hit.away_team):
                    outcom = hit.away_team
                    break
            if outcom is None and team_name_match(team or "", hit.home_team):
                outcom = hit.home_team
            elif outcom is None and team_name_match(team or "", hit.away_team):
                outcom = hit.away_team
            if outcom:
                res_map[(hit.event_id, outcom)] = 1 if res == "yes" else 0

    # 2026-27 results: use grading finals scores
    meta_rows = []
    ev_seen = {}
    for r in k26.itertuples(index=False):
        ev_seen.setdefault(r.event_id, (r.league, r.et_date))
    for r in k25.itertuples(index=False):
        ev_seen.setdefault(r.event_id, (r.league, r.et_date))
    log(f"total events with kalshi 1-min={len(ev_seen)}")


    # build meta from k25/k26 frames
    ev_frames = []
    for df_ in (k25, k26):
        ev_frames.append(df_[["league", "season", "et_date", "event_id"]].drop_duplicates())
    ev_all = pd.concat(ev_frames).drop_duplicates(subset=["event_id"])
    odds_lookup = odds_ev.set_index("event_id")[["commence_dt", "commence_epoch", "home_team", "away_team", "sport"]]
    meta = ev_all.join(odds_lookup, on="event_id", how="left")
    hf, af, hk, ak = [], [], [], []
    for r in meta.itertuples(index=False):
        g = final_by_event.get(r.event_id)
        hf.append(g["home_score"] if g else None)
        af.append(g["away_score"] if g else None)
        k0 = res_map.get((r.event_id, r.home_team))
        k1 = res_map.get((r.event_id, r.away_team))
        hk.append(k0)
        ak.append(k1)
    meta["final_home"] = hf
    meta["final_away"] = af
    meta["kalshi_res_home"] = hk
    meta["kalshi_res_away"] = ak
    log(f"event_meta rows={len(meta)} with finals={meta['final_home'].notna().sum()} with kalshi_res={meta['kalshi_res_home'].notna().sum()}")

    # ---------------- sharp book in-game snapshots for matched events
    ids = list(ev_seen.keys())
    du.register("ev_ids", pd.DataFrame({"event_id": ids}))
    sharp_sql = ",".join(f"'{b}'" for b in SHARP)
    mkts_sql = ",".join(f"'{m}'" for m in MAIN_MKTS)
    odds_snaps = du.execute(f"""
        SELECT s.sport, s.event_id, s.commence_time, s.snapshot_ts, s.bookmaker, s.market,
               s.outcome, s.point, s.price, s.market_last_update, s.book_last_update
        FROM read_parquet('{ODDS_SNAPS}') s
        JOIN ev_ids i ON i.event_id = s.event_id
        WHERE s.bookmaker IN ({sharp_sql}) AND s.market IN ({mkts_sql})
          AND epoch(CAST(s.snapshot_ts AS TIMESTAMP)) - epoch(CAST(s.commence_time AS TIMESTAMP)) BETWEEN 0 AND 25200
    """).fetchdf()
    if len(odds_snaps):
        odds_snaps["sport"] = odds_snaps["sport"].str.lower()
        comm = pd.to_datetime(odds_snaps["commence_time"], utc=True, errors="coerce")
        snap = pd.to_datetime(odds_snaps["snapshot_ts"], utc=True, errors="coerce")
        off_min = (snap - comm).dt.total_seconds() / 60.0
        capser = odds_snaps["sport"].map(CAP_MIN).fillna(200)
        odds_snaps = odds_snaps[(off_min >= 0) & (off_min <= capser)].copy()
    log(f"sharp in-game snapshot rows={len(odds_snaps)} events={odds_snaps['event_id'].nunique()}")

    # ---------------- Polymarket trades matched to overlap games
    pm_mkts = con.execute("""
        SELECT venue, market_id, sport, kind, team, game_start, result, season, metadata
        FROM pm_markets
        WHERE venue='polymarket' AND kind='outcome'
    """).fetchall()
    log(f"pm outcome markets={len(pm_mkts)}")
    pm_rows = []
    pm_matched_mkts = 0
    for ven, mid, sp, kind, team, gs, res, sea, meta_s in pm_mkts:
        lg = SPORT_MAP.get(sp, sp.lower())
        gst = None
        if gs:
            try:
                gst = pd.Timestamp(gs)
                if gst.tzinfo is None:
                    gst = gst.tz_localize("UTC")
            except Exception:
                gst = None
        if gst is None:
            continue
        # find matched kalshi event on same ET date +-1 with team matching
        etd = gst.tz_convert(ET).strftime("%Y-%m-%d")
        hit = None
        for delta in (0, -1, 1):
            d2 = (datetime.date.fromisoformat(etd) + datetime.timedelta(days=delta)).isoformat()
            for r in ev_idx.get((lg, d2), []):
                if r.event_id not in ev_seen:
                    continue
                if team_name_match(team or "", r.home_team) or team_name_match(team or "", r.away_team):
                    hit = r
                    break
            if hit is not None:
                break
        if hit is None:
            continue
        outcom = None
        if team_name_match(team or "", hit.home_team):
            outcom = hit.home_team
        elif team_name_match(team or "", hit.away_team):
            outcom = hit.away_team
        if outcom is None:
            continue
        comm = int(hit.commence_epoch)
        cap_s = CAP_MIN[lg] * 60 + 120
        tr = con.execute(
            "SELECT CAST(ts AS INTEGER), price, size, taker_side FROM pm_trades WHERE venue='polymarket' AND market_id=? AND CAST(ts AS INTEGER)>=? AND CAST(ts AS INTEGER)<=? ORDER BY CAST(ts AS INTEGER)",
            (mid, comm - 600, comm + cap_s),
        ).fetchall()
        if not tr:
            continue
        pm_matched_mkts += 1
        for ts, price, size, side in tr:
            pm_rows.append((lg, hit.et_date, hit.event_id, outcom, team, int(ts), price, size, side,
                            None if res not in ("yes", "no") else (1 if res == "yes" else 0)))
    pm_tr = pd.DataFrame(pm_rows, columns=["league", "et_date", "event_id", "outcome", "pm_team",
                                           "ts", "price", "size", "taker_side", "result"])
    log(f"pm trades matched in-game window={len(pm_tr)} events={pm_tr['event_id'].nunique() if len(pm_tr) else 0} mkts={pm_matched_mkts}")

    # kalshi result column attach for k25/k26
    k25["result_yes"] = [None] * len(k25)
    if len(k25):
        k25["result_yes"] = [res_map.get((e, o), None) for e, o in zip(k25["event_id"], k25["odds_outcome"])]
    k26["result_yes"] = [None] * len(k26)
    if len(k26):
        # h2h result from finals; spreads/totals settled later in analysis
        mfin = meta.set_index("event_id")
        vals = []
        for r in k26.itertuples(index=False):
            if r.event_id not in mfin.index:
                vals.append(None)
                continue
            mr = mfin.loc[r.event_id]
            if pd.isna(mr.get("final_home", None)) or pd.isna(mr.get("final_away", None)):
                vals.append(None)
                continue
            if r.market == "h2h":
                if r.odds_outcome == mr["home_team"]:
                    vals.append(1 if mr["final_home"] > mr["final_away"] else 0)
                elif r.odds_outcome == mr["away_team"]:
                    vals.append(1 if mr["final_away"] > mr["final_home"] else 0)
                else:
                    vals.append(None)
            else:
                vals.append(None)
        k26["result_yes"] = vals

    kal = pd.concat([k25, k26], ignore_index=True)
    kal = kal.merge(meta[["event_id", "commence_epoch", "home_team", "away_team", "final_home", "final_away"]],
                    on="event_id", how="left")
    # save
    kal.to_parquet(f"{HERE}/kalshi_min.parquet", index=False)
    odds_snaps.to_parquet(f"{HERE}/odds_min.parquet", index=False)
    pm_tr.to_parquet(f"{HERE}/pm_trades.parquet", index=False)
    meta.to_parquet(f"{HERE}/event_meta.parquet", index=False)

    summary = {
        "kalshi_rows": int(len(kal)),
        "kalshi_by_season": kal.groupby(["season", "league"]).size().to_dict(),
        "kalshi_events_by_season": kal.groupby(["season", "league"])["event_id"].nunique().to_dict(),
        "kalshi_markets": kal["market"].value_counts().to_dict(),
        "odds_sharp_rows": int(len(odds_snaps)),
        "odds_sharp_events": int(odds_snaps["event_id"].nunique()) if len(odds_snaps) else 0,
        "odds_sharp_by_book": odds_snaps["bookmaker"].value_counts().to_dict() if len(odds_snaps) else {},
        "odds_sharp_by_market": odds_snaps["market"].value_counts().to_dict() if len(odds_snaps) else {},
        "odds_events_with_ingame_sharp": int(odds_snaps["event_id"].nunique()) if len(odds_snaps) else 0,
        "pm_trades_rows": int(len(pm_tr)),
        "pm_events": int(pm_tr["event_id"].nunique()) if len(pm_tr) else 0,
        "pm_by_league": pm_tr.groupby("league")["event_id"].nunique().to_dict() if len(pm_tr) else {},
        "meta_events": int(len(meta)),
        "meta_with_finals": int(meta["final_home"].notna().sum()),
        "meta_with_kalshi_res": int(meta["kalshi_res_home"].notna().sum()),
        "runtime_s": round(time.time() - T0, 1),
    }
    # make JSON-safe (tuple keys)
    summary["kalshi_by_season"] = {f"{k[0]}|{k[1]}": int(v) for k, v in summary["kalshi_by_season"].items()}
    summary["kalshi_events_by_season"] = {f"{k[0]}|{k[1]}": int(v) for k, v in summary["kalshi_events_by_season"].items()}
    with open(f"{HERE}/build_summary.json", "w") as fh:
        json.dump(summary, fh, indent=1, default=str)
    log("wrote panels: " + json.dumps(summary)[:900])


if __name__ == "__main__":
    main()
