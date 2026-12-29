#!/usr/bin/env python3
"""GC-006 E5: Sharp-book velocity / stale-leg sniper prototype.

Builds de-vigged sharp-book (Pinnacle+Circa) consensus implied-probability
time series for NBA/NHL/NFL game totals/spreads/h2h from Dec-2026 5-minute
snapshots, maps each Kalshi 85-95c game leg to a distribution-implied sharp
fair probability for its threshold, measures rapid consensus jumps (>=3/5pp
over prior 30/60 min) and Kalshi lag (sharp fair - ask), then tests true
win-rate lift and exact-fee ROI on real Kalshi asks (Dec-2026).

Distribution mapping note: sharp book file holds main lines only; alt Kalshi
thresholds are mapped via a normal distribution with historical sport total/
margin SD (sports sigma computed on pre-Jul-2026 games). This is an explicit
model approximation, not an exact-line real-vig quote.

Research only. Read-only inputs. No bets/APIs/SQLite/live wiring.
"""
from __future__ import annotations

import json
import math
import os
import re
import sys
import time
import unicodedata
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy.stats import norm as norm_dist

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from gc006_common import (INPUTS, WORK, SEED, add_roi_cluster_inference, agent37_paths,
                          bench_holm_bh, date_cluster_inference, dump_json, MAX_DATE, EXCL_DATES)

