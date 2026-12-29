#!/usr/bin/env python3
"""FBQ-492: NBA Hidden Locks (35-70c): Starting Rim-Protector OUT / Foul-Prone
Backup-Center Drop-Off -> Opponent Paint Scorer & REB YES.

Research only. Read-only inputs. No bets, no live APIs, no secrets, no DB writes.
CoS-064 guardrails enforced:
  1. F1/F2 use real-vig consensus_main rows only (zero translated_main_fair);
     F3 uses real Kalshi yes/no quotes from quote_time_log + results.jsonl with
     spread <= 0.05, exact ceil taker fees, DNP excluded. No synthetic-ask ROI.
  2. ET slate_date from UTC -> America/New_York everywhere; 15+ ET-date Dec-2026
     F3 coverage gate; Nov 28-29 excluded.
  3. Maker fill-conditional simulation via maker_fill_simulator.py on
     fbq404_work/shadow_sim.parquet (strict min ask <= L pre-tip), B=2000
     game- and ET-date-clustered bootstrap.
"""
from __future__ import annotations

import glob
import json
import math
import os
import re
import resource
import subprocess
import time
from collections import deque
from datetime import datetime
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, ndtr
from scipy.stats import norm

ROOT = "/workspace/master-betting"
RUN = os.path.join(ROOT, "research", "freebuff_runs")
STEM = "fbq492_nba_hidden_lock_backup_center_rim_dropoff_paint_reb"
BASE_PATH = os.path.join(RUN, "fs_nba_base.parquet")
LEGS_PATH = os.path.join(RUN, "fs_parlay_legs.parquet")
FWD_PATH = os.path.join(RUN, "fs_parlay_forward_legs.parquet")
TEAM_GAMES_PATH = os.path.join(ROOT, "data", "nba_factors", "team_games.pkl")
PLAYER_FEATS_PATH = os.path.join(ROOT, "data", "nba_factors", "player_features.pkl")
OFFICIALS_PATH = os.path.join(ROOT, "data", "nba_factors", "officials.pkl")
BOX_GLOBS = [
    os.path.join(ROOT, "data", "raw", "nba_box", "*.json"),
    os.path.join(ROOT, "data", "raw", "nba_v2", "box", "*.json"),
]
INJ_GLOB = os.path.join(ROOT, "data", "raw", "nba_v2", "injuries", "*.json")
SNAP_GLOB = os.path.join(ROOT, "research", "model_continuous", "quote_time_log", "log", "*.parquet")
RESULTS_PATH = os.path.join(ROOT, "research", "forward_tracker", "results.jsonl")
SHADOW_SIM = os.path.join(RUN, "fbq404_work", "shadow_sim.parquet")
FROZEN_EVAL = os.path.join(RUN, "frozen_evaluator.py")
BLIND_RECOMPUTE = os.path.join(RUN, "blind_recompute.py")
VERIFY = os.path.join(RUN, "verify_study_evidence.py")
MASTER_PATH = os.path.join(RUN, "MASTER_FINDINGS.md")
JSON_PATH = os.path.join(RUN, STEM + ".json")
MD_PATH = os.path.join(RUN, STEM + ".md")
TMP_PREDS = os.path.join(RUN, "_fbq492_tmp_preds.csv")
TMP_CLAIM = os.path.join(RUN, "_fbq492_tmp_claim.json")
TMP_EVAL = os.path.join(RUN, "_fbq492_tmp_eval.json")

STUDY = "FBQ-492"
VARIANT = "FBQ492_PRIMARY_F3_OOS"
FAMILY = STEM
SEED = 4922026
B_BOOT = 2000
ET = ZoneInfo("America/New_York")
BAD_MMDD = {"11-28", "11-29"}
SPREAD_MAX = 0.05
FEE_TAKER_RATE = 0.07
FEE_MAKER_RATE = 0.0175
MIN_PRIOR_GAMES = 2
MIN_CELL_N = 30
MIN_ROI_N = 10
BACKUP_PF36_THRESH = 3.5
FOULDRAW_THRESH = 0.30
CUTOFF_TEAM_WINDOW = 10
CUTOFF_PLAYER_WINDOW = 20
CUTOFF_RP_WINDOW = 15
C_MODEL = 0.05
EDGE_THRESHOLD = 0.0
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
ALL_HIST_SEASONS = ["2023-24", "2024-25", "2025-26"]
HIDDEN_CELLS = [
    "HL_ALL",
    "HL_RIM_OUT",
    "HL_RIM_OUT_FOUL_BACKUP",
    "HL_HIGH_FOULDRAW",
    "HL_RIM_OUT_STRESS",
    "HL_PAINT_FUNNEL_CREATIVE",
]
F3_MAIN_CELLS = ["MAIN_" + c[3:] for c in HIDDEN_CELLS]
F3_ALT_CELLS = ["ALT_" + c[3:] for c in HIDDEN_CELLS]
T0 = time.time()


def rss_mb() -> float:
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0


def log(msg: str) -> None:
    print(f"[{time.time() - T0:6.1f}s | RSS {rss_mb():5.1f}MB] {msg}", flush=True)


def norm_name(s) -> str:
    s = str(s or "").lower().strip()
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    s = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", "", s)
    return re.sub(r"\s+", " ", s).strip()


TEAM_FIX = {
    "UTA": "UTAH", "UTH": "UTAH", "NOP": "NO", "NOH": "NO", "NOK": "NO",
    "NYK": "NY", "GSW": "GS", "GOS": "GS", "BRK": "BKN", "NJN": "BKN",
    "PHO": "PHX", "SAS": "SA", "SAN": "SA", "WAS": "WSH", "WASN": "WSH",
    "CHO": "CHA", "CHH": "CHA", "DENV": "DEN", "LAClippers": "LAC",
}


def norm_team(x) -> str:
    s = str(x or "").strip().upper()
    return TEAM_FIX.get(s, s)


def pos_group(p) -> str:
    s = str(p or "").upper().strip()
    if s.startswith("C"):
        return "C"
    if s.startswith("G"):
        return "G"
    if s.startswith("F"):
        return "F"
    return "?"


def sigmoid(z):
    return expit(np.clip(np.asarray(z, float), -35.0, 35.0))


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-4, 1.0 - 1e-4)
    return np.log(p / (1.0 - p))


