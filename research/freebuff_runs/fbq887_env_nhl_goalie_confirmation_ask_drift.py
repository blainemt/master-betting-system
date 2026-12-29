#!/usr/bin/env python3
"""FBQ-887: NHL Kalshi totals ask drift around starting-goalie confirmation.

Research only.  All outputs stay under research/freebuff_runs/.
Read-only SQLite access (odds_hist.db) is done with ?mode=ro.
"""
from __future__ import annotations

import gzip
import glob
import json
import math
import os
import sqlite3
import time

import numpy as np
import pandas as pd
import pyarrow.dataset as ds
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
B = os.path.join(ROOT, "research/runpod_gpu/batch19_build/data")
FR = os.path.join(ROOT, "research/freebuff_runs")
W = os.path.join(FR, "fbq887_work")
QTL = os.path.join(ROOT, "research/model_continuous/quote_time_log/log")
PBP = os.path.join(FR, "fbq_ac1228_4_work/inputs/pbp")
os.makedirs(W, exist_ok=True)

SEED = 887
B_BOOT = 600
RNG = np.random.default_rng(SEED)
TRAIN_END = "2026-12-10"
TEST_START = "2026-12-11"
K2B = {"NJ": "NJD", "LA": "LAK", "TB": "TBL", "SJ": "SJS"}


def jprint(*a):
    print(*a, flush=True)


def taker_fee(p):
    r = round(0.07 * float(p) * (1.0 - float(p)) * 100.0, 6)
    return math.ceil(r - 1e-9) / 100.0


def cluster_se(v, cl):
    v = np.asarray(v, float)
    cl = np.asarray(cl)
    ok = np.isfinite(v)
    v, cl = v[ok], cl[ok]
    n = len(v)
    if n < 2:
        return np.nan
    ybar = v.mean()
    df = pd.DataFrame({"v": v, "c": cl})
    ss = df.groupby("c")["v"].apply(lambda x: float(np.sum(x - ybar)) ** 2)
    G = len(ss)
    if G < 2:
        return np.nan
    var = (G / (G - 1.0)) * float(ss.sum()) / (n * n)
    return math.sqrt(max(var, 0.0))


def cluster_boot(y, cl, stat, B=B_BOOT, seed=SEED):
    y = np.asarray(y, float)
    cl = np.asarray(cl)
    ok = np.isfinite(y)
    y, cl = y[ok], cl[ok]
    if len(y) < 2:
        return (np.nan, np.nan)
    uq, inv = np.unique(cl, return_inverse=True)
    idx = [np.where(inv == j)[0] for j in range(len(uq))]
    rng = np.random.default_rng(seed)
    vals = []
    for _ in range(B):
        pick = rng.integers(0, len(uq), len(uq))
        ii = np.concatenate([idx[j] for j in pick])
        vals.append(stat(y[ii]))
    return tuple(np.percentile(vals, [2.5, 97.5]))


def bh_adjust(p):
    p = np.asarray(p, float)
    q = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return q
    pv = p[ok]
    n = len(pv)
    o = np.argsort(pv)
    r = pv[o] * n / np.arange(1, n + 1)
    r = np.minimum.accumulate(r[::-1])[::-1]
    r = np.minimum(r, 1.0)
    out = np.empty(n)
    out[o] = r
    q[ok] = out
    return q


def holm_adjust(p):
    p = np.asarray(p, float)
    q = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return q
    pv = p[ok]
    n = len(pv)
    o = np.argsort(pv)
    adj = np.empty(n)
    run = 0.0
    for i, j in enumerate(o):
        run = max(run, (n - i) * pv[j])
        adj[i] = min(run, 1.0)
    out = np.empty(n)
    out[o] = adj
    q[ok] = out
    return q


def p_from_t(t):
    if not np.isfinite(t):
        return np.nan
    return 2.0 * (1.0 - 0.5 * (1.0 + math.erf(abs(t) / math.sqrt(2.0))))


def pbp_full_name_map():
    files = sorted(glob.glob(os.path.join(PBP, "*.json.gz")))
    nm = {}
    for f in files:
        try:
            d = json.load(gzip.open(f, "rt"))
        except Exception:
            continue
        for tm in (d.get("homeTeam", {}), d.get("awayTeam", {})):
            ab = tm.get("abbrev")
            pl = (tm.get("placeName") or {}).get("default", "")
            cn = (tm.get("commonName") or {}).get("default", "")
            if ab and ab not in nm:
                nm[ab] = f"{pl} {cn}".strip()
    full = {v: k for k, v in nm.items()}
    full.update({"St Louis Blues": "STL", "Utah Mammoth": "UTA", "Utah Hockey Club": "UTA"})
    return full


def parse_goalie_starts():
    gg = pd.read_json(os.path.join(ROOT, "research/claude_architect/reports/CLA-060_scripts/goalie_games.jsonl"), lines=True)
    st = gg[gg["gs"] == 1][["s", "gid", "d", "id", "n", "t", "o", "ga", "sa", "toi"]].copy()
    st["gid"] = st["gid"].astype(str)
    st["date"] = st["d"].astype(str)
    st = st.rename(columns={"s": "season", "id": "pid", "n": "goalie", "t": "team", "o": "opp"})
    st["pid"] = pd.to_numeric(st["pid"], errors="coerce").astype("Int64")
    box = pd.read_pickle(os.path.join(W, "box_dec.pkl")).copy()
    box["gid"] = box["gid"].astype(str)
    box["et_date"] = pd.to_datetime(box["start"], utc=True).dt.tz_convert("America/New_York").dt.date.astype(str)
    box["date"] = box["et_date"]
    ext = []
    for _, r in box.iterrows():
        for side in ["awayTeam", "homeTeam"]:
            ext.append({"season": 2026, "gid": r["gid"], "date": r["date"],
                        "pid": pd.to_numeric(r[side + "_pid"], errors="coerce"),
                        "goalie": r[side + "_goalie"], "team": r[side + "_team"],
                        "opp": r["homeTeam_team"] if side == "awayTeam" else r["awayTeam_team"],
                        "ga": r[side + "_ga"], "sa": r[side + "_sa"], "toi": np.nan})
    ext = pd.DataFrame(ext)
    ext["pid"] = ext["pid"].astype("Int64")
    st = pd.concat([st, ext], ignore_index=True).drop_duplicates(["gid", "team"])
    return st, box


