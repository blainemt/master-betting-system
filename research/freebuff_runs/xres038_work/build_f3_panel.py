#!/usr/bin/env python3
"""XRES-038 step 1: build F3 (Dec-2026) real-Kalshi + real-vig sportsbook consensus panel.

Sportsbook consensus: per-book Shin/Power de-vig at exact quoted line, else
logit-linear interpolation between the bracketing lines in the same book batch.
Read-only inputs only; outputs under research/freebuff_runs/xres038_work/.
"""
import json, sqlite3, time, unicodedata
from pathlib import Path
import duckdb, numpy as np, pandas as pd

ROOT = Path("/workspace/master-betting")
HERE = ROOT / "research/freebuff_runs"
WORK = HERE / "xres038_work"
QTL_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/snap_*.parquet")
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
SB_PARQUET = WORK / "sb_quotes_dec2026.parquet"
SB_MARKET_MAP = {
    "PROP:player_points": "prop_points", "PROP:player_rebounds": "prop_rebounds",
    "PROP:player_assists": "prop_assists", "PROP:player_threes": "prop_threes",
}
TARGET_HORIZONS = [180, 90, 60, 30]
BAD_MD = {"11-28", "11-29"}
SPREAD_MAX = 0.05
T0 = time.time()

def log(*a):
    print(f"[{time.time()-T0:6.1f}s]", *a, flush=True)

def norm_name(s):
    if s is None or (isinstance(s, float) and not np.isfinite(s)):
        return ""
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode("ascii")
    s = s.lower().replace(".", "").replace("'", "").replace("-", " ")
    s = " ".join(s.split())
    for suf in (" jr", " sr", " iii", " ii", " iv"):
        if s.endswith(suf):
            s = s[: -len(suf)]
    return s

def am_to_prob(p):
    p = pd.to_numeric(p, errors="coerce")
    out = np.where(p > 0, 100.0 / (p + 100.0), (-p) / ((-p) + 100.0))
    return np.where((p == 0) | ~np.isfinite(p), np.nan, out)

def shin_devig(p1, p2):
    p1 = np.asarray(p1, float); p2 = np.asarray(p2, float)
    s = p1 + p2
    with np.errstate(divide="ignore", invalid="ignore"):
        z = s - 1.0
        denom = 2.0 * (1.0 - z)
        pi1 = (np.sqrt(np.maximum(z * z + 4.0 * (1.0 - z) * (p1 * p1) / s, 0.0)) - z) / denom
    return np.clip(pi1, 0.0, 1.0)

def power_devig(p1, p2):
    p1 = np.asarray(p1, float); p2 = np.asarray(p2, float)
    out = np.full_like(p1, np.nan)
    ok = np.isfinite(p1) & np.isfinite(p2) & (p1 > 0) & (p2 > 0) & (p1 < 1) & (p2 < 1)
    a, b = np.full(p1.shape, 0.2), np.full(p1.shape, 5.0)
    for _ in range(40):
        m = 0.5 * (a + b)
        f = np.power(np.clip(p1, 1e-9, 1), 1.0 / m) + np.power(np.clip(p2, 1e-9, 1), 1.0 / m)
        hi = f > 1.0
        a = np.where(hi, m, a); b = np.where(hi, b, m)
    k = 0.5 * (a + b)
    f1 = np.power(np.clip(p1, 1e-9, 1), 1.0 / k)
    f2 = np.power(np.clip(p2, 1e-9, 1), 1.0 / k)
    tot = f1 + f2
    out[ok] = (f1 / np.where(tot > 0, tot, np.nan))[ok]
    return np.clip(out, 0.0, 1.0)

def simple_devig(p1, p2):
    p1 = np.asarray(p1, float); p2 = np.asarray(p2, float)
    s = p1 + p2
    return np.clip(p1 / np.where(s > 0, s, np.nan), 0.0, 1.0)

def logit(p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))

def sigmoid(x):
    return 1.0 / (1.0 + np.exp(-np.clip(x, -30, 30)))

# ---------------------------------------------------------------------------
log("loading results.jsonl")
results = {}
with open(RESULTS) as fh:
    for line in fh:
        try:
            r = json.loads(line)
            if r.get("ticker") and r.get("result") in ("yes", "no"):
                results[r["ticker"]] = r["result"]
        except Exception:
            pass
log("settled tickers:", len(results))

con = duckdb.connect()
con.execute("PRAGMA threads=4")
rd = pd.DataFrame({"ticker": list(results.keys()), "result": list(results.values())})
con.register("res", rd)

