#!/usr/bin/env python3
"""FBQ-AC1228-7: winner's curse on the marginal max-gap leg in Kalshi combos."""
from __future__ import annotations

import collections
import datetime as dt
import json
import math
import re
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm

BASE = Path("/workspace/master-betting")
OUT_DIR = BASE / "research/freebuff_runs"
COMBOS = BASE / "data/real_kalshi_combos.jsonl"
HIST = BASE / "research/compute_lanes_gb175/inputs/fs_parlay_legs.parquet"
F3 = BASE / "research/freebuff_runs/fbq880_work/f3_panel.parquet"
PRED_DIR = BASE / "data/predictions"
OUT_JSON = OUT_DIR / "fbq-ac1228-7_marginal_leg_winners_curse.json"
OUT_MD = OUT_DIR / "fbq-ac1228-7_marginal_leg_winners_curse.md"

FEE_RATE = 0.07
B = 2000
MIN_DATE = "2026-11-10"
MAX_DATE = "2026-12-27"
HOLDOUT_START = "2026-12-28"
MONTHS = {
    "JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6,
    "JUL": 7, "AUG": 8, "SEP": 9, "OCT": 10, "NOV": 11, "DEC": 12,
}


def safe_float(x):
    try:
        if x is None:
            return None
        v = float(x)
        if math.isnan(v) or math.isinf(v):
            return None
        return v
    except Exception:
        return None


def safe_bool(x):
    if x is None:
        return None
    if isinstance(x, bool):
        return x
    if str(x).strip().lower() in ("true", "1", "yes"):
        return True
    if str(x).strip().lower() in ("false", "0", "no"):
        return False
    return None


def jclean(x):
    if isinstance(x, dict):
        return {str(k): jclean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [jclean(v) for v in x]
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.floating,)):
        v = float(x)
        return None if (math.isnan(v) or math.isinf(v)) else v
    if isinstance(x, float):
        return None if (math.isnan(x) or math.isinf(x)) else x
    if isinstance(x, (np.bool_,)):
        return bool(x)
    return x


def taker_fee_exact(p):
    p = np.asarray(p, dtype=float)
    return np.ceil(FEE_RATE * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def combo_fee_recorded(p):
    p = np.asarray(p, dtype=float)
    return FEE_RATE * p * (1.0 - p)


def ticker_date(t):
    m = re.search(r"-26([A-Z]{3})(\d{2})", str(t or ""))
    if not m:
        return None
    try:
        return f"2026-{MONTHS[m.group(1)]:02d}-{int(m.group(2)):02d}"
    except Exception:
        return None


def game_key_from_ticker(t):
    parts = str(t or "").split("-")
    if len(parts) >= 2 and re.match(r"^26[A-Z]{3}\d{2}", parts[1]):
        return parts[1]
    return None


def sport_from_series(series):
    s = str(series or "").upper()
    for pref, name in (("KXNBA", "nba"), ("KXNFL", "nfl"), ("KXNHL", "nhl"),
                       ("KXNCAAB", "ncaab"), ("KXNCAAF", "ncaaf")):
        if s.startswith(pref):
            return name
    return "other"


def hit_from_grade(gl):
    out = str(gl.get("outcome") or gl.get("result") or "").strip().lower()
    if out in ("hit", "yes", "win", "won", "1", "true"):
        return 1
    if out in ("miss", "no", "loss", "lost", "0", "false"):
        return 0
    return None


def extract_ask_placement(leg, grade=None):
    for k in ("side_ask", "ask_at_place", "ask", "yes_ask", "no_ask", "live_ask"):
        v = safe_float(leg.get(k))
        if v is not None:
            return v
    if grade:
        return safe_float(grade.get("side_ask"))
    return None


def extract_model_p(leg, grade=None):
    v = safe_float(leg.get("model_p"))
    if v is not None:
        return v
    if grade:
        return safe_float(grade.get("model_p"))
    return None


def latest_grade(rs):
    good = [r for r in rs if r.get("graded_complete") is True and r.get("ticket_won") is not None]
    cand = good if good else rs
    return sorted(enumerate(cand), key=lambda x: (str(x[1].get("graded_at") or ""), x[0]))[-1][1]


def latest_placement(rs):
    return sorted(enumerate(rs), key=lambda x: (str(x[1].get("ts_pt") or x[1].get("placed_at") or ""), x[0]))[-1][1]


def read_combo_index():
    rows = [json.loads(line) for line in open(COMBOS) if line.strip()]
    grades = collections.defaultdict(list)
    places = collections.defaultdict(list)
    for r in rows:
        tid = str(r.get("ticker") or r.get("market_ticker") or "")
        if not tid:
            continue
        if r.get("row_type") == "leg_grades":
            grades[tid].append(r)
        elif isinstance(r.get("legs"), list) and r["legs"] and isinstance(r["legs"][0], dict):
            places[tid].append(r)
    latest_g = {tid: latest_grade(rs) for tid, rs in grades.items()}
    latest_p = {tid: latest_placement(rs) for tid, rs in places.items()}
    return rows, latest_g, latest_p, places


def make_graded_rows(latest_g):
    rows = []
    ticket_meta = []
    for tid, rg in latest_g.items():
        gls = rg.get("legs") or []
        dates = [ticker_date(gl.get("market_ticker")) for gl in gls]
        dates = [d for d in dates if d]
        if not dates:
            continue
        date = collections.Counter(dates).most_common(1)[0][0]
        if date < MIN_DATE or date > MAX_DATE:
            continue
        ticket_meta.append({"ticket": tid, "date": date, "n_legs_total": len(gls),
                            "won": rg.get("ticket_won"), "tag": rg.get("tag"),
                            "graded_at": rg.get("graded_at"), "placement": False})
        for gl in gls:
            hit = hit_from_grade(gl)
            if hit is None:
                continue
            mt = gl.get("market_ticker") or gl.get("ticker")
            series = gl.get("series") or str(mt or "").split("-")[0]
            ask = safe_float(gl.get("side_ask"))
            mp = safe_float(gl.get("model_p"))
            rows.append({
                "ticket": tid, "date": date, "market_ticker": mt,
                "side": str(gl.get("side") or "").lower(),
                "series": series,
                "sport": str(gl.get("sport") or sport_from_series(series)).lower(),
                "game_key": game_key_from_ticker(mt),
                "hit": hit, "ask": ask, "model_p": mp,
                "source": "leg_grades",
            })
    return pd.DataFrame(rows), ticket_meta


def make_build_order_rows(latest_g, latest_p):
    rows = []
    tickets = []
    for tid, rp in latest_p.items():
        rg = latest_g.get(tid)
        if rg is None:
            continue
        d0 = None
        for k in ("slate_date", "ts_pt", "placed_at"):
            if rp.get(k):
                d0 = str(rp.get(k))[:10]
                break
        if not d0:
            for gl in rg.get("legs") or []:
                d0 = ticker_date(gl.get("market_ticker"))
                if d0:
                    break
        if not d0 or d0 < MIN_DATE or d0 > MAX_DATE:
            continue
        gmap = {}
        for gl in rg.get("legs") or []:
            gmap[(gl.get("market_ticker") or gl.get("ticker"), str(gl.get("side") or "").lower())] = gl
        legs = rp.get("legs") or []
        n_placed = len(legs)
        p_rows = []
        for pos, l in enumerate(legs):
            mt = l.get("ticker") or l.get("market_ticker")
            sd = str(l.get("side") or "").lower()
            gl = gmap.get((mt, sd))
            if gl is None:
                continue
            hit = hit_from_grade(gl)
            if hit is None:
                continue
            series = l.get("series") or gl.get("series") or str(mt or "").split("-")[0]
            ask_p = extract_ask_placement(l, gl)
            mp = extract_model_p(l, gl)
            game_key = l.get("game_key") or game_key_from_ticker(mt)
            p_rows.append({
                "ticket": tid, "date": d0, "market_ticker": mt,
                "side": sd, "series": series,
                "sport": str(l.get("sport") or gl.get("sport") or sport_from_series(series)).lower(),
                "game_key": game_key, "hit": hit,
                "ask": ask_p, "model_p": mp,
                "pos": pos, "n_placed": n_placed,
                "protected": bool(l.get("protected")) if l.get("protected") is not None else ("PROT" in str(series).upper()),
                "player": l.get("player") or l.get("name"),
                "player_key": l.get("player_key"),
                "injury_status": l.get("injury_status"),
                "floor_strike": safe_float(l.get("floor_strike")),
                "leg_type": l.get("leg_type"), "kind": l.get("kind"),
                "source": "placement",
            })
        if not p_rows:
            continue
        tickets.append({"ticket": tid, "date": d0, "tag": rp.get("tag"),
                        "target_multiple": rp.get("target_multiple"),
                        "n_placed": n_placed, "won": rg.get("ticket_won"),
                        "placed_at": rp.get("ts_pt") or rp.get("placed_at")})
        rows.extend(p_rows)
    return pd.DataFrame(rows), tickets


def add_gap_ranks(df, ticket_col="ticket"):
    df = df.copy()
    df["gap"] = df["model_p"] - df["ask"]
    df["delta_hit_ask"] = df["hit"] - df["ask"]
    df["delta_hit_model"] = df["hit"] - df["model_p"]
    df["rk"] = (df.sort_values([ticket_col, "gap"], ascending=[True, False], kind="mergesort")
                  .groupby(ticket_col).cumcount() + 1)
    df["n_elig"] = df.groupby(ticket_col)["hit"].transform("size")
    return df


def boot_p(arr, obs):
    arr = np.asarray(arr, dtype=float)
    arr = arr[np.isfinite(arr)]
    if len(arr) == 0:
        return None
    obs = float(obs)
    if abs(obs) < 1e-15 and np.allclose(arr, 0.0):
        return 1.0
    cen = arr - obs
    p_hi = (1.0 + float(np.sum(cen >= abs(obs)))) / (len(cen) + 1.0)
    p_lo = (1.0 + float(np.sum(cen <= -abs(obs)))) / (len(cen) + 1.0)
    return float(min(1.0, 2.0 * min(p_hi, p_lo)))


def cluster_boot_diff(df, cluster_col, group_col, val_col, b=B, seed=12287):
    x = df[[cluster_col, group_col, val_col]].dropna().copy()
    x[group_col] = x[group_col].astype(bool)
    agg = x.groupby([cluster_col, group_col])[val_col].agg(["sum", "count"]).unstack(fill_value=0)
    clusters = agg.index.to_numpy()
    ncl = len(clusters)
    if ncl == 0:
        return None
    sum_t = agg[("sum", True)].to_numpy(dtype=float) if ("sum", True) in agg.columns else np.zeros(ncl)
    cnt_t = agg[("count", True)].to_numpy(dtype=float) if ("count", True) in agg.columns else np.zeros(ncl)
    sum_r = agg[("sum", False)].to_numpy(dtype=float) if ("sum", False) in agg.columns else np.zeros(ncl)
    cnt_r = agg[("count", False)].to_numpy(dtype=float) if ("count", False) in agg.columns else np.zeros(ncl)
    obs_t = sum_t.sum() / cnt_t.sum() if cnt_t.sum() else np.nan
    obs_r = sum_r.sum() / cnt_r.sum() if cnt_r.sum() else np.nan
    obs = obs_t - obs_r
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, ncl, size=(b, ncl))
    bt = (sum_t[idx].sum(axis=1), cnt_t[idx].sum(axis=1))
    br = (sum_r[idx].sum(axis=1), cnt_r[idx].sum(axis=1))
    mt = np.divide(bt[0], bt[1], out=np.full(b, np.nan), where=bt[1] > 0)
    mr = np.divide(br[0], br[1], out=np.full(b, np.nan), where=br[1] > 0)
    bd = mt - mr
    valid = np.isfinite(bd)
    bd = bd[valid]
    p = boot_p(bd, obs) if len(bd) else None
    return {
        "group_mean": obs_t, "rest_mean": obs_r, "diff": obs,
        "group_ci95": [float(np.percentile(mt, 2.5)), float(np.percentile(mt, 97.5))],
        "rest_ci95": [float(np.percentile(mr, 2.5)), float(np.percentile(mr, 97.5))],
        "diff_ci95": [float(np.percentile(bd, 2.5)), float(np.percentile(bd, 97.5))],
        "p_diff": p, "n_clusters": int(ncl),
    }


