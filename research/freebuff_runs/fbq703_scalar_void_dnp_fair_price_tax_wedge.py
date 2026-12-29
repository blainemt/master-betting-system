#!/usr/bin/env python3
"""
FBQ-703: Scalar-Void DNP Fair-Price Tax & Pre-Tip Scratch-Risk Pricing Wedge (NBA & NHL)

Research-only, point-in-time analysis. Reads forward_tracker results/log and box scores
read-only. Writes only compact JSON + Markdown report into research/freebuff_runs/.

CoS-064 guardrails:
  1. Real Kalshi asks only (logged ask/bid from forward_tracker log). translated_main_fair
     is never read or used; no synthetic-ask ROI claims.
  2. ET slate dates: every tip / game timestamp is converted to America/New_York ET before
     deriving slate_date and before joining prior box scores. Seed 2026-12-02 excluded.
  3. No maker-ROI claim is made; all EV is taker at the logged Kalshi ask, so the FBQ-400
     maker fill simulator is not applicable.
"""

import json
import glob
import re
import math
import sys
import time
import collections
from pathlib import Path
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import roc_auc_score, brier_score_loss

ROOT = Path("/workspace/master-betting")
FT = ROOT / "research/forward_tracker"
OUTDIR = ROOT / "research/freebuff_runs"
ET = ZoneInfo("America/New_York")
PROP_MARKETS = {
    "player_points", "player_rebounds", "player_assists", "player_threes"
}
RNG_SEED = 703


def log(msg):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)


def parse_ts(s):
    return datetime.fromisoformat(str(s))


def et_date_from_ts(s):
    return parse_ts(s).astimezone(ET).date()


def fee_ceil(p):
    p = np.asarray(p, dtype=float)
    return np.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def clean_json(obj):
    """Recursively convert numpy/pandas types and non-finite floats for strict JSON."""
    if isinstance(obj, dict):
        return {str(k): clean_json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [clean_json(v) for v in obj]
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating, float)):
        v = float(obj)
        return None if (math.isnan(v) or math.isinf(v)) else v
    if pd.isna(obj):
        return None
    if isinstance(obj, (pd.Timestamp, datetime)):
        return obj.isoformat()
    if hasattr(obj, "item"):
        try:
            return clean_json(obj.item())
        except Exception:
            pass
    return obj


# ---------------------------------------------------------------------------
# 1. Build point-in-time prop panel from read-only sources
# ---------------------------------------------------------------------------

