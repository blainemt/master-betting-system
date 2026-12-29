#!/usr/bin/env python3
"""XRES-LIVE cross-venue lead-lag — Step 1: build matched in-game panel.

Read-only inputs:
  - Kalshi 60s candle caches (research/strategy_lab/exp37|exp40_cache,
    research/nhl/cos050_cos051_2026-12-22/candles,
    research/live_game/forward/*/kalshi_hist/candles,
    research/live_game/ncaab_forward/kalshi_hist/candles)
  - The Odds API game_snapshots (data/odds_api_historical/game_snapshots)
  - ESPN abbr->name map from research/live_game/capture/*.jsonl

Outputs (work dir only):
  kalshi_ingame.parquet, books_ingame.parquet, matches.parquet, step1_summary.json
"""
from __future__ import annotations

import collections
import glob
import gzip
import json
import os
import re
import time
from datetime import datetime, timezone

import duckdb
import pandas as pd

T0 = time.time()
ROOT = "/workspace/master-betting"
HERE = os.path.join(ROOT, "research", "freebuff_runs", "xres2136_work")
SNAP_GLOB = os.path.join(ROOT, "data/odds_api_historical/game_snapshots/sport=*/*.parquet")

SHARP = ("pinnacle", "betonlineag", "lowvig", "circa")
MAIN_MKTS = ("h2h", "spreads", "totals")
SEASON_MIN = "2026-09-01"
CAP_MIN = {"nba": 170, "nhl": 180, "nfl": 240, "ncaab": 165}

# Kalshi ticker abbr -> ESPN abbr (per league). Derived from lockalts/contract_mapping.py
# inverses + observed Kalshi tickers; NHL needs none (capture uses same codes).
K2E = {
    "nba": {"GSW": "GS", "NOP": "NO", "NYK": "NY", "SAS": "SA", "UTA": "UTAH", "WAS": "WSH"},
    "nhl": {},
    "nfl": {"JAC": "JAX", "WAS": "WSH"},
    "ncaab": {},
}