def boot_mean_ci(df, cluster_col, val_col, b=B, seed=12287):
    x = df[[cluster_col, val_col]].dropna()
    agg = x.groupby(cluster_col)[val_col].agg(["sum", "count"])
    s = agg["sum"].to_numpy(float)
    n = agg["count"].to_numpy(float)
    obs = s.sum() / n.sum() if n.sum() else np.nan
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(s), size=(b, len(s)))
    bs = s[idx].sum(axis=1) / np.maximum(n[idx].sum(axis=1), 1)
    return {"mean": float(obs), "ci95": [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))],
            "n_clusters": int(len(s))}


def task1(rows, meta, build_rows, build_meta):
    out = {}
    g = pd.DataFrame(rows)
    g = g[g.model_p.notna() & g.ask.notna() & g.hit.notna()].copy()
    g = add_gap_ranks(g)
    g["is_top_gap"] = g.rk == 1
    g["is_rest"] = g.rk > 1
    g2 = g[g.n_elig >= 2].copy()
    out["coverage_all_graded"] = {
        "graded_tickets_since_nov10_through_dec27": len(meta),
        "graded_ticket_dates": int(pd.Series([m["date"] for m in meta]).nunique()),
        "eligible_tickets_ge2_legs": int(g2.ticket.nunique()),
        "eligible_legs": int(len(g2)),
        "eligible_dates": int(g2.date.nunique()),
        "date_min": str(g2.date.min()) if len(g2) else None,
        "date_max": str(g2.date.max()) if len(g2) else None,
        "note": "latest complete leg_grades; exclude 2026-12-28+; grade order is not build order",
    }
    top = g2[g2.is_top_gap]
    rest = g2[g2.is_rest]
    comp = {
        "top_gap": {
            "n_legs": int(len(top)), "n_tickets": int(top.ticket.nunique()),
            "hit": float(top.hit.mean()), "ask": float(top.ask.mean()),
            "model_p": float(top.model_p.mean()), "gap": float(top.gap.mean()),
            "delta_hit_ask": float((top.hit - top.ask).mean()),
            "delta_hit_model": float((top.hit - top.model_p).mean()),
            "brier_model": float(((top.model_p - top.hit) ** 2).mean()),
            "brier_ask": float(((top.ask - top.hit) ** 2).mean()),
        },
        "rest": {
            "n_legs": int(len(rest)),
            "hit": float(rest.hit.mean()), "ask": float(rest.ask.mean()),
            "model_p": float(rest.model_p.mean()), "gap": float(rest.gap.mean()),
            "delta_hit_ask": float((rest.hit - rest.ask).mean()),
            "delta_hit_model": float((rest.hit - rest.model_p).mean()),
            "brier_model": float(((rest.model_p - rest.hit) ** 2).mean()),
            "brier_ask": float(((rest.ask - rest.hit) ** 2).mean()),
        },
    }
    # bootstrap: ticket, game, date clusters
    boot = {}
    for cl in ("ticket", "game_key", "date"):
        if cl == "game_key":
            g2c = g2.dropna(subset=["game_key"])
        else:
            g2c = g2
        boot[cl] = {
            "hit_ask": cluster_boot_diff(g2c, cl, "is_top_gap", "delta_hit_ask", B, seed=12287),
            "hit_model": cluster_boot_diff(g2c, cl, "is_top_gap", "delta_hit_model", B, seed=12288),
        }
    # rank profile
    rank_profile = []
    for r in list(range(1, 11)) + ["rest"]:
        x = g2[g2.rk == r] if r != "rest" else rest
        if len(x) == 0:
            continue
        rank_profile.append({
            "rank": r, "n_legs": int(len(x)),
            "hit": float(x.hit.mean()), "ask": float(x.ask.mean()),
            "model_p": float(x.model_p.mean()), "gap": float(x.gap.mean()),
            "delta_hit_ask": float((x.hit - x.ask).mean()),
            "delta_hit_model": float((x.hit - x.model_p).mean()),
        })
    # by sport
    by_sport = []
    for sp, x in g2.groupby("sport"):
        xt = x[x.is_top_gap]
        xr = x[x.is_rest]
        if len(xt) == 0:
            continue
        by_sport.append({
            "sport": sp, "n_top_gap": int(len(xt)), "n_rest": int(len(xr)),
            "top_hit": float(xt.hit.mean()), "top_ask": float(xt.ask.mean()),
            "top_model_p": float(xt.model_p.mean()),
            "top_delta_hit_ask": float((xt.hit - xt.ask).mean()),
            "rest_delta_hit_ask": float((xr.hit - xr.ask).mean()) if len(xr) else None,
            "top_hit_minus_model": float((xt.hit - xt.model_p).mean()),
        })
    by_sport.sort(key=lambda z: -z["n_top_gap"])
    # calibration
    out["all_graded"] = {
        "composition": comp, "bootstrap": boot, "rank_profile": rank_profile,
        "by_sport": by_sport,
        "calibration": {
            "overall_hit": float(g2.hit.mean()), "overall_model_p": float(g2.model_p.mean()),
            "overall_ask": float(g2.ask.mean()),
            "brier_model": float(((g2.model_p - g2.hit) ** 2).mean()),
            "brier_ask": float(((g2.ask - g2.hit) ** 2).mean()),
            "mean_model_minus_hit": float((g2.model_p - g2.hit).mean()),
            "top_gap_model_minus_hit": float((top.model_p - top.hit).mean()),
        },
    }

    # build-order subset
    b = pd.DataFrame(build_rows)
    b = b[b.model_p.notna() & b.ask.notna() & b.hit.notna()].copy()
    b = add_gap_ranks(b)
    b["is_top_gap"] = b.rk == 1
    b["is_last_build"] = b.pos == (b.n_placed - 1)
    b["is_rest"] = ~b.is_last_build
    b2 = b[b.n_elig >= 2].copy()
    # insert build ranks among eligible by pos
    b2["pos_rank"] = b2.groupby("ticket")["pos"].rank(method="first").astype(int)
    b2["from_end"] = b2["n_elig"] - b2["pos_rank"] + 1
    # correlations pos vs gap within ticket
    corrs = []
    for tid, x in b2.groupby("ticket"):
        if len(x) >= 2 and x.pos.std() > 0 and x.gap.std() > 0:
            corrs.append(float(np.corrcoef(x.pos, x.gap)[0, 1]))
    top_is_last = b2[b2.is_top_gap].groupby("ticket")["is_last_build"].first()
    top_pos = b2[b2.is_top_gap][["ticket", "pos", "n_placed", "n_elig"]].copy()
    expected = (1.0 / top_pos["n_placed"]).mean() if len(top_pos) else None
    build_corps = {}
    for cl in ("ticket", "game_key", "date"):
        if cl == "game_key":
            bc = b2.dropna(subset=["game_key"])
        else:
            bc = b2
        # compare top-gap vs rest on build subset too
        build_corps[cl] = {
            "top_gap_hit_ask": cluster_boot_diff(bc, cl, "is_top_gap", "delta_hit_ask", B, seed=12290),
            "last_build_hit_ask": cluster_boot_diff(bc, cl, "is_last_build", "delta_hit_ask", B, seed=12291),
        }
    # build position profiles
    build_profile = []
    for name, mask in [
        ("first_placed", b2["pos"] == 0),
        ("last_placed", b2["is_last_build"]),
        ("from_end_1", b2["from_end"] == 1),
        ("from_end_2", b2["from_end"] == 2),
        ("from_end_3", b2["from_end"] == 3),
        ("middle", (~b2["is_last_build"]) & (b2["pos"] > 0)),
    ]:
        x = b2[mask]
        if len(x) == 0:
            continue
        build_profile.append({
            "group": name, "n_legs": int(len(x)), "hit": float(x.hit.mean()),
            "ask": float(x.ask.mean()), "model_p": float(x.model_p.mean()),
            "gap": float(x.gap.mean()), "delta_hit_ask": float((x.hit - x.ask).mean()),
        })
    out["build_order_subset"] = {
        "coverage": {
            "placed_tickets_matched": len(build_meta),
            "eligible_tickets_ge2": int(b2.ticket.nunique()),
            "eligible_legs": int(len(b2)),
            "dates": int(b2.date.nunique()),
            "date_min": str(b2.date.min()) if len(b2) else None,
            "date_max": str(b2.date.max()) if len(b2) else None,
            "n_tickets_with_top_gap": int(len(top_pos)),
            "top_gap_is_last_build_count": int(top_is_last.sum()),
            "top_gap_is_last_build_pct": float(100.0 * top_is_last.mean()) if len(top_is_last) else None,
            "random_expected_last_pct": float(100.0 * expected) if expected is not None else None,
            "mean_within_ticket_corr_pos_gap": float(np.mean(corrs)) if corrs else None,
            "median_within_ticket_corr_pos_gap": float(np.median(corrs)) if corrs else None,
            "pct_within_ticket_corr_negative": float(100.0 * np.mean(np.array(corrs) < 0)) if corrs else None,
            "n_corr_tickets": len(corrs),
        },
        "top_gap": {
            "n": int((b2.is_top_gap).sum()),
            "hit": float(b2[b2.is_top_gap].hit.mean()),
            "ask": float(b2[b2.is_top_gap].ask.mean()),
            "model_p": float(b2[b2.is_top_gap].model_p.mean()),
            "delta_hit_ask": float((b2[b2.is_top_gap].hit - b2[b2.is_top_gap].ask).mean()),
            "delta_hit_model": float((b2[b2.is_top_gap].hit - b2[b2.is_top_gap].model_p).mean()),
        },
        "rest_non_top": {
            "n": int((~b2.is_top_gap).sum()),
            "hit": float(b2[~b2.is_top_gap].hit.mean()),
            "ask": float(b2[~b2.is_top_gap].ask.mean()),
            "delta_hit_ask": float((b2[~b2.is_top_gap].hit - b2[~b2.is_top_gap].ask).mean()),
        },
        "last_build": {
            "n": int(b2.is_last_build.sum()),
            "hit": float(b2[b2.is_last_build].hit.mean()),
            "ask": float(b2[b2.is_last_build].ask.mean()),
            "model_p": float(b2[b2.is_last_build].model_p.mean()),
            "delta_hit_ask": float((b2[b2.is_last_build].hit - b2[b2.is_last_build].ask).mean()),
            "delta_hit_model": float((b2[b2.is_last_build].hit - b2[b2.is_last_build].model_p).mean()),
        },
        "rest_not_last_build": {
            "n": int((~b2.is_last_build).sum()),
            "hit": float(b2[~b2.is_last_build].hit.mean()),
            "ask": float(b2[~b2.is_last_build].ask.mean()),
            "delta_hit_ask": float((b2[~b2.is_last_build].hit - b2[~b2.is_last_build].ask).mean()),
        },
        "bootstrap": build_corps,
        "build_profile": build_profile,
        "note": "Build order is placement legs[] order; topup rows use latest placement. Grade legs[] order is sorted and not build order.",
    }
    return out


