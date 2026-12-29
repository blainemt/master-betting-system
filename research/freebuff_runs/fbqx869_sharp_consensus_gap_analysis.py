#!/usr/bin/env python3
"""
FBQ-869: Kalshi 85-95c game-line legs where the Pinnacle/Circa no-vig price
is 3-6c+ above the Kalshi ask.

Research only. Read-only inputs. Writes compact JSON + report inputs to
research/freebuff_runs/. All book quotes used for a leg are strictly
timestamped before the Kalshi quote timestamp (Kalshi quote minutes before
start, anchored to the Kalshi game_start_utc from quote_time_log where
available; Fallback = book commence_time for non-Dec rows).
"""
import json, re, glob, sqlite3, unicodedata, collections, math
from pathlib import Path
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import duckdb
from scipy import stats

ROOT = Path("/workspace/master-betting")
OUT = ROOT / "research/freebuff_runs"
LEGS = ROOT / "research/daex_cloud/exports/kalshi_legs_85_95_pregame_2025-11-03_2026-12-26.jsonl"
BOOK_DEC = ROOT / "research/runpod_gpu/batch19_build/data/book_game_snapshots_dec.parquet"
KPS = ROOT / "research/runpod_gpu/batch19_build/data/kalshi_pregame_snapshots.parquet"
ODDS_DB = ROOT / "data/odds_hist.db"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JL = ROOT / "research/forward_tracker/results.jsonl"
RAW_GLOB = str(ROOT / "data/odds_api_historical/game_snapshots/sport={sport}/snap_*.parquet")
SHARP = ["pinnacle", "circasports"]
MONTHS = {m: i for i, m in enumerate(["JAN","FEB","MAR","APR","MAY","JUN","JUL","AUG","SEP","OCT","NOV","DEC"], 1)}
EV_RE = re.compile(r"^(\d{2})([A-Z]{3})(\d{2})([A-Z0-9]+)$")
PRO_TEAMS = {
    "NBA": ["ATL","BOS","BKN","CHA","CHI","CLE","DAL","DEN","DET","GSW","HOU","IND","LAC","LAL","MEM","MIA","MIL","MIN","NOP","NYK","OKC","ORL","PHI","PHX","POR","SAC","SAS","TOR","UTA","WAS"],
    "NHL": ["ANA","BOS","BUF","CAR","CBJ","CGY","CHI","COL","DAL","DET","EDM","FLA","LA","MIN","MTL","NJ","NSH","NYI","NYR","OTT","PHI","PIT","SJ","SEA","STL","TB","TOR","UTA","VAN","VGK","WSH","WPG"],
    "NFL": ["ARI","ATL","BAL","BUF","CAR","CHI","CIN","CLE","DAL","DEN","DET","GB","HOU","IND","JAC","KC","LV","LAC","LAR","MIA","MIN","NE","NO","NYG","NYJ","PHI","PIT","SF","SEA","TB","TEN","WAS"],
}
NBA_FULL = {"Atlanta Hawks":"ATL","Boston Celtics":"BOS","Brooklyn Nets":"BKN","Charlotte Hornets":"CHA","Chicago Bulls":"CHI","Cleveland Cavaliers":"CLE","Dallas Mavericks":"DAL","Denver Nuggets":"DEN","Detroit Pistons":"DET","Golden State Warriors":"GSW","Houston Rockets":"HOU","Indiana Pacers":"IND","Los Angeles Clippers":"LAC","Los Angeles Lakers":"LAL","Memphis Grizzlies":"MEM","Miami Heat":"MIA","Milwaukee Bucks":"MIL","Minnesota Timberwolves":"MIN","New Orleans Pelicans":"NOP","New York Knicks":"NYK","Oklahoma City Thunder":"OKC","Orlando Magic":"ORL","Philadelphia 76ers":"PHI","Phoenix Suns":"PHX","Portland Trail Blazers":"POR","Sacramento Kings":"SAC","San Antonio Spurs":"SAS","Toronto Raptors":"TOR","Utah Jazz":"UTA","Washington Wizards":"WAS"}
NFL_FULL = {"Arizona Cardinals":"ARI","Atlanta Falcons":"ATL","Baltimore Ravens":"BAL","Buffalo Bills":"BUF","Carolina Panthers":"CAR","Chicago Bears":"CHI","Cincinnati Bengals":"CIN","Cleveland Browns":"CLE","Dallas Cowboys":"DAL","Denver Broncos":"DEN","Detroit Lions":"DET","Green Bay Packers":"GB","Houston Texans":"HOU","Indianapolis Colts":"IND","Jacksonville Jaguars":"JAC","Kansas City Chiefs":"KC","Las Vegas Raiders":"LV","Los Angeles Chargers":"LAC","Los Angeles Rams":"LAR","Miami Dolphins":"MIA","Minnesota Vikings":"MIN","New England Patriots":"NE","New Orleans Saints":"NO","New York Giants":"NYG","New York Jets":"NYJ","Philadelphia Eagles":"PHI","Pittsburgh Steelers":"PIT","San Francisco 49ers":"SF","Seattle Seahawks":"SEA","Tampa Bay Buccaneers":"TB","Tennessee Titans":"TEN","Washington Commanders":"WAS"}
NHL_FULL = {"Anaheim Ducks":"ANA","Boston Bruins":"BOS","Buffalo Sabres":"BUF","Calgary Flames":"CGY","Carolina Hurricanes":"CAR","Chicago Blackhawks":"CHI","Colorado Avalanche":"COL","Columbus Blue Jackets":"CBJ","Dallas Stars":"DAL","Detroit Red Wings":"DET","Edmonton Oilers":"EDM","Florida Panthers":"FLA","Los Angeles Kings":"LA","Minnesota Wild":"MIN","Montreal Canadiens":"MTL","Montréal Canadiens":"MTL","Nashville Predators":"NSH","New Jersey Devils":"NJ","New York Islanders":"NYI","New York Rangers":"NYR","Ottawa Senators":"OTT","Philadelphia Flyers":"PHI","Pittsburgh Penguins":"PIT","San Jose Sharks":"SJ","Seattle Kraken":"SEA","St Louis Blues":"STL","St. Louis Blues":"STL","Tampa Bay Lightning":"TB","Toronto Maple Leafs":"TOR","Utah Hockey Club":"UTA","Utah Mammoth":"UTA","Vancouver Canucks":"VAN","Vegas Golden Knights":"VGK","Washington Capitals":"WSH","Winnipeg Jets":"WPG"}

def norm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    return re.sub(r"\s+", " ", s).strip()

F2C = {
    "nba": {norm(k): v for k, v in NBA_FULL.items()},
    "nfl": {norm(k): v for k, v in NFL_FULL.items()},
    "nhl": {norm(k): v for k, v in NHL_FULL.items()},
}

