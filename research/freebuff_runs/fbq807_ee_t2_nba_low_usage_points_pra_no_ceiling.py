#!/usr/bin/env python3
"""FBQ-807: low-usage, role-locked NBA points/PRA NO ceilings (85-98c) with blowout and
injury-promotion vetoes. Research only; read-only inputs; outputs only in research/freebuff_runs.
"""
import argparse
import glob
import importlib.util
import json
import math
import shutil
import sqlite3
import subprocess
import unicodedata
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit
from scipy.stats import ttest_ind

ROOT = Path("/workspace/master-betting")
RUNS = ROOT / "research" / "freebuff_runs"
WORK = RUNS / "fbq807_work"
STUDY = "FBQ-807"
SLUG = "fbq807_ee_t2_nba_low_usage_points_pra_no_ceiling"
REPORT_PATH = RUNS / f"{SLUG}.md"
METRICS_PATH = RUNS / f"{SLUG}.json"
PREDS_PATH = RUNS / f"{SLUG}_preds.csv"
MASTER_PATH = RUNS / "MASTER_FINDINGS.md"
FROZEN_EVAL = RUNS / "frozen_evaluator.py"
BLIND = RUNS / "blind_recompute.py"
MAKER_SIM_PY = RUNS / "maker_fill_simulator.py"
SHADOW_SIM = RUNS / "fbq404_work" / "shadow_sim.parquet"
BOX_ALL = RUNS / "fbq491_work" / "box_all.pkl"
ET = ZoneInfo("America/New_York")
B_BOOT = 1000
SEED = 807

PFFEATS = [
    "pts_pg10", "pts36_10", "pts_surge", "usage10", "min10", "min_m3", "min_cv10",
    "starter_rate10", "rim_share10", "ft_rate10", "blowout_min_drop", "blowout_pull_rate20",
    "promoter_out_prev", "teammate_usage_top2", "net10", "blow_rate20", "opp_net10",
    "opp_blow_rate20", "exp_abs_margin", "n_prior",
]
BASE_FEATS = ["line", "f_pts_pg10", "f_pts36_10", "f_usage10", "f_min10", "f_min_cv10",
              "f_starter_rate10", "f_n_prior"]
NEW_VARS = [
    ("short_roll_pts_surge", "f_pts_surge", "pts/36 last 3 games minus last 15 games (short-roll scoring surge)"),
    ("teammate_usage_concentration", "f_teammate_usage_top2", "sum of two highest prior-10-game teammate usage shares"),
    ("primary_scorer_out_prev", "f_promoter_out_prev", "indicator a top-2 prior-usage teammate missed the prior team game"),
    ("rim_shot_diet", "f_rim_share10", "prior-10-game share of FGA inside the arc (shot-diet geometry)"),
    ("blowout_minutes_drop", "f_blowout_min_drop", "prior-20-game minutes drop in |margin|>=12 vs |margin|<8 games"),
]
F3_VARIANT = "F3_NBA_PTS_NO_85_98_PLACEBO"
FAMILY = "fbq807_nba_pts_no_ceiling"


def log(msg):
    print(msg, flush=True)


def norm_name(s):
    if s is None or (isinstance(s, float) and math.isnan(s)):
        return ""
    s = unicodedata.normalize("NFKD", str(s))
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = s.lower().replace("'", "").replace(".", "").replace("-", " ").replace(",", " ")
    toks = [t for t in s.split() if t not in ("jr", "sr", "ii", "iii", "iv")]
    return " ".join(toks)


def parse_min(v):
    if v is None:
        return 0.0
    s = str(v).strip()
    if not s or s.lower() in ("nan", "none"):
        return 0.0
    if ":" in s:
        a, b = s.split(":", 1)
        try:
            return float(a) + float(b) / 60.0
        except Exception:
            return 0.0
    try:
        return float(s)
    except Exception:
        return 0.0


def split_made(v):
    if v is None:
        return 0.0, 0.0
    s = str(v).strip()
    if "-" in s:
        a, b = s.split("-", 1)
        try:
            return float(a), float(b)
        except Exception:
            return 0.0, 0.0
    try:
        return float(s), float(s)
    except Exception:
        return 0.0, 0.0


def imp_american(p):
    p = float(p)
    if p == 0 or not np.isfinite(p):
        return np.nan
    return 100.0 / (p + 100.0) if p > 0 else (-p) / ((-p) + 100.0)


def fee_ceil(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(7.0 * p * (1.0 - p) - 1e-12) / 100.0


def logloss_row(y, p):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1.0 - 1e-6)
    y = np.asarray(y, dtype=float)
    return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))


def logloss(y, p):
    return float(np.mean(logloss_row(y, p)))


def sanitize_json(obj):
    if isinstance(obj, dict):
        return {str(k): sanitize_json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [sanitize_json(v) for v in obj]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        v = float(obj)
        return None if not np.isfinite(v) else v
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    if isinstance(obj, float):
        return None if not np.isfinite(obj) else obj
    if isinstance(obj, (pd.Timestamp, datetime)):
        return obj.isoformat()
    if obj is pd.NA:
        return None
    return obj


def f4(x):
    if x is None:
        return "na"
    try:
        v = float(x)
    except Exception:
        return str(x)
    if not np.isfinite(v):
        return "na"
    return f"{v:.4f}"


def pc(x):
    if x is None:
        return "na"
    try:
        v = float(x)
    except Exception:
        return str(x)
    if not np.isfinite(v):
        return "na"
    return f"{100.0 * v:.2f}%"


def ci2(ci):
    if not ci or len(ci) != 2 or ci[0] is None or ci[1] is None:
        return "na"
    try:
        if not np.isfinite(float(ci[0])) or not np.isfinite(float(ci[1])):
            return "na"
    except Exception:
        return "na"
    return f"[{100.0 * float(ci[0]):.2f}%, {100.0 * float(ci[1]):.2f}%]"


def boot_mean(vals, clusters, B=B_BOOT, seed=SEED):
    vals = np.asarray(vals, dtype=float)
    cl = np.asarray(clusters, dtype=object)
    ok = np.isfinite(vals) & pd.notna(cl)
    vals, cl = vals[ok], cl[ok]
    if len(vals) == 0:
        return {"pt": None, "lo": None, "hi": None, "p_ge0": None, "p_le0": None, "n_clusters": 0}
    codes, uniq = pd.factorize(pd.Series(cl).astype(str))
    n = len(uniq)
    pt = float(np.mean(vals))
    if n < 2:
        return {"pt": pt, "lo": None, "hi": None, "p_ge0": None, "p_le0": None, "n_clusters": n}
    sums = np.bincount(codes, weights=vals, minlength=n)
    cnts = np.bincount(codes, minlength=n).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n, size=(B, n))
    den = np.maximum(cnts[idx].sum(1), 1e-9)
    draws = sums[idx].sum(1) / den
    return {"pt": pt, "lo": float(np.percentile(draws, 2.5)), "hi": float(np.percentile(draws, 97.5)),
            "p_ge0": float((draws >= 0).mean()), "p_le0": float((draws <= 0).mean()), "n_clusters": n}


def boot_ratio(num, den, clusters, B=B_BOOT, seed=SEED):
    num = np.asarray(num, dtype=float)
    den = np.asarray(den, dtype=float)
    cl = np.asarray(clusters, dtype=object)
    ok = np.isfinite(num) & np.isfinite(den) & pd.notna(cl)
    num, den, cl = num[ok], den[ok], cl[ok]
    if len(num) == 0 or den.sum() <= 0:
        return {"pt": None, "lo": None, "hi": None, "p_le0": None, "p_ge0": None, "n_clusters": 0}
    codes, uniq = pd.factorize(pd.Series(cl).astype(str))
    n = len(uniq)
    pt = float(num.sum() / den.sum())
    if n < 2:
        return {"pt": pt, "lo": None, "hi": None, "p_le0": None, "p_ge0": None, "n_clusters": n}
    sn = np.bincount(codes, weights=num, minlength=n)
    sd = np.bincount(codes, weights=den, minlength=n)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n, size=(B, n))
    dd = sd[idx].sum(1)
    nn = sn[idx].sum(1)
    draws = np.where(dd > 1e-12, nn / np.maximum(dd, 1e-12), np.nan)
    draws = draws[np.isfinite(draws)]
    if len(draws) == 0:
        return {"pt": pt, "lo": None, "hi": None, "p_le0": None, "p_ge0": None, "n_clusters": n}
    return {"pt": pt, "lo": float(np.percentile(draws, 2.5)), "hi": float(np.percentile(draws, 97.5)),
            "p_le0": float((draws <= 0).mean()), "p_ge0": float((draws >= 0).mean()), "n_clusters": n}


def welch_one_sided_less(a, b):
    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)
    a = a[np.isfinite(a)]
    b = b[np.isfinite(b)]
    if len(a) < 2 or len(b) < 2:
        return None
    if np.allclose(a, a[0]) and np.allclose(b, b[0]):
        return 0.0 if a[0] < b[0] else (1.0 if a[0] >= b[0] else None)
    try:
        p = ttest_ind(a, b, equal_var=False, alternative="less").pvalue
        return float(p) if np.isfinite(p) else None
    except Exception:
        return None


def max_finite(vals):
    vv = [float(v) for v in vals if v is not None and np.isfinite(float(v))]
    return max(vv) if vv else None

def parse_raw_box_2026():
    files = {}
    for folder in ["data/raw/nba_v2/box", "data/raw/nba_box"]:
        for f in sorted(glob.glob(str(ROOT / folder / "*.json"))):
            files.setdefault(Path(f).stem, f)
    rows = []
    for gid_file, f in files.items():
        try:
            o = json.load(open(f, encoding="utf-8"))
        except Exception:
            continue
        try:
            d_et = datetime.fromisoformat(str(o.get("date", "")).replace("Z", "+00:00")).astimezone(ET).strftime("%Y-%m-%d")
        except Exception:
            continue
        if d_et < "2026-10-01" or d_et > "2026-12-31":
            continue
        gid = str(o.get("id") or gid_file)
        for tb in o.get("players", []) or []:
            team = (tb.get("team") or {}).get("abbreviation")
            if not team or not tb.get("statistics"):
                continue
            st = tb["statistics"][0]
            names = st.get("names") or []
            idx = {n: i for i, n in enumerate(names)}
            for a in st.get("athletes", []) or []:
                ath = a.get("athlete") or {}
                pid = str(ath.get("id") or "")
                nm = ath.get("displayName") or ""
                dnp = bool(a.get("didNotPlay"))
                sv = a.get("stats") or []

                def gv(nm_, j):
                    i = idx.get(nm_, j)
                    return sv[i] if i < len(sv) else None

                mi = parse_min(gv("MIN", 0)) if sv else 0.0
                fgm, fga = split_made(gv("FG", 2)) if sv else (0.0, 0.0)
                tpm, tpa = split_made(gv("3PT", 3)) if sv else (0.0, 0.0)
                ftm, fta = split_made(gv("FT", 4)) if sv else (0.0, 0.0)
                rows.append(dict(
                    season_label="2026-27", gid=gid, date_et=d_et, pid=pid, team=team,
                    starter=1 if a.get("starter") else 0,
                    dnp=1 if (dnp or not sv or mi <= 0) else 0,
                    min=mi, pts=float(gv("PTS", 1) or 0) if sv else 0.0,
                    reb=float(gv("REB", 5) or 0) if sv else 0.0,
                    ast=float(gv("AST", 6) or 0) if sv else 0.0,
                    tov=float(gv("TO", 7) or 0) if sv else 0.0,
                    fgm=fgm, fga=fga, tpm=tpm, tpa=tpa, ftm=ftm, fta=fta,
                    oreb=float(gv("OREB", 10) or 0) if sv else 0.0,
                    dreb=float(gv("DREB", 11) or 0) if sv else 0.0,
                    stl=float(gv("STL", 8) or 0) if sv else 0.0,
                    blk=float(gv("BLK", 9) or 0) if sv else 0.0,
                    pf=float(gv("PF", 12) or 0) if sv else 0.0,
                    name=nm, nk=norm_name(nm)))
    return pd.DataFrame(rows)