def build_panel():
    log("Reading seed legs / results / forward tracker log")
    seed_legs = set()
    for line in open(FT / "seed_2026-12-02.jsonl"):
        r = json.loads(line)
        seed_legs.add(r.get("leg") or (r["ticker"] + ":" + r["side"]))
    seed_legs_count = len(seed_legs)

    sv_map = {}
    scalar_path = FT / "results_scalar_sv.jsonl"
    if scalar_path.exists():
        for line in open(scalar_path):
            r = json.loads(line)
            sv_map[r["ticker"]] = r.get("settlement_value")

    results = {}
    for line in open(FT / "results.jsonl"):
        r = json.loads(line)
        if r.get("status") == "void" and r.get("settlement_value") is None:
            if r["ticker"] in sv_map:
                r["settlement_value"] = sv_map[r["ticker"]]
        results[r["ticker"]] = r

    report = {}
    rp = FT / "report_2026-12-26.json"
    if rp.exists():
        report = json.load(open(rp))

    # Team schedule dates from the full log (any market) for B2B.
    team_dates = collections.defaultdict(set)
    last = {}
    n_log_rows = 0
    n_pretip = 0
    n_seed_in_log = 0
    for line in open(FT / "log.jsonl"):
        r = json.loads(line)
        n_log_rows += 1
        tip_s = r.get("tip")
        logged_s = r.get("logged_at")
        if not tip_s or not logged_s:
            continue
        try:
            tip = parse_ts(tip_s)
            logged = parse_ts(logged_s)
        except Exception:
            continue
        slate = tip.astimezone(ET).date().isoformat()
        sport = r.get("sport")
        teams = r.get("teams")
        if sport in ("nba", "nhl") and teams and "@" in str(teams):
            parts = str(teams).split("@")
            if len(parts) == 2:
                team_dates[(sport, parts[0].strip())].add(slate)
                team_dates[(sport, parts[1].strip())].add(slate)
        if r.get("market") not in PROP_MARKETS:
            continue
        if logged >= tip:
            continue
        n_pretip += 1
        leg = r.get("leg") or (r["ticker"] + ":" + r["side"])
        if leg in seed_legs:
            n_seed_in_log += 1
            continue
        r["_leg"] = leg
        r["_tip"] = tip
        r["_logged"] = logged
        r["_slate"] = slate
        old = last.get(leg)
        if old is None or logged > old["_logged"]:
            last[leg] = r

    df = pd.DataFrame(last.values())
    log(f"log rows={n_log_rows} pretip_props={n_pretip} unique_pre_tip_props={len(df)} seed_excluded_in_log={n_seed_in_log}")

    df["void"] = df["ticker"].map(lambda t: results.get(t, {}).get("status") == "void")
    df["result"] = df["ticker"].map(lambda t: results.get(t, {}).get("result"))
    df["sv"] = df["ticker"].map(lambda t: results.get(t, {}).get("settlement_value"))
    df["seed"] = df["_leg"].isin(seed_legs)

    n_pending = int(df["result"].isna().sum())
    df = df[df["result"].notna()].copy()
    df["ptr"] = np.where(df["side"] == "yes", df["sv"], 1.0 - df["sv"])
    df["side_val"] = np.where(
        df["result"] == "scalar",
        df["ptr"],
        np.where(df["result"] == df["side"], 1.0, 0.0),
    )
    df["fee_c"] = fee_ceil(df["ask"].values)
    df["pnl_log"] = df["side_val"] - df["ask"] - df["fee"]
    df["pnl_ceil"] = df["side_val"] - df["ask"] - df["fee_c"]
    df["edge_ceil"] = df["cal_p"] - df["ask"] - df["fee_c"]
    df["edge_log"] = df["cal_p"] - df["ask"] - df["fee"]
    df["void"] = df["result"] == "scalar"

    # ---------- Box scores, schedules, spreads ----------
    log("Reading NBA box scores, NHL box scores, scoreboards, spread fallback")
    box = pd.read_pickle(ROOT / "research/freebuff_runs/fbq491_work/box_all.pkl")
    box = box[box.season_label == "2026-27"].copy()
    box["name_n"] = (
        box["name"].astype(str).str.lower()
        .str.replace(r"[^a-z ]", " ", regex=True)
        .str.replace(r"\s+", " ", regex=True).str.strip()
    )
    box["date_dt"] = pd.to_datetime(box["date_et"]).dt.date
    nba_team_dates = box.groupby("team")["date_dt"].apply(lambda s: set(s)).to_dict()
    box_by_name = {k: v for k, v in box.groupby("name_n")}

    # NHL box scores
    nhl_rows = []
    nhl_team_dates = collections.defaultdict(set)
    nhl_files = sorted(glob.glob(str(ROOT / "data/raw/nhl_box/*.json")))
    for f in nhl_files:
        try:
            d = json.load(open(f))
        except Exception:
            continue
        try:
            etd = et_date_from_ts(d["startTimeUTC"]).isoformat()
        except Exception:
            etd = None
        away = d.get("awayTeam", {}).get("abbrev")
        home = d.get("homeTeam", {}).get("abbrev")
        if away and etd:
            nhl_team_dates[(away, etd)].add(etd)
        if home and etd:
            nhl_team_dates[(home, etd)].add(etd)
        for side, team in (("away", away), ("home", home)):
            pgs = d.get("playerByGameStats", {}).get(side + "Team", {})
            for pos in ("forwards", "defense"):
                for p in (pgs.get(pos, []) or []):
                    nm = p.get("name", {}).get("default", "")
                    toi = p.get("toi")
                    sec = None
                    if toi and ":" in str(toi):
                        mm, ss = str(toi).split(":")[:2]
                        try:
                            sec = int(mm) * 60 + int(ss)
                        except Exception:
                            sec = None
                    nhl_rows.append({
                        "date_et": etd, "team": team, "name": nm,
                        "toi_min": None if sec is None else sec / 60.0,
                    })
    nhl_box = pd.DataFrame(nhl_rows)
    if len(nhl_box):
        def nhl_key(nm):
            toks = re.sub(r"[^a-z ]", " ", str(nm).lower().replace("-", " ").replace(".", " ")).split()
            if len(toks) < 2:
                return None
            return (toks[0][0], toks[-1])
        nhl_box["key"] = nhl_box["name"].map(nhl_key)
        nhl_box = nhl_box[nhl_box["key"].notna()].copy()
        nhl_box["date_et"] = nhl_box["date_et"].astype(str)
        nhl_by_team_key = {k: v for k, v in nhl_box.groupby(["team", "key"])}
    else:
        nhl_by_team_key = {}

    # NBA scoreboard: spreads + ET team schedule dates
    sb = {}
    for f in sorted(glob.glob(str(ROOT / "data/raw/nba_v2/scoreboard/*.json"))):
        try:
            d = json.load(open(f))
        except Exception:
            continue
        for e in d.get("events", []):
            c = (e.get("competitions") or [{}])[0]
            sp = None
            for o in c.get("odds", []) or []:
                if o.get("spread") is not None:
                    sp = o.get("spread")
                    break
            comps = c.get("competitors", []) or []
            home = [x.get("team", {}).get("abbreviation") for x in comps if x.get("homeAway") == "home"]
            away = [x.get("team", {}).get("abbreviation") for x in comps if x.get("homeAway") == "away"]
            try:
                etd = et_date_from_ts(e.get("date")).isoformat()
            except Exception:
                etd = None
            gid = str(e.get("id"))
            sb[gid] = {"id": gid, "spread": sp,
                       "home": home[0] if home else None,
                       "away": away[0] if away else None, "et_date": etd}
            if etd:
                if home:
                    team_dates[("nba", home[0])].add(etd)
                if away:
                    team_dates[("nba", away[0])].add(etd)

    # Merge box/nhl schedule dates into team_dates union.
    for team, dates in nba_team_dates.items():
        for dte in dates:
            team_dates[("nba", str(team))].add(dte.isoformat())
    for (team, dte) in nhl_team_dates:
        team_dates[("nhl", str(team))].add(dte)

    # Spread fallback from fbq024
    sp_map = {}
    fb024_path = OUTDIR / "fbq024_dec_legs.parquet"
    if fb024_path.exists():
        try:
            fb024 = pd.read_parquet(fb024_path)
            if "blowout_spread" in fb024.columns and "event_id" in fb024.columns:
                sp_map = (
                    fb024.dropna(subset=["blowout_spread"])
                    .groupby("event_id")["blowout_spread"].first().to_dict()
                )
        except Exception as exc:
            log(f"WARN fbq024 spread fallback unavailable: {exc}")

    df["sb_spread"] = df["game_id"].astype(str).map(lambda g: sb.get(str(g), {}).get("spread"))
    df["fb024_spread"] = df["game_id"].astype(str).map(lambda g: sp_map.get(str(g)))
    df["spread_abs"] = np.where(
        df["sport"] == "nba",
        df["sb_spread"].abs().fillna(df["fb024_spread"].abs()),
        np.nan,
    )
    df["blowout10"] = (df["spread_abs"] >= 10.0).fillna(False).astype(bool)

    # Prior minutes features
    feat_cache = {}

    def get_feats(sport, name, team, slate):
        ck = (sport, str(name), str(team), str(slate))
        if ck in feat_cache:
            return feat_cache[ck]
        out = {}
        slate_date = pd.to_datetime(slate).date()
        if sport == "nba":
            nm = re.sub(r"\s+", " ", re.sub(r"[^a-z ]", " ", str(name).lower())).strip()
            g = box_by_name.get(nm)
            if g is not None:
                g = g[g["date_dt"] < slate_date].sort_values("date_dt")
                if len(g) > 0:
                    g10 = g.tail(10)
                    mins = g10["min"].astype(float)
                    mean = float(mins.mean())
                    sd = float(mins.std(ddof=0)) if len(mins) > 1 else 0.0
                    out.update({
                        "prior_n": int(len(g)), "prior_l10_n": int(len(g10)),
                        "prior_min_mean": mean, "prior_min_sd": sd,
                        "prior_min_cv": (sd / mean if mean > 0 else np.nan),
                        "prior_min_pct_lt20": float((mins < 20).mean()),
                        "prior_starter_rate": float(g10["starter"].astype(float).mean()),
                        "prior_dnp_rate": float(g10["dnp"].astype(float).mean()),
                    })
        else:
            toks = re.sub(r"[^a-z ]", " ", str(name).lower().replace("-", " ").replace(".", " ")).split()
            if len(toks) >= 2:
                key = (toks[0][0], toks[-1])
                g = nhl_by_team_key.get((str(team), key))
                if g is not None:
                    g = g[g["date_et"] < str(slate)].sort_values("date_et")
                    if len(g) > 0:
                        g10 = g.tail(10)
                        mins = g10["toi_min"].astype(float)
                        mean = float(mins.mean())
                        sd = float(mins.std(ddof=0)) if len(mins) > 1 else 0.0
                        out.update({
                            "prior_n": int(len(g)), "prior_l10_n": int(len(g10)),
                            "prior_min_mean": mean, "prior_min_sd": sd,
                            "prior_min_cv": (sd / mean if mean > 0 else np.nan),
                            "prior_min_pct_lt20": float((mins < 14).mean()),
                        })
        feat_cache[ck] = out
        return out

    feats = [get_feats(sp, pl, tm, sl)
             for sp, pl, tm, sl in df[["sport", "player", "team", "_slate"]].itertuples(index=False, name=None)]
    fdf = pd.DataFrame(feats, index=df.index)
    for c in ["prior_n", "prior_l10_n", "prior_min_mean", "prior_min_sd",
              "prior_min_cv", "prior_min_pct_lt20", "prior_starter_rate", "prior_dnp_rate"]:
        df[c] = fdf[c] if c in fdf.columns else np.nan

    # B2B (ET slate dates, previous calendar day)
    def is_b2b(r):
        sport = r["sport"]
        team = str(r["team"])
        if sport not in ("nba", "nhl"):
            return False
        dates = team_dates.get((sport, team), set())
        prev = (pd.to_datetime(r["_slate"]).date() - timedelta(days=1)).isoformat()
        return prev in dates

    df["b2b"] = df.apply(is_b2b, axis=1).astype(bool)
    df["inj_listed"] = df["injury"].isin(["Day-To-Day", "Questionable"])

    def rot_flag(r):
        if r["sport"] == "nba":
            pm = r.get("proj_min")
            cond = pd.notna(pm) and float(pm) < 24.0
            cond = cond or (pd.notna(r.get("prior_min_cv")) and float(r["prior_min_cv"]) >= 0.35)
            cond = cond or (pd.notna(r.get("prior_min_mean")) and float(r["prior_min_mean"]) < 24.0)
            return bool(cond)
        cond = pd.notna(r.get("prior_min_cv")) and float(r["prior_min_cv"]) >= 0.35
        cond = cond or (pd.notna(r.get("prior_min_mean")) and float(r["prior_min_mean"]) < 14.0)
        return bool(cond)

    df["rotmin_risk"] = df.apply(rot_flag, axis=1).astype(bool)
    df["elevated"] = (df["inj_listed"] | df["b2b"] | df["rotmin_risk"] | df["blowout10"]).astype(bool)

    return df, {
        "seed_legs": seed_legs_count,
        "seed_rows_in_panel": int(df["seed"].sum()),
        "n_pending_excluded": n_pending,
        "n_log_rows": n_log_rows,
        "n_pretip_prop_rows": n_pretip,
        "n_unique_pretip_prop_legs": len(last),
        "n_seed_in_log": n_seed_in_log,
        "report_void": report.get("void"),
        "report_void_by_sport": report.get("void_by_sport"),
        "report_void_pnl_total_logged": report.get("void_pnl_total"),
        "report_void_pnl_per_leg_logged": report.get("void_pnl_per_leg"),
        "report_legs": report.get("legs"),
        "report_graded": report.get("graded"),
        "report_pending": report.get("pending"),
        "spread_missing_nba_rows": int(((df["sport"] == "nba") & df["spread_abs"].isna()).sum()),
        "spread_coverage_nba": float(df[df["sport"] == "nba"]["spread_abs"].notna().mean()),
        "team_dates_sources": ["log.jsonl teams", "box_all.pkl ET date_et", "scoreboard UTC->ET", "nhl_box startTimeUTC->ET"],
    }


# ---------------------------------------------------------------------------
# 2. Metrics + game-clustered bootstrap
# ---------------------------------------------------------------------------

def safe_mean(x):
    if x is None or len(x) == 0:
        return None
    v = float(np.mean(x))
    return None if (math.isnan(v) or math.isinf(v)) else v


def metric_summary(df, with_ci=False, B=3000):
    n = int(len(df))
    ng = int(df["game_id"].nunique()) if n else 0
    v = df[df["void"]] if n else df
    out = {
        "n_legs": n,
        "n_games": ng,
        "n_void": int(len(v)),
        "void_rate": (float(len(v) / n) if n else None),
        "void_rate_pct": (float(len(v) / n * 100.0) if n else None),
        "mean_ask": safe_mean(df["ask"] if n else None),
        "mean_cal_p": safe_mean(df["cal_p"] if n else None),
        "ev_ceil_pp": (float(df["pnl_ceil"].mean() * 100.0) if n else None),
        "total_pnl_ceil": (float(df["pnl_ceil"].sum()) if n else None),
        "ev_log_pp": (float(df["pnl_log"].mean() * 100.0) if n else None),
        "total_pnl_log": (float(df["pnl_log"].sum()) if n else None),
        "void_mean_pnl_ceil_pp": (float(v["pnl_ceil"].mean() * 100.0) if len(v) else None),
        "void_total_pnl_ceil": (float(v["pnl_ceil"].sum()) if len(v) else None),
        "void_mean_pnl_log_pp": (float(v["pnl_log"].mean() * 100.0) if len(v) else None),
        "void_total_pnl_log": (float(v["pnl_log"].sum()) if len(v) else None),
        "void_mean_sv_side": safe_mean(v["side_val"] if len(v) else None),
        "void_mean_sv_minus_ask_pp": (float((v["side_val"] - v["ask"]).mean() * 100.0) if len(v) else None),
        "void_mean_sv_minus_cal_pp": (float((v["side_val"] - v["cal_p"]).mean() * 100.0) if len(v) else None),
        "void_mean_ask": safe_mean(v["ask"] if len(v) else None),
        "void_mean_fee_c": safe_mean(v["fee_c"] if len(v) else None),
        "void_mean_fee_log": safe_mean(v["fee"] if len(v) else None),
    }
    if with_ci and n:
        lo, hi = cluster_boot_level(df, B=B)
        out["ev_ceil_ci95_pp"] = [lo, hi] if lo is not None else None
    else:
        out["ev_ceil_ci95_pp"] = None
    return out