def build_master_games():
    g = pd.read_parquet(os.path.join(B, "nhl_games.parquet"))
    g["gid"] = g["gid"].astype(str)
    g["date"] = g["date"].astype(str)
    g["away_score"] = pd.to_numeric(g["away_score"], errors="coerce")
    g["home_score"] = pd.to_numeric(g["home_score"], errors="coerce")
    st, box = parse_goalie_starts()
    have = set(g["gid"])
    extra = []
    for _, r in box.iterrows():
        if r["gid"] not in have:
            extra.append({"sport": "NHL", "gid": r["gid"], "date": r["date"],
                          "start_utc": r["start"], "away": r["awayTeam_team"], "home": r["homeTeam_team"],
                          "away_score": r["awayTeam_score"], "home_score": r["homeTeam_score"],
                          "src": "box_2026", "state": "FINAL"})
    if extra:
        g = pd.concat([g, pd.DataFrame(extra)], ignore_index=True)
    g["season"] = g["gid"].str[:4].astype(int)
    g["total"] = g["away_score"] + g["home_score"]
    # verify nhl_games date is ET slate date on rows with start_utc
    m = g[g["start_utc"].notna()].copy()
    if len(m):
        et = pd.to_datetime(m["start_utc"], utc=True).dt.tz_convert("America/New_York").dt.date.astype(str)
        et_share = float((et == m["date"].astype(str)).mean())
    else:
        et_share = np.nan
    g = g.sort_values(["date", "gid"]).reset_index(drop=True)

    # starter rows joined by gid, aligned to away/home
    smap = {}
    for _, r in st.iterrows():
        smap.setdefault((r["gid"], str(r["team"])), r)

    # state
    prior_starts = {}
    last_order = {}
    goalie_sa = {}
    goalie_ga = {}
    goalie_hist = {}
    league = {"sa": 0.0, "ga": 0.0}
    team_hist = {}
    order = 0
    recs = []
    for gdate, dgrp in g.groupby("date", sort=True):
        if gdate < "2024-10-01":
            # no goalie starts for 2023-24; still update nothing
            continue
        day_rows = []
        for _, gr in dgrp.iterrows():
            gid = gr["gid"]
            if not np.isfinite(gr["total"]):
                continue
            sides = []
            ok = True
            for side in ["away", "home"]:
                team = gr[side]
                r = smap.get((gid, team))
                if r is None or pd.isna(r["pid"]):
                    ok = False
                    break
                sides.append((side, team, r))
            if not ok or len(sides) < 2:
                continue
            info = {}
            for side, team, r in sides:
                key = (int(gr["season"]), team)
                cnt = prior_starts.get(key, {})
                nt = sum(cnt.values())
                pid = int(r["pid"])
                sp = cnt.get(pid, 0)
                mx = max(cnt.values()) if cnt else 0
                n1 = None
                if cnt:
                    top = mx
                    cand = [p for p, c in cnt.items() if c == top]
                    n1 = max(cand, key=lambda p: last_order.get(key, {}).get(p, -1))
                lg = league["ga"] / league["sa"] if league["sa"] > 0 else 0.10
                psa = goalie_sa.get(pid, 0.0)
                pga = goalie_ga.get(pid, 0.0)
                q = (pga + 600.0 * lg) / (psa + 600.0) if (psa + pga) > 0 else lg
                q_n1 = None
                if n1 is not None:
                    n1sa = goalie_sa.get(int(n1), 0.0)
                    n1ga = goalie_ga.get(int(n1), 0.0)
                    q_n1 = (n1ga + 600.0 * lg) / (n1sa + 600.0) if (n1sa + n1ga) > 0 else lg
                q_delta = (q - q_n1) if q_n1 is not None else np.nan
                gh = goalie_hist.get(pid, [])
                last_d = gh[-1][0] if gh else None
                g_rest = (pd.Timestamp(gdate) - pd.Timestamp(last_d)).days if last_d else np.nan
                last3 = gh[-3:]
                wl3 = float(np.mean([x[1] for x in last3])) if last3 else np.nan
                q3 = ((sum(x[2] for x in last3) + 60.0 * lg) / (sum(x[1] for x in last3) + 60.0)) if last3 else np.nan
                th = team_hist.get(key, [])
                l5 = th[-5:]
                sf5 = np.mean([x["sf"] for x in l5]) if l5 else np.nan
                sa5 = np.mean([x["sa"] for x in l5]) if l5 else np.nan
                gf5 = np.mean([x["gf"] for x in l5]) if l5 else np.nan
                ga5 = np.mean([x["ga"] for x in l5]) if l5 else np.nan
                t_rest = (pd.Timestamp(gdate) - pd.Timestamp(th[-1]["date"])).days if th else np.nan
                games4 = sum(1 for x in th if 0 <= (pd.Timestamp(gdate) - pd.Timestamp(x["date"])).days <= 3)
                info[side] = dict(
                    team=team, pid=pid, goalie=str(r["goalie"]),
                    s_prior=sp, team_games_prior=nt,
                    share_tg=(sp / nt if nt > 0 else np.nan),
                    share_max=(sp / mx if mx > 0 else np.nan),
                    isn1=(1.0 if (n1 is not None and pid == int(n1)) else (0.0 if n1 is not None else np.nan)),
                    q=q, q_n1=q_n1, q_delta_n1=q_delta,
                    g_rest=g_rest, g_b2b=(1.0 if g_rest == 1 else (0.0 if np.isfinite(g_rest) else np.nan)),
                    g_workload3=wl3, g_q3=q3,
                    gf5=gf5, ga5=ga5, sf5=sf5, sa5=sa5,
                    t_rest=t_rest, t_b2b=(1.0 if t_rest == 1 else (0.0 if np.isfinite(t_rest) else np.nan)),
                    games_last4=games4,
                    own_sa=float(r["sa"]) if pd.notna(r["sa"]) else np.nan,
                    own_ga=float(r["ga"]) if pd.notna(r["ga"]) else np.nan,
                )
            if "away" not in info or "home" not in info:
                continue
            # shots for in game = opponent goalie sa (as-of fallback)
            a, h = info["away"], info["home"]
            a["gf"] = float(gr["away_score"])
            a["ga"] = float(gr["home_score"])
            h["gf"] = float(gr["home_score"])
            h["ga"] = float(gr["away_score"])
            a["game_sf"] = h["own_sa"]
            a["game_sa"] = a["own_sa"]
            h["game_sf"] = a["own_sa"]
            h["game_sa"] = h["own_sa"]
            # game-level fields
            at, ht = a["team"], h["team"]
            row = {
                "sport": "NHL", "gid": gid, "date": gdate, "season": int(gr["season"]),
                "away": at, "home": ht, "start_utc": gr.get("start_utc"),
                "total": float(gr["total"]),
                "a_goalie": a["goalie"], "h_goalie": h["goalie"],
                "a_pid": a["pid"], "h_pid": h["pid"],
                "a_share_max": a["share_max"], "h_share_max": h["share_max"],
                "a_share_tg": a["share_tg"], "h_share_tg": h["share_tg"],
                "a_isn1": a["isn1"], "h_isn1": h["isn1"],
                "a_q": a["q"], "h_q": h["q"],
                "a_q_delta_n1": a["q_delta_n1"], "h_q_delta_n1": h["q_delta_n1"],
                "a_g_rest": a["g_rest"], "h_g_rest": h["g_rest"],
                "a_g_b2b": a["g_b2b"], "h_g_b2b": h["g_b2b"],
                "a_g_workload3": a["g_workload3"], "h_g_workload3": h["g_workload3"],
                "a_g_q3": a["g_q3"], "h_g_q3": h["g_q3"],
                "a_gf5": a["gf5"], "h_gf5": h["gf5"],
                "a_ga5": a["ga5"], "h_ga5": h["ga5"],
                "a_sf5": a["sf5"], "h_sf5": h["sf5"],
                "a_sa5": a["sa5"], "h_sa5": h["sa5"],
                "a_t_rest": a["t_rest"], "h_t_rest": h["t_rest"],
                "a_t_b2b": a["t_b2b"], "h_t_b2b": h["t_b2b"],
                "a_games_last4": a["games_last4"], "h_games_last4": h["games_last4"],
                "a_team_games_prior": a["team_games_prior"], "h_team_games_prior": h["team_games_prior"],
                "a_own_sa": a["own_sa"], "a_own_ga": a["own_ga"],
                "h_own_sa": h["own_sa"], "h_own_ga": h["own_ga"],
            }
            day_rows.append((row, a, h, at, ht))
        # commit features for this date, then update state for all games on the date
        for row, a, h, at, ht in day_rows:
            recs.append(row)
        for row, a, h, at, ht in day_rows:
            gid = row["gid"]
            season = row["season"]
            for side, team, inf in [("away", at, a), ("home", ht, h)]:
                key = (season, team)
                cnt = prior_starts.setdefault(key, {})
                pid = inf["pid"]
                cnt[pid] = cnt.get(pid, 0) + 1
                order += 1
                last_order.setdefault(key, {})[pid] = order
                if np.isfinite(inf["own_sa"]):
                    goalie_sa[pid] = goalie_sa.get(pid, 0.0) + float(inf["own_sa"])
                    goalie_ga[pid] = goalie_ga.get(pid, 0.0) + float(inf["own_ga"])
                    league["sa"] += float(inf["own_sa"])
                    league["ga"] += float(inf["own_ga"])
                    goalie_hist.setdefault(pid, []).append((row["date"], float(inf["own_sa"]), float(inf["own_ga"])))
                team_hist.setdefault(key, []).append(
                    dict(date=row["date"], gf=inf["gf"], ga=inf["ga"], sf=inf["game_sf"], sa=inf["game_sa"]))
    m = pd.DataFrame(recs)
    # game-level derived features
    m["both_goalies"] = m["a_goalie"].notna() & m["h_goalie"].notna()
    m["a_backup_sharemax"] = (m["a_share_max"] < 0.5) & (m["a_team_games_prior"] >= 5)
    m["h_backup_sharemax"] = (m["h_share_max"] < 0.5) & (m["h_team_games_prior"] >= 5)
    m["a_backup_tg"] = (m["a_share_tg"] < 0.5) & (m["a_team_games_prior"] >= 5)
    m["h_backup_tg"] = (m["h_share_tg"] < 0.5) & (m["h_team_games_prior"] >= 5)
    m["a_isn1_clean"] = (m["a_isn1"] == 1)
    m["h_isn1_clean"] = (m["h_isn1"] == 1)
    m["n_backup_sharemax"] = m["a_backup_sharemax"].astype(int) + m["h_backup_sharemax"].astype(int)
    m["n_backup_tg"] = m["a_backup_tg"].astype(int) + m["h_backup_tg"].astype(int)
    m["n_notn1"] = (1 - m["a_isn1_clean"].astype(int)) + (1 - m["h_isn1_clean"].astype(int))
    m["b2b_any"] = np.nanmax(np.vstack([m["a_t_b2b"].fillna(0), m["h_t_b2b"].fillna(0)]), axis=0)
    m["rest_diff"] = m["h_t_rest"] - m["a_t_rest"]
    m["pace5"] = (m["a_sf5"] + m["a_sa5"] + m["h_sf5"] + m["h_sa5"]) / 2.0
    m["goals5"] = m["a_gf5"] + m["a_ga5"] + m["h_gf5"] + m["h_ga5"]
    m["shots5_sum"] = m["a_sf5"] + m["a_sa5"] + m["h_sf5"] + m["h_sa5"]
    m["qsum"] = m["a_q"] + m["h_q"]
    m["luck5"] = m["goals5"] - 0.098 * m["shots5_sum"]
    m["min_goalie_rest"] = np.nanmin(np.vstack([m["a_g_rest"].fillna(99), m["h_g_rest"].fillna(99)]), axis=0)
    m.loc[m["min_goalie_rest"] >= 99, "min_goalie_rest"] = np.nan
    m["max_workload3"] = np.nanmax(np.vstack([m["a_g_workload3"].fillna(-1), m["h_g_workload3"].fillna(-1)]), axis=0)
    m.loc[m["max_workload3"] < 0, "max_workload3"] = np.nan
    m["goalie_b2b_count"] = m["a_g_b2b"].fillna(0) + m["h_g_b2b"].fillna(0)
    m["max_q_delta_n1"] = np.nanmax(np.vstack([m["a_q_delta_n1"].fillna(np.nan), m["h_q_delta_n1"].fillna(np.nan)]), axis=0)
    m["n_games"] = 1
    jprint("MASTER rows", len(m), "seasons", m["season"].value_counts().sort_index().to_dict(),
           "date==ET share on start_utc rows", round(et_share, 4))
    return m


def build_pbp_features():
    files = sorted(glob.glob(os.path.join(PBP, "*.json.gz")))
    rows = []
    for f in files:
        try:
            d = json.load(gzip.open(f, "rt"))
        except Exception:
            continue
        gid = str(d.get("id"))
        ht, at = d.get("homeTeam", {}), d.get("awayTeam", {})
        hid, aid = ht.get("id"), at.get("id")
        hab, aab = ht.get("abbrev"), at.get("abbrev")
        agg = {k: 0 for k in ["h_att", "a_att", "h_sog", "a_sog", "h_goals", "a_goals",
                              "h_p3g", "a_p3g", "h_closeg", "a_closeg", "h_hits", "a_hits",
                              "h_fo", "a_fo"]}
        for pl in d.get("plays", []):
            typ = pl.get("type")
            own = pl.get("owner")
            is_h = (own == hid)
            is_a = (own == aid)
            side = "h" if is_h else ("a" if is_a else None)
            if typ in ("shot-on-goal", "missed-shot", "blocked-shot") and side:
                agg[side + "_att"] += 1
                if typ == "shot-on-goal":
                    agg[side + "_sog"] += 1
            elif typ == "goal" and side:
                agg[side + "_goals"] += 1
                per = pl.get("period") or 0
                if per >= 3:
                    agg[side + "_p3g"] += 1
                hs, as_ = pl.get("homeScore"), pl.get("awayScore")
                if hs is not None and as_ is not None and abs(hs - as_) <= 1:
                    agg[side + "_closeg"] += 1
            elif typ == "hit" and side:
                agg[side + "_hits"] += 1
            elif typ == "faceoff" and side:
                agg[side + "_fo"] += 1
        rows.append({"gid": gid, "pbp_home": hab, "pbp_away": aab, "pbp_date": str(d.get("gameDate")), **agg})
    pb = pd.DataFrame(rows)
    jprint("PBP games parsed", len(pb), "date", pb["pbp_date"].min(), pb["pbp_date"].max())
    return pb


def add_pbp_features(m, pb):
    # attach by gid; rolling prior-10 team features using ET date from master
    t = m[["gid", "date", "away", "home"]].merge(pb, on="gid", how="inner")
    # team-game long format
    recs = []
    for side, ab in [("home", "home"), ("away", "away")]:
        d = pd.DataFrame({
            "gid": t["gid"], "date": t["date"], "team": t[ab],
            "att": t["h_att"] if side == "home" else t["a_att"],
            "sog": t["h_sog"] if side == "home" else t["a_sog"],
            "goals": t["h_goals"] if side == "home" else t["a_goals"],
            "p3g": t["h_p3g"] if side == "home" else t["a_p3g"],
            "closeg": t["h_closeg"] if side == "home" else t["a_closeg"],
            "hits": t["h_hits"] if side == "home" else t["a_hits"],
        })
        recs.append(d)
    lg = pd.concat(recs, ignore_index=True).sort_values(["team", "date", "gid"])
    for c in ["att", "sog", "goals", "p3g", "closeg", "hits"]:
        lg["r10_" + c] = lg.groupby("team")[c].transform(lambda s: s.shift(1).rolling(10, min_periods=5).mean())
    # aggregate back to game
    hm = lg.merge(m[["gid", "home"]], left_on=["gid", "team"], right_on=["gid", "home"], how="inner")
    am = lg.merge(m[["gid", "away"]], left_on=["gid", "team"], right_on=["gid", "away"], how="inner")
    feats = m[["gid", "date", "home", "away"]].copy()
    for c in ["att", "sog", "goals", "p3g", "closeg", "hits"]:
        hh = hm.set_index("gid")["r10_" + c].rename("h_r10_" + c)
        aa = am.set_index("gid")["r10_" + c].rename("a_r10_" + c)
        feats = feats.join(hh, on="gid").join(aa, on="gid")
    feats["pbp_att_share10"] = feats["h_r10_att"] / (feats["h_r10_att"] + feats["a_r10_att"])
    feats["pbp_p3_goal_share10"] = (feats["h_r10_p3g"].fillna(0) + feats["a_r10_p3g"].fillna(0)) / \
        (feats["h_r10_goals"].fillna(0) + feats["a_r10_goals"].fillna(0)).replace(0, np.nan)
    feats["pbp_close_goal_share10"] = (feats["h_r10_closeg"].fillna(0) + feats["a_r10_closeg"].fillna(0)) / \
        (feats["h_r10_goals"].fillna(0) + feats["a_r10_goals"].fillna(0)).replace(0, np.nan)
    feats["pbp_hit_rate10"] = feats["h_r10_hits"] + feats["a_r10_hits"]
    keep = ["gid", "pbp_att_share10", "pbp_p3_goal_share10", "pbp_close_goal_share10", "pbp_hit_rate10"]
    return m.merge(feats[keep], on="gid", how="left")