def parse_ev(ev):
    m = EV_RE.match(ev)
    if not m:
        return None, None
    yy, mon, dd, teams = m.groups()
    return f"20{yy}-{MONTHS[mon]:02d}-{int(dd):02d}", teams

def split_of(date_str):
    if date_str <= "2026-09-30":
        return "train"
    if date_str <= "2026-11-30":
        return "test"
    if date_str <= "2026-12-26":
        return "holdout"
    return "forbidden_after_2026-12-26"

def name_score(a, b):
    a, b = norm(a), norm(b)
    if not a or not b:
        return 0
    if a == b:
        return 100
    if len(a) >= 4 and (b.startswith(a) or a in b):
        return 95
    if len(b) >= 4 and a.startswith(b):
        return 90
    ta, tb = set(a.split()), set(b.split())
    if any(len(x) >= 4 for x in (ta & tb)):
        return 80
    wa, wb = a.split()[0], b.split()[0]
    if len(wa) >= 4 and len(wb) >= 4 and (wa.startswith(wb[:4]) or wb.startswith(wa[:4])):
        return 70
    return 0

def am_to_dec(p):
    p = float(p)
    if p > 0:
        return 1.0 + p / 100.0
    if p < 0:
        return 1.0 + 100.0 / abs(p)
    return None

def devig_dict(rows):
    """rows: iterable of objects with .outcome/.price (or dict values)."""
    probs = {}
    for r in rows:
        try:
            price = r["price"] if isinstance(r, dict) else r.price
            outcome = r["outcome"] if isinstance(r, dict) else r.outcome
        except Exception:
            continue
        dec = am_to_dec(price)
        if dec is None or dec <= 1:
            return None
        probs[str(outcome)] = 1.0 / dec
    if len(probs) < 2:
        return None
    s = sum(probs.values())
    if s <= 1.0:
        return None
    return {k: v / s for k, v in probs.items()}

def to_py(x):
    if isinstance(x, (pd.Timestamp,)):
        return x.isoformat()
    if isinstance(x, (dict,)):
        return {str(k): to_py(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [to_py(v) for v in x]
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.floating,)):
        return float(x)
    if isinstance(x, (np.bool_,)):
        return bool(x)
    if isinstance(x, float) and (math.isnan(x) or math.isinf(x)):
        return None
    if hasattr(x, "isoformat"):
        try:
            return x.isoformat()
        except Exception:
            pass
    return x

def cluster_stats(values, clusters):
    vals = np.asarray(values, dtype=float)
    clusters = np.asarray(clusters)
    n = len(vals)
    mean = float(np.mean(vals)) if n else None
    if n == 0:
        return {"n": 0, "mean": None, "se": None, "t": None, "p": None, "ci_low": None, "ci_high": None, "k": 0}
    ug = np.unique(clusters)
    k = len(ug)
    if k < 2:
        return {"n": n, "mean": mean, "se": None, "t": None, "p": None, "ci_low": None, "ci_high": None, "k": k}
    e = vals - mean
    sums = np.array([e[clusters == g].sum() for g in ug])
    var = (k / (k - 1.0)) * np.sum(sums ** 2) / (n ** 2)
    se = float(np.sqrt(max(var, 0.0)))
    if se == 0:
        t = float("inf") if mean > 0 else (float("-inf") if mean < 0 else 0.0)
        p = 0.0 if mean != 0 else 1.0
    else:
        t = mean / se
        p = float(2.0 * stats.t.sf(abs(t), df=k - 1))
    q = float(stats.t.ppf(0.975, df=k - 1))
    return {"n": n, "mean": mean, "se": se, "t": t, "p": p, "ci_low": mean - q * se, "ci_high": mean + q * se, "k": int(k)}

def metrics(df, fair_col, fee="taker"):
    """Flat-$1 per-leg ROI metrics plus clustered SE by game and date."""
    out = {"n": int(len(df))}
    if len(df) == 0:
        out.update({"n_games": 0, "n_dates": 0, "n_gap_0_3": 0, "n_gap_3_6": 0, "n_gap_6p": 0, "n_gap_neg": 0,
                    "mean_gap": None, "hit": None, "mean_ask": None, "mean_fair": None,
                    "roi": None, "roi_prefee": None, "roi_maker": None,
                    "p_game": None, "p_date": None, "p_max": None,
                    "ci_game": None, "ci_date": None, "se_game": None, "se_date": None})
        return out
    d = df.copy()
    d["gap"] = d[fair_col] - d["ask"]
    d["fee_taker"] = 0.07 * d["ask"] * (1.0 - d["ask"])
    d["fee_maker"] = 0.0175 * d["ask"] * (1.0 - d["ask"])
    d["profit"] = d["hit"] - d["ask"] - d["fee_taker"]
    d["profit_prefee"] = d["hit"] - d["ask"]
    d["profit_maker"] = d["hit"] - d["ask"] - d["fee_maker"]
    out.update({
        "n_games": int(d["game"].nunique()),
        "n_dates": int(d["date"].nunique()),
        "n_gap_0_3": int(((d.gap >= 0.0) & (d.gap < 0.03)).sum()),
        "n_gap_3_6": int(((d.gap >= 0.03) & (d.gap < 0.06)).sum()),
        "n_gap_6p": int((d.gap >= 0.06).sum()),
        "n_gap_neg": int((d.gap < 0.0).sum()),
        "mean_gap": float(d.gap.mean()),
        "gap_min": float(d.gap.min()),
        "gap_max": float(d.gap.max()),
        "hit": float(d.hit.mean()),
        "mean_ask": float(d.ask.mean()),
        "mean_fair": float(d[fair_col].mean()),
        "roi": float(d.profit.mean()),
        "roi_prefee": float(d.profit_prefee.mean()),
        "roi_maker": float(d.profit_maker.mean()),
    })
    pcol = "profit_maker" if fee == "maker_stress" else ("profit_prefee" if fee == "pre_fee" else "profit")
    cg = cluster_stats(d[pcol].values, d.game.values)
    cd = cluster_stats(d[pcol].values, d.date.values)
    out.update({
        "se_game": cg["se"], "p_game": cg["p"], "ci_game": [cg["ci_low"], cg["ci_high"]],
        "se_date": cd["se"], "p_date": cd["p"], "ci_date": [cd["ci_low"], cd["ci_high"]],
    })
    ps = [x for x in [cg["p"], cd["p"]] if x is not None]
    out["p_max"] = max(ps) if ps else None
    return out

def audit_sqlite():
    con = sqlite3.connect(f"file:{ODDS_DB}?mode=ro", uri=True)
    con.execute("PRAGMA query_only=ON")
    tables = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name").fetchall()]
    counts = {}
    for t in tables:
        counts[t] = con.execute(f'SELECT count(*) FROM "{t}"').fetchone()[0]
    cols = {}
    for t in ["prop_lines"]:
        if t in tables:
            cols[t] = [r[1] for r in con.execute(f'PRAGMA table_info("{t}")').fetchall()]
    con.close()
    return {"path": str(ODDS_DB), "mode": "sqlite uri mode=ro + PRAGMA query_only=ON", "tables": tables, "row_counts": counts, "prop_lines_columns": cols.get("prop_lines", [])}