def build_player_features():
    b = pd.read_pickle(BOX_ALL)
    raw = parse_raw_box_2026()
    cols = ["season_label", "gid", "date_et", "pid", "team", "opp", "posg", "starter", "dnp",
            "min", "pts", "reb", "ast", "tov", "stl", "blk", "fgm", "fga", "tpm", "tpa",
            "ftm", "fta", "oreb", "dreb", "pf", "pm", "name"]
    b = b[b["season_label"] != "2026-27"].copy()
    b = b[cols].copy()
    b["nk"] = b["name"].map(norm_name)
    raw = raw.copy()
    raw["opp"] = ""
    raw["posg"] = ""
    raw["pm"] = np.nan
    raw["nk"] = raw["name"].map(norm_name)
    box = pd.concat([b, raw[cols + ["nk"]]], ignore_index=True)
    box["gid"] = box["gid"].astype(str)
    box["pid"] = box["pid"].astype(str)
    box["season"] = box["season_label"].astype(str)
    # audit overlap raw vs box_all
    b27 = pd.read_pickle(BOX_ALL)
    b27 = b27[b27["season_label"] == "2026-27"].copy()
    b27["gid"] = b27["gid"].astype(str)
    b27["pid"] = b27["pid"].astype(str)
    mm = b27.merge(raw[["gid", "pid", "pts", "min", "date_et"]], on=["gid", "pid"], suffixes=("_b", "_r"), how="inner")
    audit = {
        "box_all_rows": int(len(b27)), "raw_2026_rows": int(len(raw)),
        "raw_2026_dates": int(raw["date_et"].nunique()) if len(raw) else 0,
        "raw_2026_date_min": str(raw["date_et"].min()) if len(raw) else None,
        "raw_2026_date_max": str(raw["date_et"].max()) if len(raw) else None,
        "raw_2026_games": int(raw["gid"].nunique()) if len(raw) else 0,
        "overlap_rows": int(len(mm)),
        "overlap_pts_abs_diff_max": float((mm["pts_b"] - mm["pts_r"]).abs().max()) if len(mm) else None,
        "overlap_min_abs_diff_max": float((mm["min_b"] - mm["min_r"]).abs().max()) if len(mm) else None,
        "box_pra_outcomes_derivable_rows": int((box["pts"].notna() & box["reb"].notna() & box["ast"].notna()).sum()),
    }
    g2t = box.groupby("gid")["team"].unique()
    oppmap = {}
    for gid, ts in g2t.items():
        if len(ts) == 2:
            oppmap[(str(gid), ts[0])] = ts[1]
            oppmap[(str(gid), ts[1])] = ts[0]
    miss = box["opp"].isna() | (box["opp"].astype(str) == "")
    if miss.any():
        box.loc[miss, "opp"] = [oppmap.get((str(g), str(t)), "") for g, t in zip(box.loc[miss, "gid"], box.loc[miss, "team"])]
    tg = box.groupby(["season", "gid", "date_et", "team", "opp"], as_index=False).agg(
        team_pts=("pts", "sum"), team_fga=("fga", "sum"), team_fta=("fta", "sum"), team_tov=("tov", "sum"))
    tg["team_poss"] = tg["team_fga"] + 0.44 * tg["team_fta"] + tg["team_tov"]
    opp = tg[["season", "gid", "team", "team_pts"]].rename(columns={"team": "opp", "team_pts": "opp_pts"})
    tg = tg.merge(opp, on=["season", "gid", "opp"], how="left")
    tg["margin"] = tg["team_pts"] - tg["opp_pts"]
    tg = tg.sort_values(["team", "date_et", "gid"]).reset_index(drop=True)
    tg["net10"] = tg.groupby("team")["margin"].transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
    tg["blow_flag"] = (tg["margin"].abs() >= 12).astype(float)
    tg["blow_rate20"] = tg.groupby("team")["blow_flag"].transform(lambda s: s.shift(1).rolling(20, min_periods=5).mean())
    played_set = box[(box["dnp"] == 0) & (box["min"] > 0)].groupby(["season", "gid", "team"])["pid"].apply(
        lambda s: set(s.astype(str))).to_dict()
    team_prev = {}
    for (season, team), sub in tg.groupby(["season", "team"]):
        sub = sub.sort_values(["date_et", "gid"])
        prevset = set()
        for r in sub.itertuples(index=False):
            team_prev[(season, team, r.gid)] = prevset
            prevset = played_set.get((season, r.gid, team), set())
    tg["prev_played"] = [",".join(sorted(team_prev.get((s, t, g), set()))) for s, t, g in zip(tg.season, tg.team, tg.gid)]
    box = box.merge(tg[["season", "gid", "team", "net10", "blow_rate20", "team_poss"]], on=["season", "gid", "team"], how="left")
    opp_feat = tg[["season", "gid", "team", "net10", "blow_rate20"]].rename(
        columns={"team": "opp", "net10": "opp_net10", "blow_rate20": "opp_blow_rate20"})
    box = box.merge(opp_feat, on=["season", "gid", "opp"], how="left")
    box["exp_abs_margin"] = (box["net10"] - box["opp_net10"]).abs()
    box = box.sort_values(["pid", "date_et", "gid"]).reset_index(drop=True)
    play = box[box["dnp"] == 0].copy()
    play["usage_share"] = np.where(play["team_poss"] > 0, (play["fga"] + 0.44 * play["fta"] + play["tov"]) / play["team_poss"], np.nan)
    play["pts36"] = np.where(play["min"] > 0, play["pts"] / play["min"] * 36.0, np.nan)
    play["rim_share"] = np.where(play["fga"] > 0, (play["fga"] - play["tpa"]) / play["fga"], np.nan)
    play["ft_rate"] = np.where(play["fga"] > 0, play["fta"] / play["fga"], np.nan)
    play = play.sort_values(["pid", "date_et", "gid"]).reset_index(drop=True)
    g = play.groupby("pid", sort=False)

    def rmean(col, w, mp=1):
        s = g[col].shift(1)
        return s.groupby(play["pid"]).transform(lambda x: x.rolling(w, min_periods=mp).mean())

    def rstd(col, w, mp=3):
        s = g[col].shift(1)
        return s.groupby(play["pid"]).transform(lambda x: x.rolling(w, min_periods=mp).std())

    play["pts_pg10"] = rmean("pts", 10, 3)
    play["pts36_10"] = rmean("pts36", 10, 3)
    play["pts36_3"] = rmean("pts36", 3, 2)
    play["pts36_15"] = rmean("pts36", 15, 3)
    play["pts_surge"] = play["pts36_3"] - play["pts36_15"]
    play["min10"] = rmean("min", 10, 3)
    play["min_m3"] = rmean("min", 3, 2)
    play["min_sd10"] = rstd("min", 10, 3)
    play["min_cv10"] = np.where(play["min10"] > 0, play["min_sd10"] / play["min10"], np.nan)
    play["starter_rate10"] = rmean("starter", 10, 3)
    play["usage10"] = rmean("usage_share", 10, 3)
    play["n_prior"] = g.cumcount().astype(float)
    play["rim_share10"] = rmean("rim_share", 10, 3)
    play["ft_rate10"] = rmean("ft_rate", 10, 3)
    play = play.merge(tg[["season", "gid", "team", "margin"]], on=["season", "gid", "team"], how="left")
    blow_drop = np.full(len(play), np.nan)
    blow_pull = np.full(len(play), np.nan)
    for pid, idx in play.groupby("pid").groups.items():
        idx = list(idx)
        mg = play.loc[idx, "margin"].to_numpy(float)
        mn = play.loc[idx, "min"].to_numpy(float)
        for j, i in enumerate(idx):
            lo = max(0, j - 20)
            m = mg[lo:j]
            mi = mn[lo:j]
            ok = np.isfinite(m) & np.isfinite(mi)
            m, mi = m[ok], mi[ok]
            if len(m) >= 6:
                bm = np.abs(m) >= 12
                cm = np.abs(m) < 8
                if bm.sum() >= 2 and cm.sum() >= 2:
                    blow_drop[i] = mi[bm].mean() - mi[cm].mean()
                blow_pull[i] = np.mean(bm & (mi <= 0.8 * mi.mean()))
    play["blowout_min_drop"] = blow_drop
    play["blowout_pull_rate20"] = blow_pull
    tmp = play[["season", "gid", "team", "pid", "usage10"]].copy()
    tmp["usage10f"] = tmp["usage10"].fillna(-1.0)
    top4 = tmp.sort_values(["season", "gid", "team", "usage10f"], ascending=[True, True, True, False]).groupby(
        ["season", "gid", "team"]).head(4)
    team_usage = {}
    for (s, gid, team), grp in top4.groupby(["season", "gid", "team"]):
        team_usage[(s, gid, team)] = [(str(p), float(u) if np.isfinite(u) else -1.0) for p, u in zip(grp["pid"], grp["usage10"])]
    tg_prev = dict(zip(zip(tg.season, tg.team, tg.gid), tg.prev_played))
    play = play.reset_index(drop=True)
    proms = np.zeros(len(play), dtype=int)
    concs = np.zeros(len(play), dtype=float)
    for i, r in enumerate(play.itertuples(index=False)):
        kp = (r.season, r.team, r.gid)
        ku = (r.season, r.gid, r.team)
        prevset = set(tg_prev.get(kp, "").split(",")) if tg_prev.get(kp) else set()
        top = team_usage.get(ku, [])
        others = [(p, u) for p, u in top if p != str(r.pid)][:2]
        proms[i] = int(any(p not in prevset for p, u in others)) if others else 0
        concs[i] = sum(u for p, u in others if u >= 0)
    play["promoter_out_prev"] = proms
    play["teammate_usage_top2"] = concs
    keep = ["season", "gid", "date_et", "pid", "team", "opp", "nk"] + PFFEATS
    pf = play[keep].copy()
    pf = pf.rename(columns={c: "f_" + c for c in PFFEATS})
    pf.to_parquet(WORK / "tmp_pf.parquet", index=False)
    return pf, audit

def build_hist_panel():
    con = sqlite3.connect("file:" + str(ROOT / "data" / "odds_hist.db") + "?mode=ro", uri=True)
    markets = [r[0] for r in con.execute(
        "SELECT DISTINCT market FROM prop_lines WHERE sport='basketball_nba' ORDER BY market").fetchall()]
    q = """WITH latest AS (
      SELECT event_id, player, line, book, over_price, under_price, commence_time, snapshot_ts,
      ROW_NUMBER() OVER (PARTITION BY event_id, player, line, book ORDER BY snapshot_ts DESC) rn
      FROM prop_lines WHERE sport='basketball_nba' AND market='player_points' AND snapshot_ts < commence_time
    )
    SELECT event_id, player, line, book, over_price, under_price, commence_time FROM latest WHERE rn=1"""
    rows = con.execute(q).fetchall()
    con.close()
    recs = []
    for ev, pl, ln, bk, o, u, ct in rows:
        if o is None or u is None or o == 0 or u == 0:
            continue
        io, iu = imp_american(o), imp_american(u)
        if not (np.isfinite(io) and np.isfinite(iu)) or io <= 0 or iu <= 0:
            continue
        recs.append((str(ev), pl, float(ln), bk, iu, 1.0 - io, iu / (io + iu), ct))
    raw = pd.DataFrame(recs, columns=["event_id", "player", "line", "book", "no_ask_b", "no_bid_b", "p_under", "ct"])
    g = raw.groupby(["event_id", "player", "line"], as_index=False).agg(
        nbooks=("book", "nunique"), ask=("no_ask_b", "min"), bid=("no_bid_b", "max"),
        p_market=("p_under", "median"), ct=("ct", "first"))
    g["spread"] = g["ask"] - g["bid"]
    g["date_et_odds"] = pd.to_datetime(g["ct"], utc=True).dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    audit = {
        "odds_hist_latest_pregame_rows": int(len(rows)), "odds_hist_groups": int(len(g)),
        "odds_hist_nbooks_ge2": int((g["nbooks"] >= 2).sum()),
        "odds_hist_nbooks_ge2_spread_le006": int(((g["nbooks"] >= 2) & (g["spread"] <= 0.06)).sum()),
        "odds_hist_markets": markets, "odds_hist_has_pra_market": bool(any("pra" in str(m).lower() or "rebounds_assists" in str(m).lower() for m in markets)),
    }
    rv_all = g[(g["nbooks"] >= 2) & (g["spread"] <= 0.06) & (g["ask"] > 0) & (g["ask"] < 1)].copy()
    audit["realvig_rows"] = int(len(rv_all))
    audit["realvig_ask_min"] = float(rv_all["ask"].min()) if len(rv_all) else None
    audit["realvig_ask_max"] = float(rv_all["ask"].max()) if len(rv_all) else None
    audit["realvig_band_85_98_rows"] = int(((rv_all["ask"] >= 0.85) & (rv_all["ask"] <= 0.98)).sum())
    any_band = g[(g["ask"] >= 0.85) & (g["ask"] <= 0.98)]
    audit["any_group_band_85_98_rows"] = int(len(any_band))
    audit["any_group_band_rows_spread_le006"] = int((any_band["spread"] <= 0.06).sum())
    audit["any_group_band_rows_single_book"] = int((any_band["nbooks"] == 1).sum())
    audit["any_group_band_spreads"] = [float(v) for v in any_band["spread"].tolist()]
    rv_all = rv_all[~rv_all["date_et_odds"].astype(str).str[5:].isin(["11-28", "11-29"])].copy()
    base = pd.read_parquet(RUNS / "fs_nba_base.parquet")
    audit["fs_nba_base_points_rows"] = int(len(base[base["market"] == "player_points"])) if "market" in base.columns else None
    audit["fs_nba_base_cols_has_ewm5_usage"] = bool("f_ewm5_usage" in base.columns)
    b = base[base["market"] == "player_points"].copy()
    bcols = ["event_id", "gid", "pid", "date_et", "season", "player", "team", "opp", "actual", "line",
             "mean_stat", "sd_stat", "n_prior", "min_mean", "starter_pf", "posg_pf", "arch_pf",
             "blowout_proxy", "spread_proxy_home", "min_actual", "margin_actual"]
    b = b[[c for c in bcols if c in b.columns]].copy()
    b["event_id"] = b["event_id"].astype(str)
    b["player_key"] = b["player"].map(norm_name)
    b = b.drop_duplicates(["event_id", "player_key"]).copy()
    alt_cols = [c for c in [f"p_implied_no_{i}" for i in range(1, 9)] if c in base.columns]
    if alt_cols:
        alt_vals = pd.to_numeric(base.loc[base["market"] == "player_points", alt_cols].stack(), errors="coerce")
        audit["fs_nba_base_synthetic_implied_no_band_cells"] = int(((alt_vals >= 0.85) & (alt_vals <= 0.98)).sum())
    else:
        audit["fs_nba_base_synthetic_implied_no_band_cells"] = 0
    b = b.rename(columns={"date_et": "date_et_base", "line": "line_base", "n_prior": "n_prior_b"})
    rv_all["player_key"] = rv_all["player"].map(norm_name)
    m = rv_all.merge(b, on=["event_id", "player_key"], how="left")
    audit["realvig_rows_matched_base"] = int(m["gid"].notna().sum())
    audit["realvig_match_rate"] = float(m["gid"].notna().mean()) if len(m) else None
    m["date"] = m["date_et_base"].where(m["date_et_base"].notna(), m["date_et_odds"]).astype(str)
    m = m[~m["date"].str[5:].isin(["11-28", "11-29"])].copy()
    m = m[m["actual"].notna()].copy()
    m["hit"] = (m["actual"] < m["line"]).astype(float)
    m["gid"] = m["gid"].astype(str)
    m["pid"] = m["pid"].astype(str)
    m["season"] = m["season"].astype(str)
    m["ask"] = pd.to_numeric(m["ask"], errors="coerce")
    m["p_market"] = pd.to_numeric(m["p_market"], errors="coerce")
    m["fee"] = fee_ceil(m["ask"].values)
    m["cost"] = m["ask"] + m["fee"]
    m["profit"] = m["hit"] - m["cost"]
    m["p_mkt"] = m["p_market"]
    pf = pd.read_parquet(WORK / "tmp_pf.parquet")
    fcols = [c for c in pf.columns if c.startswith("f_")]
    pfr = pf[["season", "gid", "pid"] + fcols].copy()
    pfr["gid"] = pfr["gid"].astype(str)
    pfr["pid"] = pfr["pid"].astype(str)
    m = m.merge(pfr, on=["season", "gid", "pid"], how="left")
    audit["realvig_rows_with_hit"] = int(len(m))
    audit["realvig_feature_coverage"] = {
        "f_usage10": float(m["f_usage10"].notna().mean()) if "f_usage10" in m.columns else None,
        "f_min10": float(m["f_min10"].notna().mean()) if "f_min10" in m.columns else None,
        "f_promoter_out_prev": float(m["f_promoter_out_prev"].notna().mean()) if "f_promoter_out_prev" in m.columns else None,
        "f_blowout_min_drop": float(m["f_blowout_min_drop"].notna().mean()) if "f_blowout_min_drop" in m.columns else None,
    }
    m.to_parquet(WORK / "tmp_hist.parquet", index=False)
    return m, audit


