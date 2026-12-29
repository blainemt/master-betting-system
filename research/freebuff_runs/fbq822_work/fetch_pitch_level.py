#!/usr/bin/env python3
"""FBQ-822 pitch-level fetch: Baseball Savant daily CSV -> compact per-season parquet.

Research only. Network fetch of public Savant statcast_search CSV (same endpoint as
fbq529_work/fetch_statcast_agg.py). Raw CSVs are streamed and discarded; only compact
derived files are written under research/freebuff_runs/fbq822_work/:

  takes_{y}.parquet    taken pitches (called_strike / ball / blocked_ball) with signed
                       ball-touch edge distance d_in, nearest rulebook edge, geometry
  pitmix_{y}.parquet   (game_pk, pitcher, pitch_type) counts over ALL pitches (mix share)
  gamepitch_{y}.parquet per-game pitch/take totals
  anchor.json          HBP plate_x means by batter stand (batter-relative side anchor)

No SQLite, no trading APIs, no writes outside fbq822_work/. Peak RAM ~ a few hundred MB.
"""
from __future__ import annotations

import io
import json
import os
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import numpy as np
import pandas as pd
import requests

HERE = Path(__file__).resolve().parent
WORK529 = HERE.parent / "fbq529_work"
SEASONS = [2023, 2024, 2025, 2026]
WORKERS = 8
HALF_PLATE_IN = 8.5          # 17-inch rulebook plate, half width
BALL_R_IN = 1.45             # official baseball radius (inches)
TAKE_DESCS = ("called_strike", "ball", "blocked_ball")
URL = (
    "https://baseballsavant.mlb.com/statcast_search/csv?all=true&hfPT=&hfAB=&hfBBT=&hfPR=&hfZ=&stadium=&hfBBL=&hfNewZones="
    "&hfGT=R%7C&hfC=&hfSea={y}%7C&hfSit=&player_type=pitcher&hfOuts=&opponent=&pitcher_throws=&batter_stands=&hfSA="
    "&game_date_gt={d}&game_date_lt={d}&hfInfield=&team=&position=&hfOutfield=&hfRO=&home_road=&hfFlag=&hfPull=&metric_1=&hfInn="
    "&min_pitches=0&min_results=0&group_by=name&sort_col=pitches&player_event_sort=h_launch_speed&sort_order=desc&min_abs=0&type=details"
)
KEEP = [
    "game_pk", "game_date", "pitcher", "stand", "pitch_type", "description", "events",
    "plate_x", "plate_z", "sz_top", "sz_bot", "zone",
]
SESS = requests.Session()
SESS.headers["User-Agent"] = "Mozilla/5.0 (research; fbq822)"


def fetch_day(y: int, d: str) -> tuple[str, str | None]:
    url = URL.format(y=y, d=d)
    for i in range(6):
        try:
            r = SESS.get(url, timeout=120)
            if r.status_code == 200:
                return d, r.text
            if r.status_code in (429, 500, 502, 503, 504):
                time.sleep(4 * (i + 1))
                continue
            time.sleep(2)
        except requests.RequestException:
            time.sleep(4 * (i + 1))
    return d, None


def signed_edge_distance(df: pd.DataFrame) -> pd.DataFrame:
    """Signed distance d (inches) from ball center to the rounded ball-touch boundary.

    Positive d > 0: ball center inside the halo (true strike).
    Negative d < 0: ball center outside (true ball).
    Halo = rulebook box (+-8.5in x [sz_bot, sz_top]) Minkowski disk(1.45in).
    """
    x = df["plate_x"].to_numpy(float) * 12.0
    z = df["plate_z"].to_numpy(float) * 12.0
    top = df["sz_top"].to_numpy(float) * 12.0
    bot = df["sz_bot"].to_numpy(float) * 12.0
    dx_out = np.maximum(0.0, np.abs(x) - HALF_PLATE_IN)
    dy_out = np.maximum(0.0, np.maximum(bot - z, z - top))
    outside = (dx_out > 0) | (dy_out > 0)
    dist_out = np.hypot(dx_out, dy_out)
    depth = np.minimum.reduce([HALF_PLATE_IN - np.abs(x), z - bot, top - z])
    sd_core = np.where(outside, -dist_out, depth)
    d_in = BALL_R_IN + sd_core
    # nearest rulebook edge (for per-edge difficulty curves)
    e_top = np.abs(z - top)
    e_bot = np.abs(z - bot)
    e_xp = np.abs(x - HALF_PLATE_IN)
    e_xn = np.abs(x + HALF_PLATE_IN)
    stack = np.vstack([e_top, e_bot, e_xp, e_xn])
    idx = np.argmin(stack, axis=0)
    edge = np.array(["top", "bot", "xpos", "xneg"], dtype=object)[idx]
    out = df.copy()
    out["d_in"] = d_in.astype(np.float32)
    out["true_strike"] = (d_in > 0)
    out["nearest_edge"] = pd.Categorical(edge, categories=["top", "bot", "xpos", "xneg"])
    return out