def prep_hist():
    cols = ["sport", "season", "date", "gid", "player_key", "market", "side", "line",
            "ask", "fair", "hit", "price_source", "f_z", "f_mean", "f_sd"]
    df = pd.read_parquet(HIST, columns=cols)
    h = df[(df.sport == "NBA") & (df.price_source == "consensus_main")].copy()
    h["model_p"] = np.where(h.side == "YES", norm.cdf(h.f_z), 1.0 - norm.cdf(h.f_z))
    h = h[h.model_p.notna() & h.ask.notna() & h.hit.notna()].copy()
    h["hit"] = h.hit.astype(int)
    h["date"] = h.date.astype(str)
    h["game_id"] = h.gid.astype(str)
    h["gap"] = h.model_p - h.ask
    h["season"] = h.season.astype(str)
    hg = (h.sort_values(["date", "game_id", "player_key", "gap"], ascending=[True, True, True, False])
            .drop_duplicates(["date", "game_id", "player_key"]).copy())
    hg["rk_game"] = (hg.groupby(["date", "game_id"])["gap"].rank(ascending=False, method="first").astype(int))
    hd = (hg.sort_values(["date", "player_key", "gap"], ascending=[True, True, False])
            .drop_duplicates(["date", "player_key"]).copy())
    hd["rk_date"] = (hd.groupby("date")["gap"].rank(ascending=False, method="first").astype(int))
    meta = {
        "raw_rows": int(len(h)),
        "raw_dates": int(h.date.nunique()),
        "raw_games": int(h.groupby(["date", "game_id"]).ngroups),
        "raw_seasons": sorted(h.season.unique().tolist()),
        "selection_rows_dedup_player_game": int(len(hg)),
        "selection_games": int(hg.groupby(["date", "game_id"]).ngroups),
        "selection_dates": int(hg.date.nunique()),
        "players_per_game_mean": float(len(hg) / hg.groupby(["date", "game_id"]).ngroups),
        "hit_ask_overall": float((h.hit - h.ask).mean()),
        "hit_fair_overall": float((h.hit - h.fair).mean()),
        "brier_model": float(((h.model_p - h.hit) ** 2).mean()),
        "brier_ask": float(((h.ask - h.hit) ** 2).mean()),
        "side_counts": {str(k): int(v) for k, v in h.side.value_counts().items()},
        "market_counts": {str(k): int(v) for k, v in h.market.value_counts().items()},
    }
    return hg, hd, meta


def prep_f3():
    f = pd.read_parquet(F3)
    n = f[f.sport == "NBA"].copy()
    n["hit"] = pd.to_numeric(n["hit"], errors="coerce")
    n = n[n.hit.notna() & n.model_p.notna() & n.ask.notna()].copy()
    n["hit"] = n.hit.astype(int)
    n["date"] = n.slate_date.astype(str)
    n["game_id"] = n.game_id.astype(str)
    n["player_key"] = n.entity.astype(str)
    n["gap"] = n.model_p - n.ask
    panel_meta = {
        "nba_ticker_sides": int(len(n)),
        "nba_unique_tickers": int(n.ticker.nunique()),
        "nba_dates": int(n.date.nunique()),
        "date_min": str(n.date.min()),
        "date_max": str(n.date.max()),
        "hit_rate": float(n.hit.mean()),
        "ask_mean": float(n.ask.mean()),
        "model_p_mean": float(n.model_p.mean()),
        "brier_model": float(((n.model_p - n.hit) ** 2).mean()),
        "brier_ask": float(((n.ask - n.hit) ** 2).mean()),
        "series": {str(k): int(v) for k, v in n.series.value_counts().items()},
        "injury_status": {str(k): int(v) for k, v in n.injury_status.value_counts().items()},
        "coverage_gate_15_dates_23k_legs": bool(n.date.nunique() >= 15 and len(n) >= 23000),
    }
    ng = (n.sort_values(["date", "game_id", "player_key", "gap"], ascending=[True, True, True, False])
            .drop_duplicates(["date", "game_id", "player_key"]).copy())
    ng["rk_game"] = (ng.groupby(["date", "game_id"])["gap"].rank(ascending=False, method="first").astype(int))
    nd = (ng.sort_values(["date", "player_key", "gap"], ascending=[True, True, False])
            .drop_duplicates(["date", "player_key"]).copy())
    nd["rk_date"] = (nd.groupby("date")["gap"].rank(ascending=False, method="first").astype(int))
    meta = {
        "panel": panel_meta,
        "selection_rows_dedup_player_game": int(len(ng)),
        "selection_games": int(ng.groupby(["date", "game_id"]).ngroups),
        "selection_dates": int(ng.date.nunique()),
        "players_per_game_mean": float(len(ng) / ng.groupby(["date", "game_id"]).ngroups),
        "selection_rows_dedup_player_date": int(len(nd)),
        "train_dates_dec3_10": int(ng[ng.date <= "2026-12-10"].date.nunique()),
        "test_dates_dec11_27": int(ng[ng.date >= "2026-12-11"].date.nunique()),
    }
    return ng, nd, meta


def fit_eb(train, rank_col, maxr=12, min_n=10):
    tr = train[train[rank_col] <= maxr].copy()
    g = tr.gap.to_numpy(float)
    e = (tr.hit - tr.ask).to_numpy(float)
    mu_g, mu_e = g.mean(), e.mean()
    ss_g = float(np.dot(g - mu_g, g - mu_g))
    beta_global = float(np.dot(g - mu_g, e - mu_e) / ss_g) if ss_g > 0 else 0.0
    resid = e - (mu_e + beta_global * (g - mu_g))
    rss = float(np.dot(resid, resid))
    se_global = float(math.sqrt((rss / max(len(g) - 2, 1)) / ss_g)) if ss_g > 0 else np.inf
    raw = {}
    ses = {}
    ns = {}
    for r in range(1, maxr + 1):
        x = tr[tr[rank_col] == r]
        ns[r] = int(len(x))
        if len(x) < min_n:
            raw[r] = beta_global
            ses[r] = max(se_global, 0.05)
            continue
        xg = x.gap.to_numpy(float)
        xe = (x.hit - x.ask).to_numpy(float)
        mg, me = xg.mean(), xe.mean()
        sx = float(np.dot(xg - mg, xg - mg))
        if sx <= 1e-12:
            raw[r] = beta_global
            ses[r] = max(se_global, 0.05)
            continue
        b = float(np.dot(xg - mg, xe - me) / sx)
        res = xe - (me + b * (xg - mg))
        se = float(math.sqrt((np.dot(res, res) / max(len(x) - 2, 1)) / sx))
        raw[r] = b
        ses[r] = max(se, 1e-4)
    bvals = np.array([raw[r] for r in range(1, maxr + 1)])
    s2 = np.array([ses[r] ** 2 for r in range(1, maxr + 1)])
    tau2 = max(0.0, float(np.var(bvals, ddof=1) - np.mean(s2))) if maxr > 1 else 0.0
    if tau2 <= 1e-10:
        beta_bar = beta_global
        eb = {r: beta_global for r in range(1, maxr + 1)}
    else:
        w = 1.0 / s2
        beta_bar = float(np.sum(w * bvals) / np.sum(w))
        eb = {}
        for r in range(1, maxr + 1):
            eb[r] = float((beta_bar / tau2 + raw[r] / (ses[r] ** 2)) / (1.0 / tau2 + 1.0 / (ses[r] ** 2)))
    mu_r = {}
    v_r = {}
    for r in range(1, maxr + 1):
        x = tr[tr[rank_col] == r]
        if len(x) >= 2:
            xe = (x.hit - x.ask).to_numpy(float)
            mu_r[r] = float(xe.mean())
            v_r[r] = float(xe.var(ddof=1) / len(x))
        else:
            mu_r[r] = float(e.mean())
            v_r[r] = float(e.var(ddof=1) / max(len(e), 1))
    mu_bar = float(e.mean())
    denom = sum((mu_r[r] - mu_bar) ** 2 for r in range(1, maxr + 1))
    js_factor = max(0.0, 1.0 - (maxr - 1) * float(np.mean(list(v_r.values()))) / denom) if denom > 1e-18 else 1.0
    mu_js = {r: float(mu_bar + js_factor * (mu_r[r] - mu_bar)) for r in range(1, maxr + 1)}
    return {
        "beta_global": beta_global, "se_global": se_global,
        "tau2": tau2, "beta_bar": beta_bar,
        "beta_raw_by_rank": {int(r): raw[r] for r in raw},
        "se_by_rank": {int(r): ses[r] for r in ses},
        "n_by_rank": {int(r): ns[r] for r in ns},
        "beta_eb_by_rank": {int(r): eb[r] for r in eb},
        "mu_rank": {int(r): mu_r[r] for r in mu_r},
        "mu_rank_js": {int(r): mu_js[r] for r in mu_js},
        "js_factor": js_factor, "mu_bar": mu_bar,
        "train_n": int(len(tr)), "train_units": int(tr.groupby([c for c in ("date", "game_id") if c in tr.columns]).ngroups) if "game_id" in tr.columns else int(tr.date.nunique()),
    }


def add_shrunk(df, eb, rank_col):
    d = df.copy()
    g = eb["beta_eb_by_rank"]
    glob = eb["beta_global"]
    d["shrunk_edge"] = [g.get(int(r), glob) * float(gp) for r, gp in zip(d[rank_col], d.gap)]
    d["mu_js_r"] = [eb["mu_rank_js"].get(int(r), eb["mu_bar"]) for r in d[rank_col]]
    return d


def rk_shrunk(df, unit_cols):
    d = df.sort_values(unit_cols + ["shrunk_edge"], ascending=[True] * len(unit_cols) + [False], kind="mergesort").copy()
    d["rk_shrunk"] = d.groupby(unit_cols).cumcount() + 1
    return d


def ticket_metrics(sel, unit_cols, cluster_col):
    if len(sel) == 0:
        return pd.DataFrame()
    s = sel.copy()
    fee_leg = taker_fee_exact(s.ask.to_numpy(float))
    s["leg_profit"] = s.hit - s.ask - fee_leg
    s["leg_stake"] = s.ask + fee_leg
    agg = s.groupby(unit_cols, as_index=False).agg(
        nleg=("hit", "size"), y=("hit", "min"), P=("ask", lambda z: float(np.prod(z))),
        bundle_profit=("leg_profit", "sum"), bundle_stake=("leg_stake", "sum"),
        date=("date", "first"),
    )
    if "game_id" in s.columns and "game_id" not in agg.columns:
        gid = s.groupby(unit_cols, as_index=False)["game_id"].first()
        agg = agg.merge(gid, on=unit_cols, how="left")
    P = agg["P"].to_numpy(float)
    y = agg["y"].to_numpy(float)
    fe = taker_fee_exact(P)
    fc = combo_fee_recorded(P)
    agg["ticket_profit_exact"] = y - P - fe
    agg["ticket_stake_exact"] = P + fe
    agg["ticket_profit_combo"] = y - P - fc
    agg["ticket_stake_combo"] = P + fc
    if cluster_col == "game" and "game_id" in agg.columns:
        agg["cluster"] = agg["date"].astype(str) + "|" + agg["game_id"].astype(str)
    else:
        agg["cluster"] = agg["date"].astype(str)
    return agg


def summarize_tickets(t, leg_n=None, leg_profit=None, leg_stake=None):
    if len(t) == 0:
        return {"n_tickets": 0, "n_legs": 0}
    out = {
        "n_tickets": int(len(t)),
        "n_legs": int(t.nleg.sum()),
        "joint_hit_rate": float(t.y.mean()),
        "mean_joint_ask": float(t.P.mean()),
        "ticket_roi_exact_fee": float(t.ticket_profit_exact.sum() / t.ticket_stake_exact.sum()),
        "ticket_roi_recorded_combo_fee": float(t.ticket_profit_combo.sum() / t.ticket_stake_combo.sum()),
        "bundle_roi_exact_fee_from_tickets": float(t.bundle_profit.sum() / t.bundle_stake.sum()),
    }
    return out