def add_box_features(m):
    bg = pd.read_parquet(os.path.join(B, "nhl_box_player_games.parquet"))
    bg["gid"] = bg["game_id"].astype(str)
    bg["date"] = bg["date"].astype(str)
    bg["is_fwd"] = bg["position"].isin(["C", "L", "R"])
    bg["minutes"] = pd.to_numeric(bg["minutes"], errors="coerce").fillna(0.0)
    bg["sog"] = pd.to_numeric(bg["sog"], errors="coerce").fillna(0.0)
    # team-game aggregates
    tg = bg.groupby(["gid", "date", "team"], as_index=False).agg(
        sog=("sog", "sum"), toi=("minutes", "sum"),
        team_goals=("team_score", "first"), opp_goals=("opp_score", "first"))
    top6 = (bg[bg["is_fwd"]].sort_values(["gid", "team", "minutes"], ascending=[True, True, False])
            .groupby(["gid", "team"]).head(6).groupby(["gid", "team"])["minutes"].sum().rename("top6_toi"))
    tg = tg.merge(top6, on=["gid", "team"], how="left")
    tg["top6_share"] = tg["top6_toi"] / tg["toi"].replace(0, np.nan)
    tg = tg.sort_values(["team", "date", "gid"])
    tg["sog_r5"] = tg.groupby("team")["sog"].transform(lambda s: s.shift(1).rolling(5, min_periods=3).mean())
    tg["top6_r5"] = tg.groupby("team")["top6_share"].transform(lambda s: s.shift(1).rolling(5, min_periods=3).mean())
    hm = m[["gid", "home"]].merge(tg[["gid", "sog_r5", "top6_r5"]].rename(columns={"sog_r5": "h_sog5", "top6_r5": "h_top6_5"}),
                                  left_on="gid", right_index=True, how="left") if False else None
    # direct joins
    tg_h = tg[tg["team"].isin(m["home"])][["gid", "team", "sog_r5", "top6_r5"]]
    tg_a = tg[tg["team"].isin(m["away"])][["gid", "team", "sog_r5", "top6_r5"]]
    feats = m[["gid", "home", "away", "date"]].copy()
    feats = feats.merge(tg_h.rename(columns={"team": "home", "sog_r5": "h_box_sog5", "top6_r5": "h_box_top6_5"}),
                        on=["gid", "home"], how="left")
    feats = feats.merge(tg_a.rename(columns={"team": "away", "sog_r5": "a_box_sog5", "top6_r5": "a_box_top6_5"}),
                        on=["gid", "away"], how="left")
    feats["box_sog_share5"] = feats["h_box_sog5"] / (feats["h_box_sog5"] + feats["a_box_sog5"]).replace(0, np.nan)
    feats["box_top6_toi5"] = (feats["h_box_top6_5"] + feats["a_box_top6_5"]) / 2.0
    return m.merge(feats[["gid", "box_sog_share5", "box_top6_toi5"]], on="gid", how="left")


def build_kalshi_panel(m):
    kpath = os.path.join(B, "kalshi_pregame_snapshots.parquet")
    cols = ["snapshot_id", "series", "ticker", "game_start_utc", "minutes_to_tip", "side", "bid", "ask"]
    dset = ds.dataset(kpath, format="parquet")
    t = dset.to_table(columns=cols, filter=(ds.field("series") == "KXNHLTOTAL")).to_pandas()
    t["snap_ts"] = pd.to_datetime(t["snapshot_id"], format="%Y%m%dT%H%MZ", utc=True)
    p1 = t.pivot_table(index=["snap_ts", "ticker", "game_start_utc", "minutes_to_tip"],
                       columns="side", values=["bid", "ask"], aggfunc="first").reset_index()
    p1.columns = ["_".join(c).strip("_") if isinstance(c, tuple) else c for c in p1.columns]
    p1 = p1.rename(columns={"bid_yes": "yes_bid", "ask_yes": "yes_ask", "bid_no": "no_bid", "ask_no": "no_ask"})
    p1["src"] = "snapshots_parquet"
    # Dec 27 from quote_time_log
    files = sorted(glob.glob(os.path.join(QTL, "snap_20261227*.parquet")))
    recs = []
    for f in files:
        x = pd.read_parquet(f, columns=["snapshot_ts_utc", "sport", "market_type", "event_ticker", "ticker", "line",
                                        "game_date_pt", "game_start_utc", "side", "bid", "ask",
                                        "yes_bid", "yes_ask", "no_bid", "no_ask", "minutes_to_tip"])
        n = x[(x["sport"] == "NHL") & (x["market_type"] == "total") & (x["event_ticker"].astype(str).str.contains("26DEC27"))]
        if len(n):
            recs.append(n)
    if recs:
        q = pd.concat(recs).drop_duplicates(["snapshot_ts_utc", "ticker"])
        q["snap_ts"] = pd.to_datetime(q["snapshot_ts_utc"], utc=True)
        p2 = q[["snap_ts", "ticker", "game_start_utc", "minutes_to_tip", "yes_bid", "yes_ask", "no_bid", "no_ask"]].copy()
        p2["src"] = "quote_time_log"
        w = pd.concat([p1, p2], ignore_index=True)
    else:
        w = p1
    w["game_start"] = pd.to_datetime(w["game_start_utc"], utc=True)
    w = w[w["snap_ts"] < w["game_start"]].copy()
    w["et_date"] = w["game_start"].dt.tz_convert("America/New_York").dt.date.astype(str)
    w["ev"] = w["ticker"].str.rsplit("-", n=1).str[0]
    w["rung"] = w["ticker"].str.rsplit("-", n=1).str[1].astype(int)
    w["line"] = w["rung"] - 0.5
    # 10:00 ET cutoff
    cut = pd.to_datetime(w["et_date"] + " 10:00:00").dt.tz_localize("America/New_York").dt.tz_convert("UTC")
    w["cut"] = cut
    wm = w[w["snap_ts"] < w["cut"]].sort_values("snap_ts").groupby("ticker").tail(1)
    wa = w[(w["snap_ts"] >= w["cut"]) & (w["snap_ts"] < w["game_start"])].sort_values("snap_ts").groupby("ticker").head(1)
    wc = w.sort_values("snap_ts").groupby("ticker").tail(1)
    tr = w[["ticker", "ev", "line", "rung", "et_date", "game_start_utc"]].drop_duplicates("ticker")
    for name, df in [("m", wm), ("a", wa), ("c", wc)]:
        dd = df[["ticker", "snap_ts", "minutes_to_tip", "yes_bid", "yes_ask", "no_bid", "no_ask"]].copy()
        dd.columns = ["ticker"] + [f"{name}_{c}" for c in dd.columns[1:]]
        tr = tr.merge(dd, on="ticker", how="left")
    kcodes = ["ANA", "BOS", "BUF", "CAR", "CBJ", "CGY", "CHI", "COL", "DAL", "DET", "EDM", "FLA", "LA", "MIN", "MTL",
              "NJ", "NSH", "NYI", "NYR", "OTT", "PHI", "PIT", "SEA", "SJ", "STL", "TB", "TOR", "UTA", "VAN", "VGK", "WSH", "WPG"]
    kcodes = sorted(kcodes, key=len, reverse=True)
    from datetime import datetime

    def parse_ev(e):
        try:
            ds_ = e.split("-")[1]
            dd = datetime.strptime(ds_[:7], "%y%b%d").date().isoformat()
            rest = ds_[7:]
            for a in kcodes:
                if rest.startswith(a):
                    bb = rest[len(a):]
                    if bb in kcodes:
                        return dd, K2B.get(a, a), K2B.get(bb, bb)
        except Exception:
            return None
        return None

    parsed = tr["ev"].apply(lambda e: pd.Series(parse_ev(e)))
    tr[["gdate", "away", "home"]] = parsed
    keep = ["gid", "season", "date", "away", "home", "total", "a_goalie", "h_goalie", "a_pid", "h_pid",
            "n_backup_sharemax", "n_backup_tg", "n_notn1", "a_backup_sharemax", "h_backup_sharemax",
            "a_backup_tg", "h_backup_tg", "a_share_max", "h_share_max", "a_share_tg", "h_share_tg",
            "a_isn1", "h_isn1", "a_q", "h_q", "qsum", "pace5", "b2b_any", "rest_diff", "luck5", "goals5",
            "shots5_sum", "a_sf5", "a_sa5", "h_sf5", "h_sa5", "min_goalie_rest", "max_workload3",
            "goalie_b2b_count", "max_q_delta_n1", "pbp_att_share10", "pbp_p3_goal_share10",
            "pbp_close_goal_share10", "pbp_hit_rate10", "box_sog_share5", "box_top6_toi5"]
    tr = tr.merge(m[keep], left_on=["gdate", "away", "home"], right_on=["date", "away", "home"], how="left")
    tr["c_ymid"] = (tr["c_yes_bid"] + tr["c_yes_ask"]) / 2.0
    tr["m_ymid"] = (tr["m_yes_bid"] + tr["m_yes_ask"]) / 2.0
    tr["a_ymid"] = (tr["a_yes_bid"] + tr["a_yes_ask"]) / 2.0
    tr["c_rank"] = tr.groupby("ev")["c_ymid"].transform(lambda s: (s - 0.5).abs().rank(method="min"))
    tr["main"] = tr["c_rank"] == 1
    tr["out_over"] = (tr["total"] > tr["line"]).astype(float)
    for s1, s2 in [("m", "a"), ("a", "c"), ("m", "c")]:
        tr[f"d_{s1}{s2}_yes"] = (tr[f"{s2}_yes_ask"] - tr[f"{s1}_yes_ask"]) * 100.0
        tr[f"d_{s1}{s2}_no"] = (tr[f"{s2}_no_ask"] - tr[f"{s1}_no_ask"]) * 100.0
        tr[f"d_{s1}{s2}_ymid"] = (tr[f"{s2}_yes_bid"] + tr[f"{s2}_yes_ask"] - tr[f"{s1}_yes_bid"] - tr[f"{s1}_yes_ask"]) * 50.0
    # spreads
    tr["m_spr_yes"] = tr["m_yes_ask"] - tr["m_yes_bid"]
    tr["m_spr_no"] = tr["m_no_ask"] - tr["m_no_bid"]
    tr["c_spr_yes"] = tr["c_yes_ask"] - tr["c_yes_bid"]
    tr["c_spr_no"] = tr["c_no_ask"] - tr["c_no_bid"]
    tr["tail_no"] = tr["m_no_ask"].between(0.80, 0.96)
    tr.to_pickle(os.path.join(W, "panel_rungs.pkl"))
    jprint("KALSHI rungs", len(tr), "events", tr["ev"].nunique(), "dates", tr["et_date"].nunique(),
           "matched gid", int(tr["gid"].notna().sum()), "main", int(tr["main"].sum()))
    jprint("KALSHI backup dist events", tr.drop_duplicates("ev")["n_backup_sharemax"].value_counts().to_dict())
    return tr


def build_market_consensus(m, name_map):
    # book_game_snapshots_dec consensus close
    d = pd.read_parquet(os.path.join(B, "book_game_snapshots_dec.parquet"),
                        columns=["sport", "snapshot_ts", "event_id", "commence_time", "home_team", "away_team",
                                 "bookmaker", "market", "outcome", "point", "price"])
    d = d[(d["sport"] == "nhl") & (d["market"] == "totals")].copy()
    d["home"] = d["home_team"].map(name_map)
    d["away"] = d["away_team"].map(name_map)
    d["comm"] = pd.to_datetime(d["commence_time"], utc=True)
    d["snap"] = pd.to_datetime(d["snapshot_ts"], utc=True)
    d["h"] = (d["comm"] - d["snap"]).dt.total_seconds() / 3600.0
    d["et_date"] = d["comm"].dt.tz_convert("America/New_York").dt.date.astype(str)
    d["price"] = pd.to_numeric(d["price"], errors="coerce")
    d = d[d["price"].notna() & d["point"].notna() & d["home"].notna() & d["away"].notna()]
    # implied prob
    d["imp"] = np.where(d["price"] > 0, 100.0 / (d["price"] + 100.0), -d["price"] / (-d["price"] + 100.0))

    def cons_at(sel):
        x = d[sel]
        pv = x.pivot_table(index=["event_id", "et_date", "home", "away", "bookmaker", "snapshot_ts", "point"],
                           columns="outcome", values="imp", aggfunc="first").reset_index()
        if "Over" not in pv.columns or "Under" not in pv.columns:
            return pd.DataFrame(columns=["event_id", "et_date", "home", "away", "point", "p_over", "n_books", "snap"])
        pv = pv.dropna(subset=["Over", "Under"])
        pv["p_over"] = pv["Over"] / (pv["Over"] + pv["Under"])
        g = pv.groupby(["event_id", "et_date", "home", "away", "snapshot_ts", "point"], as_index=False).agg(
            p_over=("p_over", "mean"), n_books=("p_over", "size"))
        return g

    close = cons_at(d["h"] <= 0.5)
    # close: one row per event, point
    close = close.sort_values("snapshot_ts").groupby(["event_id", "et_date", "home", "away", "point"], as_index=False).tail(1)
    close = close.rename(columns={"snapshot_ts": "c_snap"})
    open_ = cons_at(d["h"] >= 12.0)
    open_ = open_.sort_values("snapshot_ts").groupby(["event_id", "et_date", "home", "away", "point"], as_index=False).head(1)
    open_ = open_.rename(columns={"snapshot_ts": "o_snap"})
    jprint("BOOK consensus close event-pts", len(close), "open", len(open_),
           "events close", close["event_id"].nunique(), "open events", open_["event_id"].nunique())
    return close, open_