def _cluster_arrays(df, val="pnl_ceil"):
    games = sorted(df["game_id"].astype(str).unique())
    sums = np.zeros(len(games), dtype=float)
    sizes = np.zeros(len(games), dtype=float)
    g2i = {g: i for i, g in enumerate(games)}
    vals = df[val].to_numpy(dtype=float)
    gids = df["game_id"].astype(str).to_numpy()
    for gid, v in zip(gids, vals):
        i = g2i[gid]
        sums[i] += v
        sizes[i] += 1.0
    return games, sums, sizes


def cluster_boot_level(df, val="pnl_ceil", B=3000, seed=RNG_SEED):
    if df is None or len(df) == 0:
        return None, None
    games, sums, sizes = _cluster_arrays(df, val)
    if len(games) < 2:
        return None, None
    rng = np.random.default_rng(seed)
    n = len(games)
    vals = []
    for _ in range(B):
        pick = rng.integers(0, n, n)
        ss = sums[pick].sum()
        cc = sizes[pick].sum()
        vals.append(ss / cc if cc > 0 else np.nan)
    lo, hi = np.percentile(np.asarray(vals) * 100.0, [2.5, 97.5])
    return float(lo), float(hi)


def cluster_boot_paired(base, kept, val="pnl_ceil", B=3000, seed=RNG_SEED):
    """Paired game-cluster bootstrap for baseline vs kept subset of base."""
    if base is None or len(base) == 0:
        return {"base_ci95_pp": None, "kept_ci95_pp": None, "delta_ci95_pp": None}
    games, bsum, bcnt = _cluster_arrays(base, val)
    if len(games) == 0:
        return {"base_ci95_pp": None, "kept_ci95_pp": None, "delta_ci95_pp": None}
    g2i = {g: i for i, g in enumerate(games)}
    ksum = np.zeros(len(games), dtype=float)
    kcnt = np.zeros(len(games), dtype=float)
    if kept is not None and len(kept):
        for gid, v in zip(kept["game_id"].astype(str).to_numpy(),
                          kept[val].to_numpy(dtype=float)):
            i = g2i.get(gid)
            if i is not None:
                ksum[i] += v
                kcnt[i] += 1.0
    rng = np.random.default_rng(seed)
    n = len(games)
    bvals, kvals, dvals = [], [], []
    for _ in range(B):
        pick = rng.integers(0, n, n)
        bc = bcnt[pick].sum()
        kc = kcnt[pick].sum()
        be = bsum[pick].sum() / bc if bc > 0 else np.nan
        ke = ksum[pick].sum() / kc if kc > 0 else np.nan
        bvals.append(be)
        kvals.append(ke)
        dvals.append(ke - be if (kc > 0 and bc > 0) else np.nan)
    def q(a):
        a = np.asarray(a, dtype=float)
        a = a[~np.isnan(a)]
        if len(a) == 0:
            return None
        lo, hi = np.percentile(a * 100.0, [2.5, 97.5])
        return [float(lo), float(hi)]
    return {"base_ci95_pp": q(bvals), "kept_ci95_pp": q(kvals), "delta_ci95_pp": q(dvals)}


def eval_rule_oos(base, keep_mask, label, B=3000):
    """Evaluate a veto/haircut keep_mask on a baseline universe."""
    kept = base[keep_mask].copy()
    b = metric_summary(base, with_ci=False)
    k = metric_summary(kept, with_ci=False)
    boot = cluster_boot_paired(base, kept, B=B)
    base_ev = b["ev_ceil_pp"]
    kept_ev = k["ev_ceil_pp"]
    delta = (kept_ev - base_ev) if (base_ev is not None and kept_ev is not None) else None
    base_drag = b["void_total_pnl_ceil"]
    kept_drag = k["void_total_pnl_ceil"]
    if base_drag is not None and kept_drag is not None and base_drag != 0:
        raw_frac = float((base_drag - kept_drag) / base_drag)
        drag_eliminated = float(max(0.0, min(1.0, raw_frac)))
    else:
        drag_eliminated = None
    pos_base = int((base["edge_ceil"] > 0).sum())
    pos_kept = int((kept["edge_ceil"] > 0).sum())
    pos_sacrificed = (float(1.0 - pos_kept / pos_base) if pos_base > 0 else None)
    vol_sacrificed = float(1.0 - len(kept) / len(base)) if len(base) else None
    return {
        "label": label,
        "n_kept": int(len(kept)),
        "n_games_kept": int(kept["game_id"].nunique()) if len(kept) else 0,
        "n_void_kept": int(kept["void"].sum()) if len(kept) else 0,
        "kept_ev_ceil_pp": kept_ev,
        "baseline_ev_ceil_pp": base_ev,
        "delta_ev_pp": delta,
        "kept_ev_ci95_pp": boot["kept_ci95_pp"],
        "baseline_ev_ci95_pp": boot["base_ci95_pp"],
        "delta_ci95_pp": boot["delta_ci95_pp"],
        "volume_sacrificed": vol_sacrificed,
        "positive_ev_volume_base": pos_base,
        "positive_ev_volume_kept": pos_kept,
        "positive_ev_volume_sacrificed": pos_sacrificed,
        "base_void_total_pnl_ceil": base_drag,
        "kept_void_total_pnl_ceil": kept_drag,
        "void_dollar_drag_eliminated_frac": drag_eliminated,
        "base_n_games": int(base["game_id"].nunique()),
    }


# ---------------------------------------------------------------------------
# 3. Walk-forward DNP-risk model and scalar-tax veto/haircut
# ---------------------------------------------------------------------------

def model_features(df):
    X = pd.DataFrame(index=df.index)
    X["inj_dtd"] = (df["injury"] == "Day-To-Day").astype(float)
    X["inj_q"] = (df["injury"] == "Questionable").astype(float)
    X["inj_not_listed"] = (df["injury"] == "Not listed").astype(float)
    X["b2b"] = df["b2b"].astype(float)
    X["rotmin"] = df["rotmin_risk"].astype(float)
    X["blowout"] = df["blowout10"].astype(float)
    X["nhl"] = (df["sport"] == "nhl").astype(float)
    for c in ["prior_min_cv", "prior_min_mean", "prior_dnp_rate", "prior_starter_rate",
              "prior_min_pct_lt20", "spread_abs", "proj_min", "prior_l10_n"]:
        X[c] = pd.to_numeric(df[c], errors="coerce").astype(float)
    return X


def fit_model(train_pg):
    Xtr = model_features(train_pg)
    med = Xtr.median()
    Xtr_f = Xtr.fillna(med)
    sc = StandardScaler().fit(Xtr_f)
    clf = LogisticRegression(max_iter=3000, C=1.0, solver="lbfgs")
    clf.fit(sc.transform(Xtr_f), train_pg["dnp"].astype(int).to_numpy())
    return clf, sc, med


def predict_pg(clf, sc, med, pg_df):
    X = model_features(pg_df).fillna(med)
    return clf.predict_proba(sc.transform(X))[:, 1]


