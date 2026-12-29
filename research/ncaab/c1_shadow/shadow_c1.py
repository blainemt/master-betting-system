#!/usr/bin/env python3
"""Standalone paper-only NCAAB C1 defensive calibration shadow logger.

Per MR-68 (bffde90c9) and CoS-059:
- C1-C4 is a DEFENSIVE CALIBRATION FIX ONLY (parity with ask; no demonstrated edge).
- NO-GO for live wiring or shadow-wiring into any decision path.
- Logs p_c1_shadow_yes in a strictly separate JSONL file with separate column names;
  never touches live models, calibration files, DBs, or capture loops.
- Fails closed when forecast or quote freshness gates fail, or when a game lacks a
  Kalshi ladder anchor (>=3 two-sided strikes with mid in (0.03, 0.97)).
"""
import argparse
import collections
import glob
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
CAP = ROOT / "research/ncaab/capture"
sys.path.insert(0, str(ROOT / "research/cbb"))
sys.path.insert(0, str(CAP))

from build_event_map import name_key, team_from  # noqa: E402
from model import gt_probability  # noqa: E402

SERIES_FULL = ("KXNCAAMBGAME", "KXNCAAMBSPREAD", "KXNCAAMBTOTAL")


def read_tail_quotes(path: Path, tail_bytes: int = 2_500_000):
    """Memory-lean tail read of quotes.jsonl; returns records from the latest run_id."""
    with open(path, "rb") as f:
        f.seek(0, 2)
        size = f.tell()
        start = max(0, size - tail_bytes)
        f.seek(start)
        raw = f.read().decode("utf-8", errors="replace")
    lines = raw.splitlines()
    if start > 0 and lines:
        lines = lines[1:]
    recs = []
    for line in lines:
        line = line.strip()
        if not line:
            continue
        try:
            d = json.loads(line)
        except Exception:
            continue
        recs.append(d)
    if not recs:
        return None, []
    run_ids = sorted({r.get("run_id") for r in recs if r.get("run_id")})
    if not run_ids:
        return None, []
    latest_run = run_ids[-1]
    return latest_run, [r for r in recs if r.get("run_id") == latest_run]


