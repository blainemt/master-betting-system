#!/usr/bin/env python3
"""FBQ-993 local lightweight prep: compact inputs for Agent37 and F3 coverage audit.

Read-only inputs. Writes only inside research/freebuff_runs/fbq993_work/.
"""
from __future__ import annotations

import glob
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

ROOT = Path("/workspace/master-betting")
OUT = ROOT / "research/freebuff_runs"
WORK = OUT / "fbq993_work"
IN = WORK / "agent37_in"
IN.mkdir(parents=True, exist_ok=True)
T0 = time.time()


def log(msg):
    print(f"[{time.time() - T0:6.1f}s] {msg}", flush=True)


def build_box_inputs():
    log("building compact player_box 2022-2027")
    cols = [
        "game_id", "game_date", "season", "team_abbrev", "team_id", "player_id",
        "player_name", "position", "goals", "assists", "points",
        "power_play_goals", "shots_on_goal", "toi", "saves",
        "shots_against", "starter", "decision",
    ]
    parts = []
    for s in range(2022, 2028):
        f = ROOT / f"data/lake/sport=nhl/table=player_box/season={s}/part.parquet"
        if not f.exists():
            log(f"missing box {f}")
            continue
        d = pq.read_table(f, columns=cols).to_pandas()
        parts.append(d)
    box = pd.concat(parts, ignore_index=True)
    box["gid"] = box["game_id"].astype(str)
    box["pid"] = box["player_id"].astype(str)
    box["date"] = box["game_date"].astype(str)
    box.to_parquet(IN / "nhl_player_box_2022_2027.parquet", index=False)
    log(f"box rows={len(box)} dates={box.date.min()}..{box.date.max()}")

    log("building compact moneypuck 2022-2026")
    mp_cols = [
        "gameId", "gameDate", "season", "team", "situation",
        "xGoalsFor", "goalsFor", "highDangerShotsFor", "reboundsFor",
        "xGoalsAgainst", "goalsAgainst", "playoffGame",
    ]
    mparts = []
    for s in range(2022, 2027):
        f = ROOT / f"data/lake/sport=nhl/table=moneypuck_games/season={s}/part.parquet"
        if not f.exists():
            log(f"missing moneypuck {f}")
            continue
        d = pq.read_table(f, columns=mp_cols).to_pandas()
        d = d[d["situation"].astype(str).str.lower() == "all"]
        mparts.append(d)
    mp = pd.concat(mparts, ignore_index=True)
    mp.to_parquet(IN / "nhl_moneypuck_2022_2026.parquet", index=False)
    log(f"moneypuck rows={len(mp)} games={mp.gameId.nunique()}")