def audit_f3():
    """Recompute F3 quote_time_log + results.jsonl Dec-2026 coverage (<= Dec 26)."""
    res = {}
    counts = collections.Counter()
    with open(RESULTS_JL) as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            # Never use results for games on/after 2026-12-27.
            if re.search(r"-26DEC(2[7-9]|3[01])", line):
                continue
            try:
                r = json.loads(line)
            except Exception:
                continue
            tk = r.get("ticker")
            if not tk:
                continue
            v = str(r.get("result", "")).lower()
            if v in ("yes", "no"):
                res[tk] = v
                counts[v] += 1
            elif v == "scalar":
                counts["scalar"] += 1
            else:
                counts["other"] += 1
    con = duckdb.connect()
    con.execute("SET memory_limit='300MB'; SET threads=1;")
    rd = pd.DataFrame({"ticker": list(res.keys()), "result": list(res.values())})
    con.register("res_yesno_fbq869", rd)
    q = f"""
    SELECT count(DISTINCT t.ticker||'|'||t.side) AS legs,
           count(DISTINCT t.ticker) AS tickers,
           count(DISTINCT t.game_key) AS games,
           count(DISTINCT timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE) AS dates,
           min(timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE) AS date_min,
           max(timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE) AS date_max
    FROM read_parquet('{QUOTE_GLOB}', union_by_name=True) t
    JOIN res_yesno_fbq869 r USING(ticker)
    WHERE t.side IN ('yes','no') AND t.pregame AND t.ask_valid
      AND t.bid>0 AND t.ask>0 AND t.ask<1 AND (t.ask-t.bid)>=0 AND (t.ask-t.bid)<=0.05
      AND t.minutes_to_tip>0 AND t.game_start_utc IS NOT NULL
      AND timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE
          BETWEEN DATE '2026-12-01' AND DATE '2026-12-26'
      AND strftime(timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE,'%m-%d')
          NOT IN ('11-28','11-29')
    """
    g = con.execute(q).fetchdf().to_dict("records")[0]
    q2 = f"""
    SELECT upper(t.sport) AS sport, count(DISTINCT t.ticker||'|'||t.side) AS legs,
           count(DISTINCT t.ticker) AS tickers,
           count(DISTINCT timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE) AS dates
    FROM read_parquet('{QUOTE_GLOB}', union_by_name=True) t
    JOIN res_yesno_fbq869 r USING(ticker)
    WHERE t.side IN ('yes','no') AND t.pregame AND t.ask_valid
      AND t.bid>0 AND t.ask>0 AND t.ask<1 AND (t.ask-t.bid)>=0 AND (t.ask-t.bid)<=0.05
      AND t.minutes_to_tip>0 AND t.game_start_utc IS NOT NULL
      AND timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE
          BETWEEN DATE '2026-12-01' AND DATE '2026-12-26'
      AND strftime(timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE,'%m-%d')
          NOT IN ('11-28','11-29')
    GROUP BY 1 ORDER BY 1
    """
    bys = con.execute(q2).fetchdf().to_dict("records")
    con.close()
    return {"results_counts_used": dict(counts), "global": g, "by_sport": bys,
            "gate_15_dates_23k_legs": bool(g["dates"] >= 15 and g["legs"] >= 23000)}