def boot_ticket_metrics(t, cluster_col="cluster", b=B, seed=12287):
    if len(t) == 0:
        return {}
    agg = t.groupby(cluster_col).agg(
        n=("y", "size"), sy=("y", "sum"), tp=("ticket_profit_exact", "sum"),
        ts=("ticket_stake_exact", "sum"), bp=("bundle_profit", "sum"), bs=("bundle_stake", "sum"),
    )
    n = agg["n"].to_numpy(float)
    arrays = {k: agg[k].to_numpy(float) for k in ("sy", "tp", "ts", "bp", "bs")}
    ncl = len(agg)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, ncl, size=(b, ncl))
    ns = n[idx].sum(axis=1)
    sy = arrays["sy"][idx].sum(axis=1)
    tp = arrays["tp"][idx].sum(axis=1)
    ts = arrays["ts"][idx].sum(axis=1)
    bp = arrays["bp"][idx].sum(axis=1)
    bs = arrays["bs"][idx].sum(axis=1)
    jh = sy / np.maximum(ns, 1)
    tr = tp / np.maximum(ts, 1e-12)
    br = bp / np.maximum(bs, 1e-12)
    return {
        "joint_hit_ci95": [float(np.percentile(jh, 2.5)), float(np.percentile(jh, 97.5))],
        "ticket_roi_exact_ci95": [float(np.percentile(tr, 2.5)), float(np.percentile(tr, 97.5))],
        "bundle_roi_exact_ci95": [float(np.percentile(br, 2.5)), float(np.percentile(br, 97.5))],
    }


def paired_boot(raw_t, shr_t, b=B, seed=12287):
    cols = ["date", "game_id"] if "game_id" in raw_t.columns and "game_id" in shr_t.columns else ["date"]
    m = raw_t.merge(shr_t, on=cols, suffixes=("_raw", "_shr"), how="inner")
    if len(m) == 0:
        return {}
    out = {}
    for cl in ("cluster_raw", "date"):
        if cl not in m.columns:
            continue
        agg = m.groupby(cl).agg(
            n=("y_raw", "size"),
            dy=("y_shr", "sum"),
            dy_raw=("y_raw", "sum"),
            tp_shr=("ticket_profit_exact_shr", "sum"), ts_shr=("ticket_stake_exact_shr", "sum"),
            tp_raw=("ticket_profit_exact_raw", "sum"), ts_raw=("ticket_stake_exact_raw", "sum"),
            bp_shr=("bundle_profit_shr", "sum"), bs_shr=("bundle_stake_shr", "sum"),
            bp_raw=("bundle_profit_raw", "sum"), bs_raw=("bundle_stake_raw", "sum"),
        )
        n = agg["n"].to_numpy(float)
        # per-ticket y sums need diff sum = y_shr - y_raw
        dy = (agg["dy"] - agg["dy_raw"]).to_numpy(float)
        tp_s, ts_s = agg["tp_shr"].to_numpy(float), agg["ts_shr"].to_numpy(float)
        tp_r, ts_r = agg["tp_raw"].to_numpy(float), agg["ts_raw"].to_numpy(float)
        bp_s, bs_s = agg["bp_shr"].to_numpy(float), agg["bs_shr"].to_numpy(float)
        bp_r, bs_r = agg["bp_raw"].to_numpy(float), agg["bs_raw"].to_numpy(float)
        ncl = len(agg)
        rng = np.random.default_rng(seed + (0 if cl == "cluster_raw" else 1))
        idx = rng.integers(0, ncl, size=(b, ncl))
        nsum = n[idx].sum(axis=1)
        dj = dy[idx].sum(axis=1) / np.maximum(nsum, 1)
        roi_s = tp_s[idx].sum(axis=1) / np.maximum(ts_s[idx].sum(axis=1), 1e-12)
        roi_r = tp_r[idx].sum(axis=1) / np.maximum(ts_r[idx].sum(axis=1), 1e-12)
        broi_s = bp_s[idx].sum(axis=1) / np.maximum(bs_s[idx].sum(axis=1), 1e-12)
        broi_r = bp_r[idx].sum(axis=1) / np.maximum(bs_r[idx].sum(axis=1), 1e-12)
        obs_dj = float(dy.sum() / max(n.sum(), 1))
        obs_roi = float(tp_s.sum() / max(ts_s.sum(), 1e-12) - tp_r.sum() / max(ts_r.sum(), 1e-12))
        obs_broi = float(bp_s.sum() / max(bs_s.sum(), 1e-12) - bp_r.sum() / max(bs_r.sum(), 1e-12))
        def pval(arr, ob):
            return boot_p(arr, ob)
        out[cl] = {
            "joint_hit_diff": obs_dj,
            "joint_hit_diff_ci95": [float(np.percentile(dj, 2.5)), float(np.percentile(dj, 97.5))],
            "joint_hit_diff_p": pval(dj, obs_dj),
            "ticket_roi_diff": obs_roi,
            "ticket_roi_diff_ci95": [float(np.percentile(roi_s - roi_r, 2.5)), float(np.percentile(roi_s - roi_r, 97.5))],
            "ticket_roi_diff_p": pval(roi_s - roi_r, obs_roi),
            "bundle_roi_diff": obs_broi,
            "bundle_roi_diff_ci95": [float(np.percentile(broi_s - broi_r, 2.5)), float(np.percentile(broi_s - broi_r, 97.5))],
            "bundle_roi_diff_p": pval(broi_s - broi_r, obs_broi),
            "n_tickets_paired": int(len(m)),
        }
    return out


def eval_strategies(pool, rank_col, unit_cols, k, eb, cluster_col, seed=12287):
    d = add_shrunk(pool, eb, rank_col)
    d = rk_shrunk(d, unit_cols)
    cnt = d.groupby(unit_cols)["hit"].transform("size")
    d = d[cnt >= k].copy()
    if len(d) == 0:
        return {}, {}
    raw = d[d[rank_col] <= k]
    shr = d[d.rk_shrunk <= k]
    marg = d[d[rank_col] == k][unit_cols + ["shrunk_edge", "mu_js_r"]]
    gate_units = marg[marg.shrunk_edge > 0][unit_cols]
    gate = raw.merge(gate_units, on=unit_cols, how="inner")
    t_raw = ticket_metrics(raw, unit_cols, cluster_col)
    t_shr = ticket_metrics(shr, unit_cols, cluster_col)
    t_gate = ticket_metrics(gate, unit_cols, cluster_col)
    gate_keys = gate_units.copy()
    blocked = raw.merge(gate_keys, on=unit_cols, how="left", indicator=True)
    blocked = blocked[blocked["_merge"] == "left_only"]
    t_block = ticket_metrics(blocked, unit_cols, cluster_col)
    res = {
        "raw": summarize_tickets(t_raw, raw),
        "shrunk_topk": summarize_tickets(t_shr, shr),
        "gate_pass": summarize_tickets(t_gate, gate),
        "gate_blocked": summarize_tickets(t_block, blocked),
    }
    for nm, t in (("raw", t_raw), ("shrunk_topk", t_shr), ("gate_pass", t_gate), ("gate_blocked", t_block)):
        if len(t):
            t["cluster"] = t["cluster"] if cluster_col == "game" else t["date"]
            res[nm]["boot_date"] = boot_ticket_metrics(t, "cluster" if cluster_col == "game" else "date", B, seed)
            if cluster_col == "game":
                res[nm]["boot_game"] = boot_ticket_metrics(t, "cluster", B, seed + 1)
    paired = paired_boot(t_raw, t_shr, B, seed + 2) if len(t_raw) and len(t_shr) else {}
    # gate pass vs blocked paired bootstrap
    gate_compare = {}
    if len(t_gate) and len(t_block):
        # union by unit keys; simpler unpaired cluster bootstrap of diff via separate cluster-level sums
        for cl in (["cluster"] if cluster_col == "game" else []) + ["date"]:
            gp = t_gate.groupby(cl).agg(n=("y", "size"), sy=("y", "sum"), bp=("bundle_profit", "sum"), bs=("bundle_stake", "sum"), tp=("ticket_profit_exact", "sum"), ts=("ticket_stake_exact", "sum"))
            bl = t_block.groupby(cl).agg(n=("y", "size"), sy=("y", "sum"), bp=("bundle_profit", "sum"), bs=("bundle_stake", "sum"), tp=("ticket_profit_exact", "sum"), ts=("ticket_stake_exact", "sum"))
            keys = sorted(set(gp.index) | set(bl.index))
            def arr(df, col):
                return df.reindex(keys)[col].fillna(0).to_numpy(float)
            rng = np.random.default_rng(seed + 5)
            idx = rng.integers(0, len(keys), size=(B, len(keys)))
            ng = arr(gp, "n")[idx].sum(axis=1)
            nb = arr(bl, "n")[idx].sum(axis=1)
            jh_g = arr(gp, "sy")[idx].sum(axis=1) / np.maximum(ng, 1)
            jh_b = arr(bl, "sy")[idx].sum(axis=1) / np.maximum(nb, 1)
            jh_d = jh_g - jh_b
            broi_g = arr(gp, "bp")[idx].sum(axis=1) / np.maximum(arr(gp, "bs")[idx].sum(axis=1), 1e-12)
            broi_b = arr(bl, "bp")[idx].sum(axis=1) / np.maximum(arr(bl, "bs")[idx].sum(axis=1), 1e-12)
            broi_d = broi_g - broi_b
            ti_g = arr(gp, "tp")[idx].sum(axis=1) / np.maximum(arr(gp, "ts")[idx].sum(axis=1), 1e-12)
            ti_b = arr(bl, "tp")[idx].sum(axis=1) / np.maximum(arr(bl, "ts")[idx].sum(axis=1), 1e-12)
            ti_d = ti_g - ti_b
            obs_jh = float(t_gate.y.mean() - t_block.y.mean()) if len(t_gate) and len(t_block) else None
            obs_broi = float(t_gate.bundle_profit.sum() / max(t_gate.bundle_stake.sum(), 1e-12) - t_block.bundle_profit.sum() / max(t_block.bundle_stake.sum(), 1e-12))
            obs_ti = float(t_gate.ticket_profit_exact.sum() / max(t_gate.ticket_stake_exact.sum(), 1e-12) - t_block.ticket_profit_exact.sum() / max(t_block.ticket_stake_exact.sum(), 1e-12))
            gate_compare[cl] = {
                "joint_hit_diff_pass_minus_block": obs_jh,
                "joint_hit_diff_ci95": [float(np.percentile(jh_d, 2.5)), float(np.percentile(jh_d, 97.5))],
                "joint_hit_diff_p": boot_p(jh_d, obs_jh),
                "ticket_roi_diff": obs_ti,
                "ticket_roi_diff_ci95": [float(np.percentile(ti_d, 2.5)), float(np.percentile(ti_d, 97.5))],
                "ticket_roi_diff_p": boot_p(ti_d, obs_ti),
                "bundle_roi_diff": obs_broi,
                "bundle_roi_diff_ci95": [float(np.percentile(broi_d, 2.5)), float(np.percentile(broi_d, 97.5))],
                "bundle_roi_diff_p": boot_p(broi_d, obs_broi),
            }
    res["paired_raw_vs_shrunk"] = paired
    res["gate_pass_vs_blocked"] = gate_compare
    return res, {"n_units_eligible": int(d.groupby(unit_cols).ngroups), "n_raw_tickets": int(len(t_raw)), "n_gate_pass": int(len(t_gate)), "n_gate_blocked": int(len(t_block))}


def p_adjust(looks):
    pv = np.array([max(l.get("p_cons", l.get("p", 1.0)) if l.get("p_cons") is not None else 1.0, 0.0) for l in looks], dtype=float)
    m = len(pv)
    if m == 0:
        return
    order = np.argsort(pv)
    ranks = np.empty(m, dtype=int)
    ranks[order] = np.arange(1, m + 1)
    q = pv * m / ranks
    q_sorted = q[order]
    for i in range(m - 2, -1, -1):
        q_sorted[i] = min(q_sorted[i], q_sorted[i + 1])
    q = np.empty(m)
    q[order] = np.minimum(q_sorted, 1.0)
    holm = np.empty(m)
    running = 0.0
    for i, idx in enumerate(order):
        val = min(1.0, pv[idx] * (m - i))
        running = max(running, val)
        holm[idx] = running
    for l, qq, hh in zip(looks, q, holm):
        l["bh_q"] = float(qq)
        l["holm_p"] = float(hh)
        l["bh_reject_0_05"] = bool(qq < 0.05)
        l["holm_reject_0_05"] = bool(hh < 0.05)