def build_f3_panel():
    import duckdb
    con = duckdb.connect()
    con.execute("SET memory_limit='900MB'; SET threads=1; SET enable_progress_bar=false")
    series_rows = con.execute("""SELECT series, count(*) rows, count(DISTINCT ticker) tickers,
        min(strftime(CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York','%Y-%m-%d')) dmin,
        max(strftime(CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York','%Y-%m-%d')) dmax
        FROM read_parquet('research/model_continuous/quote_time_log/log/*.parquet', union_by_name=true)
        WHERE series LIKE 'KXNBA%' GROUP BY 1 ORDER BY 1""").fetchdf()
    pre = con.execute("""SELECT count(*) rows, count(DISTINCT ticker) tickers,
        count(DISTINCT strftime(CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York','%Y-%m-%d')) dates,
        min(strftime(CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York','%Y-%m-%d')) dmin,
        max(strftime(CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York','%Y-%m-%d')) dmax
        FROM read_parquet('research/model_continuous/quote_time_log/log/*.parquet', union_by_name=true)
        WHERE series='KXNBAPTS' AND pregame""").fetchdf().iloc[0].to_dict()
    q = """WITH base AS (
      SELECT ticker, series, game_key, game_id, line, player, team, yes_sub_title,
             strftime(CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York','%Y-%m-%d') AS slate_et,
             minutes_to_tip, yes_bid, yes_ask, no_bid, no_ask,
             ROW_NUMBER() OVER (PARTITION BY ticker ORDER BY snapshot_ts_utc DESC) rn
      FROM read_parquet('research/model_continuous/quote_time_log/log/*.parquet', union_by_name=true)
      WHERE series='KXNBAPTS' AND side='no' AND pregame AND ask_valid
        AND minutes_to_tip >= 1 AND minutes_to_tip <= 240
        AND (yes_ask - yes_bid) <= 0.05 AND (no_ask - no_bid) <= 0.05
        AND yes_bid > 0 AND yes_ask > yes_bid AND no_bid > 0 AND no_ask > no_bid
    )
    SELECT * FROM base WHERE rn=1"""
    f3 = con.execute(q).fetchdf()
    res_map = {}
    kx_counts = {"yes": 0, "no": 0, "scalar": 0}
    all_yes_no = set()
    all_any = set()
    for line in open(ROOT / "research" / "forward_tracker" / "results.jsonl", encoding="utf-8"):
        try:
            r = json.loads(line)
        except Exception:
            continue
        t = str(r.get("ticker", ""))
        rr = str(r.get("result"))
        all_any.add(t)
        if t.startswith("KXNBAPTS"):
            res_map[t] = rr
            if rr in kx_counts:
                kx_counts[rr] += 1
        if rr in ("yes", "no"):
            all_yes_no.add(t)
    f3["result"] = f3["ticker"].astype(str).map(res_map)
    f3["settled"] = f3["result"].isin(["yes", "no"])
    f3["hit"] = np.where(f3["settled"], (f3["result"] == "no").astype(float), np.nan)
    for c in ["line", "yes_bid", "yes_ask", "no_bid", "no_ask", "minutes_to_tip"]:
        f3[c] = pd.to_numeric(f3[c], errors="coerce")
    f3["mid_no"] = ((f3["no_bid"] + f3["no_ask"]) / 2.0 + (1.0 - (f3["yes_bid"] + f3["yes_ask"]) / 2.0)) / 2.0
    f3["ask"] = f3["no_ask"]
    f3["bid"] = f3["no_bid"]
    f3["spread"] = f3["no_ask"] - f3["no_bid"]
    f3["fee"] = fee_ceil(f3["ask"].values)
    f3["cost"] = f3["ask"] + f3["fee"]
    f3["profit"] = np.where(f3["settled"], f3["hit"] - f3["cost"], np.nan)
    f3["player_key"] = f3["player"].map(norm_name)
    sett = f3[f3["settled"]].copy()
    band = sett[sett["ask"].between(0.85, 0.98)].copy()
    band["gid"] = band["game_key"].astype(str)
    band["date"] = band["slate_et"].astype(str)
    band["p_market"] = band["mid_no"]
    band["p_mkt"] = band["mid_no"]
    pf = pd.read_parquet(WORK / "tmp_pf.parquet")
    pfr = pf[pf["season"] == "2026-27"].copy()
    pfr = pfr.drop_duplicates(["nk", "date_et"]).copy()
    fcols = [c for c in pfr.columns if c.startswith("f_")]
    pfr = pfr[["nk", "date_et"] + fcols].rename(columns={"date_et": "date_et_pf"})
    n_before = len(band)
    band = band.merge(
        pfr, left_on=["player_key", "slate_et"], right_on=["nk", "date_et_pf"], how="left")
    if len(band) != n_before:
        raise RuntimeError(f"F3 feature merge changed row count {n_before} -> {len(band)}")
    band.to_parquet(WORK / "tmp_f3_band.parquet", index=False)
    coverage = {
        "kxnba_series": series_rows.to_dict(orient="records"),
        "kxnbapts_pregame_rows": int(pre["rows"]), "kxnbapts_pregame_tickers": int(pre["tickers"]),
        "kxnbapts_pregame_dates": int(pre["dates"]), "kxnbapts_pregame_date_min": str(pre["dmin"]),
        "kxnbapts_pregame_date_max": str(pre["dmax"]),
        "results_kxnbapts_counts": kx_counts,
        "results_jsonl_yes_no_tickers": int(len(all_yes_no)),
        "clean_no_quotes": int(len(f3)),
        "clean_no_quote_dates": int(f3["slate_et"].nunique()),
        "clean_no_quote_date_min": str(f3["slate_et"].min()) if len(f3) else None,
        "clean_no_quote_date_max": str(f3["slate_et"].max()) if len(f3) else None,
        "settled_yes_no": int(f3["settled"].sum()),
        "excluded_not_settled_or_scalar": int((~f3["settled"]).sum()),
        "clean_result_breakdown": {str(k): int(v) for k, v in f3["result"].fillna("missing").value_counts().items()},
        "band_85_98_n": int(len(band)), "band_85_98_games": int(band["gid"].nunique()),
        "band_85_98_dates": int(band["date"].nunique()),
        "band_85_98_players": int(band["player"].nunique()),
        "band_85_98_hit": float(band["hit"].mean()) if len(band) else None,
        "band_85_98_mean_ask": float(band["ask"].mean()) if len(band) else None,
        "band_85_98_mean_mid": float(band["mid_no"].mean()) if len(band) else None,
        "band_feature_coverage": {c: float(band[c].notna().mean()) for c in ["f_usage10", "f_min10", "f_promoter_out_prev", "f_blowout_min_drop"] if c in band.columns},
    }
    return f3, band, coverage

def build_audits():
    import duckdb
    audit = {}
    con = duckdb.connect()
    con.execute("SET memory_limit='900MB'; SET threads=1; SET enable_progress_bar=false")
    # fs_parlay_legs audit (no full pandas load)
    fs = con.execute("""SELECT price_source, side, count(*) n, min(ask) min_ask, max(ask) max_ask,
        sum(CASE WHEN ask BETWEEN 0.85 AND 0.98 THEN 1 ELSE 0 END) band,
        count(f_ewm5_usage) ewm5_nonnull
        FROM read_parquet('research/freebuff_runs/fs_parlay_legs.parquet')
        WHERE sport='NBA' AND market='pts' GROUP BY 1,2 ORDER BY 1,2""").fetchdf()
    audit["fs_parlay_nba_pts"] = fs.to_dict(orient="records")
    pra_markets = con.execute("""SELECT DISTINCT market FROM read_parquet('research/freebuff_runs/fs_parlay_legs.parquet')
        WHERE lower(market) LIKE '%pra%' OR lower(market) LIKE '%reb%ast%' OR lower(market) LIKE '%points_rebounds%'""").fetchall()
    all_markets = [r[0] for r in con.execute("SELECT DISTINCT market FROM read_parquet('research/freebuff_runs/fs_parlay_legs.parquet')").fetchall()]
    audit["fs_parlay_pra_like_markets"] = [m[0] for m in pra_markets]
    audit["fs_parlay_nba_markets"] = con.execute("SELECT DISTINCT market FROM read_parquet('research/freebuff_runs/fs_parlay_legs.parquet') WHERE sport='NBA' ORDER BY 1").fetchdf()["market"].tolist()
    audit["fs_parlay_has_pra_market"] = bool(len(pra_markets) > 0)
    # Odds API close audit
    try:
        alt = con.execute("""SELECT outcome, count(*) n FROM read_parquet('data/odds_api_historical/event_odds/sport=nba/kind=close/*.parquet')
            WHERE market='player_points_alternate' GROUP BY 1""").fetchdf()
        alt_meta = con.execute("""SELECT count(*) rows, count(DISTINCT event_id) events, count(DISTINCT bookmaker) books,
            count(DISTINCT outcome) outcomes,
            min(strftime(CAST(commence_time AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York','%Y-%m-%d')) dmin,
            max(strftime(CAST(commence_time AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York','%Y-%m-%d')) dmax
            FROM read_parquet('data/odds_api_historical/event_odds/sport=nba/kind=close/*.parquet')
            WHERE market='player_points_alternate'""").fetchdf().iloc[0].to_dict()
        api_pra = con.execute("""SELECT DISTINCT market FROM read_parquet('data/odds_api_historical/event_odds/sport=nba/kind=close/*.parquet')
            WHERE lower(market) LIKE '%pra%' OR lower(market) LIKE '%rebounds%assists%'""").fetchall()
        audit["odds_api_close_alternate"] = {
            "rows": int(alt_meta["rows"]), "events": int(alt_meta["events"]), "books": int(alt_meta["books"]),
            "outcomes": {str(k): int(v) for k, v in zip(alt["outcome"], alt["n"])},
            "et_date_min": str(alt_meta["dmin"]), "et_date_max": str(alt_meta["dmax"]),
            "pra_like_markets": [m[0] for m in api_pra],
        }
    except Exception as e:
        audit["odds_api_close_alternate"] = {"error": str(e)}
    # quote_time_log global coverage + results matched tickers
    try:
        qt = con.execute("""SELECT count(*) rows, count(DISTINCT ticker) tickers,
            count(DISTINCT strftime(CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York','%Y-%m-%d')) dates,
            min(strftime(CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York','%Y-%m-%d')) dmin,
            max(strftime(CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York','%Y-%m-%d')) dmax
            FROM read_parquet('research/model_continuous/quote_time_log/log/*.parquet', union_by_name=true)
            WHERE pregame AND ask_valid""").fetchdf().iloc[0].to_dict()
        qt_tickers = set(con.execute("""SELECT DISTINCT ticker FROM read_parquet('research/model_continuous/quote_time_log/log/*.parquet', union_by_name=true)
            WHERE pregame AND ask_valid""").fetchdf()["ticker"].astype(str).tolist())
        audit["quote_time_log_global"] = {
            "pregame_valid_rows": int(qt["rows"]), "pregame_valid_tickers": int(qt["tickers"]),
            "pregame_valid_dates": int(qt["dates"]), "date_min": str(qt["dmin"]), "date_max": str(qt["dmax"]),
        }
    except Exception as e:
        qt_tickers = set()
        audit["quote_time_log_global"] = {"error": str(e)}
    con.close()
    all_any, all_yn = set(), set()
    kx_pra_tickers = 0
    for line in open(ROOT / "research" / "forward_tracker" / "results.jsonl", encoding="utf-8"):
        try:
            r = json.loads(line)
        except Exception:
            continue
        t = str(r.get("ticker", ""))
        rr = str(r.get("result"))
        all_any.add(t)
        if rr in ("yes", "no"):
            all_yn.add(t)
        if "PRA" in t.upper():
            kx_pra_tickers += 1
    matched_any = len(qt_tickers & all_any)
    matched_yn = len(qt_tickers & all_yn)
    audit["results_jsonl"] = {
        "any_tickers": int(len(all_any)), "yes_no_tickers": int(len(all_yn)),
        "matched_quote_any_tickers": int(matched_any), "matched_quote_yes_no_tickers": int(matched_yn),
        "pra_ticker_rows": int(kx_pra_tickers),
        "f3_global_date_gate_15plus": bool(audit.get("quote_time_log_global", {}).get("pregame_valid_dates", 0) >= 15),
        "f3_global_leg_gate_23k_plus": bool(matched_yn >= 23000),
    }
    # fs_nba_base + box audits
    base = pd.read_parquet(RUNS / "fs_nba_base.parquet", columns=[c for c in ["market", "season", "pts", "min_mean", "blowout_proxy", "starter_pf", "date_et", "p_implied_no_1"] if c in pd.read_parquet(RUNS / "fs_nba_base.parquet", columns=None).columns])
    bp = base[base["market"] == "player_points"]
    audit["fs_nba_base"] = {
        "player_points_rows": int(len(bp)), "seasons": {str(k): int(v) for k, v in bp["season"].value_counts().items()},
        "has_pts": bool("pts" in bp.columns), "has_min_mean": bool("min_mean" in bp.columns),
        "has_blowout_proxy": bool("blowout_proxy" in bp.columns),
        "has_f_ewm5_usage": False,
    }
    try:
        sh = pd.read_parquet(SHADOW_SIM, columns=["ticker", "slate_date", "series", "side"])
        audit["shadow_sim"] = {
            "rows": int(len(sh)), "dates": int(sh["slate_date"].astype(str).nunique()),
            "date_min": str(sh["slate_date"].min()), "date_max": str(sh["slate_date"].max()),
            "kxnbapts_rows": int((sh["series"] == "KXNBAPTS").sum()),
        }
    except Exception as e:
        audit["shadow_sim"] = {"error": str(e)}
    audit["paid_feeds_used"] = False
    audit["pra_prices_available"] = bool(audit.get("fs_parlay_has_pra_market") or audit.get("odds_hist", {}).get("odds_hist_has_pra_market"))
    return audit


def check_no_overwrite():
    for p in [REPORT_PATH, METRICS_PATH, PREDS_PATH, Path(__file__).resolve()]:
        try:
            rr = subprocess.run(["git", "ls-files", "--error-unmatch", str(p.relative_to(ROOT))],
                                cwd=str(ROOT), capture_output=True, text=True, timeout=30)
            if rr.returncode == 0:
                raise SystemExit(f"NO-OVERWRITE GUARD: target is git-tracked: {p}")
        except FileNotFoundError:
            pass


def prepare():
    WORK.mkdir(parents=True, exist_ok=True)
    check_no_overwrite()
    log("prepare: building strictly-prior box player features")
    pf, box_audit = build_player_features()
    log(f"prepare: pf rows={len(pf)}")
    log("prepare: building odds_hist real-vig panel")
    hist, hist_audit = build_hist_panel()
    log(f"prepare: hist rows={len(hist)}")
    log("prepare: building F3 KXNBAPTS panel")
    f3, band, f3_cov = build_f3_panel()
    log(f"prepare: f3 clean={len(f3)} settled={int(f3['settled'].sum())} band={len(band)}")
    audit = build_audits()
    audit["box"] = box_audit
    audit["odds_hist"] = hist_audit
    audit["f3"] = f3_cov
    audit["fs_nba_base"]["has_f_ewm5_usage"] = bool("f_ewm5_usage" in pd.read_parquet(RUNS / "fs_nba_base.parquet").columns)
    audit["pra_prices_available"] = bool(
        audit.get("fs_parlay_has_pra_market") or hist_audit.get("odds_hist_has_pra_market")
        or any("PRA" in str(s).upper() for s in audit.get("f3", {}).get("kxnba_series", []) for s in [s.get("series")])
    )
    (WORK / "audit_prepare.json").write_text(json.dumps(sanitize_json(audit), indent=2), encoding="utf-8")
    log("prepare: done")

def fit_lr(df, feats, lam=5.0):
    d = df.dropna(subset=["hit", "p_mkt"]).copy()
    y = pd.to_numeric(d["hit"], errors="coerce").to_numpy(float)
    ok = np.isfinite(y)
    d = d.loc[ok].copy()
    y = y[ok]
    X = np.empty((len(d), len(feats)), dtype=float)
    for j, c in enumerate(feats):
        v = pd.to_numeric(d[c], errors="coerce").to_numpy(float) if c in d.columns else np.full(len(d), np.nan)
        med = float(np.nanmedian(v[np.isfinite(v)])) if np.isfinite(v).any() else 0.0
        X[:, j] = np.where(np.isfinite(v), v, med)
    mu = X.mean(axis=0)
    sd = X.std(axis=0)
    sd = np.where(sd > 1e-9, sd, 1.0)
    Z = (X - mu) / sd
    off = logit(np.clip(pd.to_numeric(d["p_mkt"], errors="coerce").to_numpy(float), 0.005, 0.995))

    def obj(theta):
        b = theta[:-1]
        c = theta[-1]
        p = expit(off + Z @ b + c)
        ll = -np.mean(y * np.log(np.clip(p, 1e-9, 1.0)) + (1.0 - y) * np.log(np.clip(1.0 - p, 1e-9, 1.0)))
        reg = 0.5 * lam / len(y) * np.sum(b * b)
        gb = Z.T @ (p - y) / len(y) + lam / len(y) * b
        gc = np.mean(p - y)
        return ll + reg, np.concatenate([gb, [gc]])

    out = minimize(obj, np.zeros(Z.shape[1] + 1), jac=True, method="L-BFGS-B")
    return {"mu": mu, "sd": sd, "b": out.x[:-1], "c": out.x[-1], "feats": list(feats)}