def parse_price(r, key_short, key_dollars):
    v = r.get(key_short)
    if v is None:
        v = r.get(key_dollars)
    try:
        x = float(v)
    except (TypeError, ValueError):
        return np.nan
    return x if np.isfinite(x) else np.nan


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--out", default=str(HERE / "shadow_log.jsonl"))
    ap.add_argument("--params", default=str(HERE / "c1_params_pre_dec3.json"))
    ap.add_argument("--tail-bytes", type=int, default=2_500_000)
    args = ap.parse_args()

    now = datetime.now(timezone.utc)
    params = json.loads(Path(args.params).read_text())
    gates = params["freshness_gates"]
    maj = set(params["major_conference_ids"])
    c1m_coef = np.asarray(params["C1_margin"], float)
    c1t_coef = np.asarray(params["C1_total"], float)
    sd_c1_m = float(params["sd_c1_margin"])
    sd_c1_t = float(params["sd_c1_total"])

    # 1. Latest frozen forecast snapshot + freshness gate
    fc_files = sorted(glob.glob(str(CAP / "forecasts/forecast_*.parquet")))
    if not fc_files:
        print(json.dumps({"status": "FAIL_CLOSED", "reason": "no_forecast_files"}))
        return 2
    fc_path = Path(fc_files[-1])
    fc = pd.read_parquet(fc_path)
    fc_ts = pd.to_datetime(fc["forecast_created_at"], utc=True).max()
    fc_age_h = (now - fc_ts.to_pydatetime()).total_seconds() / 3600.0
    if fc_age_h > gates["max_forecast_age_hours"]:
        print(json.dumps({
            "status": "FAIL_CLOSED",
            "reason": "stale_forecast",
            "forecast_file": fc_path.name,
            "forecast_age_h": round(fc_age_h, 3),
        }))
        return 0
    fc["game_id"] = fc["game_id"].astype(str)
    fc_map = {r["game_id"]: r for _, r in fc.iterrows()}

    # 2. Coaching pace lookup (read-only; optional feature, defaults to 0.0)
    cp_map = {}
    cp_path = ROOT / "research/ncaab/coaching_pace_look/factor_frame_ext.parquet"
    if cp_path.exists():
        cp = pd.read_parquet(cp_path, columns=["game_id", "coaching_pace"])
        cp["game_id"] = cp["game_id"].astype(str)
        cp = cp.dropna(subset=["coaching_pace"]).drop_duplicates("game_id", keep="last")
        cp_map = dict(zip(cp["game_id"], cp["coaching_pace"].astype(float)))

    # 3. Event map + latest quote run_id + freshness gate
    emap = json.loads((CAP / "event_game_map.json").read_text())
    run_id, raw_quotes = read_tail_quotes(CAP / "quotes.jsonl", args.tail_bytes)
    if not raw_quotes:
        print(json.dumps({"status": "FAIL_CLOSED", "reason": "no_tail_quotes"}))
        return 2

    obs_max = max(pd.Timestamp(r["observed_at"]).to_pydatetime() for r in raw_quotes if r.get("observed_at"))
    q_age_m = (now - obs_max).total_seconds() / 60.0
    if q_age_m > gates["max_quote_age_minutes"]:
        print(json.dumps({
            "status": "FAIL_CLOSED",
            "reason": "stale_quotes",
            "run_id": run_id,
            "quote_age_min": round(q_age_m, 2),
        }))
        return 0

    # 4. Existing dedup keys
    out_path = Path(args.out)
    seen = set()
    if out_path.exists():
        with open(out_path) as f:
            for line in f:
                try:
                    d = json.loads(line)
                    seen.add((d.get("ticker"), d.get("run_id")))
                except Exception:
                    continue

    # 5. Filter & parse full-game pre-tip two-sided quotes
    drop = collections.Counter()
    parsed = []
    for r in raw_quotes:
        s = r.get("series") or (r.get("ticker", "").split("-")[0])
        if s not in SERIES_FULL:
            continue
        et = r.get("event_ticker", "")
        if "-" not in et:
            drop["bad_event_ticker"] += 1
            continue
        code = et.split("-", 1)[1]
        gid = (emap.get(code) or {}).get("game_id")
        if gid is None:
            drop["unmapped_event"] += 1
            continue
        gid = str(gid)
        fr = fc_map.get(gid)
        if fr is None:
            drop["no_forecast"] += 1
            continue
        start = pd.Timestamp(fr["start_utc"])
        obs = pd.Timestamp(r["observed_at"])
        if obs >= start:
            drop["post_tip"] += 1
            continue
        if (now - obs.to_pydatetime()).total_seconds() / 60.0 > gates["max_quote_age_minutes"]:
            drop["stale_contract"] += 1
            continue
        ya = parse_price(r, "ya", "yes_ask_dollars")
        yb = parse_price(r, "yb", "yes_bid_dollars")
        if not (np.isfinite(ya) and np.isfinite(yb) and 0.0 < yb < ya < 1.0):
            drop["not_two_sided"] += 1
            continue
        mid = 0.5 * (ya + yb)
        side = np.nan
        if s in ("KXNCAAMBGAME", "KXNCAAMBSPREAD"):
            team = team_from(s, r.get("title"), r.get("yes_sub_title"))
            if not team:
                drop["team_unresolved"] += 1
                continue
            nk = name_key(team)
            hk = {name_key(fr[f"home_{x}"]) for x in ("name", "display", "abbr") if pd.notna(fr[f"home_{x}"])}
            ak = {name_key(fr[f"away_{x}"]) for x in ("name", "display", "abbr") if pd.notna(fr[f"away_{x}"])}
            if (nk in hk) == (nk in ak):
                drop["team_ambiguous"] += 1
                continue
            side = 1.0 if nk in hk else -1.0
        strike = r.get("floor_strike")
        strike = float(strike) if strike is not None else np.nan
        if s in ("KXNCAAMBSPREAD", "KXNCAAMBTOTAL") and not np.isfinite(strike):
            drop["missing_strike"] += 1
            continue
        parsed.append({
            "ticker": r["ticker"],
            "series": s,
            "game_id": gid,
            "start_utc": start.isoformat(),
            "pt_date": start.tz_convert("America/Los_Angeles").strftime("%Y-%m-%d"),
            "observed_at": obs.isoformat(),
            "ya": ya,
            "yb": yb,
            "mid": mid,
            "side": side,
            "strike": strike,
        })

    if not parsed:
        print(json.dumps({"status": "OK_NO_QUALIFYING_QUOTES", "run_id": run_id, "forecast_age_h": round(fc_age_h, 3), "quote_age_min": round(q_age_m, 2), "drop": dict(drop)}))
        return 0

    df = pd.DataFrame(parsed)

    # 6. Per-game Kalshi ladder anchors (fail closed if missing)
    rows_out = []
    for gid, g in df.groupby("game_id"):
        fr = fc_map[gid]
        sd_m_off = float(fr["sd_margin"])
        sd_t_off = float(fr["sd_total"])
        mu_m_off = float(fr["mean_margin"])
        mu_t_off = float(fr["mean_total"])

        sp_lad = g[(g["series"] == "KXNCAAMBSPREAD") & (g["mid"] > gates["ladder_mid_min"]) & (g["mid"] < gates["ladder_mid_max"])]
        to_lad = g[(g["series"] == "KXNCAAMBTOTAL") & (g["mid"] > gates["ladder_mid_min"]) & (g["mid"] < gates["ladder_mid_max"])]
        anc_m = float(np.median(sp_lad["side"] * (sp_lad["strike"] + 0.5 - sd_m_off * norm.ppf(1.0 - sp_lad["mid"])))) if len(sp_lad) >= gates["min_ladder_strikes"] else np.nan
        anc_t = float(np.median(to_lad["strike"] + 0.5 - sd_t_off * norm.ppf(1.0 - to_lad["mid"]))) if len(to_lad) >= gates["min_ladder_strikes"] else np.nan

        hc = float(fr["home_conference"]) if pd.notna(fr["home_conference"]) else np.nan
        ac = float(fr["away_conference"]) if pd.notna(fr["away_conference"]) else np.nan
        hm = np.isfinite(hc) and (hc in maj)
        am = np.isfinite(ac) and (ac in maj)
        maj_ind = 1.0 if (hm and not am and np.isfinite(ac)) else (-1.0 if (am and not hm and np.isfinite(hc)) else 0.0)
        d1x_sign = -1.0 if (not np.isfinite(hc) and np.isfinite(ac)) else (1.0 if (not np.isfinite(ac) and np.isfinite(hc)) else 0.0)
        d1x = 1.0 if d1x_sign != 0.0 else 0.0
        neu = float(bool(fr["neutral"]))
        early = 1.0 if float(fr["min_games"]) < 5.0 else 0.0
        cp_val = float(cp_map.get(gid, 0.0))

        mu_m_c1 = np.nan
        mu_t_c1 = np.nan
        if np.isfinite(anc_m):
            xm = np.array([1.0, mu_m_off - anc_m, maj_ind, neu, d1x_sign, early], float)
            mu_m_c1 = float(anc_m + xm @ c1m_coef)
        if np.isfinite(anc_t):
            xt = np.array([1.0, mu_t_off - anc_t, neu, d1x, early, cp_val], float)
            mu_t_c1 = float(anc_t + xt @ c1t_coef)

        for _, q in g.iterrows():
            s = q["series"]
            key = (q["ticker"], run_id)
            if key in seen:
                drop["already_logged"] += 1
                continue
            if s in ("KXNCAAMBGAME", "KXNCAAMBSPREAD"):
                if not np.isfinite(mu_m_c1):
                    drop["no_margin_ladder_anchor"] += 1
                    continue
                if s == "KXNCAAMBGAME":
                    p_off_h = float(gt_probability(mu_m_off, sd_m_off, 0, no_ties=True))
                    p_off = p_off_h if q["side"] == 1.0 else (1.0 - p_off_h)
                    p_c1_h = float(gt_probability(mu_m_c1, sd_c1_m, 0, no_ties=True))
                    p_c1 = p_c1_h if q["side"] == 1.0 else (1.0 - p_c1_h)
                else:
                    p_off = float(gt_probability(q["side"] * mu_m_off, sd_m_off, q["strike"]))
                    p_c1 = float(gt_probability(q["side"] * mu_m_c1, sd_c1_m, q["strike"]))
            else:
                if not np.isfinite(mu_t_c1):
                    drop["no_total_ladder_anchor"] += 1
                    continue
                p_off = float(gt_probability(mu_t_off, sd_t_off, q["strike"]))
                p_c1 = float(gt_probability(mu_t_c1, sd_c1_t, q["strike"]))

            rows_out.append({
                "logged_at": now.isoformat(),
                "run_id": run_id,
                "game_id": gid,
                "pt_date": q["pt_date"],
                "start_utc": q["start_utc"],
                "ticker": q["ticker"],
                "series": s,
                "side": None if np.isnan(q["side"]) else int(q["side"]),
                "strike": None if np.isnan(q["strike"]) else float(q["strike"]),
                "ya": round(float(q["ya"]), 4),
                "yb": round(float(q["yb"]), 4),
                "mid": round(float(q["mid"]), 4),
                "quote_observed_at": q["observed_at"],
                "forecast_created_at": str(fr["forecast_created_at"]),
                "p_official_yes": round(p_off, 6),
                "p_c1_shadow_yes": round(p_c1, 6),
                "mu_m_off": round(mu_m_off, 4),
                "mu_m_anc": None if not np.isfinite(anc_m) else round(anc_m, 4),
                "mu_m_c1": None if not np.isfinite(mu_m_c1) else round(mu_m_c1, 4),
                "sd_m_c1": round(sd_c1_m, 4),
                "mu_t_off": round(mu_t_off, 4),
                "mu_t_anc": None if not np.isfinite(anc_t) else round(anc_t, 4),
                "mu_t_c1": None if not np.isfinite(mu_t_c1) else round(mu_t_c1, 4),
                "sd_t_c1": round(sd_c1_t, 4),
                "anchor_source": "kalshi_ladder",
                "cp_source": "factor_frame_ext" if gid in cp_map else "missing_zero",
                "params_source": "MR-68_pre_dec3",
                "params_train_max_date": params["train_max_date"],
                "label": "PAPER_SHADOW_CAL_ONLY_NO_LIVE_WIRING",
            })

    if not args.dry_run and rows_out:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with open(out_path, "a") as f:
            for row in rows_out:
                f.write(json.dumps(row) + "\n")

    summary = {
        "status": "OK",
        "dry_run": args.dry_run,
        "run_id": run_id,
        "forecast_file": fc_path.name,
        "forecast_age_h": round(fc_age_h, 3),
        "quote_age_min": round(q_age_m, 2),
        "logged_rows": len(rows_out),
        "games": len({r["game_id"] for r in rows_out}),
        "per_series": dict(collections.Counter(r["series"] for r in rows_out)),
        "drop": dict(drop),
    }
    if rows_out:
        off_abs = float(np.mean([abs(r["p_official_yes"] - r["mid"]) for r in rows_out]))
        c1_abs = float(np.mean([abs(r["p_c1_shadow_yes"] - r["mid"]) for r in rows_out]))
        summary["mean_abs_p_official_minus_mid"] = round(off_abs, 4)
        summary["mean_abs_p_c1_minus_mid"] = round(c1_abs, 4)
        summary["pt_dates"] = sorted({r["pt_date"] for r in rows_out})
        summary["sample_games"] = sorted({r["game_id"] for r in rows_out})
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