def load_sharp_consensus(name_map):
    p = os.path.join(B, "sharp_event_odds.parquet")
    dset = ds.dataset(p, format="parquet")
    flt = (ds.field("sport") == "nhl") & ds.field("market").isin(["alternate_totals", "totals"])
    t = dset.to_table(columns=["snapshot_ts", "commence_time", "event_id", "home_team", "away_team",
                               "bookmaker", "market", "outcome", "point", "price"], filter=flt).to_pandas()
    t["home"] = t["home_team"].astype(str).map(name_map)
    t["away"] = t["away_team"].astype(str).map(name_map)
    t["comm"] = pd.to_datetime(t["commence_time"], utc=True)
    t["snap"] = pd.to_datetime(t["snapshot_ts"], utc=True)
    t["h"] = (t["comm"] - t["snap"]).dt.total_seconds() / 3600.0
    t["et_date"] = t["comm"].dt.tz_convert("America/New_York").dt.date.astype(str)
    t["price"] = pd.to_numeric(t["price"], errors="coerce")
    t = t[t["price"].notna() & t["point"].notna() & t["home"].notna() & t["away"].notna()]
    t["imp"] = np.where(t["price"] > 0, 100.0 / (t["price"] + 100.0), -t["price"] / (-t["price"] + 100.0))
    res = {}
    for label, sel in [("close", t["h"] <= 0.5), ("early", t["h"] >= 12.0)]:
        x = t[sel]
        if len(x) == 0:
            res[label] = pd.DataFrame()
            continue
        pv = x.pivot_table(index=["event_id", "et_date", "home", "away", "bookmaker", "snapshot_ts", "point"],
                           columns="outcome", values="imp", aggfunc="first").reset_index()
        pv = pv.dropna(subset=["Over", "Under"])
        pv["p_over"] = pv["Over"] / (pv["Over"] + pv["Under"])
        g = pv.groupby(["event_id", "et_date", "home", "away", "snapshot_ts", "point"], as_index=False).agg(
            p_over=("p_over", "mean"), n_books=("p_over", "size"))
        if label == "close":
            g = g.sort_values("snapshot_ts").groupby(["event_id", "point"], as_index=False).tail(1)
        else:
            g = g.sort_values("snapshot_ts").groupby(["event_id", "point"], as_index=False).head(1)
        res[label] = g
    jprint("SHARP close rows", len(res["close"]), "events", res["close"]["event_id"].nunique() if len(res["close"]) else 0,
           "early rows", len(res["early"]), "events", res["early"]["event_id"].nunique() if len(res["early"]) else 0)
    return res["close"], res["early"]


def add_consensus_to_rungs(tr, book_close):
    # join consensus p_over for exact point=line by et_date/home/away
    bc = book_close[["et_date", "away", "home", "point", "p_over", "n_books", "c_snap"]].copy()
    bc = bc.rename(columns={"p_over": "b1_close_p", "n_books": "b1_books", "c_snap": "b1_snap"})
    out = tr.merge(bc, left_on=["et_date", "away", "home", "line"], right_on=["et_date", "away", "home", "point"],
                   how="left")
    return out


def evaluate_roi_cell(sub, ask_col, side, split_name, univ_name, cls_name):
    """sub: rows with valid quotes; side 'over' or 'under'."""
    if len(sub) == 0:
        return None
    ask = sub[ask_col].astype(float).values
    out = (sub["out_over"].values if side == "over" else (1.0 - sub["out_over"].values))
    fees = np.array([taker_fee(a) for a in ask])
    net = out - ask - fees
    roi = net / (ask + fees)
    clusters_g = sub["gid"].astype(str).values
    clusters_d = sub["et_date"].astype(str).values
    se_g = cluster_se(net, clusters_g)
    se_d = cluster_se(net, clusters_d)
    se = np.nanmax([se_g, se_d]) if np.isfinite(se_g) or np.isfinite(se_d) else np.nan
    tstat = float(np.mean(net) / se) if se and se > 0 else np.nan
    pval = p_from_t(tstat)
    lo_g, hi_g = cluster_boot(net, clusters_g, lambda v: float(np.mean(v)), seed=SEED + 1)
    lo_d, hi_d = cluster_boot(net, clusters_d, lambda v: float(np.mean(v)), seed=SEED + 2)
    lo_rg, hi_rg = cluster_boot(roi, clusters_g, lambda v: float(np.mean(v)), seed=SEED + 3)
    lo_rd, hi_rd = cluster_boot(roi, clusters_d, lambda v: float(np.mean(v)), seed=SEED + 4)
    return {
        "universe": univ_name, "class": cls_name, "split": split_name,
        "side": side, "ask_col": ask_col,
        "n": int(len(sub)), "games": int(sub["gid"].nunique()), "dates": int(sub["et_date"].nunique()),
        "hit_pct": round(float(out.mean() * 100), 2),
        "mean_ask_c": round(float(ask.mean() * 100), 2),
        "mean_fee_c": round(float(fees.mean() * 100), 2),
        "edge_c": round(float((out.mean() - ask.mean()) * 100), 2),
        "net_c": round(float(net.mean() * 100), 2),
        "net_dollars_per_contract": round(float(net.mean()), 4),
        "roi_pct": round(float(roi.mean() * 100), 2),
        "roi_decimal": round(float(roi.mean()), 4),
        "se_c": round(float(se * 100), 2) if np.isfinite(se) else None,
        "t": round(tstat, 2) if np.isfinite(tstat) else None,
        "p": round(pval, 4) if np.isfinite(pval) else None,
        "ci_game_net_c": [round(float(lo_g * 100), 2), round(float(hi_g * 100), 2)],
        "ci_date_net_c": [round(float(lo_d * 100), 2), round(float(hi_d * 100), 2)],
        "ci_game_roi_pct": [round(float(lo_rg * 100), 2), round(float(hi_rg * 100), 2)],
        "ci_date_roi_pct": [round(float(lo_rd * 100), 2), round(float(hi_rd * 100), 2)],
        "_net": net, "_roi": roi, "_g": clusters_g, "_d": clusters_d, "_ask": ask,
    }


def price_matched_placebo(sub, pool, ask_col, side, seed=SEED):
    """For each row in sub, find complement pool rows with |ask-ask_i|<=0.02 (relax 0.05).
    Return mean placebo net, delta net, delta ROI, bootstrap CI on paired delta."""
    if len(sub) == 0 or len(pool) == 0:
        return None
    ask_s = sub[ask_col].astype(float).values
    out_s = (sub["out_over"].values if side == "over" else (1.0 - sub["out_over"].values))
    fee_s = np.array([taker_fee(a) for a in ask_s])
    net_s = out_s - ask_s - fee_s
    pool = pool.copy()
    ask_p = pool[ask_col].astype(float).values
    out_p = (pool["out_over"].values if side == "over" else (1.0 - pool["out_over"].values))
    fee_p = np.array([taker_fee(a) for a in ask_p])
    net_p = out_p - ask_p - fee_p
    roi_p = net_p / (ask_p + fee_p)
    pmeans = []
    pmeans_roi = []
    nmatch = []
    for a in ask_s:
        m = np.abs(ask_p - a) <= 0.02
        if m.sum() < 1:
            m = np.abs(ask_p - a) <= 0.05
        if m.sum() < 1:
            m = np.ones(len(ask_p), dtype=bool)
        pmeans.append(float(np.mean(net_p[m])))
        pmeans_roi.append(float(np.mean(roi_p[m])))
        nmatch.append(int(m.sum()))
    pmeans = np.array(pmeans)
    pmeans_roi = np.array(pmeans_roi)
    delta_net = net_s - pmeans
    delta_roi = (net_s / (ask_s + fee_s)) - pmeans_roi
    g = sub["gid"].astype(str).values
    d = sub["et_date"].astype(str).values
    lo_g, hi_g = cluster_boot(delta_net, g, lambda v: float(np.mean(v)), seed=seed + 11)
    lo_d, hi_d = cluster_boot(delta_net, d, lambda v: float(np.mean(v)), seed=seed + 12)
    se_g = cluster_se(delta_net, g)
    se_d = cluster_se(delta_net, d)
    se = np.nanmax([se_g, se_d])
    tstat = float(np.mean(delta_net) / se) if se and se > 0 else np.nan
    return {
        "placebo_n_pool": int(len(pool)), "placebo_mean_match": round(float(np.mean(nmatch)), 2),
        "placebo_net_c": round(float(np.mean(pmeans) * 100), 2),
        "placebo_roi_pct": round(float(np.mean(pmeans_roi) * 100), 2),
        "delta_net_c": round(float(np.mean(delta_net) * 100), 2),
        "delta_roi_pct": round(float(np.mean(delta_roi) * 100), 2),
        "delta_ci_game_net_c": [round(float(lo_g * 100), 2), round(float(hi_g * 100), 2)],
        "delta_ci_date_net_c": [round(float(lo_d * 100), 2), round(float(hi_d * 100), 2)],
        "delta_t": round(tstat, 2) if np.isfinite(tstat) else None,
        "delta_p": round(p_from_t(tstat), 4) if np.isfinite(tstat) else None,
    }


def logistic_fit_predict(Xtr, ytr, Xte, C=0.3):
    if len(np.unique(ytr)) < 2 or len(Xtr) < 8:
        return np.full(Xte.shape[0], float(np.mean(ytr)) if len(ytr) else 0.5)
    sc = StandardScaler().fit(Xtr)
    lr = LogisticRegression(C=C, max_iter=1000, solver="lbfgs")
    lr.fit(sc.transform(Xtr), ytr)
    return lr.predict_proba(sc.transform(Xte))[:, 1]


def brier(y, p):
    return float(np.mean((np.asarray(y) - np.asarray(p)) ** 2))


def logloss(y, p):
    p = np.clip(np.asarray(p), 1e-6, 1 - 1e-6)
    y = np.asarray(y)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def drift_summary(d, val_col, cls_col, cls_val, split_name):
    sub = d[d[cls_col] == cls_val] if cls_val is not None else d
    sub = sub[np.isfinite(sub[val_col].astype(float))]
    if len(sub) == 0:
        return None
    v = sub[val_col].astype(float).values
    g = sub["gid"].astype(str).values
    dt = sub["et_date"].astype(str).values
    se_g = cluster_se(v, g)
    se_d = cluster_se(v, dt)
    se = np.nanmax([se_g, se_d])
    t = float(np.mean(v) / se) if se and se > 0 else np.nan
    lo_g, hi_g = cluster_boot(v, g, lambda x: float(np.mean(x)), seed=SEED + 21)
    lo_d, hi_d = cluster_boot(v, dt, lambda x: float(np.mean(x)), seed=SEED + 22)
    return {"split": split_name, "class": cls_val, "n": int(len(sub)), "events": int(sub["ev"].nunique()),
            "dates": int(sub["et_date"].nunique()), "mean_c": round(float(np.mean(v)), 2),
            "se_c": round(float(se), 2) if np.isfinite(se) else None,
            "t": round(t, 2) if np.isfinite(t) else None,
            "p": round(p_from_t(t), 4) if np.isfinite(t) else None,
            "ci_game": [round(float(lo_g), 2), round(float(hi_g), 2)],
            "ci_date": [round(float(lo_d), 2), round(float(hi_d), 2)]}