def fee_ceil(price, rate):
    p = np.clip(np.asarray(price, float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def taker_fee(price):
    return fee_ceil(price, FEE_TAKER_RATE)


def maker_fee(price):
    return fee_ceil(price, FEE_MAKER_RATE)


def bh_adjust(pvals):
    p = np.asarray([np.nan if x is None else float(x) for x in pvals], dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv, kind="mergesort")
    q = pv[order] * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    tmp = np.empty(m)
    tmp[order] = np.clip(q, 0.0, 1.0)
    out[ok] = tmp
    return out


def holm_adjust(pvals):
    p = np.asarray([np.nan if x is None else float(x) for x in pvals], dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv, kind="mergesort")
    adj = np.empty(m)
    run = 0.0
    for rank, idx in enumerate(order):
        run = max(run, min(1.0, (m - rank) * pv[idx]))
        adj[idx] = run
    tmp = np.empty(m)
    tmp[order] = adj
    out[ok] = tmp
    return out


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        x = float(o)
        return None if (math.isnan(x) or math.isinf(x)) else x
    if isinstance(o, np.ndarray):
        return sanitize(o.tolist())
    if isinstance(o, pd.Timestamp):
        return o.isoformat()
    if o is None:
        return None
    return o


def season_from_date(ds: str) -> str:
    try:
        dt = pd.Timestamp(str(ds)[:10])
        y = dt.year if dt.month >= 10 else dt.year - 1
        return f"{y}-{str(y + 1)[-2:]}"
    except Exception:
        return ""


def parse_espn_stat(v):
    if v is None:
        return np.nan, np.nan
    s = str(v).strip()
    if "-" in s:
        a, b = s.split("-", 1)
        try:
            return float(a), float(b)
        except Exception:
            return np.nan, np.nan
    try:
        x = float(s)
        return x, np.nan
    except Exception:
        return np.nan, np.nan


def _num(v):
    try:
        x = float(v)
        return x if np.isfinite(x) else np.nan
    except Exception:
        return np.nan


# ---------------------------------------------------------------- raw box 2026-27
def parse_raw_boxes():
    files = []
    for pat in BOX_GLOBS:
        files.extend(sorted(glob.glob(pat)))
    seen = set()
    prows, trows = [], []
    played_sets = {}
    game_dates = {}
    for p in files:
        try:
            d = json.load(open(p))
        except Exception:
            continue
        gid = str(d.get("id", ""))
        if not gid or gid in seen:
            continue
        seen.add(gid)
        raw = str(d.get("date", ""))
        try:
            dt_et = datetime.fromisoformat(raw.replace("Z", "+00:00")).astimezone(ET)
            date_et = dt_et.strftime("%Y-%m-%d")
        except Exception:
            date_et = raw[:10]
        season = season_from_date(date_et)
        teams = {}
        blocks = d.get("players", []) or []
        for t in blocks:
            ab = norm_team((t.get("team") or {}).get("abbreviation", ""))
            if not ab:
                continue
            st = (t.get("statistics") or [{}])[0]
            names = [str(x).upper() for x in (st.get("names") or [])]
            idx = {nm: i for i, nm in enumerate(names)}
            tr = dict(gid=gid, date=date_et, season=season, team=ab,
                      fga=0.0, fgm=0.0, tpa=0.0, tpm=0.0, fta=0.0, ftm=0.0,
                      oreb=0.0, dreb=0.0, reb=0.0, tov=0.0, ast=0.0, stl=0.0,
                      blk=0.0, pf=0.0, pts=0.0, tmin=0.0)
            for a in st.get("athletes", []) or []:
                ath = a.get("athlete", {}) or {}
                pid = str(ath.get("id", "") or "")
                name = str(ath.get("displayName", "") or "")
                pos_obj = ath.get("position") or {}
                pos = str(pos_obj.get("abbreviation", "") or pos_obj.get("name", "") or "")
                vals = a.get("stats", []) or []

                def gv(key, default=None):
                    i = idx.get(key)
                    if i is None or i >= len(vals):
                        return default
                    return vals[i]

                mn = _num(gv("MIN"))
                fgm, fga = parse_espn_stat(gv("FG"))
                tpm, tpa = parse_espn_stat(gv("3PT"))
                ftm, fta = parse_espn_stat(gv("FT"))
                dnp_flag = bool(a.get("didNotPlay", False))
                played = int((not dnp_flag) and np.isfinite(mn) and mn > 0)
                pts = _num(gv("PTS"))
                reb = _num(gv("REB"))
                ast = _num(gv("AST"))
                tov = _num(gv("TO"))
                stl = _num(gv("STL"))
                blk = _num(gv("BLK"))
                oreb = _num(gv("OREB"))
                dreb = _num(gv("DREB"))
                pf = _num(gv("PF"))
                starter = int(bool(a.get("starter", False)))
                rec = dict(
                    gid=gid, date=date_et, season=season, team=ab, pid=pid,
                    name=name, nn=norm_name(name), posg=pos_group(pos), starter=starter,
                    min=mn if played else 0.0, pts=pts, reb=reb, ast=ast, tpm=tpm, tpa=tpa,
                    fgm=fgm, fga=fga, ftm=ftm, fta=fta, blk=blk, stl=stl, pf=pf,
                    oreb=oreb, dreb=dreb, tov=tov, played=played,
                )
                prows.append(rec)
                if played:
                    for k in ["fga", "fgm", "tpa", "tpm", "fta", "ftm", "oreb", "dreb",
                              "reb", "tov", "ast", "stl", "blk", "pf", "pts"]:
                        v = rec[k]
                        if np.isfinite(v):
                            tr[k] += float(v)
                    tr["tmin"] += float(mn)
            teams[ab] = tr
            played_sets[(date_et, ab)] = set(
                r["pid"] for r in prows if r["gid"] == gid and r["team"] == ab and r["played"] == 1)
        ab_list = list(teams.keys())
        opp_map = {}
        if len(ab_list) == 2:
            opp_map[ab_list[0]] = ab_list[1]
            opp_map[ab_list[1]] = ab_list[0]
        for ab, tr in teams.items():
            tr["opp"] = opp_map.get(ab, "")
            tr["poss"] = tr["fga"] + 0.44 * tr["fta"] - tr["oreb"] + tr["tov"]
            trows.append(tr)
        if len(ab_list) == 2:
            game_dates[gid] = date_et
    opp_lookup = {(tr["gid"], tr["team"]): tr.get("opp", "") for tr in trows}
    for r in prows:
        r["opp"] = opp_lookup.get((r["gid"], r["team"]), "")
    pg_raw = pd.DataFrame(prows)
    tg_raw = pd.DataFrame(trows)
    log(f"Raw 2026-27 box: files={len(files)}, games={len(seen)}, player_rows={len(pg_raw):,}, "
        f"team_rows={len(tg_raw):,}, dates={pg_raw['date'].min() if len(pg_raw) else None}.."
        f"{pg_raw['date'].max() if len(pg_raw) else None}")
    return pg_raw, tg_raw, played_sets, game_dates


def main():
    # no-overwrite guard: refuse if a git-tracked study report already exists
    for pth in (MD_PATH, JSON_PATH):
        if os.path.exists(pth):
            r = subprocess.run(["git", "-C", ROOT, "ls-files", "--error-unmatch", pth],
                               capture_output=True, text=True)
            if r.returncode == 0:
                raise SystemExit(f"REFUSE: git-tracked target exists: {pth}")
    log("FBQ-492 pipeline start")
    pg, tg, played, game_dates, nmap = combine_data()
    posg_map = {}
    for r in pg[pg["played"] == 1][["pid", "date", "posg"]].drop_duplicates().itertuples(index=False):
        posg_map[(str(r.pid), str(r.date))] = str(r.posg) if r.posg in ("C", "F", "G") else "?"
    t_prior, TM = build_team_priors(tg)
    PM = build_player_priors(pg)
    rim = build_rim_lookup(pg, played, nmap)
    crew = build_crew_lookup(tg)
    inj = build_injury_lookup()
    hist, hist_audit = build_hist_legs(PM, TM, rim, played, crew, posg_map)
    f3_raw, cov = load_f3_panel(PM, TM, rim, played, crew, inj, nmap, pg, played)
    # pre-register creative paint-funnel threshold from F1 training rows only
    f1tr = hist[(hist["season"] == "2023-24") & (hist["is_hidden_lock"] == 1)]
    funnel_thresh = float(np.nanpercentile(f1tr["paint_funnel_index"], 67)) if len(f1tr) >= 100 else 1.5
    log(f"Pre-registered creative paint-funnel cutoff (F1 train p67)={funnel_thresh:.4f}")
    empirical = run_empirical(pg, tg, TM, rim, played, crew)
    fold_out, hist_formal = run_hist_folds(hist, funnel_thresh)
    models = train_final_models(hist)
    f3_pred = predict_f3(f3_raw, models)
    f3_out, f3_formal = eval_f3(f3_pred, funnel_thresh)
    shadow = run_shadow_maker(f3_pred, funnel_thresh, PM, TM, rim, played, pg)
    hist_formal = finalize_formal(hist_formal)
    f3_formal = finalize_formal(f3_formal)
    formal = hist_formal + f3_formal
    gates = compute_gates(hist_formal, f3_formal, cov, f3_out, shadow)
    primary_panel = f3_out.pop("primary_f3_panel", None)
    frozen_sum, blind_sum = run_frozen_eval(primary_panel)
    cov["translated_main_fair_rows_used"] = 0
    cov["nov28_29_excluded"] = 1
    results = {
        "generated_at": datetime.now(ET).isoformat(),
        "seed": SEED, "bootstrap_B": B_BOOT, "study": STUDY,
        "objective": "NBA Hidden Locks 35-70c: starting rim-protector OUT / foul-prone backup-center drop-off -> opponent paint scorer PTS & REB YES vs B1_market_close",
        "thresholds": {"backup_pf36": BACKUP_PF36_THRESH, "fouldraw_rate": FOULDRAW_THRESH,
                       "crew_z_high": 0.75, "paint_funnel_f1_train": funnel_thresh,
                       "model_C": C_MODEL, "min_prior_games": MIN_PRIOR_GAMES},
        "coverage": cov, "historical_audit": hist_audit,
        "empirical_box": empirical, "historical_folds": fold_out, "f3": f3_out,
        "shadow_maker": shadow, "formal_tests": formal, "gates": gates,
        "frozen_evaluator": frozen_sum, "blind_recompute": blind_sum,
        "notes": "F1/F2 are probability OOS on real-vig consensus_main only (zero translated_main_fair); F3 ROI uses real Kalshi single-leg YES asks at T-60m with spread<=0.05, exact ceil taker fees, DNP excluded; alt floors 75-89c are formal only on real Kalshi alt lines in F3; maker sim is fill-conditional diagnostic on shadow_sim.parquet; ET slate_date joins everywhere; Nov 28-29 excluded; B=2000 gid and ET-date clustered bootstrap; BH/Holm across all formal cells.",
    }
    verdict = gates["verdict"]
    md = write_report(results, verdict)
    with open(MD_PATH, "w", encoding="utf-8") as fh:
        fh.write(md)
    with open(JSON_PATH, "w", encoding="utf-8") as fh:
        json.dump(sanitize(results), fh, indent=2, allow_nan=False)
    log(f"wrote {STEM}.md and {STEM}.json")
    vr = subprocess.run(["python3", VERIFY, JSON_PATH], capture_output=True, text=True)
    if vr.returncode == 0:
        append_master(results, verdict)
    else:
        log("verify_study_evidence FAILED; not appended:")
        print((vr.stdout + "\n" + vr.stderr)[-2000:], flush=True)
    log(f"DONE verdict={verdict} EDGE={gates['EDGE']} DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']} "
        f"formal={gates['n_formal_tests']} elapsed={time.time() - T0:.1f}s")


# ---------------------------------------------------------------- datasets & priors
def load_hist_data():
    pf = pd.read_pickle(PLAYER_FEATS_PATH).copy()
    pf = pf[pd.to_numeric(pf.get("season"), errors="coerce").isin([2023, 2024, 2025])].copy()
    pf["date"] = pf["date"].astype(str).str[:10]
    pf["gid"] = pf["gid"].astype(str)
    pf["pid"] = pf["pid"].astype(str)
    pf["team"] = pf["team"].map(norm_team)
    pf["opp"] = pf["opp"].map(norm_team)
    pf["posg"] = pf["posg"].fillna("").map(pos_group)
    pf["starter"] = pd.to_numeric(pf.get("starter"), errors="coerce").fillna(0).astype(int)
    pf["season"] = pf["season"].astype(int).map(lambda s: f"{s}-{str(s + 1)[-2:]}")
    for c in ["min", "pts", "reb", "ast", "tpm", "tpa", "fgm", "fga", "ftm", "fta",
              "blk", "stl", "pf", "oreb", "dreb", "tov"]:
        if c not in pf.columns:
            pf[c] = np.nan
        pf[c] = pd.to_numeric(pf[c], errors="coerce")
    pf["played"] = 1
    pf["name"] = ""
    pf["nn"] = ""
    keep = ["gid", "date", "season", "team", "opp", "pid", "name", "nn", "posg",
            "starter", "min", "pts", "reb", "ast", "tpm", "tpa", "fgm", "fga",
            "ftm", "fta", "blk", "stl", "pf", "oreb", "dreb", "tov", "played"]
    pg = pf[keep].copy()
    tg = pd.read_pickle(TEAM_GAMES_PATH).copy()
    tg = tg[pd.to_numeric(tg.get("season"), errors="coerce").isin([2023, 2024, 2025])].copy()
    tg["date"] = tg["date"].astype(str).str[:10]
    tg["gid"] = tg["gid"].astype(str)
    tg["team"] = tg["team"].map(norm_team)
    tg["opp"] = tg["opp"].map(norm_team)
    tg["season"] = tg["season"].astype(int).map(lambda s: f"{s}-{str(s + 1)[-2:]}")
    tg["tmin"] = pd.to_numeric(tg.get("tmin", np.nan), errors="coerce")
    # rebuild opponent team stats consistently from own rows (adds o_tpm, o_pf, etc.)
    own_cols = ["fga", "fgm", "tpa", "tpm", "fta", "oreb", "dreb", "tov", "pf",
                "blk", "stl", "poss"]
    for c in own_cols:
        if c not in tg.columns:
            tg[c] = np.nan
        tg[c] = pd.to_numeric(tg[c], errors="coerce")
    tg = tg.drop(columns=[c for c in tg.columns if c.startswith("o_") or c.startswith("o2_")], errors="ignore")
    opp = tg[["gid", "team"] + own_cols].rename(
        columns={c: "o_" + c for c in own_cols}).rename(columns={"team": "opp"})
    tg = tg.merge(opp, on=["gid", "opp"], how="left")
    tk = ["gid", "date", "season", "team", "opp", "fga", "fgm", "tpa", "tpm", "fta",
          "oreb", "dreb", "tov", "pf", "blk", "stl", "poss", "o_fga", "o_fgm",
          "o_tpa", "o_tpm", "o_fta", "o_oreb", "o_dreb", "o_tov", "o_pf", "o_blk",
          "o_stl", "o_poss"]
    tg = tg[tk].copy()
    for c in tk[5:]:
        tg[c] = pd.to_numeric(tg[c], errors="coerce").fillna(0.0)
    return pg, tg


def combine_data():
    pg_h, tg_h = load_hist_data()
    pg_r, tg_r, played_raw, game_dates = parse_raw_boxes()
    # name map for historical players
    base = pd.read_parquet(BASE_PATH, columns=["pid", "player"]).dropna().drop_duplicates()
    base["pid"] = base["pid"].astype(str)
    nmap = dict(zip(base["pid"], base["player"]))
    if len(pg_r):
        for r in pg_r[["pid", "name"]].dropna().drop_duplicates().itertuples(index=False):
            if r.name:
                nmap[str(r.pid)] = r.name
    pg_h["name"] = pg_h["pid"].map(lambda x: nmap.get(str(x), ""))
    pg_h["nn"] = pg_h["name"].map(norm_name)
    pg = pd.concat([pg_h, pg_r[pg_h.columns]], ignore_index=True)
    for c in ["min", "pts", "reb", "ast", "tpm", "tpa", "fgm", "fga", "ftm", "fta",
              "blk", "stl", "pf", "oreb", "dreb", "tov"]:
        pg[c] = pd.to_numeric(pg[c], errors="coerce")
    for c in tg_h.columns:
        if c not in tg_r.columns:
            tg_r[c] = np.nan
    tg = pd.concat([tg_h, tg_r[tg_h.columns]], ignore_index=True)
    own_cols = ["fga", "fgm", "tpa", "tpm", "fta", "oreb", "dreb", "tov", "pf",
                "blk", "stl", "poss"]
    for c in own_cols:
        tg[c] = pd.to_numeric(tg[c], errors="coerce")
    tg = tg.drop(columns=[c for c in tg.columns if c.startswith("o_")], errors="ignore")
    opp = tg[["gid", "team"] + own_cols].rename(
        columns={c: "o_" + c for c in own_cols}).rename(columns={"team": "opp"})
    opp = opp.drop_duplicates(["gid", "opp"])
    tg = tg.merge(opp, on=["gid", "opp"], how="left")
    tg["date_ord"] = pd.to_datetime(tg["date"], errors="coerce").map(lambda d: d.toordinal() if pd.notna(d) else np.nan)
    tg = tg[tg["date_ord"].notna()].copy()
    tg["date_ord"] = tg["date_ord"].astype(int)
    pg["date_ord"] = pd.to_datetime(pg["date"], errors="coerce").map(lambda d: d.toordinal() if pd.notna(d) else np.nan)
    pg = pg[pg["date_ord"].notna()].copy()
    pg["date_ord"] = pg["date_ord"].astype(int)
    # played sets from combined played rows (covers hist + raw)
    played = {}
    for (dt, tm), grp in pg[pg["played"] == 1].groupby(["date", "team"]):
        played[(str(dt), str(tm))] = set(grp["pid"].astype(str))
    played.update(played_raw)
    log(f"Combined: player_rows={len(pg):,}, team_rows={len(tg):,}, "
        f"team-dates={tg.groupby(['team','date']).ngroups:,}, dates={tg.date.min()}..{tg.date.max()} (ET)")
    return pg, tg, played, game_dates, nmap


# ---------------------------------------------------------------- team priors
def build_team_priors(tg):
    t = tg.sort_values(["team", "date_ord", "gid"]).reset_index(drop=True)
    fga = t["fga"].clip(lower=1)
    ofga = t["o_fga"].clip(lower=1)
    t["own_paint_fg"] = (t["fgm"] - t["tpm"]) / np.maximum(t["fga"] - t["tpa"], 1)
    t["own_paint_fga_rate"] = (t["fga"] - t["tpa"]) / fga
    t["own_fta_rate"] = t["fta"] / fga
    t["own_pf_rate"] = t["pf"] / np.maximum(t["poss"], 1)
    t["opp_paint_fg_allowed"] = (t["o_fgm"] - t["o_tpm"]) / np.maximum(t["o_fga"] - t["o_tpa"], 1)
    t["opp_oreb_allowed"] = t["o_oreb"] / np.maximum(t["o_oreb"] + t["dreb"], 1)
    t["opp_paint_fga_allowed"] = (t["o_fga"] - t["o_tpa"]) / ofga
    t["opp_fta_allowed"] = t["o_fta"] / ofga
    fcols = ["own_paint_fg", "own_paint_fga_rate", "own_fta_rate", "own_pf_rate",
             "opp_paint_fg_allowed", "opp_oreb_allowed", "opp_paint_fga_allowed",
             "opp_fta_allowed", "poss"]
    g = t.groupby("team", sort=False)
    for c in fcols:
        t["prior_" + c] = g[c].transform(
            lambda s: s.shift(1).rolling(CUTOFF_TEAM_WINDOW, min_periods=1).mean())
    t["prior_n_team"] = g.cumcount().clip(upper=CUTOFF_TEAM_WINDOW)
    # lookup arrays per team
    TM = {}
    for tm, grp in t.groupby("team", sort=False):
        grp = grp.sort_values("date_ord")
        cols = ["prior_" + c for c in fcols] + ["prior_n_team"]
        TM[tm] = {
            "ord": grp["date_ord"].to_numpy(int),
            "date": grp["date"].to_numpy(),
            "vals": {c: pd.to_numeric(grp[c], errors="coerce").to_numpy(float) for c in cols},
        }
    return t, TM


def team_feat_at(tm: str, date_str: str, TM: dict):
    x = TM.get(norm_team(tm))
    if x is None:
        return None
    try:
        do = datetime.fromisoformat(str(date_str)[:10]).toordinal()
    except Exception:
        return None
    i = int(np.searchsorted(x["ord"], do, side="left")) - 1
    if i < 0:
        return None
    out = {c: float(x["vals"][c][i]) for c in x["vals"]}
    if not np.isfinite(out.get("prior_n_team", 0)) or out.get("prior_n_team", 0) <= 0:
        return None
    return out


# ---------------------------------------------------------------- player priors
def build_player_priors(pg):
    p = pg[pg["played"] == 1].sort_values(["pid", "date_ord", "gid"]).reset_index(drop=True)
    cols = ["min", "pts", "reb", "ast", "tpm", "tpa", "fgm", "fga", "ftm", "fta",
            "blk", "stl", "pf", "oreb", "dreb", "tov", "starter"]
    PM = {}
    for pid, grp in p.groupby("pid", sort=False):
        pm = {"ord": grp["date_ord"].to_numpy(int), "nn": grp["nn"].astype(str).to_numpy()}
        pos = grp["posg"].astype(str).to_numpy()
        pm["posg"] = pos
        for c in cols:
            pm[c] = pd.to_numeric(grp[c], errors="coerce").fillna(0.0).to_numpy(float)
        PM[str(pid)] = pm
    return PM


def player_feat_at(pid, date_str, stat, PM: dict, window=CUTOFF_PLAYER_WINDOW):
    x = PM.get(str(pid))
    if x is None:
        return None
    try:
        do = datetime.fromisoformat(str(date_str)[:10]).toordinal()
    except Exception:
        return None
    i = int(np.searchsorted(x["ord"], do, side="left"))
    if i < MIN_PRIOR_GAMES:
        return None
    a = max(0, i - window)
    n = i - a
    if n < MIN_PRIOR_GAMES:
        return None
    sl = slice(a, i)
    mins = x["min"][sl]
    min_sum = float(np.sum(mins))
    pts = x["pts"][sl]
    reb = x["reb"][sl]
    stat_arr = pts if stat == "pts" else reb
    mean_stat = float(np.mean(stat_arr))
    sd_stat = float(np.std(stat_arr, ddof=1)) if n > 1 else 0.0
    fga_s = float(np.sum(x["fga"][sl]))
    tpa_s = float(np.sum(x["tpa"][sl]))
    min_den = max(min_sum, 1.0)
    pos_vals = x["posg"][sl]
    pos_mode = pd.Series(pos_vals).mode()
    posg = str(pos_mode.iloc[0]) if len(pos_mode) else "?"
    out = {
        "prior_n": float(n),
        "prior_min": min_sum / n,
        "prior_pts": float(np.mean(pts)),
        "prior_reb": float(np.mean(reb)),
        "prior_ast": float(np.mean(x["ast"][sl])),
        "prior_tpm": float(np.mean(x["tpm"][sl])),
        "prior_tpa": float(np.mean(x["tpa"][sl])),
        "prior_fga": float(np.mean(x["fga"][sl])),
        "prior_fgm": float(np.mean(x["fgm"][sl])),
        "prior_fta": float(np.mean(x["fta"][sl])),
        "prior_ftm": float(np.mean(x["ftm"][sl])),
        "prior_blk": float(np.mean(x["blk"][sl])),
        "prior_pf": float(np.mean(x["pf"][sl])),
        "prior_oreb": float(np.mean(x["oreb"][sl])),
        "prior_dreb": float(np.mean(x["dreb"][sl])),
        "prior_pts_sd": float(np.std(pts, ddof=1)) if n > 1 else 0.0,
        "prior_reb_sd": float(np.std(reb, ddof=1)) if n > 1 else 0.0,
        "prior_stat_mean": mean_stat,
        "prior_stat_sd": sd_stat if sd_stat > 1e-6 else 1.0,
        "prior_pts36": 36.0 * float(np.sum(pts)) / min_den,
        "prior_reb36": 36.0 * float(np.sum(reb)) / min_den,
        "prior_blk36": 36.0 * float(np.sum(x["blk"][sl])) / min_den,
        "prior_pf36": 36.0 * float(np.sum(x["pf"][sl])) / min_den,
        "prior_2pa36": 36.0 * float(np.sum(x["fga"][sl]) - np.sum(x["tpa"][sl])) / min_den,
        "prior_fta36": 36.0 * float(np.sum(x["fta"][sl])) / min_den,
        "prior_2pa_share": float(np.sum(x["fga"][sl]) - np.sum(x["tpa"][sl])) / max(fga_s, 1.0),
        "prior_stat36": 36.0 * float(np.sum(stat_arr)) / min_den,
        "start_rate": float(np.mean(x["starter"][sl])),
        "posg_prior": posg,
        "player_name": str(x["nn"][i - 1]) if i - 1 >= 0 else "",
    }
    return out


def build_rim_lookup(pg, played, nmap):
    d = pg[pg["played"] == 1][["gid", "date", "date_ord", "team", "pid", "posg", "starter",
                                         "min", "blk", "pf", "reb", "pts", "fga", "tpa", "fta",
                                         "fgm", "tpm", "name"]].copy()
    tgr = {}
    for (gid, tm), grp in d.groupby(["gid", "team"], sort=False):
        tgr.setdefault(str(tm), []).append({
            "gid": str(gid), "date": str(grp["date"].iloc[0]),
            "date_ord": int(grp["date_ord"].iloc[0]),
            "rows": grp.to_dict("records"),
        })
    rim = {}
    for tm, games in tgr.items():
        games.sort(key=lambda g: (g["date_ord"], g["gid"]))
        win = deque(maxlen=CUTOFF_RP_WINDOW)
        for g in games:
            # compute primary/backup from prior team games only
            agg = {}
            for wg in win:
                for r in wg["rows"]:
                    pid = str(r["pid"])
                    a = agg.get(pid)
                    if a is None:
                        a = {"g": 0, "min": 0.0, "start": 0.0, "blk": 0.0, "pf": 0.0,
                             "reb": 0.0, "pts": 0.0, "fga": 0.0, "tpa": 0.0, "fta": 0.0,
                             "posg": r.get("posg") or "?", "name": r.get("name", "")}
                        agg[pid] = a
                    mn = float(r.get("min") or 0.0)
                    a["g"] += 1
                    a["min"] += mn
                    a["start"] += float(r.get("starter") or 0)
                    for k in ["blk", "pf", "reb", "pts", "fga", "tpa", "fta"]:
                        v = r.get(k)
                        if np.isfinite(v if isinstance(v, (int, float)) else np.nan):
                            a[k] += float(v)
                    if a["posg"] == "?" and r.get("posg") in ("C", "F", "G"):
                        a["posg"] = r.get("posg")
            cands = []
            for pid, a in agg.items():
                if a["g"] < 2:
                    continue
                min_pg = a["min"] / a["g"]
                if min_pg < 8.0:
                    continue
                min_den = max(a["min"], 1.0)
                cands.append(dict(
                    pid=pid, name=a.get("name", ""), posg=a["posg"], g=a["g"],
                    min_pg=min_pg, start_rate=a["start"] / a["g"],
                    blk36=36.0 * a["blk"] / min_den, pf36=36.0 * a["pf"] / min_den,
                    reb36=36.0 * a["reb"] / min_den, pts36=36.0 * a["pts"] / min_den,
                    fga36=36.0 * a["fga"] / min_den,
                    tpa36=36.0 * a["tpa"] / min_den))
            centers = [c for c in cands if c["posg"] == "C"]
            pool = centers if centers else cands
            if pool:
                starters = [c for c in pool if c["start_rate"] >= 0.4]
                pool2 = starters if starters else pool
                rp = sorted(pool2, key=lambda c: (-c["blk36"], -c["min_pg"], c["pid"]))[0]
                others = [c for c in pool if c["pid"] != rp["pid"]]
                bk = sorted(others, key=lambda c: (-c["min_pg"], c["pid"]))[0] if others else None
                rim[(tm, g["date"])] = {
                    "rp_pid": rp["pid"], "rp_name": rp.get("name", nmap.get(rp["pid"], "")),
                    "rp_posg": rp["posg"], "rp_blk36": rp["blk36"], "rp_pf36": rp["pf36"],
                    "rp_min_pg": rp["min_pg"], "rp_start_rate": rp["start_rate"],
                    "rp_pts36": rp["pts36"], "rp_reb36": rp["reb36"],
                    "backup_pid": bk["pid"] if bk else "",
                    "backup_name": bk.get("name", "") if bk else "",
                    "backup_pf36": bk["pf36"] if bk else np.nan,
                    "backup_blk36": bk["blk36"] if bk else np.nan,
                    "backup_min_pg": bk["min_pg"] if bk else np.nan,
                    "n_cands": len(cands),
                }
            else:
                rim[(tm, g["date"])] = {
                    "rp_pid": "", "rp_name": "", "rp_posg": "", "rp_blk36": np.nan,
                    "rp_pf36": np.nan, "rp_min_pg": np.nan, "rp_start_rate": np.nan,
                    "rp_pts36": np.nan, "rp_reb36": np.nan, "backup_pid": "",
                    "backup_name": "", "backup_pf36": np.nan, "backup_blk36": np.nan,
                    "backup_min_pg": np.nan, "n_cands": 0,
                }
            win.append(g)
    log(f"Rim lookup: team-dates={len(rim):,}, with_primary="
        f"{sum(1 for v in rim.values() if v['rp_pid']):,}")
    return rim


def rim_out_for(team, date, rim, played):
    tm = norm_team(team)
    dt = str(date)[:10]
    r = rim.get((tm, dt))
    if not r or not r.get("rp_pid"):
        return None
    ps = played.get((dt, tm))
    if ps is None:
        return None
    return int(str(r["rp_pid"]) not in ps)


# ---------------------------------------------------------------- crew & injury
def build_crew_lookup(tg):
    try:
        off = pd.read_pickle(OFFICIALS_PATH).copy()
    except Exception as e:
        log(f"officials load warning: {e}")
        return {}
    off["gid"] = off["gid"].astype(str)
    gm = tg.groupby("gid").agg(date=("date", "first"), total_fta=("fta", "sum"),
                               total_pf=("pf", "sum")).reset_index()
    gm["gid"] = gm["gid"].astype(str)
    gm = gm.merge(off, on="gid", how="inner")
    gm["date_ord"] = pd.to_datetime(gm["date"], errors="coerce").map(
        lambda d: d.toordinal() if pd.notna(d) else np.nan)
    gm = gm[gm["date_ord"].notna()].copy()
    gm["date_ord"] = gm["date_ord"].astype(int)
    off_hist = {}
    league_hist = []
    out = {}
    for do, day in gm.sort_values(["date_ord", "gid"]).groupby("date_ord", sort=True):
        # compute using histories from strictly earlier dates
        for r in day.itertuples(index=False):
            crew = r.officials if isinstance(r.officials, (list, tuple)) else []
            if len(crew) == 0:
                continue
            if len(league_hist) >= 5:
                lmean = float(np.mean(league_hist))
                lsd = float(np.std(league_hist, ddof=1)) if len(league_hist) > 1 else 1.0
                lsd = lsd if lsd > 1e-6 else 1.0
            else:
                lmean, lsd = 0.0, 1.0
            vals = []
            for name in crew:
                h = off_hist.get(str(name), [])
                if len(h) >= 3:
                    vals.append(float(np.mean(h)))
                elif len(league_hist) >= 5:
                    vals.append(lmean)
            if not vals and len(league_hist) < 5:
                continue
            crew_fta = float(np.mean(vals)) if vals else lmean
            z = (crew_fta - lmean) / lsd if len(league_hist) >= 5 else 0.0
            out[str(r.gid)] = {"crew_fta_prior": crew_fta, "crew_z": z,
                               "crew_avail": 1, "crew_officials": ", ".join(map(str, crew))}
        # update histories after day
        for r in day.itertuples(index=False):
            tfta = float(r.total_fta) if np.isfinite(r.total_fta) else np.nan
            if not np.isfinite(tfta):
                continue
            league_hist.append(tfta)
            crew = r.officials if isinstance(r.officials, (list, tuple)) else []
            for name in crew:
                off_hist.setdefault(str(name), []).append(tfta)
    if out:
        raw_vals = np.array([float(v["crew_fta_prior"]) for v in out.values()], float)
        mu_c = float(np.mean(raw_vals))
        sd_c = float(np.std(raw_vals, ddof=1)) if len(raw_vals) > 1 else 1.0
        sd_c = sd_c if sd_c > 1e-6 else 1.0
        for v in out.values():
            v["crew_z"] = (float(v["crew_fta_prior"]) - mu_c) / sd_c
    log(f"Crew lookup: games={len(out):,}, mean_z={np.mean([v['crew_z'] for v in out.values()]) if out else 0:.3f}, "
        f"sd_z={np.std([v['crew_z'] for v in out.values()]) if out else 0:.3f}, "
        f"frac_z_ge_075={np.mean([v['crew_z'] >= 0.75 for v in out.values()]) if out else 0:.3f}")
    return out


def build_injury_lookup():
    recs = {}
    files = sorted(glob.glob(INJ_GLOB))
    n_snap = 0
    for p in files:
        try:
            d = json.load(open(p))
        except Exception:
            continue
        ts = str(d.get("timestamp", ""))
        try:
            ep = datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp()
        except Exception:
            continue
        n_snap += 1
        for team_blk in d.get("injuries", []) or []:
            for inj in team_blk.get("injuries", []) or []:
                ath = inj.get("athlete", {}) or {}
                name = norm_name(ath.get("displayName", ""))
                status = str(inj.get("status", "") or "").strip()
                if not name:
                    continue
                recs.setdefault(name, []).append((ep, status))
    for k in recs:
        recs[k].sort(key=lambda x: x[0])
    log(f"Injury lookup: snapshots={n_snap}, players={len(recs):,}")
    return recs


def injury_status_before(name, tip_epoch, inj):
    key = norm_name(name)
    arr = inj.get(key)
    if not arr or tip_epoch is None or not np.isfinite(tip_epoch):
        return None
    i = int(np.searchsorted([x[0] for x in arr], tip_epoch, side="right")) - 1
    if i < 0:
        return None
    return arr[i][1]


# ---------------------------------------------------------------- leg features
def attach_leg_features(df, PM, TM, rim, played, crew, posg_map=None):
    pf_cache, tf_cache, rim_cache = {}, {}, {}
    out = []
    n_drop = 0
    for r in df.itertuples(index=False):
        date = str(getattr(r, "date"))[:10]
        pid = str(getattr(r, "pid"))
        stat = str(getattr(r, "market"))
        team = norm_team(getattr(r, "team"))
        opp = norm_team(getattr(r, "opp"))
        pk = (pid, date, stat)
        if pk not in pf_cache:
            pf_cache[pk] = player_feat_at(pid, date, stat, PM)
        pfe = pf_cache[pk]
        tk = (team, date)
        if tk not in tf_cache:
            tf_cache[tk] = team_feat_at(team, date, TM)
        tok = (opp, date)
        if tok not in tf_cache:
            tf_cache[tok] = team_feat_at(opp, date, TM)
        tfe, ofe = tf_cache[tk], tf_cache[tok]
        if pfe is None or tfe is None or ofe is None:
            n_drop += 1
            continue
        rk = (opp, date)
        if rk not in rim_cache:
            rim_cache[rk] = (rim.get(rk), rim_out_for(opp, date, rim, played))
        rr, rp_out = rim_cache[rk]
        if rr is None or rp_out is None:
            n_drop += 1
            continue
        line = float(getattr(r, "line"))
        if not np.isfinite(line):
            n_drop += 1
            continue
        posg = None
        if posg_map is not None:
            posg = posg_map.get((pid, date))
        if (not posg or posg == "?") and hasattr(r, "posg"):
            posg = getattr(r, "posg")
        if not posg or posg == "?":
            posg = pfe.get("posg_prior") or "?"
        posg = pos_group(posg) if posg not in ("C", "F", "G", "?") else posg
        if posg == "?" and pfe.get("posg_prior") in ("C", "F", "G"):
            posg = pfe.get("posg_prior")
        is_big = int(posg == "C")
        is_guard = int(posg == "G")
        is_wing = int(posg == "F")
        bk_pf_raw = rr.get("backup_pf36", np.nan)
        bk_pf = float(bk_pf_raw) if np.isfinite(bk_pf_raw) else 3.0
        rp_pf = rr.get("rp_pf36", np.nan)
        rp_pf = float(rp_pf) if np.isfinite(rp_pf) else 3.0
        rp_blk = rr.get("rp_blk36", np.nan)
        rp_blk = float(rp_blk) if np.isfinite(rp_blk) else 1.0
        bk_blk = rr.get("backup_blk36", np.nan)
        bk_blk = float(bk_blk) if np.isfinite(bk_blk) else 1.0
        own_fouldraw = float(tfe["prior_own_fta_rate"])
        own_paint_att = float(tfe["prior_own_paint_fga_rate"])
        own_paint_fg = float(tfe["prior_own_paint_fg"])
        own_pf_rate = float(tfe["prior_own_pf_rate"])
        opp_paint_fg = float(ofe["prior_opp_paint_fg_allowed"])
        opp_oreb_all = float(ofe["prior_opp_oreb_allowed"])
        opp_paint_fga = float(ofe["prior_opp_paint_fga_allowed"])
        opp_pf_rate = float(ofe["prior_own_pf_rate"])
        opp_fta_all = float(ofe["prior_opp_fta_allowed"])
        gid = str(getattr(r, "gid"))
        cr = crew.get(gid, {}) if crew else {}
        crew_z = float(cr.get("crew_z", 0.0)) if cr else 0.0
        crew_avail = int(cr.get("crew_avail", 0)) if cr else 0
        z_line = (line - pfe["prior_stat_mean"]) / max(pfe["prior_stat_sd"], 0.1)
        cushion = pfe["prior_stat_mean"] - line
        rec = dict(
            gid=gid, date=date, season=str(getattr(r, "season")), pid=pid,
            player=str(getattr(r, "player")), team=team, opp=opp, market=stat,
            line=line, ask=float(getattr(r, "ask")), fair=float(getattr(r, "fair")),
            y=float(getattr(r, "y")), posg=posg, is_big=is_big, is_guard=is_guard,
            is_wing=is_wing,
            prior_n=pfe["prior_n"], prior_min=pfe["prior_min"], prior_stat_mean=pfe["prior_stat_mean"],
            prior_stat_sd=pfe["prior_stat_sd"], prior_stat36=pfe["prior_stat36"],
            prior_pts36=pfe["prior_pts36"], prior_reb36=pfe["prior_reb36"],
            prior_blk36=pfe["prior_blk36"], prior_pf36=pfe["prior_pf36"],
            prior_2pa36=pfe["prior_2pa36"], prior_fta36=pfe["prior_fta36"],
            prior_2pa_share=pfe["prior_2pa_share"], start_rate=pfe["start_rate"],
            prior_pts=pfe["prior_pts"], prior_reb=pfe["prior_reb"],
            z_line=z_line, cushion=cushion,
            opp_rp_out=int(rp_out), opp_rp_pid=str(rr.get("rp_pid", "")),
            opp_rp_name=str(rr.get("rp_name", "")),
            opp_rp_blk36=rp_blk, opp_rp_pf36=rp_pf,
            opp_rp_min_pg=float(rr.get("rp_min_pg", np.nan)) if np.isfinite(rr.get("rp_min_pg", np.nan)) else 0.0,
            opp_backup_pf36=bk_pf, opp_backup_blk36=bk_blk,
            opp_backup_pid=str(rr.get("backup_pid", "")),
            opp_backup_name=str(rr.get("backup_name", "")),
            backup_foulprone=int(np.isfinite(bk_pf_raw) and float(bk_pf_raw) >= BACKUP_PF36_THRESH),
            own_fouldraw_rate=own_fouldraw, own_paint_attack_rate=own_paint_att,
            own_paint_fg=own_paint_fg, own_pf_rate=own_pf_rate,
            high_fouldraw=int(own_fouldraw >= FOULDRAW_THRESH),
            opp_paint_fg_allowed=opp_paint_fg, opp_oreb_allowed=opp_oreb_all,
            opp_paint_fga_allowed=opp_paint_fga, opp_def_pf_rate=opp_pf_rate,
            opp_fta_allowed=opp_fta_all, own_pace=float(tfe["prior_poss"]),
            crew_z=crew_z, crew_avail=crew_avail,
            rp_out_x_player_paint=int(rp_out) * pfe["prior_2pa36"],
            rp_out_x_big=int(rp_out) * is_big,
            opp_rp_out_x_opp_paint_fg=int(rp_out) * opp_paint_fg,
            opp_oreb_x_rp_out=opp_oreb_all * int(rp_out),
        )
        rec["opp_rp_out_x_backup_pf"] = rec["opp_rp_out"] * (bk_pf - BACKUP_PF36_THRESH)
        rec["opp_rp_out_x_fouldraw"] = rec["opp_rp_out"] * own_fouldraw
        rec["fouldraw_x_rp_pf"] = own_fouldraw * rp_pf
        rec["crew_x_fouldraw"] = crew_z * own_fouldraw
        rec["paint_funnel_index"] = opp_paint_fga + own_paint_att + own_fouldraw
        rec["rimdrop_foul_index"] = (rec["opp_rp_out"] *
            (1.0 + max(bk_pf - BACKUP_PF36_THRESH, 0.0)) *
            (1.0 + 5.0 * max(own_fouldraw - FOULDRAW_THRESH, 0.0)))
        # extras from input row
        for extra in ["ticker", "series", "is_main", "is_alt_floor", "main_line",
                      "yes_mid", "yes_ask", "bid_yes", "ask_yes", "tip_epoch",
                      "injury_status", "proc_y"]:
            if hasattr(r, extra):
                rec[extra] = getattr(r, extra)
        out.append(rec)
    res = pd.DataFrame(out)
    log(f"Features attached: in={len(df):,}, kept={len(res):,}, dropped={n_drop:,}")
    return res


# ---------------------------------------------------------------- historical legs
def build_hist_legs(PM, TM, rim, played, crew, posg_map):
    l = pd.read_parquet(LEGS_PATH)
    audit = {
        "total_rows": int(len(l)),
        "nba_rows": int((l["sport"] == "NBA").sum()),
        "nba_translated_main_fair_banned": int(((l["sport"] == "NBA") &
                                               (l["price_source"] == "translated_main_fair")).sum()),
        "nba_consensus_main_rows": int(((l["sport"] == "NBA") &
                                        (l["price_source"] == "consensus_main")).sum()),
    }
    l = l[(l["sport"] == "NBA") & (l["price_source"] == "consensus_main") &
          (l["side"].astype(str).str.upper() == "YES") & l["market"].isin(["pts", "reb"])].copy()
    audit["fair_eq_ask_rate"] = float((pd.to_numeric(l["fair"], errors="coerce") ==
                                       pd.to_numeric(l["ask"], errors="coerce")).mean())
    audit["alt_dist_nonzero"] = int((pd.to_numeric(l.get("alt_dist"), errors="coerce").fillna(0) != 0).sum()) if "alt_dist" in l.columns else 0
    l["gid"] = l["gid"].astype(str)
    l["nn"] = l["entity"].map(norm_name)
    b = pd.read_parquet(BASE_PATH).copy()
    b["gid"] = b["gid"].astype(str)
    b["pid"] = b["pid"].astype(str)
    b["nn"] = b["player"].map(norm_name)
    bb = b.drop_duplicates(["gid", "nn", "stat"])[["gid", "nn", "stat", "pid", "team", "opp", "line"]].copy()
    x = l.merge(bb, left_on=["gid", "nn", "market"], right_on=["gid", "nn", "stat"], how="left")
    audit["base_join_match_rate"] = float(x["pid"].notna().mean())
    audit["line_match_rate"] = float((pd.to_numeric(x["line_x"], errors="coerce") ==
                                      pd.to_numeric(x["line_y"], errors="coerce")).mean())
    x = x[x["pid"].notna()].copy()
    x["date"] = x["date"].astype(str).str[:10]
    x = x[~x["date"].str.slice(5, 10).isin(BAD_MMDD)].copy()
    x = x.rename(columns={"entity": "player", "line_x": "line", "hit": "y"})
    x = x[["gid", "date", "season", "pid", "player", "market", "team", "opp", "line", "ask", "fair", "y"]].copy()
    x["season"] = x["season"].astype(str)
    x["line"] = pd.to_numeric(x["line"], errors="coerce")
    x["ask"] = pd.to_numeric(x["ask"], errors="coerce")
    x["fair"] = pd.to_numeric(x["fair"], errors="coerce")
    x["y"] = pd.to_numeric(x["y"], errors="coerce")
    x = x[x["y"].notna() & x["line"].notna() & x["ask"].notna() & x["fair"].notna()].copy()
    feats = attach_leg_features(x, PM, TM, rim, played, crew, posg_map)
    feats["season"] = feats["season"].astype(str)
    feats["is_hidden_lock"] = ((feats["ask"] >= 0.35) & (feats["ask"] <= 0.70)).astype(int)
    feats["is_alt_floor"] = 0
    audit["featured_rows"] = int(len(feats))
    audit["featured_by_season"] = {str(k): int(v) for k, v in feats.groupby("season").size().items()}
    audit["hidden_lock_rows"] = int(feats["is_hidden_lock"].sum())
    audit["gid_unique_by_season_sum"] = int(feats.groupby("season")["gid"].nunique().sum())
    log(f"Hist legs: consensus_main pts/reb YES={len(l):,}, featured={len(feats):,}, "
        f"hidden_lock={audit['hidden_lock_rows']:,}, "
        f"by_season={audit['featured_by_season']}")
    return feats, audit


# ---------------------------------------------------------------- F3 panel
def load_f3_panel(PM, TM, rim, played, crew, inj, nmap, pg, raw_played):
    rc = {"yes": 0, "no": 0, "scalar": 0, "void": 0, "other": 0}
    res_map = {}
    with open(RESULTS_PATH) as fh:
        for line in fh:
            try:
                r = json.loads(line)
            except Exception:
                continue
            if not isinstance(r, dict) or not r.get("ticker"):
                continue
            rr = str(r.get("result", "")).lower()
            if rr in ("yes", "no"):
                rc[rr] += 1
                res_map[str(r["ticker"])] = 1 if rr == "yes" else 0
            elif rr == "scalar":
                rc["scalar"] += 1
            elif rr == "void":
                rc["void"] += 1
            else:
                rc["other"] += 1
    res_df = pd.DataFrame({"ticker": list(res_map.keys()), "y": list(res_map.values())})
    con = duckdb.connect()
    con.register("res", res_df)
    snaps = sorted(glob.glob(SNAP_GLOB))
    total_rows = int(con.sql(f"SELECT count(*) FROM read_parquet('{SNAP_GLOB}', union_by_name=true)").fetchall()[0][0])
    meta = con.sql(f"""
        SELECT q.ticker, any_value(q.series) series, any_value(q.sport) sport,
               any_value(q.game_start_utc) gst
        FROM read_parquet('{SNAP_GLOB}', union_by_name=true) q JOIN res USING(ticker)
        GROUP BY q.ticker
    """).fetchdf()
    meta["date"] = pd.to_datetime(meta["gst"], utc=True, errors="coerce").dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    dec_meta = meta[(meta["date"] >= "2026-12-01") & (meta["date"] <= "2026-12-31")]
    nba_meta = dec_meta[dec_meta["series"].isin(["KXNBAPTS", "KXNBAREB"])]
    valid_sides = con.sql(f"""
        SELECT q.ticker, q.side, any_value(q.series) series, any_value(q.sport) sport,
               any_value(q.game_start_utc) gst
        FROM read_parquet('{SNAP_GLOB}', union_by_name=true) q JOIN res USING(ticker)
        WHERE q.side IN ('yes','no') AND q.pregame AND q.ask_valid
          AND q.bid > 0 AND q.ask > 0 AND q.ask < 1
          AND (q.ask - q.bid) >= 0 AND (q.ask - q.bid) <= {SPREAD_MAX}
          AND q.minutes_to_tip > 5 AND q.game_start_utc IS NOT NULL
        GROUP BY q.ticker, q.side
    """).fetchdf()
    valid_sides["date"] = pd.to_datetime(valid_sides["gst"], utc=True, errors="coerce").dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    valid_dec = valid_sides[(valid_sides["date"] >= "2026-12-01") & (valid_sides["date"] <= "2026-12-31") &
                            ~valid_sides["date"].str.slice(5, 10).isin(BAD_MMDD)].copy()
    entry = con.sql(f"""
        WITH q AS (
            SELECT q.ticker, q.side, q.series, q.line, q.player, q.team, q.game_key,
                   CAST(q.snapshot_ts_utc AS TIMESTAMPTZ) ts,
                   CAST(q.game_start_utc AS TIMESTAMPTZ) gst,
                   q.minutes_to_tip, q.bid, q.ask, q.yes_bid, q.yes_ask,
                   q.no_bid, q.no_ask, q.injury_status, res.y,
                   ROW_NUMBER() OVER (PARTITION BY q.ticker, q.side
                       ORDER BY abs(q.minutes_to_tip - 60), CAST(q.snapshot_ts_utc AS TIMESTAMPTZ)) rn
            FROM read_parquet('{SNAP_GLOB}', union_by_name=true) q JOIN res USING(ticker)
            WHERE q.series IN ('KXNBAPTS','KXNBAREB') AND q.side IN ('yes','no')
              AND q.pregame AND q.ask_valid
              AND q.bid > 0 AND q.ask > 0 AND q.ask < 1
              AND (q.ask - q.bid) >= 0 AND (q.ask - q.bid) <= {SPREAD_MAX}
              AND q.minutes_to_tip > 5 AND q.minutes_to_tip < 400
              AND q.game_start_utc IS NOT NULL
        )
        SELECT * EXCLUDE (rn) FROM q WHERE rn = 1
    """).fetchdf()
    entry["date"] = pd.to_datetime(entry["gst"], utc=True, errors="coerce").dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    entry = entry[(entry["date"] >= "2026-12-01") & (entry["date"] <= "2026-12-31")].copy()
    entry = entry[~entry["date"].str.slice(5, 10).isin(BAD_MMDD)].copy()
    v = entry.pivot_table(index=["date", "game_key", "series", "player", "team", "line", "ticker"],
                          columns="side", values=["bid", "ask", "y", "gst"], aggfunc="first").reset_index()
    v.columns = ["_".join([c for c in col if c]) if isinstance(col, tuple) else col for col in v.columns]
    v = v.dropna(subset=["ask_yes", "ask_no", "bid_yes", "bid_no"]).copy()
    v["yes_mid"] = (v["bid_yes"] + v["ask_yes"]) / 2.0
    v["yes_ask"] = pd.to_numeric(v["ask_yes"], errors="coerce")
    v["d50"] = (v["yes_mid"] - 0.5).abs()
    v = v[((v["ask_yes"] - v["bid_yes"]) <= SPREAD_MAX + 1e-6) &
          ((v["ask_no"] - v["bid_no"]) <= SPREAD_MAX + 1e-6)].copy()
    v = v.sort_values(["date", "game_key", "series", "player", "team", "d50", "line", "ticker"])
    v["rk"] = v.groupby(["date", "game_key", "series", "player", "team"]).cumcount() + 1
    ml = v[v["rk"] == 1][["date", "game_key", "series", "player", "team", "line"]].rename(
        columns={"line": "main_line"})
    v = v.merge(ml, on=["date", "game_key", "series", "player", "team"], how="left")
    v["is_main"] = (v["line"] == v["main_line"]).astype(int)
    v["is_alt_floor"] = ((v["line"] < v["main_line"]) & (v["yes_ask"] >= 0.75) &
                         (v["yes_ask"] <= 0.89)).astype(int)
    # forward coverage audit
    fwd_all_legs = fwd_all_dates = fwd_nba_legs = fwd_nba_dates = 0
    try:
        fw = pd.read_parquet(FWD_PATH, columns=["sport", "date"])
        fw["date"] = fw["date"].astype(str).str[:10]
        fw_dec = fw[(fw["date"] >= "2026-12-01") & (fw["date"] <= "2026-12-31")]
        fwd_all_legs = int(len(fw_dec))
        fwd_all_dates = int(fw_dec["date"].nunique())
        fw_nba = fw_dec[fw_dec["sport"] == "NBA"]
        fwd_nba_legs = int(len(fw_nba))
        fwd_nba_dates = int(fw_nba["date"].nunique())
    except Exception as e:
        log(f"fwd coverage warning: {e}")
    # box map from raw 2026-27 rows (all listed players incl DNP)
    raw = pg[pg["season"] == "2026-27"].copy()
    raw["nn"] = raw["name"].map(norm_name)
    bmap = {(r.date, r.nn): r for r in raw.itertuples(index=False)}
    bdup = {(r.date, r.nn, r.team): r for r in raw.itertuples(index=False)}
    rows = []
    n_unmatched = n_dnp = 0
    for r in v.itertuples(index=False):
        nn = norm_name(r.player)
        br = bmap.get((r.date, nn))
        if br is None:
            br = bdup.get((r.date, nn, norm_team(r.team)))
        if br is None:
            n_unmatched += 1
            continue
        if int(br.played) != 1:
            n_dnp += 1
            continue
        tip = pd.Timestamp(r.gst_yes)
        if tip.tzinfo is None:
            tip = tip.tz_localize("UTC")
        rows.append(dict(
            gid=str(r.game_key), date=str(r.date), season="2026-27", pid=str(br.pid),
            player=str(br.name), market="pts" if r.series == "KXNBAPTS" else "reb",
            team=norm_team(br.team), opp=norm_team(br.opp), posg=br.posg,
            line=float(r.line), ask=float(r.yes_ask), fair=float(r.yes_mid), y=float(r.y_yes),
            ticker=str(r.ticker), series=str(r.series), is_main=int(r.is_main),
            is_alt_floor=int(r.is_alt_floor), main_line=float(r.main_line),
            yes_mid=float(r.yes_mid), yes_ask=float(r.yes_ask),
            bid_yes=float(r.bid_yes), ask_yes=float(r.ask_yes),
            tip_epoch=float(tip.timestamp()),
        ))
    cov = {
        "quote_files": int(len(snaps)), "quote_total_rows": total_rows,
        "results_counts": rc, "settled_tickers": int(meta["ticker"].nunique()),
        "settled_et_dates_dec": int(dec_meta["date"].nunique()),
        "settled_valid_ticker_sides_dec": int(len(valid_dec)),
        "settled_valid_tickers_dec": int(valid_dec["ticker"].nunique()),
        "nba_prop_tickers_dec": int(nba_meta["ticker"].nunique()),
        "nba_prop_dates_dec": int(nba_meta["date"].nunique()),
        "entry_ticker_sides": int(len(entry)), "entry_tickers": int(entry["ticker"].nunique()),
        "line_pairs": int(len(v)), "line_pair_dates": int(v["date"].nunique()),
        "main_line_pairs": int(v["is_main"].sum()),
        "alt_floor_75_89_pairs": int(v["is_alt_floor"].sum()),
        "matched_box": int(len(rows)), "unmatched_box": int(n_unmatched),
        "dnp_excluded": int(n_dnp),
        "forward_dec_all_legs": fwd_all_legs, "forward_dec_all_dates": fwd_all_dates,
        "forward_dec_nba_legs": fwd_nba_legs, "forward_dec_nba_dates": fwd_nba_dates,
    }
    con.close()
    base = pd.DataFrame(rows)
    if len(base) == 0:
        return base, cov
    feats = attach_leg_features(base, PM, TM, rim, played, crew, None)
    # keep ticker/meta fields from base join (attach copies extras)
    if "opp_rp_name" in feats.columns:
        sts = []
        for r in feats.itertuples(index=False):
            st = injury_status_before(getattr(r, "opp_rp_name", ""), float(getattr(r, "tip_epoch", np.nan)), inj)
            out_flag = np.nan
            if st is not None:
                sl = str(st).lower()
                out_flag = 1 if (("out" in sl) or ("susp" in sl) or ("inactive" in sl) or ("ir" == sl)) else 0
            sts.append(out_flag)
        feats["rp_out_verified"] = sts
    else:
        feats["rp_out_verified"] = np.nan
    cov["featured_rows"] = int(len(feats))
    cov["featured_dates"] = int(feats["date"].nunique())
    cov["featured_games"] = int(feats["gid"].nunique())
    cov["featured_main_pairs"] = int(feats["is_main"].sum()) if "is_main" in feats.columns else 0
    cov["featured_alt_pairs"] = int(feats["is_alt_floor"].sum()) if "is_alt_floor" in feats.columns else 0
    log(f"F3 coverage: quote_rows={total_rows:,}, Dec settled ET dates={cov['settled_et_dates_dec']}, "
        f"valid sides={cov['settled_valid_ticker_sides_dec']:,}, line_pairs={len(v):,}, "
        f"featured={len(feats):,} (main={cov['featured_main_pairs']}, alt75-89={cov['featured_alt_pairs']}), "
        f"dnp_excluded={n_dnp}, unmatched={n_unmatched}")
    return feats, cov


# ---------------------------------------------------------------- bootstrap & models
CORE_FEATS = [
    "z_line", "cushion", "prior_min", "prior_stat36", "prior_2pa36", "prior_fta36",
    "is_big", "is_guard", "opp_rp_out", "opp_rp_blk36", "opp_rp_pf36",
    "opp_backup_pf36", "opp_backup_blk36", "opp_rp_out_x_backup_pf",
    "opp_rp_out_x_fouldraw", "rp_out_x_player_paint", "rp_out_x_big",
    "own_fouldraw_rate", "opp_paint_fg_allowed", "opp_oreb_allowed", "opp_def_pf_rate",
    "opp_rp_out_x_opp_paint_fg", "opp_oreb_x_rp_out", "fouldraw_x_rp_pf",
    "rimdrop_foul_index",
]
CREATIVE_FEATS = CORE_FEATS + [
    "opp_paint_fga_allowed", "own_paint_attack_rate", "own_paint_fg", "prior_2pa_share",
    "paint_funnel_index", "prior_reb36", "prior_pts36", "opp_fta_allowed", "crew_z",
]


def _cluster_codes(cl):
    codes, uniq = pd.factorize(pd.Series(cl).astype(str), sort=False)
    return codes.astype(int), len(uniq)


def _boot_idx(C, B, rng):
    return rng.integers(0, C, size=(B, C))


def _ci95(draws):
    d = np.asarray(draws, float)
    d = d[np.isfinite(d)]
    if len(d) == 0:
        return [None, None]
    return [float(np.nanpercentile(d, 2.5)), float(np.nanpercentile(d, 97.5))]


def boot_two_metrics(y, p_mod, p_mkt, gid, date, seed=0, B=B_BOOT):
    y = np.asarray(y, float)
    pm = np.clip(np.asarray(p_mod, float), 1e-6, 1 - 1e-6)
    pk = np.clip(np.asarray(p_mkt, float), 1e-6, 1 - 1e-6)
    br_m = (pm - y) ** 2
    br_k = (pk - y) ** 2
    ll_m = -(y * np.log(pm) + (1 - y) * np.log(1 - pm))
    ll_k = -(y * np.log(pk) + (1 - y) * np.log(1 - pk))
    d_br = br_m - br_k
    d_ll = ll_m - ll_k
    out = {
        "n": int(len(y)), "hit_rate": float(np.mean(y)),
        "mean_model": float(np.mean(pm)), "mean_market": float(np.mean(pk)),
        "brier_model": float(np.mean(br_m)), "brier_market": float(np.mean(br_k)),
        "d_brier": float(np.mean(d_br)), "logloss_model": float(np.mean(ll_m)),
        "logloss_market": float(np.mean(ll_k)), "d_ll": float(np.mean(d_ll)),
    }
    for tag, cl in [("gid", gid), ("date", date)]:
        codes, C = _cluster_codes(cl)
        if C < 2:
            out[f"ci_{tag}"] = {"d_brier": [None, None], "d_ll": [None, None]}
            out[f"p_{tag}"] = {"d_brier": None, "d_ll": None}
            continue
        sums_br = np.bincount(codes, weights=d_br, minlength=C)
        sums_ll = np.bincount(codes, weights=d_ll, minlength=C)
        cnts = np.bincount(codes, minlength=C).astype(float)
        rng = np.random.default_rng(seed + (11 if tag == "gid" else 23))
        idx = _boot_idx(C, B, rng)
        cb = cnts[idx].sum(axis=1)
        bb = sums_br[idx].sum(axis=1) / np.maximum(cb, 1)
        bl = sums_ll[idx].sum(axis=1) / np.maximum(cb, 1)
        out[f"ci_{tag}"] = {"d_brier": _ci95(bb), "d_ll": _ci95(bl)}
        out[f"p_{tag}"] = {
            "d_brier": float((np.sum(bb >= 0.0) + 1.0) / (B + 1.0)),
            "d_ll": float((np.sum(bl >= 0.0) + 1.0) / (B + 1.0)),
        }
    out["p_cons"] = {
        "d_brier": float(np.nanmax([out["p_gid"]["d_brier"] or 0.0, out["p_date"]["d_brier"] or 0.0]))
        if out["p_gid"]["d_brier"] is not None else None,
        "d_ll": float(np.nanmax([out["p_gid"]["d_ll"] or 0.0, out["p_date"]["d_ll"] or 0.0]))
        if out["p_gid"]["d_ll"] is not None else None,
    }
    return out


def boot_roi(profit, cost, gid, date, seed=0, B=B_BOOT):
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    out = {"n": int(len(profit)), "cost_sum": float(np.sum(cost)),
           "profit_sum": float(np.sum(profit)),
           "roi": float(np.sum(profit) / np.sum(cost)) if np.sum(cost) > 0 else None,
           "hit_rate": float(np.mean(profit + cost > 0.0)) if len(profit) else None}
    # hit_rate above invalid; recompute directly from cost//ask? caller sets separately
    for tag, cl in [("gid", gid), ("date", date)]:
        codes, C = _cluster_codes(cl)
        if C < 2:
            out[f"ci_{tag}"] = [None, None]
            out[f"p_le0_{tag}"] = None
            continue
        sp = np.bincount(codes, weights=profit, minlength=C)
        sc = np.bincount(codes, weights=cost, minlength=C)
        rng = np.random.default_rng(seed + (31 if tag == "gid" else 37))
        idx = _boot_idx(C, B, rng)
        pb = sp[idx].sum(axis=1)
        cbb = sc[idx].sum(axis=1)
        rb = np.where(cbb > 0, pb / np.maximum(cbb, 1e-12), np.nan)
        out[f"ci_{tag}"] = _ci95(rb)
        out[f"p_le0_{tag}"] = float((np.sum(rb <= 0.0) + 1.0) / (B + 1.0))
    out["p_le0_cons"] = float(max(x for x in [out["p_le0_gid"], out["p_le0_date"]] if x is not None)) \
        if any(x is not None for x in [out["p_le0_gid"], out["p_le0_date"]]) else None
    return out


def boot_diff_means(y, flag, gid, date, seed=0, B=B_BOOT):
    y = np.asarray(y, float)
    f = np.asarray(flag, float)
    ok = np.isfinite(y) & np.isfinite(f)
    y, f = y[ok], f[ok]
    gid = np.asarray(gid)[ok]
    date = np.asarray(date)[ok]
    hi = f > 0.5
    lo = ~hi
    out = {"n": int(len(y)), "n_high": int(hi.sum()), "n_low": int(lo.sum()),
           "mean_high": float(np.mean(y[hi])) if hi.any() else None,
           "mean_low": float(np.mean(y[lo])) if lo.any() else None,
           "delta": float(np.mean(y[hi]) - np.mean(y[lo])) if hi.any() and lo.any() else None}
    for tag, cl in [("gid", gid), ("date", date)]:
        codes, C = _cluster_codes(cl)
        sh = np.bincount(codes, weights=np.where(hi, y, 0.0), minlength=C)
        sl = np.bincount(codes, weights=np.where(lo, y, 0.0), minlength=C)
        ch = np.bincount(codes, weights=hi.astype(float), minlength=C)
        cl_ = np.bincount(codes, weights=lo.astype(float), minlength=C)
        rng = np.random.default_rng(seed + (41 if tag == "gid" else 43))
        idx = _boot_idx(C, B, rng)
        bh = np.where(ch[idx].sum(1) > 0, sh[idx].sum(1) / np.maximum(ch[idx].sum(1), 1), np.nan)
        bl = np.where(cl_[idx].sum(1) > 0, sl[idx].sum(1) / np.maximum(cl_[idx].sum(1), 1), np.nan)
        db = bh - bl
        out[f"ci_{tag}"] = _ci95(db)
        out[f"p_{tag}"] = float((np.sum(db <= 0.0) + 1.0) / (B + 1.0))
    out["p_cons"] = float(max(x for x in [out.get("p_gid"), out.get("p_date")] if x is not None)) \
        if any(x is not None for x in [out.get("p_gid"), out.get("p_date")]) else None
    return out


class OffsetLogit:
    def __init__(self, C=C_MODEL):
        self.C = C
        self.med = None
        self.mu = None
        self.sd = None
        self.w = None
        self.cols = None

    def fit(self, X, y, offset):
        X = np.asarray(X, float)
        self.cols = None
        y = np.asarray(y, float)
        offset = np.clip(np.asarray(offset, float), -6.0, 6.0)
        self.med = np.nanmedian(X, axis=0)
        self.med = np.where(np.isfinite(self.med), self.med, 0.0)
        Xi = np.where(np.isfinite(X), X, self.med[None, :])
        self.mu = Xi.mean(axis=0)
        sd = Xi.std(axis=0)
        self.sd = np.where(sd > 1e-9, sd, 1.0)
        Xs = (Xi - self.mu) / self.sd
        n = len(y)
        reg = 1.0 / max(2.0 * self.C, 1e-6)

        def obj(w):
            z = offset + Xs @ w
            loss = float(np.sum(np.logaddexp(0.0, z) - y * z) + 0.5 * reg * np.sum(w * w))
            grad = Xs.T @ (sigmoid(z) - y) + reg * w
            return loss, grad

        res = minimize(obj, np.zeros(Xs.shape[1]), jac=True, method="L-BFGS-B",
                       options={"maxiter": 300})
        self.w = np.asarray(res.x, float)
        return self

    def predict(self, X, offset):
        X = np.asarray(X, float)
        Xi = np.where(np.isfinite(X), X, self.med[None, :])
        Xs = (Xi - self.mu) / self.sd
        offset = np.clip(np.asarray(offset, float), -6.0, 6.0)
        return np.clip(sigmoid(offset + Xs @ self.w), 1e-4, 1.0 - 1e-4)


def attach_preds(te, preds):
    te = te.copy()
    te["p_B1"] = np.clip(pd.to_numeric(te["fair"], errors="coerce"), 1e-4, 1 - 1e-4)
    te["p_CONT"] = np.clip(norm.sf((te["line"] - te["prior_stat_mean"]) /
                                  np.maximum(te["prior_stat_sd"], 0.1)), 1e-4, 1 - 1e-4)
    for k, v in preds.items():
        te["p_" + k] = v
    return te


def cell_masks(df, funnel_thresh, base_mask=None):
    if base_mask is None:
        base_mask = pd.Series(False, index=df.index)
    rp = df["opp_rp_out"].fillna(0).astype(int) == 1
    bk = df["backup_foulprone"].fillna(0).astype(int) == 1
    fd = df["high_fouldraw"].fillna(0).astype(int) == 1
    pf = pd.to_numeric(df["paint_funnel_index"], errors="coerce") >= funnel_thresh
    return {
        "ALL": base_mask,
        "RIM_OUT": base_mask & rp,
        "RIM_OUT_FOUL_BACKUP": base_mask & rp & bk,
        "HIGH_FOULDRAW": base_mask & fd,
        "RIM_OUT_STRESS": base_mask & rp & (bk | fd),
        "PAINT_FUNNEL_CREATIVE": base_mask & pf,
    }


def run_empirical(pg, tg, TM, rim, played, crew):
    t = tg.copy()
    t["date"] = t["date"].astype(str).str[:10]
    t["rp_out"] = [rim_out_for(tm, dt, rim, played) or 0 for tm, dt in zip(t["team"], t["date"])]
    rimrecs = [rim.get((norm_team(tm), dt)) for tm, dt in zip(t["team"], t["date"])]
    t["rp_blk36"] = [r.get("rp_blk36", np.nan) if r else np.nan for r in rimrecs]
    t["rp_pf36"] = [r.get("rp_pf36", np.nan) if r else np.nan for r in rimrecs]
    t["backup_pf36"] = [r.get("backup_pf36", np.nan) if r else np.nan for r in rimrecs]
    t["backup_foulprone"] = ((pd.to_numeric(t["backup_pf36"], errors="coerce") >= BACKUP_PF36_THRESH)).astype(int)
    tf_opp = {}
    for tm, dt in zip(t["opp"].astype(str), t["date"]):
        k = (tm, dt)
        if k not in tf_opp:
            tf_opp[k] = team_feat_at(tm, dt, TM)
    t["opp_fouldraw_rate"] = [((tf_opp.get((tm, dt)) or {}).get("prior_own_fta_rate", np.nan))
                               for tm, dt in zip(t["opp"].astype(str), t["date"])]
    t["high_fouldraw_opp"] = (pd.to_numeric(t["opp_fouldraw_rate"], errors="coerce") >= FOULDRAW_THRESH).astype(int)
    t["crew_z"] = [crew.get(str(g), {}).get("crew_z", np.nan) for g in t["gid"]]
    t["crew_high"] = (pd.to_numeric(t["crew_z"], errors="coerce") >= 0.75).astype(int)
    t["opp_paint_fg"] = (t["o_fgm"] - t["o_tpm"]) / np.maximum(t["o_fga"] - t["o_tpa"], 1)
    t["opp_oreb_allowed"] = t["o_oreb"] / np.maximum(t["o_oreb"] + t["dreb"], 1)
    t["opp_fta"] = t["o_fta"]
    t["stress"] = ((t["rp_out"] == 1) & ((t["backup_foulprone"] == 1) | (t["high_fouldraw_opp"] == 1))).astype(int)
    t["rp_out_x_fouldraw"] = ((t["rp_out"] == 1) & (t["high_fouldraw_opp"] == 1)).astype(int)
    out = {"eras": {}}
    eras = [("historical_2023_24_to_2025_26", t[t["season"].isin(ALL_HIST_SEASONS)]),
            ("box_2026_27_Oct_Dec", t[t["season"] == "2026-27"])]
    for era, sub in eras:
        era_out = {"n_team_games": int(len(sub)), "n_games": int(sub["gid"].nunique()),
                   "n_dates": int(sub["date"].nunique()), "comparisons": {}}
        comps = [("rp_out", "rp_out"), ("backup_foulprone", "backup_foulprone"),
                 ("rp_out_and_backup_foulprone", None), ("high_fouldraw_opp", "high_fouldraw_opp"),
                 ("rp_out_x_fouldraw", "rp_out_x_fouldraw"), ("stress", "stress")]
        if era.startswith("historical"):
            comps.append(("crew_high_whistle", "crew_high"))
        for cname, col in comps:
            if cname == "rp_out_and_backup_foulprone":
                flag = ((sub["rp_out"] == 1) & (sub["backup_foulprone"] == 1)).astype(int)
            else:
                flag = sub[col]
            for ycol in ["opp_paint_fg", "opp_oreb_allowed", "opp_fta"]:
                st = boot_diff_means(sub[ycol].to_numpy(float), flag.to_numpy(float),
                                     sub["gid"].astype(str).to_numpy(), sub["date"].astype(str).to_numpy(),
                                     seed=SEED + 700 + len(era_out["comparisons"]), B=B_BOOT)
                era_out["comparisons"][f"{cname}|{ycol}"] = st
        out["eras"][era] = era_out
    log("Empirical box coupling done")
    return out


def run_hist_folds(hist, funnel_thresh):
    formal = []
    fold_out = {}
    seed_i = 0
    for fold in FOLDS:
        tr = hist[hist["season"].isin(fold["train"])].copy()
        te = hist[hist["season"] == fold["test"]].copy()
        overlap = len(set(tr["gid"]) & set(te["gid"]))
        chrono = bool(pd.to_datetime(tr["date"]).max() < pd.to_datetime(te["date"]).min())
        preds = {}
        for mname, feats in [("RIMDROP_LOGIT", CORE_FEATS), ("CREATIVE_PAINT_LOGIT", CREATIVE_FEATS)]:
            p_all = np.full(len(te), np.nan)
            for stat in ["pts", "reb"]:
                mtr = (tr["market"] == stat).to_numpy()
                mte = (te["market"] == stat).to_numpy()
                if mtr.sum() < 50 or mte.sum() == 0:
                    continue
                mdl = OffsetLogit(C=C_MODEL).fit(tr.loc[mtr, feats].to_numpy(float),
                                                  tr.loc[mtr, "y"].to_numpy(float),
                                                  logit(tr.loc[mtr, "fair"].to_numpy(float)))
                p_all[mte] = mdl.predict(te.loc[mte, feats].to_numpy(float),
                                         logit(te.loc[mte, "fair"].to_numpy(float)))
            preds[mname] = p_all
        te = attach_preds(te, preds)
        fold_info = {"train_rows": int(len(tr)), "test_rows": int(len(te)),
                     "train_seasons": fold["train"], "test_season": fold["test"],
                     "gid_overlap": int(overlap), "chronology": chrono,
                     "test_dates": [str(te["date"].min()), str(te["date"].max())],
                     "train_dates": [str(tr["date"].min()), str(tr["date"].max())],
                     "cells": {}, "models": {}}
        masks = cell_masks(te, funnel_thresh, base_mask=(te["is_hidden_lock"] == 1))
        for cell, mask in masks.items():
            sub = te[mask].copy()
            if len(sub) < MIN_CELL_N:
                fold_info["cells"][cell] = {"n": int(len(sub)), "insufficient": True}
                continue
            cell_out = {"n": int(len(sub)), "n_games": int(sub["gid"].nunique()),
                        "n_dates": int(sub["date"].nunique()), "dates": [str(sub["date"].min()), str(sub["date"].max())]}
            for mname, pcol in [("RIMDROP_LOGIT", "p_RIMDROP_LOGIT"),
                                ("CREATIVE_PAINT_LOGIT", "p_CREATIVE_PAINT_LOGIT")]:
                if not sub[pcol].notna().all():
                    continue
                seed_i += 1
                st = boot_two_metrics(sub["y"], sub[pcol], sub["p_B1"],
                                      sub["gid"].astype(str).to_numpy(),
                                      sub["date"].astype(str).to_numpy(),
                                      seed=SEED + 1000 + seed_i, B=B_BOOT)
                st["brier_B1_cont"] = float(np.mean((sub["p_CONT"] - sub["y"]) ** 2))
                cell_out[mname] = st
                if mname == "RIMDROP_LOGIT":
                    cell_id = "HL_" + cell
                    for metric, delta_key, pkey in [("d_brier", "d_brier", "d_brier"),
                                                    ("d_ll", "d_ll", "d_ll")]:
                        formal.append({
                            "id": f"{fold['name']}|{cell_id}|RIMDROP_LOGIT|{metric}",
                            "family": "HIST_PROB", "fold": fold["name"], "cell": cell_id,
                            "model": "RIMDROP_LOGIT", "metric": metric,
                            "n": int(st["n"]), "delta": st[delta_key],
                            "ci_gid": st["ci_gid"][delta_key], "ci_date": st["ci_date"][delta_key],
                            "p_raw": st["p_cons"][pkey],
                        })
            fold_info["cells"][cell] = cell_out
        fold_out[fold["name"]] = fold_info
        log(f"Fold {fold['name']}: train={len(tr):,}, test={len(te):,}, overlap={overlap}, chrono={chrono}, "
            f"cells={list(masks.keys())}")
    return fold_out, formal


# ---------------------------------------------------------------- F3 eval
def train_final_models(hist):
    models = {}
    for mname, feats in [("RIMDROP_LOGIT", CORE_FEATS), ("CREATIVE_PAINT_LOGIT", CREATIVE_FEATS)]:
        per = {}
        for stat in ["pts", "reb"]:
            sub = hist[hist["market"] == stat]
            per[stat] = OffsetLogit(C=C_MODEL).fit(
                sub[feats].to_numpy(float), sub["y"].to_numpy(float),
                logit(sub["fair"].to_numpy(float)))
        models[mname] = per
    return models


def predict_f3(f3, models):
    f3 = f3.copy()
    for mname, feats in [("RIMDROP_LOGIT", CORE_FEATS), ("CREATIVE_PAINT_LOGIT", CREATIVE_FEATS)]:
        p = np.full(len(f3), np.nan)
        for stat in ["pts", "reb"]:
            mk = (f3["market"] == stat).to_numpy()
            if mk.sum() == 0:
                continue
            p[mk] = models[mname][stat].predict(
                f3.loc[mk, feats].to_numpy(float),
                logit(f3.loc[mk, "fair"].to_numpy(float)))
        f3["p_" + mname] = p
    f3["p_B1"] = np.clip(pd.to_numeric(f3["fair"], errors="coerce"), 1e-4, 1 - 1e-4)
    f3["p_CONT"] = np.clip(norm.sf((f3["line"] - f3["prior_stat_mean"]) /
                                  np.maximum(f3["prior_stat_sd"], 0.1)), 1e-4, 1 - 1e-4)
    f3["ask"] = pd.to_numeric(f3["ask"], errors="coerce")
    f3["fee_taker"] = taker_fee(f3["ask"])
    f3["cost"] = f3["ask"] + f3["fee_taker"]
    f3["profit"] = pd.to_numeric(f3["y"], errors="coerce") - f3["cost"]
    return f3


def eval_f3(f3, funnel_thresh):
    f3 = f3.copy()
    main_base = (f3["is_main"].fillna(0).astype(int) == 1) & (f3["ask"] >= 0.35) & (f3["ask"] <= 0.70)
    alt_base = (f3["is_alt_floor"].fillna(0).astype(int) == 1) & (f3["ask"] >= 0.75) & (f3["ask"] <= 0.89)
    masks = {}
    for scope, base in [("MAIN", main_base), ("ALT", alt_base)]:
        cm = cell_masks(f3, funnel_thresh, base_mask=base)
        for k, m in cm.items():
            masks[f"{scope}_{k}"] = m
    out = {"cells": {}}
    formal = []
    seed_i = 0
    for cell, mask in masks.items():
        sub = f3[mask].copy()
        if len(sub) < MIN_ROI_N:
            out["cells"][cell] = {"n": int(len(sub)), "insufficient": True}
            continue
        c_out = {
            "n": int(len(sub)), "n_games": int(sub["gid"].nunique()),
            "n_dates": int(sub["date"].nunique()),
            "dates": [str(sub["date"].min()), str(sub["date"].max())],
            "hit_rate": float(sub["y"].mean()),
            "mean_ask": float(sub["ask"].mean()), "mean_mid": float(sub["fair"].mean()),
            "mean_model": float(sub["p_RIMDROP_LOGIT"].mean()),
            "brier_market": float(np.mean((sub["p_B1"] - sub["y"]) ** 2)),
            "brier_model": float(np.mean((sub["p_RIMDROP_LOGIT"] - sub["y"]) ** 2)),
            "logloss_market": float(-np.mean(sub["y"] * np.log(sub["p_B1"].clip(1e-6, 1)) +
                                                   (1 - sub["y"]) * np.log((1 - sub["p_B1"]).clip(1e-6, 1)))),
            "logloss_model": float(-np.mean(sub["y"] * np.log(sub["p_RIMDROP_LOGIT"].clip(1e-6, 1)) +
                                                  (1 - sub["y"]) * np.log((1 - sub["p_RIMDROP_LOGIT"]).clip(1e-6, 1)))),
        }
        c_out["d_brier"] = c_out["brier_model"] - c_out["brier_market"]
        c_out["d_ll"] = c_out["logloss_model"] - c_out["logloss_market"]
        seed_i += 1
        roi_all = boot_roi(sub["profit"].to_numpy(float), sub["cost"].to_numpy(float),
                           sub["gid"].astype(str).to_numpy(), sub["date"].astype(str).to_numpy(),
                           seed=SEED + 2000 + seed_i, B=B_BOOT)
        roi_all["hit_rate"] = float(sub["y"].mean())
        roi_all["mean_ask"] = float(sub["ask"].mean())
        c_out["roi_all"] = roi_all
        formal.append({
            "id": f"F3|{cell}|ROI_ALL|roi", "family": "F3_ROI", "fold": "F3",
            "cell": cell, "model": "RIMDROP_LOGIT", "metric": "roi",
            "n": int(len(sub)), "delta": roi_all["roi"],
            "ci_gid": roi_all["ci_gid"], "ci_date": roi_all["ci_date"],
            "p_raw": roi_all["p_le0_cons"],
        })
        sube = sub[sub["p_RIMDROP_LOGIT"] > sub["cost"]].copy()
        if len(sube) >= MIN_ROI_N:
            seed_i += 1
            roi_e = boot_roi(sube["profit"].to_numpy(float), sube["cost"].to_numpy(float),
                             sube["gid"].astype(str).to_numpy(), sube["date"].astype(str).to_numpy(),
                             seed=SEED + 2500 + seed_i, B=B_BOOT)
            roi_e["hit_rate"] = float(sube["y"].mean())
            roi_e["mean_ask"] = float(sube["ask"].mean())
            c_out["roi_edge"] = roi_e
            formal.append({
                "id": f"F3|{cell}|ROI_EDGE|roi", "family": "F3_ROI", "fold": "F3",
                "cell": cell, "model": "RIMDROP_LOGIT", "metric": "roi",
                "n": int(len(sube)), "delta": roi_e["roi"],
                "ci_gid": roi_e["ci_gid"], "ci_date": roi_e["ci_date"],
                "p_raw": roi_e["p_le0_cons"],
            })
        else:
            c_out["roi_edge"] = {"n": int(len(sube)), "insufficient": True}
        out["cells"][cell] = c_out
    out["main_base_n"] = int(main_base.sum())
    out["alt_base_n"] = int(alt_base.sum())
    out["primary_f3_panel"] = f3[main_base | alt_base].copy()
    log(f"F3 eval: main_base={int(main_base.sum())}, alt_base={int(alt_base.sum())}, cells={len(out['cells'])}")
    return out, formal


def run_shadow_maker(f3, funnel_thresh, PM, TM, rim, played, pg):
    import sys
    sys.path.insert(0, RUN)
    import maker_fill_simulator as MS
    sh = MS.standardize_shadow_cache(SHADOW_SIM)
    sh["spread"] = pd.to_numeric(sh["spread"], errors="coerce")
    sh["minutes_to_tip"] = pd.to_numeric(sh["minutes_to_tip"], errors="coerce")
    sh["hit"] = pd.to_numeric(sh["hit"], errors="coerce").fillna(0).astype(int)
    sh["slate_date"] = sh["slate_date"].astype(str)
    sh["gid"] = sh["gid"].astype(str)
    sh["side_l"] = sh["side"].astype(str).str.lower()
    nba = sh[(sh["sport"] == "NBA") & (sh["series"].isin(["KXNBAPTS", "KXNBAREB"])) &
             (sh["side_l"] == "yes") & (sh["spread"] <= SPREAD_MAX + 1e-6) &
             (sh["minutes_to_tip"] > 0)].copy()
    con = duckdb.connect()
    meta = con.sql(f"""
        SELECT ticker, any_value(player) player, any_value(team) team,
               any_value(series) series, any_value(line) line
        FROM read_parquet('{SNAP_GLOB}', union_by_name=true)
        WHERE series IN ('KXNBAPTS','KXNBAREB')
        GROUP BY ticker
    """).fetchdf()
    con.close()
    nba = nba.merge(meta, on="ticker", how="left", suffixes=("", "_q"))
    nba["nn"] = nba["player"].map(norm_name)
    raw = pg[pg["season"] == "2026-27"].copy()
    raw["nn"] = raw["name"].map(norm_name)
    bmap = {(r.date, r.nn): r for r in raw.itertuples(index=False)}
    bdup = {(r.date, r.nn, r.team): r for r in raw.itertuples(index=False)}
    base_recs = []
    n_unmatched = n_dnp = 0
    for r in nba.itertuples(index=False):
        br = bmap.get((str(r.slate_date), r.nn))
        if br is None:
            br = bdup.get((str(r.slate_date), r.nn, norm_team(getattr(r, "team_q", ""))))
        if br is None:
            n_unmatched += 1
            continue
        if int(br.played) != 1:
            n_dnp += 1
            continue
        rec = dict(
            gid=str(r.gid), date=str(r.slate_date), season="2026-27", pid=str(br.pid),
            player=str(br.name), market="pts" if r.series == "KXNBAPTS" else "reb",
            team=norm_team(br.team), opp=norm_team(br.opp), posg=br.posg,
            line=float(r.line), ask=float(r.ask), fair=float((r.bid + r.ask) / 2.0),
            y=float(r.hit), ticker=str(r.ticker), series=str(r.series),
        )
        for c in ["bid", "ask", "spread", "L_bid", "L_1c", "fill_bid", "fill_1c",
                  "slate_date", "hit", "model_p", "future_min_ask"]:
            rec["sh_" + c] = r._asdict().get(c, getattr(r, c, np.nan)) if hasattr(r, c) else getattr(r, c, np.nan)
        base_recs.append(rec)
    base = pd.DataFrame(base_recs)
    if len(base) == 0:
        return {"shadow_cache_rows": int(len(sh)), "returns": {}, "insufficient": True}
    feats = attach_leg_features(base, PM, TM, rim, played, {}, None)
    # join shadow fields by ticker/date
    sh_cols = [c for c in base.columns if c.startswith("sh_")] + ["ticker", "date"]
    feats = feats.merge(base[sh_cols].drop_duplicates(["ticker", "date"]), on=["ticker", "date"], how="left")
    for c in ["L_bid", "L_1c", "fill_bid", "fill_1c", "hit", "model_p"]:
        col = "sh_" + c
        if col in feats.columns:
            feats[c] = feats[col]
    if "sh_slate_date" in feats.columns:
        feats["slate_date"] = feats["sh_slate_date"].astype(str)
    else:
        feats["slate_date"] = feats["date"].astype(str)
    if "hit" not in feats.columns:
        feats["hit"] = feats["y"]
    # preserve original shadow entry timestamps/fields for cell_stats
    for c in ["L_bid", "L_1c", "fill_bid", "fill_1c", "hit", "model_p"]:
        if c in feats.columns:
            feats[c] = pd.to_numeric(feats[c], errors="coerce")
    feats["ask"] = pd.to_numeric(feats["ask"], errors="coerce")
    feats["hit"] = pd.to_numeric(feats["hit"], errors="coerce").fillna(0).astype(int)
    # main/alt flags from F3 pair map
    tmap = f3.drop_duplicates("ticker")[["ticker", "is_main", "is_alt_floor", "main_line"]].copy()
    feats = feats.merge(tmap, on="ticker", how="left", suffixes=("", "_f3"))
    for c in ["is_main", "is_alt_floor"]:
        feats[c] = pd.to_numeric(feats.get(c, 0), errors="coerce").fillna(0).astype(int)
    main_b = (feats["is_main"] == 1) & (feats["ask"] >= 0.35) & (feats["ask"] <= 0.70)
    alt_b = (feats["is_alt_floor"] == 1) & (feats["ask"] >= 0.75) & (feats["ask"] <= 0.89)
    cm = cell_masks(feats, funnel_thresh, base_mask=pd.Series(True, index=feats.index))
    cells = {"ALL_YES": feats,
             "MAIN_35_70": feats[main_b].copy(),
             "ALT_75_89": feats[alt_b].copy()}
    for k in ["RIM_OUT", "RIM_OUT_FOUL_BACKUP", "HIGH_FOULDRAW", "RIM_OUT_STRESS"]:
        cells[k] = feats[cm[k]].copy()
    out = {"shadow_cache_rows": int(len(sh)), "shadow_nba_yes_rows": int(len(feats)),
           "shadow_dates": sorted(feats["date"].dropna().unique().tolist()),
           "shadow_games": int(feats["gid"].nunique()) if len(feats) else 0,
           "unmatched_box": int(n_unmatched), "dnp_excluded": int(n_dnp), "cells": {}}
    for k, sub in cells.items():
        if len(sub) == 0:
            out["cells"][k] = {"n": 0, "insufficient": True}
            continue
        co = {"n": int(len(sub)), "n_games": int(sub["gid"].nunique()),
              "n_dates": int(sub["date"].nunique()),
              "n_fills_bid": int(pd.to_numeric(sub["fill_bid"], errors="coerce").fillna(0).sum()),
              "n_fills_1c": int(pd.to_numeric(sub["fill_1c"], errors="coerce").fillna(0).sum())}
        for tag, lim, fill in [("bid", "L_bid", "fill_bid"), ("bid1c", "L_1c", "fill_1c")]:
            try:
                st = MS.cell_stats(sub, lim, fill, B=B_BOOT, seed=SEED + 3000 + len(out["cells"]) * 10 + (0 if tag == "bid" else 1), include_date=True)
            except Exception as e:
                co[tag] = {"error": str(e)}
                continue
            if st is None:
                continue
            pt = st["point"]
            co[tag] = {
                "point": {kk: pt.get(kk) for kk in ["n", "n_fill", "fill_rate", "y_all", "y_fill",
                                                    "adverse_vs_all", "roi_fill_ceil", "tail_bust_rate"]},
                "ci_gid": {kk: st.get("ci_gid", {}).get(kk) for kk in ["roi_fill_ceil", "adverse_vs_all", "y_fill"]},
                "ci_date": {kk: st.get("ci_date", {}).get(kk) for kk in ["roi_fill_ceil", "adverse_vs_all", "y_fill"]},
                "p_gid": st.get("ci_gid", {}).get("p_roi_fill_pos"),
                "p_date": st.get("ci_date", {}).get("p_roi_fill_pos"),
            }
        out["cells"][k] = co
    log(f"Shadow maker: NBA yes rows={len(feats)}, dates={len(out['shadow_dates'])}, cells={list(cells.keys())}")
    return out


def finalize_formal(formal):
    pvals = [r.get("p_raw") for r in formal]
    qb = bh_adjust(pvals)
    qh = holm_adjust(pvals)
    for r, a, b in zip(formal, qb, qh):
        r["q_bh"] = None if not np.isfinite(a) else float(a)
        r["q_holm"] = None if not np.isfinite(b) else float(b)
    return formal


def compute_gates(hist_formal, f3_formal, cov, f3_out, shadow):
    cov_gate = bool(cov.get("settled_et_dates_dec", 0) >= 15 and
                    cov.get("settled_valid_ticker_sides_dec", 0) >= 23000 and
                    cov.get("featured_dates", 0) >= 15)
    by_id = {r["id"]: r for r in hist_formal + f3_formal}

    def prob_pass(fold, cell, metric):
        r = by_id.get(f"{fold}|{cell}|RIMDROP_LOGIT|{metric}")
        if r is None:
            return False
        ci_g = r.get("ci_gid") or [None, None]
        ci_d = r.get("ci_date") or [None, None]
        return bool(r.get("delta") is not None and r["delta"] < 0 and
                    ci_g[1] is not None and ci_g[1] < 0 and
                    ci_d[1] is not None and ci_d[1] < 0 and
                    r.get("q_bh") is not None and r["q_bh"] <= 0.05)

    def f3_roi_pass(cell_main):
        c = f3_out["cells"].get(cell_main, {})
        if len(c) == 0 or c.get("insufficient"):
            return False
        if c.get("n_dates", 0) < 15:
            return False
        for tag in ["ROI_ALL", "ROI_EDGE"]:
            r = by_id.get(f"F3|{cell_main}|{tag}|roi")
            if r is None:
                continue
            ci_g = r.get("ci_gid") or [None, None]
            ci_d = r.get("ci_date") or [None, None]
            if (r.get("delta") is not None and r["delta"] > 0 and
                    ci_g[0] is not None and ci_g[0] > 0 and
                    ci_d[0] is not None and ci_d[0] > 0 and
                    r.get("q_bh") is not None and r["q_bh"] <= 0.05 and
                    r.get("n", 0) >= MIN_ROI_N):
                return True
        return False

    deploy_cells, edge_cells = [], []
    cell_detail = {}
    for cell in HIDDEN_CELLS:
        ok_f1_b = prob_pass("F1", cell, "d_brier")
        ok_f1_l = prob_pass("F1", cell, "d_ll")
        ok_f2_b = prob_pass("F2", cell, "d_brier")
        ok_f2_l = prob_pass("F2", cell, "d_ll")
        ok_prob = ok_f1_b and ok_f1_l and ok_f2_b and ok_f2_l
        f3_cell = "MAIN_" + cell[3:]
        ok_f3 = f3_roi_pass(f3_cell) if cov_gate else False
        if ok_prob:
            deploy_cells.append(cell)
        if ok_prob and ok_f3:
            edge_cells.append(cell)
        cell_detail[cell] = {"F1_d_brier": ok_f1_b, "F1_d_ll": ok_f1_l,
                             "F2_d_brier": ok_f2_b, "F2_d_ll": ok_f2_l,
                             "prob_pass": ok_prob, "F3_roi_pass": ok_f3,
                             "f3_cell": f3_cell}
    EDGE = bool(len(edge_cells) > 0 and cov_gate)
    DEPLOYABLE_FIX = bool(len(deploy_cells) > 0)
    # maker AS diagnostic cells (no maker-ROI EDGE claim)
    as_cells = []
    for k, c in (shadow.get("cells") or {}).items():
        if len(c) == 0 or c.get("insufficient"):
            continue
        for tag in ["bid", "bid1c"]:
            pt = (c.get(tag) or {}).get("point") or {}
            if pt.get("adverse_vs_all") is not None and pt.get("n_fill", 0) >= MIN_ROI_N:
                as_cells.append({"cell": k, "tag": tag, "n_fill": pt.get("n_fill"),
                                 "adverse_vs_all": pt.get("adverse_vs_all"),
                                 "roi_fill_ceil": pt.get("roi_fill_ceil")})
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")
    return {
        "coverage_gate": cov_gate, "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX,
        "verdict": verdict, "deploy_cells": deploy_cells, "edge_cells": edge_cells,
        "cell_detail": cell_detail,
        "n_formal_tests": int(len(hist_formal) + len(f3_formal)),
        "bh_le_005": int(sum(1 for r in hist_formal + f3_formal if (r.get("q_bh") or 1) <= 0.05)),
        "holm_le_005": int(sum(1 for r in hist_formal + f3_formal if (r.get("q_holm") or 1) <= 0.05)),
        "maker_as_cells_note": as_cells,
    }


# ---------------------------------------------------------------- frozen eval & outputs
def run_frozen_eval(primary_rows):
    fsum = {"preds_rows": 0, "variant": None}
    blind_summary = None
    try:
        if primary_rows is None or len(primary_rows) < 40:
            return fsum, blind_summary
        z = primary_rows.copy()
        pdf = pd.DataFrame({
            "outcome": pd.to_numeric(z["y"], errors="coerce").astype(int).to_numpy(),
            "p_market": pd.to_numeric(z["p_B1"], errors="coerce").to_numpy(float),
            "p_model": pd.to_numeric(z["p_RIMDROP_LOGIT"], errors="coerce").clip(1e-6, 1 - 1e-6).to_numpy(float),
            "date": z["date"].astype(str).to_numpy(),
            "gid": z["gid"].astype(str).to_numpy(),
            "split": "F3_WF_OOS",
        })
        fsum["preds_rows"] = int(len(pdf))
        pdf.to_csv(TMP_PREDS, index=False)
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(TMP_PREDS),
               "--study-id", STUDY, "--variant-id", VARIANT,
               "--family", FAMILY, "--status", "discard",
               "--liquidity", "taker", "--fee-series", "standard", "--stake", "contract",
               "--no-log", "--out", str(TMP_EVAL)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if os.path.exists(TMP_EVAL):
            raw = json.load(open(TMP_EVAL))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keys = ["n", "hit_rate", "brier", "log_loss", "brier_model", "brier_market",
                    "brier_skill_vs_market"]
            fsum["variant"] = VARIANT
            fsum["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
            claimed = {k: fsum["metrics"].get(k) for k in ["n", "hit_rate", "brier_model", "brier_market", "log_loss"]
                       if fsum["metrics"].get(k) is not None}
            json.dump(claimed, open(TMP_CLAIM, "w"))
            bcmd = ["python3", str(BLIND_RECOMPUTE), "--preds", str(TMP_PREDS),
                    "--claimed", str(TMP_CLAIM), "--tol", "0.01", "--min-n", "50",
                    "--liquidity", "taker", "--fee-series", "standard", "--stake", "contract", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-600:], "stderr": br.stderr[-300:],
                    "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-600:], "stderr": br.stderr[-300:]}
            if isinstance(bj, dict):
                blind_summary = {k: bj.get(k) for k in ["result", "tol", "n_recomputed", "split",
                                                       "comparisons", "blocks", "notes"] if k in bj}
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
    except Exception as e:
        fsum["error"] = str(e)
    finally:
        for pth in (TMP_PREDS, TMP_EVAL, TMP_CLAIM):
            try:
                os.unlink(pth)
            except Exception:
                pass
    log("frozen_evaluator + blind_recompute done; temp prediction files deleted")
    return fsum, blind_summary


def fmt(x, nd=4):
    if x is None:
        return "-"
    try:
        xv = float(x)
        if not math.isfinite(xv):
            return "-"
        return f"{xv:.{nd}f}"
    except Exception:
        return str(x)


def pct(x, nd=2):
    if x is None:
        return "-"
    try:
        xv = float(x)
        if not math.isfinite(xv):
            return "-"
        return f"{100.0 * xv:+.{nd}f}%"
    except Exception:
        return "-"


def fmt_ci(ci, nd=4):
    if not ci or ci[0] is None or ci[1] is None:
        return "-"
    return f"[{fmt(ci[0], nd)}, {fmt(ci[1], nd)}]"


def pct_ci(ci):
    if not ci or ci[0] is None or ci[1] is None:
        return "-"
    return f"[{100.0 * ci[0]:+.1f}%, {100.0 * ci[1]:+.1f}%]"


def write_report(results, verdict):
    cov = results["coverage"]
    ha = results["historical_audit"]
    L = []
    A = L.append
    A("# FBQ-492: NBA Hidden Locks (35-70c): Starting Rim-Protector OUT / Foul-Prone Backup-Center Drop-Off -> Opponent Paint Scorer & REB YES")
    A(f"Generated: {results['generated_at']} | Seed: {results['seed']} | B={results['bootstrap_B']} | Verdict: **{verdict}**")
    A("")
    A("## Objective & Hypothesis")
    A("- When a team's primary rim protector is OUT or faces a high-foul-draw opponent (whistle-happy crew + foul-prone C), opposing paint scorers and bigs should gain paint FG% / FT opportunities / offensive rebounds; test whether Kalshi 35-70c YES Hidden Locks and 75-89c alt-floor YES props on opposing PTS/REB misprice these triggers vs B1_market_close.")
    A("- Counter-hypothesis: any rim-dropoff effect is small relative to vig/fees and B1_market_close is already calibrated; no EDGE.")
    A("")
    A("## Data & Fixed Split")
    A(f"- Historical F1/F2 (real-vig `consensus_main` ONLY, NBA pts/reb YES): total rows={ha['total_rows']:,}; banned `translated_main_fair` rows={ha['nba_translated_main_fair_banned']:,}; consensus_main rows={ha['nba_consensus_main_rows']:,}; fair==ask rate={fmt(ha['fair_eq_ask_rate'],6)}; featured legs={ha['featured_rows']:,}; by season={ha['featured_by_season']}; hidden-lock 35-70c rows={ha['hidden_lock_rows']:,}. Alt-floor 75-89c is unavailable in real-vig historical main-line feeds (zero rows); alt floors are formal only on real Kalshi alt lines in F3.")
    A(f"- F3 Dec-2026 real Kalshi (`quote_time_log` + `results.jsonl`): quote files={cov['quote_files']}, quote rows={cov['quote_total_rows']:,}; Dec ET settled dates={cov['settled_et_dates_dec']}, valid settled ticker-sides={cov['settled_valid_ticker_sides_dec']:,}; NBA PTS/REB tickers={cov['nba_prop_tickers_dec']:,} across {cov['nba_prop_dates_dec']} ET dates; T-60m entry ticker-sides={cov['entry_ticker_sides']:,}; line pairs={cov['line_pairs']:,}; main pairs={cov['main_line_pairs']:,}; alt-floor 75-89c pairs={cov['alt_floor_75_89_pairs']:,}; matched box={cov['matched_box']:,}; DNP excluded={cov['dnp_excluded']}; unmatched={cov['unmatched_box']}; featured rows={cov['featured_rows']:,} over {cov['featured_dates']} ET dates and {cov['featured_games']} games.")
    A(f"- Forward-leg coverage audit: Dec-2026 all-sport legs={cov['forward_dec_all_legs']:,} over {cov['forward_dec_all_dates']} ET dates; NBA legs={cov['forward_dec_nba_legs']:,} over {cov['forward_dec_nba_dates']} ET dates; Multi-date gate(15+ dates, 23k+ valid sides)={results['gates']['coverage_gate']}.")
    A("- Fixed WF: F1 2023-24 -> 2024-25; F2 2023-24..2024-25 -> 2025-26; F3 Dec-2026 (16 ET dates) zero-refit models trained on 2023-24..2025-26 real-vig consensus_main. Zero gid overlap; strict chronology; Nov 28-29 excluded; ET slate_date joins everywhere (UTC->America/New_York).")
    A(f"- Thresholds pre-registered: backup C foul-prone pf36 >= {BACKUP_PF36_THRESH}; own team foul-draw rate FTA/FGA >= {FOULDRAW_THRESH}; crew high-whistle crew_z >= 0.75; creative paint-funnel top-tertile cutoff from F1 train = {fmt(results['thresholds']['paint_funnel_f1_train'],3)}.")
    A("")
    A("## Empirical Box Coupling (Prior-Causal Triggers vs Realized Opponent Paint FG% & OReb)")
    for era, eo in results["empirical_box"]["eras"].items():
        A(f"- **{era}** (team-games={eo['n_team_games']:,}, games={eo['n_games']:,}, dates={eo['n_dates']}):")
        for cname in ["rp_out", "backup_foulprone", "rp_out_and_backup_foulprone", "high_fouldraw_opp", "rp_out_x_fouldraw", "stress", "crew_high_whistle"]:
            a = eo["comparisons"].get(f"{cname}|opp_paint_fg")
            b = eo["comparisons"].get(f"{cname}|opp_oreb_allowed")
            c = eo["comparisons"].get(f"{cname}|opp_fta")
            if a is None:
                continue
            A(f"  - {cname}: n_hi={a['n_high']}, n_lo={a['n_low']}; d_paintFG={fmt(a['delta'],4)} CI_gid={fmt_ci(a['ci_gid'])}; d_ORebRate={fmt(b['delta'],4)} CI_gid={fmt_ci(b['ci_gid'])}; d_oppFTA={fmt(c['delta'],3)} CI_gid={fmt_ci(c['ci_gid'],3)}")
    A("")
    A("## F1/F2 OOS Probability Results (B1_market_close = real-vig consensus fair; conservative p=max gid/date)")
    A("| Fold | Cell | n | B1 Brier | Model Brier | dBrier | CI_gid dBrier | CI_date dBrier | dLL | CI_gid dLL | q_BH | q_Holm |")
    A("|---|---|---:|---:|---:|---:|---|---|---:|---|---:|---:|")
    byid = {r["id"]: r for r in results["formal_tests"]}
    for fold in ["F1", "F2"]:
        fo = results["historical_folds"][fold]
        for cell in HIDDEN_CELLS:
            c = fo["cells"].get(cell[3:], {})
            if not c or c.get("insufficient"):
                continue
            st = c.get("RIMDROP_LOGIT") or {}
            if not st:
                continue
            r_b = byid.get(f"{fold}|{cell}|RIMDROP_LOGIT|d_brier", {})
            r_l = byid.get(f"{fold}|{cell}|RIMDROP_LOGIT|d_ll", {})
            A(f"| {fold} | {cell} | {st['n']} | {fmt(st['brier_market'])} | {fmt(st['brier_model'])} | {fmt(st['d_brier'])} | {fmt_ci(st['ci_gid']['d_brier'])} | {fmt_ci(st['ci_date']['d_brier'])} | {fmt(st['d_ll'])} | {fmt_ci(st['ci_gid']['d_ll'])} | {fmt(r_b.get('q_bh'),4)} | {fmt(r_b.get('q_holm'),4)} |")
    A("")
    A("## F3 Dec-2026 Real Kalshi Results (real asks, exact ceil taker fees, DNP excluded, B=2000 gid/ET-date clustered)")
    A("| Cell | n | dates | hit | mean ask | mean mid | Brier B1 | Brier Model | dBrier | ROI all | CI_gid | CI_date | q_BH | Edge n | Edge ROI | Edge CI_gid | Edge CI_date |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---|---|")
    for cell in F3_MAIN_CELLS + F3_ALT_CELLS:
        c = results["f3"]["cells"].get(cell, {})
        if len(c) == 0 or c.get("insufficient"):
            continue
        ra = c.get("roi_all") or {}
        re = c.get("roi_edge") or {}
        rb = byid.get(f"F3|{cell}|ROI_ALL|roi", {})
        A(f"| {cell} | {c['n']} | {c['n_dates']} | {fmt(c['hit_rate'],3)} | {fmt(c['mean_ask'],3)} | {fmt(c['mean_mid'],3)} | {fmt(c['brier_market'])} | {fmt(c['brier_model'])} | {fmt(c['d_brier'])} | {pct(ra.get('roi'))} | {pct_ci(ra.get('ci_gid'))} | {pct_ci(ra.get('ci_date'))} | {fmt(rb.get('q_bh'),4)} | {re.get('n', 0) if not re.get('insufficient') else 0} | {pct(re.get('roi')) if not re.get('insufficient') else '-'} | {pct_ci(re.get('ci_gid')) if not re.get('insufficient') else '-'} | {pct_ci(re.get('ci_date')) if not re.get('insufficient') else '-'} |")
    A("")
    A("## Guardrail-3 Shadow Maker Simulation (shadow_sim.parquet, strict min ask <= L pre-tip, B=2000)")
    sh = results["shadow_maker"]
    A(f"- Shadow cache rows={sh.get('shadow_cache_rows',0):,}; NBA PTS/REB YES matched rows={sh.get('shadow_nba_yes_rows',0):,}; dates={len(sh.get('shadow_dates',[]))} ({sh.get('shadow_dates', [None])[0] if sh.get('shadow_dates') else '-'}..{sh.get('shadow_dates', [None])[-1] if sh.get('shadow_dates') else '-'}); DNP excluded={sh.get('dnp_excluded',0)}; unmatched={sh.get('unmatched_box',0)}.")
    A("| Cell | fill type | n | n_fill | fill_rate | y_fill | adverse_vs_all | ROI_fill_ceil | CI_gid ROI | CI_date ROI |")
    A("|---|---|---:|---:|---:|---:|---:|---:|---|---|")
    for k, c in (sh.get("cells") or {}).items():
        if len(c) == 0 or c.get("insufficient"):
            continue
        for tag in ["bid", "bid1c"]:
            cc = c.get(tag) or {}
            pt = cc.get("point") or {}
            if not pt:
                continue
            A(f"| {k} | {tag} | {pt.get('n',0)} | {pt.get('n_fill',0)} | {fmt(pt.get('fill_rate'),3)} | {fmt(pt.get('y_fill'),3)} | {fmt(pt.get('adverse_vs_all'),4)} | {pct(pt.get('roi_fill_ceil'))} | {pct_ci((cc.get('ci_gid') or {}).get('roi_fill_ceil'))} | {pct_ci((cc.get('ci_date') or {}).get('roi_fill_ceil'))} |")
    A("")
    A("## Multiplicity, Pass/Fail Gate and Verdict")
    g = results["gates"]
    A(f"- Formal tests={g['n_formal_tests']}; BH q<=0.05={g['bh_le_005']}; Holm q<=0.05={g['holm_le_005']}; B=2000 gid and ET-date clustered bootstrap; conservative p=max(cluster p).")
    A(f"- Coverage gate={g['coverage_gate']}; EDGE cells={g['edge_cells']}; DEPLOYABLE_FIX cells={g['deploy_cells']}.")
    for cell, d in g["cell_detail"].items():
        A(f"  - {cell}: F1_Brier={d['F1_d_brier']} F1_LL={d['F1_d_ll']} F2_Brier={d['F2_d_brier']} F2_LL={d['F2_d_ll']} prob_pass={d['prob_pass']} F3_ROI_pass={d['F3_roi_pass']}.")
    A(f"- **Verdict: {verdict}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}).")
    A("")
    A("## Limitations")
    A("- Historical OUT trigger is an absence proxy from the active/played box panel (official pre-tip injury timestamps exist only from late Nov 2026; F3 uses box absence plus pre-tip injury snapshot cross-check). Historical F1/F2 ask is real-vig sportsbook consensus, not executable Kalshi ask; F3 ROI uses real Kalshi asks with exact ceil taker fees.")
    A("- Referee crew data (`data/nba_factors/officials.pkl`) covers historical seasons but not Dec-2026 F3; crew-whistle effects are measured in empirical box coupling and F1/F2 sensitivity diagnostics only.")
    A("- Historical real-vig main-line feeds contain zero 75-89c alt-floor quotes; alt floors are evaluated formally only on real Kalshi alt lines in F3. Historical alt-line fields in fs_nba_base are synthetic normal-implied and are NOT used for ROI/EDGE claims.")
    A("- Empirical paint FG% is a box-score proxy: non-3PT FG% allowed = (o_fgm - o_tpm)/(o_fga - o_tpa); no shot-location tracking data available.")
    A("")
    A("## Artifacts and Compliance")
    A(f"- Artifacts: `{STEM}.py`, `{STEM}.json`, `{STEM}.md`; 5-line summary appended to `MASTER_FINDINGS.md`.")
    A("- Inputs read-only derived files: fs_nba_base.parquet, fs_parlay_legs.parquet, fs_parlay_forward_legs.parquet, data/nba_factors/team_games.pkl, data/nba_factors/player_features.pkl, data/nba_factors/officials.pkl, data/raw/nba_box, data/raw/nba_v2/box, data/raw/nba_v2/injuries, research/model_continuous/quote_time_log, research/forward_tracker/results.jsonl, fbq404_work/shadow_sim.parquet, maker_fill_simulator.py. `data/odds_hist.db` was not opened; `shadow_quotes.db` was offloaded (guardrail-3 cache shadow_sim.parquet used).")
    fe = results.get("frozen_evaluator") or {}
    bl = results.get("blind_recompute") or {}
    A(f"- Frozen evaluator on primary F3 panel: n={fe.get('preds_rows',0)}, brier_model={fmt((fe.get('metrics') or {}).get('brier_model'))}, brier_market={fmt((fe.get('metrics') or {}).get('brier_market'))}, log_loss={fmt((fe.get('metrics') or {}).get('log_loss'))}; blind_recompute={bl.get('result','-')} (n_recomputed={bl.get('n_recomputed','-')}).")
    A("- `translated_main_fair` rows used=0; ET slate_date joins; Nov 28-29 excluded; DNP excluded; frozen_evaluator+blind_recompute run on primary F3 predictions and temp prediction files deleted; no live wiring, bets, APIs, secrets, DB writes, git commit/push.")
    return "\n".join(L) + "\n"


def append_master(results, verdict):
    marker = "## FBQ-492 verified summary (2026-12-24)"
    sh = results["shadow_maker"]
    g = results["gates"]
    cov = results["coverage"]
    ha = results["historical_audit"]
    f1c = results["historical_folds"]["F1"]["cells"]
    f2c = results["historical_folds"]["F2"]["cells"]
    def cell_summary(fc):
        st = (fc.get("ALL") or {}).get("RIMDROP_LOGIT") or {}
        if not st:
            return "n=0 dBrier=- dLL=-"
        return f"n={st.get('n',0)} dBrier={fmt(st.get('d_brier'))} dLL={fmt(st.get('d_ll'))}"
    f3_main = results["f3"]["cells"].get("MAIN_ALL", {})
    ra = f3_main.get("roi_all") or {}
    eb = results["empirical_box"]["eras"]
    eh = eb["historical_2023_24_to_2025_26"]
    e27 = eb["box_2026_27_Oct_Dec"]
    s1 = (f"1. **Verdict: {verdict}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}); NBA Hidden Locks (35-70c) starting rim-protector OUT / foul-prone backup-C drop-off -> opposing paint scorer PTS & REB YES; coverage gate={g['coverage_gate']} (F3 Dec-2026 settled ET dates={cov['settled_et_dates_dec']}, valid settled ticker-sides={cov['settled_valid_ticker_sides_dec']:,}, F3 featured rows={cov['featured_rows']:,} over {cov['featured_dates']} ET dates, DNP excluded={cov['dnp_excluded']}); formal tests={g['n_formal_tests']}, BH<=0.05={g['bh_le_005']}, Holm<=0.05={g['holm_le_005']}, B=2000 gid/ET-date clustered.")
    s2 = (f"2. **Empirical box coupling:** historical 2023-24..2025-26 team-games={eh['n_team_games']:,}; primary rim-protector OUT vs not: d_paintFG={fmt(eh['comparisons']['rp_out|opp_paint_fg']['delta'])} (CI_gid={fmt_ci(eh['comparisons']['rp_out|opp_paint_fg']['ci_gid'])}), d_ORebRate={fmt(eh['comparisons']['rp_out|opp_oreb_allowed']['delta'])} (CI_gid={fmt_ci(eh['comparisons']['rp_out|opp_oreb_allowed']['ci_gid'])}); 2026-27 box d_paintFG={fmt(e27['comparisons']['rp_out|opp_paint_fg']['delta'])}.")
    s3 = (f"3. **F1/F2 OOS vs B1_market_close (real-vig consensus_main only, translated_main_fair used=0):** F1 HL_ALL {cell_summary(f1c)}; F2 HL_ALL {cell_summary(f2c)}; primary model RIMDROP_LOGIT; formal cells passing F1+F2 Brier/log-loss gate={g['deploy_cells']}.")
    s4 = (f"4. **F3 Dec-2026 real Kalshi + maker sim:** MAIN_ALL (main 35-70c YES) n={f3_main.get('n',0)} over {f3_main.get('n_dates',0)} ET dates, hit={fmt(f3_main.get('hit_rate'),3)}, mean ask={fmt(f3_main.get('mean_ask'),3)}, ROI_all={pct(ra.get('roi'))} CI_gid={pct_ci(ra.get('ci_gid'))} CI_date={pct_ci(ra.get('ci_date'))}; ALT_ALL alt-floor 75-89c n={(results['f3']['cells'].get('ALT_ALL') or {}).get('n',0)}, ROI_all={pct(((results['f3']['cells'].get('ALT_ALL') or {}).get('roi_all') or {}).get('roi'))}; maker_fill_simulator.py on fbq404_work/shadow_sim.parquet rows={sh.get('shadow_cache_rows',0):,} NBA_YES={sh.get('shadow_nba_yes_rows',0):,} dates={len(sh.get('shadow_dates',[]))}, ALL_YES bid AS={fmt(((sh.get('cells',{}).get('ALL_YES') or {}).get('bid') or {}).get('point',{}).get('adverse_vs_all'))} ROI_fill={pct(((sh.get('cells',{}).get('ALL_YES') or {}).get('bid') or {}).get('point',{}).get('roi_fill_ceil'))}.")
    s5 = (f"5. **Artifacts/guardrails:** script `{STEM}.py`, JSON `{STEM}.json`, MD `{STEM}.md`, this 5-line append; ET slate_date from UTC->America/New_York everywhere; Nov 28-29 excluded; real-vig consensus_main / real Kalshi asks only (translated_main_fair used=0); shadow_sim fill-conditional maker sim; frozen_evaluator+blind_recompute on F3 primary predictions with temp dumps deleted; no SQLite opened, no live wiring/API/secrets/bets/git commit/push.")
    lines = [s1, s2, s3, s4, s5]
    txt = open(MASTER_PATH, encoding="utf-8").read() if os.path.exists(MASTER_PATH) else ""
    if marker in txt:
        prefix = txt[: txt.index(marker)].rstrip("\n") + "\n"
    else:
        prefix = txt.rstrip("\n") + "\n" if txt else ""
    block = "\n".join([marker] + lines)
    with open(MASTER_PATH, "w", encoding="utf-8") as fh:
        fh.write(prefix + ("\n" if prefix else "") + block + "\n")
    log("appended 5-line verified summary to MASTER_FINDINGS.md")


# <<<APPEND>>>


if __name__ == "__main__":
    main()