def task2(hist_g, hist_d, hist_meta, f3_g, f3_d, f3_meta):
    out = {"historical_coverage": hist_meta, "f3_coverage": f3_meta, "folds": {}, "looks": []}
    looks = []
    MAXK = 12
    k_grid = [2, 3, 5, 8, 12]
    seeds = {"raw": 12290}

    def add_look(dataset, unit, k, contrast, metric, val, p_date, p_game=None, n_a=None, n_b=None):
        p_cons = max([p for p in (p_date, p_game) if p is not None], default=None)
        formal = True
        if contrast == "gate_pass_minus_blocked" and (n_a is None or n_b is None or min(n_a, n_b) < 20):
            formal = False
        looks.append({"dataset": dataset, "unit": unit, "k": int(k), "contrast": contrast,
                      "metric": metric, "value": val, "p_date": p_date, "p_game": p_game,
                      "p_cons": p_cons, "n_a": n_a, "n_b": n_b, "formal": formal})

    def run_dataset(name, train_df, test_df, rank_col, unit_cols, cluster_col, eb, klist, eb_fit_cols=None):
        res = {"eb_fit": {kk: eb[kk] for kk in ("beta_global", "se_global", "tau2", "beta_bar", "js_factor", "mu_bar")},
               "eb_by_rank": {"beta_raw": eb["beta_raw_by_rank"], "beta_eb": eb["beta_eb_by_rank"],
                              "se": eb["se_by_rank"], "n": eb["n_by_rank"],
                              "mu_rank": eb["mu_rank"], "mu_rank_js": eb["mu_rank_js"]},
               "grid": {}}
        train_shr = add_shrunk(train_df, eb, rank_col)
        for k in klist:
            r, cov = eval_strategies(test_df, rank_col, unit_cols, k, eb, cluster_col, seed=12287 + k)
            res["grid"][str(k)] = {"coverage": cov, **r}
            pr = r.get("paired_raw_vs_shrunk", {})
            for cl, pref in (("cluster_raw", "game"), ("date", "date")):
                pass
            if pr:
                p_date = pr.get("date", {}).get("joint_hit_diff_p")
                p_game = pr.get("cluster_raw", {}).get("joint_hit_diff_p")
                add_look(name, unit_cols[-1] if len(unit_cols) > 1 else "date", k, "shrunk_topk_minus_raw",
                         "joint_hit_diff", pr.get("date", {}).get("joint_hit_diff", pr.get("cluster_raw", {}).get("joint_hit_diff")),
                         p_date, p_game)
                add_look(name, unit_cols[-1] if len(unit_cols) > 1 else "date", k, "shrunk_topk_minus_raw",
                         "ticket_roi_exact_diff", pr.get("date", {}).get("ticket_roi_diff", pr.get("cluster_raw", {}).get("ticket_roi_diff")),
                         pr.get("date", {}).get("ticket_roi_diff_p"), pr.get("cluster_raw", {}).get("ticket_roi_diff_p"))
                add_look(name, unit_cols[-1] if len(unit_cols) > 1 else "date", k, "shrunk_topk_minus_raw",
                         "bundle_roi_exact_diff", pr.get("date", {}).get("bundle_roi_diff", pr.get("cluster_raw", {}).get("bundle_roi_diff")),
                         pr.get("date", {}).get("bundle_roi_diff_p"), pr.get("cluster_raw", {}).get("bundle_roi_diff_p"))
            gc = r.get("gate_pass_vs_blocked", {})
            if gc:
                add_look(name, unit_cols[-1] if len(unit_cols) > 1 else "date", k, "gate_pass_minus_blocked",
                         "joint_hit_diff", gc.get("date", gc.get("cluster", {})).get("joint_hit_diff_pass_minus_block"),
                         gc.get("date", gc.get("cluster", {})).get("joint_hit_diff_p"),
                         gc.get("cluster", {}).get("joint_hit_diff_p"), cov.get("n_gate_pass"), cov.get("n_gate_blocked"))
                add_look(name, unit_cols[-1] if len(unit_cols) > 1 else "date", k, "gate_pass_minus_blocked",
                         "bundle_roi_exact_diff", gc.get("date", gc.get("cluster", {})).get("bundle_roi_diff"),
                         gc.get("date", gc.get("cluster", {})).get("bundle_roi_diff_p"),
                         gc.get("cluster", {}).get("bundle_roi_diff_p"), cov.get("n_gate_pass"), cov.get("n_gate_blocked"))
        return res

    # Historical game-level walk-forward
    for fold_name, train_seasons, test_season in [
        ("hist_wf_A_train_2023_24_test_2024_25", ["2023-24"], "2024-25"),
        ("hist_wf_B_train_2023_24_2024_25_test_2025_26", ["2023-24", "2024-25"], "2025-26"),
    ]:
        train = hist_g[hist_g.season.isin(train_seasons)].copy()
        test = hist_g[hist_g.season == test_season].copy()
        eb = fit_eb(train, "rk_game", MAXK)
        eb["train_seasons"] = train_seasons
        res = run_dataset(fold_name, train, test, "rk_game", ["date", "game_id"], "game", eb, k_grid)
        res["test_seasons"] = [test_season]
        res["train_rows"] = int(len(train))
        res["test_rows"] = int(len(test))
        res["test_games"] = int(test.groupby(["date", "game_id"]).ngroups)
        res["test_dates"] = int(test.date.nunique())
        out["folds"][fold_name] = res

    # F3 OOS using historical all-season EB
    eb_all_hist = fit_eb(hist_g, "rk_game", MAXK)
    eb_all_hist["train_seasons"] = ["2023-24", "2024-25", "2025-26"]
    f3_k = [2, 3, 5, 8, 12]
    res_f3 = run_dataset("f3_nba_oos_hist_eb_all_19_dates", hist_g, f3_g, "rk_game", ["date", "game_id"], "game", eb_all_hist, f3_k)
    res_f3["train_rows"] = int(len(hist_g))
    res_f3["test_rows"] = int(len(f3_g))
    res_f3["test_games"] = int(f3_g.groupby(["date", "game_id"]).ngroups)
    res_f3["test_dates"] = int(f3_g.date.nunique())
    out["folds"]["f3_nba_oos_hist_eb_all_19_dates"] = res_f3

    # F3 internal temporal sensitivity: train Dec3-10, test Dec11-27
    f3_train = f3_g[f3_g.date <= "2026-12-10"].copy()
    f3_test = f3_g[f3_g.date >= "2026-12-11"].copy()
    eb_f3 = fit_eb(f3_train, "rk_game", MAXK)
    eb_f3["train_seasons"] = ["2026-12-03..2026-12-10"]
    res_f3i = run_dataset("f3_nba_internal_dec3_10_to_dec11_27", f3_train, f3_test, "rk_game", ["date", "game_id"], "game", eb_f3, [2, 3, 5, 8])
    res_f3i["train_rows"] = int(len(f3_train))
    res_f3i["test_rows"] = int(len(f3_test))
    res_f3i["test_games"] = int(f3_test.groupby(["date", "game_id"]).ngroups)
    res_f3i["test_dates"] = int(f3_test.date.nunique())
    res_f3i["note"] = "sensitivity only: internal temporal split has 12 test dates (<15-date F3 coverage gate)"
    out["folds"]["f3_nba_internal_dec3_10_to_dec11_27"] = res_f3i

    # Slate/date-level top-k sensitivity
    date_grid = [5, 10, 20]
    for fold_name, train_seasons, test_season in [
        ("hist_date_wf_A_train_2023_24_test_2024_25", ["2023-24"], "2024-25"),
        ("hist_date_wf_B_train_2023_24_2024_25_test_2025_26", ["2023-24", "2024-25"], "2025-26"),
    ]:
        train = hist_d[hist_d.season.isin(train_seasons)].copy()
        test = hist_d[hist_d.season == test_season].copy()
        eb = fit_eb(train, "rk_date", 20)
        eb["train_seasons"] = train_seasons
        res = run_dataset(fold_name, train, test, "rk_date", ["date"], "date", eb, date_grid)
        res["test_seasons"] = [test_season]
        res["test_rows"] = int(len(test))
        res["test_dates"] = int(test.date.nunique())
        out["folds"][fold_name] = res
    eb_all_hist_date = fit_eb(hist_d, "rk_date", 20)
    eb_all_hist_date["train_seasons"] = ["2023-24", "2024-25", "2025-26"]
    res_f3_date = run_dataset("f3_nba_date_oos_hist_eb_all_19_dates", hist_d, f3_d, "rk_date", ["date"], "date", eb_all_hist_date, [5, 10, 20])
    res_f3_date["test_rows"] = int(len(f3_d))
    res_f3_date["test_dates"] = int(f3_d.date.nunique())
    out["folds"]["f3_nba_date_oos_hist_eb_all_19_dates"] = res_f3_date

    formal_looks = [l for l in looks if l.get("formal", True)]
    for l in looks:
        if not l.get("formal", True):
            l["bh_q"] = None; l["holm_p"] = None
            l["bh_reject_0_05"] = False; l["holm_reject_0_05"] = False
    p_adjust(formal_looks)
    out["looks"] = looks
    out["multiplicity_summary"] = {
        "n_looks_total": len(looks),
        "n_looks_formal": len(formal_looks),
        "gate_looks_excluded_small_split": int(sum(1 for l in looks if not l.get("formal", True))),
        "n_bh_reject_0_05": int(sum(1 for l in formal_looks if l.get("bh_reject_0_05"))),
        "n_holm_reject_0_05": int(sum(1 for l in formal_looks if l.get("holm_reject_0_05"))),
        "min_bh_q": float(min([l["bh_q"] for l in formal_looks], default=1.0)),
        "min_holm_p": float(min([l["holm_p"] for l in formal_looks], default=1.0)),
        "min_p_cons": float(min([l["p_cons"] for l in formal_looks if l.get("p_cons") is not None], default=1.0)),
    }
    return out


def load_pred_extract(sport, date):
    p = PRED_DIR / f"{sport}_{date}.json"
    if not p.exists():
        return {}
    d = json.load(open(p))
    players = d.get("players", {}) if isinstance(d, dict) else {}
    out = {}
    for k, v in players.items():
        rec = {
            "display": str(v.get("display", "")),
            "history_n": v.get("history_n"),
            "injury_status": v.get("injury_status"),
            "projected_minutes": v.get("projected_minutes"),
            "cold_start": v.get("cold_start"),
            "markets": {mk: {"mean": safe_float((mv or {}).get("mean")), "sd": safe_float((mv or {}).get("predictive_sd"))}
                        for mk, mv in (v.get("markets") or {}).items()},
        }
        out[str(k).lower()] = rec
        if rec["display"]:
            out[rec["display"].lower()] = rec
    return out


PRED_CACHE = {}
MARKET_KEY = {
    "KXNBAREBPROT": "player_rebounds", "KXNBAREB": "player_rebounds",
    "KXNBAASTPROT": "player_assists", "KXNBAAST": "player_assists",
    "KXNBAPTSPROT": "player_points", "KXNBAPTS": "player_points",
    "KXNBA3PTPROT": "player_threes", "KXNBA3PT": "player_threes",
    "KXNBAPRAPROT": "player_points_rebounds_assists",
    "KXNBAPRA": "player_points_rebounds_assists",
}