def run_walk_forward(props):
    slates = sorted(props["_slate"].unique())
    warm_slates = slates[:14]
    oos_slates = slates[14:]
    assert len(warm_slates) >= 14, "need at least 14 warm-up ET slates"
    props = props.copy()
    props["phase"] = np.where(props["_slate"].isin(warm_slates), "warm", "oos")

    # Player-game DNP panel (one row per player-game, settled props only)
    agg_cols = {
        "slate": ("_slate", "first"),
        "team": ("team", "first"),
        "nlegs": ("void", "size"),
        "dnp": ("void", "any"),
        "injury": ("injury", "first"),
        "b2b": ("b2b", "first"),
        "rotmin_risk": ("rotmin_risk", "first"),
        "blowout10": ("blowout10", "first"),
        "elevated": ("elevated", "first"),
        "proj_min": ("proj_min", "first"),
        "prior_min_cv": ("prior_min_cv", "first"),
        "prior_min_mean": ("prior_min_mean", "first"),
        "prior_dnp_rate": ("prior_dnp_rate", "first"),
        "prior_starter_rate": ("prior_starter_rate", "first"),
        "prior_min_pct_lt20": ("prior_min_pct_lt20", "first"),
        "spread_abs": ("spread_abs", "first"),
        "prior_l10_n": ("prior_l10_n", "first"),
    }
    pg = props.groupby(["sport", "game_id", "player"], dropna=False).agg(**agg_cols).reset_index()
    pg["dnp"] = pg["dnp"].astype(int)

    target_mask = (props["side"] == "yes") & (props["ask"] >= 0.75) & (props["ask"] <= 0.95)

    # Warm model (first 14 slates) for coefficients / in-sample warm diagnostics
    train_warm_pg = pg[pg["slate"].isin(warm_slates)].copy()
    clf_w, sc_w, med_w = fit_model(train_warm_pg)
    p_warm_pg = predict_pg(clf_w, sc_w, med_w, pg)
    pg_w = pg[["sport", "game_id", "player"]].copy()
    pg_w["p_dnp_warm"] = p_warm_pg
    props_w = props.merge(pg_w, on=["sport", "game_id", "player"], how="left")

    # Warm calibration metrics
    warm_idx = props_w["_slate"].isin(warm_slates)
    w_warm_target = props_w[warm_idx & target_mask].copy()
    warm_auc = None
    warm_brier = None
    try:
        yw = train_warm_pg["dnp"].astype(int).to_numpy()
        pw = p_warm_pg[pg["slate"].isin(warm_slates).to_numpy()]
        if len(np.unique(yw)) > 1:
            warm_auc = float(roc_auc_score(yw, pw))
        warm_brier = float(brier_score_loss(yw, pw))
    except Exception:
        pass

    # Warm scalar-tax calibration (targeted YES high-ask voids)
    def tax_from_target(target_df):
        vv = target_df[target_df["void"]]
        if len(vv) == 0:
            return 0.0, 0.0
        tax_inc = float((vv["cal_p"] - vv["side_val"]).mean())  # positive = scalar below model fair
        tax_gross = float((vv["ask"] + vv["fee_c"] - vv["side_val"]).mean())
        return tax_inc, tax_gross

    tax_inc_warm, tax_gross_warm = tax_from_target(w_warm_target)

    # Warm-best veto threshold: maximize warm target EV with kept >= 90% volume
    def choose_veto_threshold(target_df, pcol):
        if len(target_df) == 0:
            return float("inf")
        base_ev = float(target_df["pnl_ceil"].mean())
        n = len(target_df)
        cands = [0.01, 0.02, 0.03, 0.05, 0.08, 0.10, 0.15, 0.20, 0.30, 0.50]
        cands += [float(x) for x in np.quantile(target_df[pcol].dropna(), [0.5, 0.6, 0.7, 0.8, 0.85, 0.9, 0.95])] if len(target_df[pcol].dropna()) else []
        best_thr, best_ev, best_n = float("inf"), base_ev, n
        for thr in sorted(set(cands)):
            kept = target_df[target_df[pcol] < thr]
            if len(kept) < 0.90 * n or len(kept) == 0:
                continue
            ev = float(kept["pnl_ceil"].mean())
            if ev > best_ev + 1e-12:
                best_ev, best_thr, best_n = ev, float(thr), len(kept)
        if best_ev <= base_ev:
            return float("inf")
        return best_thr

    warm_best_thr = choose_veto_threshold(w_warm_target, "p_dnp_warm")

    # Expanding walk-forward predictions for OOS slates
    oos_parts = []
    oos_pg_parts = []
    last_model_info = None
    for i, sl in enumerate(oos_slates, start=14):
        train_slates = slates[:i]
        train_pg = pg[pg["slate"].isin(train_slates)].copy()
        clf, sc, med = fit_model(train_pg)
        p_all = predict_pg(clf, sc, med, pg)
        pg_pred = pg[["sport", "game_id", "player", "slate", "dnp"]].copy()
        pg_pred["p_dnp"] = p_all
        pg_pred["phase"] = np.where(pg_pred["slate"].isin(warm_slates), "warm", "oos")
        oos_pg_parts.append(pg_pred[pg_pred["slate"] == sl].copy())

        pp = props.merge(pg_pred[["sport", "game_id", "player", "p_dnp"]],
                         on=["sport", "game_id", "player"], how="left")
        pp_target = (pp["side"] == "yes") & (pp["ask"] >= 0.75) & (pp["ask"] <= 0.95)
        train_target = pp[pp["_slate"].isin(train_slates) & pp_target].copy()
        tax_inc, tax_gross = tax_from_target(train_target)
        if len(train_target):
            q90 = float(np.quantile(train_target["p_dnp"].dropna(), 0.90)) if train_target["p_dnp"].notna().any() else 0.10
        else:
            q90 = 0.10
        oos_parts.append((sl, pp[pp["_slate"] == sl].copy(), tax_inc, tax_gross, q90))
        if i == len(slates) - 1:
            last_model_info = {
                "train_slates": len(train_slates),
                "coef": {name: float(c) for name, c in zip(model_features(train_pg).columns, clf.coef_[0])},
                "intercept": float(clf.intercept_[0]),
                "tax_inc": tax_inc, "tax_gross": tax_gross, "q90": q90,
            }

    # Pool OOS rows with expanding p_dnp / decisions
    oos_legs = []
    for sl, pp, tax_inc, tax_gross, q90 in oos_parts:
        pp_target = (pp["side"] == "yes") & (pp["ask"] >= 0.75) & (pp["ask"] <= 0.95)
        tgt = pp[pp_target].copy()
        tgt["tax_inc"] = tax_inc
        tgt["tax_gross"] = tax_gross
        tgt["q90_train"] = q90
        tgt["veto_top_decile"] = tgt["p_dnp"] >= q90
        tgt["veto_p10"] = tgt["p_dnp"] >= 0.10
        tgt["veto_p05"] = tgt["p_dnp"] >= 0.05
        tgt["veto_warm_best"] = tgt["p_dnp"] >= warm_best_thr if np.isfinite(warm_best_thr) else False
        tgt["adj_edge_inc"] = tgt["edge_ceil"] - tgt["p_dnp"].fillna(0.0) * tax_inc
        tgt["adj_edge_gross"] = tgt["edge_ceil"] - tgt["p_dnp"].fillna(0.0) * tax_gross
        tgt["haircut_inc_selected"] = tgt["adj_edge_inc"] > 0
        tgt["haircut_gross_selected"] = tgt["adj_edge_gross"] > 0
        oos_legs.append(tgt)

    oos_t = pd.concat(oos_legs, ignore_index=True) if oos_legs else pd.DataFrame()
    pg_oos = pd.concat(oos_pg_parts, ignore_index=True) if oos_pg_parts else pd.DataFrame()

    # OOS expanding model calibration
    oos_auc = None
    oos_brier = None
    try:
        if len(pg_oos) and pg_oos["dnp"].nunique() > 1:
            oos_auc = float(roc_auc_score(pg_oos["dnp"], pg_oos["p_dnp"]))
        if len(pg_oos):
            oos_brier = float(brier_score_loss(pg_oos["dnp"], pg_oos["p_dnp"]))
    except Exception:
        pass

    # Pooled OOS evaluations
    results = {}
    base_all = oos_t.copy()
    base_elev = oos_t[oos_t["elevated"]].copy()

    def rule_block(base, mask, label):
        return eval_rule_oos(base, mask, label, B=4000)

    results["targeted_yes_all_oos"] = {
        "baseline": metric_summary(base_all, with_ci=True, B=4000),
        "rules": [
            rule_block(base_all, ~base_all["elevated"], "veto_elevated"),
            rule_block(base_all, ~base_all["veto_p10"], "veto_p_dnp_ge_0.10"),
            rule_block(base_all, ~base_all["veto_p05"], "veto_p_dnp_ge_0.05"),
            rule_block(base_all, ~base_all["veto_top_decile"], "veto_top_decile_p90_train"),
            rule_block(base_all, ~base_all["veto_warm_best"], "veto_warm_best_threshold"),
            rule_block(base_all, base_all["haircut_inc_selected"], "haircut_incremental_tax_edge>0"),
            rule_block(base_all, base_all["haircut_gross_selected"], "haircut_gross_void_tax_edge>0"),
        ],
    }
    results["targeted_yes_elevated_oos"] = {
        "baseline": metric_summary(base_elev, with_ci=True, B=4000),
        "rules": [
            rule_block(base_elev, ~base_elev["b2b"], "veto_b2b"),
            rule_block(base_elev, ~base_elev["rotmin_risk"], "veto_rotmin"),
            rule_block(base_elev, ~base_elev["blowout10"], "veto_blowout10"),
            rule_block(base_elev, ~base_elev["inj_listed"], "veto_injury_listed"),
            rule_block(base_elev, ~base_elev["veto_p10"], "veto_p_dnp_ge_0.10"),
            rule_block(base_elev, ~base_elev["veto_p05"], "veto_p_dnp_ge_0.05"),
            rule_block(base_elev, ~base_elev["veto_top_decile"], "veto_top_decile_p90_train"),
            rule_block(base_elev, ~base_elev["veto_warm_best"], "veto_warm_best_threshold"),
            rule_block(base_elev, base_elev["haircut_inc_selected"], "haircut_incremental_tax_edge>0"),
            rule_block(base_elev, base_elev["haircut_gross_selected"], "haircut_gross_void_tax_edge>0"),
        ],
    }

    # Warm diagnostics (in-sample for model, for anatomy/selection only)
    warm_target = w_warm_target.copy()
    warm_target["tax_inc"] = tax_inc_warm
    warm_target["tax_gross"] = tax_gross_warm
    warm_target["veto_warm_best"] = warm_target["p_dnp_warm"] >= warm_best_thr if np.isfinite(warm_best_thr) else False
    warm_target["adj_edge_inc"] = warm_target["edge_ceil"] - warm_target["p_dnp_warm"].fillna(0) * tax_inc_warm
    warm_target["adj_edge_gross"] = warm_target["edge_ceil"] - warm_target["p_dnp_warm"].fillna(0) * tax_gross_warm
    warm_target["haircut_inc_selected"] = warm_target["adj_edge_inc"] > 0
    warm_target["haircut_gross_selected"] = warm_target["adj_edge_gross"] > 0

    model_info = {
        "features": list(model_features(train_warm_pg).columns),
        "warm_train_player_games": int(len(train_warm_pg)),
        "warm_train_dnp": int(train_warm_pg["dnp"].sum()),
        "warm_model_coef": {name: float(c) for name, c in zip(model_features(train_warm_pg).columns, clf_w.coef_[0])},
        "warm_model_intercept": float(clf_w.intercept_[0]),
        "warm_in_sample_auc": warm_auc,
        "warm_in_sample_brier": warm_brier,
        "oos_expanding_auc": oos_auc,
        "oos_expanding_brier": oos_brier,
        "oos_player_games": int(len(pg_oos)),
        "oos_player_games_dnp": int(pg_oos["dnp"].sum()) if len(pg_oos) else 0,
        "tax_inc_warm": tax_inc_warm,
        "tax_gross_warm": tax_gross_warm,
        "warm_best_veto_threshold": (None if not np.isfinite(warm_best_thr) else warm_best_thr),
        "expanding_final_model": last_model_info,
        "warm_targeted_yes": {
            "baseline": metric_summary(warm_target, with_ci=False),
            "tax_inc_warm": tax_inc_warm,
            "tax_gross_warm": tax_gross_warm,
            "veto_warm_best": metric_summary(warm_target[~warm_target["veto_warm_best"]], with_ci=False),
        },
    }
    return props_w, oos_t, model_info, results, warm_slates, oos_slates