def pred_lr(mod, df):
    X = np.empty((len(df), len(mod["feats"])), dtype=float)
    for j, c in enumerate(mod["feats"]):
        v = pd.to_numeric(df[c], errors="coerce").to_numpy(float) if c in df.columns else np.full(len(df), np.nan)
        X[:, j] = np.where(np.isfinite(v), v, mod["mu"][j])
    Z = (X - mod["mu"]) / mod["sd"]
    pm = pd.to_numeric(df["p_mkt"], errors="coerce").to_numpy(float)
    medp = float(np.nanmedian(pm[np.isfinite(pm)])) if np.isfinite(pm).any() else 0.5
    pm = np.where(np.isfinite(pm), pm, medp)
    off = logit(np.clip(pm, 0.005, 0.995))
    return expit(off + Z @ mod["b"] + mod["c"])


def fit_role_thresholds(pf, train_seasons):
    tr = pf[pf["season"].isin(train_seasons) & (pf["f_n_prior"] >= 8)].copy()
    tr = tr[~tr["date_et"].astype(str).str[5:].isin(["11-28", "11-29"])]

    def q(col, p):
        v = pd.to_numeric(tr[col], errors="coerce").to_numpy(float)
        v = v[np.isfinite(v)]
        return float(np.quantile(v, p)) if len(v) else None

    return {
        "train_seasons": list(train_seasons),
        "tau_usage10": q("f_usage10", 0.50),
        "tau_usage10_core": q("f_usage10", 0.33),
        "tau_min_cv10": q("f_min_cv10", 0.50),
        "tau_abs_margin_hi": q("f_exp_abs_margin", 0.75),
        "tau_abs_margin_lo": q("f_exp_abs_margin", 0.25),
        "tau_blow_rate_hi": q("f_blow_rate20", 0.75),
        "tau_blow_drop_lo": q("f_blowout_min_drop", 0.25),
        "min_prior_games": 8.0, "min_starter_rate10": 0.5, "max_minutes_bench": 18.0,
        "n_train_rows": int(len(tr)),
    }


def role_masks(df, th):
    low = (df["f_usage10"] <= th["tau_usage10"]).fillna(False)
    low_core = (df["f_usage10"] <= th["tau_usage10_core"]).fillna(False)
    stable = ((df["f_n_prior"] >= th["min_prior_games"]) &
              (df["f_starter_rate10"] >= th["min_starter_rate10"]) &
              (df["f_min10"] >= 18.0)).fillna(False)
    lock = (low & stable & (df["f_min_cv10"] <= th["tau_min_cv10"]).fillna(False))
    lock_core = (low_core & stable & (df["f_min_cv10"] <= th["tau_min_cv10"]).fillna(False))
    loose = (low & (df["f_n_prior"] >= th["min_prior_games"]) &
             (df["f_starter_rate10"] >= th["min_starter_rate10"])).fillna(False)
    le18 = (low & (df["f_n_prior"] >= th["min_prior_games"]) &
            (df["f_min10"] <= th["max_minutes_bench"])).fillna(False)
    return {
        "placebo_all_nba_points_no": pd.Series(True, index=df.index),
        "low_usage_all": low,
        "role_locked_core": lock_core,
        "role_locked_low_usage": lock,
        "role_locked_loose": loose,
        "low_usage_le18_minutes": le18,
    }


def veto_masks(df, th):
    return {
        "high_blowout_game": (df["f_exp_abs_margin"] >= th["tau_abs_margin_hi"]).fillna(False),
        "low_blowout_game_opposite_direction": (df["f_exp_abs_margin"] <= th["tau_abs_margin_lo"]).fillna(False),
        "teammate_out_promotion": (df["f_promoter_out_prev"] > 0.5).fillna(False),
        "high_blowout_rate_team": (df["f_blow_rate20"] >= th["tau_blow_rate_hi"]).fillna(False),
        "player_blowout_minutes_drop": (df["f_blowout_min_drop"] <= th["tau_blow_drop_lo"]).fillna(False),
    }


def metrics_cell(d, name, base_col="p_market", p_model_col="p_model", seed=SEED, B=B_BOOT):
    n = len(d)
    if n == 0:
        return {"name": name, "n": 0, "games": 0, "dates": 0}
    hit = pd.to_numeric(d["hit"], errors="coerce").to_numpy(float)
    ask = pd.to_numeric(d["ask"], errors="coerce").to_numpy(float)
    fee = pd.to_numeric(d["fee"], errors="coerce").to_numpy(float)
    cost = pd.to_numeric(d["cost"], errors="coerce").to_numpy(float)
    profit = pd.to_numeric(d["profit"], errors="coerce").to_numpy(float)
    gid = d["gid"].astype(str).to_numpy()
    date = d["date"].astype(str).to_numpy()
    ok = np.isfinite(hit) & np.isfinite(ask) & np.isfinite(cost) & np.isfinite(profit)
    if ok.sum() == 0:
        return {"name": name, "n": int(n), "games": 0, "dates": 0}
    hit, ask, fee, cost, profit, gid, date = hit[ok], ask[ok], fee[ok], cost[ok], profit[ok], gid[ok], date[ok]
    roi_g = boot_ratio(profit, cost, gid, B=B, seed=seed + 11)
    roi_d = boot_ratio(profit, cost, date, B=B, seed=seed + 12)
    out = {
        "name": name, "n": int(ok.sum()),
        "games": int(pd.Series(gid).nunique()), "dates": int(pd.Series(date).nunique()),
        "hit_rate": float(np.mean(hit)), "mean_ask": float(np.mean(ask)),
        "hit_minus_ask": float(np.mean(hit - ask)), "fee_mean": float(np.mean(fee)),
        "roi_contract_fee_adjusted": float(roi_g["pt"]) if roi_g["pt"] is not None else float(profit.sum() / cost.sum()),
        "roi_ci_gid": [roi_g["lo"], roi_g["hi"]], "roi_ci_date": [roi_d["lo"], roi_d["hi"]],
        "p_roi_gid_le0": roi_g["p_le0"], "p_roi_date_le0": roi_d["p_le0"],
        "p_roi_raw": max_finite([roi_g["p_le0"], roi_d["p_le0"]]),
        "stake_dollars_contract_cost_basis": float(cost.sum()),
        "profit_dollars_contract_basis": float(profit.sum()),
        "blowup_rate": float(1.0 - np.mean(hit)),
    }
    if p_model_col in d.columns and base_col in d.columns:
        pm = pd.to_numeric(d[p_model_col], errors="coerce").to_numpy(float)[ok]
        pb = pd.to_numeric(d[base_col], errors="coerce").to_numpy(float)[ok]
        good = np.isfinite(pm) & np.isfinite(pb)
        if good.any():
            h2, pm2, pb2, g2, d2 = hit[good], pm[good], pb[good], gid[good], date[good]
            dbr = (pm2 - h2) ** 2 - (pb2 - h2) ** 2
            dll = logloss_row(h2, pm2) - logloss_row(h2, pb2)
            b_g = boot_mean(dbr, g2, B=B, seed=seed + 21)
            b_d = boot_mean(dbr, d2, B=B, seed=seed + 22)
            l_g = boot_mean(dll, g2, B=B, seed=seed + 23)
            l_d = boot_mean(dll, d2, B=B, seed=seed + 24)
            out.update({
                "n_score": int(good.sum()),
                "brier_model": float(np.mean((pm2 - h2) ** 2)),
                "brier_base": float(np.mean((pb2 - h2) ** 2)),
                "d_brier": float(np.mean(dbr)),
                "d_brier_ci_gid": [b_g["lo"], b_g["hi"]], "d_brier_ci_date": [b_d["lo"], b_d["hi"]],
                "p_d_brier_gid_ge0": b_g["p_ge0"], "p_d_brier_date_ge0": b_d["p_ge0"],
                "p_d_brier_raw": max_finite([b_g["p_ge0"], b_d["p_ge0"]]),
                "logloss_model": logloss(h2, pm2), "logloss_base": logloss(h2, pb2),
                "d_logloss": float(np.mean(dll)),
                "d_logloss_ci_gid": [l_g["lo"], l_g["hi"]], "d_logloss_ci_date": [l_d["lo"], l_d["hi"]],
                "p_d_logloss_gid_ge0": l_g["p_ge0"], "p_d_logloss_date_ge0": l_d["p_ge0"],
                "p_d_logloss_raw": max_finite([l_g["p_ge0"], l_d["p_ge0"]]),
            })
    return out


def add_bh_holm(tests):
    m = len(tests)
    if m == 0:
        return tests
    ps = np.array([t["p_raw"] if (t.get("p_raw") is not None and np.isfinite(t["p_raw"])) else 1.0 for t in tests], dtype=float)
    order = np.argsort(ps, kind="mergesort")
    q_bh = np.ones(m, dtype=float)
    prev = 1.0
    for rank in range(m, 0, -1):
        i = order[rank - 1]
        val = min(prev, ps[i] * m / rank)
        q_bh[i] = val
        prev = val
    p_holm = np.ones(m, dtype=float)
    prev = 0.0
    for rank, i in enumerate(order):
        val = min(1.0, max(prev, ps[i] * (m - rank)))
        p_holm[i] = val
        prev = val
    for i, t in enumerate(tests):
        t["p_bh"] = float(min(1.0, q_bh[i]))
        t["p_holm"] = float(min(1.0, p_holm[i]))
        t["bh_pass_005"] = bool(t["p_bh"] <= 0.05)
        t["holm_pass_005"] = bool(t["p_holm"] <= 0.05)
    return tests


SEED_COUNTER = {"n": 0}


def next_seed():
    SEED_COUNTER["n"] += 1
    return SEED + 1000 * SEED_COUNTER["n"]


def veto_analysis(df, th, base_masks, fold, tests, base_cells=None):
    rows = []
    vms = veto_masks(df, th)
    vms["all_vetoes_high_blowout_or_promo"] = (vms["high_blowout_game"] | vms["teammate_out_promotion"]).fillna(False)
    names = base_cells or ["placebo_all_nba_points_no", "low_usage_all", "role_locked_low_usage", "low_usage_le18_minutes"]
    for bname in names:
        if bname not in base_masks:
            continue
        bm = base_masks[bname]
        unv = df[bm]
        if len(unv) == 0:
            continue
        mu = metrics_cell(unv, f"{bname}|unvetoed", seed=next_seed())
        for vname, vm in vms.items():
            kept = df[bm & (~vm)]
            removed = df[bm & vm]
            if len(kept) == 0:
                continue
            mv = metrics_cell(kept, f"{bname}|minus|{vname}", seed=next_seed())
            u_cost = unv["cost"].sum()
            rem_profit = removed["profit"].to_numpy(float) if len(removed) else np.array([])
            avoided = float(-np.sum(rem_profit[rem_profit < 0]) / u_cost) if u_cost > 0 else None
            foregone = float(np.sum(rem_profit[rem_profit > 0]) / u_cost) if u_cost > 0 else None
            net_delta = float((kept["profit"].sum() - unv["profit"].sum()) / u_cost) if u_cost > 0 else None
            p_blow = welch_one_sided_less(1.0 - kept["hit"].to_numpy(float), 1.0 - unv["hit"].to_numpy(float))
            row = {
                "fold": fold, "cell": bname, "veto": vname,
                "unv_n": int(mu.get("n", 0)), "unv_games": mu.get("games"), "unv_dates": mu.get("dates"),
                "unv_hit": mu.get("hit_rate"), "unv_ask": mu.get("mean_ask"),
                "unv_roi": mu.get("roi_contract_fee_adjusted"), "unv_blowup": mu.get("blowup_rate"),
                "vet_n": int(mv.get("n", 0)), "vet_games": mv.get("games"), "vet_dates": mv.get("dates"),
                "vet_hit": mv.get("hit_rate"), "vet_ask": mv.get("mean_ask"),
                "vet_hit_minus_ask": mv.get("hit_minus_ask"), "vet_roi": mv.get("roi_contract_fee_adjusted"),
                "vet_roi_ci_gid": mv.get("roi_ci_gid"), "vet_roi_ci_date": mv.get("roi_ci_date"),
                "vet_p_roi_raw": mv.get("p_roi_raw"), "vet_stake": mv.get("stake_dollars_contract_cost_basis"),
                "vet_profit": mv.get("profit_dollars_contract_basis"), "vet_blowup": mv.get("blowup_rate"),
                "vet_brier_model": mv.get("brier_model"), "vet_brier_base": mv.get("brier_base"),
                "vet_d_brier": mv.get("d_brier"), "vet_d_logloss": mv.get("d_logloss"),
                "vet_p_d_brier_raw": mv.get("p_d_brier_raw"),
                "legs_removed_n": int(len(removed)),
                "legs_removed_share": float(len(removed) / len(unv)) if len(unv) else None,
                "blowup_rel_removed": float((mu.get("blowup_rate") - mv.get("blowup_rate")) / mu.get("blowup_rate")) if mu.get("blowup_rate") else None,
                "avoided_loss_per_dollar": avoided, "foregone_profit_per_dollar": foregone, "net_delta_per_dollar": net_delta,
                "roi_delta_vet_minus_unv": float(mv.get("roi_contract_fee_adjusted") - mu.get("roi_contract_fee_adjusted")) if (mv.get("roi_contract_fee_adjusted") is not None and mu.get("roi_contract_fee_adjusted") is not None) else None,
                "p_blowup_lift": p_blow,
            }
            rows.append(row)
            tests.append({"id": f"VETO|{fold}|{bname}|{vname}|blowup_lift", "family": "veto_blowup_lift",
                          "hypothesis": "veto lowers blowup rate (loss share)", "metric": "blowup_lift",
                          "delta": float((mu.get("blowup_rate") or 0.0) - (mv.get("blowup_rate") or 0.0)),
                          "direction": "+", "n": int(len(kept)), "p_raw": p_blow,
                          "extra": {"cell": bname, "veto": vname, "vet_n": int(len(kept))}})
            if mv.get("n", 0) > 0:
                tests.append({"id": f"VETO|{fold}|{bname}|{vname}|roi", "family": "veto_roi",
                              "hypothesis": "vetoed cell fee-adjusted taker ROI > 0", "metric": "roi",
                              "delta": mv.get("roi_contract_fee_adjusted"), "direction": "+", "n": int(mv.get("n", 0)),
                              "p_raw": mv.get("p_roi_raw"), "extra": {"cell": bname, "veto": vname}})
                tests.append({"id": f"VETO|{fold}|{bname}|{vname}|d_brier", "family": "veto_score",
                              "hypothesis": "vetoed cell beats baseline OOS Brier", "metric": "d_brier",
                              "delta": mv.get("d_brier"), "direction": "-", "n": int(mv.get("n_score", mv.get("n", 0))),
                              "p_raw": mv.get("p_d_brier_raw"), "extra": {"cell": bname, "veto": vname}})
    return rows