log("loading QTL prop quotes (real Kalshi bid/ask)...")
q = f"""
SELECT t.snapshot_id,
       CAST(t.snapshot_ts_utc AS TIMESTAMPTZ) AS ts,
       t.sport, t.series, t.market_type, t.event_ticker, t.game_key AS gid,
       t.ticker, t.kalshi_title, t.yes_sub_title, t.player,
       t.line, t.game_id,
       CAST(t.game_start_utc AS TIMESTAMPTZ) AS game_start_utc,
       (CAST(t.game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York')::DATE AS slate_date,
       t.minutes_to_tip, t.pregame,
       t.yes_bid, t.yes_ask, t.no_bid, t.no_ask,
       t.side, t.bid, t.ask, t.model_p,
       r.result
FROM read_parquet('{QTL_GLOB}', union_by_name=true) t
JOIN res r USING(ticker)
WHERE t.sport IN ('NBA', 'NHL')
  AND t.market_type IN ('prop_points','prop_rebounds','prop_assists','prop_threes')
  AND t.pregame
  AND t.side IN ('yes','no')
  AND t.minutes_to_tip > 0
  AND t.bid > 0 AND t.ask > 0 AND t.ask < 1
  AND (t.ask - t.bid) >= 0 AND (t.ask - t.bid) <= {SPREAD_MAX}
  AND t.game_start_utc IS NOT NULL
"""
quotes = con.execute(q).fetchdf()
quotes["slate_date"] = quotes["slate_date"].astype(str)
quotes = quotes[~quotes["slate_date"].str[5:].isin(list(BAD_MD))].copy()
quotes["hit"] = (quotes["result"] == quotes["side"]).astype(int)
quotes["spread"] = quotes["ask"] - quotes["bid"]
quotes["mid"] = 0.5 * (quotes["ask"] + quotes["bid"])
quotes["player_name"] = quotes["player"].where(quotes["player"].notna(), quotes["kalshi_title"].str.split(":").str[0])
quotes["player_norm"] = quotes["player_name"].map(norm_name)
quotes = quotes.sort_values(["ticker", "side", "ts"]).reset_index(drop=True)
log("QTL settled prop quote rows:", len(quotes), "tickers:", quotes["ticker"].nunique())

g = quotes.groupby(["ticker", "side"], sort=False)
revmin = g["ask"].transform(lambda s: s.iloc[::-1].cummin().iloc[::-1])
quotes["future_min_ask"] = revmin.groupby([quotes["ticker"], quotes["side"]]).shift(-1)
quotes["next_ask"] = g["ask"].shift(-1)
quotes["next_dt_s"] = g["ts"].shift(-1).sub(quotes["ts"]).dt.total_seconds()
quotes["next_drift_c"] = 100.0 * (quotes["next_ask"] - quotes["ask"])
quotes["min_future_drift_c"] = 100.0 * (quotes["future_min_ask"] - quotes["ask"])

parts = []
for label in TARGET_HORIZONS:
    lo, hi = (label - 15.0, label + 15.0)
    x = quotes[(quotes["minutes_to_tip"] > lo) & (quotes["minutes_to_tip"] <= hi)].copy()
    if len(x):
        x["dist"] = (x["minutes_to_tip"] - label).abs()
        x = x.sort_values(["ticker", "side", "dist", "ts"]).drop_duplicates(["ticker", "side"], keep="first")
        x["horizon"] = label
        parts.append(x)
entries = pd.concat(parts, ignore_index=True)
entries["L_bid"] = entries["bid"]
entries["L_1c"] = np.minimum(entries["bid"] + 0.01, entries["ask"] - 0.01)
entries["fill_bid"] = (entries["future_min_ask"].to_numpy(float) <= entries["L_bid"].to_numpy(float) + 1e-9).astype(int)
entries["fill_1c"] = (entries["future_min_ask"].to_numpy(float) <= entries["L_1c"].to_numpy(float) + 1e-9).astype(int)
log("entry rows:", len(entries), "by horizon:", entries.groupby("horizon").size().to_dict())

# ---------------------------------------------------------------------------
log("loading sportsbook quotes and building two-sided pairs...")
sb = con.execute(f"""
SELECT event_id, league, book, market, selection, player, line, price,
       CAST(fetched_at AS TIMESTAMPTZ) AS ts
FROM read_parquet('{SB_PARQUET}')
WHERE league IN ('nba', 'nhl')
  AND market IN ('PROP:player_points','PROP:player_rebounds','PROP:player_assists','PROP:player_threes')
  AND selection IN ('over','under')
  AND price IS NOT NULL
""").fetchdf()
sb["market_type"] = sb["market"].map(SB_MARKET_MAP)
sb["player_norm"] = sb["player"].map(norm_name)
sb["imp"] = am_to_prob(sb["price"])
sb = sb[np.isfinite(sb["imp"]) & (sb["imp"] > 0.001) & (sb["imp"] < 0.999)].copy()
log("sb rows:", len(sb))

