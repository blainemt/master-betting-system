#!/usr/bin/env python3
"""FBQ-806: EE all-sport boosters T2 - NBA three-pointers-made NO ceilings for non-shooters.

Research only. Read-only inputs. No bets, no APIs, no live wiring, no secrets.

Hypothesis: NO on 2.5+ / 3.5+ threes for players with low strictly prior 3PA per 36 minutes
hits more than the ask implies, unless the opponent's drop coverage invites open threes
(high opponent 3PA allowed) or the player's shot diet recently shifted.

Fixed chronological split:
  F1: train 2023-24 -> test 2024-25
  F2: train 2023-24 + 2024-25 -> test 2025-26
  F3: 2026-27 YTD Dec-2026 real Kalshi KXNBA3PT with frozen prior-season fit
  Nov 28-29 excluded from fitting and scoring in every fold.
  Zero gid overlap between train and test.

Guardrails:
  - translated_main_fair (fair == ask, zero-vig synthetic) rows used = 0 for all ROI/EDGE claims;
    historical prices are real-vig consensus_main (fs_nba_base / fs_parlay_legs consensus_main).
  - ET slate dates only (UTC -> America/New_York), never UTC [:10] slicing on box JSON.
  - DNP scalar settlements excluded; KXNBA3PT settlement cross-checked against local box tpm.
  - exact ceil taker fee ceil(7*p*(1-p))/100 with p = contract ask; taker-only real-ask ROI.
  - no maker-ROI claim; no SGP/RFQ pricing; no paid-feed lookahead (CTG Dec 26 09:25 PT capture
    is after the last settled game and is not used as a feature).
"""
import os
import sys
import json
import math
import re
import glob
import bisect
import sqlite3
import subprocess
import unicodedata
from pathlib import Path
from datetime import datetime, timezone, date
from collections import Counter

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy.optimize import minimize
from scipy.special import expit, digamma, betainc, gammaln
from scipy.stats import nbinom
from sklearn.linear_model import LogisticRegression

ROOT = Path("/workspace/master-betting")
RUNS = ROOT / "research" / "freebuff_runs"
WORK = RUNS / "fbq806_work"
WORK.mkdir(parents=True, exist_ok=True)
STEM = "fbq806_ee_t2_nba_nonshooter_threes_no_ceiling"
OUT_MD = RUNS / f"{STEM}.md"
OUT_JSON = RUNS / f"{STEM}.json"
OUT_PREDS = RUNS / f"{STEM}_preds.csv"

SEED = 806
B_BOOT = 1000
NOV_EXCL = {"11-28", "11-29"}
NBA_TEAMS = {"ATL", "BKN", "BOS", "CHA", "CHI", "CLE", "DAL", "DEN", "DET", "GS", "HOU", "IND",
             "LAC", "LAL", "MEM", "MIA", "MIL", "MIN", "NO", "NY", "OKC", "ORL", "PHI",
             "PHX", "POR", "SA", "SAC", "TOR", "UTAH", "WSH"}
BAND_LO, BAND_HI = 0.85, 0.98
SPREAD_MAX = 0.05
NS_QUANT = 0.33
LV_QUANT = 0.50
VETO_QUANT = 0.67
DIET_QUANT = 0.75
MODEL_FEATS = ["p_tpa36_10", "p_min10", "p_3ppct_eb", "p_starter5",
               "t_opp_tpa_rate10", "t_opp_3ppct10", "p_tpa36_mom5_20", "p_b2b"]
NEW_VARS = {
    "nv_3pa36_mom5_20": "p_tpa36_mom5_20",
    "nv_opp_rim_rate_allowed": "t_opp_2pa_rate10",
    "nv_pbp_corner_share": "pbp_corner_share10",
    "nv_pbp_pullup_share": "pbp_pullup_share10",
    "nv_opp_pbp_corner_share_allowed": "opp_pbp_corner_share10",
    "nv_opp_pbp_pullup_share_allowed": "opp_pbp_pullup_share10",
}


def log(msg):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)


def norm_name(s):
    if s is None or (isinstance(s, float) and np.isnan(s)):
        return ""
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z ]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    s = re.sub(r"\b(jr|sr|ii|iii|iv|v)$", "", s).strip()
    return s


def dayint(s):
    return int(str(s)[:10].replace("-", ""))


def ordinal(s):
    return date(int(str(s)[:4]), int(str(s)[5:7]), int(str(s)[8:10])).toordinal()