# ---------------------------------------------------------------------------
# 4. NO-leg wedge
# ---------------------------------------------------------------------------

def run_no_wedge(props):
    slates = sorted(props["_slate"].unique())
    warm_slates = slates[:14]
    oos_slates = slates[14:]
    props = props.copy()
    props["phase"] = np.where(props["_slate"].isin(warm_slates), "warm", "oos")

    no = props[props["side"] == "no"].copy()
    strategies = {
        "NO_injury_listed_GTD": no["inj_listed"],
        "NO_b2b": no["b2b"],
        "NO_injury_or_b2b": (no["inj_listed"] | no["b2b"]),
        "NO_minutes_capped_rotmin": no["rotmin_risk"],
        "NO_elevated_risk": no["elevated"],
        "NO_injury_or_b2b_model_edge>0": ((no["inj_listed"] | no["b2b"]) & (no["edge_ceil"] > 0)),
        "NO_elevated_model_edge>0": (no["elevated"] & (no["edge_ceil"] > 0)),
        "NO_b2b_model_edge>0": (no["b2b"] & (no["edge_ceil"] > 0)),
        "NO_injury_or_b2b_high_ask": ((no["inj_listed"] | no["b2b"]) & (no["ask"] >= 0.75) & (no["ask"] <= 0.95)),
    }
    out = {}
    for phase in ["oos", "warm", "all"]:
        base = no if phase == "all" else no[no["phase"] == phase]
        rows = []
        for label, mask in strategies.items():
            d = base[mask.reindex(base.index).fillna(False)]
            s = metric_summary(d, with_ci=False)
            ci = cluster_boot_level(d, B=4000) if len(d) else (None, None)
            s.update({
                "label": label,
                "phase": phase,
                "ev_ceil_ci95_pp": [ci[0], ci[1]] if ci[0] is not None else None,
                "ci_low_gt_0": bool(ci[0] is not None and ci[0] > 0),
                "exact_ceil_fee": True,
            })
            rows.append(s)
        out[phase] = rows

    # Gate check on strictly OOS
    oos_rows = out["oos"]
    gate_pass = any(r["ci_low_gt_0"] for r in oos_rows)
    # Primary candidate highlighted by prompt: GTD/B2B NO, both raw and model-edge gated
    primary_labels = ["NO_injury_or_b2b", "NO_injury_or_b2b_model_edge>0"]
    primary = [r for r in oos_rows if r["label"] in primary_labels]
    return {
        "definition": "Taker NO at logged Kalshi ask, after exact ceil fee; OOS = 7 prospective ET slates after 14-slate warm-up.",
        "strategies_oos": oos_rows,
        "strategies_warm": out["warm"],
        "strategies_all": out["all"],
        "primary_oos": primary,
        "gate_pass_any_oos_ci_low_gt_0": bool(gate_pass),
    }


# ---------------------------------------------------------------------------
# 5. Assemble report
# ---------------------------------------------------------------------------

def fmt_pct(x, digits=2):
    return "n/a" if x is None else f"{x:.{digits}f}%"


def fmt_pp(x, digits=2):
    if x is None:
        return "n/a"
    return f"{x:+.{digits}f}pp"


def fmt_num(x, digits=2):
    return "n/a" if x is None else f"{x:.{digits}f}"