def main():
    results = {}
    # ---------- 1. Legs audit ----------
    rows = [json.loads(l) for l in open(LEGS)]
    for r in rows:
        r["split"] = split_of(r["date"]) if r.get("date") else None
    game_rows = [r for r in rows if r.get("leg_type") in ("game_team", "game_total")]
    assert all(r["date"] <= "2026-12-26" for r in rows), "Found leg dates after 2026-12-26"
    split_counts = collections.Counter(r["split"] for r in game_rows)
    by_split_sport_fam = collections.Counter((r["split"], r["sport"], r["stat_family"]) for r in game_rows)
    ml_by_split_sport = collections.Counter((r["split"], r["sport"]) for r in game_rows if r["stat_family"] == "ML")
    dates_by_split = {}
    for sp in ["train", "test", "holdout"]:
        ds = sorted(set(r["date"] for r in game_rows if r["split"] == sp))
        dates_by_split[sp] = {"n_dates": len(ds), "min": ds[0] if ds else None, "max": ds[-1] if ds else None}
    results["legs"] = {
        "path": str(LEGS), "total_rows": len(rows), "game_leg_rows": len(game_rows),
        "unique_games": len(set(r["game"] for r in game_rows)),
        "date_min": min(r["date"] for r in rows), "date_max": max(r["date"] for r in rows),
        "split_game_legs": dict(split_counts),
        "dates_by_split": dates_by_split,
        "game_legs_by_split_sport_family": {f"{sp}|{sport}|{fam}": n for (sp, sport, fam), n in sorted(by_split_sport_fam.items())},
        "ml_legs_by_split_sport": {f"{sp}|{sport}": n for (sp, sport), n in sorted(ml_by_split_sport.items())},
        "leg_types": dict(collections.Counter(r.get("leg_type") for r in rows)),
    }
    print("legs", results["legs"]["total_rows"], "game", len(game_rows), results["legs"]["split_game_legs"])

    # ---------- 2. Named input audits ----------
    results["sqlite_odds_hist"] = audit_sqlite()
    # Book Dec sharp rows
    book_dec = pq.read_table(BOOK_DEC, filters=[("bookmaker", "in", SHARP)]).to_pandas()
    book_dec["snap_ts"] = pd.to_datetime(book_dec["snapshot_ts"], utc=True)
    dec_ev = book_dec.groupby(["sport", "event_id"]).agg(
        commence=("commence_time", "first"), home=("home_team", "first"), away=("away_team", "first")
    ).reset_index()
    dec_ev["commence_ts"] = pd.to_datetime(dec_ev["commence"], utc=True)
    dec_ev["etdate"] = dec_ev["commence_ts"].dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    ncaab_h2h = book_dec[(book_dec.sport == "ncaab") & (book_dec.market == "h2h")]
    results["book_game_snapshots_dec"] = {
        "path": str(BOOK_DEC), "total_rows": int(pq.ParquetFile(BOOK_DEC).metadata.num_rows),
        "sharp_rows": int(len(book_dec)),
        "sharp_by_bookmaker": book_dec.bookmaker.value_counts().to_dict(),
        "sharp_by_sport": book_dec.sport.value_counts().to_dict(),
        "sharp_by_market": book_dec.market.value_counts().to_dict(),
        "sharp_snapshot_min": str(book_dec.snap_ts.min()), "sharp_snapshot_max": str(book_dec.snap_ts.max()),
        "sharp_commence_min": str(dec_ev.commence_ts.min()), "sharp_commence_max": str(dec_ev.commence_ts.max()),
        "sharp_events_by_sport": dec_ev.sport.value_counts().to_dict(),
        "ncaab_h2h_snap_min": str(pd.to_datetime(ncaab_h2h.snapshot_ts, utc=True).min()) if len(ncaab_h2h) else None,
        "ncaab_h2h_snap_max": str(pd.to_datetime(ncaab_h2h.snapshot_ts, utc=True).max()) if len(ncaab_h2h) else None,
        "ncaab_h2h_etdates": sorted(pd.to_datetime(ncaab_h2h.commence_time, utc=True).dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d").unique().tolist()),
    }
    # Kalshi pregame snapshots audit + holdout match
    con = duckdb.connect()
    con.execute("SET memory_limit='300MB'; SET threads=1;")
    kp = con.execute(f"""
      SELECT count(*) AS rows, count(DISTINCT snapshot_id) AS snapshots,
             count(DISTINCT ticker) AS tickers,
             min(minutes_to_tip) AS min_minutes_to_tip, max(minutes_to_tip) AS max_minutes_to_tip,
             min(snapshot_id) AS min_snapshot_id, max(snapshot_id) AS max_snapshot_id
      FROM read_parquet('{KPS}')
    """).fetchdf().to_dict("records")[0]
    kp_by_sport = con.execute(f"SELECT sport, count(*) AS rows FROM read_parquet('{KPS}') GROUP BY 1 ORDER BY 1").fetchdf().to_dict("records")
    holdout_game = pd.DataFrame([{**{k: r.get(k) for k in ("side", "ask", "date", "sport", "stat_family", "kalshi_ticker", "quote_minutes_before_start")}, "ticker": r.get("kalshi_ticker")} for r in game_rows if r["split"] == "holdout"])
    con.register("holdout_game_fbq869", holdout_game)
    con.execute("CREATE TEMP TABLE kps_keys AS SELECT DISTINCT ticker, side FROM read_parquet('" + str(KPS) + "')")
    kp_match = con.execute("""
      SELECT count(*) AS matched_legs FROM holdout_game_fbq869 h
      SEMI JOIN kps_keys k ON k.ticker = h.ticker AND k.side = h.side
    """).fetchdf().to_dict("records")[0]
    kp_unmatched = con.execute("""
      SELECT h.date, count(*) AS n FROM holdout_game_fbq869 h
      ANTI JOIN kps_keys k ON k.ticker = h.ticker AND k.side = h.side
      GROUP BY 1 ORDER BY 1
    """).fetchdf().to_dict("records")
    con.close()
    results["kalshi_pregame_snapshots"] = {
        "path": str(KPS), "summary": kp, "by_sport": kp_by_sport,
        "holdout_game_legs_matched_ticker_side": int(kp_match["matched_legs"]),
        "holdout_game_legs_unmatched": int(len(holdout_game) - int(kp_match["matched_legs"])),
        "unmatched_legs_by_date": {str(r["date"]): int(r["n"]) for r in kp_unmatched},
        "note": "Dec 3-26 snapshots; Dec 1-2 holdout legs have no kps row; legs quotes are real asks.",
    }

    # F3 audit
    results["f3_coverage"] = audit_f3()
    print("F3 coverage", results["f3_coverage"]["global"])

    # ---------- 3. Raw archive file-month coverage ----------
    raw_months = {}
    for sport in ["nba", "nfl", "nhl", "ncaab", "ncaaf"]:
        fs = glob.glob(str(ROOT / f"data/odds_api_historical/game_snapshots/sport={sport}/snap_*.parquet"))
        months = collections.Counter()
        for f in fs:
            m = re.search(r"snap_(\d{4})(\d{2})", Path(f).name)
            if m:
                months[f"{m.group(1)}-{m.group(2)}"] += 1
        raw_months[sport] = {"n_files": len(fs), "months": dict(sorted(months.items()))}
    results["raw_game_snapshots_file_coverage"] = raw_months

    # quote_time_log names + starts for Dec games (<= Dec 26)
    con = duckdb.connect()
    con.execute("SET memory_limit='300MB'; SET threads=1;")
    kdf = con.execute(f"""
      SELECT DISTINCT ticker, any_value(yes_sub_title) AS name, any_value(game_start_utc) AS start
      FROM read_parquet('{QUOTE_GLOB}', union_by_name=True)
      WHERE series IN ('KXNBAGAME','KXNFLGAME','KXNHLGAME','KXNCAAMBGAME','KXNCAAFGAME')
        AND ticker LIKE '%-26DEC%'
        AND NOT regexp_matches(ticker, '-26DEC(2[7-9]|3[01])')
      GROUP BY ticker
    """).fetchdf()
    con.close()
    kmap = collections.defaultdict(dict)
    kstart = {}
    for r in kdf.itertuples():
        parts = str(r.ticker).split("-")
        if len(parts) < 3:
            continue
        evk, code = parts[1], parts[2]
        kmap[evk][code] = r.name
        if pd.notna(r.start):
            kstart[evk] = r.start

    # ---------- 4. Event matching helpers ----------
    pro_book_lut = {}
    for sp in ["nba", "nfl", "nhl"]:
        for r in dec_ev[dec_ev.sport == sp].itertuples():
            h, a = F2C[sp].get(norm(r.home)), F2C[sp].get(norm(r.away))
            if h and a:
                pro_book_lut[(sp.upper(), r.etdate, frozenset([h, a]))] = r.event_id
    ncaab_ev = dec_ev[dec_ev.sport == "ncaab"].copy()
    ncaab_ev["hn"] = ncaab_ev["home"].map(norm)
    ncaab_ev["an"] = ncaab_ev["away"].map(norm)

    def match_pro_event(game_key):
        sport, evk = game_key.split(":")
        dt, teams = parse_ev(evk)
        if not dt or sport not in PRO_TEAMS:
            return None
        codes = set(PRO_TEAMS[sport])
        for k in range(2, len(teams) - 1):
            a, b = teams[:k], teams[k:]
            if a in codes and b in codes:
                hit = pro_book_lut.get((sport, dt, frozenset([a, b])))
                if hit:
                    return hit
        return None

    def match_ncaab_event(game_key):
        evk = game_key.split(":")[1]
        dt, _ = parse_ev(evk)
        names = list(kmap.get(evk, {}).values())
        if not dt or len(names) != 2:
            return None
        cand = ncaab_ev[ncaab_ev.etdate == dt]
        best = None; bestsc = 0; second = 0
        for r in cand.itertuples():
            for a, b in [(names[0], names[1]), (names[1], names[0])]:
                sc = name_score(a, r.home) + name_score(b, r.away)
                if sc > bestsc:
                    second = bestsc; bestsc = sc; best = (r.event_id, sc)
                elif sc > second:
                    second = sc
        if best and bestsc >= 140 and (bestsc - second >= 20 or bestsc == 200):
            return best[0]
        return None

    holdout_pro_events = sorted(set(r["game"] for r in game_rows if r["split"] == "holdout" and r["sport"] in ("NBA", "NFL", "NHL")))
    holdout_pro_match = {g: match_pro_event(g) for g in holdout_pro_events}
    holdout_pro_match = {g: e for g, e in holdout_pro_match.items() if e}
    holdout_ncaab_events = sorted(set(r["game"] for r in game_rows if r["split"] == "holdout" and r["sport"] == "NCAAB"))
    holdout_ncaab_match = {g: match_ncaab_event(g) for g in holdout_ncaab_events}
    holdout_ncaab_match = {g: e for g, e in holdout_ncaab_match.items() if e}

    # ---------- 5. Exact-line audit holdout (named Dec sharp book) ----------
    # Spread points by (event_id, team_code) and total points by event_id; only main lines exist.
    spread_pts_name = collections.defaultdict(set)
    for r in book_dec[book_dec.market == "spreads"].itertuples():
        if pd.notna(r.point):
            spread_pts_name[(r.event_id, norm(r.outcome))].add(round(float(r.point), 1))
    total_pts = collections.defaultdict(set)
    for r in book_dec[book_dec.market == "totals"].itertuples():
        if pd.notna(r.point):
            total_pts[r.event_id].add(round(float(r.point), 1))
    dec_ev_by_id = {r.event_id: r for r in dec_ev.itertuples()}
    def ticker_team_book_name(eid, evk, code, sport):
        er = dec_ev_by_id[eid]
        if sport in ("NBA", "NFL", "NHL"):
            sp = sport.lower()
            hc, ac = F2C[sp].get(norm(er.home)), F2C[sp].get(norm(er.away))
            if code == hc:
                return er.home
            if code == ac:
                return er.away
            return None
        names = kmap.get(evk, {})
        short = names.get(code)
        if not short:
            return None
        hs, as_ = name_score(short, er.home), name_score(short, er.away)
        if hs > as_:
            return er.home
        if as_ > hs:
            return er.away
        return None
    def count_exact_holdout(legs):
        matched = 0; exact = []
        for r in legs:
            if r["stat_family"] not in ("Spread", "Total"):
                continue
            eid = holdout_pro_match.get(r["game"]) or holdout_ncaab_match.get(r["game"])
            if not eid:
                continue
            matched += 1
            tk = r["kalshi_ticker"]; suf = tk.split("-")[-1]
            if r["stat_family"] == "Total":
                m = re.match(r"^(\d+)$", suf)
                if not m:
                    continue
                line = int(m.group(1)) - 0.5
                if any(abs(x - line) < 1e-6 for x in total_pts.get(eid, set())):
                    exact.append((r, eid))
            else:
                m = re.match(r"^([A-Z]+?)(\d+)$", suf)
                if not m:
                    continue
                team, line = m.group(1), int(m.group(2)) - 0.5
                evk = r["game"].split(":")[1]
                bname = ticker_team_book_name(eid, evk, team, r["sport"])
                ok = bool(bname) and any(abs(x + line) < 1e-6 for x in spread_pts_name.get((eid, norm(bname)), set()))
                if ok:
                    exact.append((r, eid))
        return matched, exact
    holdout_pro_st_legs = [r for r in game_rows if r["split"] == "holdout" and r["sport"] in ("NBA", "NFL", "NHL") and r["stat_family"] in ("Spread", "Total")]
    holdout_ncaab_st_legs = [r for r in game_rows if r["split"] == "holdout" and r["sport"] == "NCAAB" and r["stat_family"] in ("Spread", "Total")]
    hp_matched, hp_exact = count_exact_holdout(holdout_pro_st_legs)
    hn_matched, hn_exact = count_exact_holdout(holdout_ncaab_st_legs)
    results["exact_line_holdout"] = {
        "pro_events_total": len(holdout_pro_events), "pro_events_matched": len(holdout_pro_match),
        "pro_events_total_by_sport": dict(collections.Counter(g.split(":")[0] for g in holdout_pro_events)),
        "pro_events_matched_by_sport": dict(collections.Counter(g.split(":")[0] for g in holdout_pro_match)),
        "ncaab_events_total": len(holdout_ncaab_events), "ncaab_events_matched": len(holdout_ncaab_match),
        "holdout_pro_spread_total_legs_matched_event": hp_matched,
        "holdout_pro_exact_any_snapshot": len(hp_exact),
        "holdout_ncaab_spread_total_legs_matched_event": hn_matched,
        "holdout_ncaab_exact_any_snapshot": len(hn_exact),
        "note": "Book has main lines only; spread orientation requires ticker team at -(N-0.5); total requires N-0.5.",
    }
    print("holdout exact lines: pro", hp_matched, len(hp_exact), "ncaab", hn_matched, len(hn_exact))

    # ---------- 6. Exact-line audit test (raw archive Oct-Nov NBA/NHL; disclosure) ----------
    test_legs = [r for r in game_rows if r["split"] == "test" and r["sport"] in ("NBA", "NHL") and r["stat_family"] in ("Spread", "Total")]
    dfs = []
    for sp in ["nba", "nhl"]:
        for f in sorted(glob.glob(str(ROOT / f"data/odds_api_historical/game_snapshots/sport={sp}/snap_2026*.parquet"))):
            base = Path(f).name
            if "snap_202610" not in base and "snap_202611" not in base:
                continue
            t = pq.read_table(f, filters=[("bookmaker", "in", SHARP)])
            if t.num_rows:
                dfs.append(t.to_pandas())
    raw_test = pd.concat(dfs, ignore_index=True) if dfs else pd.DataFrame()
    test_exact_any = 0; test_exact_pre = 0; test_matched_legs = 0
    test_event_total = len(set(r["game"] for r in test_legs))
    test_event_matched = 0
    test_exact_class = collections.Counter()
    if len(raw_test):
        raw_test["snap_ts"] = pd.to_datetime(raw_test["snapshot_ts"], utc=True)
        rev = raw_test.groupby(["sport", "event_id"]).agg(
            commence=("commence_time", "first"), home=("home_team", "first"), away=("away_team", "first")
        ).reset_index()
        rev["commence_ts"] = pd.to_datetime(rev["commence"], utc=True)
        rev["etdate"] = rev["commence_ts"].dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
        raw_lut = {}
        for sp in ["nba", "nhl"]:
            for r in rev[rev.sport == sp].itertuples():
                h, a = F2C[sp].get(norm(r.home)), F2C[sp].get(norm(r.away))
                if h and a:
                    raw_lut[(sp.upper(), r.etdate, frozenset([h, a]))] = r.event_id
        rev_info = {r.event_id: r for r in rev.itertuples()}
        raw_evmatch = {}
        for g in set(r["game"] for r in test_legs):
            sport, evk = g.split(":")
            dt, teams = parse_ev(evk)
            if not dt:
                continue
            codes = set(PRO_TEAMS[sport])
            for k in range(2, len(teams) - 1):
                a, b = teams[:k], teams[k:]
                if a in codes and b in codes:
                    hit = raw_lut.get((sport, dt, frozenset([a, b])))
                    if hit:
                        raw_evmatch[g] = hit
                        break
        test_event_matched = len(raw_evmatch)
        raw_spread_pts = collections.defaultdict(set)
        for r in raw_test[raw_test.market == "spreads"].itertuples():
            team = F2C.get(r.sport, {}).get(norm(r.outcome))
            if team and pd.notna(r.point):
                raw_spread_pts[(r.event_id, team)].add(round(float(r.point), 1))
        raw_total_pts = collections.defaultdict(set)
        for r in raw_test[raw_test.market == "totals"].itertuples():
            if pd.notna(r.point):
                raw_total_pts[r.event_id].add(round(float(r.point), 1))
        # Precompute earliest/latest snapshots where each exact line exists (per event/mkt/line)
        # For classification, loop exact candidates only.
        candidates = []
        for r in test_legs:
            eid = raw_evmatch.get(r["game"])
            if not eid:
                continue
            test_matched_legs += 1
            tk = r["kalshi_ticker"]; suf = tk.split("-")[-1]
            if r["stat_family"] == "Total":
                m = re.match(r"^(\d+)$", suf)
                if not m:
                    continue
                line = int(m.group(1)) - 0.5
                if any(abs(x - line) < 1e-6 for x in raw_total_pts.get(eid, set())):
                    candidates.append((r, eid, "totals", None, line))
            else:
                m = re.match(r"^([A-Z]+?)(\d+)$", suf)
                if not m:
                    continue
                team, line = m.group(1), int(m.group(2)) - 0.5
                if any(abs(x + line) < 1e-6 for x in raw_spread_pts.get((eid, team), set())):
                    candidates.append((r, eid, "spreads", team, line))
        test_exact_any = len(candidates)
        for r, eid, mkt, team, line in candidates:
            info = rev_info[eid]
            qts = info.commence_ts - pd.Timedelta(minutes=float(r["quote_minutes_before_start"]))
            sub = raw_test[(raw_test.event_id == eid) & (raw_test.market == mkt)]
            # build snapshot ts where exact line is present with 2 outcomes
            snap_ok = []
            for ts, g in sub.groupby("snapshot_ts", sort=False):
                gg = g.copy(); gg["point_r"] = gg.point.round(1)
                gg = gg[gg.point_r.notna()]
                if mkt == "totals":
                    hit = gg[abs(gg.point_r - line) < 1e-6]
                    if len(hit) >= 2:
                        snap_ok.append(pd.to_datetime(ts, utc=True))
                else:
                    hit = gg[(gg.point_r + line).abs() < 1e-6]
                    # require team code matches outcome for selected team
                    hit2 = hit[hit.outcome.map(lambda x: F2C.get(info.sport, {}).get(norm(x)) == team)]
                    if len(hit2) >= 1 and len(gg) >= 2:
                        snap_ok.append(pd.to_datetime(ts, utc=True))
            if not snap_ok:
                continue
            ts_min, ts_max = min(snap_ok), max(snap_ok)
            if ts_min < qts:
                test_exact_pre += 1
                test_exact_class["pre_quote"] += 1
            elif ts_min < info.commence_ts:
                test_exact_class["post_quote_pregame"] += 1
            else:
                test_exact_class["in_play_after_tip"] += 1
    results["exact_line_test_raw_archive"] = {
        "note": "Raw archive used only to audit Oct-Nov 2026 NBA/NHL coverage; named inputs remain primary. Book rows include in-play snapshots; pre-quote filter requires snapshot_ts < Kalshi quote_ts = commence - quote_minutes_before_start.",
        "test_nba_nhl_events_total": test_event_total, "test_nba_nhl_events_matched": test_event_matched,
        "test_spread_total_legs_matched_event": test_matched_legs,
        "test_exact_any_snapshot": test_exact_any,
        "test_exact_pre_quote": test_exact_pre,
        "exact_candidate_classification": dict(test_exact_class),
    }
    print("test exact any/pre", test_exact_any, test_exact_pre, dict(test_exact_class))

    # ---------- 7. Holdout ML pre-quote join ----------
    ml_holdout = [r for r in game_rows if r["split"] == "holdout" and r["stat_family"] == "ML"]
    ml_events = sorted(set(r["game"] for r in ml_holdout))
    ml_match = {}
    for g in ml_events:
        if g.split(":")[0] in ("NBA", "NFL", "NHL"):
            e = holdout_pro_match.get(g)
        elif g.split(":")[0] == "NCAAB":
            e = holdout_ncaab_match.get(g)
        else:
            e = None
        if e:
            ml_match[g] = e
    # h2h fair table for matched ML events
    h2h = book_dec[(book_dec.market == "h2h") & (book_dec.event_id.isin(set(ml_match.values())))]
    fair_rows = []
    for (eid, bk, ts_str), g in h2h.groupby(["event_id", "bookmaker", "snapshot_ts"], sort=False):
        f = devig_dict(g.to_dict("records"))
        if not f:
            continue
        ts = pd.to_datetime(ts_str, utc=True)
        for oc, p in f.items():
            fair_rows.append((eid, bk, ts, oc, p))
    fair_df = pd.DataFrame(fair_rows, columns=["event_id", "bookmaker", "snap_ts", "outcome", "fair"])
    fair_lookup = collections.defaultdict(list)
    for r in fair_df.itertuples():
        fair_lookup[(r.event_id, r.outcome)].append((r.snap_ts, r.bookmaker, r.fair))
    for k in fair_lookup:
        fair_lookup[k].sort(key=lambda x: x[0])

    ev_info = {r.event_id: r for r in dec_ev.itertuples()}
    joined = []
    n_event_matched_legs = 0
    for r in ml_holdout:
        g = r["game"]; eid = ml_match.get(g)
        if not eid:
            continue
        n_event_matched_legs += 1
        sport = r["sport"]
        parts = r["kalshi_ticker"].split("-")
        team_code = parts[2]
        info = ev_info[eid]
        evk = g.split(":")[1]
        if sport in ("NBA", "NFL", "NHL"):
            sp = sport.lower()
            hcode, acode = F2C[sp].get(norm(info.home)), F2C[sp].get(norm(info.away))
            if team_code == hcode:
                team_name, opp_name = info.home, info.away
            elif team_code == acode:
                team_name, opp_name = info.away, info.home
            else:
                continue
        else:
            names = kmap.get(evk, {})
            short = names.get(team_code)
            if not short:
                continue
            hs, as_ = name_score(short, info.home), name_score(short, info.away)
            if hs > as_:
                team_name, opp_name = info.home, info.away
            elif as_ > hs:
                team_name, opp_name = info.away, info.home
            else:
                continue
        sel_outcome = team_name if r["side"] == "yes" else opp_name
        # Quote timestamp anchored to Kalshi game start when available.
        start = kstart.get(evk)
        start_source = "quote_time_log.game_start_utc"
        if start is None:
            start = info.commence
            start_source = "book.commence_time_fallback"
        start_ts = pd.to_datetime(start, utc=True)
        qts = start_ts - pd.Timedelta(minutes=float(r["quote_minutes_before_start"]))
        # nearest pre-quote per book
        res = {}
        for bk in SHARP:
            pre = [(ts, f) for ts, b, f in fair_lookup.get((eid, sel_outcome), []) if b == bk and ts < qts]
            if pre:
                ts, f = max(pre, key=lambda x: x[0])
                res[bk] = {"fair": f, "lag_min": (qts - ts).total_seconds() / 60.0, "ts": ts}
        if not res:
            continue
        vals = [res[b]["fair"] for b in res]
        prim_bk = "pinnacle" if "pinnacle" in res else "circasports"
        joined.append({
            "date": r["date"], "split": r["split"], "sport": sport, "game": g,
            "ticker": r["kalshi_ticker"], "family": "ML", "side": r["side"],
            "ask": float(r["ask"]), "bid": float(r["bid"]), "hit": float(r["outcome_hit"]),
            "qmb": float(r["quote_minutes_before_start"]),
            "selected_outcome": sel_outcome, "event_id": eid,
            "start_ts": start_ts, "qts": qts, "start_source": start_source,
            "fair_pin": res.get("pinnacle", {}).get("fair"),
            "lag_pin": res.get("pinnacle", {}).get("lag_min"),
            "fair_circa": res.get("circasports", {}).get("fair"),
            "lag_circa": res.get("circasports", {}).get("lag_min"),
            "fair_prim": res[prim_bk]["fair"], "lag_prim": res[prim_bk]["lag_min"],
            "prim_bk": prim_bk, "n_books": len(res),
            "fair_cons": float(np.mean(vals)),
        })
    joined_df = pd.DataFrame(joined)
    results["holdout_ml_join"] = {
        "holdout_ml_legs": len(ml_holdout),
        "holdout_ml_events": len(ml_events),
        "ml_events_matched": len(ml_match),
        "ml_events_matched_by_sport": dict(collections.Counter(g.split(":")[0] for g in ml_match)),
        "event_matched_legs": n_event_matched_legs,
        "legs_with_any_pre_quote_sharp_h2h": len(joined_df),
        "h2h_fair_rows": len(fair_df),
        "h2h_events": int(fair_df.event_id.nunique()) if len(fair_df) else 0,
    }
    print("ML join", results["holdout_ml_join"])
    if len(joined_df) == 0:
        raise SystemExit("No joined ML rows")

    # Dedupe equivalent outcome rows (e.g., team A yes and team B no are the same bet).
    joined_df["dedupe_pref"] = (joined_df["side"] != "yes").astype(int)
    joined_df = joined_df.sort_values(["game", "selected_outcome", "dedupe_pref", "ask", "ticker"])
    dedup = joined_df.drop_duplicates(["game", "selected_outcome"], keep="first").copy()
    results["holdout_ml_join"]["raw_rows"] = int(len(joined_df))
    results["holdout_ml_join"]["unique_outcomes_after_dedupe"] = int(len(dedup))
    results["holdout_ml_join"]["duplicate_rows_removed"] = int(len(joined_df) - len(dedup))
    results["holdout_ml_join"]["raw_by_sport"] = joined_df.sport.value_counts().to_dict()
    results["holdout_ml_join"]["unique_by_sport"] = dedup.sport.value_counts().to_dict()
    results["holdout_ml_join"]["unique_by_date"] = dedup.date.value_counts().sort_index().to_dict()
    results["holdout_ml_join"]["unique_by_prim_book"] = dedup.prim_bk.value_counts().to_dict()
    results["holdout_ml_join"]["start_source_counts"] = dedup.start_source.value_counts().to_dict()
    results["holdout_ml_join"]["lag_prim_quantiles_min"] = {
        str(q): float(dedup.lag_prim.quantile(q)) for q in [0, 0.25, 0.5, 0.75, 0.9, 0.95, 1.0]
    }
    # Save compact joined rows in results JSON (not separate raw dumps) for audit trail.
    join_cols = ["date", "sport", "game", "ticker", "side", "ask", "hit", "selected_outcome",
                 "fair_pin", "lag_pin", "fair_circa", "lag_circa", "fair_prim", "lag_prim",
                 "prim_bk", "fair_cons", "n_books", "qmb", "start_source"]
    results["holdout_ml_join"]["joined_unique_rows"] = dedup[join_cols].to_dict("records")
    results["holdout_ml_join"]["joined_raw_rows"] = joined_df[join_cols].to_dict("records")

    # ---------- 8. Variants + ledger ----------
    ledger = []
    def add_row(variant_id, split, scope, rule, df, fair_col, fee_mode="taker", extra_note=""):
        m = metrics(df, fair_col, fee=fee_mode) if len(df) else metrics(pd.DataFrame(), fair_col)
        ledger.append({
            "variant_id": variant_id, "split": split, "scope": scope, "rule": rule,
            "n": m["n"], "n_games": m["n_games"], "n_dates": m["n_dates"],
            "n_gap_0_3c": m["n_gap_0_3"], "n_gap_3_6c": m["n_gap_3_6"], "n_gap_6c_plus": m["n_gap_6p"],
            "n_gap_negative": m["n_gap_neg"],
            "mean_gap_c": None if m["mean_gap"] is None else 100.0 * m["mean_gap"],
            "gap_min_c": None if m.get("gap_min") is None else 100.0 * m["gap_min"],
            "gap_max_c": None if m.get("gap_max") is None else 100.0 * m["gap_max"],
            "hit": m["hit"], "mean_ask": m["mean_ask"], "mean_fair": m["mean_fair"],
            "roi_per_dollar_taker": m["roi"], "roi_per_dollar_prefee": m["roi_prefee"],
            "roi_per_dollar_maker_stress": m["roi_maker"],
            "roi_variant": (m["roi"] if fee_mode == "taker" else (m["roi_prefee"] if fee_mode == "pre_fee" else m["roi_maker"])),
            "se_game": m["se_game"], "p_game": m["p_game"], "ci_game": m["ci_game"],
            "se_date": m["se_date"], "p_date": m["p_date"], "ci_date": m["ci_date"],
            "p_max": m["p_max"], "fee_mode": fee_mode, "note": extra_note,
        })
        return m

    # Primary + fair-definition variants
    add_row("holdout_ml_primary_unique_all", "holdout", "ML unique outcomes", "primary sharp book pre-quote, taker fee", dedup, "fair_prim")
    add_row("holdout_ml_consensus_unique_all", "holdout", "ML unique outcomes", "mean(Pinnacle,Circa) pre-quote, taker fee", dedup, "fair_cons")
    dedup_pin = dedup[dedup.fair_pin.notna()].copy()
    dedup_circa = dedup[dedup.fair_circa.notna()].copy()
    add_row("holdout_ml_pinnacle_only_unique_all", "holdout", "ML unique outcomes", "Pinnacle-only pre-quote, taker fee", dedup_pin, "fair_pin")
    add_row("holdout_ml_circa_only_unique_all", "holdout", "ML unique outcomes", "Circa-only pre-quote, taker fee", dedup_circa, "fair_circa")
    add_row("holdout_ml_primary_raw_legs", "holdout", "ML raw legs (not deduped)", "primary sharp book pre-quote, taker fee", joined_df, "fair_prim")
    add_row("holdout_ml_primary_unique_lag_60m", "holdout", "ML unique outcomes", "primary, lag<=60m, taker fee", dedup[dedup.lag_prim <= 60], "fair_prim")
    add_row("holdout_ml_primary_unique_lag_6h", "holdout", "ML unique outcomes", "primary, lag<=6h, taker fee", dedup[dedup.lag_prim <= 360], "fair_prim")
    add_row("holdout_ml_primary_unique_lag_24h", "holdout", "ML unique outcomes", "primary, lag<=24h, taker fee", dedup[dedup.lag_prim <= 1440], "fair_prim")
    add_row("holdout_ml_primary_unique_maker_stress", "holdout", "ML unique outcomes", "primary, maker fee stress (no maker fill claim)", dedup, "fair_prim", fee_mode="maker_stress")
    add_row("holdout_ml_primary_unique_pre_fee", "holdout", "ML unique outcomes", "primary, pre-fee", dedup, "fair_prim", fee_mode="pre_fee")

    # Gap-bucket variants for primary and consensus
    for prefix, col in [("primary", "fair_prim"), ("consensus", "fair_cons")]:
        d = dedup.copy()
        d["gap_tmp"] = d[col] - d.ask
        for bname, mask in [
            ("gap_0_3c", (d.gap_tmp >= 0.0) & (d.gap_tmp < 0.03)),
            ("gap_3_6c", (d.gap_tmp >= 0.03) & (d.gap_tmp < 0.06)),
            ("gap_6c_plus", d.gap_tmp >= 0.06),
            ("gap_negative", d.gap_tmp < 0.0),
        ]:
            add_row(f"holdout_ml_{prefix}_{bname}", "holdout", "ML unique outcomes", f"{prefix} fair-ask bucket {bname}", d[mask].copy(), col)

    # Exact-line / coverage variants (n_joined=0)
    for vid, split, scope, rule, n_note in [
        ("test_ml_no_book_coverage", "test", "ML", "no Pinnacle/Circa h2h game snapshots for NCAAB/NCAAF in Oct-Nov 2026; test has no NBA/NHL ML legs", "0 joined legs"),
        ("train_all_markets_no_book_coverage", "train", "ML/Spread/Total", "no Pinnacle/Circa game snapshots in project for NCAAB 2025-26 or NCAAF Aug-Sep 2026", "0 joined legs"),
        ("test_spread_total_pre_quote_exact", "test", "NBA/NHL Spread/Total", "matched book event, exact line pre-quote required (raw archive audit)", "0 joined legs; 5,236 matched event legs; 66 any-snapshot exact were post-quote/in-play"),
        ("holdout_pro_spread_total_pre_quote_exact", "holdout", "NBA/NFL/NHL Spread/Total", "matched book event, exact line required", "0 joined legs; 3,662 matched event legs; 0 exact any snapshot"),
        ("holdout_ncaab_spread_total_pre_quote_exact", "holdout", "NCAAB Spread/Total", "matched book event, exact line required", "0 joined legs; 1,969 matched event legs; 0 exact any snapshot"),
    ]:
        ledger.append({
            "variant_id": vid, "split": split, "scope": scope, "rule": rule,
            "n": 0, "n_games": 0, "n_dates": 0,
            "n_gap_0_3c": 0, "n_gap_3_6c": 0, "n_gap_6c_plus": 0, "n_gap_negative": 0,
            "mean_gap_c": None, "gap_min_c": None, "gap_max_c": None,
            "hit": None, "mean_ask": None, "mean_fair": None,
            "roi_per_dollar_taker": None, "roi_per_dollar_prefee": None, "roi_per_dollar_maker_stress": None,
            "roi_variant": None,
            "se_game": None, "p_game": None, "ci_game": None,
            "se_date": None, "p_date": None, "ci_date": None, "p_max": None,
            "fee_mode": "taker", "note": n_note,
        })
    results["ledger"] = ledger

    # Key summary fields used in report
    prim = next(x for x in ledger if x["variant_id"] == "holdout_ml_primary_unique_all")
    cons = next(x for x in ledger if x["variant_id"] == "holdout_ml_consensus_unique_all")
    results["summary"] = {
        "holdout_ml_unique_n": prim["n"],
        "holdout_ml_unique_games": prim["n_games"],
        "holdout_ml_unique_dates": prim["n_dates"],
        "primary_mean_gap_c": prim["mean_gap_c"],
        "primary_gap_min_c": prim["gap_min_c"],
        "primary_gap_max_c": prim["gap_max_c"],
        "primary_buckets": {"0_3c": prim["n_gap_0_3c"], "3_6c": prim["n_gap_3_6c"], "6c_plus": prim["n_gap_6c_plus"], "negative": prim["n_gap_negative"]},
        "primary_roi_per_dollar_taker": prim["roi_per_dollar_taker"],
        "primary_p_game": prim["p_game"], "primary_p_date": prim["p_date"], "primary_p_max": prim["p_max"],
        "consensus_mean_gap_c": cons["mean_gap_c"],
        "consensus_buckets": {"0_3c": cons["n_gap_0_3c"], "3_6c": cons["n_gap_3_6c"], "6c_plus": cons["n_gap_6c_plus"], "negative": cons["n_gap_negative"]},
        "all_variants_count": len(ledger),
    }
    results["generated_utc"] = pd.Timestamp.now(tz="UTC").isoformat()
    out_json = OUT / "fbqx869_sharp_consensus_gap_results.json"
    with open(out_json, "w") as fh:
        json.dump(to_py(results), fh, indent=2, allow_nan=False)
    print("wrote", out_json)
    print("summary", json.dumps(to_py(results["summary"]), indent=2))
    print("ledger rows", len(ledger))
    for x in ledger:
        print(x["variant_id"], "n", x["n"], "gap_c", x["mean_gap_c"], "roi", x["roi_per_dollar_taker"], "p_max", x["p_max"])

if __name__ == "__main__":
    main()