MONTH = {m: i + 1 for i, m in enumerate(
    ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"])}


def log(msg: str) -> None:
    print(f"[{time.time() - T0:7.1f}s] {msg}", flush=True)


def norm_name(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def name_tokens(s: str) -> set:
    return {t for t in re.findall(r"[a-z0-9]+", (s or "").lower()) if len(t) >= 4}


def team_name_match(espn_full: str, odds_full: str) -> bool:
    """Soft equality between an ESPN-style full name and an Odds-API full name."""
    a, b = norm_name(espn_full), norm_name(odds_full)
    if not a or not b:
        return False
    if a == b or a.startswith(b) or b.startswith(a):
        return True
    common = name_tokens(espn_full) & name_tokens(odds_full)
    if any(len(t) >= 5 for t in common) or len(common) >= 2:
        return True
    return False


def resolve_leg_names(leg: str, lg: str, k2e, espn) -> set:
    out = set()
    for e in resolve_kalshi_abbr(leg, lg, k2e, espn):
        if e in espn.get(lg, {}):
            out.add(espn[lg][e])
    return out


def assign_teams(a: str, b: str, lg: str, k2e, espn, home: str, away: str):
    """Match both Kalshi team legs to an odds event. Returns (name_a, name_b) or None."""
    na, nb = resolve_leg_names(a, lg, k2e, espn), resolve_leg_names(b, lg, k2e, espn)
    if not na or not nb:
        return None
    for xa in sorted(na):
        if not team_name_match(xa, home):
            continue
        for xb in sorted(nb):
            if team_name_match(xb, away):
                return (xa, xb)
    for xa in sorted(na):
        if not team_name_match(xa, away):
            continue
        for xb in sorted(nb):
            if team_name_match(xb, home):
                return (xa, xb)
    return None


# ---------------------------------------------------------------- team maps
def build_team_maps():
    """league -> dict: espn_abbr -> full name; plus kalshi_abbr -> set(espn_abbr)."""
    espn = collections.defaultdict(dict)
    for p in sorted(glob.glob(os.path.join(ROOT, "research/live_game/capture/2026-12-*.jsonl"))):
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


def split_teams(teams: str, pool: set) -> list:
    out = []
    for i in range(2, len(teams) - 1):
        a, b = teams[:i], teams[i:]
        if a in pool and b in pool:
            out.append((a, b))
    return out


def resolve_kalshi_abbr(leg: str, lg: str, k2e, espn) -> set:
    """Kalshi abbr -> candidate ESPN abbrs."""
    if leg in k2e.get(lg, {}):
        return set(k2e[lg][leg])
    # NCAAB fallback: unique suffix/prefix relation with an ESPN abbr (>=3 chars)
    if lg == "ncaab" and len(leg) >= 3:
        cands = [e for e in espn.get(lg, {}) if len(e) >= 3 and (e.endswith(leg) or leg.endswith(e))]
        if len(cands) == 1:
            return {cands[0]}
    return set()


# ---------------------------------------------------------------- kalshi parse
FILE_RE = re.compile(
    r"^(?:ig_|cd1_)?(KX(?:NHL|NBA|NFL|NCAAMB)(?:GAME|SPREAD|TOTAL))-"
    r"(\d{2})([A-Z]{3})(\d{2})([A-Z0-9]+?)(?:-([A-Z0-9]+))?(?:_(\d+))?\.json(?:\.gz)?$")


def league_of(series: str) -> str:
    if series.startswith("KXNCAAMB"):
        return "ncaab"
    if series.startswith("KXNBA"):
        return "nba"
    if series.startswith("KXNHL"):
        return "nhl"
    return "nfl"


def _row(c) -> tuple | None:
    try:
        if isinstance(c, (list, tuple)):
            if len(c) < 3:
                return None
            return (int(c[0]), float(c[1]), float(c[2]),
                    float(c[3]) if len(c) > 3 else 0.0)
        ts = c.get("end_period_ts") or c.get("ts")
        if "yes_bid" in c:
            return (int(ts), float(c["yes_bid"].get("close_dollars")),
                    float(c["yes_ask"].get("close_dollars")), float(c.get("volume_fp") or 0))
        return (int(ts), float(c.get("bid")), float(c.get("ask")), float(c.get("vol") or 0))
    except (TypeError, ValueError, AttributeError):
        return None


def parse_candles(path: str) -> list:
    """Return list of (side_part_or_None, [(ts,bid,ask,vol)]) groups from one file."""
    op = gzip.open if path.endswith(".gz") else open
    with op(path, "rt") as fh:
        data = json.load(fh)
    if isinstance(data, dict) and "candlesticks" in data:
        rows = []
        for c in data["candlesticks"]:
            r = _row(c)
            if r:
                rows.append(r)
        return [(None, rows)]
    if isinstance(data, dict):
        # ticker -> list  (ncaab): side_part = suffix after last '-'
        out = []
        for tk, lst in data.items():
            sp = tk.rsplit("-", 1)[-1] if "-" in tk else None
            rows = [r for r in (_row(c) for c in lst) if r]
            if rows:
                out.append((sp, rows))
        return out
    if isinstance(data, list):
        rows = [r for r in (_row(c) for c in data) if r]
        return [(None, rows)]
    return []


def load_kalshi_games(espn, k2e):
    """Parse all candle files -> list of game dicts + candle payload keyed by game."""
    dirs = [
        # exp40 (ig_) is the in-game cache; exp37 (cd1_) is pregame-only and is
        # processed second purely to union any leftover coverage.
        (os.path.join(ROOT, "research/strategy_lab/exp40_cache"), "exp40"),
        (os.path.join(ROOT, "research/strategy_lab/exp37_cache"), "exp37"),
        (os.path.join(ROOT, "research/nhl/cos050_cos051_2026-12-22/candles"), "cos050"),
        (os.path.join(ROOT, "research/live_game/forward/dec17_22_2026-12-22/kalshi_hist/candles"), "fwd1722"),
        (os.path.join(ROOT, "research/live_game/forward/dec23_2026-12-23/kalshi_hist/candles"), "fwd23"),
        (os.path.join(ROOT, "research/live_game/forward/dec25_2026-12-25/kalshi_hist/candles"), "fwd25"),
        (os.path.join(ROOT, "research/live_game/forward/dec26_2026-12-26/kalshi_hist/candles"), "fwd26"),
        (os.path.join(ROOT, "research/live_game/ncaab_forward/kalshi_hist/candles"), "ncaabfwd"),
    ]
    games = collections.OrderedDict()   # key -> dict
    n_files = n_bad = 0
    skip = collections.Counter()
    for d, src in dirs:
        if not os.path.isdir(d):
            log(f"skip missing {d}")
            continue
        for fn in sorted(os.listdir(d)):
            m = FILE_RE.match(fn)
            if not m:
                if fn.endswith((".json", ".json.gz")) and not fn.startswith(("all_", "m_")):
                    skip["file_regex_nomatch"] += 1
                continue
            n_files += 1
            series, yy, mon, dd, teams, side_part_fn, epoch = m.groups()
            mkt = re.sub(r"^KX(?:NHL|NBA|NFL|NCAAMB)", "", series)   # GAME / SPREAD / TOTAL
            lg = league_of(series)
            y = 2000 + int(yy)
            et_date = f"{y:04d}-{MONTH[mon]:02d}-{int(dd):02d}"
            pool = set(espn.get(lg, {})) | set(k2e.get(lg, {}))
            splits = split_teams(teams, pool)
            if not splits and lg == "ncaab":
                for i in range(3, len(teams) - 2):
                    a, b = teams[:i], teams[i:]
                    if resolve_kalshi_abbr(a, lg, k2e, espn) and resolve_kalshi_abbr(b, lg, k2e, espn):
                        splits.append((a, b))
            if not splits:
                n_bad += 1
                skip["no_split"] += 1
                continue
            try:
                groups = parse_candles(os.path.join(d, fn))
            except Exception:
                n_bad += 1
                skip["parse_err"] += 1
                if skip["parse_err"] <= 5:
                    skip[f"parse_err@{src}:{fn}"] += 1
                continue
            if not groups:
                n_bad += 1
                skip["empty"] += 1
                continue
            for side_part, cands in groups:
                side_part = side_part or side_part_fn
                # side / floor parsing
                floor = None
                side_k = None
                if mkt == "GAME":
                    if not side_part:
                        n_bad += 1
                        skip["game_no_side"] += 1
                        continue
                    if side_part not in pool and not resolve_kalshi_abbr(side_part, lg, k2e, espn):
                        n_bad += 1
                        skip["game_side_unknown"] += 1
                        continue
                    side_k = side_part
                elif mkt == "TOTAL":
                    if side_part is None or not side_part.isdigit():
                        n_bad += 1
                        skip["total_bad_side"] += 1
                        continue
                    floor = int(side_part) - 0.5
                    side_k = "Over"
                else:  # SPREAD
                    if side_part is None:
                        n_bad += 1
                        skip["spread_no_side"] += 1
                        continue
                    mm = re.fullmatch(r"([A-Z]+)(\d+)", side_part)
                    if not mm:
                        n_bad += 1
                        skip["spread_bad_side"] += 1
                        continue
                    side_k = mm.group(1)
                    floor = int(mm.group(2)) - 0.5
                    if side_k not in pool and not resolve_kalshi_abbr(side_k, lg, k2e, espn):
                        n_bad += 1
                        skip["spread_side_unknown"] += 1
                        continue
                key = (lg, et_date, teams, mkt, side_k, floor)
                if key in games:
                    have = {c[0]: c for c in games[key]["candles"]}
                    for c in cands:
                        have.setdefault(c[0], c)
                    games[key]["candles"] = sorted(have.values())
                    skip["merged_dup"] += 1
                    continue
                if len(cands) < 30:
                    n_bad += 1
                    skip["short_candles"] += 1
                    continue
                skip["kept"] += 1
                games[key] = dict(key=key, lg=lg, et_date=et_date, teams=teams, splits=splits,
                                  mkt=mkt, side_k=side_k, floor=floor, src=src, candles=cands,
                                  epoch=int(epoch) if epoch else None)
    log(f"kalshi files parsed={n_files} games={len(games)} skipped={n_bad} {dict(skip)}")
    return games


# ---------------------------------------------------------------- odds events + snapshots
def load_odds_events():
    con = duckdb.connect()
    df = con.execute(f"""
        SELECT sport, event_id, commence_time, home_team, away_team
        FROM read_parquet('{os.path.join(ROOT, 'data/odds_api_historical/events/sport=*/*.parquet')}')
        WHERE commence_time >= '{SEASON_MIN}'
    """).fetchdf()
    con.close()
    df["et_date"] = pd.to_datetime(df["commence_time"], utc=True).dt.tz_convert(
        "America/New_York").dt.strftime("%Y-%m-%d")
    return df


def match_games(games, odds_ev, espn, k2e):
    """Match kalshi game keys -> odds event_id."""
    by = collections.defaultdict(list)
    for _, r in odds_ev.iterrows():
        by[(r["sport"], r["et_date"])].append(r)
    # also allow +-1 day for late-night ET rollover
    matches = {}
    stats = collections.Counter()
    for key, g in games.items():
        lg, et_date, teams = key[0], key[1], key[2]
        pool = set(espn.get(lg, {})) | set(k2e.get(lg, {}))
        splits = g["splits"]
        # exact ET date first, then +-1 day (back-to-back same-pair games exist)
        hit = None
        for d_off in (0, -1, 1):
            dt = (pd.Timestamp(et_date) + pd.Timedelta(days=d_off)).strftime("%Y-%m-%d")
            day_cands = by.get((lg, dt), [])
            found = None
            for a, b in splits:
                for r in day_cands:
                    if assign_teams(a, b, lg, k2e, espn, r["home_team"], r["away_team"]):
                        if found is None:
                            found = r
                        elif r["event_id"] != found["event_id"]:
                            found = "AMBIG"
                            break
                if isinstance(found, str):
                    break
            if isinstance(found, str):
                hit = "AMBIG"
                break
            if found is not None:
                hit = found
                break
        if hit is None:
            stats["no_match" if any(
                by.get((lg, (pd.Timestamp(et_date) + pd.Timedelta(days=d)).strftime("%Y-%m-%d")))
                for d in (0, -1, 1)) else "no_odds_date"] += 1
        elif isinstance(hit, str):
            stats["ambiguous"] += 1
        else:
            stats["matched"] += 1
            matches[key] = dict(event_id=hit["event_id"], commence=hit["commence_time"],
                                home=hit["home_team"], away=hit["away_team"], sport=hit["sport"])
    log(f"match stats: {dict(stats)}")
    return matches


def load_books(matched_ids):
    con = duckdb.connect()
    ids = list(matched_ids)
    if not ids:
        return pd.DataFrame()
    idlist = ",".join(f"'{i}'" for i in ids)
    sharp = ", ".join(f"'{b}'" for b in SHARP)
    mkts = ", ".join(f"'{m}'" for m in MAIN_MKTS)
    df = con.execute(f"""
        SELECT sport, event_id, commence_time, snapshot_ts, bookmaker, market, outcome,
               point, price, market_last_update, book_last_update
        FROM read_parquet('{SNAP_GLOB}')
        WHERE bookmaker IN ({sharp}) AND market IN ({mkts})
          AND event_id IN ({idlist})
    """).fetchdf()
    con.close()
    if df.empty:
        return df
    for c in ("commence_time", "snapshot_ts", "market_last_update", "book_last_update"):
        df[c] = pd.to_datetime(df[c], utc=True, errors="coerce")
    cap = df["sport"].map(CAP_MIN)
    off = (df["snapshot_ts"] - df["commence_time"]).dt.total_seconds() / 60.0
    df = df[(off >= 0) & (off <= cap)].copy()
    df["off_min"] = off[(off >= 0) & (off <= cap)]
    return df


def american_to_prob(x: float) -> float:
    if pd.isna(x):
        return float("nan")
    if x > 0:
        return 100.0 / (x + 100.0)
    return -x / (-x + 100.0)


def devig_consensus(df: pd.DataFrame) -> pd.DataFrame:
    """Per (event, snapshot, market, point_key, outcome): two-way devig per book, mean across sharp books."""
    if df.empty:
        return df
    df = df.copy()
    df["prob"] = df["price"].apply(american_to_prob)
    df["point_key"] = df["point"].abs().round(1).fillna(-999.0)   # h2h -> -999
    gcols = ["event_id", "snapshot_ts", "market", "point_key", "bookmaker"]
    df["grp"] = df.groupby(gcols, sort=False).ngroup()
    cnt = df.groupby("grp")["outcome"].transform("nunique")
    two = df[(df.groupby("grp")["outcome"].transform("size") == 2) & (cnt == 2)].copy()
    if two.empty:
        return two
    tot = two.groupby("grp")["prob"].transform("sum")
    two["p_dev"] = two["prob"] / tot
    keys = ["event_id", "snapshot_ts", "market", "point_key", "outcome"]
    agg = (two.groupby(keys, sort=False)
           .agg(prob=("p_dev", "mean"), n_books=("bookmaker", "nunique"),
                market_last_update=("market_last_update", "max"),
                sport=("sport", "first"), commence_time=("commence_time", "first"),
                point_signed=("point", "first"))
           .reset_index())
    pin = two[two["bookmaker"] == "pinnacle"].groupby(keys, sort=False).agg(
        prob_pinnacle=("p_dev", "first"),
        pinnacle_last_update=("market_last_update", "max")).reset_index()
    agg = agg.merge(pin, on=keys, how="left")
    return agg


def main():
    os.makedirs(HERE, exist_ok=True)
    espn, k2e = build_team_maps()
    log(f"team maps: nba={len(espn['nba'])} nhl={len(espn['nhl'])} nfl={len(espn['nfl'])} ncaab={len(espn['ncaab'])}")

    odds_ev = load_odds_events()
    log(f"odds events since {SEASON_MIN}: {len(odds_ev)}")

    games = load_kalshi_games(espn, k2e)
    matches = match_games(games, odds_ev, espn, k2e)

    # ---- kalshi in-game rows for matched games
    krows = []
    for key, g in games.items():
        mt = matches.get(key)
        if not mt:
            continue
        lg = g["lg"]
        commence = pd.Timestamp(mt["commence"]).tz_convert("UTC")
        cap = pd.Timedelta(minutes=CAP_MIN[lg])
        # resolve side -> odds outcome / point
        if g["mkt"] == "GAME":
            mk, outcome_names, odds_point = "h2h", None, None
        elif g["mkt"] == "TOTAL":
            mk, odds_point = "totals", g["floor"]
            outcome_names = None
        else:
            mk, odds_point = "spreads", -(g["floor"] if g["floor"] is not None else 0)
            outcome_names = None
        # side team full name (for h2h/spread): resolve via bijection with event teams
        side_full = None
        if g["side_k"] != "Over":
            assigned = used_split = None
            for a, b in g["splits"]:
                if g["side_k"] not in (a, b):
                    continue
                r = assign_teams(a, b, lg, k2e, espn, mt["home"], mt["away"])
                if r:
                    assigned, used_split = r, (a, b)
                    break
            if not assigned:
                continue
            side_full = assigned[0] if g["side_k"] == used_split[0] else assigned[1]
            outcome_name = side_full
        else:
            outcome_name = "Over"
        if mk == "h2h":
            odds_point = None
        elif mk == "spreads":
            odds_point = -(g["floor"])
        else:
            odds_point = g["floor"]
        for ts, bid, ask, vol in g["candles"]:
            t = pd.Timestamp(ts, unit="s", tz="UTC")
            if t < commence or t > commence + cap:
                continue
            if not (0 < bid < 1 and 0 < ask < 1) or ask < bid or (ask - bid) > 0.15:
                continue
            krows.append(dict(
                league=lg, et_date=g["et_date"], src=g["src"], event_id=mt["event_id"],
                commence=mt["commence"], teams=g["teams"], side_k=g["side_k"],
                market=mk, floor=g["floor"], odds_outcome=outcome_name, odds_point=odds_point,
                ts=ts, bid=bid, ask=ask, mid=(bid + ask) / 2.0, vol=vol,
                spread=ask - bid))
    kdf = pd.DataFrame(krows)
    log(f"kalshi in-game rows (matched): {len(kdf)}  games={kdf['event_id'].nunique() if len(kdf) else 0}")

    # ---- books (only events that actually have Kalshi in-game rows)
    matched_ids = set(kdf["event_id"]) if len(kdf) else set()
    braw = load_books(matched_ids)
    log(f"book raw rows (matched, in-window): {len(braw)}")
    if len(braw):
        cons = devig_consensus(braw)
        log(f"book consensus rows: {len(cons)}")
    else:
        cons = pd.DataFrame()

    # save
    if len(kdf):
        kdf.to_parquet(os.path.join(HERE, "kalshi_ingame.parquet"), index=False)
    if len(cons):
        cons.to_parquet(os.path.join(HERE, "books_ingame.parquet"), index=False)
    mdf = pd.DataFrame([dict(key=str(k), **v) for k, v in matches.items()])
    mdf.to_parquet(os.path.join(HERE, "matches.parquet"), index=False)

    # ---- coverage summary
    summary = dict(
        t_s=round(time.time() - T0, 1),
        kalshi_games_parsed=len(games),
        matched_games=len(matches),
        match_stats_note="see stdout",
        kalshi_rows=int(len(kdf)),
        kalshi_events=int(kdf["event_id"].nunique()) if len(kdf) else 0,
        book_raw_rows=int(len(braw)),
        book_consensus_rows=int(len(cons)),
        sports_matched=mdf["sport"].value_counts().to_dict() if len(mdf) else {},
        kalshi_by_league=kdf.groupby("league")["event_id"].nunique().to_dict() if len(kdf) else {},
        kalshi_by_market=kdf.groupby("market")["event_id"].nunique().to_dict() if len(kdf) else {},
        kalshi_src=kdf.groupby("src")["event_id"].nunique().to_dict() if len(kdf) else {},
        book_snaps_per_event=(cons.groupby("event_id")["snapshot_ts"].nunique().describe().to_dict()
                              if len(cons) else {}),
        sharp_books=braw["bookmaker"].value_counts().to_dict() if len(braw) else {},
    )
    with open(os.path.join(HERE, "step1_summary.json"), "w") as fh:
        json.dump(summary, fh, indent=1, default=str)
    log("summary: " + json.dumps({k: v for k, v in summary.items() if k != "book_snaps_per_event"},
                                 default=str)[:1200])
    log("DONE step1")


if __name__ == "__main__":
    main()