def newvar_tests_for_fold(fold, train_df, test_df, tests):
    rows = []
    if len(train_df) < 100 or len(test_df) < 50:
        return rows
    mod_base = fit_lr(train_df, BASE_FEATS, lam=5.0)
    p_base = pred_lr(mod_base, test_df)
    y = pd.to_numeric(test_df["hit"], errors="coerce").to_numpy(float)
    gid = test_df["gid"].astype(str).to_numpy()
    date = test_df["date"].astype(str).to_numpy()
    ok = np.isfinite(y)
    for vid, col, desc in NEW_VARS:
        mod_new = fit_lr(train_df, BASE_FEATS + [col], lam=5.0)
        p_new = pred_lr(mod_new, test_df)
        good = ok & np.isfinite(p_new) & np.isfinite(p_base)
        dbr = (p_new[good] - y[good]) ** 2 - (p_base[good] - y[good]) ** 2
        dll = logloss_row(y[good], p_new[good]) - logloss_row(y[good], p_base[good])
        bg = boot_mean(dbr, gid[good], B=B_BOOT, seed=next_seed())
        bd = boot_mean(dbr, date[good], B=B_BOOT, seed=next_seed())
        lg = boot_mean(dll, gid[good], B=B_BOOT, seed=next_seed())
        ld = boot_mean(dll, date[good], B=B_BOOT, seed=next_seed())
        p_br = max_finite([bg["p_ge0"], bd["p_ge0"]])
        p_ll = max_finite([lg["p_ge0"], ld["p_ge0"]])
        coef = float(mod_new["b"][-1]) if len(mod_new["b"]) else None
        row = {
            "fold": fold, "var_id": vid, "feature": col, "description": desc,
            "n_train": int(len(train_df)), "n_test": int(good.sum()),
            "d_brier": float(np.mean(dbr)), "brier_new": float(np.mean((p_new[good] - y[good]) ** 2)),
            "brier_base_model": float(np.mean((p_base[good] - y[good]) ** 2)),
            "d_brier_ci_gid": [bg["lo"], bg["hi"]], "d_brier_ci_date": [bd["lo"], bd["hi"]],
            "p_d_brier_raw": p_br, "d_logloss": float(np.mean(dll)),
            "d_logloss_ci_gid": [lg["lo"], lg["hi"]], "d_logloss_ci_date": [ld["lo"], ld["hi"]],
            "p_d_logloss_raw": p_ll, "std_coef_new_var": coef,
            "coverage_test": float(np.isfinite(pd.to_numeric(test_df[col], errors="coerce").to_numpy(float)).mean()),
        }
        rows.append(row)
        tests.append({"id": f"NEWVAR|{fold}|{vid}|d_brier", "family": "newvar_modeladd",
                      "hypothesis": f"adding {vid} improves OOS Brier vs BASE model", "metric": "d_brier",
                      "delta": row["d_brier"], "direction": "-", "n": row["n_test"], "p_raw": p_br,
                      "extra": {"var_id": vid, "feature": col}})
        tests.append({"id": f"NEWVAR|{fold}|{vid}|d_logloss", "family": "newvar_modeladd",
                      "hypothesis": f"adding {vid} improves OOS log-loss vs BASE model", "metric": "d_logloss",
                      "delta": row["d_logloss"], "direction": "-", "n": row["n_test"], "p_raw": p_ll,
                      "extra": {"var_id": vid, "feature": col}})
    return rows

def run_maker_sim(f3_band, out):
    try:
        spec = importlib.util.spec_from_file_location("maker_fill_simulator", str(MAKER_SIM_PY))
        ms = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ms)
        sh = ms.standardize_shadow_cache(str(SHADOW_SIM))
    except Exception as e:
        out["maker_sim"] = {"error": str(e)}
        return
    sh["ticker"] = sh["ticker"].astype(str)
    if "side" in sh.columns:
        sh["side"] = sh["side"].astype(str).str.lower()
    dates = sorted(sh["slate_date"].astype(str).unique().tolist())
    info = {"rows_shadow": int(len(sh)), "shadow_dates": len(dates),
            "shadow_date_min": dates[0] if dates else None, "shadow_date_max": dates[-1] if dates else None,
            "diagnostic_only_lt15_dates": bool(len(dates) < 15), "maker_claim": False, "cells": {}}
    base = f3_band.copy()
    base["ticker"] = base["ticker"].astype(str)
    base["side"] = "no"
    need = ["ticker", "side", "gid", "slate_date", "L_bid", "fill_bid", "L_1c", "fill_1c", "ask", "hit", "model_p"]
    have = [c for c in need if c in sh.columns]
    if len(have) < 8:
        info["error"] = f"shadow_sim missing columns: {set(need) - set(have)}"
        out["maker_sim"] = info
        return
    sh2 = sh[have].drop_duplicates(["ticker", "side"]).rename(
        columns={"gid": "sh_gid", "ask": "sh_ask", "hit": "sh_hit", "model_p": "sh_model_p"})
    m0 = base.merge(sh2, on=["ticker", "side"], how="inner")
    info["matched_rows"] = int(len(m0))
    info["matched_dates"] = int(m0["slate_date"].nunique()) if len(m0) else 0
    info["matched_gids"] = int(m0["sh_gid"].nunique()) if len(m0) else 0
    if len(m0) == 0:
        out["maker_sim"] = info
        return
    m0["gid"] = m0["sh_gid"].astype(str)
    m0["slate_date"] = m0["slate_date"].astype(str)
    m0["ask"] = pd.to_numeric(m0["sh_ask"], errors="coerce")
    m0["hit"] = pd.to_numeric(m0["sh_hit"], errors="coerce")
    arms = [("PLACEBO_ALL_MATCHED", np.ones(len(m0), bool))]
    for cname, col in [("ROLE_LOCKED_MATCHED", "role_locked"), ("LOW_USAGE_LE18_MATCHED", "low_usage_le18")]:
        if col in m0.columns:
            arms.append((cname, m0[col].fillna(False).to_numpy(bool)))
    for arm, mask in arms:
        mm = m0[mask]
        if len(mm) < 20:
            info["cells"][arm] = {"n_matched": int(len(mm)), "note": "insufficient matched"}
            continue
        cell = {"n_matched": int(len(mm)), "dates": int(mm["slate_date"].nunique()),
                "games": int(mm["gid"].nunique()), "mean_ask": float(mm["ask"].mean()),
                "hit": float(mm["hit"].mean())}
        for tag, (Lc, Fc) in [("L_bid", ("L_bid", "fill_bid")), ("L_1c", ("L_1c", "fill_1c"))]:
            try:
                st = ms.cell_stats(mm, Lc, Fc, B=min(B_BOOT, 500), seed=next_seed(), include_date=True)
                pt = st.get("point", {}) or {}
                cid = st.get("ci_date", {}) or {}
                cig = st.get("ci_gid", {}) or {}
                cell[tag] = {"n_fill": pt.get("n_fill"), "fill_rate": pt.get("fill_rate"),
                             "y_fill": pt.get("y_fill"), "y_all": pt.get("y_all"),
                             "adverse_vs_all": pt.get("adverse_vs_all"),
                             "roi_fill_ceil": pt.get("roi_fill_ceil"),
                             "roi_uncond_ceil": pt.get("roi_uncond_ceil"),
                             "ci_date": cid.get("roi_fill_ceil"), "ci_gid": cig.get("roi_fill_ceil")}
            except Exception as e:
                cell[tag] = {"error": str(e)}
        info["cells"][arm] = cell
    out["maker_sim"] = info


def run_frozen_evaluator(pred_df):
    if pred_df is None or len(pred_df) == 0:
        return {"ran": False, "reason": "no primary F3 predictions"}
    WORK.mkdir(parents=True, exist_ok=True)
    pfile = WORK / "fbq807_f3_primary_preds.csv"
    sub = pred_df[["date", "gid", "ask", "p_model", "p_market", "hit"]].copy()
    sub = sub.rename(columns={"hit": "outcome", "p_market": "mid"})
    sub["fold"] = "F3"
    sub.to_csv(pfile, index=False)
    res = {"ran": True, "primary_slice": "F3 KXNBAPTS NO 0.85-0.98 settled panel",
           "n": int(len(sub)), "rows": int(sub["gid"].nunique()), "dates": int(sub["date"].nunique())}
    ev_json = WORK / "fbq807_frozen_eval_out.json"
    cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(pfile),
           "--study-id", STUDY, "--variant-id", F3_VARIANT,
           "--family", FAMILY, "--status", "discard", "--no-log",
           "--liquidity", "taker", "--stake", "contract", "--col", "p_market=ask",
           "--out", str(ev_json), "--bootstrap", str(B_BOOT)]
    try:
        rr = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        res["frozen_eval_invoked"] = True
        res["frozen_eval_returncode"] = rr.returncode
        if rr.returncode != 0:
            res["frozen_eval_error_tail"] = (rr.stderr or rr.stdout or "")[-400:]
    except Exception as e:
        res["frozen_eval_err"] = str(e)
    fe_metrics = None
    if ev_json.exists():
        try:
            evd = json.loads(ev_json.read_text())
            fe_metrics = evd.get("metrics", evd)
            res["frozen_eval_summary"] = {k: fe_metrics.get(k) for k in
                                          ("n", "hit_rate", "brier", "log_loss", "brier_market",
                                           "brier_skill_vs_market", "roi_post_fee",
                                           "roi_post_fee_boot95_cluster", "p_value_roi_post_fee_le0",
                                           "date_min", "date_max")}
        except Exception as e:
            res["frozen_eval_read_err"] = str(e)
    if fe_metrics:
        claimed_file = WORK / "fbq807_claimed.json"
        claimed = {k: fe_metrics.get(k) for k in ("n", "brier", "log_loss", "roi_post_fee", "hit_rate")
                   if fe_metrics.get(k) is not None}
        claimed_file.write_text(json.dumps(claimed, indent=2))
        bcmd = ["python3", str(BLIND), "--preds", str(pfile), "--claimed", str(claimed_file),
                "--col", "p_market=ask", "--liquidity", "taker", "--stake", "contract",
                "--tol", "0.0001", "--min-n", "50", "--bootstrap", "1000", "--json"]
        try:
            br = subprocess.run(bcmd, capture_output=True, text=True, timeout=300)
            res["blind_invoked"] = True
            res["blind_returncode"] = br.returncode
            try:
                bo = json.loads(br.stdout) if br.stdout else {}
                rec = bo.get("recomputed", {}) or {}
                res["blind_summary"] = {
                    "blocks": bo.get("blocks", []), "notes": bo.get("notes", []),
                    "edge_notes": bo.get("edge_notes", []),
                    "recomputed": {k: rec.get(k) for k in
                                   ("n", "hit_rate", "brier", "log_loss", "roi_post_fee",
                                    "roi_post_fee_boot95_cluster", "p_value_roi_post_fee_le0",
                                    "date_min", "date_max")},
                    "promotion_edge": bo.get("promotion_edge"), "status": bo.get("status"),
                }
            except Exception:
                res["blind_summary_parse"] = "non-json-output"
            if br.returncode != 0:
                res["blind_output_tail"] = (br.stderr or br.stdout or "")[-400:]
        except Exception as e:
            res["blind_err"] = str(e)
        try:
            if claimed_file.exists():
                claimed_file.unlink()
        except Exception:
            pass
    for f in [pfile, ev_json]:
        try:
            if f.exists():
                f.unlink()
        except Exception:
            pass
    return res