def main():
    t0 = time.time()
    name_map = pbp_full_name_map()
    m = build_master_games()
    pb = build_pbp_features()
    m = add_pbp_features(m, pb)
    m = add_box_features(m)
    m.to_pickle(os.path.join(W, "master_games_v2.pkl"))
    jprint("FEATURE coverage", {c: round(float(m[c].notna().mean()), 3) for c in
                                 ["pbp_att_share10", "pbp_p3_goal_share10", "pbp_hit_rate10",
                                  "box_sog_share5", "box_top6_toi5", "min_goalie_rest", "max_workload3"]})

    tr = build_kalshi_panel(m)
    # verify Kalshi total vs box_dec total
    box = pd.read_pickle(os.path.join(W, "box_dec.pkl")).copy()
    box["gid"] = box["gid"].astype(str)
    chk = tr.drop_duplicates("gid")[["gid", "total"]].merge(box[["gid", "total"]], on="gid", suffixes=("", "_box"), how="left")
    chk["ok"] = (chk["total"] == chk["total_box"]) | chk["total_box"].isna()
    jprint("KALSHI total vs box mismatches", int((~chk["ok"]).sum()), "unmatched box", int(chk["total_box"].isna().sum()))

    book_close, book_open = build_market_consensus(m, name_map)
    sharp_close, sharp_early = load_sharp_consensus(name_map)
    tr = add_consensus_to_rungs(tr, book_close)
    jprint("RUNG B1 consensus coverage", int(tr["b1_close_p"].notna().sum()), "of", len(tr),
           "main B1", int(tr.loc[tr["main"], "b1_close_p"].notna().sum()), "of", int(tr["main"].sum()))

    # valid quote masks (spread <= 0.05, ask in [0.01, 0.99]) -- real Kalshi asks only
    tr["m_yes_ok"] = (tr["m_yes_ask"].between(0.01, 0.99)) & (tr["m_spr_yes"] <= 0.05)
    tr["m_no_ok"] = (tr["m_no_ask"].between(0.01, 0.99)) & (tr["m_spr_no"] <= 0.05)
    tr["c_yes_ok"] = (tr["c_yes_ask"].between(0.01, 0.99)) & (tr["c_spr_yes"] <= 0.05)
    tr["c_no_ok"] = (tr["c_no_ask"].between(0.01, 0.99)) & (tr["c_spr_no"] <= 0.05)
    # ------------------------------------------------------------------ drift
    main = tr[tr["main"]].copy()
    drift_rows = []
    for split_name, ssub in [("all", main), ("train", main[main["et_date"] <= TRAIN_END]),
                             ("test", main[main["et_date"] >= TEST_START])]:
        for cls_col, vals in [("n_backup_sharemax", None), ("n_backup_sharemax", 0), ("n_backup_sharemax", 1),
                              ("n_backup_sharemax", 2), ("n_notn1", None), ("b2b_any", 1)]:
            if cls_col == "n_notn1" and vals is None:
                sub = ssub[ssub["n_notn1"] >= 1]
                label = "notn1_ge1"
            elif cls_col == "b2b_any":
                sub = ssub[ssub["b2b_any"] == vals]
                label = "b2b_1"
            elif vals is None:
                sub = ssub
                label = "all"
            else:
                sub = ssub[ssub[cls_col] == vals]
                label = f"{cls_col}_{vals}"
            for vc in ["d_mc_ymid", "m_ymid", "c_ymid", "d_mc_yes", "d_mc_no"]:
                if len(sub) == 0:
                    continue
                v = sub[vc].dropna().astype(float)
                if len(v) == 0:
                    continue
                row = drift_summary(sub.rename(columns={vc: "_v"}), "_v", cls_col, None, split_name)
                if row is None:
                    continue
                row.update({"metric": vc, "class_label": label})
                drift_rows.append(row)
    drift = pd.DataFrame(drift_rows)
    # main ask drift by class compact
    jprint("DRIFT main ymid by class (cmpnts):",
           drift[(drift["metric"] == "d_mc_ymid") & (drift["split"] == "test")][
               ["class_label", "n", "mean_c", "t", "p"]].to_dict("records"))

    # tail legs drift
    tail_drift = []
    for split_name, ssub in [("all", tr[tr["tail_no"]]), ("train", tr[(tr["tail_no"]) & (tr["et_date"] <= TRAIN_END)]),
                             ("test", tr[(tr["tail_no"]) & (tr["et_date"] >= TEST_START)])]:
        for label, sub in [("all", ssub), ("b0", ssub[ssub["n_backup_sharemax"] == 0]),
                           ("b1p", ssub[ssub["n_backup_sharemax"] >= 1]),
                           ("notn1_ge1", ssub[ssub["n_notn1"] >= 1]), ("b2b_1", ssub[ssub["b2b_any"] == 1])]:
            if len(sub) == 0:
                continue
            for vc in ["d_mc_no", "m_no_ask", "c_no_ask"]:
                row = drift_summary(sub.rename(columns={vc: "_v"}), "_v", "x", None, split_name)
                if row:
                    row.update({"metric": vc, "class_label": label})
                    tail_drift.append(row)
    tail_drift = pd.DataFrame(tail_drift)
    jprint("DRIFT tail NO by class (test d_mc_no):",
           tail_drift[(tail_drift["metric"] == "d_mc_no") & (tail_drift["split"] == "test")][
               ["class_label", "n", "mean_c", "t", "p"]].to_dict("records"))

    # ------------------------------------------------------------- ROI cells
    # valid quote masks
    tr["m_yes_ok"] = (tr["m_yes_ask"].between(0.01, 0.99)) & (tr["m_spr_yes"] <= 0.05)
    tr["m_no_ok"] = (tr["m_no_ask"].between(0.01, 0.99)) & (tr["m_spr_no"] <= 0.05)
    tr["c_yes_ok"] = (tr["c_yes_ask"].between(0.01, 0.99)) & (tr["c_spr_yes"] <= 0.05)
    tr["c_no_ok"] = (tr["c_no_ask"].between(0.01, 0.99)) & (tr["c_spr_no"] <= 0.05)
    # favorite side on all rungs
    tr["fav_side"] = np.where(tr["m_ymid"].fillna(0.5) >= 0.5, "over", "under")

    universes = {
        "MAIN_OVER": (tr[(tr["main"]) & (tr["m_yes_ok"])], "m_yes_ask", "over"),
        "MAIN_UNDER": (tr[(tr["main"]) & (tr["m_no_ok"])], "m_no_ask", "under"),
        "TAIL_NO": (tr[(tr["tail_no"]) & (tr["m_no_ok"])], "m_no_ask", "under"),
    }
    # all favorite side rungs with valid morning quote and spread
    allfav = tr[(tr["m_yes_ok"]) & (tr["m_no_ok"])].copy()
    universes["ALL_FAV"] = (None, None, None)  # handled separately
    classes = {
        "all": lambda d: d,
        "b0": lambda d: d[d["n_backup_sharemax"] == 0],
        "b1p": lambda d: d[d["n_backup_sharemax"] >= 1],
        "b2": lambda d: d[d["n_backup_sharemax"] == 2],
        "notn1_ge1": lambda d: d[d["n_notn1"] >= 1],
        "btg1p": lambda d: d[d["n_backup_tg"] >= 1],
        "b2b_1": lambda d: d[d["b2b_any"] == 1],
    }
    roi_cells = []
    for split_name, date_sel in [("test", tr["et_date"] >= TEST_START),
                                 ("train", tr["et_date"] <= TRAIN_END),
                                 ("all", tr["et_date"].notna())]:
        for uname, (udf, acol, side) in universes.items():
            if uname == "ALL_FAV":
                # favorite side: construct side-specific ask with valid mask
                base = allfav[date_sel.reindex(allfav.index).fillna(False)].copy()
                base = base[((base["fav_side"] == "over") & (base["m_yes_ok"])) |
                            ((base["fav_side"] == "under") & (base["m_no_ok"]))]
                base["fav_ask"] = np.where(base["fav_side"] == "over", base["m_yes_ask"], base["m_no_ask"])
                # evaluate side mixed: handle manually
                for cname, fn in classes.items():
                    sub = fn(base)
                    if len(sub) == 0:
                        continue
                    asks = sub["fav_ask"].astype(float).values
                    outs = np.where(sub["fav_side"] == "over", sub["out_over"], 1.0 - sub["out_over"]).astype(float)
                    fees = np.array([taker_fee(a) for a in asks])
                    net = outs - asks - fees
                    roi = net / (asks + fees)
                    g = sub["gid"].astype(str).values
                    dd = sub["et_date"].astype(str).values
                    se_g, se_d = cluster_se(net, g), cluster_se(net, dd)
                    se = np.nanmax([se_g, se_d])
                    tstat = float(np.mean(net) / se) if se and se > 0 else np.nan
                    lo_g, hi_g = cluster_boot(net, g, lambda v: float(np.mean(v)), seed=SEED + 31)
                    lo_d, hi_d = cluster_boot(net, dd, lambda v: float(np.mean(v)), seed=SEED + 32)
                    lo_rg, hi_rg = cluster_boot(roi, g, lambda v: float(np.mean(v)), seed=SEED + 33)
                    lo_rd, hi_rd = cluster_boot(roi, dd, lambda v: float(np.mean(v)), seed=SEED + 34)
                    roi_cells.append({
                        "universe": uname, "class": cname, "split": split_name, "side": "fav",
                        "ask_col": "fav_ask", "n": int(len(sub)), "games": int(sub["gid"].nunique()),
                        "dates": int(sub["et_date"].nunique()),
                        "hit_pct": round(float(outs.mean() * 100), 2),
                        "mean_ask_c": round(float(asks.mean() * 100), 2),
                        "mean_fee_c": round(float(fees.mean() * 100), 2),
                        "edge_c": round(float((outs.mean() - asks.mean()) * 100), 2),
                        "net_c": round(float(net.mean() * 100), 2),
                        "net_dollars_per_contract": round(float(net.mean()), 4),
                        "roi_pct": round(float(roi.mean() * 100), 2),
                        "roi_decimal": round(float(roi.mean()), 4),
                        "se_c": round(float(se * 100), 2) if np.isfinite(se) else None,
                        "t": round(tstat, 2) if np.isfinite(tstat) else None,
                        "p": round(p_from_t(tstat), 4) if np.isfinite(tstat) else None,
                        "ci_game_net_c": [round(float(lo_g * 100), 2), round(float(hi_g * 100), 2)],
                        "ci_date_net_c": [round(float(lo_d * 100), 2), round(float(hi_d * 100), 2)],
                        "ci_game_roi_pct": [round(float(lo_rg * 100), 2), round(float(hi_rg * 100), 2)],
                        "ci_date_roi_pct": [round(float(lo_rd * 100), 2), round(float(hi_rd * 100), 2)],
                        "_net": net, "_ask": asks, "_g": g, "_d": dd, "_side": sub["fav_side"].values,
                    })
                continue
            for cname, fn in classes.items():
                sub = fn(udf[date_sel.reindex(udf.index).fillna(False)])
                if len(sub) == 0:
                    continue
                cell = evaluate_roi_cell(sub, acol, side, split_name, uname, cname)
                if cell is not None:
                    cell["_rows"] = sub
                    roi_cells.append(cell)
    # close-entry comparison for same cells (test split)
    close_cells = []
    for uname, sub in [("MAIN_OVER", tr[(tr["main"]) & (tr["c_yes_ok"])]),
                       ("MAIN_UNDER", tr[(tr["main"]) & (tr["c_no_ok"])]),
                       ("TAIL_NO", tr[(tr["tail_no"]) & (tr["c_no_ok"])])]:
        acol = "c_yes_ask" if uname == "MAIN_OVER" else "c_no_ask"
        side = "over" if uname == "MAIN_OVER" else "under"
        for cname, fn in classes.items():
            sub = fn(sub[sub["et_date"] >= TEST_START])
            if len(sub) == 0:
                continue
            cell = evaluate_roi_cell(sub, acol, side, "test", uname, cname)
            if cell:
                close_cells.append(cell)
    # price-matched placebo for morning-entry cells (test split)
    roi_ledger = []
    for c in roi_cells:
        row = {k: v for k, v in c.items() if not k.startswith("_")}
        if c["split"] == "test" and c["class"] not in ("all",) and c["universe"] != "ALL_FAV":
            uname = c["universe"]
            udf, acol, side = universes[uname]
            sub = c["_rows"]
            pool = udf[(udf["et_date"] >= TEST_START)]
            # complement: not in this class
            fn = classes[c["class"]]
            mask = ~pool.index.isin(fn(pool).index)
            pool = pool[mask]
            plc = price_matched_placebo(sub, pool, acol, side)
            if plc:
                row.update({k: v for k, v in plc.items()})
        elif c["split"] == "test" and c["universe"] == "ALL_FAV" and c["class"] != "all":
            base = allfav.copy()
            base = base[base["et_date"] >= TEST_START]
            base = base[((base["fav_side"] == "over") & (base["m_yes_ok"])) |
                        ((base["fav_side"] == "under") & (base["m_no_ok"]))].copy()
            base["fav_ask"] = np.where(base["fav_side"] == "over", base["m_yes_ask"], base["m_no_ask"])
            fn = classes[c["class"]]
            pool = base[~base.index.isin(fn(base).index)]
            sub = fn(base)
            # generic mixed-side placebo
            ask_s = sub["fav_ask"].values
            out_s = np.where(sub["fav_side"] == "over", sub["out_over"], 1 - sub["out_over"]).astype(float)
            fee_s = np.array([taker_fee(a) for a in ask_s])
            net_s = out_s - ask_s - fee_s
            ask_p, out_p = pool["fav_ask"].values, np.where(pool["fav_side"] == "over", pool["out_over"], 1 - pool["out_over"]).astype(float)
            fee_p = np.array([taker_fee(a) for a in ask_p])
            net_p = out_p - ask_p - fee_p
            pmeans, pmeans_r = [], []
            for a in ask_s:
                mm = np.abs(ask_p - a) <= 0.02
                if mm.sum() < 1:
                    mm = np.abs(ask_p - a) <= 0.05
                if mm.sum() < 1:
                    mm = np.ones(len(ask_p), dtype=bool)
                pmeans.append(float(np.mean(net_p[mm])))
                pmeans_r.append(float(np.mean(net_p[mm] / (ask_p[mm] + fee_p[mm]))))
            delta = net_s - np.array(pmeans)
            g = sub["gid"].astype(str).values
            dd = sub["et_date"].astype(str).values
            lo_g, hi_g = cluster_boot(delta, g, lambda v: float(np.mean(v)), seed=SEED + 41)
            lo_d, hi_d = cluster_boot(delta, dd, lambda v: float(np.mean(v)), seed=SEED + 42)
            se = np.nanmax([cluster_se(delta, g), cluster_se(delta, dd)])
            t = float(np.mean(delta) / se) if se and se > 0 else np.nan
            row.update({
                "placebo_n_pool": int(len(pool)),
                "placebo_net_c": round(float(np.mean(pmeans) * 100), 2),
                "placebo_roi_pct": round(float(np.mean(pmeans_r) * 100), 2),
                "delta_net_c": round(float(np.mean(delta) * 100), 2),
                "delta_roi_pct": round(float((np.mean(net_s / (ask_s + fee_s)) - np.mean(pmeans_r)) * 100), 2),
                "delta_ci_game_net_c": [round(float(lo_g * 100), 2), round(float(hi_g * 100), 2)],
                "delta_ci_date_net_c": [round(float(lo_d * 100), 2), round(float(hi_d * 100), 2)],
                "delta_t": round(t, 2) if np.isfinite(t) else None,
                "delta_p": round(p_from_t(t), 4) if np.isfinite(t) else None,
            })
        roi_ledger.append(row)
    # multiple testing on test morning cells (conditioned + unconditional)
    test_mask = [r["split"] == "test" for r in roi_ledger]
    pvals = np.array([r.get("p") if r.get("p") is not None else np.nan for r in roi_ledger], float)
    # adjust only test cells
    pv_test = pvals[test_mask]
    q_bh = np.full(len(pvals), np.nan)
    q_holm = np.full(len(pvals), np.nan)
    q_bh[test_mask] = bh_adjust(pv_test)
    q_holm[test_mask] = holm_adjust(pv_test)
    for r, qb, qh in zip(roi_ledger, q_bh, q_holm):
        r["bh_q"] = None if not np.isfinite(qb) else round(float(qb), 4)
        r["holm_p"] = None if not np.isfinite(qh) else round(float(qh), 4)
    jprint("ROI test cells n:", len([r for r in roi_ledger if r["split"] == "test"]))
    for r in roi_ledger:
        if r["split"] == "test" and r["class"] in ("all", "b1p", "b0"):
            jprint("CELL", r["universe"], r["class"], "n", r["n"], "dates", r["dates"], "net_c", r["net_c"],
                   "roi%", r["roi_pct"], "p", r["p"], "bhq", r["bh_q"],
                   "ciG", r["ci_game_net_c"], "ciD", r["ci_date_net_c"],
                   "placebo_delta", r.get("delta_net_c"))
    close_ledger = [{k: v for k, v in c.items() if not k.startswith("_")} for c in close_cells]
    jprint("CLOSE comparator cells:", [(r["universe"], r["class"], r["n"], r["roi_pct"]) for r in close_ledger
                                       if r["class"] in ("all", "b1p", "b0")])

    # -------------------------------------------------------------- models
    # main rung model, expanding WF over test dates
    main_feat = ["m_ymid", "n_backup_sharemax", "qsum", "pace5", "luck5", "box_sog_share5", "box_top6_toi5"]
    jprint("MAIN model feature coverage", {c: round(float(main[c].notna().mean()), 3) for c in main_feat})
    main_m = main[main["m_yes_ok"] & main["main"] & main["out_over"].notna()].copy()
    # fixed feature matrix helper
    def feat_matrix(df, cols):
        X = np.column_stack([
            np.log(np.clip(df["m_ymid"].values, 0.01, 0.99) / (1 - np.clip(df["m_ymid"].values, 0.01, 0.99)))
            if c == "logit_m" else pd.to_numeric(df[c], errors="coerce").values
            for c in cols
        ])
        return X
    # pre-specified model variants (expanding walk-forward across test dates)
    main_m["logit_m"] = np.log(np.clip(main_m["m_ymid"], 0.01, 0.99) / (1 - np.clip(main_m["m_ymid"], 0.01, 0.99)))
    test_main = main_m[main_m["et_date"] >= TEST_START].sort_values(["et_date", "gid"]).copy()
    variants = {
        "p_model_full": ["logit_m", "n_backup_sharemax", "qsum", "box_sog_share5", "box_top6_toi5"],
        "p_model_mkt": ["logit_m"],
        "p_model_mkt_backup": ["logit_m", "n_backup_sharemax"],
        "p_model_mkt_goalie": ["logit_m", "n_backup_sharemax", "qsum", "pace5", "luck5"],
    }
    for vname, mcols in variants.items():
        preds = np.full(len(test_main), np.nan)
        for dte in sorted(test_main["et_date"].unique()):
            trn = main_m[main_m["et_date"] < dte]
            te = test_main[test_main["et_date"] == dte]
            Xtr = feat_matrix(trn, mcols)
            Xte = feat_matrix(te, mcols)
            med_d = trn[mcols].median()
            for j, cc in enumerate(mcols):
                v = med_d[cc] if np.isfinite(med_d[cc]) else 0.0
                Xtr[np.isnan(Xtr[:, j]), j] = v
                Xte[np.isnan(Xte[:, j]), j] = v
            preds[test_main.index.get_indexer(te.index)] = logistic_fit_predict(Xtr, trn["out_over"].values, Xte, C=0.3)
        test_main[vname] = preds
    test_main["p_morn_mid"] = test_main["m_ymid"]
    test_main["p_close_mid"] = test_main["c_ymid"]
    test_main["p_b1_close"] = test_main["b1_close_p"]
    cmp_m = test_main.dropna(subset=["p_model_full", "p_close_mid", "p_b1_close"])
    mod_rows = []
    model_cols = [(k, k) for k in variants] + [("morning_kalshi_mid", "p_morn_mid"),
                                               ("kalshi_close_mid", "p_close_mid"),
                                               ("B1_market_close", "p_b1_close")]
    for name_, col in model_cols:
        mod_rows.append({"sample": "main_rungs", "model": name_, "n": int(len(cmp_m)),
                         "brier": round(brier(cmp_m["out_over"], cmp_m[col]), 5),
                         "logloss": round(logloss(cmp_m["out_over"], cmp_m[col]), 5)})
    # cluster bootstrap of Brier deltas vs market baselines for every model variant
    deltas = {}
    for vname in variants:
        deltas[vname] = {}
        for base_col, base_name in [("p_b1_close", "B1_market_close"), ("p_close_mid", "kalshi_close_mid")]:
            dvec = (cmp_m[vname] - cmp_m["out_over"]) ** 2 - (cmp_m[base_col] - cmp_m["out_over"]) ** 2
            g = cmp_m["gid"].astype(str).values
            dd = cmp_m["et_date"].astype(str).values
            lo_g, hi_g = cluster_boot(dvec.values, g, lambda v: float(np.mean(v)), seed=SEED + 51)
            lo_d, hi_d = cluster_boot(dvec.values, dd, lambda v: float(np.mean(v)), seed=SEED + 52)
            se = np.nanmax([cluster_se(dvec.values, g), cluster_se(dvec.values, dd)])
            t = float(np.mean(dvec) / se) if se and np.isfinite(se) and se > 1e-12 else np.nan
            deltas[vname][base_name] = {"brier_delta_model_minus_base": round(float(np.mean(dvec)), 5),
                                        "t": round(t, 2) if np.isfinite(t) else None,
                                        "p": round(p_from_t(t), 4) if np.isfinite(t) else None,
                                        "ci_game": [round(float(lo_g), 5), round(float(hi_g), 5)],
                                        "ci_date": [round(float(lo_d), 5), round(float(hi_d), 5)]}
    jprint("MODEL main comparison", mod_rows)
    jprint("MODEL deltas", deltas)
    # all-rungs model comparison using morning mid and close mid (no B1 requirement)
    allr = tr[tr["m_yes_ok"] & tr["c_yes_ok"] & tr["over" if False else "out_over"].notna()].copy()
    allr["logit_m"] = np.log(np.clip(allr["m_ymid"], 0.01, 0.99) / (1 - np.clip(allr["m_ymid"], 0.01, 0.99)))
    rcols = ["logit_m", "line", "n_backup_sharemax", "qsum", "pace5", "luck5"]
    te_all = allr[allr["et_date"] >= TEST_START].sort_values(["et_date", "gid", "line"]).copy()
    p_all = np.full(len(te_all), np.nan)
    for dte in sorted(te_all["et_date"].unique()):
        trn = allr[allr["et_date"] < dte]
        te = te_all[te_all["et_date"] == dte]
        Xtr, Xte = feat_matrix(trn, rcols), feat_matrix(te, rcols)
        med_d = trn[rcols].median()
        for j, cc in enumerate(rcols):
            v = med_d[cc] if np.isfinite(med_d[cc]) else 0.0
            Xtr[np.isnan(Xtr[:, j]), j] = v
            Xte[np.isnan(Xte[:, j]), j] = v
        p_all[te_all.index.get_indexer(te.index)] = logistic_fit_predict(Xtr, trn["out_over"].values, Xte, C=0.3)
    te_all["p_model"] = p_all
    all_mod_rows = []
    for name_, col in [("p_model", "p_model"), ("morning_kalshi_mid", "m_ymid"), ("kalshi_close_mid", "c_ymid")]:
        sub = te_all.dropna(subset=[col])
        all_mod_rows.append({"sample": "all_rungs", "model": name_, "n": int(len(sub)),
                             "brier": round(brier(sub["out_over"], sub[col]), 5),
                             "logloss": round(logloss(sub["out_over"], sub[col]), 5)})
    jprint("MODEL all-rung comparison", all_mod_rows)

    # ------------------------------------------------- historical WF sweep
    hist = m[m["season"] >= 2024].copy()
    # no Nov 28-29 2026 fitting (or evaluation) per hard rule
    hist = hist[~hist["date"].astype(str).isin(["2026-11-28", "2026-11-29"])].reset_index(drop=True)
    hist["over65"] = (hist["total"] > 6.5).astype(float)
    hist["over55"] = (hist["total"] > 5.5).astype(float)
    hist_base = ["qsum", "n_backup_sharemax", "pace5", "luck5", "b2b_any", "rest_diff"]
    new_feats = ["min_goalie_rest", "max_workload3", "goalie_b2b_count", "max_q_delta_n1",
                 "pbp_att_share10", "pbp_p3_goal_share10", "pbp_close_goal_share10", "pbp_hit_rate10",
                 "box_sog_share5", "box_top6_toi5"]
    reused_extra = ["n_backup_tg", "n_notn1", "a_q", "h_q", "shots5_sum"]

    # market close consensus at 6.5 for 2024-2026
    sc = sharp_close.copy()
    sc65 = sc[(sc["point"] == 6.5)][["et_date", "away", "home", "p_over", "n_books"]].rename(
        columns={"p_over": "mkt_close_p65", "n_books": "mkt_books"})
    hist = hist.merge(sc65, on=["et_date", "away", "home"], how="left") if "et_date" in hist.columns else hist
    # hist date column is date (ET)
    sc65b = sc[sc["point"] == 6.5]["event_id"].copy() if False else None
    hist = hist.merge(sc[sc["point"] == 6.5][["et_date", "away", "home", "p_over", "n_books"]]
                      .rename(columns={"p_over": "mkt_close_p65", "n_books": "mkt_books"}),
                      left_on=["date", "away", "home"], right_on=["et_date", "away", "home"], how="left")
    jprint("HIST market 6.5 match", int(hist["mkt_close_p65"].notna().sum()), "of", len(hist),
           "by season", hist.groupby("season")["mkt_close_p65"].apply(lambda s: int(s.notna().sum())).to_dict())

    # WF folds: test 2025 (train 2024), test 2026 (train 2024+2025)
    wf_rows = []
    def wf_pred(cols, target="over65"):
        out = np.full(len(hist), np.nan)
        for s in [2024, 2025, 2026]:
            trn = hist[hist["season"] < s]
            te = hist[hist["season"] == s]
            if len(trn) < 50 or len(te) == 0:
                continue
            Xtr = trn[cols].apply(pd.to_numeric, errors="coerce").values
            Xte = te[cols].apply(pd.to_numeric, errors="coerce").values
            med = np.nanmedian(Xtr, axis=0)
            med = np.where(np.isfinite(med), med, 0.0)
            Xtr = np.where(np.isnan(Xtr), med, Xtr)
            Xte = np.where(np.isnan(Xte), med, Xte)
            out[hist.index.get_indexer(te.index)] = logistic_fit_predict(Xtr, trn[target].values, Xte, C=0.3)
        return out
    # base model with goalie features (seasons 2024 train -> test 2025 etc.)
    hist["wf_base_p"] = wf_pred(hist_base)
    for c in reused_extra + new_feats:
        hist["wf_" + c] = wf_pred(hist_base + [c])
    # combined new
    hist["wf_new_all"] = wf_pred(hist_base + new_feats)
    # evaluate on test folds 2025+2026
    ev_mask = (hist["season"] >= 2025) & hist["wf_base_p"].notna()
    ev = hist[ev_mask].copy()
    sweep = []
    def eval_pred(p_col, label):
        sub = ev.dropna(subset=[p_col])
        y = sub["over65"].values
        p = np.clip(sub[p_col].values, 1e-6, 1 - 1e-6)
        br = brier(y, p)
        ll = logloss(y, p)
        pb = (p - y) ** 2 - (np.clip(ev["wf_base_p"].values, 1e-6, 1 - 1e-6) - ev["over65"].values) ** 2
        g = ev["gid"].astype(str).values
        dd = ev["date"].astype(str).values
        se = np.nanmax([cluster_se(pb, g), cluster_se(pb, dd)])
        t = float(np.mean(pb) / se) if se and np.isfinite(se) and se > 1e-12 else np.nan
        lo_g, hi_g = cluster_boot(pb, g, lambda v: float(np.mean(v)), seed=SEED + 61)
        lo_d, hi_d = cluster_boot(pb, dd, lambda v: float(np.mean(v)), seed=SEED + 62)
        return {"feature": label, "n": int(len(sub)), "brier": round(br, 5), "logloss": round(ll, 5),
                "brier_delta_vs_base": round(float(np.mean(pb)), 5),
                "t": round(t, 2) if np.isfinite(t) else None,
                "p": round(p_from_t(t), 4) if np.isfinite(t) else None,
                "ci_game": [round(float(lo_g), 5), round(float(hi_g), 5)],
                "ci_date": [round(float(lo_d), 5), round(float(hi_d), 5)],
                "note": ("box feature unavailable before 2026-10; not identifiably tested in 2025/2026 WF folds"
                         if label in ("NEW_box_sog_share5", "NEW_box_top6_toi5") else "")}
    sweep.append(eval_pred("wf_base_p", "BASE_reused"))
    for c in reused_extra + new_feats + ["new_all"]:
        sweep.append(eval_pred("wf_new_all" if c == "new_all" else "wf_" + c,
                               "NEW_" + c if c in new_feats else ("COMBINED_new_all" if c == "new_all" else "REUSED_" + c)))
    sw = pd.DataFrame(sweep)
    # BH/Holm across features tested (exclude BASE)
    msk = sw["feature"] != "BASE_reused"
    sw["bh_q"] = np.nan
    sw["holm_p"] = np.nan
    sw.loc[msk, "bh_q"] = bh_adjust(sw.loc[msk, "p"].values)
    sw.loc[msk, "holm_p"] = holm_adjust(sw.loc[msk, "p"].values)
    jprint("HIST WF sweep top", sw.sort_values("p")[["feature", "brier_delta_vs_base", "t", "p", "bh_q", "holm_p"]].head(8).to_dict("records"))
    # historical market close benchmark
    hm = ev.dropna(subset=["mkt_close_p65", "wf_base_p"])
    hist_mkt = []
    if len(hm):
        for name_, col in [("wf_base_p", "wf_base_p"), ("wf_new_all", "wf_new_all"),
                           ("mkt_close_6.5", "mkt_close_p65")]:
            if hm[col].notna().sum() == len(hm):
                hist_mkt.append({"sample": "hist_test_2025_2026", "model": name_, "n": int(len(hm)),
                                 "brier": round(brier(hm["over65"], hm[col]), 5),
                                 "logloss": round(logloss(hm["over65"], hm[col]), 5)})
    jprint("HIST market comparison", hist_mkt)
    # backup total goal effect by season
    hist_desc = {}
    for s in [2024, 2025, 2026]:
        x = hist[hist["season"] == s]
        hist_desc[str(s)] = {
            "n": int(len(x)),
            "mean_total": round(float(x["total"].mean()), 3),
            "mean_total_b0": round(float(x.loc[x["n_backup_sharemax"] == 0, "total"].mean()), 3),
            "mean_total_b1p": round(float(x.loc[x["n_backup_sharemax"] >= 1, "total"].mean()), 3),
            "over65_b0": round(float(x.loc[x["n_backup_sharemax"] == 0, "over65"].mean()), 4),
            "over65_b1p": round(float(x.loc[x["n_backup_sharemax"] >= 1, "over65"].mean()), 4),
        }
    jprint("HIST desc", hist_desc)

    # ------------------------------------------------- market open/close Dec
    # Dec book open vs close on main consensus line
    def cons_main_line(cdf, prefix):
        # one row per event with p_over closest to 0.5 using half-point lines
        x = cdf.copy()
        x = x[np.isclose(x["point"] % 1, 0.5)]
        if len(x) == 0:
            return pd.DataFrame(columns=["et_date", "away", "home", f"{prefix}_line", f"{prefix}_p"])
        x["dist"] = (x["p_over"] - 0.5).abs()
        idx = x.groupby(["event_id", "et_date", "home", "away"])["dist"].idxmin()
        x = x.loc[idx]
        return x[["et_date", "home", "away", "point", "p_over"]].rename(
            columns={"point": f"{prefix}_line", "p_over": f"{prefix}_p"})
    bo = cons_main_line(book_open, "open")
    bc = cons_main_line(book_close.rename(columns={"c_snap": "snapshot_ts"}), "close")
    dec_mc = bo.merge(bc, on=["et_date", "home", "away"], how="inner")
    dec_mc["d_line"] = dec_mc["close_line"] - dec_mc["open_line"]
    dec_mc["d_p"] = dec_mc["close_p"] - dec_mc["open_p"]
    dec_mc = dec_mc.merge(m[["date", "away", "home", "n_backup_sharemax", "n_notn1", "b2b_any", "gid", "total"]],
                          left_on=["et_date", "away", "home"], right_on=["date", "away", "home"], how="left")
    jprint("DEC book open-close matched", len(dec_mc), "events; by backup",
           dec_mc.groupby("n_backup_sharemax")[["d_line", "d_p"]].mean().round(4).to_dict())
    # sharp early vs close 74 events
    sh_early = sharp_early.copy()
    sh_early = sh_early[np.isclose(sh_early["point"] % 1, 0.5)]
    if len(sh_early):
        sh_early["dist"] = (sh_early["p_over"] - 0.5).abs()
        idx = sh_early.groupby("event_id")["dist"].idxmin()
        sh_early = sh_early.loc[idx][["event_id", "et_date", "home", "away", "point", "p_over"]].rename(
            columns={"point": "e_line", "p_over": "e_p"})
        sh_close = sharp_close.copy()
        sh_close = sh_close[np.isclose(sh_close["point"] % 1, 0.5)]
        sh_close["dist"] = (sh_close["p_over"] - 0.5).abs()
        idx = sh_close.groupby("event_id")["dist"].idxmin()
        sh_close = sh_close.loc[idx][["event_id", "point", "p_over"]].rename(columns={"point": "c_line", "p_over": "c_p"})
        shm = sh_early.merge(sh_close, on="event_id", how="inner")
        shm["d_line"] = shm["c_line"] - shm["e_line"]
        shm["d_p"] = shm["c_p"] - shm["e_p"]
        shm = shm.merge(m[["date", "away", "home", "n_backup_sharemax"]], left_on=["et_date", "away", "home"],
                        right_on=["date", "away", "home"], how="left")
        jprint("SHARP early-close matched", len(shm), "by backup",
               shm.groupby("n_backup_sharemax")[["d_line", "d_p"]].mean().round(4).to_dict())
    else:
        shm = pd.DataFrame()
    # odds_hist audit
    con = sqlite3.connect("file:" + os.path.join(ROOT, "data/odds_hist.db") + "?mode=ro", uri=True)
    con.execute("PRAGMA query_only=ON")
    ev_range = con.execute("select min(commence_time),max(commence_time),count(*) from events where sport='icehockey_nhl'").fetchone()
    mk = con.execute("select market,count(*),count(distinct event_id) from prop_lines where sport='icehockey_nhl' group by market").fetchall()
    con.close()
    odds_hist_audit = {"nhl_events": ev_range[2], "commence_min": ev_range[0], "commence_max": ev_range[1],
                       "markets": {r[0]: r[1] for r in mk}, "totals_rows": int(sum(r[1] for r in mk if "total" in str(r[0]).lower()))}
    jprint("ODDS_HIST", odds_hist_audit)

    # F3 audit
    res_t = {}
    for l in open(os.path.join(ROOT, "research/forward_tracker/results.jsonl")):
        r = json.loads(l)
        res_t[r.get("ticker", "")] = r.get("result")
    allt, nhl, nhlt, dates, nhldates = set(), set(), set(), set(), set()
    for f in sorted(glob.glob(os.path.join(QTL, "snap_202612*.parquet"))):
        x = pd.read_parquet(f, columns=["sport", "market_type", "ticker", "game_date_pt"])
        allt.update(x["ticker"].unique())
        dates.update(x["game_date_pt"].dropna().astype(str).unique())
        y = x[x["sport"] == "NHL"]
        nhl.update(y["ticker"].unique())
        nhldates.update(y["game_date_pt"].dropna().astype(str).unique())
        nhlt.update(y.loc[y["market_type"] == "total", "ticker"].unique())
    f3_audit = {"qtl_files": len(glob.glob(os.path.join(QTL, "snap_202612*.parquet"))),
                "all_tickers": len(allt), "all_dates": len(dates), "all_joined_results": len(allt & set(res_t)),
                "nhl_tickers": len(nhl), "nhl_dates": len(nhldates), "nhl_joined_results": len(nhl & set(res_t)),
                "nhl_total_tickers": len(nhlt), "nhl_total_joined_results": len(nhlt & set(res_t)),
                "nhl_total_case": "INCONCLUSIVE (0 results.jsonl joins for KXNHLTOTAL; outcomes from nhl_games)"}
    jprint("F3", f3_audit)

    # ----------------------------------------------- drift statistical tests
    # compare b1p vs b0 main mid drift, and before/after confirmation
    def diff_cells(df, val, c1, c2, label, split_name):
        a = df[df["n_backup_sharemax"] >= 1][val].dropna()
        b = df[df["n_backup_sharemax"] == 0][val].dropna()
        if len(a) < 2 or len(b) < 2:
            return None
        d = float(a.mean() - b.mean())
        se = math.sqrt(cluster_se(a, df.loc[a.index, "gid"].astype(str)) ** 2 +
                       cluster_se(b, df.loc[b.index, "gid"].astype(str)) ** 2)
        t = d / se if se > 0 else np.nan
        return {"label": label, "split": split_name, "diff_c": round(d, 2),
                "t": round(float(t), 2) if np.isfinite(t) else None,
                "p": round(p_from_t(t), 4) if np.isfinite(t) else None,
                "n_b1p": int(len(a)), "n_b0": int(len(b))}
    drift_tests = []
    for split_name, ssub in [("all", main), ("test", main[main["et_date"] >= TEST_START])]:
        for v in ["d_mc_ymid", "d_mc_yes", "d_mc_no"]:
            r = diff_cells(ssub, v, None, None, v, split_name)
            if r:
                drift_tests.append(r)
    for split_name, ssub in [("all", tr[tr["tail_no"]]), ("test", tr[(tr["tail_no"]) & (tr["et_date"] >= TEST_START)])]:
        for v in ["d_mc_no"]:
            r = diff_cells(ssub, v, None, None, "tail_" + v, split_name)
            if r:
                drift_tests.append(r)
    jprint("DRIFT tests", drift_tests)

    # per-date drift around 10am vs close for main rungs by backup
    post_conf = []
    for split_name, ssub in [("all", main), ("test", main[main["et_date"] >= TEST_START])]:
        for lbl, sub in [("b0", ssub[ssub["n_backup_sharemax"] == 0]), ("b1p", ssub[ssub["n_backup_sharemax"] >= 1])]:
            for met in ["d_ma_ymid", "d_ac_ymid", "d_mc_ymid"]:
                v = sub[met].dropna()
                if len(v):
                    post_conf.append({"split": split_name, "class": lbl, "metric": met, "n": int(len(v)),
                                      "mean_c": round(float(v.mean()), 2)})
    jprint("POST_CONF", post_conf)

    # ------------------------------------------------ verdict / gate checks
    test_cells = [r for r in roi_ledger if r["split"] == "test"]
    # a cell passes ROI gate
    def cell_pass(r):
        return (r["roi_pct"] > 0 and r["n"] >= 50 and r["dates"] >= 15 and
                r["ci_game_roi_pct"][0] > 0 and r["ci_date_roi_pct"][0] > 0 and
                (r.get("bh_q") is not None and r["bh_q"] <= 0.05) and
                (r.get("holm_p") is not None and r["holm_p"] <= 0.05))
    pos_cells = [r for r in test_cells if r["roi_pct"] > 0]
    pass_cells = [r for r in test_cells if cell_pass(r)]
    # model comparison gate: does ANY pre-specified model beat both market baselines?
    mm = {r["model"]: r for r in mod_rows}
    model_beats_b1 = False
    model_beats_all = False
    if all(k in mm for k in ["B1_market_close", "kalshi_close_mid"]):
        for vname in variants:
            kb = deltas[vname]["B1_market_close"]["brier_delta_model_minus_base"] < 0
            model_beats_b1 = model_beats_b1 or kb
            if (mm[vname]["brier"] < mm["B1_market_close"]["brier"] and
                    mm[vname]["brier"] < mm["kalshi_close_mid"]["brier"] and
                    mm[vname]["logloss"] < mm["B1_market_close"]["logloss"] and
                    mm[vname]["logloss"] < mm["kalshi_close_mid"]["logloss"]):
                model_beats_all = True
    jprint("GATE", {"positive_test_cells": len(pos_cells), "pass_cells": len(pass_cells),
                    "model_beats_b1": model_beats_b1, "model_beats_all_brier_logloss": model_beats_all,
                    "max_test_dates": max([r["dates"] for r in test_cells]) if test_cells else 0,
                    "test_n_dates": int(main[main["et_date"] >= TEST_START]["et_date"].nunique())})
    # verify drift main before/after conclusion data for report
    ng = pd.read_parquet(os.path.join(B, "nhl_games.parquet"))
    ngm = ng[ng["start_utc"].notna()]
    et_share = float((pd.to_datetime(ngm["start_utc"], utc=True).dt.tz_convert("America/New_York").dt.date.astype(str) == ngm["date"].astype(str)).mean())
    # confirmation timing diagnostic from CLA-060 DailyFaceoff extracts
    confirm = {}
    try:
        ss = pd.read_json(os.path.join(ROOT, "research/claude_architect/reports/CLA-060_scripts/sc_sides.jsonl"), lines=True)
        ss["upd_et"] = pd.to_datetime(ss["upd"], utc=True, errors="coerce").dt.tz_convert("America/New_York")
        dp = pd.read_json(os.path.join(ROOT, "research/claude_architect/reports/CLA-060_scripts/dfo_pages.jsonl"), lines=True)
        confirm = {
            "sc_sides_rows": int(len(ss)), "sc_sides_dates": sorted(ss["d"].dropna().astype(str).unique().tolist()) if "d" in ss.columns else [],
            "sc_status_counts": {str(k): int(v) for k, v in ss["status"].value_counts().items()},
            "sc_update_et_hour_counts": {str(k): int(v) for k, v in ss["upd_et"].dt.strftime("%H").value_counts().sort_index().items()},
            "dfo_pages_rows": int(len(dp)),
            "note": "updates cluster 10-13 ET; pre-10:00 ET Kalshi snapshot precedes most confirmations",
        }
    except Exception as e:
        confirm = {"error": str(e)}
    # Kalshi quote timing audit
    main_q = main.copy()
    m_et_hour = main_q["m_snap_ts"].dt.tz_convert("America/New_York").dt.strftime("%H").value_counts().to_dict() if main_q["m_snap_ts"].notna().any() else {}
    quote_timing = {
        "m_snapshot_median_minutes_to_tip": round(float(main_q["m_minutes_to_tip"].median()), 1),
        "m_snapshot_et_hour_counts": {str(k): int(v) for k, v in m_et_hour.items()},
        "m_missing_dates": sorted(main_q.loc[main_q["m_snap_ts"].isna(), "et_date"].astype(str).unique().tolist()),
        "a_missing_dates": sorted(main_q.loc[main_q["a_snap_ts"].isna(), "et_date"].astype(str).unique().tolist()),
        "note": "recorder gap ~05:40Z-16:00Z; pre-10am quote is last overnight snapshot (about 00:30 ET), first post-10am snapshot is 11:00 ET",
    }
    # settled-date F3 counts (<= 2026-12-27)
    allt_s, dates_s, nhlt_s, nhld_s = set(), set(), set(), set()
    for f in sorted(glob.glob(os.path.join(QTL, "snap_202612*.parquet"))):
        x = pd.read_parquet(f, columns=["sport", "market_type", "ticker", "game_date_pt"])
        d = x["game_date_pt"].dropna().astype(str)
        msk = d <= "2026-12-27"
        allt_s.update(x.loc[msk, "ticker"].unique()); dates_s.update(d[msk].unique())
        y = x[(x["sport"] == "NHL")]
        dy = y["game_date_pt"].dropna().astype(str)
        my = dy <= "2026-12-27"
        nhlt_s.update(y.loc[my & (y["market_type"] == "total") & (y["game_date_pt"].astype(str) <= "2026-12-27"), "ticker"].unique())
        nhld_s.update(dy[my].unique())
    f3_audit["settled_le_dec27"] = {
        "all_tickers": len(allt_s), "all_dates": len(dates_s), "all_joined_results": len(allt_s & set(res_t)),
        "nhl_total_tickers": len(nhlt_s), "nhl_total_dates": len(nhld_s),
        "nhl_total_joined_results": len(nhlt_s & set(res_t))}
    summary = {
        "study": "FBQ-887 NHL Kalshi totals ask drift around starting-goalie confirmation",
        "generated": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "data_verification": {
            "nhl_games_rows": 4547, "nhl_games_date_min": "2023-10-10", "nhl_games_date_max": "2026-12-26",
            "nhl_games_date_is_et_share_with_start_utc": round(float(et_share), 4),
            "box_dec_games": int(len(pd.read_pickle(os.path.join(W, "box_dec.pkl")))),
            "nhl_box_player_games_rows": 17712, "nhl_box_player_games_goalies": 0,
            "goalie_source": "CLA-060 goalie_games gs==1 (2024-10-04..2026-12-22) + raw Dec box_dec (Dec 3-27); cross-check vs CLA-110 306/306",
            "kalshi_rungs": int(len(tr)), "kalshi_events": int(tr["ev"].nunique()),
            "kalshi_dates": int(tr["et_date"].nunique()),
            "kalshi_test_dates": int(main[main["et_date"] >= TEST_START]["et_date"].nunique()),
            "kalshi_train_dates": int(main[main["et_date"] <= TRAIN_END]["et_date"].nunique()),
            "master_rows_seasons": {str(k): int(v) for k, v in m["season"].value_counts().sort_index().items()},
            "feature_coverage": {c: round(float(m[c].notna().mean()), 3) for c in
                                 ["pbp_att_share10", "pbp_p3_goal_share10", "pbp_hit_rate10",
                                  "box_sog_share5", "box_top6_toi5", "min_goalie_rest", "max_workload3"]},
            "odds_hist": odds_hist_audit,
            "f3": f3_audit,
            "confirmation_timing": confirm,
            "kalshi_quote_timing": quote_timing,
        },
        "drift_main_by_class": drift.to_dict("records"),
        "drift_tail_by_class": tail_drift.to_dict("records"),
        "drift_tests": drift_tests,
        "post_confirmation_metrics": post_conf,
        "roi_test_cells": test_cells,
        "roi_all_cells": roi_ledger,
        "close_comparator_cells": close_ledger,
        "model_main_rows": mod_rows,
        "model_main_deltas": deltas,
        "model_all_rungs": all_mod_rows,
        "historical_wf_sweep": sw.to_dict("records"),
        "historical_market_comparison": hist_mkt,
        "historical_desc_by_season": hist_desc,
        "dec_book_open_close": {
            "matched_events": int(len(dec_mc)),
            "by_backup": {str(k): {kk: round(float(vv), 4) for kk, vv in v.items()}
                          for k, v in dec_mc.groupby("n_backup_sharemax")[["d_line", "d_p"]].mean().to_dict("index").items()},
        },
        "sharp_early_close": {
            "matched_events": int(len(shm)) if len(shm) else 0,
            "by_backup": ({str(k): {kk: round(float(vv), 4) for kk, vv in v.items()}
                           for k, v in shm.groupby("n_backup_sharemax")[["d_line", "d_p"]].mean().to_dict("index").items()}
                          if len(shm) else {}),
        },
        "gate": {
            "positive_test_cells": len(pos_cells), "pass_cells": len(pass_cells),
            "model_beats_B1_close": bool(model_beats_b1),
            "model_beats_all_brier_logloss": bool(model_beats_all),
        },
    }
    with open(os.path.join(FR, "fbq887_env_nhl_goalie_confirmation_ask_drift.json"), "w") as f:
        json.dump(summary, f, indent=2, default=str)
    jprint("DONE sec", round(time.time() - t0, 1))


if __name__ == "__main__":
    main()