key = ["event_id", "market_type", "player_norm", "line", "book", "ts"]
pair = sb.pivot_table(index=key, columns="selection", values="imp", aggfunc="mean").reset_index()
pair = pair.dropna(subset=["over", "under"]).copy()
pair["fair_shin"] = shin_devig(pair["over"], pair["under"])
pair["fair_power"] = power_devig(pair["over"], pair["under"])
pair["fair_simple"] = simple_devig(pair["over"], pair["under"])
pair = pair[np.isfinite(pair["fair_shin"])].copy()
pair.to_parquet(WORK / "sb_pairs.parquet", index=False)
log("two-sided book-time-line pairs:", len(pair), "books:", pair["book"].value_counts().to_dict())

# ---------------------------------------------------------------------------
log("matching entries to latest per-line sportsbook quotes (per book), then interpolating...")
con.register("entries_tbl", entries)
con.execute("CREATE TABLE sbp AS SELECT * FROM read_parquet('%s')" % (WORK / "sb_pairs.parquet"))
con.execute("CREATE TABLE books AS SELECT DISTINCT book FROM sbp")
con.execute("""
CREATE TABLE e2 AS
SELECT e.ticker, e.side, e.horizon, e.snapshot_id, e.ts AS entry_ts, e.game_id AS event_id,
       e.market_type, e.line AS target_line, e.player_norm, b.book
FROM entries_tbl e CROSS JOIN books b
""")
con.execute("""
CREATE TABLE cand AS
SELECT e2.ticker, e2.side, e2.horizon, e2.snapshot_id, e2.book, e2.target_line,
       s.line, s.ts, s.fair_shin, s.fair_power, s.fair_simple
FROM e2 JOIN sbp s
  ON e2.book = s.book AND e2.event_id = s.event_id AND e2.market_type = s.market_type
 AND e2.player_norm = s.player_norm
 AND s.ts <= e2.entry_ts AND s.ts >= e2.entry_ts - INTERVAL 12 HOUR
""")
con.execute("""
CREATE TABLE latest AS
SELECT ticker, side, horizon, snapshot_id, book, target_line, line,
       max_by(fair_shin, ts) AS fair_shin, max_by(fair_power, ts) AS fair_power,
       max_by(fair_simple, ts) AS fair_simple
FROM cand GROUP BY 1,2,3,4,5,6,7
""")
log("candidate lines:", con.execute("SELECT count(*) FROM cand").fetchone()[0],
    "latest per-line curves:", con.execute("SELECT count(*) FROM latest").fetchone()[0])
grp = con.execute("""
SELECT ticker, side, horizon, snapshot_id, book, target_line,
       max(CASE WHEN abs(line - target_line) < 1e-6 THEN fair_shin END) AS ex_shin,
       max(CASE WHEN abs(line - target_line) < 1e-6 THEN fair_power END) AS ex_power,
       max(CASE WHEN abs(line - target_line) < 1e-6 THEN fair_simple END) AS ex_simple,
       max(CASE WHEN line < target_line - 1e-6 THEN line END) AS lo_line,
       min(CASE WHEN line > target_line + 1e-6 THEN line END) AS hi_line,
       max_by(fair_shin, line) FILTER (WHERE line < target_line - 1e-6) AS lo_shin,
       min_by(fair_shin, line) FILTER (WHERE line > target_line + 1e-6) AS hi_shin,
       max_by(fair_power, line) FILTER (WHERE line < target_line - 1e-6) AS lo_power,
       min_by(fair_power, line) FILTER (WHERE line > target_line + 1e-6) AS hi_power,
       max_by(fair_simple, line) FILTER (WHERE line < target_line - 1e-6) AS lo_simple,
       min_by(fair_simple, line) FILTER (WHERE line > target_line + 1e-6) AS hi_simple
FROM latest GROUP BY 1,2,3,4,5,6
""").fetchdf()
log("entry-book grouped rows:", len(grp))
MAX_GAP = 6.0
for nm in ["shin", "power", "simple"]:
    ex = f"ex_{nm}"; lo = f"lo_{nm}"; hi = f"hi_{nm}"
    ok_interp = grp[ex].isna() & grp["lo_line"].notna() & grp["hi_line"].notna() & ((grp["hi_line"] - grp["lo_line"]) <= MAX_GAP + 1e-9)
    frac = (grp.loc[ok_interp, "target_line"] - grp.loc[ok_interp, "lo_line"]) / (grp.loc[ok_interp, "hi_line"] - grp.loc[ok_interp, "lo_line"])
    interp = sigmoid(logit(grp.loc[ok_interp, lo]) + frac * (logit(grp.loc[ok_interp, hi]) - logit(grp.loc[ok_interp, lo])))
    grp[f"fair_{nm}_side_over"] = grp[ex].copy()
    grp.loc[ok_interp, f"fair_{nm}_side_over"] = interp
    grp[f"line_interp_{nm}"] = ok_interp.astype(int)