def build_f3():
    log("loading results map and scanning quote_time_log (KXNHLPTS + global audit)")
    results = {}
    with open(ROOT / "research/forward_tracker/results.jsonl") as fh:
        for line in fh:
            if not line.strip():
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            t = o.get("ticker")
            r = o.get("result")
            if t and r in ("yes", "no"):
                results[t] = r
    log(f"results yes/no tickers={len(results)}")

    files = sorted(glob.glob(str(ROOT / "research/model_continuous/quote_time_log/log/snap_*.parquet")))
    log(f"quote files={len(files)}")
    kcols = [
        "snapshot_ts_utc", "game_start_utc", "game_date_pt", "game_id", "ticker",
        "event_ticker", "player", "team", "line", "side", "ask", "bid", "mid",
        "minutes_to_tip", "pregame", "ask_valid", "kalshi_title", "yes_sub_title",
        "series", "sport",
    ]
    kparts = []
    # global ticker -> (sport, game_start_utc) for pregame rows
    glob_tick = {}
    for i, f in enumerate(files):
        t = pq.read_table(f, columns=kcols).to_pandas()
        # KXNHLPTS rows
        k = t[
            (t["sport"] == "NHL")
            & (t["series"] == "KXNHLPTS")
            & (t["pregame"] == True)  # noqa: E712
            & (t["ask_valid"] == True)  # noqa: E712
        ].copy()
        if len(k):
            k = k[
                k["minutes_to_tip"].between(5.0, 240.0)
                & k["ask"].notna() & k["bid"].notna()
                & (k["ask"] > 0) & (k["ask"] < 1)
                & ((k["ask"] - k["bid"]) <= 0.05 + 1e-9)
            ]
            if len(k):
                kparts.append(k)
        # global pregame ticker map for coverage audit (streaming)
        g = t[t["pregame"] == True]  # noqa: E712
        if len(g):
            for tk, sp, gsu in zip(
                g["ticker"].to_numpy(), g["sport"].to_numpy(), g["game_start_utc"].to_numpy()
            ):
                if tk not in glob_tick:
                    glob_tick[tk] = (sp, gsu)
        if (i + 1) % 100 == 0:
            log(f"scanned {i+1}/{len(files)} files krows={sum(len(x) for x in kparts)}")

    kd = pd.concat(kparts, ignore_index=True)
    log(f"KXNHLPTS filtered snapshot rows={len(kd)}")
    kd = kd.sort_values(["ticker", "side", "minutes_to_tip", "snapshot_ts_utc"],
                        ascending=[True, True, True, False])
    kd["_dist"] = (kd["minutes_to_tip"].to_numpy(float) - 30.0)
    kd["_absdist"] = np.abs(kd["_dist"].to_numpy(float))
    kd = kd.sort_values(["ticker", "side", "_absdist", "snapshot_ts_utc"],
                        ascending=[True, True, True, False])
    kd = kd.drop_duplicates(["ticker", "side"], keep="first").copy()
    kd["result"] = kd["ticker"].map(results)
    kd = kd[kd["result"].notna()].copy()
    # ET slate date from UTC game start timestamp
    gs = pd.to_datetime(kd["game_start_utc"], utc=True, errors="coerce")
    kd["et_date"] = gs.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    kd = kd[(kd["et_date"] != "2026-11-28") & (kd["et_date"] != "2026-11-29")].copy()
    keep = [
        "snapshot_ts_utc", "game_start_utc", "game_date_pt", "game_id", "ticker",
        "event_ticker", "player", "team", "line", "side", "ask", "bid", "mid",
        "minutes_to_tip", "pregame", "ask_valid", "kalshi_title", "yes_sub_title",
        "et_date", "result",
    ]
    kd[keep].to_parquet(IN / "f3_kxnhlpts_side.parquet", index=False)
    log(f"KXNHLPTS side rows={len(kd)} tickers={kd.ticker.nunique()} dates={kd.et_date.nunique()}")

    # Global F3 coverage audit: quote tickers joined to finalized results
    log("global F3 coverage audit")
    gt = pd.DataFrame(
        [(tk, sp, gsu) for tk, (sp, gsu) in glob_tick.items()],
        columns=["ticker", "sport", "game_start_utc"],
    )
    gt["result"] = gt["ticker"].map(results)
    gt = gt[gt["result"].notna()].copy()
    gts = pd.to_datetime(gt["game_start_utc"], utc=True, errors="coerce")
    gt["et_date"] = gts.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    # audit window 2026-12-03..2026-12-27 (canonical split); also report full Dec
    def summarize(d):
        return {
            "tickers": int(len(d)),
            "dates": int(d["et_date"].nunique()),
            "min": str(d["et_date"].min()),
            "max": str(d["et_date"].max()),
        }
    full_dec = gt[gt["et_date"].between("2026-12-01", "2026-12-31")]
    audit = gt[gt["et_date"].between("2026-12-03", "2026-12-27")]
    by_sport = []
    for sp, grp in audit.groupby("sport"):
        by_sport.append({"sport": sp, **summarize(grp)})
    nhl = audit[audit["sport"] == "NHL"]
    cov = {
        "quote_files": len(files),
        "global_full_dec": summarize(full_dec),
        "global_audit_window_12_03_27": summarize(audit),
        "global_gate_dates_15": bool(audit["et_date"].nunique() >= 15),
        "global_gate_legs_23k": bool(len(audit) >= 23000),
        "global_gate_pass": bool(audit["et_date"].nunique() >= 15 and len(audit) >= 23000),
        "by_sport_audit": by_sport,
        "nhl_audit": summarize(nhl),
    }
    (IN / "f3_coverage_audit.json").write_text(json.dumps(cov, indent=2))
    log(f"F3 coverage audit={json.dumps(cov)}")


def copy_static():
    import shutil
    pairs = [
        (OUT / "fs_nhl_contracts_features.parquet", IN / "fs_nhl_contracts_features.parquet"),
        (OUT / "fbq_gfat_b2b_unders_work/saves_dabble.parquet", IN / "saves_dabble.parquet"),
        (OUT / "gh039_work/inputs/sharp_cons_f3.parquet", IN / "sharp_cons_f3.parquet"),
        (OUT / "fbq911_canonical_dec2026_split.json", IN / "fbq911_canonical_dec2026_split.json"),
        (WORK / "preregistration.json", IN / "preregistration.json"),
    ]
    for src, dst in pairs:
        if src.exists():
            shutil.copy2(src, dst)
            log(f"copied {src.name} -> {dst}")
        else:
            log(f"WARN missing static {src}")


if __name__ == "__main__":
    build_box_inputs()
    build_f3()
    copy_static()
    log("DONE PREP")