def match_player(pred_map, name):
    if not name:
        return None
    nm = str(name).lower().strip()
    if nm in pred_map:
        return pred_map[nm]
    for k, v in pred_map.items():
        if v.get("display", "").lower().strip() == nm:
            return v
    toks = nm.split()
    if len(toks) >= 2:
        cand = [v for k, v in pred_map.items()
                if len(k.split()) >= 2 and k.split()[0] == toks[0] and k.split()[-1] == toks[-1]]
        if len(cand) == 1:
            return cand[0]
    return None


def leg_whitelist_eval(leg, pred_map):
    series = str(leg.get("series") or "").upper()
    reasons = {}
    reasons["prot_series"] = "PROT" in series
    inj = leg.get("injury_status")
    rec = match_player(pred_map, leg.get("player"))
    if inj is None and rec:
        inj = rec.get("injury_status")
    reasons["injury_not_listed"] = (str(inj).strip().lower() == "not listed") if inj is not None else False
    hist_n = rec.get("history_n") if rec else None
    reasons["history_n_ge_6"] = bool(hist_n is not None and float(hist_n) >= 6)
    mk = MARKET_KEY.get(series)
    mean = None
    if rec and mk and mk in rec.get("markets", {}):
        mean = rec["markets"][mk].get("mean")
    floor = safe_float(leg.get("floor_strike"))
    cushion = (floor - mean) if (floor is not None and mean is not None) else None
    reasons["cushion_le_minus2"] = bool(cushion is not None and cushion <= -2.0)
    reasons["has_prediction"] = rec is not None
    reasons["has_model_p"] = safe_float(leg.get("model_p")) is not None
    gate_whitelist = all(reasons[k] for k in ("prot_series", "injury_not_listed", "history_n_ge_6", "cushion_le_minus2"))
    extra = {
        "cushion": cushion, "mean": mean, "floor_strike": floor,
        "history_n": hist_n, "injury_status": inj,
        "projected_minutes": rec.get("projected_minutes") if rec else None,
        "cold_start": rec.get("cold_start") if rec else None,
        "role_gate_extra": bool(rec and rec.get("injury_status") == "Not listed"
                                and (safe_float(rec.get("projected_minutes")) or 0) >= 16
                                and rec.get("cold_start") in (False, None)
                                and (hist_n or 0) >= 6) if rec else False,
    }
    return gate_whitelist, reasons, extra


def task3(build_rows, build_meta, latest_g, latest_p, latest_g_dict, latest_p_dict, eb_hist, hist_g):
    out = {"d27": {}, "placed_time": {}, "killer_leg_eval": {}}
    b = pd.DataFrame(build_rows).copy()
    # attach eb shrink using gap rank within ticket for eligible legs
    elig = b[b.model_p.notna() & b.ask.notna()].copy()
    elig = add_gap_ranks(elig)
    elig = add_shrunk(elig, eb_hist, "rk")
    shrink_map = {(r.ticket, r.market_ticker, r.side): (r.rk, r.gap, r.shrunk_edge)
                  for r in elig.itertuples()}
    # D27 tickets
    d27_ids = sorted({t["ticket"] for t in build_meta if t["date"] == "2026-12-27"})
    d27_rows = []
    gate_leg_records = []
    for tid in d27_ids:
        rp = latest_p_dict.get(tid)
        if rp is None:
            continue
        legs = rp.get("legs") or []
        prod = 1.0
        cum = []
        for i, l in enumerate(legs):
            mt = l.get("ticker") or l.get("market_ticker")
            sd = str(l.get("side") or "").lower()
            ask = extract_ask_placement(l)
            prod *= float(ask) if ask is not None else 1.0
            cum.append(1.0 / prod if prod > 0 else None)
        cross = {}
        for mult in (250, 500, 1000):
            idxs = [i for i, v in enumerate(cum) if v is not None and v >= mult]
            cross[str(mult)] = idxs[0] if idxs else None
        def leg_rec(i):
            if i is None:
                return None
            l = legs[i]
            mt = l.get("ticker") or l.get("market_ticker")
            sd = str(l.get("side") or "").lower()
            rec = {k: l.get(k) for k in ("ticker", "market_ticker", "side", "series", "player",
                                          "side_ask", "model_p", "floor_strike", "injury_status",
                                          "protected", "kind", "leg_type", "game_key", "team")}
            rec["market_ticker"] = mt
            rec["pos"] = i
            rec["pos_1based"] = i + 1
            rec["n_placed"] = len(legs)
            rec["cum_multiple"] = cum[i]
            rec["ask"] = extract_ask_placement(l)
            rec["shrink"] = shrink_map.get((tid, mt, sd))
            return rec
        # whitelist + shrunk edge eval for crossing 250/500/1000/final and all legs
        pred_date = "2026-12-27"
        pmap = PRED_CACHE.get(("nba", pred_date))
        if pmap is None:
            pmap = load_pred_extract("nba", pred_date)
            PRED_CACHE[("nba", pred_date)] = pmap
        eval_legs = {}
        for label, i in [("cross_250", cross["250"]), ("cross_500", cross["500"]),
                         ("cross_1000", cross["1000"]), ("final", len(legs) - 1)]:
            rec = leg_rec(i)
            if rec is None:
                eval_legs[label] = None
                continue
            wl_pass, reasons, extra = leg_whitelist_eval(rec, pmap)
            sh = rec.get("shrink")
            shr = sh[2] if sh else None
            rec["gate"] = {
                "whitelist_pass": bool(wl_pass), "whitelist_reasons": reasons,
                "extra": extra, "shrunk_edge": shr,
                "shrunk_edge_gt0": bool(shr is not None and shr > 0),
                "gate_pass": bool(wl_pass and shr is not None and shr > 0),
            }
            eval_legs[label] = rec
        # all legs gate summary
        n_gate_pass_all = 0
        n_whitelist_pass_all = 0
        n_shrunk_pass_all = 0
        for i, l in enumerate(legs):
            rec = leg_rec(i)
            mt = rec["market_ticker"]; sd = str(rec.get("side") or "").lower()
            wl_pass, reasons, extra = leg_whitelist_eval(rec, pmap)
            sh = rec.get("shrink")
            shr = sh[2] if sh else None
            if wl_pass:
                n_whitelist_pass_all += 1
            if shr is not None and shr > 0:
                n_shrunk_pass_all += 1
            if wl_pass and shr is not None and shr > 0:
                n_gate_pass_all += 1
        # ticket outcome via latest grade
        rg = latest_g_dict.get(tid)
        won = rg.get("ticket_won") if rg else None
        # cap-before-250 counterfactual: legs before cross_250 all hit? outcome from grade map
        gmap = {} if rg is None else {(gl.get("market_ticker") or gl.get("ticker"), str(gl.get("side") or "").lower()): hit_from_grade(gl) for gl in rg.get("legs", [])}
        def all_hit_before(idx):
            if idx is None or idx <= 0:
                return None
            hits = []
            for j in range(idx):
                l = legs[j]
                mt = l.get("ticker") or l.get("market_ticker")
                sd = str(l.get("side") or "").lower()
                h = gmap.get((mt, sd))
                if h is not None:
                    hits.append(h)
            return bool(hits and all(h == 1 for h in hits)) if hits else None
        cap_outcomes = {}
        for mult in (250, 500, 1000):
            idx = cross[str(mult)]
            cap_outcomes[str(mult)] = {
                "cross_pos": idx,
                "legs_before_all_hit": all_hit_before(idx),
                "prod_before_multiple": (cum[idx - 1] if idx is not None and idx > 0 else None),
            }
        d27_rows.append({
            "ticket": tid, "tag": rp.get("tag"), "target_multiple": rp.get("target_multiple"),
            "n_legs_placed": len(legs), "won": won,
            "crossings": cross, "cross_250_leg": eval_legs.get("cross_250"),
            "cross_500_leg": eval_legs.get("cross_500"),
            "cross_1000_leg": eval_legs.get("cross_1000"),
            "final_leg": eval_legs.get("final"),
            "all_legs_gate_counts": {
                "n_legs": len(legs), "n_whitelist_pass": n_whitelist_pass_all,
                "n_shrunk_edge_pass": n_shrunk_pass_all, "n_gate_pass": n_gate_pass_all,
            },
            "cap_before_250_counterfactual": cap_outcomes,
        })
        # record gate leg summary for crossing 250 for all D27 tickets
        c250 = eval_legs.get("cross_250")
        if c250:
            gate_leg_records.append({
                "ticket": tid, "tag": rp.get("tag"), "won": won,
                "cross_250_pos": c250["pos"],
                "series": c250.get("series"), "ticker": c250.get("market_ticker"),
                "whitelist_pass": c250["gate"]["whitelist_pass"],
                "shrunk_edge": c250["gate"]["shrunk_edge"],
                "shrunk_edge_gt0": c250["gate"]["shrunk_edge_gt0"],
                "gate_pass": c250["gate"]["gate_pass"],
            })
    out["d27"] = {
        "n_tickets": len(d27_rows),
        "n_won": sum(1 for r in d27_rows if r.get("won") is True),
        "n_lost": sum(1 for r in d27_rows if r.get("won") is False),
        "cross_250_gate_pass": sum(1 for r in gate_leg_records if r["gate_pass"]),
        "cross_250_gate_block": sum(1 for r in gate_leg_records if not r["gate_pass"]),
        "cross_250_blocked_by": {
            "no_cross_250": sum(1 for r in d27_rows if r["crossings"].get("250") is None),
            "whitelist_fail": sum(1 for r in gate_leg_records if not r["whitelist_pass"]),
            "shrunk_edge_fail": sum(1 for r in gate_leg_records if not r["shrunk_edge_gt0"]),
        },
        "tickets": d27_rows,
    }
    # evaluate killer Trey Murphy 3PT leg on D27 YES90 500X / 1000X specifically
    killer = []
    for tid, rp in latest_p_dict.items():
        if str(rp.get("slate_date") or rp.get("ts_pt") or rp.get("placed_at") or "")[:10] != "2026-12-27":
            continue
        if rp.get("tag") not in ("D27_NBA_YES90_500X", "D27_NBA_YES90_1000X"):
            continue
        for i, l in enumerate(rp.get("legs") or []):
            mt = l.get("ticker") or l.get("market_ticker")
            if mt != "KXNBA3PTPROT-26DEC27BKNNYK-BKNTMURPHY25-1":
                continue
            sd = str(l.get("side") or "").lower()
            pmap = PRED_CACHE.get(("nba", "2026-12-27")) or load_pred_extract("nba", "2026-12-27")
            rec = {"market_ticker": mt, "side": sd, "series": l.get("series"), "player": l.get("player"),
                   "side_ask": l.get("side_ask"), "model_p": l.get("model_p"),
                   "floor_strike": l.get("floor_strike"), "injury_status": l.get("injury_status"),
                   "pos": i, "pos_1based": i + 1, "n_placed": len(rp.get("legs") or [])}
            sh = shrink_map.get((tid, mt, sd))
            rec["gap_rank_in_ticket"] = sh[0] if sh else None
            rec["gap"] = sh[1] if sh else None
            rec["shrunk_edge"] = sh[2] if sh else None
            wl_pass, reasons, extra = leg_whitelist_eval(rec, pmap)
            rec["whitelist_pass"] = bool(wl_pass)
            rec["whitelist_reasons"] = reasons
            rec["extra"] = extra
            rec["shrunk_edge_gt0"] = bool(sh is not None and sh[2] > 0)
            rec["gate_pass"] = bool(wl_pass and sh is not None and sh[2] > 0)
            rec["ticket"] = tid
            rec["tag"] = rp.get("tag")
            killer.append(rec)
    out["killer_leg_eval"] = killer
    # placed tickets since Nov 10: crossing-250 marginal gate evaluation
    placed_gate = []
    gate_evals = []
    for tmeta in build_meta:
        tid = tmeta["ticket"]
        rp = latest_p_dict.get(tid)
        if rp is None:
            continue
        legs = rp.get("legs") or []
        prod = 1.0
        cum = []
        for l in legs:
            ask = extract_ask_placement(l)
            prod *= float(ask) if ask is not None else 1.0
            cum.append(1.0 / prod if prod > 0 else None)
        idx = next((i for i, v in enumerate(cum) if v is not None and v >= 250), None)
        if idx is None:
            placed_gate.append({"ticket": tid, "date": tmeta["date"], "tag": tmeta.get("tag"),
                                "cross_250_pos": None, "gate_pass": None, "won": tmeta.get("won")})
            continue
        l = legs[idx]
        mt = l.get("ticker") or l.get("market_ticker")
        sd = str(l.get("side") or "").lower()
        rec = {"market_ticker": mt, "side": sd, "series": l.get("series"), "player": l.get("player"),
               "side_ask": l.get("side_ask"), "model_p": l.get("model_p"),
               "floor_strike": l.get("floor_strike"), "injury_status": l.get("injury_status"),
               "sport": str(l.get("sport") or sport_from_series(l.get("series"))).lower(),
               "date": tmeta["date"], "ticket": tid, "tag": tmeta.get("tag"),
               "cross_250_pos": idx, "n_placed": len(legs), "won": tmeta.get("won")}
        sh = shrink_map.get((tid, mt, sd))
        rec["gap_rank_in_ticket"] = sh[0] if sh else None
        rec["gap"] = sh[1] if sh else None
        rec["shrunk_edge"] = sh[2] if sh else None
        rec["shrunk_edge_gt0"] = bool(sh is not None and sh[2] > 0)
        if str(rec["sport"]).lower() == "nba":
            pmap = PRED_CACHE.get(("nba", tmeta["date"]))
            if pmap is None:
                pmap = load_pred_extract("nba", tmeta["date"])
                PRED_CACHE[("nba", tmeta["date"])] = pmap
            wl_pass, reasons, extra = leg_whitelist_eval(rec, pmap)
            rec["whitelist_pass"] = bool(wl_pass)
            rec["whitelist_reasons"] = reasons
            rec["extra"] = extra
        else:
            rec["whitelist_pass"] = False
            rec["whitelist_reasons"] = {"prot_series": "PROT" in str(rec.get("series") or "").upper(),
                                        "injury_not_listed": None, "history_n_ge_6": None,
                                        "cushion_le_minus2": None,
                                        "note": "non-NBA whitelist role fields unavailable -> fail closed"}
        rec["gate_pass"] = bool(rec["whitelist_pass"] and rec["shrunk_edge_gt0"])
        placed_gate.append({k: rec.get(k) for k in ("ticket", "date", "tag", "cross_250_pos",
                                                   "series", "sport", "whitelist_pass", "shrunk_edge",
                                                   "shrunk_edge_gt0", "gate_pass", "won")})
        gate_evals.append(rec)
    out["placed_time"] = {
        "n_placed_tickets_since_nov10": len(placed_gate),
        "n_with_cross_250": sum(1 for r in placed_gate if r["cross_250_pos"] is not None),
        "n_gate_pass": sum(1 for r in placed_gate if r.get("gate_pass") is True),
        "n_gate_block": sum(1 for r in placed_gate if r.get("gate_pass") is False),
        "n_no_cross250": sum(1 for r in placed_gate if r["cross_250_pos"] is None),
        "n_graded_unknown_outcome": sum(1 for r in placed_gate if r.get("won") not in (True, False)),
        "gate_pass_outcomes": {
            "n_won": sum(1 for r in placed_gate if r.get("gate_pass") is True and r.get("won") is True),
            "n_lost": sum(1 for r in placed_gate if r.get("gate_pass") is True and r.get("won") is False),
        },
        "gate_block_outcomes": {
            "n_won": sum(1 for r in placed_gate if r.get("gate_pass") is False and r.get("won") is True),
            "n_lost": sum(1 for r in placed_gate if r.get("gate_pass") is False and r.get("won") is False),
        },
        "by_sport": {str(sp): {"n": int(len(x)), "n_pass": int(sum(1 for r in x.to_dict("records") if r.get("gate_pass") is True)),
                               "n_block": int(sum(1 for r in x.to_dict("records") if r.get("gate_pass") is False))}
                     for sp, x in pd.DataFrame(placed_gate).groupby("sport")} if placed_gate else {},
    }
    # compact gate eval list
    out["placed_time"]["gate_eval_records"] = [
        {k: r.get(k) for k in ("ticket", "date", "tag", "cross_250_pos", "series", "sport",
                               "whitelist_pass", "shrunk_edge", "shrunk_edge_gt0", "gate_pass", "won",
                               "whitelist_reasons", "extra")}
        for r in gate_evals
    ]
    return out