grp["fair_available"] = grp["fair_shin_side_over"].notna().astype(int)
grp_ok = grp[grp["fair_available"] == 1].copy()
log("entry-book fair available rows:", len(grp_ok), "books:", grp_ok["book"].value_counts().to_dict())

# side-specific fair: Kalshi side yes = over threshold
for nm in ["shin", "power", "simple"]:
    col = f"fair_{nm}_side_over"
    grp_ok[f"fair_{nm}_side"] = np.where(grp_ok["side"] == "yes", grp_ok[col], 1.0 - grp_ok[col])

agg = grp_ok.groupby(["ticker", "side", "horizon", "snapshot_id"]).agg(
    n_books=("book", "nunique"),
    cons_shin=("fair_shin_side", "median"),
    cons_power=("fair_power_side", "median"),
    cons_simple=("fair_simple_side", "median"),
    cons_shin_mean=("fair_shin_side", "mean"),
    cons_power_mean=("fair_power_side", "mean"),
    interp_share=("line_interp_shin", "mean"),
).reset_index()

book_fair = grp_ok.pivot_table(index=["ticker", "side", "horizon", "snapshot_id"], columns="book",
                               values="fair_shin_side", aggfunc="median").reset_index()
book_fair.columns = ["ticker", "side", "horizon", "snapshot_id"] + ["bf_" + str(c) for c in book_fair.columns[4:]]

ent = entries.merge(agg, on=["ticker", "side", "horizon", "snapshot_id"], how="left")
ent = ent.merge(book_fair, on=["ticker", "side", "horizon", "snapshot_id"], how="left")
ent["edge_vs_ask_shin"] = ent["cons_shin"] - ent["ask"]
ent["edge_vs_bid_shin"] = ent["cons_shin"] - ent["bid"]
ent["edge_vs_L1c_shin"] = ent["cons_shin"] - ent["L_1c"]
ent["edge_vs_mid_shin"] = ent["cons_shin"] - ent["mid"]
ent["edge_vs_ask_power"] = ent["cons_power"] - ent["ask"]
ent["edge_vs_bid_power"] = ent["cons_power"] - ent["bid"]
ent["edge_vs_ask_simple"] = ent["cons_simple"] - ent["ask"]
ent["multi_book"] = (ent["n_books"] >= 2).astype(int)

book_cols = [c for c in ent.columns if c.startswith("bf_")]
ent.to_parquet(WORK / "f3_entries.parquet", index=False)
log("saved f3_entries.parquet rows:", len(ent), "book cols:", book_cols)

by_h = {}
for h, sub in ent.groupby("horizon"):
    by_h[int(h)] = {
        "n_entries": int(len(sub)), "n_tickers": int(sub["ticker"].nunique()),
        "n_dates": int(sub["slate_date"].nunique()), "n_games": int(sub["gid"].nunique()),
        "matched_any": int(sub["cons_shin"].notna().sum()),
        "matched_multi_book": int(sub["multi_book"].sum()),
        "matched_multi_book_dates": int(sub.loc[sub["multi_book"] == 1, "slate_date"].nunique()),
        "mean_n_books_matched": float(sub.loc[sub["cons_shin"].notna(), "n_books"].mean()) if sub["cons_shin"].notna().any() else None,
        "mean_edge_vs_ask": float(sub["edge_vs_ask_shin"].mean()) if sub["edge_vs_ask_shin"].notna().any() else None,
        "mean_edge_vs_bid": float(sub["edge_vs_bid_shin"].mean()) if sub["edge_vs_bid_shin"].notna().any() else None,
        "fill_bid_rate_emp": float(sub["fill_bid"].mean()), "fill_1c_rate_emp": float(sub["fill_1c"].mean()),
    }
summary = {
    "qtl_settled_prop_quote_rows": int(len(quotes)), "case_entries_total": int(len(entries)),
    "sb_pair_rows": int(len(pair)), "by_horizon": by_h, "books_in_panel": book_cols,
    "sports": sorted(ent["sport"].unique().tolist()), "market_types": sorted(ent["market_type"].unique().tolist()),
    "interp_max_gap_points": MAX_GAP,
}
with open(WORK / "f3_entries_summary.json", "w") as fh:
    json.dump(summary, fh, indent=2)
log("summary:", json.dumps(by_h, indent=2)[:3000])