T0 = time.time()
STUDY = "GC006-E5"
NAME = "gc006_e5_sharp_velocity_stale_sniper"
ET = ZoneInfo("America/New_York")
SPLIT_DATE = "2026-12-12"
MONTHS = {m: i for i, m in enumerate(
    ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"], 1)}
EV_RE = re.compile(r"^(\d{2})([A-Z]{3})(\d{2})([A-Z0-9]+)$")

PRO_TEAMS = {
    "NBA": ["ATL","BOS","BKN","CHA","CHI","CLE","DAL","DEN","DET","GSW","HOU","IND","LAC","LAL","MEM","MIA","MIL","MIN","NOP","NYK","OKC","ORL","PHI","PHX","POR","SAC","SAS","TOR","UTA","WAS"],
    "NHL": ["ANA","BOS","BUF","CAR","CBJ","CGY","CHI","COL","DAL","DET","EDM","FLA","LA","MIN","MTL","NJ","NSH","NYI","NYR","OTT","PHI","PIT","SJ","SEA","STL","TB","TOR","UTA","VAN","VGK","WSH","WPG"],
    "NFL": ["ARI","ATL","BAL","BUF","CAR","CHI","CIN","CLE","DAL","DEN","DET","GB","HOU","IND","JAC","KC","LV","LAC","LAR","MIA","MIN","NE","NO","NYG","NYJ","PHI","PIT","SF","SEA","TB","TEN","WAS"],
}
NBA_FULL = {"Atlanta Hawks":"ATL","Boston Celtics":"BOS","Brooklyn Nets":"BKN","Charlotte Hornets":"CHA","Chicago Bulls":"CHI","Cleveland Cavaliers":"CLE","Dallas Mavericks":"DAL","Denver Nuggets":"DEN","Detroit Pistons":"DET","Golden State Warriors":"GSW","Houston Rockets":"HOU","Indiana Pacers":"IND","Los Angeles Clippers":"LAC","Los Angeles Lakers":"LAL","Memphis Grizzlies":"MEM","Miami Heat":"MIA","Milwaukee Bucks":"MIL","Minnesota Timberwolves":"MIN","New Orleans Pelicans":"NOP","New York Knicks":"NYK","Oklahoma City Thunder":"OKC","Orlando Magic":"ORL","Philadelphia 76ers":"PHI","Phoenix Suns":"PHX","Portland Trail Blazers":"POR","Sacramento Kings":"SAC","San Antonio Spurs":"SAS","Toronto Raptors":"TOR","Utah Jazz":"UTA","Washington Wizards":"WAS"}
NFL_FULL = {"Arizona Cardinals":"ARI","Atlanta Falcons":"ATL","Baltimore Ravens":"BAL","Buffalo Bills":"BUF","Carolina Panthers":"CAR","Chicago Bears":"CHI","Cincinnati Bengals":"CIN","Cleveland Browns":"CLE","Dallas Cowboys":"DAL","Denver Broncos":"DEN","Detroit Lions":"DET","Green Bay Packers":"GB","Houston Texans":"HOU","Indianapolis Colts":"IND","Jacksonville Jaguars":"JAC","Kansas City Chiefs":"KC","Las Vegas Raiders":"LV","Los Angeles Chargers":"LAC","Los Angeles Rams":"LAR","Miami Dolphins":"MIA","Minnesota Vikings":"MIN","New England Patriots":"NE","New Orleans Saints":"NO","New York Giants":"NYG","New York Jets":"NYJ","Philadelphia Eagles":"PHI","Pittsburgh Steelers":"PIT","San Francisco 49ers":"SF","Seattle Seahawks":"SEA","Tampa Bay Buccaneers":"TB","Tennessee Titans":"TEN","Washington Commanders":"WAS"}
NHL_FULL = {"Anaheim Ducks":"ANA","Boston Bruins":"BOS","Buffalo Sabres":"BUF","Calgary Flames":"CGY","Carolina Hurricanes":"CAR","Chicago Blackhawks":"CHI","Colorado Avalanche":"COL","Columbus Blue Jackets":"CBJ","Dallas Stars":"DAL","Detroit Red Wings":"DET","Edmonton Oilers":"EDM","Florida Panthers":"FLA","Los Angeles Kings":"LA","Minnesota Wild":"MIN","Montreal Canadiens":"MTL","Montréal Canadiens":"MTL","Nashville Predators":"NSH","New Jersey Devils":"NJ","New York Islanders":"NYI","New York Rangers":"NYR","Ottawa Senators":"OTT","Philadelphia Flyers":"PHI","Pittsburgh Penguins":"PIT","San Jose Sharks":"SJ","Seattle Kraken":"SEA","St Louis Blues":"STL","St. Louis Blues":"STL","Tampa Bay Lightning":"TB","Toronto Maple Leafs":"TOR","Utah Hockey Club":"UTA","Utah Mammoth":"UTA","Vancouver Canucks":"VAN","Vegas Golden Knights":"VGK","Washington Capitals":"WSH","Winnipeg Jets":"WPG"}


def log(*a):
    print("[%5.1fs]" % (time.time() - T0), *a, flush=True)


def norm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


F2C = {"nba": {norm(k): v for k, v in NBA_FULL.items()},
       "nfl": {norm(k): v for k, v in NFL_FULL.items()},
       "nhl": {norm(k): v for k, v in NHL_FULL.items()}}


def find_input(name):
    ind, _ = agent37_paths(NAME)
    for c in (ind / name, ind / "inputs" / name, INPUTS / name, Path(name)):
        if c.exists():
            return c
    raise FileNotFoundError(name)


def parse_ev(ev):
    m = EV_RE.match(ev)
    if not m:
        return None, None
    yy, mon, dd, teams = m.groups()
    return f"20{yy}-{MONTHS[mon]:02d}-{int(dd):02d}", teams


def american_to_prob(x):
    x = pd.to_numeric(x, errors="coerce")
    out = np.where(x > 0, 100.0 / (x + 100.0), (-x) / ((-x) + 100.0))
    out = np.where((x == 0) | x.isna(), np.nan, out)
    return out


def consensus_series(book_path, sigma_tot, sigma_mar):
    b = pd.read_parquet(book_path)
    b["sport_l"] = b["sport"].astype(str).str.lower()
    b["snapshot_ts"] = pd.to_datetime(b["snapshot_ts"], utc=True, errors="coerce")
    b["imp"] = american_to_prob(b["price"])
    b = b[b["imp"].notna() & (b["imp"] > 0) & (b["imp"] < 1)].copy()
    b["home_abbr"] = [F2C.get(sp, {}).get(norm(ht)) for sp, ht in zip(b["sport_l"], b["home_team"])]
    b["away_abbr"] = [F2C.get(sp, {}).get(norm(at)) for sp, at in zip(b["sport_l"], b["away_team"])]
    out_parts = []
    # --- totals ---
    t = b[b["market"] == "totals"].copy()
    if len(t):
        t["oc"] = t["outcome"].astype(str).str.lower()
        t = t[t["oc"].isin(["over", "under"])]
        keys = ["sport_l", "event_id", "snapshot_ts", "bookmaker"]
        base = t.groupby(keys, as_index=False).agg(line=("point", "mean"))
        ov = t[t["oc"] == "over"].groupby(keys, as_index=False).agg(imp_over=("imp", "mean"))
        un = t[t["oc"] == "under"].groupby(keys, as_index=False).agg(imp_under=("imp", "mean"))
        piv = base.merge(ov, on=keys, how="inner").merge(un, on=keys, how="inner")
        piv = piv.dropna(subset=["imp_over", "imp_under", "line"])
        piv["p_over"] = piv["imp_over"] / (piv["imp_over"] + piv["imp_under"])
        sig = piv["sport_l"].map(sigma_tot)
        z = norm_dist.ppf(np.clip(piv["p_over"].values, 0.01, 0.99))
        piv["mu"] = piv["line"].values + sig.values * z
        cons = piv.groupby(["sport_l", "event_id", "snapshot_ts"], as_index=False).agg(mu=("mu", "median"), n_books=("mu", "size"))
        cons["market"] = "totals"
        out_parts.append(cons)
    # --- h2h ---
    h = b[b["market"] == "h2h"].copy()
    if len(h):
        h["out_abbr"] = [F2C.get(sp, {}).get(norm(o)) for sp, o in zip(h["sport_l"], h["outcome"])]
        h = h[h["out_abbr"].notna()].copy()
        h["is_home"] = (h["out_abbr"] == h["home_abbr"]).astype(int)
        piv = h.pivot_table(index=["sport_l", "event_id", "snapshot_ts", "bookmaker"],
                            columns="is_home", values="imp", aggfunc="mean").reset_index()
        if 0 in piv.columns and 1 in piv.columns:
            piv = piv.dropna(subset=[0, 1])
            piv["p_home"] = piv[1] / (piv[0] + piv[1])
            cons = piv.groupby(["sport_l", "event_id", "snapshot_ts"], as_index=False).agg(p_home=("p_home", "median"), n_books=("p_home", "size"))
            cons["market"] = "h2h"
            out_parts.append(cons)
    # --- spreads ---
    s = b[b["market"] == "spreads"].copy()
    if len(s):
        s["out_abbr"] = [F2C.get(sp, {}).get(norm(o)) for sp, o in zip(s["sport_l"], s["outcome"])]
        s = s[s["out_abbr"].notna()].copy()
        s["is_home"] = (s["out_abbr"] == s["home_abbr"]).astype(int)
        piv = s.pivot_table(index=["sport_l", "event_id", "snapshot_ts", "bookmaker"],
                            columns="is_home", values="imp", aggfunc="mean").reset_index()
        if 0 in piv.columns and 1 in piv.columns:
            piv = piv.dropna(subset=[0, 1])
            # point for home outcome row
            ph = s[s["is_home"] == 1].groupby(["sport_l", "event_id", "snapshot_ts", "bookmaker"])["point"].mean().rename("point_home").reset_index()
            piv = piv.merge(ph, on=["sport_l", "event_id", "snapshot_ts", "bookmaker"], how="inner")
            piv["p_home_cover"] = piv[1] / (piv[0] + piv[1])
            # threshold = -point_home; mu_home = threshold + sigma*Phi^-1(p)
            th = -piv["point_home"].values
            sig = piv["sport_l"].map(sigma_mar).values
            z = norm_dist.ppf(np.clip(piv["p_home_cover"].values, 0.01, 0.99))
            piv["mu"] = th + sig * z
            cons = piv.groupby(["sport_l", "event_id", "snapshot_ts"], as_index=False).agg(mu=("mu", "median"), n_books=("mu", "size"))
            cons["market"] = "spreads"
            out_parts.append(cons)
    if not out_parts:
        return pd.DataFrame()
    cs = pd.concat(out_parts, ignore_index=True)
    return cs


def main():
    legs = pd.read_parquet(find_input("kalshi_game_legs_dec.parquet"))
    events = pd.read_parquet(find_input("book_events_dec.parquet"))
    sig = json.load(open(find_input("sport_sigma.json")))
    sigma_tot = {sp.lower(): sig[sp]["total_sd"] for sp in sig}
    sigma_mar = {sp.lower(): sig[sp]["margin_sd"] for sp in sig}

    # event lookup by (sport_l, ET date, frozenset team abbrs)
    events["commence_ts"] = pd.to_datetime(events["commence_time"], utc=True, errors="coerce")
    events["et_date"] = events["commence_ts"].dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    events["home_abbr"] = [F2C.get(sp, {}).get(norm(ht)) for sp, ht in zip(events["sport"].astype(str).str.lower(), events["home_team"])]
    events["away_abbr"] = [F2C.get(sp, {}).get(norm(at)) for sp, at in zip(events["sport"].astype(str).str.lower(), events["away_team"])]
    ev_lut = {}
    for r in events.itertuples(index=False):
        if pd.notna(r.home_abbr) and pd.notna(r.away_abbr):
            ev_lut[(r.sport.lower(), r.et_date, frozenset([r.home_abbr, r.away_abbr]))] = r.event_id

    def match_event(sport, game):
        if not isinstance(game, str) or ":" not in game:
            return None, None
        sp, evk = game.split(":", 1)
        dt, teams = parse_ev(evk)
        if not dt or sp not in PRO_TEAMS:
            return None, None
        codes = set(PRO_TEAMS[sp])
        for k in range(2, len(teams) - 1):
            a, b = teams[:k], teams[k:]
            if a in codes and b in codes:
                e = ev_lut.get((sp.lower(), dt, frozenset([a, b])))
                if e:
                    return e, dt
        return None, None

    legs["event_id"], legs["et_date"] = zip(*[match_event(r.sport, r.game) for r in legs.itertuples(index=False)])
    matched = legs[legs["event_id"].notna()].copy()
    log("legs", len(legs), "matched to event", len(matched),
        matched.groupby(["sport", "stat_family"]).size().to_dict())

    # parse Kalshi side threshold
    def parse_ticker(r):
        t = str(r.kalshi_ticker)
        suf = t.split("-")[-1]
        sf = r.stat_family
        if sf == "Total":
            m = re.match(r"^(\d+)$", suf)
            if not m:
                return None
            return dict(kind="Total", line=float(m.group(1)) - 0.5, team=None)
        if sf == "Spread":
            m = re.match(r"^([A-Z]+)(\d+)$", suf)
            if not m:
                return None
            return dict(kind="Spread", line=float(m.group(2)) - 0.5, team=m.group(1))
        if sf == "ML":
            return dict(kind="ML", line=None, team=suf)
        return None

    parsed = [parse_ticker(r) for r in matched.itertuples(index=False)]
    ok = [p is not None for p in parsed]
    matched = matched.iloc[np.where(ok)[0]].copy()
    pmat = pd.DataFrame([p for p in parsed if p is not None], index=matched.index)
    matched = pd.concat([matched, pmat[["line", "team"]].rename(columns={"line": "k_line", "team": "k_team"})], axis=1)
    matched["side"] = matched["side"].astype(str).str.lower()
    matched["ask"] = pd.to_numeric(matched["ask"], errors="coerce")
    matched["bid"] = pd.to_numeric(matched["bid"], errors="coerce")
    matched["quote_minutes"] = pd.to_numeric(matched["quote_minutes_before_start"], errors="coerce")
    matched = matched[(matched["ask"] > 0) & (matched["ask"] < 1) & matched["quote_minutes"].notna()].copy()
    # event start time
    ev_time = events.set_index("event_id")["commence_ts"].to_dict()
    matched["commence_ts"] = matched["event_id"].map(ev_time)
    matched["quote_ts"] = matched["commence_ts"] - pd.to_timedelta(matched["quote_minutes"], unit="m")
    matched["et_date"] = matched["commence_ts"].dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    matched = matched[(matched["et_date"] <= MAX_DATE) & (~matched["et_date"].isin(EXCL_DATES))].copy()
    log("parseable matched legs", len(matched), matched.groupby(["sport", "stat_family"]).size().to_dict())

    sharp = consensus_series(find_input("book_sharp_snap.parquet"), sigma_tot, sigma_mar)
    log("sharp consensus rows", len(sharp), "events", sharp["event_id"].nunique() if len(sharp) else 0)

    def attach(cons, label):
        m = matched.copy()
        m["market"] = m["stat_family"].map({"Total": "totals", "Spread": "spreads", "ML": "h2h"})
        cons = cons.copy()
        cons["snapshot_ts"] = pd.to_datetime(cons["snapshot_ts"], utc=True).astype("datetime64[ns, UTC]")
        m["quote_ts"] = pd.to_datetime(m["quote_ts"], utc=True).astype("datetime64[ns, UTC]")
        # per leg compute p_side at a given mu/p_home
        rows = []
        for market, g in m.groupby("market"):
            c = cons[cons["market"] == market]
            if not len(c):
                continue
            # merge asof for each leg's quote_ts minus offsets
            g = g.sort_values("quote_ts")
            for offset_min in [0, 30, 60]:
                g[f"tgt_{offset_min}"] = (g["quote_ts"] - pd.to_timedelta(offset_min, unit="m")).astype("datetime64[ns, UTC]")
            cc = c[["sport_l", "event_id", "snapshot_ts", "mu", "p_home", "n_books"]].copy()
            cc["sport"] = cc["sport_l"].str.upper()
            for offset_min in [0, 30, 60]:
                left = g[["sport", "event_id", f"tgt_{offset_min}"]].copy()
                left["_row"] = np.arange(len(left))
                left = left.sort_values(f"tgt_{offset_min}")
                j = pd.merge_asof(left, cc.sort_values("snapshot_ts"),
                                  left_on=f"tgt_{offset_min}", right_on="snapshot_ts",
                                  by=["sport", "event_id"], direction="backward",
                                  tolerance=pd.Timedelta("90m"))
                j = j.sort_values("_row")
                g[f"snap_{offset_min}"] = j["snapshot_ts"].values
                g[f"mu_{offset_min}"] = j["mu"].values
                g[f"p_home_{offset_min}"] = j["p_home"].values
                g[f"nbooks_{offset_min}"] = j["n_books"].values
            rows.append(g)
        if not rows:
            return pd.DataFrame()
        r = pd.concat(rows, ignore_index=True)
        # compute p_side at each offset
        home_lut = events.set_index("event_id")["home_abbr"].to_dict()
        for off in [0, 30, 60]:
            def p_side(row, o=off):
                mu = row[f"mu_{o}"]
                ph = row[f"p_home_{o}"]
                if row["stat_family"] == "Total":
                    if pd.isna(mu):
                        return np.nan
                    sig_t = sigma_tot.get(str(row["sport"]).lower())
                    py = 1.0 - norm_dist.cdf((row["k_line"] - mu) / sig_t)
                elif row["stat_family"] == "Spread":
                    if pd.isna(mu):
                        return np.nan
                    sig_m = sigma_mar.get(str(row["sport"]).lower())
                    mu_team = mu if row["k_team"] == home_lut.get(row["event_id"]) else -mu
                    py = 1.0 - norm_dist.cdf((row["k_line"] - mu_team) / sig_m)
                else:  # ML
                    if pd.isna(ph):
                        return np.nan
                    py = ph if row["k_team"] == home_lut.get(row["event_id"]) else 1.0 - ph
                if pd.isna(py):
                    return np.nan
                return py if row["side"] == "yes" else 1.0 - py
            r[f"p_side_{off}"] = r.apply(p_side, axis=1)
        r["sharp_fair_now"] = r["p_side_0"]
        r["jump30_pp"] = (r["p_side_0"] - r["p_side_30"]) * 100.0
        r["jump60_pp"] = (r["p_side_0"] - r["p_side_60"]) * 100.0
        r["lag_c"] = r["p_side_0"] - r["ask"]
        r["consensus_label"] = label
        r = r[r["sharp_fair_now"].notna() & r["snap_0"].notna()].copy()
        return r

    prim = attach(sharp, "sharp_pinnacle_circa")
    log("legs with sharp consensus at quote", len(prim))

    # all-book consensus sensitivity (optional)
    allb = pd.DataFrame()
    if os.environ.get("GC006_SKIP_ALLBOOK", "0") != "1":
        p_all = find_input("book_all_snap.parquet")
        if p_all.exists():
            try:
                cons_all = consensus_series(p_all, sigma_tot, sigma_mar)
                allb = attach(cons_all, "all_books")
                log("legs with all-book consensus at quote", len(allb))
            except Exception as e:
                log("all-book consensus skipped:", type(e).__name__, str(e)[:120])

    def eval_frame(df, label):
        if not len(df):
            return []
        d = df.copy()
        d["y"] = pd.to_numeric(d["outcome_hit"], errors="coerce")
        d = d[d["y"].notna()].copy()
        d["price"] = d["ask"].astype(float)
        d["date"] = d["et_date"].astype(str)
        d["gid"] = d["event_id"].astype(str)
        d["split_label"] = np.where(d["date"] <= SPLIT_DATE, "train", "test")
        specs = [
            ("ALL", lambda x: np.ones(len(x), bool)),
            ("JUMP30_ge1", lambda x: x["jump30_pp"] >= 1),
            ("JUMP30_ge2", lambda x: x["jump30_pp"] >= 2),
            ("JUMP30_ge3", lambda x: x["jump30_pp"] >= 3),
            ("JUMP30_ge5", lambda x: x["jump30_pp"] >= 5),
            ("JUMP60_ge2", lambda x: x["jump60_pp"] >= 2),
            ("JUMP60_ge3", lambda x: x["jump60_pp"] >= 3),
            ("JUMP60_ge5", lambda x: x["jump60_pp"] >= 5),
            ("JUMP30_ge2_LAG_ge0", lambda x: (x["jump30_pp"] >= 2) & (x["lag_c"] >= 0.0)),
            ("JUMP30_ge3_LAG_ge2c", lambda x: (x["jump30_pp"] >= 3) & (x["lag_c"] >= 0.02)),
            ("JUMP30_le_m3", lambda x: x["jump30_pp"] <= -3),
            ("LAG_ge0", lambda x: x["lag_c"] >= 0.0),
            ("LAG_ge1c", lambda x: x["lag_c"] >= 0.01),
            ("LAG_ge2c", lambda x: x["lag_c"] >= 0.02),
            ("NONJUMP_abs30_lt1", lambda x: x["jump30_pp"].abs() < 1.0),
        ]
        rows = []
        for vname, fn in specs:
            g = d[fn(d)]
            if len(g) == 0:
                continue
            m = add_roi_cluster_inference(g)
            tr = add_roi_cluster_inference(g[g["split_label"] == "train"]) if (g["split_label"] == "train").any() else {}
            te = add_roi_cluster_inference(g[g["split_label"] == "test"]) if (g["split_label"] == "test").any() else {}
            # win-rate lift vs all matched legs on same consensus
            base = d["y"].mean() if len(d) else np.nan
            m.update(consensus=label, variant=vname, hit=float(g["y"].mean()),
                     hit_lift_vs_all=float(g["y"].mean() - base) if np.isfinite(base) else None,
                     mean_ask=float(g["ask"].mean()), mean_lag_c=float(g["lag_c"].mean()),
                     mean_jump30_pp=float(g["jump30_pp"].mean()),
                     train_roi=tr.get("roi_post_fee"), train_n=tr.get("n", 0),
                     test_roi=te.get("roi_post_fee"), test_n=te.get("n", 0))
            rows.append(m)
        return rows

    formal = eval_frame(prim, "sharp_pinnacle_circa")
    if len(allb):
        formal += eval_frame(allb, "all_books")
    fdf = pd.DataFrame(formal)
    if len(fdf):
        q, h = bench_holm_bh(fdf["p_one_sided"].tolist())
        fdf["bh_q"] = q
        fdf["holm_p"] = h
        fdf["certified"] = ((fdf["bh_q"].notna()) & (fdf["bh_q"] <= 0.05)
                            & (fdf["cluster_t"] >= 3.0) & (fdf["roi_post_fee"] > 0)
                            & (fdf["n"] >= 50) & (fdf["dates"] >= 10)
                            & (fdf["train_roi"].fillna(-9) > 0) & (fdf["test_roi"].fillna(-9) > 0))
    certified = int(fdf["certified"].sum()) if len(fdf) else 0

    # jump/lag distribution summary
    def dist_summary(g):
        if not len(g):
            return {}
        return dict(n=int(len(g)), dates=int(g["et_date"].nunique()), games=int(g["event_id"].nunique()),
                    mean_ask=float(g["ask"].mean()), hit=float(g["outcome_hit"].mean()),
                    mean_sharp_fair_now=float(g["sharp_fair_now"].mean()),
                    mean_lag_c=float(g["lag_c"].mean()),
                    share_jump30_ge3=float((g["jump30_pp"] >= 3).mean()),
                    share_jump30_ge5=float((g["jump30_pp"] >= 5).mean()),
                    share_lag_ge2c=float((g["lag_c"] >= 0.02).mean()),
                    share_jump30_ge3_and_lag_ge2c=float(((g["jump30_pp"] >= 3) & (g["lag_c"] >= 0.02)).mean()))
    # Sharp main-line velocity diagnostic: 30-min change in sharp-implied
    # probability at main line (h2h direct; totals/spreads via Δμ/σ z-shift).
    vel_parts = []
    for (sp, market), g in sharp.groupby(["sport_l", "market"]):
        g = g.sort_values(["event_id", "snapshot_ts"]).copy()
        g["p_home_t"] = g["p_home"] if market == "h2h" else np.nan
        g["mu_t"] = g["mu"] if market in ("totals", "spreads") else np.nan
        g["snapshot_ts"] = pd.to_datetime(g["snapshot_ts"], utc=True).astype("datetime64[ns, UTC]")
        g["tgt30"] = (g["snapshot_ts"] - pd.Timedelta(minutes=30)).astype("datetime64[ns, UTC]")
        left = g[["sport_l", "market", "event_id", "snapshot_ts", "tgt30", "p_home_t", "mu_t"]].copy()
        right = g[["event_id", "snapshot_ts", "p_home_t", "mu_t"]].rename(
            columns={"snapshot_ts": "snap_prev", "p_home_t": "p_home_prev", "mu_t": "mu_prev"})
        left = left.sort_values("tgt30"); right = right.sort_values("snap_prev")
        j = pd.merge_asof(left, right, left_on="tgt30", right_on="snap_prev", by="event_id",
                          direction="backward", tolerance=pd.Timedelta("20m"))
        j = j.dropna(subset=["snap_prev"])
        if market == "h2h":
            j["dp_pp"] = (j["p_home_t"] - j["p_home_prev"]) * 100.0
        else:
            sig = sigma_tot.get(sp) if market == "totals" else sigma_mar.get(sp)
            zchg = (j["mu_t"] - j["mu_prev"]) / sig
            j["dp_pp"] = (norm_dist.cdf(zchg) - 0.5) * 100.0
        vel_parts.append(j[["sport_l", "market", "dp_pp"]])
    if vel_parts:
        vv = pd.concat(vel_parts, ignore_index=True).dropna(subset=["dp_pp"])
        ml_vel = dict(n_pairs=int(len(vv)), abs_p50=float(vv["dp_pp"].abs().median()),
                      abs_p90=float(np.percentile(vv["dp_pp"].abs(), 90)),
                      abs_p99=float(np.percentile(vv["dp_pp"].abs(), 99)),
                      share_abs_ge3pp=float((vv["dp_pp"].abs() >= 3).mean()),
                      share_abs_ge5pp=float((vv["dp_pp"].abs() >= 5).mean()),
                      by_market={m: dict(n=int(len(g)),
                                         share_abs_ge3pp=float((g["dp_pp"].abs() >= 3).mean()),
                                         share_abs_ge5pp=float((g["dp_pp"].abs() >= 5).mean()))
                                 for m, g in vv.groupby("market")})
    else:
        ml_vel = {}
    summary = {"sharp_pinnacle_circa": dist_summary(prim)}
    if len(allb):
        summary["all_books"] = dist_summary(allb)

    out = dict(
        study=STUDY, title="Sharp-book velocity / stale-leg sniper prototype (Kalshi 85-95c game legs)",
        generated_utc=pd.Timestamp.now("UTC").isoformat(),
        verdict=("NO EDGE" if certified == 0 else "CANDIDATE"),
        EDGE=bool(certified > 0), DEPLOYABLE_FIX=False,
        red_team=dict(
            exact_kalshi_fee="flat-$1 stake exact fee ceil(0.07*C*P*(1-P)*100)/100 per order",
            synthetic_ask_ban="real Kalshi asks from legs export; no translated_main_fair or synthetic asks",
            sharp_fair_approximation="sharp book snapshots are main-lines only; alt Kalshi thresholds mapped via normal distribution with historical sport SD (2023-25 games) - NOT exact-line real-vig, results diagnostic",
            leakage="quote timestamp from pregame quote_minutes_before_start; sharp snapshots strictly <= quote_ts and <= quote_ts-offset; Dec-2026 only, no train fitting (rule buckets fixed); chronological split Dec1-12 vs Dec13-26",
            multiplicity=f"{len(fdf)} formal consensus x variant cells BH/Holm adjusted; certified={certified}",
        ),
        data_audit=dict(
            kalshi_legs_file=len(legs), matched_event_legs=int(len(matched)),
            sharp_consensus_rows=int(len(sharp)), sharp_consensus_events=int(sharp["event_id"].nunique()) if len(sharp) else 0,
            legs_with_sharp_consensus=int(len(prim)),
            all_book_legs_with_consensus=int(len(allb)) if len(allb) else 0,
            sigma=sig,
            split_date=SPLIT_DATE,
            window="2026-12-01..2026-12-26 ET dates (<=max date), Nov 28-29 excluded",
        ),
        summary=summary,
        sharp_mainline_velocity=ml_vel,
        formal_variants=fdf.to_dict(orient="records") if len(fdf) else [],
        certified_winners=certified,
        strongest_counterargument=(
            "The sharp fair for alt thresholds is distribution-mapped from main lines, so the lag/jump signal mixes "
            "real sharp movement with sigma misspecification; the sample is one month of 85-95c legs (n=3.8k before "
            "matching) and any jump+lag cell is small, so a positive cell can easily be noise or multiplicity."
        ),
    )
    dump_json(out, Path(os.environ.get("AGENT37_OUTPUT_DIR", WORK)) / f"{NAME}.json")
    # save compact variant preds for frozen_evaluator logging (top variants only)
    if len(fdf):
        top = fdf.sort_values("roi_post_fee", ascending=False).head(12)
        pred_rows = []
        for r in top.itertuples(index=False):
            base = prim if r.consensus == "sharp_pinnacle_circa" else allb
            if not len(base):
                continue
            specs_map = {
                "ALL": np.ones(len(base), bool),
                "JUMP30_ge1": base["jump30_pp"] >= 1,
                "JUMP30_ge2": base["jump30_pp"] >= 2,
                "JUMP30_ge3": base["jump30_pp"] >= 3,
                "JUMP30_ge5": base["jump30_pp"] >= 5,
                "JUMP60_ge2": base["jump60_pp"] >= 2,
                "JUMP60_ge3": base["jump60_pp"] >= 3,
                "JUMP60_ge5": base["jump60_pp"] >= 5,
                "JUMP30_ge2_LAG_ge0": (base["jump30_pp"] >= 2) & (base["lag_c"] >= 0.0),
                "JUMP30_ge3_LAG_ge2c": (base["jump30_pp"] >= 3) & (base["lag_c"] >= 0.02),
                "JUMP30_le_m3": base["jump30_pp"] <= -3,
                "LAG_ge0": base["lag_c"] >= 0.0,
                "LAG_ge1c": base["lag_c"] >= 0.01,
                "LAG_ge2c": base["lag_c"] >= 0.02,
                "NONJUMP_abs30_lt1": base["jump30_pp"].abs() < 1.0,
            }
            g = base[specs_map.get(r.variant, np.ones(len(base), bool))].copy()
            g = g[pd.to_numeric(g["outcome_hit"], errors="coerce").notna()]
            if len(g):
                pred_rows.append(pd.DataFrame({
                    "variant_id": f"{r.consensus}|{r.variant}",
                    "date": g["et_date"].astype(str).values,
                    "outcome": pd.to_numeric(g["outcome_hit"], errors="coerce").astype(float).values,
                    "price": g["ask"].astype(float).values,
                    "gid": g["event_id"].astype(str).values,
                }))
        if pred_rows:
            pd.concat(pred_rows, ignore_index=True).to_parquet(
                Path(os.environ.get("AGENT37_OUTPUT_DIR", WORK)) / f"{NAME}_variant_preds.parquet", index=False)
    log("verdict", out["verdict"], "certified", certified, "n_formal", len(fdf))
    if len(fdf):
        for r in fdf.sort_values("roi_post_fee", ascending=False).head(8).itertuples(index=False):
            log(f"{r.consensus}|{r.variant} n={r.n} hit={r.hit:.4f} ask={r.mean_ask:.3f} roi={r.roi_post_fee:.4f} t={r.cluster_t:.2f} q={r.bh_q:.3f}")


if __name__ == "__main__":
    main()