def process_day(txt: str | None):
    if not txt or len(txt) < 500:
        return None, None, None, None
    try:
        df = pd.read_csv(io.StringIO(txt), usecols=lambda c: c in KEEP, low_memory=False)
    except Exception:
        return None, None, None, None
    if df.empty or "game_pk" not in df.columns or df["game_pk"].isna().all():
        return None, None, None, None
    df = df.dropna(subset=["game_pk", "plate_x", "plate_z", "sz_top", "sz_bot"]).copy()
    if df.empty:
        return None, None, None, None
    df["game_pk"] = df["game_pk"].astype(np.int64)
    df["pitcher"] = pd.to_numeric(df["pitcher"], errors="coerce")
    df = df.dropna(subset=["pitcher"])
    df["pitcher"] = df["pitcher"].astype(np.int64)
    df["zone"] = pd.to_numeric(df["zone"], errors="coerce").astype(np.float32)

    # all-pitch pitch-type mix (thrown mix, not take-only)
    mix = (
        df.groupby(["game_pk", "pitcher", "pitch_type"], observed=True)
        .size().rename("n").reset_index()
    )
    gsum = (
        df.groupby("game_pk", observed=True)
        .agg(pitches=("game_pk", "size"))
        .reset_index()
    )

    # HBP anchor rows (batter side -> plate_x sign)
    hbp = df.loc[df["events"].eq("hit_by_pitch"), ["stand", "plate_x"]]

    takes = df.loc[df["description"].isin(TAKE_DESCS)].copy()
    if takes.empty:
        return mix, gsum, hbp, None
    takes = signed_edge_distance(takes)
    keeps = [
        "game_pk", "game_date", "pitcher", "stand", "pitch_type", "description", "events",
        "plate_x", "plate_z", "sz_top", "sz_bot", "zone", "d_in", "true_strike", "nearest_edge",
    ]
    takes = takes[keeps]
    return mix, gsum, hbp, takes


def process_season(y: int) -> str:
    out_takes = HERE / f"takes_{y}.parquet"
    out_mix = HERE / f"pitmix_{y}.parquet"
    out_gp = HERE / f"gamepitch_{y}.parquet"
    if out_takes.exists() and out_mix.exists() and out_gp.exists():
        return f"{y}: exists, skip"
    g = pd.read_parquet(WORK529 / f"games_{y}.parquet", columns=["official_date", "game_type"])
    dates = sorted(g.loc[g.game_type.eq("R"), "official_date"].astype(str).unique().tolist())
    t0 = time.time()
    mixes, gms, hbps, takes = [], [], [], []
    failed = []
    with ThreadPoolExecutor(WORKERS) as ex:
        futs = {ex.submit(fetch_day, y, d): d for d in dates}
        for n, fut in enumerate(as_completed(futs), 1):
            d = futs[fut]
            try:
                _, txt = fut.result()
            except Exception:
                txt = None
            if txt is None:
                failed.append(d)
            else:
                mix, gsum, hbp, tk = process_day(txt)
                if mix is not None:
                    mixes.append(mix)
                    gms.append(gsum)
                    if hbp is not None and len(hbp):
                        hbps.append(hbp)
                    if tk is not None:
                        takes.append(tk)
            if n % 40 == 0:
                print(f"{y}: {n}/{len(dates)} days, {round(time.time() - t0)}s, failed={len(failed)}", flush=True)
    # one retry pass for failed days
    if failed:
        print(f"{y}: retry {len(failed)} failed days", flush=True)
        retry = []
        for d in failed:
            _, txt = fetch_day(y, d)
            if txt is None:
                retry.append(d)
                continue
            mix, gsum, hbp, tk = process_day(txt)
            if mix is not None:
                mixes.append(mix)
                gms.append(gsum)
                if hbp is not None and len(hbp):
                    hbps.append(hbp)
                if tk is not None:
                    takes.append(tk)
        failed = retry
    if not takes:
        return f"{y}: ERROR no takes, failed={failed}"
    tk = pd.concat(takes, ignore_index=True)
    for c in ("stand", "pitch_type", "description", "events", "game_date"):
        tk[c] = tk[c].astype("category")
    tk.to_parquet(out_takes, index=False, compression="zstd")
    pd.concat(mixes, ignore_index=True).to_parquet(out_mix, index=False, compression="zstd")
    pd.concat(gms, ignore_index=True).drop_duplicates("game_pk").to_parquet(out_gp, index=False, compression="zstd")
    if hbps:
        h = pd.concat(hbps, ignore_index=True)
        anchor = h.groupby("stand")["plate_x"].agg(["mean", "count"]).to_dict("index")
    else:
        anchor = {}
    (HERE / f"anchor_{y}.json").write_text(json.dumps(
        {k: {"mean_x": float(v["mean"]), "n": int(v["count"])} for k, v in anchor.items()}, indent=1))
    return f"{y}: takes={len(tk)} games={tk.game_pk.nunique()} failed={failed} sec={round(time.time() - t0)}"


def main():
    for y in SEASONS:
        msg = process_season(y)
        print(msg, flush=True)
    anchors = {}
    for y in SEASONS:
        p = HERE / f"anchor_{y}.json"
        if p.exists():
            anchors[str(y)] = json.loads(p.read_text())
    (HERE / "anchor.json").write_text(json.dumps(anchors, indent=1))
    print("DONE", flush=True)


if __name__ == "__main__":
    main()