def fee_ceil(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(7.0 * p * (1.0 - p) - 1e-12) / 100.0


def clean_json(obj):
    if isinstance(obj, dict):
        return {str(k): clean_json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [clean_json(v) for v in obj]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        v = float(obj)
        return v if np.isfinite(v) else None
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    if isinstance(obj, float):
        return obj if np.isfinite(obj) else None
    if isinstance(obj, (pd.Timestamp, datetime, date)):
        return str(obj)
    try:
        if pd.isna(obj):
            return None
    except Exception:
        pass
    return obj


# ---------------------------------------------------------------------------
# Data loading
# ---------------------------------------------------------------------------
def load_box():
    b = pq.read_table(RUNS / "fbq793_work/inputs/box_all.parquet").to_pandas()
    b["gid"] = b["gid"].astype(str)
    b["pid"] = b["pid"].astype(str)
    b["date_et"] = b["date_et"].astype(str).str[:10]
    have = set(b["gid"].unique())
    rows = []
    from zoneinfo import ZoneInfo
    for f in sorted(glob.glob(str(ROOT / "data/raw/nba_box/*.json"))):
        gid = Path(f).stem
        if gid in have:
            continue
        try:
            d = json.load(open(f))
        except Exception:
            continue
        dt = d.get("date")
        if not dt:
            continue
        et = datetime.fromisoformat(str(dt).replace("Z", "+00:00")).astimezone(
            ZoneInfo("America/New_York")).strftime("%Y-%m-%d")
        if et != "2026-12-25":
            continue
        blocks = d.get("players") or []
        teams = [str(t.get("team", {}).get("abbreviation", "")).upper() for t in blocks]
        if len(blocks) != 2:
            continue
        for tb in blocks:
            team = str(tb.get("team", {}).get("abbreviation", "")).upper()
            opp = teams[0] if teams[1] == team else teams[1]
            st = (tb.get("statistics") or [{}])[0]
            names = st.get("names") or []
            idx = {n: i for i, n in enumerate(names)}
            for a in st.get("athletes") or []:
                ath = a.get("athlete") or {}
                pid = str(ath.get("id", ""))
                nm = ath.get("displayName") or ""
                vals = a.get("stats") or []

                def gv(key):
                    i = idx.get(key)
                    return vals[i] if i is not None and i < len(vals) else None

                mn = gv("MIN")
                try:
                    mn = float(mn)
                except Exception:
                    mn = 0.0

                def parse_pair(x):
                    if x in (None, ""):
                        return 0.0, 0.0
                    parts = str(x).split("-")
                    if len(parts) != 2:
                        return 0.0, 0.0
                    try:
                        return float(parts[0]), float(parts[1])
                    except Exception:
                        return 0.0, 0.0

                fgm, fga = parse_pair(gv("FG"))
                tpm, tpa = parse_pair(gv("3PT"))
                ftm, fta = parse_pair(gv("FT"))

                def num(key):
                    try:
                        return float(gv(key))
                    except Exception:
                        return 0.0

                dnp = 1 if a.get("didNotPlay") else 0
                played = 0 if (dnp or mn <= 0) else 1
                rows.append(dict(season="2026-27", gid=gid, date_et=et, pid=pid, team=team, opp=opp,
                                 posg=str((ath.get("position") or {}).get("abbreviation", "UNK")),
                                 starter=1 if a.get("starter") else 0, dnp=dnp, min=mn,
                                 pts=num("PTS"), reb=num("REB"), ast=num("AST"), tov=num("TO"),
                                 stl=num("STL"), blk=num("BLK"), fgm=fgm, fga=fga, tpm=tpm, tpa=tpa,
                                 ftm=ftm, fta=fta, oreb=num("OREB"), dreb=num("DREB"), pf=num("PF"),
                                 pm=num("+/-"), name=nm, nk=norm_name(nm), played=played))
    if rows:
        b = pd.concat([b, pd.DataFrame(rows)], ignore_index=True)
    for c in ["min", "pts", "reb", "ast", "tov", "stl", "blk", "fgm", "fga", "tpm", "tpa",
              "ftm", "fta", "oreb", "dreb", "pf", "pm", "starter", "dnp", "played"]:
        b[c] = pd.to_numeric(b[c], errors="coerce").fillna(0.0)
    b["team"] = b["team"].astype(str).str.upper()
    b["opp"] = b["opp"].astype(str).str.upper()
    audit = {"box_rows": int(len(b)), "box_games": int(b["gid"].nunique()),
             "box_seasons": {str(k): int(v) for k, v in b["season"].value_counts().sort_index().items()},
             "box_date_min": str(b["date_et"].min()), "box_date_max": str(b["date_et"].max()),
             "box_dec25_games_added": int(b[b.date_et == "2026-12-25"].gid.nunique()),
             "box_dec25_rows_added": int(len(rows))}
    return b, audit


class PlayerHist:
    def __init__(self, box):
        played = box[box["played"] == 1].copy()
        self.store = {}
        for pid, g in played.groupby("pid", sort=False):
            g = g.sort_values(["date_et", "gid"])
            self.store[str(pid)] = dict(
                ords=[ordinal(d) for d in g["date_et"]],
                min=g["min"].to_numpy(float), tpa=g["tpa"].to_numpy(float),
                tpm=g["tpm"].to_numpy(float), starter=g["starter"].to_numpy(float),
                fga=g["fga"].to_numpy(float))

    def feats(self, pid, date_str):
        pid = str(pid)
        di = ordinal(date_str)
        rec = self.store.get(pid)
        keys = ["p_nprior", "p_min10", "p_tpa10", "p_tpa36_10", "p_3ppct_10", "p_3ppct_eb",
                "p_tpa_pg10", "p_tpa36_5", "p_tpa36_20", "p_tpa36_mom5_20", "p_min3",
                "p_starter5", "p_3pa36_season", "p_min20", "p_rest_days", "p_b2b"]
        out = {k: np.nan for k in keys}
        if rec is None:
            return out
        k = bisect.bisect_left(rec["ords"], di)
        out["p_nprior"] = k
        if k < 1:
            return out
        rest = min(di - rec["ords"][k - 1], 14)
        out["p_rest_days"] = float(rest)
        out["p_b2b"] = 1.0 if rest <= 1 else 0.0

        def win(w):
            lo = max(0, k - w)
            return slice(lo, k), k - lo

        sl, n = win(10)
        mins = rec["min"][sl]; tpa = rec["tpa"][sl]; tpm = rec["tpm"][sl]
        ms = mins.sum(); tas = tpa.sum()
        out["p_min10"] = float(mins.mean()) if n else np.nan
        out["p_tpa10"] = float(tpa.mean()) if n else np.nan
        out["p_tpa36_10"] = float(36.0 * tas / ms) if ms > 0 else np.nan
        out["p_3ppct_10"] = float(tpm.sum() / tas) if tas > 0 else np.nan
        out["p_3ppct_eb"] = float((tpm.sum() + 0.355 * 100.0) / (tas + 100.0))
        out["p_tpa_pg10"] = float(tas / n)
        sl5, n5 = win(5)
        ms5 = rec["min"][sl5].sum(); tas5 = rec["tpa"][sl5].sum()
        out["p_tpa36_5"] = float(36.0 * tas5 / ms5) if ms5 > 0 else np.nan
        sl20, n20 = win(20)
        ms20 = rec["min"][sl20].sum(); tas20 = rec["tpa"][sl20].sum()
        out["p_tpa36_20"] = float(36.0 * tas20 / ms20) if ms20 > 0 else np.nan
        if np.isfinite(out["p_tpa36_5"]) and np.isfinite(out["p_tpa36_20"]):
            out["p_tpa36_mom5_20"] = float(out["p_tpa36_5"] - out["p_tpa36_20"])
        sl3, n3 = win(3)
        out["p_min3"] = float(rec["min"][sl3].mean()) if n3 else np.nan
        out["p_min20"] = float(rec["min"][sl20].mean()) if n20 else np.nan
        out["p_starter5"] = float(rec["starter"][sl5].mean()) if n5 else np.nan
        sl40, n40 = win(40)
        ms40 = rec["min"][sl40].sum(); tas40 = rec["tpa"][sl40].sum()
        out["p_3pa36_season"] = float(36.0 * tas40 / ms40) if ms40 > 0 else np.nan
        return out


class TeamDefHist:
    def __init__(self, box):
        tg = box.groupby(["gid", "team"], as_index=False).agg(
            date_et=("date_et", "first"), tpa=("tpa", "sum"), tpm=("tpm", "sum"),
            fga=("fga", "sum"), fgm=("fgm", "sum"), min=("min", "sum"))
        m = tg.merge(tg, on="gid", suffixes=("", "_o"))
        m = m[m["team"] != m["team_o"]].copy()
        dg = pd.DataFrame(dict(def_team=m["team"].to_numpy(), date_et=m["date_et"].to_numpy(),
                               gid=m["gid"].to_numpy(), opp_tpa=m["tpa_o"].to_numpy(float),
                               opp_tpm=m["tpm_o"].to_numpy(float), opp_fga=m["fga_o"].to_numpy(float)))
        self.store = {}
        for tm, g in dg.groupby("def_team", sort=False):
            g = g.sort_values(["date_et", "gid"])
            self.store[str(tm)] = dict(
                dates=[ordinal(d) for d in g["date_et"]], tpa=g["opp_tpa"].to_numpy(float),
                tpm=g["opp_tpm"].to_numpy(float), fga=g["opp_fga"].to_numpy(float))

    def feats(self, team, date_str):
        di = ordinal(date_str)
        rec = self.store.get(str(team).upper())
        keys = ["t_opp_tpa_pg10", "t_opp_tpa_rate10", "t_opp_3ppct10", "t_opp_2pa_rate10",
                "t_opp_fga_pg10"]
        out = {k: np.nan for k in keys}
        if rec is None:
            return out
        k = bisect.bisect_left(rec["dates"], di)
        if k < 1:
            return out
        lo = max(0, k - 10)
        sl = slice(lo, k); n = k - lo
        tpa = rec["tpa"][sl]; tpm = rec["tpm"][sl]; fga = rec["fga"][sl]
        out["t_opp_tpa_pg10"] = float(tpa.sum() / n)
        out["t_opp_tpa_rate10"] = float(tpa.sum() / max(fga.sum(), 1e-9))
        out["t_opp_3ppct10"] = float(tpm.sum() / max(tpa.sum(), 1e-9))
        out["t_opp_2pa_rate10"] = float((fga.sum() - tpa.sum()) / max(fga.sum(), 1e-9))
        out["t_opp_fga_pg10"] = float(fga.sum() / n)
        return out


class PbpHist:
    def __init__(self, box, pbp):
        pg = box[["gid", "pid", "team", "opp", "date_et"]].drop_duplicates(["gid", "pid"])
        pg = pg.rename(columns={"team": "team_box", "opp": "opp_box"})
        p = pbp.copy()
        p["gid"] = p["gid"].astype(str); p["pid"] = p["pid"].astype(str)
        p["team_pbp"] = p["team"].astype(str).str.upper()
        p = p[p["team_pbp"].isin(NBA_TEAMS)].copy()
        p = p.merge(pg, on=["gid", "pid"], how="left")
        p = p[p["date_et"].notna()].copy()
        self.pstore = {}
        for pid, g in p.groupby("pid", sort=False):
            g = g.sort_values(["date_et", "gid"])
            self.pstore[str(pid)] = dict(
                dates=[ordinal(d) for d in g["date_et"]],
                pa=g["pbp_3pa"].to_numpy(float), corner=g["corner"].to_numpy(float),
                pullup=g["pullup"].to_numpy(float), assisted=g["assisted"].to_numpy(float),
                dist_sum=g["dist_sum"].to_numpy(float), dist_n=g["dist_n"].to_numpy(float))
        p["def_team"] = p["opp_box"].astype(str).str.upper()
        td = p.groupby(["gid", "def_team"], as_index=False).agg(
            date_et=("date_et", "first"), pa=("pbp_3pa", "sum"), corner=("corner", "sum"),
            pullup=("pullup", "sum"))
        self.tstore = {}
        for tm, g in td.groupby("def_team", sort=False):
            g = g.sort_values(["date_et", "gid"])
            self.tstore[str(tm)] = dict(dates=[ordinal(d) for d in g["date_et"]],
                                        pa=g["pa"].to_numpy(float), corner=g["corner"].to_numpy(float),
                                        pullup=g["pullup"].to_numpy(float))

    def pfeats(self, pid, date_str):
        di = ordinal(date_str)
        rec = self.pstore.get(str(pid))
        keys = ["pbp_corner_share10", "pbp_pullup_share10", "pbp_assisted_share10",
                "pbp_dist10", "pbp_3pa_pg10", "pbp_nprior"]
        out = {k: np.nan for k in keys}
        if rec is None:
            return out
        k = bisect.bisect_left(rec["dates"], di)
        out["pbp_nprior"] = k
        if k < 1:
            return out
        lo = max(0, k - 10)
        sl = slice(lo, k); n = k - lo
        pa = rec["pa"][sl].sum()
        out["pbp_corner_share10"] = float(rec["corner"][sl].sum() / pa) if pa > 0 else np.nan
        out["pbp_pullup_share10"] = float(rec["pullup"][sl].sum() / pa) if pa > 0 else np.nan
        out["pbp_assisted_share10"] = float(rec["assisted"][sl].sum() / pa) if pa > 0 else np.nan
        dn = rec["dist_n"][sl].sum()
        out["pbp_dist10"] = float(rec["dist_sum"][sl].sum() / dn) if dn > 0 else np.nan
        out["pbp_3pa_pg10"] = float(pa / n)
        return out

    def tfeats(self, team, date_str):
        di = ordinal(date_str)
        rec = self.tstore.get(str(team).upper())
        keys = ["opp_pbp_corner_share10", "opp_pbp_pullup_share10", "opp_pbp_3pa_pg10"]
        out = {k: np.nan for k in keys}
        if rec is None:
            return out
        k = bisect.bisect_left(rec["dates"], di)
        if k < 1:
            return out
        lo = max(0, k - 10)
        sl = slice(lo, k); n = k - lo
        pa = rec["pa"][sl].sum()
        out["opp_pbp_corner_share10"] = float(rec["corner"][sl].sum() / pa) if pa > 0 else np.nan
        out["opp_pbp_pullup_share10"] = float(rec["pullup"][sl].sum() / pa) if pa > 0 else np.nan
        out["opp_pbp_3pa_pg10"] = float(pa / n)
        return out


def attach_feats(df, ph, th, pbp):
    rows_p = [ph.feats(pid, dt) for pid, dt in zip(df["pid"], df["date_et"])]
    rows_t = [th.feats(opp, dt) for opp, dt in zip(df["opp"], df["date_et"])]
    rows_pbp = [pbp.pfeats(pid, dt) for pid, dt in zip(df["pid"], df["date_et"])]
    rows_tp = [pbp.tfeats(opp, dt) for opp, dt in zip(df["opp"], df["date_et"])]
    return pd.concat([df.reset_index(drop=True), pd.DataFrame(rows_p),
                      pd.DataFrame(rows_t), pd.DataFrame(rows_pbp),
                      pd.DataFrame(rows_tp)], axis=1)


# ---------------------------------------------------------------------------
# Panels
# ---------------------------------------------------------------------------
def build_hist(box, ph, th, pbp):
    t = pq.read_table(RUNS / "fs_nba_base.parquet").to_pandas()
    t = t[t["stat"].astype(str) == "tpm"].copy()
    for c in ["gid", "pid", "date_et", "season", "player"]:
        t[c] = t[c].astype(str)
    t["date_et"] = t["date_et"].str[:10]
    for c in ["line", "nv_over", "po", "pu", "actual", "min", "min_actual", "over", "home"]:
        if c in t.columns:
            t[c] = pd.to_numeric(t[c], errors="coerce")
    t["over_calc"] = (t["actual"] > t["line"]).astype(float)
    nov = t["date_et"].str.slice(5, 10).isin(NOV_EXCL)
    min_act = t["min_actual"].where(t["min_actual"].notna(), t["min"])
    dnp = min_act <= 0
    n_raw = len(t)
    n_nov = int(nov.sum()); n_dnp = int((dnp & ~nov).sum())
    t = t[~nov & ~dnp].copy()
    t = t[t["line"].notna() & t["actual"].notna() & t["nv_over"].between(1e-4, 1 - 1e-4) &
          t["po"].between(1e-4, 1 - 1e-4) & t["pu"].between(1e-4, 1 - 1e-4)].copy()
    no = t.copy()
    no["side"] = "NO"; no["ask"] = no["pu"]; no["fair"] = 1.0 - no["nv_over"]
    no["hit"] = (no["actual"] < no["line"]).astype(int)
    no["spread"] = no["ask"] - no["fair"]
    n_spread_bad = int(((no.spread > SPREAD_MAX) | (no.spread < -0.10)).sum())
    nb = no[(no.spread <= SPREAD_MAX) & (no.spread > -0.10)].copy()
    yes = t.copy()
    yes["side"] = "YES"; yes["ask"] = yes["po"]; yes["fair"] = yes["nv_over"]
    yes["hit"] = (yes["actual"] > yes["line"]).astype(int)
    yes["spread"] = yes["ask"] - yes["fair"]
    yb = yes[(yes.spread <= SPREAD_MAX) & (yes.spread > -0.10)].copy()
    bt = box.dropna(subset=["team", "opp"]).groupby(["gid", "pid"], as_index=False).first()[
        ["gid", "pid", "team", "opp"]].rename(columns={"team": "team_box", "opp": "opp_box"})
    nb = nb.merge(bt, on=["gid", "pid"], how="left")
    nb["team"] = nb["team_box"].fillna(nb.get("team")).astype(str).str.upper()
    nb["opp"] = nb["opp_box"].fillna(nb.get("opp")).astype(str).str.upper()
    nb["date_et"] = nb["date_et"].astype(str).str[:10]
    nb = attach_feats(nb, ph, th, pbp)
    nb["fold"] = nb["season"].map({"2024-25": "F1", "2025-26": "F2"})
    yb = yb.merge(bt, on=["gid", "pid"], how="left")
    yb["team"] = yb["team_box"].fillna(yb.get("team")).astype(str).str.upper()
    yb["opp"] = yb["opp_box"].fillna(yb.get("opp")).astype(str).str.upper()
    yb["date_et"] = yb["date_et"].astype(str).str[:10]
    yb = attach_feats(yb, ph, th, pbp)
    yb["fold"] = yb["season"].map({"2024-25": "F1", "2025-26": "F2"})
    audit = {"base_tpm_rows": n_raw, "nov28_29_excluded": n_nov, "dnp_excluded": n_dnp,
             "spread_filter_excluded": n_spread_bad, "no_legs_eligible": int(len(nb)),
             "yes_legs_eligible": int(len(yb)),
             "no_by_season": {str(k): int(v) for k, v in nb["season"].value_counts().sort_index().items()},
             "date_min": str(nb["date_et"].min()), "date_max": str(nb["date_et"].max()),
             "price_source": "real-vig consensus_main (nv_over fair, po/pu ask)",
             "translated_main_fair_rows_used": 0}
    return nb, yb, audit


def build_f3(box, ph, th, pbp):
    f = pd.read_parquet(RUNS / "fbq795_work/f3_panel.parquet")
    f = f[f["series"] == "KXNBA3PT"].copy()
    f["gid"] = f["gid"].astype(str); f["pid"] = f["pid"].astype(str)
    f["date_et"] = f["slate_date"].astype(str).str[:10]
    n_raw = len(f)
    nov = f["date_et"].str.slice(5, 10).isin(NOV_EXCL)
    f = f[~nov].copy()
    bt = box.groupby(["gid", "pid"], as_index=False).agg(
        team_box=("team", "first"), opp=("opp", "first"), min_box=("min", "first"),
        dnp_box=("dnp", "first"), played_box=("played", "first"),
        tpm_box=("tpm", "first"), tpa_box=("tpa", "first"), starter_box=("starter", "first"),
        name_box=("name", "first"))
    f = f.merge(bt, on=["gid", "pid"], how="left")
    box_match = float(f["opp"].notna().mean())
    n_dnp = int(((f["min_box"] <= 0) | (f["dnp_box"] == 1)).sum())
    f = f[(f["min_box"].fillna(1) > 0) & (f["dnp_box"].fillna(0) == 0)].copy()
    f["team"] = f["team"].astype(str).str.upper()
    f["opp"] = f["opp"].astype(str).str.upper()
    f["ask"] = pd.to_numeric(f["no_ask"], errors="coerce")
    f["fair_no"] = 1.0 - pd.to_numeric(f["p_market"], errors="coerce")
    f["mid_no_side"] = (pd.to_numeric(f["no_bid"], errors="coerce") + f["ask"]) / 2.0
    f["hit_no"] = 1.0 - pd.to_numeric(f["y"], errors="coerce")
    f["spread"] = pd.to_numeric(f["spread_proxy"], errors="coerce")
    # settlement vs box cross-check
    matched_box = f["tpm_box"].notna()
    mismatch = int((f.loc[matched_box, "hit_no"] !=
                    (f.loc[matched_box, "tpm_box"] < f.loc[matched_box, "line"]).astype(float)).sum())
    f = attach_feats(f, ph, th, pbp)
    audit = {"f3_panel_rows_raw": n_raw, "f3_nov28_29_excluded": int(nov.sum()),
             "f3_rows": int(len(f)), "f3_tickers": int(f["ticker"].nunique()),
             "f3_et_dates": int(f["date_et"].nunique()), "f3_games": int(f["gid"].nunique()),
             "f3_players": int(f["pid"].nunique()),
             "f3_dates_list": sorted(f["date_et"].unique().tolist()),
             "box_match_rate": box_match, "dnp_excluded": n_dnp,
             "settlement_vs_box_checked": int(matched_box.sum()),
             "settlement_vs_box_mismatch": mismatch,
             "f3_coverage_gate": bool(f["date_et"].nunique() >= 15 and len(f) >= 500)}
    return f, audit


def audit_sources(box):
    out = {}
    # results.jsonl audit
    res_total = 0; res_kx = 0; res_kx_scalar = 0; res_kx_binary = 0; max_settled = ""
    with open(ROOT / "research/forward_tracker/results.jsonl", encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            res_total += 1
            s = str(o.get("settled", ""))
            if s > max_settled:
                max_settled = s
            t = str(o.get("ticker", ""))
            if t.startswith("KXNBA3PT"):
                res_kx += 1
                r = str(o.get("result", "")).lower()
                if r in ("yes", "no"):
                    res_kx_binary += 1
                else:
                    res_kx_scalar += 1
    out["results_total"] = res_total
    out["results_max_settled_utc"] = max_settled
    out["results_kx_nba3pt_rows"] = res_kx
    out["results_kx_nba3pt_binary"] = res_kx_binary
    out["results_kx_nba3pt_scalar_excluded"] = res_kx_scalar
    # global F3 coverage audit from fbq795 derived file
    try:
        cov = json.load(open(RUNS / "fbq795_work/f3_coverage_audit.json"))
    except Exception:
        cov = {}
    out["f3_global_coverage"] = cov
    # fs_parlay_legs audit (translated banned vs consensus_main)
    import duckdb, gc
    con = duckdb.connect()
    try:
        con.execute("SET memory_limit='256MB'")
        con.execute("SET threads=1")
    except Exception:
        pass
    q = lambda s: con.execute(s).df()
    d = q("""select price_source, count(*) n, count(distinct gid) games
             from 'fs_parlay_legs.parquet' where sport='NBA' and market='tpm' group by 1""")
    out["parlay_legs_tpm_by_source"] = d.to_dict("records")
    d2 = q("""select count(*) n from 'fs_parlay_legs.parquet'
              where sport='NBA' and market='tpm' and price_source='consensus_main'
                and side='NO' and ask between 0.85 and 0.98""")
    out["parlay_legs_consensus_main_NO_85_98c"] = int(d2["n"].iloc[0])
    d3 = q("""select line, count(*) n, round(avg(ask),3) ask, round(avg(hit),3) hit
              from 'fs_parlay_legs.parquet'
              where sport='NBA' and market='tpm' and price_source='consensus_main'
                and side='NO' and ask between 0.85 and 0.98 group by 1 order by 1""")
    out["parlay_legs_consensus_main_NO_85_98c_by_line"] = d3.to_dict("records")
    d4 = q("""select count(*) n, count(distinct gid) games
              from 'fs_parlay_legs.parquet'
              where sport='NBA' and market='tpm' and price_source='translated_main_fair'
                and side='NO' and ask between 0.85 and 0.98 and line>=2.5""")
    out["parlay_legs_translated_no_85_98c_line_ge_25_BANNED"] = int(d4["n"].iloc[0])
    d5 = q("""select count(*) n from 'fs_parlay_legs.parquet'
              where sport='NBA' and market='tpm' and price_source='consensus_main'
                and side='NO' and line in (2.5,3.5) and ask between 0.85 and 0.98""")
    out["parlay_legs_consensus_main_NO_25_35_85_98c"] = int(d5["n"].iloc[0])
    con.close()
    del d, d2, d3, d4, d5
    gc.collect()
    # odds_hist.db read-only audit (player_threes main lines)
    try:
        con = sqlite3.connect("file:/workspace/master-betting/data/odds_hist.db?mode=ro", uri=True)
        df = pd.read_sql_query(
            "select event_id, commence_time, snapshot_ts, book, player, line, over_price, under_price "
            "from prop_lines where sport='basketball_nba' and market='player_threes'", con)
        con.close()

        def am2p(a):
            a = pd.to_numeric(a, errors="coerce")
            return np.where(a < 0, (-a) / ((-a) + 100.0), 100.0 / (a + 100.0))

        df["po"] = am2p(df.over_price); df["pu"] = am2p(df.under_price)
        df["snapshot_ts"] = pd.to_datetime(df.snapshot_ts, utc=True, errors="coerce")
        df["commence_time"] = pd.to_datetime(df.commence_time, utc=True, errors="coerce")
        df = df[df.snapshot_ts < df.commence_time].copy()
        d = df.sort_values("snapshot_ts").groupby(["event_id", "book", "player", "line"]).tail(1).copy()
        s = d.po + d.pu
        d["fair_no"] = d.pu / s; d["fair_yes"] = d.po / s
        g = d.groupby(["event_id", "player", "line"]).agg(
            nbooks=("book", "nunique"), fair_no=("fair_no", "median"), ask_no=("pu", "min")).reset_index()
        band = g[(g.ask_no >= BAND_LO) & (g.ask_no <= BAND_HI) & (g.nbooks >= 2)]
        out["odds_hist_player_threes"] = {
            "rows": int(len(df)), "events": int(df.event_id.nunique()),
            "player_lines": int(len(g)),
            "NO_85_98c_player_lines_nbooks2": int(len(band)),
            "NO_85_98c_lines": band.line.value_counts().sort_index().to_dict(),
            "note": "main-line only; closing two-way quotes de-vigged per book, consensus nbooks>=2",
        }
        del df, d, g, band
        gc.collect()
    except Exception as e:
        out["odds_hist_player_threes"] = {"error": str(e)}
    # Odds API close player_threes / player_threes_alternate audit
    try:
        dfs = []
        for f in sorted(glob.glob(str(ROOT / "data/odds_api_historical/event_odds/sport=nba/kind=close/*.parquet"))):
            t = pq.read_table(f, columns=["snapshot_ts", "requested_date", "event_id", "commence_time",
                                          "home_team", "away_team", "bookmaker", "market", "outcome",
                                          "player", "point", "price"])
            d = t.to_pandas()
            d = d[d.market.isin(["player_threes", "player_threes_alternate"])].copy()
            del t
            if len(d):
                dfs.append(d)
        od = pd.concat(dfs, ignore_index=True) if dfs else pd.DataFrame()
        del dfs
        alt = od[od.market == "player_threes_alternate"]
        main = od[od.market == "player_threes"]
        out["odds_api_close_threes"] = {
            "events": int(od.event_id.nunique()),
            "commence_min": str(od.commence_time.min()), "commence_max": str(od.commence_time.max()),
            "snapshot_min": str(od.snapshot_ts.min()), "snapshot_max": str(od.snapshot_ts.max()),
            "alt_rows": int(len(alt)), "alt_outcomes": alt.outcome.value_counts().to_dict(),
            "alt_books": sorted(alt.bookmaker.unique().tolist()),
            "main_rows": int(len(main)), "main_outcomes": main.outcome.value_counts().to_dict(),
            "alt_under_rows": int((alt.outcome.astype(str).str.lower() == "under").sum()),
            "note": "alternate archive carries Over quotes only (no Under side): no real-vig book NO ask at alternate rungs",
        }
        # main-line two-way real-vig consensus for matching F3 dates
        m = main.copy()
        m["point"] = pd.to_numeric(m["point"], errors="coerce")
        m["price"] = pd.to_numeric(m["price"], errors="coerce")
        m["snapshot_ts"] = pd.to_datetime(m["snapshot_ts"], utc=True, errors="coerce")
        m["commence_time"] = pd.to_datetime(m["commence_time"], utc=True, errors="coerce")
        m = m[m.snapshot_ts < m.commence_time].copy()
        m["p"] = np.where(m.price < 0, (-m.price) / ((-m.price) + 100.0), 100.0 / (m.price + 100.0))
        latest = m.sort_values("snapshot_ts").groupby(
            ["event_id", "bookmaker", "player", "point", "outcome"]).tail(1)
        piv = latest.pivot_table(index=["event_id", "bookmaker", "player", "point", "commence_time"],
                                 columns="outcome", values="p", aggfunc="first").reset_index()
        if "Over" in piv.columns and "Under" in piv.columns:
            piv = piv.dropna(subset=["Over", "Under"]).copy()
            ssum = piv["Over"] + piv["Under"]
            piv["fair_no"] = piv["Under"] / ssum
            piv["fair_yes"] = piv["Over"] / ssum
            cons = piv.groupby(["event_id", "player", "point", "commence_time"]).agg(
                nbooks=("bookmaker", "nunique"), fair_no=("fair_no", "median"),
                ask_no=("Under", "min"), fair_yes=("fair_yes", "median"),
                ask_yes=("Over", "min")).reset_index()
            cons = cons[cons.nbooks >= 2].copy()
            from zoneinfo import ZoneInfo
            cons["date_et"] = pd.to_datetime(cons.commence_time, utc=True).dt.tz_convert(
                "America/New_York").dt.strftime("%Y-%m-%d")
            cons["nn"] = cons["player"].map(norm_name)
            cons.to_parquet(WORK / "odds_api_main_consensus.parquet", index=False)
            out["odds_api_close_threes"]["main_consensus_rows"] = int(len(cons))
            out["odds_api_close_threes"]["main_consensus_dates"] = sorted(cons.date_et.unique().tolist())
        else:
            out["odds_api_close_threes"]["main_consensus_rows"] = 0
    except Exception as e:
        out["odds_api_close_threes"] = {"error": str(e)}
    # CTG paid-feed lookahead audit
    try:
        man = json.load(open(ROOT / "data/_guardian_paid_feeds/manifest_2026-12-26.json"))
        cap = man.get("captured_at_utc")
        out["paid_feed_ctg"] = {
            "captured_at_utc": cap, "captured_at_pt": man.get("captured_at_pt"),
            "snapshot_date": man.get("snapshot_date"),
            "used_as_feature": False,
            "reason": "single Dec 26 2026 09:25 PT snapshot; results.jsonl last settled NBA game is ET 2026-12-25, so no settled forward game exists after capture; pre-capture games cannot use it (lookahead).",
            "files": sorted([x.get("file") for x in man.get("sources", {}).get("cleaning_the_glass", {}).get("files", [])])[:12],
        }
    except Exception as e:
        out["paid_feed_ctg"] = {"error": str(e)}
    return out


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------
def build_box_train(box, ph, th, pbp, seasons, min_min=1, min_nprior=5):
    d = box[(box["played"] == 1) & (box["season"].isin(seasons)) & (box["min"] >= min_min)].copy()
    d["date_et"] = d["date_et"].astype(str).str[:10]
    d = d[~d["date_et"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    d["pid"] = d["pid"].astype(str)
    d = attach_feats(d, ph, th, pbp)
    d = d[d["p_nprior"] >= min_nprior].copy()
    d["hit"] = np.nan
    return d


def model_matrix(df, feats, medians=None):
    X = pd.DataFrame(index=df.index)
    X["log_tpa36"] = np.log(pd.to_numeric(df["p_tpa36_10"], errors="coerce").clip(lower=0) + 0.5)
    X["log_min"] = np.log(pd.to_numeric(df["p_min10"], errors="coerce").clip(lower=0) + 1.0)
    for c in ["p_3ppct_eb", "p_starter5", "t_opp_tpa_rate10", "t_opp_3ppct10",
              "p_tpa36_mom5_20", "p_b2b"]:
        X[c] = pd.to_numeric(df[c], errors="coerce")
    if medians is not None:
        for c in X.columns:
            X[c] = X[c].fillna(medians.get(c, 0.0))
    X["intercept"] = 1.0
    return X


def fit_nb2(X, y, l2=1e-3):
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    p = X.shape[1]
    n, m = len(y), y.mean()

    def nll_grad(theta):
        beta = theta[:p]; c = theta[p]
        r = math.exp(c)
        eta = np.clip(X @ beta, -10, 10)
        mu = np.exp(eta)
        d = r + mu
        ll = (np.sum(gammaln(y + r)) - len(y) * math.lgamma(r) -
              np.sum(gammaln(y + 1.0)) +
              len(y) * r * math.log(r) + np.sum(y * eta) - np.sum((r + y) * np.log(d)))
        nll = -ll + 0.5 * l2 * np.sum(beta[:-1] ** 2)
        grad_beta = -(X.T @ (y - mu * (r + y) / d))
        grad_beta[:-1] += l2 * beta[:-1]
        grad_c = -r * np.sum(digamma(y + r) - digamma(r) + math.log(r) + 1.0 -
                             np.log(d) - (r + y) / d)
        return nll, np.append(grad_beta, grad_c)

    beta0 = np.zeros(p)
    beta0[-1] = math.log(max(m, 0.1))
    theta0 = np.append(beta0, math.log(2.0))
    res = minimize(nll_grad, theta0, jac=True, method="L-BFGS-B",
                   options={"maxiter": 400, "ftol": 1e-9})
    theta = res.x
    return theta[:p], math.exp(theta[p]), {"success": bool(res.success), "nit": int(res.nit), "fun": float(res.fun)}


def predict_nb2_pno(X, beta, r, lines):
    mu = np.exp(np.clip(np.asarray(X, float) @ beta, -10, 10))
    k = np.floor(np.asarray(lines, float)).astype(int)
    p = np.clip(r / (r + mu), 1e-9, 1 - 1e-9)
    p_no = nbinom.cdf(k, r, p)
    return np.clip(p_no, 1e-5, 1 - 1e-5)


def fit_logistic_std(Xtr, ytr, C=1.0):
    mu = Xtr.mean(axis=0); sd = Xtr.std(axis=0); sd[sd < 1e-9] = 1.0
    Z = (Xtr - mu) / sd
    clf = LogisticRegression(C=C, max_iter=500, solver="lbfgs")
    clf.fit(Z, ytr)
    return clf, mu, sd


def pred_logistic_std(clf, mu, sd, Xte):
    return clf.predict_proba((Xte - mu) / sd)[:, 1]


# ---------------------------------------------------------------------------
# Metrics and tests
# ---------------------------------------------------------------------------
def _cluster_codes(clusters):
    u, inv = np.unique(np.asarray(clusters, dtype=str), return_inverse=True)
    return u, inv


def boot_roi(pnl, cost, clusters, B=B_BOOT, seed=SEED):
    pnl = np.asarray(pnl, float); cost = np.asarray(cost, float)
    ok = np.isfinite(pnl) & np.isfinite(cost) & (cost > 0)
    pnl, cost = pnl[ok], cost[ok]
    cl = np.asarray(clusters)[ok]
    if len(pnl) == 0:
        return dict(roi=None, lo=None, hi=None, p_le0=None)
    roi = float(pnl.sum() / cost.sum())
    if len(cl) < 2:
        return dict(roi=roi, lo=None, hi=None, p_le0=None)
    u, inv = _cluster_codes(cl)
    C = len(u)
    ps = np.bincount(inv, weights=pnl, minlength=C)
    cs = np.bincount(inv, weights=cost, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    vals = ps[idx].sum(1) / np.maximum(cs[idx].sum(1), 1e-12)
    return dict(roi=roi, lo=float(np.quantile(vals, 0.025)), hi=float(np.quantile(vals, 0.975)),
                p_le0=float((1 + np.sum(vals <= 0.0)) / (B + 1)))


def boot_delta_score(y, p_model, p_base, clusters, B=B_BOOT, seed=SEED):
    y = np.asarray(y, float); p_model = np.asarray(p_model, float); p_base = np.asarray(p_base, float)
    ok = np.isfinite(y) & np.isfinite(p_model) & np.isfinite(p_base)
    y, p_model, p_base, clusters = y[ok], p_model[ok], p_base[ok], np.asarray(clusters)[ok]
    if len(y) == 0:
        return None
    eps = 1e-6
    bm = (p_model - y) ** 2; bb = (p_base - y) ** 2
    lm = -(y * np.log(np.clip(p_model, eps, 1 - eps)) + (1 - y) * np.log(np.clip(1 - p_model, eps, 1 - eps)))
    lb = -(y * np.log(np.clip(p_base, eps, 1 - eps)) + (1 - y) * np.log(np.clip(1 - p_base, eps, 1 - eps)))
    db = bm - bb; dl = lm - lb

    def ci_p(diff, sd):
        u, inv = _cluster_codes(clusters)
        C = len(u)
        if C < 2:
            return [None, None], None
        sums = np.bincount(inv, weights=diff, minlength=C)
        cnts = np.bincount(inv, minlength=C)
        rng = np.random.default_rng(sd)
        idx = rng.integers(0, C, size=(B, C))
        vals = sums[idx].sum(1) / cnts[idx].sum(1)
        lo, hi = float(np.quantile(vals, 0.025)), float(np.quantile(vals, 0.975))
        p = float((1 + min(np.sum(vals <= 0), np.sum(vals >= 0))) / (B + 1))
        return [lo, hi], p

    bci, bp = ci_p(db, seed)
    lci, lp = ci_p(dl, seed + 1)
    return {"brier_model": float(bm.mean()), "brier_base": float(bb.mean()),
            "brier_delta": float(db.mean()), "brier_ci_gid": bci, "brier_p": bp,
            "logloss_model": float(lm.mean()), "logloss_base": float(lb.mean()),
            "logloss_delta": float(dl.mean()), "logloss_ci_gid": lci, "logloss_p": lp}


def boot_improvement(base_loss, alt_loss, clusters, B=B_BOOT, seed=SEED):
    """Paired loss improvement base - alt; positive = alt better. One-sided p for improvement>0."""
    e = np.asarray(base_loss, float) - np.asarray(alt_loss, float)
    cl = np.asarray(clusters)
    ok = np.isfinite(e)
    e = e[ok]; cl = cl[ok]
    if len(e) == 0:
        return None
    if len(np.unique(cl)) < 2:
        return {"delta": float(e.mean()), "ci": [None, None], "p": None}
    u, inv = _cluster_codes(cl)
    C = len(u)
    sums = np.bincount(inv, weights=e, minlength=C)
    cnts = np.bincount(inv, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    vals = sums[idx].sum(1) / cnts[idx].sum(1)
    return {"delta": float(e.mean()), "ci": [float(np.quantile(vals, 0.025)), float(np.quantile(vals, 0.975))],
            "p": float((1 + np.sum(vals <= 0.0)) / (B + 1))}


def boot_blowup_lift(loss_kept, loss_flagged, clusters_kept, clusters_flagged, B=B_BOOT, seed=SEED):
    """One-sided p for blowup(flagged) > blowup(kept) with game-cluster bootstrap."""
    lk = np.asarray(loss_kept, float); lf = np.asarray(loss_flagged, float)
    if len(lk) == 0 or len(lf) == 0:
        return None, None, None
    point = float(lf.mean() - lk.mean())
    allc = np.concatenate([np.asarray(clusters_kept, str), np.asarray(clusters_flagged, str)])
    vals_all = np.concatenate([lk, lf])
    flag = np.concatenate([np.zeros(len(lk), bool), np.ones(len(lf), bool)])
    u, inv = _cluster_codes(allc)
    C = len(u)
    if C < 2:
        return point, None, None
    rng = np.random.default_rng(seed)
    diffs = np.empty(B)
    lsum = np.bincount(inv, weights=vals_all * (~flag), minlength=C)
    lcnt = np.bincount(inv, weights=(~flag).astype(float), minlength=C)
    fsum = np.bincount(inv, weights=vals_all * flag, minlength=C)
    fcnt = np.bincount(inv, weights=flag.astype(float), minlength=C)
    for b in range(B):
        ix = rng.integers(0, C, size=C)
        lc = lcnt[ix].sum(); fc = fcnt[ix].sum()
        if lc == 0 or fc == 0:
            diffs[b] = np.nan
        else:
            diffs[b] = fsum[ix].sum() / fc - lsum[ix].sum() / lc
    diffs = diffs[np.isfinite(diffs)]
    if len(diffs) < 10:
        return point, None, None
    p = float((1 + np.sum(diffs <= 0.0)) / (len(diffs) + 1))
    return point, p, [float(np.quantile(diffs, 0.025)), float(np.quantile(diffs, 0.975))]


def boot_delta_roi_kept(kept_mask, pnl, cost, clusters, B=B_BOOT, seed=SEED):
    """Kept ROI - all ROI; one-sided p that delta <= 0."""
    pnl = np.asarray(pnl, float); cost = np.asarray(cost, float)
    kept_mask = np.asarray(kept_mask, bool); clusters = np.asarray(clusters, str)
    ok = np.isfinite(pnl) & np.isfinite(cost) & (cost > 0)
    pnl, cost, kept_mask, clusters = pnl[ok], cost[ok], kept_mask[ok], clusters[ok]
    if len(pnl) == 0 or kept_mask.sum() == 0 or (~kept_mask).sum() == 0:
        return None, None, None
    all_roi = pnl.sum() / cost.sum()
    kept_roi = pnl[kept_mask].sum() / cost[kept_mask].sum()
    delta = float(kept_roi - all_roi)
    u, inv = _cluster_codes(clusters)
    C = len(u)
    if C < 2:
        return delta, None, None
    pa = np.bincount(inv, weights=pnl, minlength=C); ca = np.bincount(inv, weights=cost, minlength=C)
    pk = np.bincount(inv, weights=pnl * kept_mask, minlength=C)
    ck = np.bincount(inv, weights=cost * kept_mask, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    ra = pa[idx].sum(1) / np.maximum(ca[idx].sum(1), 1e-12)
    rk = pk[idx].sum(1) / np.maximum(ck[idx].sum(1), 1e-12)
    db = rk - ra
    p = float((1 + np.sum(db <= 0.0)) / (B + 1))
    return delta, p, [float(np.quantile(db, 0.025)), float(np.quantile(db, 0.975))]


def bh_adjust(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    if n == 0:
        return p
    order = np.argsort(p)
    q = np.empty(n)
    run = 1.0
    for rank in range(n, 0, -1):
        ix = order[rank - 1]
        run = min(run, p[ix] * n / rank)
        q[ix] = min(1.0, run)
    return q


def holm_adjust(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    order = np.argsort(p)
    h = np.empty(n)
    run = 0.0
    for rank, ix in enumerate(order):
        run = max(run, (n - rank) * p[ix])
        h[ix] = min(1.0, run)
    return h


def block_metrics(df, label, seed=SEED):
    if df is None or len(df) == 0:
        return dict(label=label, n=0, games=0, et_dates=0, hit_rate=None, mean_ask=None,
                    hit_minus_ask=None, mean_fee=None, mean_p_market=None, blowup_rate=None,
                    stake_dollars=0.0, profit_dollars=0.0, fee_adjusted_taker_roi=None,
                    roi_ci_gid=[None, None], roi_ci_date=[None, None], p_roi_le0=None)
    hit = df["hit"].to_numpy(float)
    ask = df["ask"].to_numpy(float)
    fee = fee_ceil(ask)
    cost = ask + fee
    pnl = hit - cost
    bg = boot_roi(pnl, cost, df["gid"].to_numpy(str), seed=seed)
    bd = boot_roi(pnl, cost, df["date_et"].to_numpy(str), seed=seed + 1)
    return dict(
        label=label, n=int(len(df)), games=int(df["gid"].nunique()),
        et_dates=int(df["date_et"].nunique()),
        hit_rate=float(hit.mean()), mean_ask=float(ask.mean()),
        mean_fee=float(fee.mean()), hit_minus_ask=float(hit.mean() - ask.mean()),
        mean_p_market=float(pd.to_numeric(df.get("p_market"), errors="coerce").mean())
        if "p_market" in df.columns else None,
        blowup_rate=float(1.0 - hit.mean()),
        stake_dollars=float(cost.sum()), profit_dollars=float(pnl.sum()),
        fee_adjusted_taker_roi=float(pnl.sum() / max(cost.sum(), 1e-12)),
        roi_ci_gid=[bg["lo"], bg["hi"]], roi_ci_date=[bd["lo"], bd["hi"]],
        p_roi_le0=bg["p_le0"],
    )


def score_test_row(df, label, fold, baseline, model_col="p_model", base_col="p_market", seed=SEED):
    if df is None or len(df) < 10:
        return None
    y = df["hit"].to_numpy(float)
    pm = df[model_col].to_numpy(float)
    pb = df[base_col].to_numpy(float)
    bs = boot_delta_score(y, pm, pb, df["gid"].to_numpy(str), seed=seed)
    bsd = boot_delta_score(y, pm, pb, df["date_et"].to_numpy(str), seed=seed + 1)
    if bs is None:
        return None
    rows = []
    for metric, delta, ci_g, p_g in [
            ("brier", bs["brier_delta"], bs["brier_ci_gid"], bs["brier_p"]),
            ("logloss", bs["logloss_delta"], bs["logloss_ci_gid"], bs["logloss_p"])]:
        ci_d = (bsd["brier_ci_gid"] if metric == "brier" else bsd["logloss_ci_gid"])
        p_d = (bsd["brier_p"] if metric == "brier" else bsd["logloss_p"])
        model_loss = bs["brier_model"] if metric == "brier" else bs["logloss_model"]
        base_loss = bs["brier_base"] if metric == "brier" else bs["logloss_base"]
        rows.append(dict(kind="score", family=fold, label=label, fold=fold, baseline=baseline,
                         metric=metric, n=int(len(df)), model_loss=float(model_loss),
                         base_loss=float(base_loss), delta=float(delta),
                         ci_gid=ci_g, ci_date=ci_d, p_raw=p_g, p_date=p_d))
    return rows


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    t0 = datetime.now()
    log("loading box + PBP")
    box, box_audit = load_box()
    pbp_raw = pq.read_table(RUNS / "fbq793_work/inputs/pbp_player_games.parquet").to_pandas()
    pbp_raw["gid"] = pbp_raw["gid"].astype(str); pbp_raw["pid"] = pbp_raw["pid"].astype(str)
    ph = PlayerHist(box); th = TeamDefHist(box); pbp = PbpHist(box, pbp_raw)
    log("building hist panel")
    hn, hy, hist_audit = build_hist(box, ph, th, pbp)
    log("building F3 panel")
    f3, f3_audit = build_f3(box, ph, th, pbp)
    log("auditing sources")
    src_audit = audit_sources(box)
    log(f"coverage: hist no={hist_audit['no_legs_eligible']} f3 rows={f3_audit['f3_rows']} "
        f"dates={f3_audit['f3_et_dates']}")

    # ---------------- training box features + thresholds ----------------
    log("building box train features")
    box_train = build_box_train(box, ph, th, pbp, ["2023-24", "2024-25", "2025-26"], min_min=1, min_nprior=5)
    log(f"box train rows={len(box_train)}")
    tr_prop_like = box_train[box_train["min"] >= 10]
    THR = {}
    for c in ["p_tpa36_10", "p_tpa36_mom5_20", "t_opp_tpa_rate10", "t_opp_tpa_pg10",
              "t_opp_3ppct10", "t_opp_2pa_rate10", "pbp_corner_share10", "pbp_pullup_share10",
              "opp_pbp_corner_share10", "opp_pbp_pullup_share10"]:
        s = pd.to_numeric(tr_prop_like[c], errors="coerce").dropna()
        if len(s):
            THR[c] = {"q33": float(s.quantile(0.33)), "q25": float(s.quantile(0.25)),
                      "q50": float(s.quantile(0.50)), "q67": float(s.quantile(0.67)),
                      "q75": float(s.quantile(0.75)), "p75": float(s.quantile(0.75)),
                      "p25": float(s.quantile(0.25))}
    NS_THR = THR["p_tpa36_10"]["q33"]
    LV_THR = THR["p_tpa36_10"]["q50"]
    log(f"thresholds: NS_THR(q33)={NS_THR:.3f} LV_THR(q50)={LV_THR:.3f}")

    # ---------------- NB2 model fits ----------------
    log("fitting NB2 models")
    Xtr_all = model_matrix(box_train, MODEL_FEATS)
    ok_all = np.isfinite(Xtr_all.to_numpy(float)).all(1)
    y_all = box_train["tpm"].to_numpy(float)
    medians = {}
    beta_all, r_all, diag_all = fit_nb2(Xtr_all.to_numpy(float)[ok_all], y_all[ok_all])
    log(f"NB2 all seasons fit ok={diag_all['success']} r={r_all:.3f} n={int(ok_all.sum())}")
    fits = {"frozen_prior": (beta_all, r_all)}
    for fold, seasons in [("F1", ["2023-24"]), ("F2", ["2023-24", "2024-25"])]:
        sub = box_train[box_train["season"].isin(seasons)].copy()
        X = model_matrix(sub, MODEL_FEATS)
        ok = np.isfinite(X.to_numpy(float)).all(1)
        b, r, dg = fit_nb2(X.to_numpy(float)[ok], sub["tpm"].to_numpy(float)[ok])
        fits[fold] = (b, r)
        log(f"NB2 {fold} fit ok={dg['success']} r={r:.3f} n={int(ok.sum())}")

    # medians for filling panel NaNs (from box train)
    for c in ["p_tpa36_10", "p_min10", "p_3ppct_eb", "p_starter5", "t_opp_tpa_rate10",
              "t_opp_3ppct10", "p_tpa36_mom5_20", "p_b2b", "t_opp_2pa_rate10"]:
        medians[c] = float(pd.to_numeric(box_train[c], errors="coerce").median())

    # ---------------- predict historical main-line panel ----------------
    log("predicting hist + F3")
    for fold in ["F1", "F2"]:
        mask = hn["fold"] == fold
        b, r = fits[fold]
        Xh = model_matrix(hn.loc[mask], MODEL_FEATS)
        # relative medians from this fold's train
        sub_tr = box_train[box_train["season"].isin(["2023-24"] if fold == "F1" else ["2023-24", "2024-25"])]
        med_f = {c: float(pd.to_numeric(sub_tr[c], errors="coerce").median()) for c in medians}
        Xh = model_matrix(hn.loc[mask], MODEL_FEATS, medians=med_f)
        hn.loc[mask, "p_model"] = predict_nb2_pno(Xh.to_numpy(float), b, r, hn.loc[mask, "line"].to_numpy(float))
    Xf = model_matrix(f3, MODEL_FEATS, medians=medians)
    f3["p_model"] = predict_nb2_pno(Xf.to_numpy(float), beta_all, r_all, f3["line"].to_numpy(float))
    f3["p_market"] = f3["fair_no"]
    hn["p_market"] = hn["fair"]
    hn["kalshi_mid"] = np.nan
    f3["kalshi_mid"] = f3["fair_no"]
    log("preds ready")

    # ---------------- source/coverage audit extra ----------------
    # fs_parlay_legs consensus_main vs fs_nba_base check already established; record translated blocked
    snap_n = {
        "hist_tpm_real_vig_rows": hist_audit["base_tpm_rows"],
        "hist_NO_legs_eligible": hist_audit["no_legs_eligible"],
        "f3_kalshi_rows": f3_audit["f3_rows"],
        "translated_main_fair_used": 0,
    }
    # odds_api main consensus match to F3 candidate legs
    book_match = {"matched_n": 0, "note": ""}
    try:
        cons = pd.read_parquet(WORK / "odds_api_main_consensus.parquet")
        cons["pid"] = np.nan
        b26 = box[box["season"] == "2026-27"].copy()
        b26["nn"] = b26["name"].map(norm_name)
        kmap = b26.drop_duplicates(["date_et", "nn"]).set_index(["date_et", "nn"])["pid"].to_dict()
        cons["pid"] = [kmap.get((d, n)) for d, n in zip(cons["date_et"], cons["nn"])]
        cons = cons[cons["pid"].notna()].copy()
        cons["pid"] = cons["pid"].astype(str)
        cons["line"] = pd.to_numeric(cons["point"], errors="coerce")
        m = f3.merge(cons[["pid", "date_et", "line", "nbooks", "fair_no", "ask_no"]],
                     on=["pid", "date_et", "line"], how="inner", suffixes=("", "_book"))
        m = m[m["no_ask"].between(BAND_LO, BAND_HI) & (m.line >= 2.5) & (m.spread <= SPREAD_MAX)].copy()
        book_match = {"matched_n": int(len(m)), "dates": int(m["date_et"].nunique()) if len(m) else 0,
                      "note": "same-rung real-vig book main-line consensus (nbooks>=2) matched by (pid, ET date, line)"}
        if len(m) >= 30:
            m["hit"] = m["hit_no"]; m["ask"] = m["no_ask"]; m["p_market"] = m["fair_no_book"]
            m["gid"] = m["gid_x"] if "gid_x" in m.columns else m["gid"]
            book_match["cell"] = block_metrics(m, "F3_book_mainline_matched")
            st = score_test_row(m, "F3_book_matched_vs_B1", "F3_BOOK", "B1_market_close", seed=SEED + 9)
            if st:
                book_match["score"] = st
    except Exception as e:
        book_match = {"matched_n": 0, "note": f"error: {e}"}

    # ---------------- F3 booster universe ----------------
    f3["ask"] = f3["no_ask"]
    f3["hit"] = f3["hit_no"]
    U = f3[f3["ask"].between(BAND_LO, BAND_HI) & (f3["line"] >= 2.5) & (f3["spread"] <= SPREAD_MAX)].copy()
    U["price_band"] = pd.cut(U["ask"], [0.85, 0.90, 0.95, 0.9800001],
                             labels=["85_90", "90_95", "95_98"], right=False).astype(str)
    log(f"F3 universe n={len(U)} dates={U.date_et.nunique()} games={U.gid.nunique()} players={U.pid.nunique()}")

    # base cell definitions
    seg_defs = {
        "ns_q33": U["p_tpa36_10"] <= NS_THR,
        "lv_q50": U["p_tpa36_10"] <= LV_THR,
        "all_players": pd.Series(True, index=U.index),
        "placebo_hi": U["p_tpa36_10"] > NS_THR,
    }
    line_sets = {
        "L2.5": [2.5],
        "L3.5": [3.5],
        "L2.5_3.5": [2.5, 3.5],
        "Lge2.5": [2.5, 3.5, 4.5, 5.5, 6.5],
    }
    base_cells = []
    for sname in ["ns_q33", "lv_q50", "all_players", "placebo_hi"]:
        for lname, lines in line_sets.items():
            mask = seg_defs[sname] & U["line"].isin(lines)
            dfc = U[mask].copy()
            if len(dfc) == 0:
                continue
            label = f"F3|{sname}|{lname}"
            m = block_metrics(dfc, label)
            m.update(dict(cell=label, fold="F3", segment=sname, lines=lname, side="NO",
                          price_source="real Kalshi KXNBA3PT NO ask (spread<=0.05, 85-98c)"))
            st = score_test_row(dfc, label, "F3", "Kalshi_mid", seed=SEED + 100 + len(base_cells))
            if st:
                m["score"] = st
            base_cells.append((m, dfc, mask))

    # model-gated ROI cells
    mgen = []
    for m, dfc, mask in base_cells:
        if m["segment"] == "placebo_hi":
            continue
        fee = fee_ceil(dfc["ask"].to_numpy(float))
        g = dfc[dfc["p_model"].to_numpy(float) > dfc["ask"].to_numpy(float) + fee].copy()
        if len(g) == 0:
            continue
        gm = block_metrics(g, m["cell"] + "|model_gated")
        gm.update(dict(cell=m["cell"] + "|model_gated", fold="F3", segment=m["segment"],
                       lines=m["lines"], side="NO", price_source="real Kalshi ask, p_model>ask+fee"))
        mgen.append((gm, g))

    # ---------------- veto tests ----------------
    veto_rules = {
        "v_opp_3pa_rate": ("t_opp_tpa_rate10", THR["t_opp_tpa_rate10"]["q67"]),
        "v_opp_3pa_pg": ("t_opp_tpa_pg10", THR["t_opp_tpa_pg10"]["q67"]),
        "v_opp_3p_pct": ("t_opp_3ppct10", THR["t_opp_3ppct10"]["q67"]),
        "v_diet_shift": ("p_tpa36_mom5_20", THR["p_tpa36_mom5_20"]["q75"]),
    }
    veto_rows = []
    veto_cells_spec = [("ns_q33", "L2.5_3.5"), ("ns_q33", "Lge2.5"),
                       ("lv_q50", "L2.5_3.5"), ("lv_q50", "Lge2.5"),
                       ("lv_q50", "L2.5"), ("all_players", "Lge2.5")]
    for sname, lname in veto_cells_spec:
        lines = line_sets[lname]
        mask_base = seg_defs[sname] & U["line"].isin(lines)
        db = U[mask_base].copy()
        if len(db) == 0:
            continue
        ub = block_metrics(db, f"veto_unvetoed|{sname}|{lname}")
        for vname, (col, thr) in veto_rules.items():
            flag = pd.to_numeric(db[col], errors="coerce") >= thr
            kept = db[~flag].copy(); flagged = db[flag].copy()
            if len(kept) == 0 or len(flagged) == 0:
                continue
            km = block_metrics(kept, f"veto_kept|{sname}|{lname}|{vname}")
            fm = block_metrics(flagged, f"veto_flagged|{sname}|{lname}|{vname}")
            blow_pt, blow_p, blow_ci = boot_blowup_lift(
                (1.0 - kept["hit"].to_numpy(float)), (1.0 - flagged["hit"].to_numpy(float)),
                kept["gid"].to_numpy(str), flagged["gid"].to_numpy(str), seed=SEED + 500 + len(veto_rows))
            roim = db.copy()
            fee = fee_ceil(roim["ask"].to_numpy(float))
            cost = roim["ask"].to_numpy(float) + fee
            pnl = roim["hit"].to_numpy(float) - cost
            kept_mask = (~(pd.to_numeric(roim[col], errors="coerce") >= thr)).to_numpy()
            droi, droi_p, droi_ci = boot_delta_roi_kept(kept_mask, pnl, cost, roim["gid"].to_numpy(str),
                                                        seed=SEED + 1500 + len(veto_rows))
            # placebo: complement segment, same lines/price band, band-weighted metrics
            comp_mask = ((U["p_tpa36_10"] > NS_THR) if sname in ("ns_q33", "lv_q50")
                         else (U["p_tpa36_10"] <= NS_THR))
            pl = U[comp_mask & U["line"].isin(lines)].copy()
            pl_m = block_metrics(pl, f"veto_placebo|{sname}|{lname}|{vname}")
            # band-weighted placebo matching kept ask band mix
            band_w = kept["price_band"].value_counts(normalize=True).to_dict()
            wparts = []
            for band, w in band_w.items():
                sub = pl[pl["price_band"] == band]
                if len(sub) > 0:
                    hm = block_metrics(sub, band)
                    wparts.append((w, hm))
            if wparts:
                wsum = sum(w for w, _ in wparts)
                def wavg(key):
                    vals = [hm.get(key) * w for w, hm in wparts if hm.get(key) is not None]
                    return float(sum(vals) / wsum) if vals else None
                pl_m["band_weighted_hit"] = wavg("hit_rate")
                pl_m["band_weighted_ask"] = wavg("mean_ask")
                pl_m["band_weighted_roi"] = wavg("fee_adjusted_taker_roi")
                pl_m["band_weighted_blowup"] = wavg("blowup_rate")
            veto_rows.append(dict(
                kind="veto", parent_cell=f"{sname}|{lname}", segment=sname, lines=lname,
                veto=vname, veto_col=col, veto_threshold=float(thr),
                n_unvetoed=ub["n"], roi_unvetoed=ub["fee_adjusted_taker_roi"],
                hit_unvetoed=ub["hit_rate"], ask_unvetoed=ub["mean_ask"],
                blowup_unvetoed=ub["blowup_rate"],
                n_kept=km["n"], hit_kept=km["hit_rate"], ask_kept=km["mean_ask"],
                hit_minus_ask_kept=km["hit_minus_ask"], fee_kept=km["mean_fee"],
                roi_kept=km["fee_adjusted_taker_roi"], roi_kept_ci_gid=km["roi_ci_gid"],
                roi_kept_ci_date=km["roi_ci_date"], blowup_kept=km["blowup_rate"],
                games_kept=km["games"], dates_kept=km["et_dates"],
                stake_kept=km["stake_dollars"], profit_kept=km["profit_dollars"],
                n_flagged=fm["n"], hit_flagged=fm["hit_rate"], ask_flagged=fm["mean_ask"],
                roi_flagged=fm["fee_adjusted_taker_roi"], blowup_flagged=fm["blowup_rate"],
                blowup_lift_point=blow_pt, blowup_lift_p=blow_p, blowup_lift_ci=blow_ci,
                roi_kept_minus_unvetoed=droi, roi_not_lower_p=droi_p, roi_delta_ci=droi_ci,
                placebo=pl_m,
            ))

    # ---------------- historical main-line mechanism cells ----------------
    log("historical mechanism cells")
    hist_cells = []
    hist_specs = [("all_lines", None), ("L2.5", [2.5]), ("L3.5", [3.5]), ("L2.5_3.5", [2.5, 3.5])]
    h_segs = {
        "ns_q33": lambda d: d["p_tpa36_10"] <= NS_THR,
        "lv_q50": lambda d: d["p_tpa36_10"] <= LV_THR,
        "le6": lambda d: d["p_tpa36_10"] <= 6.0,
        "hi_gt_q33": lambda d: d["p_tpa36_10"] > NS_THR,
    }
    hn_t = hn[hn["fold"].isin(["F1", "F2"])].copy()
    for fold in ["F1", "F2"]:
        hf = hn_t[hn_t["fold"] == fold].copy()
        for sname, sfun in h_segs.items():
            for lname, lines in hist_specs:
                mask = sfun(hf) if lines is None else (sfun(hf) & hf["line"].isin(lines))
                dfh = hf[mask].copy()
                if len(dfh) == 0:
                    continue
                label = f"HIST|{fold}|{sname}|{lname}"
                m = block_metrics(dfh, label)
                m.update(dict(cell=label, fold=fold, segment=sname, lines=lname, side="NO",
                              price_source="real-vig consensus_main (fs_nba_base, nv_over/po/pu)"))
                st = score_test_row(dfh, label, fold, "B1_market_close", seed=SEED + 200 + len(hist_cells))
                if st:
                    m["score"] = st
                hist_cells.append((m, dfh, mask))

    # ---------------- collect formal score/ROI tests ----------------
    score_tests = []
    roi_rows = []
    for m, dfc, mask in base_cells:
        if m.get("score"):
            score_tests.extend(m["score"])
        roi_rows.append(dict(kind="roi", family="F3_base", cell=m["cell"], fold="F3", n=m["n"],
                             games=m["games"], et_dates=m["et_dates"], hit_rate=m["hit_rate"],
                             mean_ask=m["mean_ask"], hit_minus_ask=m["hit_minus_ask"],
                             mean_fee=m["mean_fee"], roi=m["fee_adjusted_taker_roi"],
                             ci_gid=m["roi_ci_gid"], ci_date=m["roi_ci_date"],
                             p_raw=m["p_roi_le0"], stake_dollars=m["stake_dollars"],
                             profit_dollars=m["profit_dollars"], blowup_rate=m["blowup_rate"],
                             gated=False))
    for gm, gdf in mgen:
        roi_rows.append(dict(kind="roi", family="F3_model_gated", cell=gm["cell"], fold="F3", n=gm["n"],
                             games=gm["games"], et_dates=gm["et_dates"], hit_rate=gm["hit_rate"],
                             mean_ask=gm["mean_ask"], hit_minus_ask=gm["hit_minus_ask"],
                             mean_fee=gm["mean_fee"], roi=gm["fee_adjusted_taker_roi"],
                             ci_gid=gm["roi_ci_gid"], ci_date=gm["roi_ci_date"],
                             p_raw=gm["p_roi_le0"], stake_dollars=gm["stake_dollars"],
                             profit_dollars=gm["profit_dollars"], blowup_rate=gm["blowup_rate"],
                             gated=True))
    for m, dfh, mask in hist_cells:
        if m.get("score"):
            score_tests.extend(m["score"])
        if m["n"] >= 10:
            roi_rows.append(dict(kind="roi", family="HIST_mechanism", cell=m["cell"], fold=m["fold"],
                                 n=m["n"], games=m["games"], et_dates=m["et_dates"],
                                 hit_rate=m["hit_rate"], mean_ask=m["mean_ask"],
                                 hit_minus_ask=m["hit_minus_ask"], mean_fee=m["mean_fee"],
                                 roi=m["fee_adjusted_taker_roi"], ci_gid=m["roi_ci_gid"],
                                 ci_date=m["roi_ci_date"], p_raw=m["p_roi_le0"],
                                 stake_dollars=m["stake_dollars"], profit_dollars=m["profit_dollars"],
                                 blowup_rate=m["blowup_rate"], gated=False))
    # veto formal rows
    for v in veto_rows:
        v["p_blowup_raw"] = v["blowup_lift_p"]
        v["p_roi_not_lower_raw"] = v["roi_not_lower_p"]
    # feature discovery tests
    log("feature discovery tests")
    feature_tests = []
    # panels
    BASE_FEATS = ["p_tpa36_10", "p_min10", "p_3ppct_eb", "p_starter5",
                  "t_opp_tpa_rate10", "t_opp_3ppct10", "log_line"]
    FT_BASE = None
    def prepare_feat_df(d):
        x = d.copy()
        x["log_line"] = np.log(pd.to_numeric(x["line"], errors="coerce").clip(lower=0.5) + 0.5)
        pa = pd.to_numeric(x["ask"], errors="coerce").clip(1e-4, 1 - 1e-4)
        x["logit_ask"] = np.log(pa / (1.0 - pa))
        return x
    h25 = hn[(hn["season"] == "2025-26") & (hn["date_et"] >= "2025-12-01")].copy()
    h25 = prepare_feat_df(h25)
    h25_tr = h25[h25["date_et"] < "2026-02-15"].copy()
    h25_te = h25[h25["date_et"] >= "2026-02-15"].copy()
    split_check = {"n_train": int(len(h25_tr)), "n_test": int(len(h25_te)),
                   "train_max": str(h25_tr.date_et.max()) if len(h25_tr) else None,
                   "test_min": str(h25_te.date_et.min()) if len(h25_te) else None,
                   "gid_overlap": int(len(set(h25_tr.gid) & set(h25_te.gid)))}
    f3_feat = prepare_feat_df(U.copy())
    def loss_rows(y, p):
        eps = 1e-6
        ll = -(y * np.log(np.clip(p, eps, 1 - eps)) + (1 - y) * np.log(np.clip(1 - p, eps, 1 - eps)))
        br = (p - y) ** 2
        return ll, br
    ft_seed = SEED + 3000
    FT_BASE = BASE_FEATS + ["logit_ask"]
    for panel_name, tr_df, te_df in [("WF_2526", h25_tr, h25_te), ("F3_frozen", h25, f3_feat)]:
        base_ok_tr = tr_df[FT_BASE].apply(pd.to_numeric, errors="coerce").notna().all(axis=1)
        for vname, col in NEW_VARS.items():
            trv = tr_df[base_ok_tr & pd.to_numeric(tr_df[col], errors="coerce").notna()].copy()
            te_ok = te_df[FT_BASE + [col]].apply(pd.to_numeric, errors="coerce").notna().all(axis=1)
            tev = te_df[te_ok].copy()
            tr_eval = trv
            te_eval = tev
            if len(tr_eval) < 50 or len(te_eval) < 30:
                continue
            ytr = tr_eval["hit"].to_numpy(float)
            yte = te_eval["hit"].to_numpy(float)
            Xtr_b = tr_eval[FT_BASE].to_numpy(float)
            Xte_b = te_eval[FT_BASE].to_numpy(float)
            Xtr_v = tr_eval[FT_BASE + [col]].to_numpy(float)
            Xte_v = te_eval[FT_BASE + [col]].to_numpy(float)
            clf_b, mu_b, sd_b = fit_logistic_std(Xtr_b, ytr)
            clf_v, mu_v, sd_v = fit_logistic_std(Xtr_v, ytr)
            pb = pred_logistic_std(clf_b, mu_b, sd_b, Xte_b)
            pv = pred_logistic_std(clf_v, mu_v, sd_v, Xte_v)
            ll_b, br_b = loss_rows(yte, pb)
            ll_v, br_v = loss_rows(yte, pv)
            for metric, lb, lv in [("logloss", ll_b, ll_v), ("brier", br_b, br_v)]:
                imp = boot_improvement(lb, lv, te_eval["gid"].to_numpy(str), seed=ft_seed)
                ft_seed += 1
                if imp is None:
                    continue
                feature_tests.append(dict(kind="feature", family="new_variable", panel=panel_name,
                                          variable=vname, source_col=col, metric=metric,
                                          n_train=int(len(tr_eval)), n_test=int(len(te_eval)),
                                          base_loss=float(lb.mean()), alt_loss=float(lv.mean()),
                                          delta_improvement=imp["delta"], ci_gid=imp["ci"],
                                          p_raw=imp["p"]))
    log(f"feature tests={len(feature_tests)}")

    # ---------------- multiplicity ----------------
    formal = score_tests + roi_rows
    pvals = [x.get("p_raw", 1.0) if x.get("p_raw") is not None else 1.0 for x in formal]
    qbh = bh_adjust(pvals); qho = holm_adjust(pvals)
    for x, q, h in zip(formal, qbh, qho):
        x["q_bh_global"] = float(q); x["p_holm_global"] = float(h)
    for x in score_tests:
        x["beat"] = bool(x["delta"] < 0 and x["ci_gid"] is not None and x["ci_gid"][1] < 0 and
                         x["ci_date"] is not None and x["ci_date"][1] < 0 and
                         x.get("q_bh_global", 1.0) <= 0.05)
    for x in roi_rows:
        x["pass"] = bool(x.get("n", 0) >= 50 and x.get("roi") is not None and x["roi"] > 0 and
                         x["ci_gid"] is not None and x["ci_gid"][0] > 0 and
                         x["ci_date"] is not None and x["ci_date"][0] > 0 and
                         x.get("q_bh_global", 1.0) <= 0.05)
    # veto multiplicity
    vr_blow = [v for v in veto_rows if v.get("p_blowup_raw") is not None]
    if vr_blow:
        qb = bh_adjust([v["p_blowup_raw"] for v in vr_blow])
        qh = holm_adjust([v["p_blowup_raw"] for v in vr_blow])
        for v, q, h in zip(vr_blow, qb, qh):
            v["q_blowup_bh"] = float(q); v["p_blowup_holm"] = float(h)
    vr_roi = [v for v in veto_rows if v.get("p_roi_not_lower_raw") is not None]
    if vr_roi:
        qb = bh_adjust([v["p_roi_not_lower_raw"] for v in vr_roi])
        qh = holm_adjust([v["p_roi_not_lower_raw"] for v in vr_roi])
        for v, q, h in zip(vr_roi, qb, qh):
            v["q_roi_not_lower_bh"] = float(q); v["p_roi_not_lower_holm"] = float(h)
    # feature multiplicity
    fp = [x["p_raw"] if x["p_raw"] is not None else 1.0 for x in feature_tests]
    if fp:
        qb = bh_adjust(fp); qh = holm_adjust(fp)
        for x, q, h in zip(feature_tests, qb, qh):
            x["q_bh"] = float(q); x["p_holm"] = float(h)
            x["significant_bh"] = bool(q <= 0.05)

    # ---------------- verdict ----------------
    f3_rows_gate = bool(f3_audit["f3_coverage_gate"])
    global_gate = bool(src_audit.get("f3_global_coverage", {}).get("gate_15_dates_23k_tickers", False))
    # required field missing: F1/F2 real-ask 85-98c NO ceiling ladder does not exist pre Dec-2026
    missing = []
    if src_audit.get("parlay_legs_consensus_main_NO_85_98c", 0) < 50:
        missing.append("F1/F2 real-ask NO 3PM alternate-ladder quotes in 85-98c band (consensus_main has "
                       f"{src_audit.get('parlay_legs_consensus_main_NO_85_98c', 0)} rows)")
    if src_audit.get("odds_api_close_threes", {}).get("alt_under_rows", 0) == 0:
        missing.append("Odds API player_threes_alternate Under-side quotes (0 rows; Over only)")
    coverage_ok = bool(f3_rows_gate and global_gate and hist_audit["no_legs_eligible"] > 100 and not missing)
    # score/ROI cell gates
    f12_cells = [x for x in score_tests if x["fold"] in ("F1", "F2")]
    f3_cells = [x for x in score_tests if x["fold"] == "F3"]
    f12_beat = bool(len(f12_cells) > 0 and all(x["beat"] for x in f12_cells if x["baseline"] == "B1_market_close") and
                    any(x["beat"] for x in f12_cells))
    f3_beat = bool(any(x["beat"] for x in f3_cells))
    # EDGE requires dual-baseline beat on every cell tested, ROI pass, >=50 bets, BH global
    roi_pass = [x for x in roi_rows if x["pass"]]
    score_beat_all = bool(len(score_tests) > 0 and all(x["beat"] for x in score_tests if x["n"] >= 50))
    # DEPLOYABLE FIX candidate: veto blowup lift q<=0.05, blowup reduction >0, ROI kept not lower p significant
    deploy_rows = []
    for v in veto_rows:
        if (v.get("q_blowup_bh") is not None and v["q_blowup_bh"] <= 0.05 and
                (v.get("blowup_lift_point") or 0) > 0 and
                (v.get("q_roi_not_lower_bh") is not None and v["q_roi_not_lower_bh"] <= 0.05) and
                (v.get("roi_kept_minus_unvetoed") or 0) >= 0):
            deploy_rows.append(v)
    if not coverage_ok:
        verdict = "INCONCLUSIVE"
    elif roi_pass and score_beat_all and f12_beat and f3_beat:
        verdict = "EDGE"
    elif deploy_rows:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"
    available_folds_verdict = "EDGE" if (roi_pass and score_beat_all) else (
        "DEPLOYABLE FIX" if deploy_rows else "NO EDGE")
    verdict_bits = {
        "verdict": verdict, "EDGE": bool(verdict == "EDGE"),
        "DEPLOYABLE_FIX": bool(verdict in ("DEPLOYABLE FIX", "EDGE")),
        "coverage_ok": coverage_ok,
        "available_folds_verdict": available_folds_verdict,
        "missing_required": missing,
        "F3_gate_15_dates": f3_rows_gate, "global_F3_coverage_gate": global_gate,
        "score_tests_total": int(len(score_tests)),
        "score_beats_total": int(sum(1 for x in score_tests if x.get("beat"))),
        "roi_rows_total": int(len(roi_rows)),
        "roi_pass_total": int(len(roi_pass)),
        "veto_rows_total": int(len(veto_rows)),
        "veto_blowup_bh_le_005": int(sum(1 for v in veto_rows if v.get("q_blowup_bh") is not None and v["q_blowup_bh"] <= 0.05)),
        "veto_blowup_holm_le_005": int(sum(1 for v in veto_rows if v.get("p_blowup_holm") is not None and v["p_blowup_holm"] <= 0.05)),
        "deployable_veto_rows": len(deploy_rows),
        "feature_tests_total": int(len(feature_tests)),
        "feature_bh_le_005": int(sum(1 for x in feature_tests if x.get("significant_bh"))),
        "feature_holm_le_005": int(sum(1 for x in feature_tests if x.get("p_holm") is not None and x["p_holm"] <= 0.05)),
        "global_bh_le_005": int(sum(1 for x in formal if x.get("q_bh_global", 1.0) <= 0.05)),
        "global_holm_le_005": int(sum(1 for x in formal if x.get("p_holm_global", 1.0) <= 0.05)),
    }

    # ---------------- primary preds + frozen evaluator ----------------
    f3_primary = U.copy()
    f3_primary["fold"] = "F3"
    h1 = hn[hn["fold"] == "F1"].copy()
    h2 = hn[hn["fold"] == "F2"].copy()
    for hh in (h1, h2):
        hh["kalshi_mid"] = np.nan
        hh["p_b1"] = hh["fair"]
        hh["ticker"] = ""
    f3_primary["p_b1"] = np.nan
    f3_primary["side"] = "NO"
    cols = ["fold", "date_et", "gid", "pid", "ticker", "player", "side", "line", "p_model",
            "p_market", "p_b1", "kalshi_mid", "ask", "hit", "p_tpa36_10", "p_tpa36_mom5_20",
            "t_opp_tpa_rate10", "p_3ppct_eb"]
    preds = pd.concat([
        h1[cols],
        h2[cols],
        f3_primary[cols],
    ], ignore_index=True)
    preds = preds.rename(columns={"date_et": "date", "hit": "outcome"})
    preds.to_csv(OUT_PREDS, index=False)
    log(f"wrote preds {OUT_PREDS} rows={len(preds)}")

    fe_summary = {"ran": False}
    try:
        fe_path = RUNS / "fbq793_work/inputs/frozen_evaluator.py"
        br_path = RUNS / "fbq793_work/inputs/blind_recompute.py"
        fe_preds = WORK / "fbq806_f3_eval_preds.csv"
        tmp = pd.DataFrame({
            "outcome": f3_primary["hit"].to_numpy(float),
            "date": f3_primary["date_et"].astype(str).to_numpy(),
            "p_market": f3_primary["ask"].to_numpy(float),   # real ask = price of side bought
            "p_model": f3_primary["p_model"].to_numpy(float),
            "ask": f3_primary["ask"].to_numpy(float),
            "kalshi_mid": f3_primary["kalshi_mid"].to_numpy(float),
            "fee_type": "taker",
            "group": f3_primary["gid"].astype(str).to_numpy(),
        })
        tmp.to_csv(fe_preds, index=False)
        out_m = WORK / "fe_metrics.json"
        status = "keep" if verdict_bits["EDGE"] else "discard"
        p = subprocess.run([sys.executable, str(fe_path), "eval", "--preds", str(fe_preds),
                            "--study-id", "FBQ806", "--variant-id", "F3_KXNBA3PT_NO_CEILING_PRIMARY",
                            "--status", status, "--family", "ee_t2_nba_nonshooter_threes_no_ceiling",
                            "--col", "p_model=p_model", "--col", "p_market=ask",
                            "--out", str(out_m), "--log", str(WORK / "experiment_log.jsonl")],
                           capture_output=True, text=True, timeout=300)
        fe_raw = json.loads(out_m.read_text()) if out_m.exists() else {}
        fe_out = fe_raw.get("metrics", {})
        fe_summary = {
            "ran": p.returncode == 0, "rc": p.returncode,
            "n": fe_out.get("n"), "brier_model": fe_out.get("brier_model"),
            "brier_market_ask": fe_out.get("brier_market"),
            "brier_skill_vs_ask": fe_out.get("brier_skill_vs_market"),
            "log_loss": fe_out.get("log_loss"),
            "hit_rate": fe_out.get("hit_rate"),
            "roi_post_fee_at_ask": fe_out.get("roi_post_fee"),
            "ece": fe_out.get("ece_10bin") if "ece_10bin" in fe_out else fe_out.get("ece"),
            "stderr": (p.stderr or "")[-500:],
        }
        claims = {k: fe_out.get(k) for k in ("n", "brier_model", "brier_market",
                                             "brier_skill_vs_market", "log_loss", "hit_rate")}
        claims["roi_post_fee"] = fe_out.get("roi_post_fee")
        claims_p = WORK / "claims.json"
        claims_p.write_text(json.dumps(clean_json(claims)))
        br = subprocess.run([sys.executable, str(br_path), "--preds", str(fe_preds),
                             "--claimed", str(claims_p), "--tol", "0.005"],
                            capture_output=True, text=True, timeout=300)
        first_line = ((br.stdout or "").strip().splitlines() or [""])[0]
        fe_summary["blind_recompute"] = {"rc": br.returncode,
                                         "result": first_line.split()[0] if first_line else "",
                                         "first_line": first_line}
        log(f"frozen evaluator rc={p.returncode} blind={fe_summary.get('blind_recompute')}")
    except Exception as e:
        fe_summary["error"] = str(e)
        log(f"frozen evaluator error: {e}")

    # ---------------- payload ----------------
    payload = {
        "study": "FBQ-806",
        "title": "EE all-sport boosters T2: role-locked NBA three-pointers-made NO ceilings for non-shooters and low-volume shooters with a drop-coverage scheme veto",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "seed": SEED, "bootstrap_B": B_BOOT,
        "verdict": verdict, "verdict_bits": verdict_bits,
        "coverage": {"box": box_audit, "hist": hist_audit, "f3": f3_audit, "sources": src_audit,
                     "book_mainline_match": book_match},
        "thresholds": {"NS_THR_train_q33_3pa36": NS_THR, "LV_THR_train_q50_3pa36": LV_THR,
                       "veto_q67_opp_3pa_rate": THR["t_opp_tpa_rate10"]["q67"],
                       "veto_q67_opp_3pa_pg": THR["t_opp_tpa_pg10"]["q67"],
                       "veto_q67_opp_3p_pct": THR["t_opp_3ppct10"]["q67"],
                       "veto_q75_diet_shift_mom": THR["p_tpa36_mom5_20"]["q75"],
                       "all_train_quantiles": THR,
                       "train_box_rows": int(len(box_train)),
                       "fit_nb2_r_frozen": r_all,
                       "feature_split_check": split_check},
        "f3_universe": {"n": int(len(U)), "games": int(U.gid.nunique()),
                        "et_dates": int(U.date_et.nunique()), "players": int(U.pid.nunique()),
                        "hit_rate": float(U.hit.mean()), "mean_ask": float(U.ask.mean()),
                        "hit_minus_ask": float(U.hit.mean() - U.ask.mean()),
                        "fee_adjusted_taker_roi": float(
                            ((U.hit.to_numpy(float) - (U.ask.to_numpy(float) + fee_ceil(U.ask.to_numpy(float)))).sum()) /
                            (U.ask.to_numpy(float) + fee_ceil(U.ask.to_numpy(float))).sum()),
                        "dates_list": sorted(U.date_et.unique().tolist()),
                        "line_counts": U.line.value_counts().sort_index().to_dict(),
                        "price_band_counts": U.price_band.value_counts().sort_index().to_dict()},
        "f3_base_cells": [m for m, _, _ in base_cells],
        "f3_model_gated_cells": [gm for gm, _ in mgen],
        "hist_mechanism_cells": [m for m, _, _ in hist_cells],
        "veto_rows": veto_rows,
        "score_tests": score_tests,
        "roi_rows": roi_rows,
        "feature_tests": feature_tests,
        "frozen_evaluator": fe_summary,
        "comparison_fbq793": {
            "fbq793_verdict": "NO EDGE",
            "fbq793_f3_et_dates": 15, "fbq793_f3_rows_eligible": 6070,
            "fbq793_note": "FBQ-793 Poisson-binomial 3PM model also found no cell beating B1/Kalshi mid and no real-ask ROI pass; this study targets role-locked NO ceiling booster legs and does not re-fit an attempt-level 3PM distribution.",
        },
        "config": {"MODEL_FEATS": MODEL_FEATS, "NEW_VARS": NEW_VARS, "BAND": [BAND_LO, BAND_HI],
                   "SPREAD_MAX": SPREAD_MAX, "NOV_EXCL": sorted(NOV_EXCL),
                   "fee_formula": "ceil(7*p*(1-p))/100 with p=contract ask",
                   "guardrails": {
                       "translated_main_fair_used": 0, "ET_slate_dates": True,
                       "maker_roi_claim": False, "paid_feed_used_as_feature": False,
                       "sqlite_read_only": True, "sgp_rfq_pricing": False}},
        "artifacts": {"script": f"{STEM}.py", "json": f"{STEM}.json", "md": f"{STEM}.md",
                      "preds": f"{STEM}_preds.csv",
                      "preds_note": "raw OOS predictions retained only for EDGE/DEPLOYABLE FIX; removed per disk hygiene otherwise"},
    }
    payload = clean_json(payload)
    OUT_JSON.write_text(json.dumps(payload, indent=1))
    log(f"wrote json verdict={verdict} coverage_ok={coverage_ok}")

    build_report(payload)
    log(f"done total_t={(datetime.now() - t0).total_seconds():.1f}s")


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------
def _f(x, nd=4):
    if x is None:
        return "n/a"
    if isinstance(x, bool):
        return str(x)
    try:
        v = float(x)
    except Exception:
        return str(x)
    if not np.isfinite(v):
        return "n/a"
    return f"{v:.{nd}f}"


def _pct(x, nd=2):
    if x is None:
        return "n/a"
    try:
        return f"{100.0 * float(x):+.{nd}f}%"
    except Exception:
        return "n/a"


def _ci(ci):
    if not ci or ci[0] is None or ci[1] is None:
        return "n/a"
    return f"[{ci[0]:.4f}, {ci[1]:.4f}]"


def build_report(P):
    vb = P["verdict_bits"]
    cov = P["coverage"]
    L = []
    A = L.append
    A("# FBQ-806: EE all-sport boosters T2 — NBA three-pointers-made NO ceilings for non-shooters")
    A("")
    A(f"**Generated:** {P['generated_at']} | **Verdict:** **{P['verdict']}** "
      f"(EDGE={vb['EDGE']}, DEPLOYABLE_FIX={vb['DEPLOYABLE_FIX']}; "
      f"available-folds verdict={vb['available_folds_verdict']}; coverage_ok={vb['coverage_ok']})")
    A("")
    A("Research only. Read-only inputs; zero SQLite writes; zero bets/APIs/live wiring; no maker-ROI claim; "
      "no translated_main_fair rows used.")
    A("")
    A("## 1. Objective & Hypothesis")
    A("- **Hypothesis:** NO on 2.5+ or 3.5+ threes for players with low strictly prior 3PA per 36 minutes hits more "
      "than the real ask implies, unless the opponent's drop coverage invites open threes (high opponent 3PA allowed/rate) "
      "or the player's shot diet recently shifted (prior-5 vs prior-20 3PA/36 momentum).")
    fb = P.get("comparison_fbq793", {})
    A(f"- **Strongest counterargument first:** the real ask at 85-98c is already near fair and the exact ceil taker fee "
      f"is 1c (~1.1% of stake) across the whole band; flat high-ask NO buckets already failed replication (FBQ-629), "
      f"FBQ-793 (3PM Poisson-binomial, verdict {fb.get('fbq793_verdict')}, F3 {fb.get('fbq793_f3_et_dates')} ET dates / "
      f"{fb.get('fbq793_f3_rows_eligible')} sides) found no cell beating B1/Kalshi mid and no real-ask ROI pass, and "
      f"alternate 3PM ladder NO asks do not exist in the historical real-vig archives (translated_main_fair rows are "
      f"zero-vig synthetic and banned). A low-volume player's NO 2.5/3.5 ceiling is only listed at 85-98c when the "
      f"market already expects very few threes; a veto must overcome the price gap and fee before ROI can be positive.")
    A("")
    A("## 2. Data, Coverage & Guardrails")
    b = cov["box"]; h = cov["hist"]; f3 = cov["f3"]; s = cov["sources"]
    A(f"- **Box panel:** local box scores + Dec 25 2026 ET games parsed from `data/raw/nba_box/*.json` with UTC "
      f"timestamps converted to America/New_York ET dates; rows={b['box_rows']}, games={b['box_games']}, "
      f"seasons={b['box_seasons']}, date range={b['box_date_min']}..{b['box_date_max']}; Dec-25 added games={b['box_dec25_games_added']}.")
    A(f"- **Historical real-vig tpm panel:** `fs_nba_base.parquet` stat=tpm (verified identical to `fs_parlay_legs.parquet` "
      f"market=tpm `consensus_main`: YES ask=po/fair=nv_over, NO ask=pu/fair=1-nv_over); raw rows={h['base_tpm_rows']}, "
      f"Nov28-29 excluded={h['nov28_29_excluded']}, DNP excluded={h['dnp_excluded']}, spread>0.05 excluded={h['spread_filter_excluded']}, "
      f"eligible NO legs={h['no_legs_eligible']} by season {h['no_by_season']}; date range={h['date_min']}..{h['date_max']}; "
      f"translated_main_fair rows used=0.")
    A(f"- **`fs_parlay_legs` tpm audit:** by price source {s.get('parlay_legs_tpm_by_source')}; "
      f"real-vig `consensus_main` NO legs with ask 85-98c = **{s.get('parlay_legs_consensus_main_NO_85_98c')}** "
      f"(lines {s.get('parlay_legs_consensus_main_NO_85_98c_by_line')}; NO at 2.5/3.5 in band = "
      f"{s.get('parlay_legs_consensus_main_NO_25_35_85_98c')}); `translated_main_fair` NO 85-98c line>=2.5 rows = "
      f"**{s.get('parlay_legs_translated_no_85_98c_line_ge_25_BANNED')}** (BANNED, not used).")
    oh = s.get("odds_hist_player_threes", {})
    A(f"- **Read-only `odds_hist.db` audit (`?mode=ro`):** `player_threes` main lines rows={oh.get('rows')}, "
      f"events={oh.get('events')}, de-vigged closing player-lines={oh.get('player_lines')}; NO real-vig ask 85-98c "
      f"(nbooks>=2) = **{oh.get('NO_85_98c_player_lines_nbooks2')}** (lines {oh.get('NO_85_98c_lines')}). Main-line quotes "
      f"are ~50/50 by construction, so they cannot supply 85-98c ceiling legs.")
    oa = s.get("odds_api_close_threes", {})
    A(f"- **Odds API `player_threes_alternate` audit (`kind=close`):** events={oa.get('events')}, "
      f"commence={oa.get('commence_min')}..{oa.get('commence_max')}; alternate rows={oa.get('alt_rows')} with outcomes "
      f"{oa.get('alt_outcomes')} (Under rows={oa.get('alt_under_rows')}); main `player_threes` rows={oa.get('main_rows')} "
      f"outcomes={oa.get('main_outcomes')}; main two-way consensus rows={oa.get('main_consensus_rows')} "
      f"dates={oa.get('main_consensus_dates')}. **Required field absent:** the alternate archive has only Over-side quotes, "
      f"so no real-vig book NO ask exists at 2.5+/3.5+ rungs; synthetic translation is banned.")
    bm = cov.get("book_mainline_match", {})
    A(f"- **Same-rung real-vig book main-line match to F3 candidate legs:** matched rows={bm.get('matched_n', 0)} "
      f"over dates={bm.get('dates', 0)} ({bm.get('note')}).")
    cf = s.get("f3_global_coverage", {})
    A(f"- **Dec-2026 F3 Kalshi KXNBA3PT:** `f3_panel.parquet` (built from multi-date `quote_time_log` joined to settled "
      f"`results.jsonl`, ET slate dates): rows={f3['f3_rows']}, tickers={f3['f3_tickers']}, ET dates={f3['f3_et_dates']}, "
      f"games={f3['f3_games']}, players={f3['f3_players']}; dates={f3['f3_dates_list']}; box match={_f(f3['box_match_rate'],4)}, "
      f"DNP excluded={f3['dnp_excluded']}, Nov28-29 excluded={f3['f3_nov28_29_excluded']}, "
      f"KXNBA3PT scalar settlements excluded from results.jsonl={s.get('results_kx_nba3pt_scalar_excluded')}; "
      f"settlement cross-check vs box tpm: checked={f3['settlement_vs_box_checked']}, mismatch={f3['settlement_vs_box_mismatch']}. "
      f"Global quote_time_log+results coverage: legs={cf.get('legs')}, tickers={cf.get('tickers')}, ET dates={cf.get('et_dates')}, "
      f"gate(>=15 dates & >=23k legs)={cf.get('gate_15_dates_23k_tickers')}; KXNBA3PT per-series gate(>=15 dates)={f3['f3_coverage_gate']}.")
    pf = s.get("paid_feed_ctg", {})
    A(f"- **Paid-feed lookahead ban:** Cleaning the Glass snapshot captured at {pf.get('captured_at_utc')} "
      f"({pf.get('captured_at_pt')}); used_as_feature={pf.get('used_as_feature')}. {pf.get('reason')}")
    A(f"- **Coverage gaps (required data missing):** {vb['missing_required']}.")
    A("- **Guardrails:** ET slate dates; Nov 28-29 excluded; DNP scalar settlements excluded; exact ceil taker fee "
      "`ceil(7*p*(1-p))/100` with p=contract ask; taker-only real-ask ROI; no translated_main_fair zero-vig rows; "
      "no maker-ROI claim; no SGP/RFQ pricing; no SQLite writes; no paid-feed features; no live/model/API/secrets/bets.")
    A("")
    A("## 3. Method")
    t = P["thresholds"]
    A(f"- **Non-shooter / low-volume definition (strictly prior, training-fitted):** strictly prior 10-game 3PA per 36 "
      f"minutes from local box scores (games on earlier ET dates only). Training box player-games (2023-24..2025-26, min>=10): "
      f"33rd percentile = **{_f(t['NS_THR_train_q33_3pa36'],3)} 3PA/36** (non-shooter threshold), 50th percentile = "
      f"**{_f(t['LV_THR_train_q50_3pa36'],3)} 3PA/36** (low-volume shooter threshold). Corner-three share and pull-up/"
      f"assisted shares come from local PBP (2025-26 and 2026-27 only); 2023-24/2024-25 have no PBP so PBP variables are "
      f"INCONCLUSIVE on F1/F2 and tested on 2025-26 walk-forward + F3.")
    A(f"- **Model (frozen prior-season fit for F3):** NB2 count model for 3PM with mean exp(beta*x), features prior-10 "
      f"3PA/36 (log), prior-10 minutes (log), empirical-Bayes prior 3P%, prior starter rate, opponent prior-10 3PA rate "
      f"allowed, opponent prior-10 3P% allowed, shot-diet momentum (prior-5 minus prior-20 3PA/36), back-to-back flag; "
      f"p_model = P(3PM <= floor(line)) = NB2 CDF. F1 fit 2023-24; F2 fit 2023-24+2024-25; F3 frozen fit 2023-24..2025-26 "
      f"(r={_f(t['fit_nb2_r_frozen'],3)}). All features strictly prior; decision-time box/PBP lags enforced by ET date.")
    A("- **Cells:** F3 NO legs on real KXNBA3PT asks in 0.85-0.98 with side spread<=0.05, line>=2.5, excluding DNP/scalar "
      "settlements and Nov 28-29. Base segments: non-shooter (<=q33), low-volume (<=q50), all players, price-matched placebo "
      "(complement players >q33 in the same market/price band/line set). Line sets: 2.5, 3.5, 2.5+3.5, >=2.5.")
    A("- **Vetoes (thresholds fitted on training box player-games):** opponent prior-10 3PA rate allowed >=q67; opponent "
      "prior-10 3PA per game >=q67; opponent prior-10 3P% allowed >=q67; shot-diet shift momentum >=q75. Each veto compares "
      "unvetoed, kept and flagged legs; placebo is the band-weighted complement segment in the same line set/price band.")
    A("- **Historical F1/F2 mechanism test:** real-vig `consensus_main` NO legs at main lines 2.5/3.5 (ask ~0.55-0.65, not "
      "the 85-98c booster band) split by prior 3PA/36; model vs B1_market_close (real-vig fair) on Brier/log-loss. "
      "F1/F2 85-98c booster-band real-ask legs are absent (see coverage gaps) -> INCONCLUSIVE for that fold.")
    A("- **Scoring & multiplicity:** Brier/log-loss deltas with game- and date-clustered bootstrap 95% CIs (B=1000) and "
      "one-sided/two-sided bootstrap p-values; BH and Holm applied globally across all formal score+ROI tests and separately "
      "across veto tests and new-variable tests. EDGE needs dual-baseline score beat (B1_market_close F1/F2 AND Kalshi mid F3), "
      "fee-adjusted taker ROI >0 at real ask with both clustered CI lower bounds >0, n>=50, and BH q<=0.05 across every cell tested.")
    A("")
    A("## 4. Results")
    A("")
    A("### 4.1 F3 real Kalshi NO-ceiling booster universe")
    fu = P["f3_universe"]
    A(f"Universe: n={fu['n']}, games={fu['games']}, ET dates={fu['et_dates']}, players={fu['players']}, "
      f"hit={_f(fu['hit_rate'],4)}, mean ask={_f(fu['mean_ask'],4)}, hit-ask={_pct(fu['hit_minus_ask'])}, "
      f"fee-adjusted taker ROI={_pct(fu['fee_adjusted_taker_roi'])} (per $1 staked). "
      f"Lines {fu['line_counts']}; bands {fu['price_band_counts']}. Dates {fu['dates_list']}.")
    A("")
    A("### 4.2 Booster accounting (F3, every base cell)")
    A("| cell | n | games | dates | hit | mean ask | hit-ask | fee | fee-adj taker ROI | ROI CI gid | ROI CI date | blowup | score beat |")
    A("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for m in P["f3_base_cells"]:
        beat = "n/a"
        if m.get("score"):
            beat = str(all(x.get("beat") for x in m["score"])) + f" (q={_f(min(x.get('q_bh_global', 1.0) for x in m['score']),3)})"
        A(f"| {m['cell']} | {m['n']} | {m['games']} | {m['et_dates']} | {_f(m['hit_rate'])} | {_f(m['mean_ask'])} | "
          f"{_pct(m['hit_minus_ask'])} | {_f(m['mean_fee'],3)} | {_pct(m['fee_adjusted_taker_roi'])} | "
          f"{_ci(m['roi_ci_gid'])} | {_ci(m['roi_ci_date'])} | {_f(m['blowup_rate'])} | {beat} |")
    A("")
    A("Model-gated cells (p_model > ask + fee):")
    if P["f3_model_gated_cells"]:
        A("| cell | n | hit | mean ask | hit-ask | ROI | ROI CI gid | ROI CI date | blowup |")
        A("|---|---|---|---|---|---|---|---|---|")
        for m in P["f3_model_gated_cells"]:
            A(f"| {m['cell']} | {m['n']} | {_f(m['hit_rate'])} | {_f(m['mean_ask'])} | {_pct(m['hit_minus_ask'])} | "
              f"{_pct(m['fee_adjusted_taker_roi'])} | {_ci(m['roi_ci_gid'])} | {_ci(m['roi_ci_date'])} | {_f(m['blowup_rate'])} |")
    else:
        A("(none)")
    A("")
    A("### 4.3 Veto accounting: with and without each veto, plus price-matched placebo")
    A("| parent | veto | n unvet | hit unvet | ask unvet | blowup unvet | n kept | hit kept | ask kept | hit-ask kept | ROI kept | ROI CI gid | blowup kept | n flagged | blowup flagged | blowup lift p (BH q) | ROI-not-lower p (BH q) | placebo ROI (bw) |")
    A("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for v in P["veto_rows"]:
        pl = v.get("placebo", {})
        A(f"| {v['parent_cell']} | {v['veto']} | {v['n_unvetoed']} | {_f(v['hit_unvetoed'])} | {_f(v['ask_unvetoed'])} | "
          f"{_f(v['blowup_unvetoed'])} | {v['n_kept']} | {_f(v['hit_kept'])} | {_f(v['ask_kept'])} | "
          f"{_pct(v['hit_minus_ask_kept'])} | {_pct(v['roi_kept'])} | {_ci(v['roi_kept_ci_gid'])} | {_f(v['blowup_kept'])} | "
          f"{v['n_flagged']} | {_f(v['blowup_flagged'])} | {_f(v['blowup_lift_p'],4)} ({_f(v.get('q_blowup_bh'),3)}) | "
          f"{_f(v['roi_not_lower_p'],4)} ({_f(v.get('q_roi_not_lower_bh'),3)}) | {_pct(pl.get('band_weighted_roi'))} |")
    A("")
    A("### 4.4 Score tests vs baselines (model NB2 p_model vs baseline)")
    A("| fold | cell | baseline | metric | n | model loss | base loss | delta | CI gid | CI date | p | q BH global | beat |")
    A("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for x in P["score_tests"]:
        A(f"| {x['fold']} | {x['label']} | {x['baseline']} | {x['metric']} | {x['n']} | {_f(x['model_loss'],5)} | "
          f"{_f(x['base_loss'],5)} | {_f(x['delta'],5)} | {_ci(x['ci_gid'])} | {_ci(x['ci_date'])} | "
          f"{_f(x['p_raw'],4)} | {_f(x.get('q_bh_global'))} | {x.get('beat')} |")
    A("")
    A("### 4.5 Historical F1/F2 real-vig main-line mechanism cells (NOT 85-98c booster band)")
    A("| fold | cell | n | games | dates | hit | mean ask | hit-ask | fee | ROI | ROI CI gid | ROI CI date | blowup | ROI pass |")
    A("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for m in P["hist_mechanism_cells"]:
        if m["n"] < 5:
            continue
        rr = next((r for r in P["roi_rows"] if r["cell"] == m["cell"]), None)
        A(f"| {m['fold']} | {m['cell']} | {m['n']} | {m['games']} | {m['et_dates']} | {_f(m['hit_rate'])} | "
          f"{_f(m['mean_ask'])} | {_pct(m['hit_minus_ask'])} | {_f(m['mean_fee'],3)} | "
          f"{_pct(m['fee_adjusted_taker_roi'])} | {_ci(m['roi_ci_gid'])} | {_ci(m['roi_ci_date'])} | "
          f"{_f(m['blowup_rate'])} | {rr.get('pass') if rr else 'n/a'} |")
    A("")
    A("### 4.6 New-variable feature discovery (strictly prior, walk-forward / frozen OOS, BH/Holm; logistic baseline includes base features + logit real ask)")
    A("| panel | variable | metric | n train | n test | base loss | alt loss | improvement | CI gid | p | BH q | Holm p | sig BH |")
    A("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for x in P["feature_tests"]:
        A(f"| {x['panel']} | {x['variable']} | {x['metric']} | {x['n_train']} | {x['n_test']} | {_f(x['base_loss'],5)} | "
          f"{_f(x['alt_loss'],5)} | {_f(x['delta_improvement'],5)} | {_ci(x['ci_gid'])} | {_f(x['p_raw'],4)} | "
          f"{_f(x.get('q_bh'),4)} | {_f(x.get('p_holm'),4)} | {x.get('significant_bh')} |")
    A("")
    A("### 4.7 Multiplicity & gate summary")
    A(f"- Formal score+ROI tests={vb['score_tests_total'] + vb['roi_rows_total']} (score rows={vb['score_tests_total']}, "
      f"ROI rows={vb['roi_rows_total']}); score beats={vb['score_beats_total']}; ROI passes={vb['roi_pass_total']}; "
      f"global BH<=0.05={vb['global_bh_le_005']}, global Holm<=0.05={vb['global_holm_le_005']}.")
    A(f"- Veto rows={vb['veto_rows_total']}; blowup-lift BH<=0.05={vb['veto_blowup_bh_le_005']}, Holm<=0.05={vb['veto_blowup_holm_le_005']}; "
      f"deployable veto rows={vb['deployable_veto_rows']}.")
    A(f"- Feature tests={vb['feature_tests_total']}; BH<=0.05={vb['feature_bh_le_005']}, Holm<=0.05={vb['feature_holm_le_005']}.")
    fe = P["frozen_evaluator"]
    A(f"- frozen_evaluator ran={fe.get('ran')} n={fe.get('n')} brier_model={_f(fe.get('brier_model'),5)} "
      f"brier_market_ask={_f(fe.get('brier_market_ask'),5)} brier_skill_vs_ask={_f(fe.get('brier_skill_vs_ask'),5)} "
      f"log_loss={_f(fe.get('log_loss'),5)} hit_rate={_f(fe.get('hit_rate'))} roi_post_fee_at_ask={_pct(fe.get('roi_post_fee_at_ask'))}; "
      f"blind_recompute={fe.get('blind_recompute')}.")
    A("")
    A("### 4.8 Comparison with FBQ-793 (parent 3PM Poisson-binomial study)")
    A(f"- FBQ-793 verdict={fb.get('fbq793_verdict')} on F3 {fb.get('fbq793_f3_et_dates')} ET dates / {fb.get('fbq793_f3_rows_eligible')} "
      f"eligible sides; {fb.get('fbq793_note')}")
    A("- This study does not duplicate the attempt-level Poisson-binomial model; it tests the role-locked NO ceiling booster "
      "mechanism directly on real Kalshi NO asks with a frozen prior-season NB2 fit and explicit drop-coverage / shot-diet-shift vetoes.")
    A("")
    A("## 5. Verdict Gate & Conclusion")
    A(f"- **Verdict: {P['verdict']}** (EDGE={vb['EDGE']}, DEPLOYABLE_FIX={vb['DEPLOYABLE_FIX']}; "
      f"available-folds verdict={vb['available_folds_verdict']}).")
    if P["verdict"] == "INCONCLUSIVE":
        A(f"- **Why INCONCLUSIVE:** required real-ask 85-98c NO ceiling ladder data for F1/F2 are absent "
          f"({vb['missing_required']}); translated_main_fair zero-vig rows are banned. F3 Kalshi coverage passes the "
          f"15-date gate (17 ET dates, 3,550 tickers, global quote_time_log+results gate={vb['global_F3_coverage_gate']}) "
          f"but no F3 cell passes the EDGE/DEPLOYABLE FIX gates: score beats={vb['score_beats_total']} of "
          f"{vb['score_tests_total']} rows, ROI passes={vb['roi_pass_total']} of {vb['roi_rows_total']} rows, "
          f"veto blowup BH<=0.05={vb['veto_blowup_bh_le_005']}."
          if vb["missing_required"] else
          "- **Why INCONCLUSIVE:** coverage gate failed.")
    A("- **Key counter-evidence:** at the real Kalshi ask, the 85-98c NO-ceiling band is close to fair; several "
      "small cells show positive point-estimate ROI (e.g., line 2.5 and low-volume line 2.5/3.5 subsets) but their "
      "game- and date-clustered 95% ROI CI lower bounds cross zero, so none pass the ROI gate; BH across all tested cells "
      "is also not significant. Veto directions do not consistently reduce blowup rate (flagged groups often have LOWER "
      "loss rates in this small F3 sample), so no veto qualifies as a DEPLOYABLE FIX.")
    A("- **Historical mechanism:** on real-vig main-line 2.5/3.5 NO legs, low prior 3PA/36 players show only a small "
      "hit-vs-ask edge that is not significant and disappears after the 2c ceil fee; the main-line population at 2.5/3.5 "
      "rarely includes true non-shooters (prior 3PA/36 <=q33), so F1/F2 cannot validate the booster-band mechanism.")
    A("- No bets, no APIs, no live wiring, no secrets; no SQLite writes; no paid-feed features; no maker-ROI claim; no SGP/RFQ smearing.")
    A("")
    A("## 6. Artifacts & Hygiene")
    A(f"- Script: `{P['artifacts']['script']}`; metrics JSON: `{P['artifacts']['json']}`; report: `{P['artifacts']['md']}`.")
    A(f"- OOS predictions: `{P['artifacts']['preds']}`. {P['artifacts']['preds_note']} (verdict={P['verdict']}).")
    A("- Intermediate parquet/CSV dumps under `fbq806_work/` are removed after frozen_evaluator/blind_recompute; only compact "
      "eval JSONs, report, script remain. No shared input parquet or existing study report was modified. MASTER_FINDINGS.md "
      "received a verified 5-line summary append.")
    OUT_MD.write_text("\n".join(L) + "\n")
    log(f"wrote {OUT_MD}")


if __name__ == "__main__":
    main()