def make_md(result):
    A = []
    A.append("# FBQ-AC1228-7 — Marginal-leg winner's curse on max-gap combo legs\n")
    A.append(f"Generated: {dt.datetime.now(dt.timezone.utc).isoformat()} (research only; no live bets; holdout 2026-12-28+ excluded).\n")
    t1 = result["task1"]
    A.append("## Task 1 — Descriptives: max-gap leg vs the rest\n")
    cov = t1["coverage_all_graded"]
    A.append(f"- **All latest graded tickets since Nov 10 through Dec 27:** {cov['graded_tickets_since_nov10_through_dec27']} tickets / {cov['graded_ticket_dates']} dates; eligible ≥2-leg universe: **{cov['eligible_tickets_ge2_legs']} tickets, {cov['eligible_legs']} legs, {cov['eligible_dates']} dates** ({cov['date_min']}..{cov['date_max']}). Grade order is not build order.")
    ag = t1["all_graded"]
    c = ag["composition"]
    A.append(f"- **Top-gap leg** (n={c['top_gap']['n_legs']} tickets): hit **{100*c['top_gap']['hit']:.2f}%** vs ask **{100*c['top_gap']['ask']:.2f}%** (Δ **{100*c['top_gap']['delta_hit_ask']:+.2f}pp**); model_p **{100*c['top_gap']['model_p']:.2f}%** (hit−model **{100*c['top_gap']['delta_hit_model']:+.2f}pp**).")
    A.append(f"- **Rest** (n={c['rest']['n_legs']} legs): hit **{100*c['rest']['hit']:.2f}%** vs ask **{100*c['rest']['ask']:.2f}%** (Δ **{100*c['rest']['delta_hit_ask']:+.2f}pp**); model_p **{100*c['rest']['model_p']:.2f}%** (hit−model **{100*c['rest']['delta_hit_model']:+.2f}pp**).")
    bt = ag["bootstrap"]
    for cl in ("ticket", "game_key", "date"):
        bhit = bt[cl]["hit_ask"]; bmod = bt[cl]["hit_model"]
        if bhit:
            A.append(f"- Bootstrap ({cl}-clustered, B={B}): top−rest Δhit−ask **{100*bhit['diff']:+.2f}pp** (95% CI {100*bhit['diff_ci95'][0]:+.2f}..{100*bhit['diff_ci95'][1]:+.2f}pp, p={bhit['p_diff']:.3f}); top−rest Δhit−model **{100*bmod['diff']:+.2f}pp** (95% CI {100*bmod['diff_ci95'][0]:+.2f}..{100*bmod['diff_ci95'][1]:+.2f}pp, p={bmod['p_diff']:.3f}).")
    A.append(f"- Calibration: Brier model **{ag['calibration']['brier_model']:.4f}** vs ask **{ag['calibration']['brier_ask']:.4f}**; raw model_p−hit **{100*ag['calibration']['mean_model_minus_hit']:+.2f}pp**; top-gap model_p−hit **{100*ag['calibration']['top_gap_model_minus_hit']:+.2f}pp**.")
    A.append("- Rank profile (all sports):\n")
    A.append("| gap rank | n | hit | ask | model_p | hit−ask | hit−model |\n|---:|---:|---:|---:|---:|---:|---:|")
    for r in ag["rank_profile"]:
        A.append(f"| {r['rank']} | {r['n_legs']} | {100*r['hit']:.2f}% | {100*r['ask']:.2f}% | {100*r['model_p']:.2f}% | {100*r['delta_hit_ask']:+.2f}pp | {100*r['delta_hit_model']:+.2f}pp |")
    A.append("\n- By sport (top-gap):")
    A.append("\n| sport | n | top hit | top ask | top model | top Δhit−ask | rest Δhit−ask |\n|---|---:|---:|---:|---:|---:|---:|")
    for s in ag["by_sport"]:
        rv = s["rest_delta_hit_ask"]
        A.append(f"| {s['sport']} | {s['n_top_gap']} | {100*s['top_hit']:.1f}% | {100*s['top_ask']:.1f}% | {100*s['top_model_p']:.1f}% | {100*s['top_delta_hit_ask']:+.1f}pp | {('%+.1fpp' % (100*rv)) if rv is not None else 'NA'} |")

    bo = t1["build_order_subset"]
    bcv = bo["coverage"]
    A.append("\n### Build-order check (placement legs[] order)\n")
    A.append(f"- Matched placed tickets: {bcv['placed_tickets_matched']}; eligible ≥2-leg: **{bcv['eligible_tickets_ge2']} tickets / {bcv['eligible_legs']} legs / {bcv['dates']} dates**.")
    A.append(f"- **Hypothesis “builder appends max-gap leg last” NOT supported:** top-gap leg is last placed in **{bcv['top_gap_is_last_build_count']}/{bcv['n_tickets_with_top_gap']} = {bcv['top_gap_is_last_build_pct']:.2f}%** vs random expectation {bcv['random_expected_last_pct']:.2f}%; mean within-ticket corr(pos, gap) **{bcv['mean_within_ticket_corr_pos_gap']:+.3f}** (median {bcv['median_within_ticket_corr_pos_gap']:+.3f}; {bcv['pct_within_ticket_corr_negative']:.1f}% negative; n={bcv['n_corr_tickets']}).")
    lbt = bo["last_build"]; rlb = bo["rest_not_last_build"]
    A.append(f"- Last placed leg (n={lbt['n']}): hit {100*lbt['hit']:.2f}% vs ask {100*lbt['ask']:.2f}% (Δ {100*lbt['delta_hit_ask']:+.2f}pp); rest Δ {100*rlb['delta_hit_ask']:+.2f}pp. Top-gap subset Δ {100*bo['top_gap']['delta_hit_ask']:+.2f}pp vs rest Δ {100*bo['rest_non_top']['delta_hit_ask']:+.2f}pp.")
    bl = bo["bootstrap"]
    if bl.get("ticket", {}).get("last_build_hit_ask"):
        x = bl["ticket"]["last_build_hit_ask"]
        A.append(f"- Last build vs rest bootstrap (ticket cluster): Δ **{100*x['diff']:+.2f}pp** (95% CI {100*x['diff_ci95'][0]:+.2f}..{100*x['diff_ci95'][1]:+.2f}pp, p={x['p_diff']:.3f}).")
    A.append("- Build profile:\n")
    A.append("| group | n | hit | ask | model_p | hit−ask |\n|---|---:|---:|---:|---:|---:|")
    for x in bo["build_profile"]:
        A.append(f"| {x['group']} | {x['n_legs']} | {100*x['hit']:.2f}% | {100*x['ask']:.2f}% | {100*x['model_p']:.2f}% | {100*x['delta_hit_ask']:+.2f}pp |")

    A.append("\n## Task 2 — Walk-forward / empirical-Bayes shrinkage by selection rank\n")
    hc = result["task2"]["historical_coverage"]; fc = result["task2"]["f3_coverage"]
    A.append(f"- **Historical NBA consensus_main (real-vig, never translated_main_fair):** {hc['raw_rows']} rows / {hc['raw_games']} games / {hc['raw_dates']} dates across {hc['raw_seasons']}; after one-per-player-per-game dedupe: {hc['selection_rows_dedup_player_game']} candidates / {hc['selection_games']} games ({hc['players_per_game_mean']:.1f}/game). Hit−ask {100*hc['hit_ask_overall']:+.2f}pp; hit−fair {100*hc['hit_fair_overall']:+.2f}pp; Brier model {hc['brier_model']:.4f} vs ask {hc['brier_ask']:.4f}.")
    fp = fc["panel"]
    A.append(f"- **F3 coverage gate (NBA):** {fp['nba_ticker_sides']} ticker-sides / {fp['nba_unique_tickers']} unique tickers / **{fp['nba_dates']} ET dates** ({fp['date_min']}..{fp['date_max']}); coverage_gate_15_dates_23k_legs = **{fp['coverage_gate_15_dates_23k_legs']}**. Simulation selection pool after one-per-player-per-game dedupe: {fc['selection_rows_dedup_player_game']} candidates / {fc['selection_games']} games / {fc['selection_dates']} dates.")
    A.append("- All test-fold metrics use real asks; per-leg and joint exact taker fee = `ceil(0.07*p*(1-p)*100)/100` (bundle ROI exact; ticket ROI exact is primary); recorded combo fee `0.07*P*(1-P)` is shown only as a reference because the exact fee floor dominates tiny multi-leg ticket prices. Shrunk selection/ranking uses hierarchical-normal rank slopes EB fitted only on the training seasons; no synthetic translated_main_fair used.")
    for fname, fold in result["task2"]["folds"].items():
        A.append(f"\n### {fname}\n")
        ebeb = fold['eb_by_rank']['beta_eb']; ebr = fold['eb_by_rank']['beta_raw']
        ebv = [round(ebeb.get(str(i), ebeb.get(i)), 3) for i in range(1, 7)]
        rawv = [round(ebr.get(str(i), ebr.get(i)), 3) for i in range(1, 7)]
        A.append(f"- EB fit: beta_global {fold['eb_fit']['beta_global']:+.4f}, beta_bar {fold['eb_fit']['beta_bar']:+.4f}, tau2 {fold['eb_fit']['tau2']:.4f}, JS factor {fold['eb_fit']['js_factor']:.3f}; beta_eb ranks 1–6: {ebv}; beta_raw ranks 1–6: {rawv}.")
        if "test_seasons" in fold:
            A.append(f"- Test: seasons {fold['test_seasons']}, {fold.get('test_games','NA')} games / {fold.get('test_dates','NA')} dates / {fold.get('test_rows','NA')} selection rows.")
        elif "test_games" in fold:
            A.append(f"- Test: {fold['test_games']} games / {fold['test_dates']} dates / {fold['test_rows']} selection rows.")
        A.append("\n| k | strategy | n tickets | joint hit | mean joint ask | ticket ROI exact | ticket ROI combo | bundle ROI exact |\n|---:|---|---:|---:|---:|---:|---:|---:|")
        for k, grid in fold["grid"].items():
            for strat in ("raw", "shrunk_topk", "gate_pass", "gate_blocked"):
                s = grid.get(strat, {})
                if not s or not s.get("n_tickets"):
                    continue
                A.append(f"| {k} | {strat} | {s['n_tickets']} | {100*s['joint_hit_rate']:.2f}% | {100*s['mean_joint_ask']:.3f}% | {100*s['ticket_roi_exact_fee']:+.2f}% | {100*s['ticket_roi_recorded_combo_fee']:+.2f}% | {100*s['bundle_roi_exact_fee_from_tickets']:+.2f}% |")
        for k in fold["grid"]:
            pr = fold["grid"][k].get("paired_raw_vs_shrunk", {})
            if not pr:
                continue
            dcl = pr.get("date", {}); gcl = pr.get("cluster_raw", {})
            if dcl or gcl:
                x = dcl or gcl
                A.append(f"- k={k} paired shrunk−raw: Δjoint hit **{100*x.get('joint_hit_diff',0):+.2f}pp** (date p={x.get('joint_hit_diff_p',1):.3f}); Δticket ROI **{100*x.get('ticket_roi_diff',0):+.2f}pp** (p={x.get('ticket_roi_diff_p',1):.3f}); Δbundle ROI **{100*x.get('bundle_roi_diff',0):+.2f}pp** (p={x.get('bundle_roi_diff_p',1):.3f}).")
    ms = result["task2"]["multiplicity_summary"]
    A.append(f"\n- **Multiplicity across {ms['n_looks_formal']} formal looks** ({ms['n_looks_total']} recorded; {ms['gate_looks_excluded_small_split']} degenerate gate looks with <20 tickets on one side excluded): BH rejections at 0.05 = **{ms['n_bh_reject_0_05']}**, Holm rejections = **{ms['n_holm_reject_0_05']}**; min BH q **{ms['min_bh_q']:.3f}**, min Holm p **{ms['min_holm_p']:.3f}**, min conservative raw p **{ms['min_p_cons']:.3f}**.")
    A.append("- **Verdict Task 2:** raw model_p is badly overconfident relative to realized hit, but rank-dependent EB slopes are noisy/sign-flipping and do not deliver a reliable, BH/Holm-surviving lift in joint hit or fee-adjusted ROI at real asks in walk-forward or on F3; no EDGE.")
    t3 = result["task3"]
    d27 = t3["d27"]
    A.append("\n## Task 3 — Marginal-leg gate and D27 cards\n")
    A.append(f"- **D27 placed cards with order:** {d27['n_tickets']} tickets ({d27['n_won']} won, {d27['n_lost']} lost). Crossing-250 gate: pass {d27['cross_250_gate_pass']}, block {d27['cross_250_gate_block']}; no crossing-250: {d27['cross_250_blocked_by']['no_cross_250']}; whitelist failures among crossings: {d27['cross_250_blocked_by']['whitelist_fail']}; shrunk-edge failures: {d27['cross_250_blocked_by']['shrunk_edge_fail']}.")
    A.append(f"- Placed tickets since Nov 10 with crossing-250: {t3['placed_time']['n_with_cross_250']} / {t3['placed_time']['n_placed_tickets_since_nov10']}; gate pass {t3['placed_time']['n_gate_pass']} (graded: won {t3['placed_time']['gate_pass_outcomes']['n_won']}, lost {t3['placed_time']['gate_pass_outcomes']['n_lost']}), block {t3['placed_time']['n_gate_block']} (graded: won {t3['placed_time']['gate_block_outcomes']['n_won']}, lost {t3['placed_time']['gate_block_outcomes']['n_lost']}); unknown/ungraded outcomes {t3['placed_time']['n_graded_unknown_outcome']}.")
    A.append("\n### D27 cards (cross-250 gate and cap-before-250 counterfactual)\n")
    A.append("| tag | n legs | won | cross250 pos | cross250 series | whitelist | shrunk_edge | gate pass | cap-before-250 all hit |\n|---|---:|---|---:|---|---|---:|---|---|")
    for r in d27["tickets"]:
        c250 = r.get("cross_250_leg") or {}
        g = c250.get("gate") or {}
        cap = r.get("cap_before_250_counterfactual", {}).get("250", {})
        A.append(f"| {r.get('tag')} | {r['n_legs_placed']} | {r.get('won')} | {c250.get('pos_1based')} | {c250.get('series')} | {g.get('whitelist_pass')} | {g.get('shrunk_edge') if g.get('shrunk_edge') is None else round(g.get('shrunk_edge'),4)} | {g.get('gate_pass')} | {cap.get('legs_before_all_hit')} |")
    if t3["killer_leg_eval"]:
        A.append("\n### Actual D27 500X/1000X killer leg\n")
        for k in t3["killer_leg_eval"]:
            A.append(f"- {k['tag']} pos {k['pos_1based']}/{k['n_placed']}: {k['market_ticker']} ask {k['side_ask']} model_p {k['model_p']} gap {None if k.get('gap') is None else round(k['gap'],4)} shrunk_edge {None if k.get('shrunk_edge') is None else round(k['shrunk_edge'],4)}; whitelist {k['whitelist_pass']} (cushion {None if not k.get('extra') else round(k['extra'].get('cushion'),2)}, history_n {None if not k.get('extra') else k['extra'].get('history_n')}); gate pass **{k['gate_pass']}**.")
    A.append("\n- **Deployable fix finding:** on D27 the crossing-250 gate passed only 2 of 18 crossing cards (both losers) and blocked 16, including the crossing legs of both NBA YES90 500X/1000X cards; it stops the 500X card at the leg crossing 250X, before the later Trey Murphy 3PT miss; but the D27 1000X killer (Trey 1+ threes) was added at pos 20/129 before the 250X crossing, and it passes the AC1228-6 winner whitelist (PROT, Not listed, history_n=22, cushion −2.40 ≤ −2). Therefore the whitelist alone does **not** catch it; the operational fix is (i) cap the card at the 250X/100X target rather than adding legs after reaching it, and (ii) require every added leg in the larger card to pass shrunk_edge>0 plus whitelist. Because the deeper cards have no positive real-ask edge, this is a risk-control rule, not a deployable EDGE.")
    A.append("\n## Verdict\n- **NO EDGE** (no deployable positive-expectation strategy at real asks after exact fees and BH/Holm; the max-gap winner's-curse is a model-overconfidence phenomenon, not a tradable ask-edge).")
    A.append("- Strongest counterargument first: top-gap legs are indeed dramatically overestimated relative to raw model_p and underperform ask in the all-graded 301-ticket panel; a fade/no-top-gap selection could look attractive descriptively, but it does not survive fee-adjusted real-ask walk-forward/F3 testing or multiplicity.")
    A.append("- Next branch if NO EDGE: (1) build a real-ask PROT-series panel (F3 lacks PROT) to test protected-prop premium directly; (2) test the fade of positive model-gap legs at consensus_main/F3 real asks (NO-side or skip) with walk-forward EB and BH/Holm; (3) only use maker cash-out simulations via FBQ-400 `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` if considering maker exits; do not deploy a new live model on the strength of this descriptive result.")
    return "\n".join(A) + "\n"


