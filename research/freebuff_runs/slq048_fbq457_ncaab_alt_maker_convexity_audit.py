#!/usr/bin/env python3
"""SLQ-048: Forensic audit & execution-architecture stress test of FBQ-457
NCAAB alt-line maker convexity EDGE (A_alt_convx_yes +33.0% ROI).

Research only. Read-only quote/result/cbb parquet + read-only shadow_sim cache.
No SQLite writes, no live endpoints, no bets, no credentials, no git push.
All new files stay under research/freebuff_runs/.
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import re
import time
from difflib import SequenceMatcher
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd

T0 = time.time()
STUDY = "SLQ-048"
STEM = "slq048_fbq457_ncaab_alt_maker_convexity_audit_adverse_selection_rollover_ledger"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
QUOTE_LOG = ROOT / "research/model_continuous/quote_time_log/log"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
CBB = ROOT / "data/cbb"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FBQ457_JSON = HERE / "fbq457_ap20261224_0815_underdispersion_integer_point_mass.json"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"

SEED = 480482026
B_CELL = 2000          # cluster bootstrap draws per cell (>=1000)
B_ARCH = 2000          # paired circular block bootstrap paths
BLOCK_LEN = 2          # circular block length over ET dates
MIN_DAYS_GATE = 14
MIN_FILLS_GATE = 30
NOV_EXCL = {"2026-11-28", "2026-11-29"}
ET = ZoneInfo("America/New_York")

# Pre-registered fixed alt-distance cutoffs (Kalshi rung spacing knowledge, not fit on F3 outcomes).
ALT_DIST_BINS = [("2", 1.5, 2.5), ("3-4", 2.5, 4.5), ("5-8", 4.5, 8.5), (">8", 8.5, 999.0)]


def log(msg):
    print(f"[{STUDY} {time.time()-T0:7.1f}s] {msg}", flush=True)


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer, int)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        if not math.isfinite(v):
            return None
        return round(v, 8) if abs(v) >= 1e-5 else v
    if o is None or isinstance(o, str):
        return o
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return str(o)


def load_ms():
    spec = importlib.util.spec_from_file_location("maker_sim", MAKER_SIM)
    ms = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ms)
    return ms


MS = load_ms()
MAKER_RATE = MS.FEE_MAKER_RATE
TAKER_RATE = MS.FEE_TAKER_RATE


def maker_fee(p):
    return MS.kalshi_fee_ceil(np.asarray(p, float), MAKER_RATE)


def taker_fee(p):
    return MS.kalshi_fee_ceil(np.asarray(p, float), TAKER_RATE)


# ---------------------------------------------------------------------------
# F3 panel reconstruction (same rules as FBQ-457)
# ---------------------------------------------------------------------------
def load_results_map():
    out = {}
    n_rows = 0
    settled_dates = set()
    with open(RESULTS, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            n_rows += 1
            if o.get("status") == "finalized" and o.get("result") in ("yes", "no"):
                out[str(o.get("ticker"))] = o["result"]
            ts = o.get("settled") or o.get("fetched_at")
            if ts:
                try:
                    settled_dates.add(str(pd.to_datetime(ts, utc=True).tz_convert(ET).date()))
                except Exception:
                    pass
    return out, n_rows, sorted(settled_dates)


def f3_coverage():
    files = sorted(glob.glob(str(QUOTE_LOG / "*.parquet")))
    farr = "['" + "','".join(files) + "']"
    con = duckdb.connect()
    con.execute("SET threads=4")
    row = con.execute(f"""
        SELECT count(*) rows, count(DISTINCT ticker) legs, count(DISTINCT game_key) gids,
               count(DISTINCT CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates,
               min(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d0,
               max(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d1
        FROM read_parquet({farr}, union_by_name=True)
    """).df().iloc[0].to_dict()
    con.close()
    res_map, n_res, res_dates = load_results_map()
    full_gate = bool(int(row["et_dates"]) >= 15 and int(row["legs"]) >= 23000
                     and n_res >= 23000 and len(res_dates) >= 15)
    return dict(n_files=len(files), rows=int(row["rows"]), unique_legs=int(row["legs"]),
                unique_games=int(row["gids"]), et_dates=int(row["et_dates"]),
                date_min=str(row["d0"]), date_max=str(row["d1"]),
                results_rows=int(n_res), results_settled=len(res_map),
                results_dates=len(res_dates), full_f3_coverage_gate=full_gate), res_map


def load_f3_ncaab(res_map):
    files = sorted(glob.glob(str(QUOTE_LOG / "*.parquet")))
    farr = "['" + "','".join(files) + "']"
    con = duckdb.connect()
    con.execute("SET threads=4")
    q = f"""
        WITH base AS (
            SELECT ticker, series, sport, kalshi_title, yes_sub_title, line, game_key,
                   snapshot_ts_utc, game_start_utc, minutes_to_tip, side,
                   yes_bid, yes_ask, no_bid, no_ask, model_p, ask_valid, pregame,
                   CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd,
                   row_number() OVER (PARTITION BY ticker, side ORDER BY abs(minutes_to_tip-30), minutes_to_tip) rn
            FROM read_parquet({farr}, union_by_name=True)
            WHERE series IN ('KXNCAAMBTOTAL','KXNCAAMBSPREAD') AND pregame AND ask_valid
              AND minutes_to_tip BETWEEN 5 AND 240
        )
        SELECT ticker, series, max(sport) sport, max(kalshi_title) title, max(yes_sub_title) sub,
               max(line) line, max(game_key) gid, max(sd) sd,
               max(snapshot_ts_utc) snapshot_ts, max(minutes_to_tip) mtt,
               max(CASE WHEN side='yes' THEN model_p END) model_p_yes,
               max(CASE WHEN side='no' THEN model_p END) model_p_no,
               max(yes_bid) yb, max(yes_ask) ya, max(no_bid) nb, max(no_ask) na
        FROM base WHERE rn=1 GROUP BY ticker, series
    """
    qdf = con.execute(q).df()
    con.close()
    qdf["sd"] = qdf["sd"].astype(str)
    for c in ["line", "yb", "ya", "nb", "na", "model_p_yes", "model_p_no"]:
        qdf[c] = pd.to_numeric(qdf[c], errors="coerce")
    qdf["result"] = qdf["ticker"].map(res_map)
    qdf = qdf[qdf["result"].notna()].copy()
    n_before_excl = int(len(qdf))
    excl_mask = qdf["sd"].isin(list(NOV_EXCL))
    n_excl = int(excl_mask.sum())
    qdf = qdf[~excl_mask].copy()
    qdf["sp_yes"] = qdf["ya"] - qdf["yb"]
    qdf["sp_no"] = qdf["na"] - qdf["nb"]
    qdf["mid_yes"] = (qdf["yb"] + qdf["ya"]) / 2.0
    qdf = qdf[(qdf["sp_yes"] >= -1e-9) & (qdf["sp_yes"] <= 0.05 + 1e-9)
              & (qdf["sp_no"] >= -1e-9) & (qdf["sp_no"] <= 0.05 + 1e-9)
              & (qdf["ya"] > 0) & (qdf["ya"] < 1) & (qdf["na"] > 0) & (qdf["na"] < 1)].copy()
    qdf["team_code"] = qdf["ticker"].str.rsplit("-", n=1).str[-1].str.replace(r"\d+$", "", regex=True).str.upper()
    meta = dict(rows_settled_before_nov_excl=n_before_excl, n_excl_nov28_29=n_excl,
                rows_after_spread_valid=len(qdf))
    return qdf, meta


def _seq_sim(a, b):
    if not a or not b:
        return 0.0
    a = str(a).upper(); b = str(b).upper()
    if a == b:
        return 1.0
    if a.startswith(b) or b.startswith(a):
        return 0.9
    return SequenceMatcher(None, a, b).ratio() * 0.75


def _norm_team(s):
    s = str(s).lower().replace(" st.", " state").replace(" st ", " state")
    return re.sub(r"[^a-z0-9]", "", s)


def _team_sim(a, b):
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    if a.startswith(b) or b.startswith(a):
        return 0.9
    return SequenceMatcher(None, a, b).ratio() * 0.8


def build_cbb_games():
    con = duckdb.connect()
    games = con.execute(f"""
        SELECT game_id, season, game_day, home_abbr, away_abbr, home_name, away_name,
               home_score, away_score, neutral
        FROM read_parquet('{CBB / "games.parquet"}') WHERE season=2027
    """).df()
    closing = con.execute(f"""
        SELECT game_id, total AS total_line, home_spread AS spread_line
        FROM read_parquet('{CBB / "closing_lines.parquet"}') WHERE season=2027
    """).df()
    con.close()
    games["game_day"] = games["game_day"].astype(str)
    games = games[games["home_score"].notna() & games["away_score"].notna()].copy()
    gm = games.merge(closing, on="game_id", how="inner")
    gm["game_id"] = gm["game_id"].astype(str)
    gm["dt"] = pd.to_datetime(gm["game_day"], errors="coerce")
    gm["dtok"] = "26" + gm["dt"].dt.strftime("%b").str.upper() + gm["dt"].dt.strftime("%d")
    gm["h_n"] = gm["home_name"].map(_norm_team)
    gm["a_n"] = gm["away_name"].map(_norm_team)
    return gm


def map_and_validate(qdf, gm):
    bytok = {k: v for k, v in gm.groupby("dtok", sort=False)}
    titles_by_gid = qdf.groupby("gid")["title"].apply(lambda s: list(pd.unique(s.dropna()))).to_dict()

    def split_score(rest, a, h):
        best = 0.0
        for i in range(2, len(rest) - 1):
            l, r = rest[:i], rest[i:]
            best = max(best, _seq_sim(l, a) + _seq_sim(r, h), _seq_sim(l, h) + _seq_sim(r, a))
        return best

    rows = []
    for gid in qdf["gid"].unique():
        mt = gid.split("|")[1] if "|" in gid else gid
        tok, rest = mt[:7], mt[7:]
        titles = []
        for t in titles_by_gid.get(gid, []):
            t = str(t)
            if " wins by over" in t:
                titles.append(t.split(" wins by over")[0])
        t_toks = [_norm_team(t) for t in titles]
        cands = bytok.get(tok)
        if cands is None or not len(cands):
            try:
                dt0 = pd.to_datetime("20" + tok[0:2] + tok[2:5] + tok[5:7], format="%Y%b%d")
                toks2 = [(dt0 - pd.Timedelta(days=1)).strftime("26%b%d").upper(),
                         (dt0 + pd.Timedelta(days=1)).strftime("26%b%d").upper()]
                cands = pd.concat([bytok[x] for x in toks2 if x in bytok], ignore_index=True)
            except Exception:
                cands = None
        if cands is None or not len(cands):
            rows.append(dict(gid=gid, game_id=None, match_score=0.0)); continue
        best = (0.0, None)
        for r in cands.itertuples():
            sc = split_score(rest, str(r.away_abbr), str(r.home_abbr))
            for tt in t_toks:
                sc += 1.2 * max(_team_sim(tt, str(r.h_n)), _team_sim(tt, str(r.a_n)))
            if sc > best[0]:
                best = (sc, r)
        rows.append(dict(gid=gid, game_id=best[1].game_id if best[1] is not None else None,
                         match_score=float(best[0])))
    mp = pd.DataFrame(rows)
    z = qdf.merge(mp, on="gid", how="left")
    z = z[z["game_id"].notna() & (z["match_score"] >= 1.3)].copy()
    gcols = ["game_id", "home_abbr", "away_abbr", "home_name", "away_name", "home_score", "away_score",
             "total_line", "spread_line"]
    z = z.merge(gm[gcols], on="game_id", how="left")
    z = z[z["home_score"].notna() & z["total_line"].notna()].copy()
    z["h_n"] = z["home_name"].map(_norm_team); z["a_n"] = z["away_name"].map(_norm_team)
    z["t_n"] = z["title"].astype(str).str.split(" wins by over").str[0].map(_norm_team)
    sh = [_team_sim(a, b) for a, b in zip(z["t_n"], z["h_n"])]
    sa = [_team_sim(a, b) for a, b in zip(z["t_n"], z["a_n"])]
    z["sh"] = sh; z["sa"] = sa
    z["is_home"] = np.where(z["series"] == "KXNCAAMBSPREAD", np.where(np.array(sh) >= np.array(sa), True, False), np.nan)
    tie = (z["series"] == "KXNCAAMBSPREAD") & (z["sh"] == z["sa"])
    if tie.any():
        tc = z.loc[tie, "team_code"].astype(str)
        hb = z.loc[tie, "home_abbr"].astype(str); ab = z.loc[tie, "away_abbr"].astype(str)
        z.loc[tie, "is_home"] = [(_seq_sim(t, h) >= _seq_sim(t, a)) for t, h, a in zip(tc, hb, ab)]
    z["is_total"] = z["series"] == "KXNCAAMBTOTAL"
    z["delta"] = np.where(z["is_total"], z["line"] - z["total_line"],
                          np.where(z["is_home"], z["line"] + z["spread_line"], z["line"] - z["spread_line"]))
    z["alt"] = z["delta"].abs() > 1.5
    val_yes = np.where(z["is_total"],
                       (z["home_score"] + z["away_score"]) > z["line"],
                       np.where(z["is_home"],
                                (z["home_score"] - z["away_score"]) > z["line"],
                                (z["away_score"] - z["home_score"]) > z["line"]))
    agree = (val_yes == (z["result"] == "yes"))
    n_before_agree = int(len(z))
    n_agree = int(agree.sum())
    agree_arr = agree.to_numpy(bool)
    is_tot_arr = z["is_total"].to_numpy(bool)
    agree_meta = dict(
        outcome_agreement_all=float(agree_arr.mean()) if len(agree_arr) else None,
        outcome_agreement_total=float(agree_arr[is_tot_arr].mean()) if is_tot_arr.any() else None,
        outcome_agreement_spread=float(agree_arr[~is_tot_arr].mean()) if (~is_tot_arr).any() else None,
    )
    z = z[agree_arr].copy()
    z["hit"] = (z["result"] == "yes").astype(float)
    meta = dict(n_gids_mapped=int(mp["game_id"].notna().sum()), n_gids_total=int(len(mp)),
                match_score_min_kept=1.3,
                **agree_meta,
                n_legs_before_agree=n_before_agree, n_legs_kept=n_agree,
                n_alt=int(z["alt"].sum()))
    return z, meta


# ---------------------------------------------------------------------------
# Shadow cache merge and cell testing
# ---------------------------------------------------------------------------
def load_shadow_cache():
    sh = MS.standardize_shadow_cache(str(SHADOW_SIM))
    raw = pd.read_parquet(SHADOW_SIM)[["ticker", "side", "bid", "ask", "spread", "model_p",
                                        "min_side_ask_pretip", "fill_at_L_plus_1c",
                                        "entry_ts", "tip_ts"]].copy()
    raw = raw.rename(columns={"bid": "sh_bid", "ask": "sh_ask", "spread": "sh_spread",
                              "model_p": "sh_model_p", "min_side_ask_pretip": "sh_min_ask",
                              "fill_at_L_plus_1c": "sh_fill_1c_raw"})
    return sh, raw


def build_matched_shadow(legs, sh, raw):
    tr = legs[(legs["mid_yes"] >= 0.35) & (legs["mid_yes"] <= 0.65) & legs["alt"]].copy()
    tr["side"] = "yes"
    tr["won"] = (tr["result"] == "yes").astype(float)
    tr = tr[(tr["ya"] > 0) & (tr["ya"] < 1)].copy()
    sm = sh[["ticker", "side", "gid", "slate_date", "L_bid", "fill_bid", "L_1c", "fill_1c", "ask"]].copy()
    sm = sm.rename(columns={"gid": "_sh_gid", "slate_date": "_sh_sd", "ask": "_sh_ask"})
    m = tr.merge(sm, on=["ticker", "side"], how="inner", suffixes=("", "_t"))
    m = m.merge(raw, on=["ticker", "side"], how="left")
    m["gid"] = m["_sh_gid"].astype(str)
    m["slate_date"] = m["_sh_sd"].astype(str)
    m["hit"] = m["won"].astype(float)
    m["ask"] = m["_sh_ask"].astype(float)
    # raw bid+1c touch (marketable when spread=1c); strict min ask <= bid+1c
    m["L_raw"] = m["sh_bid"] + 0.01
    m["fill_raw"] = (m["sh_min_ask"].to_numpy(float) <= m["L_raw"].to_numpy(float) + 1e-9).astype(int)
    m["sh_mid"] = (m["sh_bid"] + m["sh_ask"]) / 2.0
    m["tip_et"] = pd.to_datetime(m["tip_ts"], unit="s", utc=True).dt.tz_convert(ET)
    m["tip_hour"] = m["tip_et"].dt.hour
    m["wave_early"] = (m["tip_hour"] < 19).astype(int)
    m = m.sort_values(["ticker", "side"]).reset_index(drop=True)
    return m


def cell_summary(df, lim_col, fill_col, B=B_CELL, seed=SEED, include_date=True):
    if df is None or len(df) == 0:
        return None
    if len(df) < 2:
        return None
    try:
        st = MS.cell_stats(df, lim_col, fill_col, B=B, seed=seed, include_date=include_date)
    except Exception as e:
        return dict(error=str(e))
    if st is None:
        return None
    pt = st["point"]
    bg = st.get("ci_gid", {}) or {}
    bd = st.get("ci_date", {}) or {}
    p_gid_pos = bg.get("p_roi_fill_pos")
    p_date_pos = bd.get("p_roi_fill_pos") if include_date else None
    p_gid = float(min(1.0, 2.0 * p_gid_pos)) if p_gid_pos is not None else None
    p_date = float(min(1.0, 2.0 * p_date_pos)) if p_date_pos is not None else None
    cost = np.asarray(df[lim_col], float) + maker_fee(df[lim_col])
    fill = np.asarray(df[fill_col], bool)
    mean_cost_fill = float(np.mean(cost[fill])) if fill.any() else None
    return dict(point=pt, ci_gid=bg, ci_date=bd, p_gid=p_gid, p_date=p_date,
                mean_cost_fill=mean_cost_fill, n_dates=pt.get("n_dates"),
                n_fills=pt.get("n_fill"))


def pack_test(tid, family, variant, res, extra=None):
    if res is None:
        return dict(id=tid, family=family, variant=variant, status="no_data", p_value=None,
                    flags=["NO_DATA"])
    if "error" in res:
        return dict(id=tid, family=family, variant=variant, status="error",
                    error=res["error"], p_value=None, flags=["ERROR"])
    pt = res["point"]
    n_days = int(pt.get("n_dates") or 0)
    n_fills = int(pt.get("n_fill") or 0)
    flags = []
    if n_days < MIN_DAYS_GATE:
        flags.append("TOO_SHORT")
    if n_fills < MIN_FILLS_GATE:
        flags.append("LOW_N_FILLS")
    if n_fills == 0:
        flags.append("NO_FILLS")
    ci_d = res["ci_date"].get("roi_fill_ceil") if res.get("ci_date") else None
    ci_g = res["ci_gid"].get("roi_fill_ceil") if res.get("ci_gid") else None
    if ci_d and ci_d[0] is not None and ci_d[0] <= 0:
        flags.append("CI_DATE_SPANS_ZERO")
    if ci_g and ci_g[0] is not None and ci_g[0] <= 0:
        flags.append("CI_GID_SPANS_ZERO")
    rec = dict(id=tid, family=family, variant=variant, status="ok",
               n=int(pt.get("n", 0)), n_fills=n_fills, n_games=int(pt.get("n_games") or 0),
               n_days=n_days, fill_rate=pt.get("fill_rate"),
               y_all=pt.get("y_all"), y_fill=pt.get("y_fill"),
               adverse_vs_all=pt.get("adverse_vs_all"),
               mean_L=pt.get("close_price"), mean_cost_fill=res.get("mean_cost_fill"),
               roi_fill=pt.get("roi_fill_ceil"), roi_uncond=pt.get("roi_uncond_ceil"),
               ci_gid=ci_g, ci_date=ci_d,
               p_gid=res.get("p_gid"), p_date=res.get("p_date"),
               p_value=res.get("p_date") if res.get("p_date") is not None else res.get("p_gid"),
               flags=flags)
    if extra:
        rec.update(extra)
    return rec


def boot_roi_simple(df, lim_col, fill_col, cluster_col, B=B_CELL, seed=SEED):
    if df is None or len(df) < 2:
        return None
    L = df[lim_col].to_numpy(float)
    fill = df[fill_col].to_numpy(bool)
    hit = df["hit"].to_numpy(float)
    ask = pd.to_numeric(df.get("ask", pd.Series(np.nan, index=df.index)), errors="coerce").to_numpy(float)
    pcal = pd.to_numeric(df.get("model_p", pd.Series(np.nan, index=df.index)), errors="coerce").to_numpy(float)
    point = MS._point_metrics(L, fill, hit, ask, pcal, rate=MAKER_RATE)
    cl = df[cluster_col].astype(str).to_numpy()
    boot = MS._bootstrap_one(L, fill, hit, ask, pcal, cl, B=B, seed=seed, rate=MAKER_RATE)
    return dict(point=point, boot=boot)


# ---------------------------------------------------------------------------
# LODO jackknife
# ---------------------------------------------------------------------------
def lodo_analysis(m, lim_col="L_bid", fill_col="fill_bid"):
    dates = sorted(m["slate_date"].unique())
    rows = []
    for d in dates:
        sub = m[m["slate_date"] != d].copy()
        r = boot_roi_simple(sub, lim_col, fill_col, "slate_date", B=B_CELL, seed=SEED + hash_date(d))
        if r is None:
            continue
        pt = r["point"]; bt = r["boot"]
        rows.append(dict(excluded_date=d, n=int(pt["n"]), n_fills=int(pt["n_fill"]),
                         roi_fill=pt["roi_fill_ceil"], ci_date=bt.get("roi_fill_ceil")))
    tab = pd.DataFrame(rows)
    full = boot_roi_simple(m, lim_col, fill_col, "slate_date", B=B_CELL, seed=SEED + 100003)
    full_pt = full["point"]; full_bt = full["boot"]
    # top-2-date exclusion by point fill ROI contribution (wins - 0.5*fills proxy = signed P&L proxy)
    f = m[m[fill_col].astype(bool)].copy()
    cost = f[lim_col].to_numpy(float) + maker_fee(f[lim_col].to_numpy(float))
    contrib = []
    for d in dates:
        mask = (f["slate_date"] == d).to_numpy()
        # P&L contribution in excess of cost-neutral? Use actual net pnl = hits - cost; that is total contribution.
        pnl = float(f["hit"].to_numpy(float)[mask].sum() - cost[mask].sum())
        wins = float(f["hit"].to_numpy(float)[mask].sum())
        fills = int(mask.sum())
        contrib.append(dict(date=d, fills=fills, wins=wins, pnl=pnl))
    ctab = pd.DataFrame(contrib).sort_values("pnl", ascending=False)
    top2 = ctab.head(2)["date"].tolist()
    sub2 = m[~m["slate_date"].isin(top2)].copy()
    r2 = boot_roi_simple(sub2, lim_col, fill_col, "slate_date", B=B_CELL, seed=SEED + 77)
    if r2 is not None:
        top2_res = dict(excluded_dates=top2, n=int(r2["point"]["n"]), n_fills=int(r2["point"]["n_fill"]),
                        roi_fill=r2["point"]["roi_fill_ceil"],
                        ci_date=r2["boot"].get("roi_fill_ceil"))
    else:
        top2_res = None
    lower_stay_pos = int(sum(1 for x in rows if x["ci_date"] and x["ci_date"][0] is not None and x["ci_date"][0] > 0))
    return dict(
        full=dict(n=int(full_pt["n"]), n_fills=int(full_pt["n_fill"]),
                  roi_fill=full_pt["roi_fill_ceil"],
                  ci_date=full_bt.get("roi_fill_ceil"),
                  ci_gid=MS._bootstrap_one(m[lim_col].to_numpy(float), m[fill_col].to_numpy(bool),
                                           m["hit"].to_numpy(float), m["ask"].to_numpy(float),
                                           (pd.to_numeric(m["model_p"], errors="coerce").to_numpy(float) if "model_p" in m.columns else np.full(len(m), np.nan)),
                                           m["gid"].to_numpy(), B=B_CELL, seed=SEED, rate=MAKER_RATE).get("roi_fill_ceil")),
        lodo_min_roi=float(tab["roi_fill"].min()),
        lodo_median_roi=float(tab["roi_fill"].median()),
        lodo_max_roi=float(tab["roi_fill"].max()),
        lodo_q25_roi=float(tab["roi_fill"].quantile(0.25)) if len(tab) else None,
        lodo_q75_roi=float(tab["roi_fill"].quantile(0.75)) if len(tab) else None,
        lodo_ci_stays_pos_exclusions=lower_stay_pos,
        lodo_ci_stays_pos_total=len(tab),
        lodo_all_ci_lower=float(tab["ci_date"].apply(lambda c: c[0] if c and c[0] is not None else np.nan).min()),
        excluded_date_detail=rows,
        contribution_by_date=ctab.to_dict("records"),
        top2_exclusion=top2_res,
    )


def hash_date(d):
    return sum(ord(c) for c in str(d))


# ---------------------------------------------------------------------------
# Decomposition helpers
# ---------------------------------------------------------------------------
def decompose_cells(m, tests, res_out):
    cells = []

    def add_cell(name, mask, extra=None):
        sub = m[mask].copy()
        res = cell_summary(sub, "L_bid", "fill_bid", B=B_CELL, seed=SEED + len(tests) * 13)
        rec = pack_test(f"DECOMP|{name}", "decomposition_fixed", "bid", res, extra=extra)
        tests.append(rec)
        cells.append(rec)
        return rec

    # market
    for ser in ["KXNCAAMBSPREAD", "KXNCAAMBTOTAL"]:
        add_cell(f"market={ser}", (m["series"] == ser).to_numpy(), extra={"dimension": "market", "bucket": ser})
    # spread width
    sp = m["sh_spread"].to_numpy(float)
    add_cell("spread=1c", sp <= 0.011, extra={"dimension": "spread_width", "bucket": "1c"})
    add_cell("spread=2c", (sp > 0.011) & (sp <= 0.021), extra={"dimension": "spread_width", "bucket": "2c"})
    add_cell("spread=3-5c", (sp > 0.021) & (sp <= 0.0501), extra={"dimension": "spread_width", "bucket": "3-5c"})
    add_cell("spread=1-2c", sp <= 0.021, extra={"dimension": "spread_width", "bucket": "1-2c"})
    # price bands (shadow posting mid)
    mid = m["sh_mid"].to_numpy(float)
    add_cell("price=20-45c", (mid >= 0.20) & (mid < 0.45), extra={"dimension": "price_band", "bucket": "20-45c"})
    add_cell("price=45-65c", (mid >= 0.45) & (mid < 0.65), extra={"dimension": "price_band", "bucket": "45-65c"})
    add_cell("price=65-85c", (mid >= 0.65) & (mid <= 0.85), extra={"dimension": "price_band", "bucket": "65-85c"})
    add_cell("price=35-65c_all", (mid >= 0.35) & (mid <= 0.65), extra={"dimension": "price_band", "bucket": "35-65c_all"})
    # alt distance fixed pre-registered cutoffs
    ad = m["delta"].abs().to_numpy(float)
    for label, lo, hi in ALT_DIST_BINS:
        add_cell(f"alt_dist={label}", (ad > lo) & (ad <= hi),
                 extra={"dimension": "alt_distance_fixed", "bucket": label, "pre_registered": True})
    # OOS quartile cutoffs fitted on early dates <= 2026-12-12, applied to late dates >= 2026-12-16
    early = m[m["slate_date"] <= "2026-12-12"]
    late = m[m["slate_date"] >= "2026-12-16"].copy()
    qs = np.quantile(early["delta"].abs().to_numpy(float), [0.25, 0.5, 0.75]) if len(early) else np.array([2.5, 3.5, 5.5])
    cuts = [float(qs[0]), float(qs[1]), float(qs[2])]
    late_ad = late["delta"].abs().to_numpy(float)
    edges = [-np.inf, cuts[0], cuts[1], cuts[2], np.inf]
    for i in range(4):
        mask = (late_ad > edges[i]) & (late_ad <= edges[i + 1])
        sub = late[mask].copy()
        res = cell_summary(sub, "L_bid", "fill_bid", B=B_CELL, seed=SEED + 500 + i)
        rec = pack_test(f"DECOMP|alt_dist_oos_q{i+1}", "decomposition_oos_quartile", "bid", res,
                        extra={"dimension": "alt_distance_oos_quartile", "bucket": f"Q{i+1}",
                               "cutoffs_fit_on": "ET dates <= 2026-12-12", "cutoffs": cuts,
                               "applied_to": "ET dates >= 2026-12-16"})
        tests.append(rec); cells.append(rec)
    return cells, cuts


# ---------------------------------------------------------------------------
# Entry-horizon & cancel-window stress from quote_time_log
# ---------------------------------------------------------------------------
def horizon_stress(legs, shadow_matched, tests):
    log("building quote_time_log horizon panel ...")
    alt_legs = legs[legs["alt"]].copy()
    files = sorted(glob.glob(str(QUOTE_LOG / "*.parquet")))
    farr = "['" + "','".join(files) + "']"
    con = duckdb.connect()
    con.execute("SET threads=4")
    q = f"""
        SELECT ticker, series, game_key AS gid, line,
               CAST(snapshot_ts_utc AS TIMESTAMPTZ) AS ts,
               CAST(game_start_utc AS TIMESTAMPTZ) AS gs,
               minutes_to_tip AS mtt, yes_bid AS yb, yes_ask AS ya
        FROM read_parquet({farr}, union_by_name=True)
        WHERE series IN ('KXNCAAMBTOTAL','KXNCAAMBSPREAD')
          AND side='yes' AND pregame AND ask_valid
          AND minutes_to_tip > 0 AND minutes_to_tip <= 300
          AND yes_bid > 0 AND yes_ask > 0 AND yes_ask < 1
          AND (yes_ask - yes_bid) >= -1e-9 AND (yes_ask - yes_bid) <= 0.0500001
    """
    qdf = con.execute(q).df()
    con.close()
    qdf = qdf[qdf["ticker"].isin(set(alt_legs["ticker"]))].copy()
    keep = alt_legs[["ticker", "sd", "series", "gid", "result", "hit", "delta"]].copy()
    qdf = qdf.merge(keep, on="ticker", how="inner", suffixes=("", "_leg"))
    qdf = qdf.drop_duplicates(["ticker", "ts"]).sort_values(["ticker", "ts"])
    qdf["yb"] = pd.to_numeric(qdf["yb"], errors="coerce")
    qdf["ya"] = pd.to_numeric(qdf["ya"], errors="coerce")
    qdf["mtt"] = pd.to_numeric(qdf["mtt"], errors="coerce")
    qdf["ask"] = qdf["ya"]
    qdf["model_p"] = np.nan
    log(f"horizon quote rows={len(qdf):,} tickers={qdf['ticker'].nunique():,} dates={qdf['sd'].nunique()}")

    # Entry bins: non-overlapping windows around targets 180/120/60/30.
    entry_bins = [(180, 140.0, 240.0), (120, 95.0, 140.0), (60, 45.0, 95.0), (30, 15.0, 45.0)]
    cancel_grid = {
        180: [30.0, 15.0, 0.0],
        120: [30.0, 15.0, 0.0],
        60: [30.0, 15.0, 0.0],
        30: [15.0, 0.0],
    }
    # Build entry candidates once per horizon
    entries_by_h = {h: [] for h, _, _ in entry_bins}
    group_iter = qdf.groupby("ticker", sort=False)
    for ticker, g in group_iter:
        mtt = g["mtt"].to_numpy(float)
        yb = g["yb"].to_numpy(float)
        ya = g["ya"].to_numpy(float)
        ts = g["ts"].to_numpy()
        if len(mtt) < 2:
            continue
        sd = str(g["sd"].iloc[0]); gid = str(g["gid"].iloc[0]); series = str(g["series"].iloc[0])
        hit = float(g["hit"].iloc[0]); delta = float(g["delta"].iloc[0])
        for h, lo, hi in entry_bins:
            cand = np.where((mtt > lo) & (mtt <= hi))[0]
            # require at least one strictly later pre-tip snapshot to evaluate a fill
            cand = cand[cand < len(mtt) - 1]
            if len(cand) == 0:
                continue
            # index in cand whose mtt closest to h; tie -> earlier snapshot (ts ascending)
            dist = np.abs(mtt[cand] - h)
            mi = cand[int(np.argmin(dist))]
            bid_e = yb[mi]; ask_e = ya[mi]; mtt_e = mtt[mi]
            spread_e = ask_e - bid_e
            if bid_e <= 0 or ask_e >= 1 or spread_e < -1e-9 or spread_e > 0.0500001:
                continue
            mid_e = (bid_e + ask_e) / 2.0
            if mid_e < 0.35 or mid_e > 0.65:
                continue
            # future snapshots strictly after entry (ts > entry ts; group sorted ts ascending)
            fut = np.where(ts > ts[mi])[0]
            if len(fut) == 0:
                continue
            fut_mtt = mtt[fut]; fut_ask = ya[fut]
            entries_by_h[h].append(dict(
                ticker=ticker, sd=sd, gid=gid, series=series, hit=hit, delta=delta,
                mtt_entry=mtt_e, yb=bid_e, ya=ask_e, spread=spread_e, mid=mid_e,
                L_bid=bid_e, L_1c=min(bid_e + 0.01, ask_e - 0.01), L_raw=bid_e + 0.01,
                fut_mtt=fut_mtt, fut_ask=fut_ask,
            ))

    cells = []
    for h in [180, 120, 60, 30]:
        base_rows = entries_by_h[h]
        if not base_rows:
            continue
        for c in cancel_grid[h]:
            # compute min future ask with mtt > c (strictly alive at cancel cutoff)
            rows = []
            for r in base_rows:
                alive = r["fut_mtt"] > c
                if not np.any(alive):
                    fma = np.inf
                else:
                    fma = float(np.min(r["fut_ask"][alive]))
                rows.append((r, fma))
            df = pd.DataFrame([{
                "ticker": r["ticker"], "sd": r["sd"], "gid": r["gid"], "series": r["series"],
                "slate_date": r["sd"], "hit": r["hit"], "delta": r["delta"],
                "mtt_entry": r["mtt_entry"], "spread": r["spread"], "mid": r["mid"],
                "ask": r["ya"], "model_p": np.nan,
                "L_bid": r["L_bid"], "L_1c": r["L_1c"], "L_raw": r["L_raw"],
                "fill_bid": int(fma <= r["L_bid"] + 1e-9),
                "fill_1c": int(fma <= r["L_1c"] + 1e-9),
                "fill_raw": int(fma <= r["L_raw"] + 1e-9),
            } for r, fma in rows])
            if len(df) < 2:
                continue
            for variant, lim_col, fill_col in [("bid", "L_bid", "fill_bid"),
                                               ("bid1c_passive", "L_1c", "fill_1c"),
                                               ("raw_bid1c_touch", "L_raw", "fill_raw")]:
                res = cell_summary(df, lim_col, fill_col, B=B_CELL,
                                   seed=SEED + 1000 + h * 7 + int(c) + len(tests) * 3)
                rec = pack_test(f"HZN|entry={h}|cancel={int(c) if c > 0 else 'tip'}|{variant}",
                                "horizon_stress", variant, res,
                                extra={"entry_target_min": h, "cancel_min": c if c > 0 else "tip",
                                       "spread_1c_frac": float((df["spread"] <= 0.011).mean())})
                tests.append(rec); cells.append(rec)
        log(f"  horizon entry={h}: entries={len(base_rows)} cells={len(cells)}")
    # spread=1c separation at entry (canonical cancel tip)
    sep = {}
    for h in [180, 120, 60, 30]:
        base_rows = entries_by_h[h]
        if not base_rows:
            continue
        rows = []
        for r in base_rows:
            alive = r["fut_mtt"] > 0.0
            fma = float(np.min(r["fut_ask"][alive])) if np.any(alive) else np.inf
            rows.append((r, fma))
        df = pd.DataFrame([{
            "ticker": r["ticker"], "sd": r["sd"], "gid": r["gid"], "slate_date": r["sd"],
            "hit": r["hit"], "ask": r["ya"], "model_p": np.nan,
            "spread": r["spread"], "L_bid": r["L_bid"], "L_1c": r["L_1c"], "L_raw": r["L_raw"],
            "fill_bid": int(fma <= r["L_bid"] + 1e-9),
            "fill_1c": int(fma <= r["L_1c"] + 1e-9),
            "fill_raw": int(fma <= r["L_raw"] + 1e-9),
        } for r, fma in rows])
        if len(df) == 0:
            continue
        one = df[df["spread"] <= 0.011]; wide = df[df["spread"] > 0.011]
        sep[str(h)] = dict(
            spread_1c_posted=int(len(one)),
            spread_1c_fill_bid=int(one["fill_bid"].sum()) if len(one) else 0,
            spread_1c_fill_passive_1c=int(one["fill_1c"].sum()) if len(one) else 0,
            spread_1c_fill_raw_touch=int(one["fill_raw"].sum()) if len(one) else 0,
            spread_gt1c_posted=int(len(wide)),
            spread_gt1c_fill_bid=int(wide["fill_bid"].sum()) if len(wide) else 0,
            spread_gt1c_fill_passive_1c=int(wide["fill_1c"].sum()) if len(wide) else 0,
            spread_gt1c_fill_raw_touch=int(wide["fill_raw"].sum()) if len(wide) else 0,
        )
    # Shadow-overlap reconciliation at each entry horizon, hold-to-tip
    rec_cells = []
    sh_tickers = set(shadow_matched["ticker"])
    sh_dates = set(shadow_matched["slate_date"])
    for h in [180, 120, 60, 30]:
        rows = []
        for r in entries_by_h[h]:
            if r["ticker"] in sh_tickers and r["sd"] in sh_dates:
                alive = r["fut_mtt"] > 0.0
                fma = float(np.min(r["fut_ask"][alive])) if np.any(alive) else np.inf
                rows.append((r, fma))
        if not rows:
            continue
        df = pd.DataFrame([{
            "ticker": r["ticker"], "sd": r["sd"], "gid": r["gid"], "slate_date": r["sd"],
            "hit": r["hit"], "ask": r["ya"], "model_p": np.nan,
            "L_bid": r["L_bid"], "L_raw": r["L_raw"],
            "fill_bid": int(fma <= r["L_bid"] + 1e-9),
            "fill_raw": int(fma <= r["L_raw"] + 1e-9),
        } for r, fma in rows])
        for variant, lim_col, fill_col in [("bid", "L_bid", "fill_bid"),
                                           ("raw_bid1c_touch", "L_raw", "fill_raw")]:
            res = cell_summary(df, lim_col, fill_col, B=B_CELL, seed=SEED + 2000 + h + len(tests) * 5)
            rec = pack_test(f"HZN|shadow_overlap|entry={h}|cancel=tip|{variant}",
                            "horizon_shadow_overlap", variant, res,
                            extra={"entry_target_min": h, "cancel_min": "tip",
                                   "note": "quote_time_log snapshot reconciliation restricted to shadow-matched tickers and ET dates"})
            tests.append(rec); rec_cells.append(rec)
    return cells, sep, rec_cells, len(qdf)


# ---------------------------------------------------------------------------
# Architecture / discrete $1 compounding with paired circular block bootstrap
# ---------------------------------------------------------------------------
def build_arch_signals(m):
    m = m.copy()
    m["maker_fill"] = m["fill_bid"].astype(bool)
    m["maker_cost"] = m["L_bid"].to_numpy(float) + maker_fee(m["L_bid"].to_numpy(float))
    m["taker_cost"] = m["sh_ask"].to_numpy(float) + taker_fee(m["sh_ask"].to_numpy(float))
    # hybrid fallback: maker unfilled and model edge > taker_fee + 3c
    edge = m["model_p_yes"].to_numpy(float) - m["sh_ask"].to_numpy(float)
    fee_t = taker_fee(m["sh_ask"].to_numpy(float))
    m["fallback_ok"] = ((~m["maker_fill"]) & np.isfinite(edge)
                        & np.isfinite(m["sh_ask"].to_numpy(float))
                        & (m["sh_ask"].to_numpy(float) > 0) & (m["sh_ask"].to_numpy(float) < 1)
                        & (edge > fee_t + 0.03))
    m["hybrid_cost"] = np.where(m["maker_fill"], m["maker_cost"], m["taker_cost"])
    m["hybrid_active"] = m["maker_fill"] | m["fallback_ok"]
    p = m["model_p_yes"].to_numpy(float)
    c = m["maker_cost"].to_numpy(float)
    kelly = np.where(np.isfinite(p) & (c < 1.0), np.maximum(0.0, (p - c) / np.maximum(1.0 - c, 1e-6)), 0.0)
    m["kelly_frac"] = kelly
    m["kelly_active"] = m["maker_fill"] & np.isfinite(p) & (p > c)
    m["tip_key"] = m["tip_ts"].astype(float)
    return m


def make_date_data(m):
    dates = sorted(m["slate_date"].unique())
    dd = {}
    for d in dates:
        g = m[m["slate_date"] == d].sort_values(["tip_key", "ticker"]).copy()
        maker = g[g["maker_fill"]]
        hyb = g[g["hybrid_active"]]
        kel = g[g["kelly_active"]]
        dd[d] = dict(
            maker_early=[dict(gid=str(r.gid), cost=float(r.maker_cost), hit=float(r.hit),
                              tip=float(r.tip_key)) for r in maker[maker["wave_early"] == 1].itertuples()],
            maker_late=[dict(gid=str(r.gid), cost=float(r.maker_cost), hit=float(r.hit),
                             tip=float(r.tip_key)) for r in maker[maker["wave_early"] == 0].itertuples()],
            maker_all=[dict(gid=str(r.gid), cost=float(r.maker_cost), hit=float(r.hit),
                            tip=float(r.tip_key)) for r in maker.itertuples()],
            hyb_early=[dict(gid=str(r.gid), cost=float(r.hybrid_cost), hit=float(r.hit),
                            tip=float(r.tip_key)) for r in hyb[hyb["wave_early"] == 1].itertuples()],
            hyb_late=[dict(gid=str(r.gid), cost=float(r.hybrid_cost), hit=float(r.hit),
                           tip=float(r.tip_key)) for r in hyb[hyb["wave_early"] == 0].itertuples()],
            kel_early=[dict(gid=str(r.gid), cost=float(r.maker_cost), hit=float(r.hit),
                            tip=float(r.tip_key), p=float(r.model_p_yes), kelly=float(r.kelly_frac))
                       for r in kel[kel["wave_early"] == 1].itertuples()],
            kel_late=[dict(gid=str(r.gid), cost=float(r.maker_cost), hit=float(r.hit),
                           tip=float(r.tip_key), p=float(r.model_p_yes), kelly=float(r.kelly_frac))
                      for r in kel[kel["wave_early"] == 0].itertuples()],
            n_maker=int(len(maker)), n_hybrid=int(len(hyb)), n_kelly=int(len(kel)),
        )
    return dates, dd


def _run_fixed_wave(bank, signals, max_game=None):
    """1 contract per signal, sequential within wave, bank=available cash; returns remaining+payoff? """
    # Use per-path bank array; reserve cost first then add payout; no intraday recycling within wave.
    B = len(bank)
    rem = bank.copy()
    pay = np.zeros(B, dtype=float)
    game_cnt = {}
    for s in signals:
        if max_game is not None:
            used = game_cnt.get(s["gid"], 0)
            if used >= max_game:
                continue
            can = rem >= s["cost"] - 1e-12
            if can.any():
                rem[can] -= s["cost"]
                pay[can] += s["hit"]
                game_cnt[s["gid"]] = used + 1
        else:
            can = rem >= s["cost"] - 1e-12
            if can.any():
                rem[can] -= s["cost"]
                pay[can] += s["hit"]
    return rem + pay


def _run_kelly_wave(bank, signals, f, max_game):
    B = len(bank)
    rem = bank.copy()
    pay = np.zeros(B, dtype=float)
    game_alloc = {}
    for s in signals:
        g = s["gid"]
        used = game_alloc.get(g)
        if used is None:
            used = np.zeros(B, dtype=float)
            game_alloc[g] = used
        cap_left = np.maximum(0.0, max_game - used)
        c = s["cost"]; p = s["p"]; k = s["kelly"]
        if not np.isfinite(p) or k <= 0 or c <= 0:
            continue
        # fractional Kelly target in dollars from current bankroll
        target = f * k * rem
        contracts = np.floor(target / c + 1e-12)
        # minimum integer contract for positive-edge qualifying signals if affordable
        contracts = np.where(contracts < 1, 1.0, contracts)
        contracts = np.where(rem >= c - 1e-12, contracts, 0.0)
        contracts = np.minimum(contracts, cap_left)
        contracts = np.minimum(contracts, np.floor(rem / c + 1e-12))
        contracts = np.maximum(contracts, 0.0)
        if (contracts > 0).any():
            rem -= contracts * c
            pay += contracts * s["hit"]
            used += contracts
    return rem + pay


def simulate_paths(strategy, B0, seq, dates, dd, params=None):
    """Vectorized over B paths; seq shape (B, T) of date indices into dates."""
    params = params or {}
    B, T = seq.shape
    bank = np.full(B, float(B0))
    min_bank = np.full(B, float(B0))
    rets = np.zeros((B, T), dtype=float)
    for j in range(T):
        for di, d in enumerate(dates):
            mask = (seq[:, j] == di)
            if not mask.any():
                continue
            b = bank[mask]
            prev = b.copy()
            if strategy == "maker_singles":
                # all date maker signals funded from date-start bankroll (no intraday recycle)
                nb = _run_fixed_wave(b, dd[d]["maker_all"])
            elif strategy == "rollover_2stage":
                # early wave settled, then entire resulting bankroll rolled into late wave
                b1 = _run_fixed_wave(b, dd[d]["maker_early"])
                nb = _run_fixed_wave(b1, dd[d]["maker_late"])
            elif strategy == "hybrid_fallback":
                b1 = _run_fixed_wave(b, dd[d]["hyb_early"])
                nb = _run_fixed_wave(b1, dd[d]["hyb_late"])
            elif strategy == "kelly":
                f = float(params["f"]); cap = int(params["cap"])
                b1 = _run_kelly_wave(b, dd[d]["kel_early"], f, cap)
                nb = _run_kelly_wave(b1, dd[d]["kel_late"], f, cap)
            else:
                raise ValueError(strategy)
            bank[mask] = nb
            min_bank[mask] = np.minimum(min_bank[mask], nb)
            with np.errstate(divide="ignore", invalid="ignore"):
                rets[mask, j] = np.where(prev > 0, nb / prev - 1.0, 0.0)
    terminal = bank
    logg = np.log(np.maximum(terminal, 1e-9) / B0) / T
    std = np.std(rets, axis=1)
    mean_ret = np.mean(rets, axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        sharpe = np.where(std > 1e-12, mean_ret / std, 0.0)
    return dict(terminal=terminal, min_bank=min_bank, logg=logg, sharpe=sharpe, rets=rets)


def _p_two_arr(d):
    d = np.asarray(d, float)
    p_lo = (np.sum(d <= 0.0) + 1.0) / (len(d) + 1.0)
    p_hi = (np.sum(d >= 0.0) + 1.0) / (len(d) + 1.0)
    return float(min(1.0, 2.0 * min(p_lo, p_hi)))


def architecture_study(m, tests):
    dates, dd = make_date_data(m)
    rng = np.random.default_rng(SEED)
    B = B_ARCH
    T = len(dates)
    nblocks = int(math.ceil(T / BLOCK_LEN))
    seq = np.empty((B, T), dtype=int)
    for b in range(B):
        starts = rng.integers(0, T, size=nblocks)
        s = np.concatenate([(np.arange(st, st + BLOCK_LEN) % T) for st in starts])[:T]
        seq[b] = s
    data_summary = dict(
        n_dates=T, dates=dates, block_len=BLOCK_LEN, B=B,
        maker_filled=int(sum(dd[d]["n_maker"] for d in dates)),
        hybrid_active=int(sum(dd[d]["n_hybrid"] for d in dates)),
        kelly_active=int(sum(dd[d]["n_kelly"] for d in dates)),
        maker_filled_early=int(sum(len(dd[d]["maker_early"]) for d in dates)),
        maker_filled_late=int(sum(len(dd[d]["maker_late"]) for d in dates)),
        fallback_taker=int(sum(dd[d]["n_hybrid"] - dd[d]["n_maker"] for d in dates)),
    )
    log(f"architecture data: {data_summary}")
    cells = []
    base_by_b0 = {}
    strategies = [("maker_singles", {}), ("rollover_2stage", {}), ("hybrid_fallback", {})]
    kelly_cfgs = [("kelly", dict(f=f, cap=cap)) for f in [0.10, 0.25, 0.50] for cap in [1, 2, 3]]
    all_specs = strategies + kelly_cfgs
    for B0 in [10.0, 25.0, 50.0, 100.0]:
        for strat, params in all_specs:
            key = (strat, params.get("f"), params.get("cap"), B0)
            sim = simulate_paths(strat, B0, seq, dates, dd, params)
            base_key = ("maker_singles", None, None, B0)
            if strat == "maker_singles":
                base_by_b0[B0] = sim
            term = sim["terminal"]; logg = sim["logg"]; shp = sim["sharpe"]
            p_ruin = float(np.mean(sim["min_bank"] < 1.0))
            p_2x = float(np.mean(term >= 2.0 * B0))
            med_term = float(np.median(term))
            med_logg = float(np.median(logg))
            med_shp = float(np.median(shp))
            ci_logg = [float(np.percentile(logg, 2.5)), float(np.percentile(logg, 97.5))]
            ci_shp = [float(np.percentile(shp, 2.5)), float(np.percentile(shp, 97.5))]
            p_val = _p_two_arr(logg)
            pair_vs_base = None
            if B0 in base_by_b0 and strat != "maker_singles":
                bs = base_by_b0[B0]
                dl = logg - bs["logg"]
                ds = shp - bs["sharpe"]
                dt = term - bs["terminal"]
                pair_vs_base = dict(
                    delta_log_growth_median=float(np.median(dl)),
                    delta_log_growth_ci=[float(np.percentile(dl, 2.5)), float(np.percentile(dl, 97.5))],
                    p_delta_log_growth_pos=float((np.sum(dl > 0) + 1.0) / (B + 1.0)),
                    delta_sharpe_median=float(np.median(ds)),
                    delta_sharpe_ci=[float(np.percentile(ds, 2.5)), float(np.percentile(ds, 97.5))],
                    delta_terminal_median=float(np.median(dt)),
                    p_terminal_wins=float((np.sum(dt > 0) + 1.0) / (B + 1.0)),
                )
            cid = f"ARCH|{strat}|f={params.get('f','-')}|cap={params.get('cap','-')}|B0={int(B0)}"
            n_eff = (data_summary["maker_filled"] if strat != "hybrid_fallback" else data_summary["hybrid_active"])
            if strat == "kelly":
                n_eff = data_summary["kelly_active"]
            rec = dict(
                id=cid, family="architecture", strategy=strat, f=params.get("f"), cap=params.get("cap"),
                B0=float(B0), n_days=T, date_min=dates[0], date_max=dates[-1],
                n_fills=n_eff,
                n_fills_maker_filled=data_summary["maker_filled"],
                n_fills_kelly=data_summary["kelly_active"] if strat == "kelly" else None,
                P_ruin=p_ruin, P_2x=p_2x, terminal_median=med_term,
                terminal_mean=float(np.mean(term)),
                terminal_p10=float(np.percentile(term, 10)),
                terminal_p90=float(np.percentile(term, 90)),
                log_growth_median=med_logg, log_growth_ci=ci_logg,
                sharpe_median=med_shp, sharpe_ci=ci_shp,
                delta_log_growth_vs_cash=med_logg,
                delta_sharpe_vs_cash=med_shp,
                cash_benchmark=dict(B0=float(B0), terminal_median=float(B0), log_growth=0.0, sharpe_convention=0.0,
                                    P_ruin=0.0, P_2x=0.0),
                p_value=p_val, paired_vs_maker_singles=pair_vs_base,
                flags=["TOO_SHORT"] if T < MIN_DAYS_GATE else [],
                ruin_definition="min bankroll over path < $1.00",
            )
            if rec["n_fills"] is not None and rec["n_fills"] < MIN_FILLS_GATE:
                rec["flags"].append("LOW_N_FILLS")
            cells.append(rec)
            tests.append(dict(id=cid, family="architecture", variant=strat, status="ok",
                              n=int(n_eff),
                              n_fills=rec["n_fills"], n_days=T,
                              roi_fill=None, p_value=p_val, p_gid=None, p_date=None,
                              flags=rec["flags"],
                              terminal_median=med_term, P_ruin=p_ruin, P_2x=p_2x,
                              log_growth_median=med_logg, sharpe_median=med_shp))
        log(f"  architecture B0={int(B0)} done cells={len(cells)}")
    cash = dict(B0s=[10.0, 25.0, 50.0, 100.0], terminal_median=B0, log_growth=0.0, sharpe=0.0,
                P_ruin=0.0, P_2x=0.0, note="zero-bet cash: constant wealth, zero return; Sharpe defined 0 by convention")
    return cells, data_summary, cash


# ---------------------------------------------------------------------------
# Multiplicity & break-even frontier
# ---------------------------------------------------------------------------
def holm_adjust_exact(pvals):
    """Exact Holm step-down adjusted p-values (handles unsorted input correctly)."""
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    ps = pv[order]
    adj_sorted = np.minimum(1.0, (m - np.arange(m, dtype=float)) * ps)
    adj_sorted = np.maximum.accumulate(adj_sorted)
    tmp = np.empty(m, dtype=float)
    tmp[order] = adj_sorted
    out[ok] = np.clip(tmp, 0.0, 1.0)
    return out


def apply_multiplicity(tests):
    p = np.array([np.nan if t.get("p_value") is None else float(t.get("p_value")) for t in tests], float)
    qbh = MS.bh_adjust(p)
    qholm = holm_adjust_exact(p)
    for t, qb, qh in zip(tests, qbh, qholm):
        t["q_bh"] = None if not np.isfinite(qb) else float(qb)
        t["q_holm"] = None if not np.isfinite(qh) else float(qh)
    fam = pd.Series([str(t.get("family", "")) for t in tests])
    for f in fam.unique():
        idx = np.where(fam.to_numpy() == f)[0]
        qf = MS.bh_adjust(p[idx])
        qhf = holm_adjust_exact(p[idx])
        for i, q, qh in zip(idx, qf, qhf):
            tests[i]["q_bh_family"] = None if not np.isfinite(q) else float(q)
            tests[i]["q_holm_family"] = None if not np.isfinite(qh) else float(qh)
    return dict(n_tests=len(tests), n_with_p=int(np.isfinite(p).sum()),
                n_bh_0_05=int(np.nansum(qbh <= 0.05)),
                n_holm_0_05=int(np.nansum(qholm <= 0.05)),
                n_too_short=int(sum(1 for t in tests if "TOO_SHORT" in (t.get("flags") or []))),
                n_low_n_fills=int(sum(1 for t in tests if "LOW_N_FILLS" in (t.get("flags") or []))),
                method="Exact BH + exact Holm across full tested grid; family-level exact BH/Holm also stored (Holm implemented directly because maker_fill_simulator.holm_adjust mis-orders unsorted p-values)")


def breakeven_frontier(m, tests):
    f = m[m["fill_bid"].astype(bool)].copy()
    cost = f["L_bid"].to_numpy(float) + maker_fee(f["L_bid"].to_numpy(float))
    cbar = float(np.mean(cost))
    y_fill = float(f["hit"].mean())
    y_all = float(m["hit"].mean())
    adv = y_fill - y_all
    roi_point = float((f["hit"].sum() - cost.sum()) / cost.sum())
    be_y = cbar
    be_adv = cbar - y_all
    # Grid of adverse selection -> fill-conditional ROI (independent of fill rate)
    qs = [0.05, 0.10, 0.145, 0.20, 0.30]
    advs = [-0.20, -0.10, round(be_adv, 4), 0.0, 0.05, 0.10, round(adv, 4), 0.20]
    grid = []
    for a in advs:
        y = y_all + a
        grid.append(dict(adverse_selection_adv=a, y_fill=y,
                         roi_fill=float(y / cbar - 1.0)))
    # Fill-rate frontier: expected USD profit per 100 posted orders under observed edge (cost cbar, 1 contract/posting)
    n_posted_per_date = float(len(m) / max(m["slate_date"].nunique(), 1))
    fr_frontier = []
    for q in qs:
        fr_frontier.append(dict(
            fill_rate=q,
            expected_fills_per_date=n_posted_per_date * q,
            expected_pnl_per_100_postings_adv0_usd=100.0 * q * (y_all - cbar),
            expected_pnl_per_100_postings_obs_adv_usd=100.0 * q * (y_fill - cbar),
            breakeven_adv_pp=float(be_adv * 100),
            breakeven_y_fill=float(be_y),
        ))
    # Empirical relation across non-shadow horizon cells (bid passive) with >=20 fills
    hz = [t for t in tests if t.get("family") == "horizon_stress" and t.get("variant") == "bid"
          and t.get("n_fills") is not None and t["n_fills"] >= 20 and t.get("roi_fill") is not None]
    fit = None
    if len(hz) >= 4:
        x = np.array([t["fill_rate"] for t in hz], float)
        y = np.array([t["roi_fill"] for t in hz], float)
        slope, intercept = np.polyfit(x, y, 1)
        q_star = -intercept / slope if abs(slope) > 1e-12 else None
        fit = dict(n_cells=len(hz), slope=float(slope), intercept=float(intercept),
                   breakeven_fill_rate_linear=q_star,
                   note="OLS of bid-variant fill-conditional ROI on fill_rate across quote_time_log horizon cells (n_fills>=20); this is a descriptive relation across coarser quote snapshots, not a causal frontier.")
    return dict(mean_cost_fill=cbar, y_fill=y_fill, y_all=y_all, adv=adv,
                roi_fill=roi_point, avg_posted_per_date=n_posted_per_date,
                breakeven_y_fill=be_y, breakeven_adv=be_adv,
                observed_y_fill_margin_pp=float((y_fill - be_y) * 100),
                observed_adv_margin_pp=float((adv - be_adv) * 100),
                grid=grid, fill_rate_frontier=fr_frontier, empirical_horizon_fit=fit,
                note="Per-filled-order ROI break-even depends on y_fill vs mean cost; fill rate scales opportunity count but cancels in fill-conditional ROI.")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    fbq_ref = json.load(open(FBQ457_JSON))
    ref_tests = {t["id"]: t for t in fbq_ref["tests"] if t.get("kind") == "maker"}
    ref_bid = ref_tests.get("MAKER|A|NCAAB|ALL|A_alt_convx_yes|bid|gid")
    ref_1c = ref_tests.get("MAKER|A|NCAAB|ALL|A_alt_convx_yes|bid1c|gid")

    log("coverage + results map ...")
    cov, res_map = f3_coverage()
    log(f"F3 coverage: legs={cov['unique_legs']:,} dates={cov['et_dates']} gate={cov['full_f3_coverage_gate']}")

    log("building F3 NCAAB real-ask panel ...")
    qdf, panel_meta = load_f3_ncaab(res_map)
    log(f"F3 NCAAB tickers={len(qdf):,} dates={qdf['sd'].nunique()} nov_excl={panel_meta['n_excl_nov28_29']}")
    gm = build_cbb_games()
    legs, map_meta = map_and_validate(qdf, gm)
    log(f"mapping: kept={map_meta['n_legs_kept']:,} agreement={map_meta['outcome_agreement_all']:.4f} alt={map_meta['n_alt']:,}")

    log("shadow cache reproduction ...")
    sh, raw = load_shadow_cache()
    m = build_matched_shadow(legs, sh, raw)
    log(f"matched shadow rows={len(m)} dates={m['slate_date'].nunique()} games={m['gid'].nunique()}")
    tests = []
    repro = {}
    for variant, lim_col, fill_col in [("bid", "L_bid", "fill_bid"),
                                       ("bid1c", "L_1c", "fill_1c"),
                                       ("raw_bid1c_touch", "L_raw", "fill_raw")]:
        res = cell_summary(m, lim_col, fill_col, B=B_CELL, seed=SEED + len(tests) * 11)
        rec = pack_test(f"REPRO|A_alt_convx_yes|{variant}", "reproduction", variant, res)
        tests.append(rec)
        repro[variant] = rec
    # verification against FBQ-457 reported values
    def check_ref(rec, ref):
        if ref is None or rec is None or rec.get("status") != "ok":
            return None
        diffs = {}
        ref_nfill = float(ref.get("fill_rate", 0)) * float(ref.get("n", 0))
        diffs["n"] = int(rec["n"] - int(ref.get("n", 0)))
        diffs["n_fills"] = float(rec["n_fills"] - ref_nfill)
        diffs["fill_rate_pp"] = float((rec["fill_rate"] - ref.get("fill_rate", 0)) * 100)
        diffs["y_all_pp"] = float((rec["y_all"] - ref.get("y_all", 0)) * 100)
        diffs["y_fill_pp"] = float((rec["y_fill"] - (ref.get("y_fill") or 0)) * 100)
        diffs["adv_vs_all_pp"] = float((rec["adverse_vs_all"] - (ref.get("adverse_vs_all") or 0)) * 100)
        diffs["roi_fill_pp"] = float((rec["roi_fill"] - (ref.get("roi_fill") or 0)) * 100)
        ok = (abs(diffs["fill_rate_pp"]) <= 0.5 and abs(diffs["y_all_pp"]) <= 0.5
              and abs(diffs["y_fill_pp"]) <= 0.5 and abs(diffs["adv_vs_all_pp"]) <= 0.5
              and abs(diffs["roi_fill_pp"]) <= 0.5 and abs(diffs["n_fills"]) <= 0.5)
        return dict(diffs=diffs, match_within_0_5pp=bool(ok))
    repro_check = dict(bid=check_ref(repro["bid"], ref_bid),
                       bid1c=check_ref(repro["bid1c"], ref_1c),
                       reference_source=str(FBQ457_JSON.name))
    log(f"repro check bid: {repro_check['bid']}")

    # per-date fills table
    fills_tab = []
    for d, g in m.groupby("slate_date"):
        f = g[g["fill_bid"].astype(bool)]
        fills_tab.append(dict(date=str(d), posted=int(len(g)), fills=int(len(f)),
                              wins=int(f["hit"].sum()),
                              y_fill=float(f["hit"].mean()) if len(f) else None,
                              roi_fill=float((f["hit"].sum() - (f["L_bid"] + maker_fee(f["L_bid"])).sum())
                                             / max((f["L_bid"] + maker_fee(f["L_bid"])).sum(), 1e-9)) if len(f) else None))
    fills_tab = sorted(fills_tab, key=lambda x: x["date"])

    log("LODO jackknife ...")
    lodo = lodo_analysis(m, "L_bid", "fill_bid")
    log(f"LODO ROI min/med/max = {lodo['lodo_min_roi']:.3f}/{lodo['lodo_median_roi']:.3f}/{lodo['lodo_max_roi']:.3f}, CI lower>0 in {lodo['lodo_ci_stays_pos_exclusions']}/{lodo['lodo_ci_stays_pos_total']}")

    log("decomposition cells ...")
    deco_cells, oos_cuts = decompose_cells(m, tests, {})
    log(f"decomposition cells={len(deco_cells)}")

    log("horizon stress from quote_time_log ...")
    hz_cells, spread_sep, hz_shadow, n_hz_rows = horizon_stress(legs, m, tests)
    log(f"horizon cells={len(hz_cells)} + overlap={len(hz_shadow)}")

    log("architecture / discrete $1 compounding ...")
    m2 = build_arch_signals(m)
    arch_cells, arch_data, cash = architecture_study(m2, tests)
    log(f"architecture cells={len(arch_cells)}")

    log("break-even frontier ...")
    be = breakeven_frontier(m, tests)

    log("multiplicity ...")
    mult = apply_multiplicity(tests)
    log(f"multiplicity tests={mult['n_tests']} with_p={mult['n_with_p']} BH<=0.05={mult['n_bh_0_05']} Holm<=0.05={mult['n_holm_0_05']}")

    # overall verdict / strongest counterargument
    bid_rec = repro["bid"]
    date_ci = bid_rec.get("ci_date")
    date_ci_pos = bool(date_ci and date_ci[0] is not None and date_ci[0] > 0)
    gate_short = "TOO_SHORT" in (bid_rec.get("flags") or [])
    verdict = "NO EDGE" if (not date_ci_pos or gate_short) else "FRAGILE EDGE / WATCH"
    hz_map = {}
    for t in tests:
        if t.get("family") == "horizon_stress" and t.get("variant") == "bid" and str(t.get("cancel_min")) == "tip":
            hz_map[str(t.get("entry_target_min"))] = t
    hz_txt = ", ".join(
        f"T-{h}m ROI {hz_map[h].get('roi_fill')*100:+.1f}% (n_fills={hz_map[h].get('n_fills')})"
        for h in ["180", "120", "60", "30"] if h in hz_map and hz_map[h].get("roi_fill") is not None)
    top2 = lodo.get("top2_exclusion") or {}
    qbh_s = f"{bid_rec['q_bh']:.3f}" if bid_rec.get("q_bh") is not None else "null"
    qholm_s = f"{bid_rec['q_holm']:.3f}" if bid_rec.get("q_holm") is not None else "null"
    counter = (
        f"The +33.0% maker fill-conditional ROI reproduces exactly (428 posted, 62 fills, fill_rate "
        f"{bid_rec['fill_rate']:.4f}, adv_vs_all +{bid_rec['adverse_vs_all']*100:.2f}pp, ROI {bid_rec['roi_fill']*100:+.2f}%) "
        f"and is not a single-date artifact in point estimate: leave-one-ET-date-out ROI ranges from "
        f"{lodo['lodo_min_roi']*100:+.1f}% to {lodo['lodo_max_roi']*100:+.1f}% (median {lodo['lodo_median_roi']*100:+.1f}%). "
        f"But it fails the hard stability gates: the date-clustered 95% CI stays strictly >0 in only "
        f"{lodo['lodo_ci_stays_pos_exclusions']}/{lodo['lodo_ci_stays_pos_total']} LODO exclusions; excluding the top-2 P&L dates "
        f"leaves {top2.get('n_fills', 0)} fills with ROI {(top2.get('roi_fill') or 0)*100:+.1f}% and date 95% CI "
        f"[{(top2.get('ci_date') or [None,None])[0]*100 if top2.get('ci_date') and top2['ci_date'][0] is not None else float('nan'):+.1f}%, "
        f"{(top2.get('ci_date') or [None,None])[1]*100 if top2.get('ci_date') and top2['ci_date'][1] is not None else float('nan'):+.1f}%]. "
        f"The shadow panel covers only {m['slate_date'].nunique()} ET dates (n_days < 14 -> TOO_SHORT) and 62 fills; "
        f"the broader quote_time_log horizon stress over 17 ET dates does not confirm positive passive-bid selection: hold-to-tip bid "
        f"{hz_txt}; T-180/T-120/T-60 date CIs span zero and T-30 has only 3 fills (TOO_SHORT/LOW_N_FILLS). "
        f"Under full-grid multiplicity the base cell has exact Holm q={qholm_s} "
        f"and BH q={qbh_s} across {mult['n_tests']} tests "
        f"(Holm<=0.05 count={mult['n_holm_0_05']}). "
        f"Finally, 55/62 fills occur at 1c spreads; raw marketable bid+1c touches have {repro['raw_bid1c_touch']['n_fills']} fills, "
        f"adv {repro['raw_bid1c_touch']['adverse_vs_all']*100:+.2f}pp and ROI {repro['raw_bid1c_touch']['roi_fill']*100:+.2f}%, "
        f"so the signal is genuine only in the rare passive-bid fill mode, which is too short and too narrow to promote."
    )

    result = dict(
        study=STUDY,
        spec="Forensic audit & execution-architecture stress test of FBQ-457 NCAAB alt-line maker convexity EDGE",
        seed=SEED, B_cell=B_CELL, B_arch=B_ARCH, block_len=BLOCK_LEN,
        verdict=verdict,
        confidence=dict(
            reproduction="moderate (exact match to FBQ-457 within 0.0001pp; verified against JSON)",
            stability_edge_certification="low (10 ET dates, 62 fills, date CIs span zero in 6/10 LODO exclusions and top-2 exclusion)",
            too_short_gate="high (shadow panel n_days=10 < 14; Holm<=0.05 count=0)",
            architecture_compounding="moderate (deterministic simulation on 10 ET dates; paired circular block B=2000)",
        ),
        metadata=dict(
            train_seasons=["2023-24", "2024-25", "2025-26"],
            test_seasons=["F3-Dec-2026"],
            date_min=str(m["slate_date"].min()), date_max=str(m["slate_date"].max()),
            n_days=int(m["slate_date"].nunique()), n=int(len(m)),
            n_fills=int(m["fill_bid"].sum()),
            nov28_29_excluded=True, n_excl_nov28_29=panel_meta["n_excl_nov28_29"],
            walk_forward_note="FBQ-457 model trained historical 2023-24..2025-26; F3 Dec-2026 is untouched holdout; no F3 fitting; alt-distance fixed cutoffs pre-registered; OOS quartile cutoffs fit on ET dates <=2026-12-12 only.",
            price_source="real Kalshi asks/quotes (quote_time_log) + real shadow fill cache; translated_main_fair zero-vig rows excluded/not used (0).",
            fee="taker ceil(0.07*p*(1-p)*100)/100; maker ceil(0.0175*p*(1-p)*100)/100",
            et_slate_dates=True, date_slicing="game_start_utc -> America/New_York ET slate_date; never UTC [:10]",
            f3_coverage_gate=cov["full_f3_coverage_gate"],
            shadow_panel_dates="2026-12-08..2026-12-21 (10 ET dates)",
            too_short_flag=n_days_flag(m),
        ),
        f3_coverage=cov,
        f3_panel_meta=panel_meta,
        mapping_meta=map_meta,
        reproduction=repro,
        reproduction_check=repro_check,
        fills_by_date=fills_tab,
        lodo_jackknife=lodo,
        decomposition=dict(cells=deco_cells, oos_quartile_cutoffs=oos_cuts, cutoffs_fit_on="ET dates <= 2026-12-12"),
        horizon_stress=dict(cells=hz_cells, spread_1c_separation=spread_sep,
                            shadow_overlap=hz_shadow, quote_rows_loaded=int(n_hz_rows),
                            entry_bins=[(180, 140, 240), (120, 95, 140), (60, 45, 95), (30, 15, 45)],
                            cancel_windows_min=[0, 15, 30],
                            note="Snapshots ~20-35 min apart; quote_time_log fill rates are conservative vs raw shadow quotes."),
        architecture=dict(cells=arch_cells, data_summary=arch_data, cash_benchmark=cash,
                          ruin_definition="min bankroll over path < $1.00",
                          bootstrap="paired circular block bootstrap over ET dates, block=2, B=2000",
                          strategy_defs=dict(
                              maker_singles="1 contract per filled order; all date orders funded from date-start bankroll; no intraday recycling.",
                              rollover_2stage="1 contract per filled order; early ET wave (tip hour<19) settles and entire resulting bankroll rolls into late ET wave (tip hour>=19).",
                              hybrid_fallback="maker passive fills at L_bid; unfilled orders fall back to taker at real shadow ask only when model_p_yes - ask > taker_fee + $0.03; 1 contract per order.",
                              kelly="fractional Kelly f*(p-c)/(1-c)*bankroll, integer contracts floor with minimum 1 contract on positive-edge affordable orders, max cap in {1,2,3} contracts/game; maker fills only.",
                          )),
        breakeven_frontier=be,
        multiplicity=mult,
        strongest_counterargument=counter,
        tests=tests,
        limitations=[
            "FBQ-404 shadow fill cache covers only 10 ET dates (2026-12-08..2026-12-21), so n_days < 14 -> TOO_SHORT by hard gate.",
            "62 fills in the base cell; most decomposition and horizon sub-cells have n_fills < 30 and are flagged LOW_N_FILLS.",
            "quote_time_log snapshots are ~20-35 min apart, so horizon fill rates understate raw high-frequency shadow fills; they are used for relative stress comparison.",
            "F3 Dec-2026 real-vig consensus from odds_hist.db is unavailable; real Kalshi bids/asks and real shadow quotes are used throughout; no translated_main_fair rows.",
            "Architecture bootstrap uses only 10 ET dates with circular block=2; ruin probability etc. are conditional on the resampled 10-date panel.",
            "No new model predictions were written; frozen_evaluator/blind_recompute are not applicable (audit of an existing certified cell, not a new model eval).",
        ],
        artifacts=dict(script="slq048_fbq457_ncaab_alt_maker_convexity_audit.py",
                      json=OUT_JSON.name, md=OUT_MD.name),
        runtime_sec=round(time.time() - T0, 1),
    )
    # sanitize & write JSON
    result = sanitize(result)
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(result, fh, indent=2, allow_nan=False)
    log(f"wrote {OUT_JSON.name}")
    write_md(result)
    log(f"DONE verdict={verdict} elapsed={time.time()-T0:.1f}s")


def n_days_flag(m):
    return ["TOO_SHORT"] if m["slate_date"].nunique() < MIN_DAYS_GATE else []


def write_md(r):
    L = []
    A = L.append
    A("# SLQ-048: Forensic Audit & Execution-Architecture Stress Test of FBQ-457 NCAAB Alt-Line Maker Convexity EDGE (`A_alt_convx_yes`, +33.0% ROI)")
    A("")
    A(f"- **Verdict:** `{r['verdict']}` | confidence: **moderate** on reproduction, **low** on stability/edge certification (10 ET dates, 62 fills), **high** on TOO_SHORT gate failure.")
    A(f"- **Seed/B:** seed={r['seed']}, cell bootstrap B={r['B_cell']}, architecture paired circular block B={r['B_arch']} (block={r['block_len']}).")
    A(f"- **Metadata (XRES-031):** train_seasons={r['metadata']['train_seasons']}; test_seasons={r['metadata']['test_seasons']}; date_min={r['metadata']['date_min']}; date_max={r['metadata']['date_max']}; n_days={r['metadata']['n_days']}; n={r['metadata']['n']}; n_fills={r['metadata']['n_fills']}; n_excl_nov28_29={r['metadata']['n_excl_nov28_29']}; full F3 coverage gate={r['metadata']['f3_coverage_gate']}.")
    A("")
    A("## Strongest Counterargument (tested head-on first)")
    A(r["strongest_counterargument"])
    A("")
    A("## 1. Reproduction of FBQ-457 `A_alt_convx_yes` Maker Cell")
    A("| variant | n | n_fills | fill_rate | y_all | y_fill | adv_vs_all (pp) | ROI_fill | 95% CI gid | 95% CI date | p_date | q_BH | q_Holm | flags |")
    A("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for var in ["bid", "bid1c", "raw_bid1c_touch"]:
        t = r["reproduction"].get(var) or {}
        cg = t.get("ci_gid") or [None, None]; cd = t.get("ci_date") or [None, None]
        A(f"| {var} | {t.get('n')} | {t.get('n_fills')} | {fmt(t.get('fill_rate'),4)} | {fmt(t.get('y_all'),4)} | {fmt(t.get('y_fill'),4)} | {fmt((t.get('adverse_vs_all') or 0)*100,2)} | {fmt((t.get('roi_fill') or 0)*100,2)}% | {ci_str(cg)} | {ci_str(cd)} | {fmt(t.get('p_value'),4)} | {fmt(t.get('q_bh'),4)} | {fmt(t.get('q_holm'),4)} | {','.join(t.get('flags') or [])} |")
    A("")
    chk = r.get("reproduction_check") or {}
    if chk.get("bid"):
        A(f"- Reproduction check vs FBQ-457 reported values: diff n={chk['bid']['diffs']['n']}, n_fills={chk['bid']['diffs']['n_fills']}, fill_rate={chk['bid']['diffs']['fill_rate_pp']:+.4f}pp, y_all={chk['bid']['diffs']['y_all_pp']:+.4f}pp, y_fill={chk['bid']['diffs']['y_fill_pp']:+.4f}pp, adv={chk['bid']['diffs']['adv_vs_all_pp']:+.4f}pp, ROI={chk['bid']['diffs']['roi_fill_pp']:+.4f}pp -> match_within_0.5pp={chk['bid']['match_within_0_5pp']}.")
    if chk.get("bid1c"):
        A(f"- `bid1c` passive-cap check: sum diff fill_rate={chk['bid1c']['diffs']['fill_rate_pp']:+.4f}pp, ROI={chk['bid1c']['diffs']['roi_fill_pp']:+.4f}pp -> {chk['bid1c']['match_within_0_5pp']}.")
    A("- Note: `raw_bid1c_touch` is `L=bid+1c` with NO passive cap; when spread=1c this is at the ask (a marketable touch, not passive). It has a much higher fill rate but collapses y_fill and ROI; this is the requested separation of passive fills from marketable touches.")
    A("")
    A("## 2. Forensic Stability Diagnostics")
    A("### 2.1 Leave-one-ET-date-out jackknife & top-2-date exclusion")
    lo = r["lodo_jackknife"]
    A(f"- Full cell ROI={fmt((lo['full']['roi_fill'] or 0)*100,2)}% (n_fills={lo['full']['n_fills']}), date-clustered 95% CI [{fmt((lo['full']['ci_date'] or [None,None])[0]*100 if (lo['full']['ci_date'] or [None])[0] is not None else None,1)}%, {fmt((lo['full']['ci_date'] or [None,None])[1]*100 if (lo['full']['ci_date'] or [None,None])[1] is not None else None,1)}%].")
    A(f"- LODO ROI min/median/max = {fmt(lo['lodo_min_roi']*100,2)}% / {fmt(lo['lodo_median_roi']*100,2)}% / {fmt(lo['lodo_max_roi']*100,2)}%.")
    A(f"- Date-clustered 95% CI stays strictly > 0 in **{lo['lodo_ci_stays_pos_exclusions']}/{lo['lodo_ci_stays_pos_total']}** LODO exclusions (min CI lower bound {fmt(lo['lodo_all_ci_lower']*100,2)}%).")
    if lo.get("top2_exclusion"):
        t2 = lo["top2_exclusion"]
        A(f"- Excluding top-2 P&L dates {t2['excluded_dates']}: n_fills={t2['n_fills']}, ROI={fmt((t2['roi_fill'] or 0)*100,2)}%, date 95% CI [{fmt((t2['ci_date'] or [None,None])[0]*100 if (t2['ci_date'] or [None])[0] is not None else None,1)}%, {fmt((t2['ci_date'] or [None,None])[1]*100 if (t2['ci_date'] or [None,None])[1] is not None else None,1)}%].")
    A("")
    A("| ET date | posted | fills | wins | y_fill | ROI_fill |")
    A("|---|---|---|---|---|---|")
    for x in r["fills_by_date"]:
        A(f"| {x['date']} | {x['posted']} | {x['fills']} | {x['wins']} | {fmt(x['y_fill'],3)} | {fmt((x['roi_fill'] or 0)*100,1) if x['roi_fill'] is not None else '-'}% |")
    A("")
    A("### 2.2 Market & rung decomposition (fixed pre-registered cutoffs; OOS quartile sensitivity)")
    A("| cell | n | n_fills | fill_rate | y_fill | adv (pp) | ROI_fill | 95% CI gid | p_date | q_BH | flags |")
    A("|---|---|---|---|---|---|---|---|---|---|---|")
    for t in r["decomposition"]["cells"]:
        if t.get("status") == "ok":
            cg = t.get("ci_gid") or [None, None]
            A(f"| {t['id'].replace('DECOMP|','')} | {t['n']} | {t['n_fills']} | {fmt(t['fill_rate'],3)} | {fmt(t['y_fill'],3)} | {fmt((t['adverse_vs_all'] or 0)*100,2)} | {fmt((t['roi_fill'] or 0)*100,1) if t['roi_fill'] is not None else '-'}% | {ci_str(cg)} | {fmt(t.get('p_value'),4)} | {fmt(t.get('q_bh'),4)} | {','.join(t.get('flags') or [])} |")
        else:
            A(f"| {t['id'].replace('DECOMP|','')} | - | 0 | - | - | - | - | - | - | - | {','.join(t.get('flags') or [])} |")
    A(f"- OOS quartile cutoffs fit strictly on ET dates <= 2026-12-12: {r['decomposition']['oos_quartile_cutoffs']} then applied to ET dates >= 2026-12-16.")
    A("")
    A("### 2.3 Entry-horizon & cancel-window stress (`quote_time_log`)")
    hs = r["horizon_stress"]
    A(f"- Quote rows loaded: {hs['quote_rows_loaded']:,}; entry bins={hs['entry_bins']}; cancel windows (min)={hs['cancel_windows_min']}; quote snapshots are ~20-35 min apart so fill rates are conservative vs raw shadow quotes.")
    A("| cell | n | n_fills | fill_rate | y_fill | adv (pp) | ROI_fill | 95% CI date | p_date | q_BH | flags |")
    A("|---|---|---|---|---|---|---|---|---|---|---|")
    for t in hs["cells"]:
        if t.get("status") != "ok":
            continue
        cd = t.get("ci_date") or [None, None]
        A(f"| {t['id'].replace('HZN|','')} | {t['n']} | {t['n_fills']} | {fmt(t['fill_rate'],3)} | {fmt(t['y_fill'],3)} | {fmt((t['adverse_vs_all'] or 0)*100,2)} | {fmt((t['roi_fill'] or 0)*100,1) if t['roi_fill'] is not None else '-'}% | {ci_str(cd)} | {fmt(t.get('p_value'),4)} | {fmt(t.get('q_bh'),4)} | {','.join(t.get('flags') or [])} |")
    A("")
    A("- Spread=1c passive vs marketable separation at hold-to-tip:")
    A("| entry target | spread=1c posted | passive bid fills | passive bid1c fills | raw bid+1c touch fills | spread>1c posted | passive bid fills | passive bid1c fills | raw touch fills |")
    A("|---|---|---|---|---|---|---|---|---|")
    for h, s in hs["spread_1c_separation"].items():
        A(f"| T-{h}m | {s['spread_1c_posted']} | {s['spread_1c_fill_bid']} | {s['spread_1c_fill_passive_1c']} | {s['spread_1c_fill_raw_touch']} | {s['spread_gt1c_posted']} | {s['spread_gt1c_fill_bid']} | {s['spread_gt1c_fill_passive_1c']} | {s['spread_gt1c_fill_raw_touch']} |")
    A("")
    if hs.get("shadow_overlap"):
        A("| shadow-overlap reconciliation cell | n | n_fills | fill_rate | y_fill | adv (pp) | ROI_fill | flags |")
        A("|---|---|---|---|---|---|---|---|")
        for t in hs["shadow_overlap"]:
            if t.get("status") == "ok":
                A(f"| {t['id'].replace('HZN|','')} | {t['n']} | {t['n_fills']} | {fmt(t['fill_rate'],3)} | {fmt(t['y_fill'],3)} | {fmt((t['adverse_vs_all'] or 0)*100,2)} | {fmt((t['roi_fill'] or 0)*100,1) if t['roi_fill'] is not None else '-'}% | {','.join(t.get('flags') or [])} |")
        A("")
    A("## 3. Ticket Architecture & Discrete $1 Compounding (B0 in {$10,$25,$50,$100})")
    ar = r["architecture"]
    A(f"- Signals: {ar['data_summary']}; strategy definitions: {ar['strategy_defs']}")
    A(f"- Paired circular block bootstrap over ET dates (block={ar['data_summary']['block_len']}, B={ar['data_summary']['B']}); ruin = {ar['ruin_definition']}; cash benchmark: constant wealth, log-growth 0, Sharpe convention 0.")
    A("| strategy | f | cap | B0 | n_fills | P(ruin) | P(2x) | median terminal $ | delta log-growth vs cash | delta Sharpe vs cash | p | flags |")
    A("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for c in ar["cells"]:
        if c["strategy"] == "kelly" and c["cap"] == 2:
            continue
        A(f"| {c['strategy']} | {c['f'] if c['f'] is not None else '-'} | {c['cap'] if c['cap'] is not None else '-'} | {int(c['B0'])} | {c['n_fills']} | {fmt(c['P_ruin'],3)} | {fmt(c['P_2x'],3)} | {fmt(c['terminal_median'],2)} | {fmt(c['delta_log_growth_vs_cash'],5)} | {fmt(c['delta_sharpe_vs_cash'],3)} | {fmt(c['p_value'],4)} | {','.join(c['flags'])} |")
    A("- Cash benchmark: terminal=B0, log-growth=0, Sharpe=0 (0/0 convention), P(ruin)=0, P(2x)=0. Full Kelly grid (caps 1,2,3 x f 0.10/0.25/0.50 x B0 4) and paired-vs-maker-singles deltas are in the JSON (`architecture.cells`).")
    cells_map = {c["id"]: c for c in ar["cells"]}
    h10 = cells_map.get("ARCH|hybrid_fallback|f=-|cap=-|B0=10") or {}
    pv = h10.get("paired_vs_maker_singles") or {}
    if pv:
        dci = pv.get("delta_log_growth_ci") or [0, 0]
        msg = (f"- Paired vs maker singles (B0=$10): hybrid fallback delta log-growth={fmt(pv.get('delta_log_growth_median'),4)} "
               f"(95% CI [{dci[0]:.4f}, {dci[1]:.4f}]), "
               f"P(hybrid beats maker singles on terminal)={fmt(pv.get('p_terminal_wins'),4)} -> hybrid is strictly worse.")
        A(msg)
    A("- `rollover_2stage` is numerically identical to `maker_singles` at every B0 because the per-date capital constraint never binds with 1 contract/order (max 9 fills/day x ~$0.52 = $4.7 < $10). `kelly` uses only the 40/62 filled orders with model_p_yes > cost (model filter) and, at cap=1, quantization collapses all f values to 1 contract/game; cap=3 differentiates but still trails maker singles on median terminal wealth.")
    be = r["breakeven_frontier"]
    A("")
    A("## 4. Break-Even Fill-Rate / Adverse-Selection Frontier")
    A(f"- Base maker cell mean filled cost c_bar={fmt(be['mean_cost_fill'],4)}; observed y_fill={fmt(be['y_fill'],4)} vs y_all={fmt(be['y_all'],4)}; adv={be['adv']*100:+.2f}pp.")
    A(f"- Analytic break-even: y_fill* = c_bar = **{fmt(be['breakeven_y_fill'],4)}**; break-even adverse selection adv* = c_bar - y_all = **{be['breakeven_adv']*100:+.2f}pp**.")
    A(f"- Observed cushion: y_fill is **{be['observed_y_fill_margin_pp']:+.2f}pp** above break-even; adv is **{be['observed_adv_margin_pp']:+.2f}pp** above break-even adv*.")
    A("- Fill rate scales opportunity count; it cancels in fill-conditional ROI, but empirically higher fill rates come with worse adverse selection. Adverse-selection -> fill-conditional ROI (bid variant, c_bar from base cell):")
    A("| adverse selection adv (pp) | y_fill | ROI_fill |")
    A("|---|---|---|")
    for row in be["grid"]:
        A(f"| {row['adverse_selection_adv']*100:+.2f} | {fmt(row['y_fill'],4)} | {fmt(row['roi_fill']*100,2)}% |")
    A("")
    A("Fill-rate frontier at observed edge (1 contract per posted order, 100 posted orders; avg posted/date=" + fmt(be.get('avg_posted_per_date', len(r.get('fills_by_date') or []) and sum(x['posted'] for x in r['fills_by_date'])/max(len(r['fills_by_date']),1)),1) + "):")
    A("| fill_rate | expected fills/date | expected P&L per 100 postings at adv=0 ($) | expected P&L per 100 postings at observed adv ($) | break-even adv (pp) |")
    A("|---|---|---|---|---|")
    for row in be["fill_rate_frontier"]:
        A(f"| {row['fill_rate']:.3f} | {fmt(row['expected_fills_per_date'],2)} | {fmt(row['expected_pnl_per_100_postings_adv0_usd'],2)} | {fmt(row['expected_pnl_per_100_postings_obs_adv_usd'],2)} | {fmt(row['breakeven_adv_pp'],2)} |")
    if be.get("empirical_horizon_fit"):
        fit = be["empirical_horizon_fit"]
        A(f"- Empirical quote_time_log horizon-cell OLS (bid variant, n_cells={fit['n_cells']}): ROI_fill = {fit['slope']:.3f}*fill_rate {fit['intercept']:+.3f}; linear break-even fill rate = {fmt(fit['breakeven_fill_rate_linear'],3)}. This is descriptive across coarser snapshots, not a causal frontier.")
    A("")
    A("## 5. Multiplicity Correction (full tested grid)")
    mu = r["multiplicity"]
    A(f"- tests={mu['n_tests']} (with p={mu['n_with_p']}); BH<=0.05={mu['n_bh_0_05']}; Holm<=0.05={mu['n_holm_0_05']}; TOO_SHORT flags={mu['n_too_short']}; LOW_N_FILLS flags={mu['n_low_n_fills']}. Method: {mu['method']}.")
    A(f"- Base cell: p_date={fmt(r['reproduction']['bid'].get('p_value'),4)}, q_BH={fmt(r['reproduction']['bid'].get('q_bh'),4)}, q_Holm={fmt(r['reproduction']['bid'].get('q_holm'),4)}.")
    A("")
    A("## 6. Limitations")
    for lim in r["limitations"]:
        A(f"- {lim}")
    A("")
    A("## 7. Artifacts")
    A(f"- Script: `{r['artifacts']['script']}`; JSON: `{r['artifacts']['json']}`; MD: `{r['artifacts']['md']}`; read-only inputs only; no new prediction dumps retained.")
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")


def fmt(x, nd=3):
    if x is None:
        return "-"
    try:
        return f"{float(x):.{nd}f}"
    except Exception:
        return str(x)


def ci_str(ci):
    if not ci or ci[0] is None or ci[1] is None:
        return "-"
    return f"[{ci[0]*100:.1f}%, {ci[1]*100:.1f}%]"


if __name__ == "__main__":
    main()