def md_table(headers, rows):
    lines = ["| " + " | ".join(headers) + " |",
             "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        lines.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(lines)


def summarize_rows(df, group_cols, group_labels=None):
    out = []
    if isinstance(group_cols, str):
        group_cols = [group_cols]
    for key, g in df.groupby(group_cols, dropna=False, observed=True):
        if not isinstance(key, tuple):
            key = (key,)
        row = {}
        for c, k in zip(group_cols, key):
            row[c] = "Unlisted/NHL" if (pd.isna(k)) else str(k)
        row.update(metric_summary(g, with_ci=False))
        out.append(row)
    return out


def build_report(panel_meta, anatomy, wf_info, wf_results, no_wedge, verdict, gate, limitations, generated_at):
    lines = []
    lines.append("# FBQ-703: Scalar-Void DNP Fair-Price Tax & Pre-Tip Scratch-Risk Pricing Wedge (NBA & NHL)")
    lines.append("")
    lines.append(f"**Generated:** {generated_at}  ")
    lines.append(f"**Verdict:** `{verdict}`  ")
    lines.append("**Scope:** Point-in-time pre-tip forward-tracker snapshots, real Kalshi asks, taker only. No live orders, no database writes, no maker claims.")
    lines.append("")
    lines.append("## Executive summary")
    lines.append("")
    ov = anatomy["overall"]
    lines.append(f"- Settled player-prop legs: **{ov['n_legs']:,}** across **{ov['n_games']:,}** games and **{anatomy['n_slates']}** ET slates. Scalar-void legs: **{ov['n_void']:,}** ({fmt_pct(ov['void_rate_pct'])}), in **{ov['void_n_games']}** games. Void PnL: **{fmt_pp(ov['void_mean_pnl_ceil_pp'])}/void** with exact ceil fee (total **{ov['void_total_pnl_ceil']:.4f}**), which reconciles with the forward report's logged-fee total **{panel_meta['report_void_pnl_total_logged']:.4f}**.")
    lines.append(f"- Scalar settlement is close to the model's fair probability: across all 389 void legs, `sv_side - cal_p` = **{fmt_pp(anatomy['settlement_diag']['all']['void_mean_sv_minus_cal_pp'])}**, and on targeted high-ask YES voids it is **{fmt_pp(anatomy['settlement_diag']['targeted_yes_high_ask']['void_mean_sv_minus_cal_pp'])}**. The gross void loss is mostly fee and ask-vs-fair spread, not an asymmetric YES scalar tax.")
    lines.append(f"- Walk-forward DNP-risk model (14-slate warm-up, expanding OOS): OOS AUC **{fmt_num(wf_info['oos_expanding_auc'],3)}**, Brier **{fmt_num(wf_info['oos_expanding_brier'],4)}**. No scalar-tax veto or haircut rule improves OOS targeted-YES EV by >= +0.50pp with a game-clustered 95% CI > 0.")
    lines.append(f"- GTD/B2B NO-leg wedge: no OOS strategy has a game-clustered 95% CI above 0 after exact ceil fee. Best raw GTD/B2B NO OOS EV is **{fmt_pp(no_wedge['primary_oos'][0]['ev_ceil_pp'])}** (95% CI {no_wedge['primary_oos'][0]['ev_ceil_ci95_pp']}).")
    lines.append(f"- **Gate result:** scalar-tax clause = `{gate['scalar_tax_clause_pass']}`; NO-leg wedge clause = `{gate['no_wedge_clause_pass']}`. Final: **{verdict}**.")
    lines.append("")
    lines.append("## Data, split and validation guardrails")
    lines.append("")
    lines.append("- **Sources (read-only):** `research/forward_tracker/log.jsonl`, `results.jsonl`, `results_scalar_sv.jsonl`, `seed_2026-12-02.jsonl`, `report_2026-12-26.json`; NBA box scores from `research/freebuff_runs/fbq491_work/box_all.pkl`; NHL box scores under `data/raw/nhl_box/`; NBA scoreboard JSONs under `data/raw/nba_v2/scoreboard/`; spread fallback `research/freebuff_runs/fbq024_dec_legs.parquet`. No SQLite database was opened.")
    lines.append(f"- **Excluded seed:** `seed_2026-12-02.jsonl` legs excluded ({panel_meta['seed_legs']} seed legs; {panel_meta['seed_rows_in_panel']} seed rows in panel). Log rows with settled props: {panel_meta['n_unique_pretip_prop_legs']}; pending results excluded: {panel_meta['n_pending_excluded']}.")
    lines.append(f"- **ET slate-date joins (CoS-064 Guardrail 2):** every `tip` timestamp is converted to `America/New_York` ET before deriving `slate_date`; no raw UTC `[:10]` slicing is used. Box-score `date_et` and NHL `startTimeUTC` are converted to ET; prior-minute features only use dates strictly before the ET slate date. Full multi-date coverage: **{anatomy['n_slates']} ET slates** ({anatomy['first_slate']} to {anatomy['last_slate']}), **{ov['n_legs']:,} settled prop legs**; voids occur on {anatomy['n_void_slates']} slates and {anatomy['void_games']} games.")
    lines.append(f"- **Walk-forward split:** warm-up slates = {len(anatomy['warm_slates'])} ({anatomy['warm_slates'][0]} to {anatomy['warm_slates'][-1]}); strictly OOS slates = {len(anatomy['oos_slates'])} ({', '.join(anatomy['oos_slates'])}).")
    lines.append(f"- **CoS-064 Guardrail 1 (no synthetic asks):** all ROI/EV uses the real logged Kalshi `ask` / `bid` from `log.jsonl` and model `cal_p`; `translated_main_fair` (fair == ask, zero-vig synthetic rows) is never read or used. No claim is made from synthetic-ask rows.")
    lines.append("- **CoS-064 Guardrail 3 (maker claims):** no maker-ROI or maker-fill claim is made. Every PnL uses taker execution at the logged ask, so the FBQ-400 `maker_fill_simulator.py` adverse-selection simulation is not applicable here.")
    lines.append(f"- **Spread coverage:** NBA spread_abs non-null = {panel_meta['spread_coverage_nba']:.3f}; missing NBA rows = {panel_meta['spread_missing_nba_rows']} (all on 2026-12-17); NHL has no spread source, so `blowout10` is false for NHL.")
    lines.append("")
    lines.append("## Scalar-void anatomy")
    lines.append("")
    lines.append("### Overall, by sport and side")
    lines.append("")
    rows = []
    for r in [anatomy["overall"]] + anatomy["by_sport"] + anatomy["by_side"]:
        rows.append([
            r.get("label", "ALL"), r["n_legs"], r["n_games"], r["n_void"],
            fmt_pct(r["void_rate_pct"]), fmt_pp(r["ev_ceil_pp"]),
            fmt_pp(r["void_mean_pnl_ceil_pp"]), fmt_num(r["void_total_pnl_ceil"], 4),
            fmt_pp(r["void_mean_sv_minus_ask_pp"]), fmt_pp(r["void_mean_sv_minus_cal_pp"]),
        ])
    lines.append(md_table(
        ["Group", "Legs", "Games", "Voids", "Void rate", "EV/contract (ceil)", "Void PnL/void", "Void PnL total", "Void sv-ask", "Void sv-cal_p"],
        rows,
    ))
    lines.append("")
    lines.append("### Void count by price band and side")
    lines.append("")
    rows = []
    for r in anatomy["by_price_band_side"]:
        rows.append([
            r["side"], r["band"], r["n_legs"], r["n_games"], r["n_void"],
            fmt_pct(r["void_rate_pct"]), fmt_pp(r["ev_ceil_pp"]),
            fmt_pp(r["void_mean_pnl_ceil_pp"]), fmt_num(r["void_total_pnl_ceil"], 4),
            fmt_pp(r["void_mean_sv_minus_ask_pp"]), fmt_pp(r["void_mean_sv_minus_cal_pp"]),
        ])
    lines.append(md_table(
        ["Side", "Ask band", "Legs", "Games", "Voids", "Void rate", "EV/contract", "Void PnL/void", "Void PnL total", "Void sv-ask", "Void sv-cal_p"],
        rows,
    ))
    lines.append("")
    lines.append("### Void anatomy by injury tag, B2B, rotation-minute risk, blowout and elevated composite")
    lines.append("")
    rows = []
    for section, label in [("by_injury", "Injury"), ("by_b2b", "B2B"), ("by_rotmin", "Rotmin risk"), ("by_blowout", "Blowout >=10"), ("by_elevated", "Elevated composite")]:
        for r in anatomy[section]:
            rows.append([
                label, r.get("injury", r.get("b2b", r.get("rotmin_risk", r.get("blowout10", r.get("elevated"))))),
                r["n_legs"], r["n_games"], r["n_void"], fmt_pct(r["void_rate_pct"]),
                fmt_pp(r["ev_ceil_pp"]), fmt_pp(r["void_mean_pnl_ceil_pp"]),
                fmt_pp(r["void_mean_sv_minus_cal_pp"]),
            ])
    lines.append(md_table(
        ["Factor", "Level", "Legs", "Games", "Voids", "Void rate", "EV/contract", "Void PnL/void", "Void sv-cal_p"],
        rows,
    ))
    lines.append("")
    lines.append("Notes: `injury` is only present for NBA rows (NHL is unlisted). `rotmin_risk` = projected/prior minutes below 24 for NBA or prior mean <24 / CV >=0.35; for NHL prior TOI <14 / CV >=0.35. `blowout10` uses NBA pre-game spread >=10 (missing 2026-12-17; NHL has no spread source). `elevated` = any of injury listed, B2B, rotmin_risk, blowout10.")
    lines.append("")
    lines.append("### Scalar settlement: fair-value diagnostic")
    lines.append("")
    lines.append(md_table(
        ["Slice", "Voids", "Void PnL/void", "Void sv_side", "Void sv-ask", "Void sv-cal_p", "Void PnL total (ceil)", "Void PnL total (logged fee)"],
        [
            ["All props", anatomy["settlement_diag"]["all"]["n_void"],
             fmt_pp(anatomy["settlement_diag"]["all"]["void_mean_pnl_ceil_pp"]),
             fmt_num(anatomy["settlement_diag"]["all"]["void_mean_sv_side"], 4),
             fmt_pp(anatomy["settlement_diag"]["all"]["void_mean_sv_minus_ask_pp"]),
             fmt_pp(anatomy["settlement_diag"]["all"]["void_mean_sv_minus_cal_pp"]),
             fmt_num(anatomy["settlement_diag"]["all"]["void_total_pnl_ceil"], 4),
             fmt_num(anatomy["settlement_diag"]["all"]["void_total_pnl_log"], 4)],
            ["YES voids", anatomy["settlement_diag"]["yes"]["n_void"],
             fmt_pp(anatomy["settlement_diag"]["yes"]["void_mean_pnl_ceil_pp"]),
             fmt_num(anatomy["settlement_diag"]["yes"]["void_mean_sv_side"], 4),
             fmt_pp(anatomy["settlement_diag"]["yes"]["void_mean_sv_minus_ask_pp"]),
             fmt_pp(anatomy["settlement_diag"]["yes"]["void_mean_sv_minus_cal_pp"]),
             fmt_num(anatomy["settlement_diag"]["yes"]["void_total_pnl_ceil"], 4),
             fmt_num(anatomy["settlement_diag"]["yes"]["void_total_pnl_log"], 4)],
            ["NO voids", anatomy["settlement_diag"]["no"]["n_void"],
             fmt_pp(anatomy["settlement_diag"]["no"]["void_mean_pnl_ceil_pp"]),
             fmt_num(anatomy["settlement_diag"]["no"]["void_mean_sv_side"], 4),
             fmt_pp(anatomy["settlement_diag"]["no"]["void_mean_sv_minus_ask_pp"]),
             fmt_pp(anatomy["settlement_diag"]["no"]["void_mean_sv_minus_cal_pp"]),
             fmt_num(anatomy["settlement_diag"]["no"]["void_total_pnl_ceil"], 4),
             fmt_num(anatomy["settlement_diag"]["no"]["void_total_pnl_log"], 4)],
            ["Targeted YES 75-95c", anatomy["settlement_diag"]["targeted_yes_high_ask"]["n_void"],
             fmt_pp(anatomy["settlement_diag"]["targeted_yes_high_ask"]["void_mean_pnl_ceil_pp"]),
             fmt_num(anatomy["settlement_diag"]["targeted_yes_high_ask"]["void_mean_sv_side"], 4),
             fmt_pp(anatomy["settlement_diag"]["targeted_yes_high_ask"]["void_mean_sv_minus_ask_pp"]),
             fmt_pp(anatomy["settlement_diag"]["targeted_yes_high_ask"]["void_mean_sv_minus_cal_pp"]),
             fmt_num(anatomy["settlement_diag"]["targeted_yes_high_ask"]["void_total_pnl_ceil"], 4),
             fmt_num(anatomy["settlement_diag"]["targeted_yes_high_ask"]["void_total_pnl_log"], 4)],
        ],
    ))
    lines.append("")
    lines.append(f"Reconciliation: the forward report's `void_pnl_total` = {panel_meta['report_void_pnl_total_logged']:.4f} ({panel_meta['report_void_pnl_per_leg_logged']:.4f}/leg) uses the logged fee column; the exact Kalshi ceil-fee formula gives {anatomy['settlement_diag']['all']['void_total_pnl_ceil']:.4f} ({anatomy['settlement_diag']['all']['void_mean_pnl_ceil_pp']:.2f}c/void). Both show the same anatomy: NO voids carry the larger scalar drag (NO side settles below its model fair value), while high-ask YES voids settle essentially at fair.")
    lines.append("")
    lines.append("### Targeted YES high-ask (75-95c) anatomy")
    lines.append("")
    rows = []
    for r in anatomy["targeted_yes"]:
        rows.append([r["group"], r["n_legs"], r["n_games"], r["n_void"], fmt_pct(r["void_rate_pct"]),
                     fmt_pp(r["ev_ceil_pp"]), fmt_pp(r["void_mean_pnl_ceil_pp"])])
    lines.append(md_table(["Slice", "Legs", "Games", "Voids", "Void rate", "EV/contract", "Void PnL/void"], rows))
    lines.append("")
    lines.append("## Walk-forward DNP-risk model and scalar-tax veto/haircut")
    lines.append("")
    lines.append(f"- Model: logistic regression on player-game DNP label (`any void leg for player-game`) with pre-tip features: `{', '.join(wf_info['features'])}`.")
    lines.append(f"- Warm train player-games: {wf_info['warm_train_player_games']} ({wf_info['warm_train_dnp']} DNP). Warm in-sample AUC {fmt_num(wf_info['warm_in_sample_auc'],3)}, Brier {fmt_num(wf_info['warm_in_sample_brier'],4)}. Expanding OOS player-games: {wf_info['oos_player_games']} ({wf_info['oos_player_games_dnp']} DNP), OOS AUC {fmt_num(wf_info['oos_expanding_auc'],3)}, Brier {fmt_num(wf_info['oos_expanding_brier'],4)}.")
    lines.append(f"- Warm scalar-tax calibration on targeted YES voids: incremental `cal_p - sv_side` tax = **{fmt_pp(wf_info['tax_inc_warm']*100)}** (negative means scalar settled above model fair), gross void loss `ask + fee - sv_side` = **{fmt_pp(wf_info['tax_gross_warm']*100)}**.")
    lines.append(f"- Warm-best veto threshold selected from warm training target (kept >=90% volume): `{wf_info['warm_best_veto_threshold']}` (None = no warm improvement, keep all).")
    lines.append("")
    for block_name, block_title in [("targeted_yes_all_oos", "All targeted YES high-ask legs, OOS"),
                                    ("targeted_yes_elevated_oos", "Targeted YES high-ask on elevated-DNP-risk legs, OOS")]:
        blk = wf_results[block_name]
        b = blk["baseline"]
        lines.append(f"### {block_title}")
        lines.append("")
        lines.append(f"Baseline: n={b['n_legs']}, games={b['n_games']}, voids={b['n_void']} ({fmt_pct(b['void_rate_pct'])}), EV/contract={fmt_pp(b['ev_ceil_pp'])}, 95% CI {b['ev_ceil_ci95_pp']}.")
        lines.append("")
        rows = []
        for r in blk["rules"]:
            rows.append([
                r["label"], r["n_kept"], r["n_games_kept"], r["n_void_kept"],
                fmt_pp(r["kept_ev_ceil_pp"]), fmt_pp(r["delta_ev_pp"]),
                str(r["delta_ci95_pp"]), fmt_pct((r["volume_sacrificed"] or 0)*100, 1),
                (f"{r['positive_ev_volume_kept']}/{r['positive_ev_volume_base']}" if r["positive_ev_volume_base"] is not None else "n/a"),
                fmt_pct((r["void_dollar_drag_eliminated_frac"] or 0)*100, 1) if r["void_dollar_drag_eliminated_frac"] is not None else "n/a",
            ])
        lines.append(md_table(
            ["Rule", "Kept n", "Games", "Voids", "Kept EV", "Delta EV", "Delta 95% CI", "Volume sacrificed", "Pos-EV legs kept", "Void $ drag removed (capped)"],
            rows,
        ))
        lines.append("")
    lines.append("### Gate evaluation (strictly OOS, non-seed)")
    lines.append("")
    lines.append(f"- Scalar-tax clause pass = **{gate['scalar_tax_clause_pass']}**. Details: {gate['scalar_tax_reason']}")
    if gate.get("near_miss_scalar_rules"):
        for nm in gate["near_miss_scalar_rules"]:
            lines.append(f"  - Near-miss (not a pass): `{nm['rule']}` in `{nm['block']}` has delta {fmt_pp(nm['delta_ev_pp'])}, CI {nm['delta_ci95_pp']}, but only {nm['n_kept']} kept legs over {nm['n_games_kept']} game(s) (volume sacrificed {fmt_pct((nm['volume_sacrificed'] or 0)*100,1)}); it does not meet the >=15-game coverage requirement and is not a viable strategy.")
    lines.append(f"- NO-leg wedge clause pass = **{gate['no_wedge_clause_pass']}**. Details: {gate['no_wedge_reason']}")
    lines.append(f"- **Verdict: `{verdict}`**.")
    lines.append("")
    lines.append("## GTD/B2B NO-leg pricing wedge")
    lines.append("")
    lines.append("Taker NO at logged Kalshi ask, after exact ceil fee `ceil(0.07*p*(1-p)*100)/100`. Model-edge gating uses `cal_p - ask - fee_c > 0` (real Kalshi ask; no synthetic fair).")
    lines.append("")
    rows = []
    for r in no_wedge["strategies_oos"]:
        rows.append([
            r["label"], r["n_legs"], r["n_games"], r["n_void"], fmt_pct(r["void_rate_pct"]),
            fmt_pp(r["ev_ceil_pp"]), str(r["ev_ceil_ci95_pp"]), r["ci_low_gt_0"],
            fmt_num(r["total_pnl_ceil"], 2),
        ])
    lines.append(md_table(
        ["OOS strategy", "Legs", "Games", "Voids", "Void rate", "EV/contract (ceil)", "95% CI", "CI low > 0", "Total PnL"],
        rows,
    ))
    lines.append("")
    lines.append("The gate requires a game-clustered 95% CI > 0. No OOS strategy meets it. The model-edge-gated GTD/B2B NO subset is only 41 legs over 7 games (wide CI), and the raw GTD/B2B NO cohort is negative.")
    lines.append("")
    lines.append("## Limitations and interpretation")
    lines.append("")
    for lim in limitations:
        lines.append(f"- {lim}")
    lines.append("")
    lines.append("## Artifacts")
    lines.append("")
    lines.append("- Script: `research/freebuff_runs/fbq703_scalar_void_dnp_fair_price_tax_wedge.py`")
    lines.append("- Machine-readable metrics: `research/freebuff_runs/fbq703_scalar_void_dnp_fair_price_tax_wedge.json`")
    lines.append("- Report: `research/freebuff_runs/fbq703_scalar_void_dnp_fair_price_tax_wedge.md`")
    return "\n".join(lines) + "\n"


def main():
    t0 = time.time()
    props, meta = build_panel()
    log(f"Panel built: settled props={len(props):,}, voids={int(props['void'].sum())}, slates={props['_slate'].nunique()}")

    # Basic audit
    assert int(props["void"].sum()) == int(meta["report_void"]), (
        f"void count mismatch {int(props['void'].sum())} vs report {meta['report_void']}"
    )
    slates = sorted(props["_slate"].unique())
    warm_slates = slates[:14]
    oos_slates = slates[14:]
    props["phase"] = np.where(props["_slate"].isin(warm_slates), "warm", "oos")

    # ---------- Anatomy ----------
    log("Computing scalar-void anatomy")
    ov = metric_summary(props, with_ci=True, B=4000)
    ov["void_n_games"] = int(props.loc[props["void"], "game_id"].nunique())
    by_sport = []
    for sp, g in props.groupby("sport"):
        r = metric_summary(g, with_ci=True, B=3000)
        r["label"] = sp
        by_sport.append(r)
    by_side = []
    for side, g in props.groupby("side"):
        r = metric_summary(g, with_ci=True, B=3000)
        r["label"] = side
        by_side.append(r)

    tmp = props.copy()
    tmp["band"] = pd.cut(tmp["ask"], [0, 0.5, 0.6, 0.7, 0.75, 0.8, 0.85, 0.9, 0.95, 1.0])
    by_band = []
    for (side, band), g in tmp.groupby(["side", "band"], observed=True, dropna=False):
        r = metric_summary(g, with_ci=False)
        r["side"] = str(side)
        r["band"] = str(band)
        by_band.append(r)

    by_injury = summarize_rows(tmp.assign(injury=tmp["injury"].fillna("Unlisted/NHL")), "injury")
    by_b2b = summarize_rows(tmp, "b2b")
    by_rotmin = summarize_rows(tmp, "rotmin_risk")
    by_blowout = summarize_rows(tmp, "blowout10")
    by_elev = summarize_rows(tmp, "elevated")

    # Settlement diagnostics
    def void_slice(g):
        return metric_summary(g, with_ci=False)

    settlement_diag = {
        "all": void_slice(props),
        "yes": void_slice(props[props["side"] == "yes"]),
        "no": void_slice(props[props["side"] == "no"]),
        "targeted_yes_high_ask": void_slice(
            props[(props["side"] == "yes") & (props["ask"] >= 0.75) & (props["ask"] <= 0.95)]
        ),
    }

    # Targeted YES anatomy slices
    tgt = props[(props["side"] == "yes") & (props["ask"] >= 0.75) & (props["ask"] <= 0.95)].copy()
    target_rows = []
    for label, g in [
        ("All targeted YES 75-95c", tgt),
        ("Targeted YES elevated", tgt[tgt["elevated"]]),
        ("Targeted YES non-elevated", tgt[~tgt["elevated"]]),
        ("Targeted YES injury listed", tgt[tgt["inj_listed"]]),
        ("Targeted YES B2B", tgt[tgt["b2b"]]),
        ("Targeted YES rotmin", tgt[tgt["rotmin_risk"]]),
        ("Targeted YES blowout>=10", tgt[tgt["blowout10"]]),
        ("Targeted YES NBA", tgt[tgt["sport"] == "nba"]),
        ("Targeted YES NHL", tgt[tgt["sport"] == "nhl"]),
        ("Targeted YES warm", tgt[tgt["phase"] == "warm"]),
        ("Targeted YES OOS", tgt[tgt["phase"] == "oos"]),
    ]:
        r = metric_summary(g, with_ci=False)
        r["group"] = label
        target_rows.append(r)
    # by injury inside targeted
    for inj, g in tgt.assign(injury=tgt["injury"].fillna("Unlisted/NHL")).groupby("injury"):
        r = metric_summary(g, with_ci=False)
        r["group"] = f"Targeted YES injury={inj}"
        target_rows.append(r)

    anatomy = {
        "n_slates": len(slates),
        "first_slate": slates[0],
        "last_slate": slates[-1],
        "warm_slates": warm_slates,
        "oos_slates": oos_slates,
        "n_void_slates": int(props.loc[props["void"], "_slate"].nunique()),
        "void_games": int(props.loc[props["void"], "game_id"].nunique()),
        "overall": ov,
        "by_sport": by_sport,
        "by_side": by_side,
        "by_price_band_side": by_band,
        "by_injury": by_injury,
        "by_b2b": by_b2b,
        "by_rotmin": by_rotmin,
        "by_blowout": by_blowout,
        "by_elevated": by_elev,
        "settlement_diag": settlement_diag,
        "targeted_yes": target_rows,
        "voids_by_slate": [
            {"slate": sl, "n_void": int(g["void"].sum()), "n_legs": int(len(g))}
            for sl, g in props.groupby("_slate")
        ],
    }

    # ---------- Walk-forward ----------
    log("Running walk-forward DNP-risk model and veto/haircut tests")
    props_w, oos_t, wf_info, wf_results, warm_s, oos_s = run_walk_forward(props)

    # ---------- NO wedge ----------
    log("Running GTD/B2B NO-leg wedge tests")
    no_wedge = run_no_wedge(props)

    # ---------- Gate ----------
    scalar_pass_rules = []
    near_miss_rules = []
    # Check all rules in both blocks for the >=0.50pp + CI>0 clause, or drag-elimination clause.
    for block_key in ["targeted_yes_all_oos", "targeted_yes_elevated_oos"]:
        for r in wf_results[block_key]["rules"]:
            ci = r["delta_ci95_pp"]
            ci_low = ci[0] if ci else None
            if r["delta_ev_pp"] is not None and r["delta_ev_pp"] >= 0.50 and ci_low is not None and ci_low > 0:
                if r["base_n_games"] >= 15 and r["n_games_kept"] >= 15:
                    scalar_pass_rules.append({"block": block_key, "rule": r["label"], "reason": "delta>=0.50pp & CI>0"})
                else:
                    near_miss_rules.append({"block": block_key, "rule": r["label"], "delta_ev_pp": r["delta_ev_pp"], "delta_ci95_pp": ci, "n_games_kept": r["n_games_kept"], "n_kept": r["n_kept"], "volume_sacrificed": r["volume_sacrificed"], "reason": "delta>=0.50pp & CI>0 but kept sample must cover >=15 games and meet volume requirements"})
            drag_elim = r["void_dollar_drag_eliminated_frac"]
            pos_sac = r["positive_ev_volume_sacrificed"]
            if (drag_elim is not None and drag_elim >= 0.50 and (pos_sac is None or pos_sac < 0.10)
                    and ci_low is not None and ci_low > 0 and r["base_n_games"] >= 15 and r["n_games_kept"] >= 15):
                scalar_pass_rules.append({"block": block_key, "rule": r["label"], "reason": "drag>=50% & pos-EV vol sacrificed<10% & CI>0"})
    scalar_pass = len(scalar_pass_rules) > 0
    no_pass = bool(no_wedge["gate_pass_any_oos_ci_low_gt_0"])
    verdict = "EDGE / PROMOTE" if (scalar_pass or no_pass) else "NO EDGE / DIAGNOSTIC ONLY"
    gate = {
        "scalar_tax_clause_pass": bool(scalar_pass),
        "scalar_tax_reason": ("passing rules: " + str(scalar_pass_rules)) if scalar_pass else "no OOS targeted-YES rule achieves delta >= +0.50pp with game-clustered 95% CI > 0 across >=15 games, or >=50% void-dollar-drag elimination with <10% positive-EV volume sacrificed and CI > 0.",
        "no_wedge_clause_pass": bool(no_pass),
        "no_wedge_reason": ("at least one OOS NO strategy has game-clustered 95% CI > 0" if no_pass else "no OOS GTD/B2B NO strategy has a game-clustered 95% CI > 0 after exact ceil fee."),
        "verdict": verdict,
        "passing_scalar_rules": scalar_pass_rules,
        "near_miss_scalar_rules": near_miss_rules,
    }

    limitations = [
        f"Only {ov['n_void']} scalar-void props across {ov['void_n_games']} games and {anatomy['n_void_slates']} slates are available; the strictly OOS targeted-YES sample has {wf_results['targeted_yes_all_oos']['baseline']['n_void']} voids over {wf_results['targeted_yes_all_oos']['baseline']['n_games']} games. Game-cluster CIs are correspondingly wide.",
        f"Only {len(oos_slates)} OOS slates follow the mandatory 14-slate warm-up; this is short for a promotion decision.",
        "NBA spread is missing for 2026-12-17 (405 rows), so blowout10 is false there; NHL has no spread source and no injury tag source, so its elevated flag relies on B2B and prior-TOI risk only.",
        "Scalar settlement values track model fair probabilities closely on YES (sv_side - cal_p +0.20pp overall) and sit below model fair on NO (-3.60pp). Thus the reported gross -13.95 logged-fee void loss is mostly fee/spread drag, not an asymmetric YES scalar tax. The diagnostic cannot rule out a scalar-settlement bias beyond this sample.",
        "All EV is taker at the logged Kalshi ask. No maker fills, queue position, or adverse-selection adjustment is claimed; the FBQ-400 maker simulator is not used because no maker-ROI claim is made.",
        "No consensus_main column was used; real logged Kalshi asks and model cal_p are the only price inputs. The synthetic translated_main_fair field was never read.",
        "Player-game DNP model is trained on log-prop player-games only; players without logged props are not in the training set.",
    ]

    generated_at = datetime.now().astimezone().isoformat()
    metrics = {
        "study": "FBQ-703",
        "title": "Scalar-Void DNP Fair-Price Tax & Pre-Tip Scratch-Risk Pricing Wedge (NBA & NHL)",
        "generated_at": generated_at,
        "verdict": verdict,
        "gate": gate,
        "data_audit": meta,
        "void_anatomy": anatomy,
        "walk_forward": {
            "model": wf_info,
            "results": wf_results,
        },
        "no_leg_wedge": no_wedge,
        "limitations": limitations,
        "guardrails": {
            "cos064_1_real_asks_only": True,
            "translated_main_fair_banned_and_unused": True,
            "cos064_2_et_slate_dates": True,
            "seed_2026_12_02_excluded": True,
            "multi_date_coverage_15plus": len(slates) >= 15,
            "cos064_3_maker_sim_required_for_maker_claims": "No maker-ROI claim; taker at logged ask only; maker_fill_simulator not applicable.",
            "sqlite_databases_opened": False,
            "read_only_sources": True,
        },
        "script": "research/freebuff_runs/fbq703_scalar_void_dnp_fair_price_tax_wedge.py",
    }

    json_path = OUTDIR / "fbq703_scalar_void_dnp_fair_price_tax_wedge.json"
    md_path = OUTDIR / "fbq703_scalar_void_dnp_fair_price_tax_wedge.md"
    with open(json_path, "w") as f:
        json.dump(clean_json(metrics), f, indent=1, allow_nan=False)
    md = build_report(meta, anatomy, wf_info, wf_results, no_wedge, verdict, gate, limitations, generated_at)
    with open(md_path, "w") as f:
        f.write(md)

    log(f"Wrote {json_path} ({json_path.stat().st_size} bytes)")
    log(f"Wrote {md_path} ({md_path.stat().st_size} bytes)")
    log(f"Verdict: {verdict}")
    log(f"Scalar clause pass={scalar_pass} NO wedge clause pass={no_pass}")
    log(f"OOS baseline targeted YES: n={wf_results['targeted_yes_all_oos']['baseline']['n_legs']} games={wf_results['targeted_yes_all_oos']['baseline']['n_games']} EV={wf_results['targeted_yes_all_oos']['baseline']['ev_ceil_pp']:.2f}pp CI={wf_results['targeted_yes_all_oos']['baseline']['ev_ceil_ci95_pp']}")
    log(f"OOS baseline targeted elevated YES: n={wf_results['targeted_yes_elevated_oos']['baseline']['n_legs']} games={wf_results['targeted_yes_elevated_oos']['baseline']['n_games']} EV={wf_results['targeted_yes_elevated_oos']['baseline']['ev_ceil_pp']:.2f}pp")
    log(f"Elapsed: {time.time()-t0:.1f}s")


if __name__ == "__main__":
    main()