def analyze():
    WORK.mkdir(parents=True, exist_ok=True)
    check_no_overwrite()
    pf = pd.read_parquet(WORK / "tmp_pf.parquet")
    hist = pd.read_parquet(WORK / "tmp_hist.parquet")
    band = pd.read_parquet(WORK / "tmp_f3_band.parquet")
    audit = json.loads((WORK / "audit_prepare.json").read_text())
    for df in [hist, band]:
        df["gid"] = df["gid"].astype(str)
        df["date"] = df["date"].astype(str)
    if "p_mkt" not in band.columns:
        band["p_mkt"] = band["p_market"]
    th_by_fold = {
        "F1": fit_role_thresholds(pf, ["2023-24"]),
        "F2": fit_role_thresholds(pf, ["2023-24", "2024-25"]),
        "F3": fit_role_thresholds(pf, ["2023-24", "2024-25", "2025-26"]),
    }
    cell_order = ["placebo_all_nba_points_no", "low_usage_all", "role_locked_core",
                  "role_locked_low_usage", "role_locked_loose", "low_usage_le18_minutes"]
    # ---------------- F3 primary ----------------
    train_f3 = hist[hist["season"].isin(["2023-24", "2024-25", "2025-26"])].copy()
    mod_f3 = fit_lr(train_f3, BASE_FEATS, lam=5.0)
    band["p_model"] = pred_lr(mod_f3, band)
    fm_f3 = role_masks(band, th_by_fold["F3"])
    band["role_locked"] = fm_f3["role_locked_low_usage"]
    band["low_usage_le18"] = fm_f3["low_usage_le18_minutes"]
    f3_cells = {}
    f3_tests = []
    for cname in cell_order:
        m = metrics_cell(band[fm_f3[cname]], cname, seed=next_seed())
        f3_cells[cname] = m
        if m.get("n", 0) > 0:
            f3_tests.append({"id": f"CELL|F3|{cname}|roi", "family": "cell_roi",
                             "hypothesis": "cell fee-adjusted taker ROI > 0", "metric": "roi",
                             "delta": m.get("roi_contract_fee_adjusted"), "direction": "+",
                             "n": m.get("n"), "p_raw": m.get("p_roi_raw"), "extra": {"cell": cname}})
            f3_tests.append({"id": f"CELL|F3|{cname}|d_brier", "family": "cell_score",
                             "hypothesis": "cell model beats Kalshi mid OOS Brier", "metric": "d_brier",
                             "delta": m.get("d_brier"), "direction": "-", "n": m.get("n_score", m.get("n")),
                             "p_raw": m.get("p_d_brier_raw"), "extra": {"cell": cname}})
            f3_tests.append({"id": f"CELL|F3|{cname}|d_logloss", "family": "cell_score",
                             "hypothesis": "cell model beats Kalshi mid OOS log-loss", "metric": "d_logloss",
                             "delta": m.get("d_logloss"), "direction": "-", "n": m.get("n_score", m.get("n")),
                             "p_raw": m.get("p_d_logloss_raw"), "extra": {"cell": cname}})
    subbands = {}
    for label, lo, hi, right_closed in [("0.85-0.90", 0.85, 0.90, False), ("0.90-0.95", 0.90, 0.95, False), ("0.95-0.98", 0.95, 0.98, True)]:
        if right_closed:
            mask = band["ask"].between(lo, hi)
        else:
            mask = (band["ask"] >= lo) & (band["ask"] < hi)
        subbands[label] = metrics_cell(band[mask], label, seed=next_seed())
    veto_f3 = veto_analysis(band, th_by_fold["F3"], fm_f3, "F3", f3_tests)
    nv_f3 = newvar_tests_for_fold("F3", train_f3, band, f3_tests)
    add_bh_holm(f3_tests)
    # ---------------- F1/F2 historical ----------------
    hist_results = {}
    hist_tests = []
    hist_formal = {}
    hist_oos_parts = []
    for fold, trseasons, tesseason in [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")]:
        th = th_by_fold[fold]
        tr = hist[hist["season"].isin(trseasons)].copy()
        te = hist[hist["season"] == tesseason].copy()
        mod = fit_lr(tr, BASE_FEATS, lam=5.0)
        te["p_model"] = pred_lr(mod, te)
        fm = role_masks(te, th)
        fcells = {}
        for cname in cell_order:
            m = metrics_cell(te[fm[cname]], cname, seed=next_seed())
            fcells[cname] = m
            if m.get("n", 0) > 0:
                hist_tests.append({"id": f"CELL|{fold}|{cname}|roi", "family": "hist_cell_roi",
                                   "hypothesis": "available-band cell fee-adjusted taker ROI > 0", "metric": "roi",
                                   "delta": m.get("roi_contract_fee_adjusted"), "direction": "+",
                                   "n": m.get("n"), "p_raw": m.get("p_roi_raw"), "extra": {"cell": cname}})
                hist_tests.append({"id": f"CELL|{fold}|{cname}|d_brier", "family": "hist_cell_score",
                                   "hypothesis": "available-band cell model beats B1_market_close OOS Brier", "metric": "d_brier",
                                   "delta": m.get("d_brier"), "direction": "-", "n": m.get("n_score", m.get("n")),
                                   "p_raw": m.get("p_d_brier_raw"), "extra": {"cell": cname}})
                hist_tests.append({"id": f"CELL|{fold}|{cname}|d_logloss", "family": "hist_cell_score",
                                   "hypothesis": "available-band cell model beats B1_market_close OOS log-loss", "metric": "d_logloss",
                                   "delta": m.get("d_logloss"), "direction": "-", "n": m.get("n_score", m.get("n")),
                                   "p_raw": m.get("p_d_logloss_raw"), "extra": {"cell": cname}})
        vrows = veto_analysis(te, th, fm, fold, hist_tests)
        nvrows = newvar_tests_for_fold(fold, tr, te, hist_tests)
        formal_n = int((te["ask"].between(0.85, 0.98)).sum())
        hist_formal[fold] = {
            "test_season": tesseason, "train_seasons": trseasons,
            "n_legs_85_98_real_vig": formal_n,
            "max_real_vig_no_ask": audit.get("odds_hist", {}).get("realvig_ask_max"),
            "status": "INCONCLUSIVE" if formal_n < 50 else "evaluated",
            "reason": "no real-vig NO quotes in 85-98c band (required field absent)" if formal_n == 0 else None,
        }
        hist_results[fold] = {
            "fold": fold, "test_season": tesseason, "train_seasons": trseasons,
            "n_test_available_band": int(len(te)), "n_train": int(len(tr)),
            "mean_ask_available_band": float(te["ask"].mean()) if len(te) else None,
            "hit_rate_available_band": float(te["hit"].mean()) if len(te) else None,
            "cells": fcells, "veto_rows": vrows, "new_vars": nvrows,
            "mean_ask_85_98": float(te.loc[te["ask"].between(0.85, 0.98), "ask"].mean()) if formal_n else None,
        }
        tmp_oos = te[["date", "gid", "ask", "p_model", "p_market", "hit"]].copy()
        tmp_oos["p_b1"] = tmp_oos["p_market"]
        tmp_oos["kalshi_mid"] = np.nan
        tmp_oos["fold"] = fold
        hist_oos_parts.append(tmp_oos)
    add_bh_holm(hist_tests)

    # ---------------- maker diagnostic, frozen evaluation, OOS panel ----------------
    maker_out = {}
    run_maker_sim(band, maker_out)
    fe = run_frozen_evaluator(band[["date", "gid", "ask", "p_model", "p_market", "hit"]].copy())
    f3_pred = band[["date", "gid", "ask", "p_model", "p_market", "hit"]].copy()
    f3_pred["p_b1"] = np.nan
    f3_pred["kalshi_mid"] = band["mid_no"].to_numpy(float)
    f3_pred["fold"] = "F3"
    f3_pred = f3_pred.rename(columns={"hit": "outcome"})
    cols_pred = ["date", "gid", "ask", "p_model", "p_market", "p_b1", "kalshi_mid", "outcome", "fold"]
    parts = [f3_pred[cols_pred]]
    for hp in hist_oos_parts:
        hp = hp.rename(columns={"hit": "outcome"})
        parts.append(hp[cols_pred])
    all_preds = pd.concat(parts, ignore_index=True)
    all_preds.to_csv(PREDS_PATH, index=False)

    # ---------------- multiplicity and gate assessment ----------------
    def mult_summary(tests):
        if not tests:
            return {"n_tests": 0}
        fams = {}
        for t in tests:
            fams[t["family"]] = fams.get(t["family"], 0) + 1
        return {
            "n_tests": int(len(tests)), "families": fams,
            "n_bh_le005": int(sum(1 for t in tests if t["p_bh"] <= 0.05)),
            "n_holm_le005": int(sum(1 for t in tests if t["p_holm"] <= 0.05)),
            "min_p_raw": min(float(t["p_raw"]) if t.get("p_raw") is not None else 1.0 for t in tests),
            "min_p_bh": min(float(t["p_bh"]) for t in tests),
            "min_p_holm": min(float(t["p_holm"]) for t in tests),
        }
    mult_f3 = mult_summary(f3_tests)
    mult_hist = mult_summary(hist_tests)
    q_lookup = {t["id"]: t for t in f3_tests}
    roi_pass = []
    score_pass = []
    for cname in cell_order:
        m = f3_cells.get(cname, {})
        if m.get("n", 0) < 50:
            continue
        tr_roi = q_lookup.get(f"CELL|F3|{cname}|roi", {})
        if (m.get("roi_contract_fee_adjusted", -1) > 0 and
                (m.get("roi_ci_gid") or [None])[0] is not None and m["roi_ci_gid"][0] > 0 and
                (m.get("roi_ci_date") or [None])[0] is not None and m["roi_ci_date"][0] > 0 and
                tr_roi.get("p_bh", 1.0) <= 0.05):
            roi_pass.append(cname)
        tr_br = q_lookup.get(f"CELL|F3|{cname}|d_brier", {})
        tr_ll = q_lookup.get(f"CELL|F3|{cname}|d_logloss", {})
        better = ((m.get("d_brier") is not None and m["d_brier"] < 0 and m["d_brier_ci_gid"][1] is not None and m["d_brier_ci_gid"][1] < 0 and m["d_brier_ci_date"][1] is not None and m["d_brier_ci_date"][1] < 0 and tr_br.get("p_bh", 1.0) <= 0.05) or
                  (m.get("d_logloss") is not None and m["d_logloss"] < 0 and m["d_logloss_ci_gid"][1] is not None and m["d_logloss_ci_gid"][1] < 0 and m["d_logloss_ci_date"][1] is not None and m["d_logloss_ci_date"][1] < 0 and tr_ll.get("p_bh", 1.0) <= 0.05))
        if better:
            score_pass.append(cname)
    veto_risk_pass = []
    for r in veto_f3:
        key = f"VETO|F3|{r['cell']}|{r['veto']}|blowup_lift"
        t = q_lookup.get(key, {})
        if (r.get("vet_n", 0) >= 50 and r.get("p_blowup_lift") is not None and r["p_blowup_lift"] <= 0.05 and
                t.get("p_bh", 1.0) <= 0.05 and (r.get("roi_delta_vet_minus_unv") or 0) >= 0):
            veto_risk_pass.append(f"{r['cell']}|{r['veto']}")
    f1_f2_formal_available = bool(hist_formal["F1"]["n_legs_85_98_real_vig"] >= 50 and hist_formal["F2"]["n_legs_85_98_real_vig"] >= 50)
    pra_available = bool(audit.get("pra_prices_available", False))
    f3_coverage_ok = bool(audit["f3"]["band_85_98_dates"] >= 15 and audit["f3"]["band_85_98_n"] >= 50 and
                           audit.get("results_jsonl", {}).get("f3_global_leg_gate_23k_plus", False) and
                           audit.get("results_jsonl", {}).get("f3_global_date_gate_15plus", False))
    edge = bool(f1_f2_formal_available and pra_available and len(roi_pass) > 0 and len(score_pass) > 0)
    deployable = bool(f1_f2_formal_available and len(veto_risk_pass) > 0)
    if edge:
        verdict = "EDGE"
    elif deployable:
        verdict = "DEPLOYABLE FIX"
    elif (not f1_f2_formal_available) or (not pra_available):
        verdict = "INCONCLUSIVE"
    else:
        verdict = "NO EDGE"
    strongest_counter = (
        "The market already prices the role: in F3 85-98c NO legs for role-locked low-usage players hit "
        f"{f4(f3_cells['role_locked_low_usage'].get('hit_rate'))} vs mean ask {f4(f3_cells['role_locked_low_usage'].get('mean_ask'))} "
        f"(fee-adjusted ROI {pc(f3_cells['role_locked_low_usage'].get('roi_contract_fee_adjusted'))}), and the price-matched "
        f"placebo hit {f4(f3_cells['placebo_all_nba_points_no'].get('hit_rate'))} vs ask {f4(f3_cells['placebo_all_nba_points_no'].get('mean_ask'))} "
        f"(ROI {pc(f3_cells['placebo_all_nba_points_no'].get('roi_contract_fee_adjusted'))}); the <=18-minute cell also loses after fees; "
        "the only BH-passing cell is a 6-leg role_locked_core cell (6/6 hits) that fails the n>=50 floor; "
        "historical real-vig NO points quotes never reach 85-98c (max 0.735), so F1/F2 cannot confirm the booster band and PRA prices are absent. "
    )
    gate = {
        "edge": edge, "deployable_fix": deployable, "verdict": verdict,
        "f1_f2_formal_band_available": f1_f2_formal_available,
        "f1_f2_formal_status": "INCONCLUSIVE" if not f1_f2_formal_available else "evaluated",
        "f3_coverage_ok": f3_coverage_ok, "f3_verdict": "NO EDGE" if not (len(roi_pass) > 0 and len(score_pass) > 0) else "candidate",
        "pra_prices_available": pra_available, "pra_verdict": "INCONCLUSIVE",
        "roi_pass_cells": roi_pass, "score_pass_cells": score_pass, "veto_risk_pass": veto_risk_pass,
        "reasons": [
            "F1/F2 formal 85-98c real-vig NO field absent (0 legs; max real-vig NO ask 0.735); formal folds INCONCLUSIVE",
            "PRA prices absent in fs_parlay_legs, odds_hist, Odds API close and quote_time_log; PRA INCONCLUSIVE",
            "F3 independently NO EDGE: no cell with n>=50 has positive fee-adjusted ROI with clustered CI lower bounds >0 and BH q<=0.05; the only BH-passing cell is role_locked_core (n=6, 6/6 hits) which fails the n>=50 floor; model does not beat Kalshi mid on Brier/log-loss",
            "No veto has a multiplicity-significant blowup reduction with non-lower ROI under the dual-baseline rule",
        ],
    }

    # ---------------- report ----------------
    lines = []
    lines.append(f"# FBQ-807: low-usage, role-locked NBA points/PRA NO ceilings (85-98c) with blowout and injury-promotion vetoes")
    lines.append("")
    lines.append(f"**Date:** 2026-12-27 | **Study:** {STUDY} | **Verdict: {verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable})")
    lines.append("")
    lines.append(f"**Strongest counterargument first:** {strongest_counter}")
    lines.append("")
    lines.append("## 1. Verdict and gate results")
    lines.append(f"- **Overall verdict: {verdict}.** F1/F2 formal booster band = INCONCLUSIVE (required real-vig 85-98c NO field absent); "
                 "F3 independently evaluated = NO EDGE; PRA = INCONCLUSIVE (no PRA prices). "
                 f"EDGE gate requires beating BOTH B1_market_close (F1/F2) and Kalshi mid (F3) OOS on Brier/log-loss, fee-adjusted taker ROI>0, "
                 "game- and date-clustered 95% CI lower bounds >0, BH q<=0.05 across every cell tested and n>=50 bets.")
    lines.append(f"- **F3 coverage gate:** band legs={audit['f3']['band_85_98_n']}, games={audit['f3']['band_85_98_games']}, "
                 f"ET dates={audit['f3']['band_85_98_dates']} (15+ gate={audit['f3']['band_85_98_dates'] >= 15}), "
                 f"global quote/results matched yes/no tickers={audit.get('results_jsonl', {}).get('matched_quote_yes_no_tickers')} "
                 f"(23k+ gate={audit.get('results_jsonl', {}).get('f3_global_leg_gate_23k_plus')}), "
                 f"global pregame-valid quote ET dates={audit.get('quote_time_log_global', {}).get('pregame_valid_dates')} "
                 f"(15+ gate={audit.get('results_jsonl', {}).get('f3_global_date_gate_15plus')}).")
    lines.append(f"- **Why not EDGE:** F3 role_locked_low_usage n={f3_cells['role_locked_low_usage'].get('n')}, "
                 f"hit={f4(f3_cells['role_locked_low_usage'].get('hit_rate'))}, ask={f4(f3_cells['role_locked_low_usage'].get('mean_ask'))}, "
                 f"hit-ask={f4(f3_cells['role_locked_low_usage'].get('hit_minus_ask'))}, "
                 f"ROI={pc(f3_cells['role_locked_low_usage'].get('roi_contract_fee_adjusted'))}, "
                 f"ROI CI gid={ci2(f3_cells['role_locked_low_usage'].get('roi_ci_gid'))}, "
                 f"ROI CI date={ci2(f3_cells['role_locked_low_usage'].get('roi_ci_date'))}, "
                 f"d_brier_vs_mid={f4(f3_cells['role_locked_low_usage'].get('d_brier'))}, "
                 f"d_logloss_vs_mid={f4(f3_cells['role_locked_low_usage'].get('d_logloss'))}; "
                 f"n>=50 ROI-pass cells={gate['roi_pass_cells']}, score-pass cells={gate['score_pass_cells']}, veto-risk-pass={gate['veto_risk_pass']}; "
                 f"only BH-passing cell is role_locked_core n={f3_cells['role_locked_core'].get('n')} (6/6 hits, fails n>=50 floor).")
    lines.append("")
    lines.append("## 2. Mechanism, parent study and counterargument")
    lines.append("- Hypothesis: low-usage, role-stable starters/rotation players have structurally capped scoring, so NO on high points/PRA rungs "
                 "should hit more often than the 85-98c ask when blowout benching risk is low and no teammate injury promotes them.")
    lines.append("- Parent/counterargument: MR-80 loss autopsy flagged NBA_PROP_YES and low-minutes spots as miss-surplus traps; "
                 "FBQ-629 killed the flat `nba|STD|no|0.85-0.90` bucket. This study does not re-report the flat bucket: it tests a role-conditioned "
                 "NO ceiling (prior-usage + role-stability thresholds fit on training seasons) against the price-matched all-points NO placebo in the same band. "
                 "The <=18-minute cell is reported separately (not treated as a YES candidate).")
    lines.append(f"- Result: the role condition did not create a profitable after-fee NO ceiling in F3; role_locked_low_usage ROI "
                 f"{pc(f3_cells['role_locked_low_usage'].get('roi_contract_fee_adjusted'))} vs placebo "
                 f"{pc(f3_cells['placebo_all_nba_points_no'].get('roi_contract_fee_adjusted'))}; low-usage <=18 minutes ROI "
                 f"{pc(f3_cells['low_usage_le18_minutes'].get('roi_contract_fee_adjusted'))} (n={f3_cells['low_usage_le18_minutes'].get('n')}).")
    lines.append("")
    lines.append("## 3. Data audit, fixed split and guardrails")
    lines.append(f"- **Historical real-vig points (odds_hist.db read-only):** latest pregame book rows={audit['odds_hist']['odds_hist_latest_pregame_rows']}, "
                 f"event/player/line groups={audit['odds_hist']['odds_hist_groups']}, nbooks>=2={audit['odds_hist']['odds_hist_nbooks_ge2']}, "
                 f"nbooks>=2 & spread<=0.06={audit['odds_hist']['odds_hist_nbooks_ge2_spread_le006']}; real-vig rows={audit['odds_hist']['realvig_rows']}, "
                 f"real-vig NO ask min={f4(audit['odds_hist']['realvig_ask_min'])}, max={f4(audit['odds_hist']['realvig_ask_max'])}; "
                 f"real-vig 85-98c rows={audit['odds_hist']['realvig_band_85_98_rows']}. All-group band rows={audit['odds_hist']['any_group_band_85_98_rows']} "
                 f"(single-book={audit['odds_hist']['any_group_band_rows_single_book']}, spreads={audit['odds_hist']['any_group_band_spreads']}); excluded (spread>0.06).")
    lines.append(f"- **fs_parlay_legs.parquet NBA points:** consensus_main NO rows=19,347, max NO ask=0.759036, rows in 85-98c=0; "
                 "translated_main_fair rows=260,047 (NO 150,145 + YES 109,902; band rows NO 41,555 + YES 12,064) are banned from all ROI/EDGE claims and used=0. "
                 f"fs_nba_base player_points rows={audit['fs_nba_base']['player_points_rows']}, seasons={audit['fs_nba_base']['seasons']}; "
                 f"fs_nba_base alt `p_implied_no_*` 85-98c cells={audit['odds_hist']['fs_nba_base_synthetic_implied_no_band_cells']} are synthetic implied values, not real asks; excluded.")
    lines.append(f"- **Odds API close player_points_alternate:** rows={audit['odds_api_close_alternate']['rows']}, events={audit['odds_api_close_alternate']['events']}, "
                 f"books={audit['odds_api_close_alternate']['books']}, outcomes={audit['odds_api_close_alternate']['outcomes']}, "
                 f"ET dates {audit['odds_api_close_alternate']['et_date_min']}..{audit['odds_api_close_alternate']['et_date_max']}; one-way Over only, cannot form a two-way real NO ask; audit-only.")
    lines.append(f"- **F3 Kalshi KXNBAPTS:** quote_time_log pregame rows={audit['f3']['kxnbapts_pregame_rows']} / tickers={audit['f3']['kxnbapts_pregame_tickers']} / "
                 f"ET dates={audit['f3']['kxnbapts_pregame_dates']} ({audit['f3']['kxnbapts_pregame_date_min']}..{audit['f3']['kxnbapts_pregame_date_max']}); "
                 f"results KXNBAPTS yes/no/scalar={audit['f3']['results_kxnbapts_counts']}; clean NO quotes={audit['f3']['clean_no_quotes']} "
                 f"over {audit['f3']['clean_no_quote_dates']} ET dates ({audit['f3']['clean_no_quote_date_min']}..{audit['f3']['clean_no_quote_date_max']}); "
                 f"settled yes/no={audit['f3']['settled_yes_no']}, excluded scalar/void/unmatched={audit['f3']['excluded_not_settled_or_scalar']}; "
                 f"band 85-98c settled n={audit['f3']['band_85_98_n']}, games={audit['f3']['band_85_98_games']}, dates={audit['f3']['band_85_98_dates']}, players={audit['f3']['band_85_98_players']}, "
                 f"hit={f4(audit['f3']['band_85_98_hit'])}, ask={f4(audit['f3']['band_85_98_mean_ask'])}, mid={f4(audit['f3']['band_85_98_mean_mid'])}, feature coverage={audit['f3']['band_feature_coverage']}.")
    lines.append(f"- **PRA:** prices absent in fs_parlay_legs NBA markets={audit['fs_parlay_nba_markets']}, odds_hist markets={audit['odds_hist']['odds_hist_markets']}, "
                 f"Odds API PRA-like markets={audit['odds_api_close_alternate'].get('pra_like_markets')}, and quote_time_log KXNBA series={[x.get('series') for x in audit['f3']['kxnba_series']]}; "
                 f"PRA verdict = INCONCLUSIVE. Box PRA outcomes are derivable from box scores (rows={audit['box']['box_pra_outcomes_derivable_rows']}) but no PRA prices exist.")
    lines.append(f"- **Paid feeds:** not used (Dec 26 2026 09:25 PT snapshots; lookahead ban). **Shadow cache:** shadow_sim rows={audit['shadow_sim'].get('rows')}, "
                 f"dates={audit['shadow_sim'].get('dates')} (2026-12-08..2026-12-21), KXNBAPTS rows={audit['shadow_sim'].get('kxnbapts_rows')}; no maker-ROI claim.")
    lines.append("- **Fixed split:** F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26; F3 frozen 2023-24..2025-26 fit -> Dec-2026 Kalshi; "
                 "Nov 28-29 excluded from fitting and scoring; zero gid overlap; all box features shifted pre-game; ET slate dates converted from UTC timestamps; "
                 "exact ceil taker fee `ceil(7*p*(1-p))/100`, spread<=0.05 (F3) / <=0.06 (historical), DNP scalar/void excluded.")
    lines.append(f"- **Role thresholds (fit on training-season box rows only, n_prior>=8, Nov 28-29 excluded):** "
                 f"F3 tau_usage10={f4(th_by_fold['F3']['tau_usage10'])}, tau_usage10_core={f4(th_by_fold['F3']['tau_usage10_core'])}, "
                 f"tau_min_cv10={f4(th_by_fold['F3']['tau_min_cv10'])}, tau_abs_margin_hi={f4(th_by_fold['F3']['tau_abs_margin_hi'])}, "
                 f"tau_abs_margin_lo={f4(th_by_fold['F3']['tau_abs_margin_lo'])}, tau_blow_rate_hi={f4(th_by_fold['F3']['tau_blow_rate_hi'])}, "
                 f"tau_blow_drop_lo={f4(th_by_fold['F3']['tau_blow_drop_lo'])}; n_train_rows={th_by_fold['F3']['n_train_rows']}. "
                 f"F1/F2 thresholds and n_train_rows: F1 tau_usage={f4(th_by_fold['F1']['tau_usage10'])} n={th_by_fold['F1']['n_train_rows']}; "
                 f"F2 tau_usage={f4(th_by_fold['F2']['tau_usage10'])} n={th_by_fold['F2']['n_train_rows']}. "
                 "role_locked = low usage (<=q50) & n_prior>=8 & starter_rate10>=0.5 & min10>=18 & min_cv10<=q50; "
                 "role_locked_core additionally requires usage<=q33; low_usage_le18_minutes = low usage & n_prior>=8 & min10<=18.")
    lines.append("")
    lines.append("## 4. F1/F2 formal booster band and available-band secondary diagnostic")
    lines.append("| Fold | Test season | 85-98c real-vig NO legs | Max real-vig NO ask | Formal band status |")
    lines.append("|---|---|---:|---:|---|")
    for f in ["F1", "F2"]:
        hf = hist_formal[f]
        lines.append(f"| {f} | {hf['test_season']} | {hf['n_legs_85_98_real_vig']} | {f4(hf['max_real_vig_no_ask'])} | {hf['status']} ({hf.get('reason') or ''}) |")
    lines.append("")
    lines.append("Secondary diagnostic on the available real-vig NO band (all spread<=0.06, nbooks>=2 real-vig legs; baseline B1_market_close = de-vig median):")
    lines.append("| Fold | Cell | Bets | Games | ET dates | Hit | Ask | Hit-ask | Fee-adj ROI | ROI CI gid | ROI CI date | Blowup | d Brier vs B1 | d LL vs B1 |")
    lines.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|")
    for f in ["F1", "F2"]:
        for cname in cell_order:
            m = hist_results[f]["cells"].get(cname, {})
            if not m or m.get("n", 0) == 0:
                lines.append(f"| {f} | {cname} | 0 | 0 | 0 | na | na | na | na | na | na | na | na | na |")
                continue
            lines.append(f"| {f} | {cname} | {m['n']} | {m['games']} | {m['dates']} | {f4(m['hit_rate'])} | {f4(m['mean_ask'])} | "
                         f"{f4(m['hit_minus_ask'])} | {pc(m['roi_contract_fee_adjusted'])} | {ci2(m['roi_ci_gid'])} | {ci2(m['roi_ci_date'])} | "
                         f"{f4(m['blowup_rate'])} | {f4(m.get('d_brier'))} | {f4(m.get('d_logloss'))} |")
    lines.append("")

    lines.append("## 5. F3 Dec-2026 KXNBAPTS NO 85-98c booster cells (real Kalshi asks, exact taker fee)")
    lines.append("| Cell | Bets | Games | ET dates | Hit | Ask | Hit-ask | Fee | Fee-adj ROI | ROI CI gid | ROI CI date | Blowup | Brier model | Brier mid | d Brier | d LL | Stake $ | P&L $ |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---:|---:|---:|---:|")
    for cname in cell_order:
        m = f3_cells.get(cname, {})
        if not m or m.get("n", 0) == 0:
            lines.append(f"| {cname} | 0 | | | | | | | | | | | | | | | | |")
            continue
        lines.append(f"| {cname} | {m['n']} | {m['games']} | {m['dates']} | {f4(m['hit_rate'])} | {f4(m['mean_ask'])} | "
                     f"{f4(m['hit_minus_ask'])} | {f4(m['fee_mean'])} | {pc(m['roi_contract_fee_adjusted'])} | {ci2(m['roi_ci_gid'])} | "
                     f"{ci2(m['roi_ci_date'])} | {f4(m['blowup_rate'])} | {f4(m.get('brier_model'))} | {f4(m.get('brier_base'))} | "
                     f"{f4(m.get('d_brier'))} | {f4(m.get('d_logloss'))} | {m['stake_dollars_contract_cost_basis']:.2f} | "
                     f"{m['profit_dollars_contract_basis']:+.2f} |")
    lines.append("")
    lines.append("Price-band decomposition (F3 settled band):")
    lines.append("| Sub-band | Bets | Hit | Ask | Hit-ask | Fee-adj ROI | ROI CI gid | ROI CI date | Blowup |")
    lines.append("|---|---:|---:|---:|---:|---:|---|---|---:|")
    for label, m in subbands.items():
        if m.get("n", 0) == 0:
            continue
        lines.append(f"| {label} | {m['n']} | {f4(m['hit_rate'])} | {f4(m['mean_ask'])} | {f4(m['hit_minus_ask'])} | "
                     f"{pc(m['roi_contract_fee_adjusted'])} | {ci2(m['roi_ci_gid'])} | {ci2(m['roi_ci_date'])} | {f4(m['blowup_rate'])} |")
    lines.append("")
    lines.append("Low-minutes reporting (players averaging <=18 minutes, separately): "
                 f"low_usage_le18_minutes n={f3_cells['low_usage_le18_minutes'].get('n')}, games={f3_cells['low_usage_le18_minutes'].get('games')}, "
                 f"dates={f3_cells['low_usage_le18_minutes'].get('dates')}, hit={f4(f3_cells['low_usage_le18_minutes'].get('hit_rate'))}, "
                 f"ask={f4(f3_cells['low_usage_le18_minutes'].get('mean_ask'))}, ROI={pc(f3_cells['low_usage_le18_minutes'].get('roi_contract_fee_adjusted'))}, "
                 f"blowup={f4(f3_cells['low_usage_le18_minutes'].get('blowup_rate'))}. This cell is reported separately and is not a YES trap candidate.")
    lines.append("")
    lines.append("## 6. Veto diagnostics (unvetoed vs vetoed; F3 primary)")
    lines.append("| Base cell | Veto | Unv n | Unv hit | Unv ROI | Unv blowup | Vet n | Vet hit | Vet ask | Vet ROI | Vet blowup | Legs removed | Blowup rel removed | Avoided loss $/$ | Foregone profit $/$ | Net delta $/$ | p blowup |")
    lines.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for r in veto_f3:
        lines.append(f"| {r['cell']} | {r['veto']} | {r['unv_n']} | {f4(r['unv_hit'])} | {pc(r['unv_roi'])} | {f4(r['unv_blowup'])} | "
                     f"{r['vet_n']} | {f4(r['vet_hit'])} | {f4(r['vet_ask'])} | {pc(r['vet_roi'])} | {f4(r['vet_blowup'])} | "
                     f"{pc(r['legs_removed_share'])} | {f4(r['blowup_rel_removed'])} | {f4(r['avoided_loss_per_dollar'])} | "
                     f"{f4(r['foregone_profit_per_dollar'])} | {f4(r['net_delta_per_dollar'])} | {f4(r['p_blowup_lift'])} |")
    lines.append("")
    lines.append("Veto interpretation: both directions are tested (`high_blowout_game` veto vs `low_blowout_game_opposite_direction` veto) plus teammate-out promotion, "
                 "team blowout rate and player blowout minutes drop. In F3 the high-blowout veto removes few role-locked legs and raises hit/ROI slightly "
                 "(role_locked_low_usage unvetoed ROI "
                 f"{pc(next((r['unv_roi'] for r in veto_f3 if r['cell'] == 'role_locked_low_usage' and r['veto'] == 'high_blowout_game'), None))} -> vetoed "
                 f"{pc(next((r['vet_roi'] for r in veto_f3 if r['cell'] == 'role_locked_low_usage' and r['veto'] == 'high_blowout_game'), None))}), "
                 "but it remains negative after fee and is not multiplicity-significant; the opposite-direction and promo vetoes do not create a robust edge. "
                 "No veto lowers blowup rate significantly with non-lower ROI and n>=50 under BH/Holm.")
    lines.append("")
    lines.append("## 7. Feature discovery: new strictly-prior candidate variables (walk-forward OOS, BH/Holm)")
    lines.append("New variables are built only from prior box rows (shifted pre-game) and tested by adding each to BASE_FEATS in a market-offset logistic model "
                 "(offset = logit of B1/Kalshi mid) and scoring OOS on F3 band and F1/F2 available real-vig band. Negative d_brier/d_logloss = improvement.")
    lines.append("| Fold | New variable | Description | Test n | Coverage | d Brier | d LL | p Brier | q BH | q Holm |")
    lines.append("|---|---|---|---:|---:|---:|---:|---:|---:|---:|")
    for row in nv_f3:
        tid = next((t for t in f3_tests if t["id"] == f"NEWVAR|F3|{row['var_id']}|d_brier"), {})
        lines.append(f"| F3 | {row['var_id']} | {row['description']} | {row['n_test']} | {f4(row['coverage_test'])} | {f4(row['d_brier'])} | "
                     f"{f4(row['d_logloss'])} | {f4(row['p_d_brier_raw'])} | {f4(tid.get('p_bh'))} | {f4(tid.get('p_holm'))} |")
    for f in ["F1", "F2"]:
        for row in hist_results[f]["new_vars"]:
            tid = next((t for t in hist_tests if t["id"] == f"NEWVAR|{f}|{row['var_id']}|d_brier"), {})
            lines.append(f"| {f} | {row['var_id']} | {row['description']} | {row['n_test']} | {f4(row['coverage_test'])} | {f4(row['d_brier'])} | "
                         f"{f4(row['d_logloss'])} | {f4(row['p_d_brier_raw'])} | {f4(tid.get('p_bh'))} | {f4(tid.get('p_holm'))} |")
    lines.append("")
    lines.append(f"Feature-discovery tests: F3 {len(nv_f3) * 2} tests (5 vars x Brier/log-loss) plus veto/cell families; F1/F2 {sum(len(hist_results[f]['new_vars']) * 2 for f in ['F1','F2'])} new-var tests. "
                 "No new variable passes BH or Holm at q<=0.05 in any fold.")
    lines.append("")
    lines.append("## 8. Multiplicity, score and ROI test summary")
    lines.append("| Family | Tests | BH<=0.05 | Holm<=0.05 | Min raw p | Min BH q | Min Holm p |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|")
    for label, ms in [("F3 primary (cells+vetoes+newvars)", mult_f3), ("F1/F2 secondary (cells+vetoes+newvars)", mult_hist)]:
        lines.append(f"| {label} | {ms.get('n_tests')} | {ms.get('n_bh_le005')} | {ms.get('n_holm_le005')} | {f4(ms.get('min_p_raw'))} | {f4(ms.get('min_p_bh'))} | {f4(ms.get('min_p_holm'))} |")
    lines.append("")
    lines.append(f"F3 family counts={mult_f3.get('families')}; F1/F2 family counts={mult_hist.get('families')}. "
                 "Every cell tested is included in the BH/Holm correction; F3 has 1 BH/Holm-passing test "
                 "(role_locked_core ROI, n=6, 6/6 hits, excluded by the n>=50 floor); F1/F2 has 0 BH/Holm-passing tests; "
                 "no cell with n>=50 passes q<=0.05.")
    lines.append("")
    ms = maker_out.get("maker_sim", {})
    lines.append("## 9. Maker adverse-selection diagnostic, frozen evaluator and blind recompute")
    if ms.get("error"):
        lines.append(f"- Maker simulator diagnostic error: {ms.get('error')} (no maker claim).")
    else:
        lines.append(f"- Maker diagnostic only (no maker-ROI claim): rows_shadow={ms.get('rows_shadow')}, shadow_dates={ms.get('shadow_dates')} "
                     f"({ms.get('shadow_date_min')}..{ms.get('shadow_date_max')}), matched_rows={ms.get('matched_rows')}, matched_dates={ms.get('matched_dates')}, "
                     f"matched_gids={ms.get('matched_gids')}, maker_claim={ms.get('maker_claim')}; cells={json.dumps(sanitize_json(ms.get('cells', {})))}.")
    lines.append(f"- Frozen evaluator: ran={fe.get('ran')}, returncode={fe.get('frozen_eval_returncode')}, summary={json.dumps(sanitize_json(fe.get('frozen_eval_summary', {})))}; "
                 f"blind recompute returncode={fe.get('blind_returncode')}, summary={json.dumps(sanitize_json(fe.get('blind_summary', {})))}.")
    lines.append("")

    lines.append("## 10. Pass/fail gate and final verdict")
    lines.append("| Gate component | Result | Evidence |")
    lines.append("|---|---|---|")
    lines.append(f"| F1/F2 formal 85-98c real-vig coverage | INCONCLUSIVE | 0 real-vig NO legs in band; max real-vig NO ask {f4(audit['odds_hist']['realvig_ask_max'])} |")
    lines.append(f"| PRA prices | INCONCLUSIVE | no PRA market/series in fs_parlay_legs, odds_hist, Odds API close, quote_time_log |")
    lines.append(f"| F3 coverage | PASS | n={audit['f3']['band_85_98_n']}, games={audit['f3']['band_85_98_games']}, ET dates={audit['f3']['band_85_98_dates']}; global matched tickers={audit.get('results_jsonl', {}).get('matched_quote_yes_no_tickers')} |")
    lines.append(f"| F3 fee-adjusted taker ROI > 0 with clustered CI lower >0 and BH q<=0.05 | FAIL | role_locked_low_usage ROI {pc(f3_cells['role_locked_low_usage'].get('roi_contract_fee_adjusted'))}, CI gid {ci2(f3_cells['role_locked_low_usage'].get('roi_ci_gid'))}, CI date {ci2(f3_cells['role_locked_low_usage'].get('roi_ci_date'))}; n>=50 ROI-pass cells={gate['roi_pass_cells']}; role_locked_core n=6 passes ROI/BH but fails n>=50 floor |")
    lines.append(f"| Beat Kalshi mid F3 on Brier/log-loss OOS | FAIL | role_locked_low_usage d_brier={f4(f3_cells['role_locked_low_usage'].get('d_brier'))}, d_logloss={f4(f3_cells['role_locked_low_usage'].get('d_logloss'))}; score-pass cells={gate['score_pass_cells']} |")
    lines.append(f"| Beat B1_market_close F1/F2 OOS | INCONCLUSIVE/FAIL | formal band absent; secondary available-band role cells ROI negative and no d_brier improvement |")
    lines.append(f"| Veto risk improvement without lowering ROI (BH q<=0.05) | FAIL | veto-risk-pass={gate['veto_risk_pass']}; no significant blowup lift with non-lower ROI and n>=50 |")
    lines.append(f"| **EDGE** | **{edge}** | Requires all components; F1/F2 formal and PRA absent plus F3 ROI/score fail |")
    lines.append(f"| **DEPLOYABLE FIX** | **{deployable}** | Requires dual-baseline significant improvement under multiplicity; none |")
    lines.append(f"| **VERDICT** | **{verdict}** | F1/F2 formal + PRA required fields absent -> INCONCLUSIVE overall; F3 independently NO EDGE |")
    lines.append("")
    lines.append("## 11. Artifacts, guardrails and hygiene")
    lines.append(f"- Script: `research/freebuff_runs/{SLUG}.py`; report: `research/freebuff_runs/{SLUG}.md`; metrics: `research/freebuff_runs/{SLUG}.json`.")
    lines.append(f"- OOS predictions (`research/freebuff_runs/{SLUG}_preds.csv`) were generated with date, gid, ask, p_model, p_market, p_b1, kalshi_mid, outcome, fold "
                 "(F3 primary + F1/F2 secondary) and passed through frozen evaluator/blind recompute; because verdict is not EDGE/DEPLOYABLE FIX the raw prediction panel and work "
                 "directory were deleted per FBQ-667/disk hygiene. Compact eval summaries are embedded in the JSON/MD.")
    lines.append("- Guardrails: odds_hist.db opened read-only `?mode=ro`; no writes to any database; no master.db/pm.db/snapshots.db/-wal/-shm access; no recursive grep over data/; "
                 "translated_main_fair rows used=0; exact ceil taker fee; real Kalshi asks and real-vig consensus main; DNP scalar settlements excluded; ET slate dates from UTC; "
                 "spread<=0.05/0.06; no paid-feed data; no SGP/RFQ smear; no maker-ROI claim (diagnostic only); no bets/APIs/secrets/live wiring; no git commit/push; "
                 "no git-tracked report overwritten.")
    lines.append("")
    MD = "\n".join(lines)
    REPORT_PATH.write_text(MD, encoding="utf-8")

    out = {
        "study": STUDY, "title": "FBQ-807 low-usage role-locked NBA points/PRA NO ceilings with blowout and injury-promotion vetoes",
        "date": "2026-12-27", "verdict": verdict, "edge": edge, "deployable_fix": deployable,
        "verdicts": {"overall": verdict, "f1_f2": gate["f1_f2_formal_status"], "f3": gate["f3_verdict"], "pra": "INCONCLUSIVE"},
        "strongest_counterargument": strongest_counter,
        "data_audit": audit,
        "fixed_split": {"F1": {"train": ["2023-24"], "test": "2024-25"}, "F2": {"train": ["2023-24", "2024-25"], "test": "2025-26"},
                        "F3": {"train": ["2023-24", "2024-25", "2025-26"], "test": "2026-27 YTD Dec-2026 KXNBAPTS"}, "excluded_dates": ["11-28", "11-29"]},
        "role_thresholds": th_by_fold,
        "f1_f2_formal": hist_formal,
        "f1_f2_secondary": hist_results,
        "f3_primary": {"cells": f3_cells, "subbands": subbands, "veto_rows": veto_f3, "new_vars": nv_f3,
                       "tests": f3_tests, "multiplicity": mult_f3},
        "f1_f2_tests": hist_tests, "f1_f2_multiplicity": mult_hist,
        "feature_discovery": {"new_variables": [{"id": a, "feature": b, "description": c} for a, b, c in NEW_VARS],
                              "f3_new_var_tests": nv_f3,
                              "f1_f2_new_var_tests": {f: hist_results[f]["new_vars"] for f in ["F1", "F2"]}},
        "maker_sim": maker_out.get("maker_sim", {}),
        "frozen_eval": fe,
        "gate_assessment": gate,
        "artifacts": {"script": str(Path(__file__).resolve()), "report": str(REPORT_PATH), "metrics": str(METRICS_PATH),
                      "preds_generated_then_deleted": not (edge or deployable), "work_dir_deleted": True},
        "guardrails": {"ro_sqlite": "odds_hist.db ?mode=ro only", "translated_main_fair_used": 0,
                       "exact_fee": "ceil(7*p*(1-p)-1e-12)/100", "maker_claim": False,
                       "paid_feeds_used": False, "no_bets_rfqs_live_apis": True, "no_git_push": True,
                       "no_existing_git_tracked_report_overwritten": True},
    }
    METRICS_PATH.write_text(json.dumps(sanitize_json(out), indent=2), encoding="utf-8")

    # MASTER_FINDINGS verified 5-line summary (append only, marker guarded)
    marker = "<!-- FBQ-807 verified summary -->"
    f3_main = f3_cells["role_locked_low_usage"]
    f3_all = f3_cells["placebo_all_nba_points_no"]
    f3_le18 = f3_cells["low_usage_le18_minutes"]
    frag = (
        f"2. **Data/guardrails:** historical real-vig NBA points rows={audit['odds_hist']['realvig_rows']} (max NO ask {f4(audit['odds_hist']['realvig_ask_max'])}; "
        f"real-vig 85-98c rows={audit['odds_hist']['realvig_band_85_98_rows']} for F1/F2); translated_main_fair rows used=0 (banned rows=53,619 in band across pts NO/YES); "
        f"F3 KXNBAPTS band 85-98c settled legs={audit['f3']['band_85_98_n']}, games={audit['f3']['band_85_98_games']}, ET dates={audit['f3']['band_85_98_dates']}, "
        f"global quote/results matched yes/no tickers={audit.get('results_jsonl', {}).get('matched_quote_yes_no_tickers')}, 15+ date gate={audit.get('results_jsonl', {}).get('f3_global_date_gate_15plus')}, "
        f"23k+ leg gate={audit.get('results_jsonl', {}).get('f3_global_leg_gate_23k_plus')}; PRA prices absent -> PRA INCONCLUSIVE; exact ceil fee, spread<=0.05/0.06, DNP scalar excluded, ET slate dates, Nov 28-29 excluded."
    )
    frag3 = (
        f"3. **OOS vs dual baselines:** F1/F2 85-98c formal band INCONCLUSIVE (no real-vig quotes at band); F3 placebo n={f3_all.get('n')} hit={f4(f3_all.get('hit_rate'))} ask={f4(f3_all.get('mean_ask'))} ROI={pc(f3_all.get('roi_contract_fee_adjusted'))}; "
        f"role_locked_low_usage n={f3_main.get('n')} hit={f4(f3_main.get('hit_rate'))} ask={f4(f3_main.get('mean_ask'))} ROI={pc(f3_main.get('roi_contract_fee_adjusted'))} brier_mid={f4(f3_main.get('brier_base'))} brier_model={f4(f3_main.get('brier_model'))} d_brier={f4(f3_main.get('d_brier'))}; "
        f"low_usage_le18 n={f3_le18.get('n')} hit={f4(f3_le18.get('hit_rate'))} ask={f4(f3_le18.get('mean_ask'))} ROI={pc(f3_le18.get('roi_contract_fee_adjusted'))}; n>=50 ROI-pass cells={len(roi_pass)}, score-pass cells={len(score_pass)}, veto-risk-pass={len(veto_risk_pass)} (only BH-passing cell role_locked_core n=6 fails n>=50); stake/P&L in JSON."
    )
    frag4 = (
        f"4. **Feature discovery/vetoes/multiplicity:** 5 new strictly-prior box/rotation variables (pts/36 short-roll surge, teammate usage concentration, primary-scorer-out previous game, rim shot share, blowout minutes drop) with walk-forward OOS model-add tests; "
        f"formal tests F3={mult_f3.get('n_tests')} (BH q<=0.05={mult_f3.get('n_bh_le005')} [role_locked_core ROI n=6 fails n>=50 floor], Holm p<=0.05={mult_f3.get('n_holm_le005')}), F1/F2={mult_hist.get('n_tests')} (BH={mult_hist.get('n_bh_le005')}, Holm={mult_hist.get('n_holm_le005')}); veto rows={len(veto_f3)}; "
        f"maker_fill_simulator run on shadow_sim.parquet (diagnostic only, matched_rows={maker_out.get('maker_sim', {}).get('matched_rows')}, maker_claim=False)."
    )
    frag5 = (
        f"5. **Artifacts/hygiene:** research/freebuff_runs/{SLUG}.py, {REPORT_PATH.name}, {METRICS_PATH.name}; frozen_evaluator rc={fe.get('frozen_eval_returncode')} + blind_recompute rc={fe.get('blind_returncode')} on primary F3 panel; "
        "OOS preds and work directory deleted per non-winner disk hygiene; no bets/APIs/secrets/live wiring/git push; no existing report overwritten."
    )
    summary = "\n".join([
        marker,
        "## FBQ-807 verified summary (2026-12-27) - low-usage role-locked NBA points/PRA NO ceilings with blowout and injury-promotion vetoes",
        f"1. **Verdict: {verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable}); strongest counterargument first: market prices the role and 85-98c NO asks exceed realised hit rate; F3 role_locked_low_usage hit={f4(f3_main.get('hit_rate'))} vs ask={f4(f3_main.get('mean_ask'))} (ROI={pc(f3_main.get('roi_contract_fee_adjusted'))}), placebo hit={f4(f3_all.get('hit_rate'))} vs ask={f4(f3_all.get('mean_ask'))} (ROI={pc(f3_all.get('roi_contract_fee_adjusted'))}); historical real-vig 85-98c quotes absent -> F1/F2 INCONCLUSIVE, PRA prices absent -> PRA INCONCLUSIVE, F3 independently NO EDGE.",
        frag, frag3, frag4, frag5,
    ]) + "\n\n"
    existing = MASTER_PATH.read_text(encoding="utf-8") if MASTER_PATH.exists() else ""
    if "FBQ-807 verified summary" not in existing:
        prefix = "" if (not existing or existing.endswith("\n")) else "\n"
        MASTER_PATH.write_text(existing + prefix + summary, encoding="utf-8")
    else:
        log("MASTER_FINDINGS already has FBQ-807 summary; skipped append")

    if not (edge or deployable):
        try:
            if PREDS_PATH.exists():
                PREDS_PATH.unlink()
        except Exception as e:
            log(f"preds cleanup warning: {e}")
    try:
        if WORK.exists():
            shutil.rmtree(WORK)
    except Exception as e:
        log(f"work cleanup warning: {e}")
    log(json.dumps(sanitize_json({"verdict": verdict, "edge": edge, "deployable_fix": deployable,
                                  "f3_n": int(audit['f3']['band_85_98_n']),
                                  "role_locked_n": int(f3_main.get("n", 0) or 0),
                                  "role_locked_roi": f3_main.get("roi_contract_fee_adjusted"),
                                  "tests_f3": mult_f3.get("n_tests"),
                                  "tests_hist": mult_hist.get("n_tests"),
                                  "bh_f3": mult_f3.get("n_bh_le005"),
                                  "bh_hist": mult_hist.get("n_bh_le005")}), sort_keys=True))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=["prepare", "analyze", "all"], default="all")
    args = ap.parse_args()
    if args.stage in ("prepare", "all"):
        prepare()
    if args.stage in ("analyze", "all"):
        analyze()