def main():
    rows, latest_g, latest_p, places = read_combo_index()
    graded_rows, meta = make_graded_rows(latest_g)
    build_rows, build_meta = make_build_order_rows(latest_g, latest_p)
    t1 = task1(graded_rows, meta, build_rows, build_meta)
    hist_g, hist_d, hist_meta = prep_hist()
    f3_g, f3_d, f3_meta = prep_f3()
    t2 = task2(hist_g, hist_d, hist_meta, f3_g, f3_d, f3_meta)
    eb_hist = fit_eb(hist_g, "rk_game", 12)
    t3 = task3(build_rows, build_meta, latest_g, latest_p, latest_g, latest_p, eb_hist, hist_g)
    result = {
        "study": "FBQ-AC1228-7",
        "generated_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "guardrails": {
            "research_only": True, "holdout_start_excluded": HOLDOUT_START,
            "history_window": [MIN_DATE, MAX_DATE],
            "real_vig_source": "consensus_main only; translated_main_fair never used for ROI/EDGE",
            "fee": "per-leg exact ceil(0.07*p*(1-p)); joint ticket recorded combo fee 0.07*P*(1-P) plus exact-ceil sensitivity",
            "f3_coverage_gate": "NBA F3 panel 15+ ET dates and 23k+ ticker-sides; all 19 dates used for primary F3 OOS",
            "no_synthetic_edge": True, "no_live_actions": True,
        },
        "task1": t1, "task2": t2, "task3": t3,
    }
    OUT_JSON.write_text(json.dumps(jclean(result), indent=2, sort_keys=False))
    OUT_MD.write_text(make_md(result))
    print("wrote", OUT_JSON, OUT_MD)
    print("task1 all-graded eligible tickets", t1["coverage_all_graded"]["eligible_tickets_ge2_legs"],
          "top-gap delta", round(t1["all_graded"]["composition"]["top_gap"]["delta_hit_ask"], 4))
    print("task2 looks", t2["multiplicity_summary"])
    print("task3 d27", {k: v for k, v in t3["d27"].items() if k != "tickets"})


if __name__ == "__main__":
    main()
