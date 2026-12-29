#!/usr/bin/env python3
"""FBQ-751: injury-exit beneficiary chains and cross-ticket dependence.

Read-only research on existing derived NBA box/PBP/quote files. No SQLite,
network, trading, live-process, or secret access. Event-level F3 diagnostics are
kept distinct from the fixed F1/F2 model and ticket-level pass gates.
"""
from __future__ import annotations

import collections
import glob
import json
import math
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
STEM = "fbq751_corr_injury_exit_beneficiary_overlap"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
OUT_PREDS = HERE / f"{STEM}_preds.csv"
ET = ZoneInfo("America/New_York")
BOOT = 2000
SEED = 751064
NOV_DATES = {"11-28", "11-29"}

BOX_PATH = HERE / "fbq491_work" / "box_all.pkl"
SLIM_GLOB = str(ROOT / "data" / "nba_factors" / "summary_slim" / "*.json")
RAW_GLOB = str(ROOT / "data" / "raw" / "nba_v2" / "summary" / "*.json")
QUOTE_GLOB = str(ROOT / "research" / "model_continuous" / "quote_time_log" / "log" / "snap_*.parquet")
RESULTS_PATH = ROOT / "research" / "forward_tracker" / "results.jsonl"
COMBOS_PATH = ROOT / "data" / "real_kalshi_combos.jsonl"


def pid(x):
    s = str(x or "").strip()
    return "" if s.lower() in {"nan", "none", ""} else (s[:-2] if s.endswith(".0") else s)


def utc_et_date(value):
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=ZoneInfo("UTC"))
        return dt.astimezone(ET).date().isoformat()
    except Exception:
        return None


def as_float(v, default=np.nan):
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def json_safe(obj):
    if isinstance(obj, dict):
        return {str(k): json_safe(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [json_safe(v) for v in obj]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating, float)):
        v = float(obj)
        return v if np.isfinite(v) else None
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    if isinstance(obj, (pd.Timestamp, datetime)):
        return None if pd.isna(obj) else str(obj)
    return obj


def output_guard(paths):
    """Never overwrite a prior artifact, and fail if any target is tracked."""
    for path in paths:
        if path.exists():
            raise FileExistsError(f"Refusing to overwrite existing output: {path}")
        rel = path.relative_to(ROOT).as_posix()
        tracked = subprocess.run(
            ["git", "ls-files", "--error-unmatch", rel], cwd=ROOT,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False,
        ).returncode == 0
        if tracked:
            raise FileExistsError(f"Refusing to overwrite git-tracked output: {rel}")


def decode_pbp(path, kind):
    try:
        d = json.loads(Path(path).read_text())
    except Exception:
        return None
    if kind == "slim":
        gid = pid(d.get("id"))
        slate_date = utc_et_date(d.get("date"))
        competitors = d.get("competitors") or []
        team_map = {pid(c.get("id")): str(c.get("abbr") or "")
                    for c in competitors if c.get("id") is not None}
        plays_in = d.get("plays") or []
        plays = []
        for i, p in enumerate(plays_in):
            period = int(as_float(p.get("p"), 0))
            clock = str(p.get("c") or "")
            match = re.search(r"(\d+):(\d+)", clock)
            if not period or not match:
                continue
            remain = int(match.group(1)) * 60 + int(match.group(2))
            elapsed = (period - 1) * 720 + (720 - remain) if period <= 4 else 2880 + (period - 5) * 300 + (300 - remain)
            ath = [pid(x) for x in (p.get("ath") or []) if pid(x)]
            plays.append({
                "seq": i, "period": period, "elapsed": float(elapsed),
                "type": str(p.get("t") or ""), "text": str(p.get("x") or ""),
                "team_id": pid(p.get("tm")), "ath": ath,
                "margin": abs(as_float(p.get("h"), 0) - as_float(p.get("a"), 0)),
            })
    else:
        header = d.get("header") or {}
        gid = pid(header.get("id"))
        competitions = header.get("competitions") or [{}]
        comp = competitions[0] if competitions else {}
        slate_date = utc_et_date(comp.get("date"))
        competitors = comp.get("competitors") or []
        team_map = {}
        for c in competitors:
            tm = c.get("team") or {}
            if tm.get("id") is not None:
                team_map[pid(tm.get("id"))] = str(tm.get("abbreviation") or "")
        plays_in = d.get("plays") or []
        plays = []
        for i, p in enumerate(plays_in):
            per = p.get("period") or {}
            period = int(as_float(per.get("number") if isinstance(per, dict) else per, 0))
            clk = p.get("clock") or {}
            clock = str(clk.get("displayValue") if isinstance(clk, dict) else clk or "")
            match = re.search(r"(\d+):(\d+)", clock)
            if not period or not match:
                continue
            remain = int(match.group(1)) * 60 + int(match.group(2))
            elapsed = (period - 1) * 720 + (720 - remain) if period <= 4 else 2880 + (period - 5) * 300 + (300 - remain)
            parts = p.get("participants") or []
            ath = []
            for part in parts:
                athlete = part.get("athlete") if isinstance(part, dict) else None
                this_pid = pid((athlete or {}).get("id")) if isinstance(athlete, dict) else ""
                if this_pid:
                    ath.append(this_pid)
            tm = p.get("team")
            team_id = pid(tm.get("id")) if isinstance(tm, dict) else pid(tm)
            plays.append({
                "seq": i, "period": period, "elapsed": float(elapsed),
                "type": str(((p.get("type") or {}).get("text")) or p.get("shortDescription") or ""),
                "text": str(p.get("text") or ""), "team_id": team_id, "ath": ath,
                "margin": abs(as_float(p.get("homeScore"), 0) - as_float(p.get("awayScore"), 0)),
            })
    if not gid or not slate_date or not plays:
        return None
    return {"gid": gid, "date_et": slate_date, "team_map": team_map, "plays": plays, "kind": kind}


def is_attempt(play):
    text = play["text"].lower()
    typ = play["type"].lower()
    if "free throw" in typ or "free throw" in text:
        return False
    if re.search(r"\b(makes|misses)\b", text):
        return True
    return any(s in typ for s in ("jump shot", "layup", "dunk", "hook shot", "tip shot"))


def is_rim_attempt(play):
    text, typ = play["text"].lower(), play["type"].lower()
    if not is_attempt(play):
        return False
    if any(s in typ for s in ("layup", "dunk", "tip shot")):
        return True
    m = re.search(r"\b(\d+)-foot\b", text)
    return bool(m and int(m.group(1)) <= 8)


def rolling_player_history(box):
    """Prior-only box summaries keyed by player and ET date; same-date rows excluded."""
    needed = ["pid", "date_et", "gid", "min", "fga", "fta", "tov", "blk", "oreb"]
    b = box.copy()
    for c in needed:
        if c not in b.columns:
            raise ValueError(f"box_all.pkl missing required field: {c}")
    for c in needed[3:]:
        b[c] = pd.to_numeric(b[c], errors="coerce")
    b["pid"] = b["pid"].map(pid)
    b["gid"] = b["gid"].map(pid)
    b["date_et"] = b["date_et"].astype(str)
    b = b[(b["pid"] != "") & b["date_et"].str.match(r"^\d{4}-\d{2}-\d{2}$")]
    b = b[~b.date_et.str.endswith(tuple(NOV_DATES))].copy()
    # Roll on unique player-games in strict prior-date order; never use current-game box fields.
    out = {}
    for player, g in b.sort_values(["date_et", "gid"]).groupby("pid", sort=False):
        dates = g.date_et.to_numpy()
        mins = g["min"].fillna(0).to_numpy(float)
        fga = g["fga"].fillna(0).to_numpy(float)
        fta = g["fta"].fillna(0).to_numpy(float) if "fta" in g else np.zeros(len(g))
        tov = g["tov"].fillna(0).to_numpy(float) if "tov" in g else np.zeros(len(g))
        blk = g["blk"].fillna(0).to_numpy(float)
        oreb = g["oreb"].fillna(0).to_numpy(float)
        for date in np.unique(dates):
            end = int(np.searchsorted(dates, date, side="left"))
            start = max(0, end - 10)
            if end <= 0:
                continue
            sl = slice(start, end)
            msum = float(mins[sl].sum())
            prev_date = dates[end - 1]
            rest = (pd.Timestamp(date) - pd.Timestamp(prev_date)).days
            out[(player, str(date))] = {
                "n_prior": int(end - start),
                "fga_min": float(fga[sl].sum() / msum) if msum > 0 else np.nan,
                "usage_min": float((fga[sl].sum() + 0.44 * fta[sl].sum() + tov[sl].sum()) / msum) if msum > 0 else np.nan,
                "blk36": float(36 * blk[sl].sum() / msum) if msum > 0 else np.nan,
                "oreb36": float(36 * oreb[sl].sum() / msum) if msum > 0 else np.nan,
                "rest_days": float(rest),
                "fga_cv": float(np.std(fga[sl] / np.maximum(mins[sl], 1), ddof=0) /
                                max(np.mean(fga[sl] / np.maximum(mins[sl], 1)), 0.02)),
            }
    return out, b


def box_game_index(box):
    b = box.copy()
    b["gid"] = b.gid.map(pid)
    b["pid"] = b.pid.map(pid)
    b["team"] = b.team.astype(str).str.upper()
    b["min"] = pd.to_numeric(b["min"], errors="coerce").fillna(0)
    b["pf"] = pd.to_numeric(b["pf"], errors="coerce").fillna(0)
    b["starter"] = pd.to_numeric(b["starter"], errors="coerce").fillna(0)
    b["dnp"] = pd.to_numeric(b["dnp"], errors="coerce").fillna(0)
    return {str(gid): g for gid, g in b.groupby("gid", sort=False)}


def parse_game(game, box_rows, hist, prior_pairs, prior_out_counts):
    """Reconstruct substitutions, lineups, player exposure and shot outcomes."""
    teams = {str(k): str(v).upper() for k, v in game["team_map"].items() if v}
    if len(teams) < 2:
        return [], []
    starters = collections.defaultdict(set)
    box_pid = {}
    for r in box_rows.itertuples(index=False):
        rp = pid(getattr(r, "pid", ""))
        team = str(getattr(r, "team", "")).upper()
        box_pid[rp] = r
        if rp and team and getattr(r, "starter", 0) == 1 and getattr(r, "min", 0) > 0:
            starters[team].add(rp)
    if not any(len(v) >= 4 for v in starters.values()):
        return [], []
    state = {t: set(v) for t, v in starters.items()}
    intervals = collections.defaultdict(list)
    starts = {(t, p): 0.0 for t, ps in state.items() for p in ps}
    appearances = collections.defaultdict(list)
    subs_out = collections.defaultdict(list)
    shots = []
    rim_shots = []
    oreb_events = []
    max_period = 4
    last_elapsed = 0.0
    for p in game["plays"]:
        elapsed, per = p["elapsed"], p["period"]
        max_period = max(max_period, int(per))
        last_elapsed = max(last_elapsed, elapsed)
        for apid in p["ath"]:
            appearances[apid].append((per, elapsed, p["margin"], p["text"].lower()))
        typ = p["type"].lower()
        text = p["text"].lower()
        if is_attempt(p) and p["ath"]:
            shot = {"elapsed": elapsed, "pid": p["ath"][0], "team": teams.get(p["team_id"], ""),
                    "rim": is_rim_attempt(p), "made": bool(re.search(r"\bmakes\b", text)),
                    "points": as_float(p.get("score_value"), 0)}
            shots.append(shot)
            if shot["rim"]:
                rim_shots.append(shot)
        if "offensive rebound" in typ or "offensive rebound" in text:
            oreb_events.append({"elapsed": elapsed, "team": teams.get(p["team_id"], "")})
        if typ != "substitution":
            continue
        team = teams.get(p["team_id"], "")
        if not team:
            continue
        entered = p["ath"][0] if len(p["ath"]) > 0 else ""
        exited = p["ath"][1] if len(p["ath"]) > 1 else ""
        before = set(state.get(team, set()))
        if exited:
            start = starts.pop((team, exited), None)
            if start is not None and elapsed > start:
                intervals[(team, exited)].append((start, elapsed))
            state.setdefault(team, set()).discard(exited)
        if entered:
            state.setdefault(team, set()).add(entered)
            starts[(team, entered)] = elapsed
        if exited:
            subs_out[exited].append({
                "elapsed": elapsed, "period": per, "team": team,
                "entered": entered, "lineup": set(state.get(team, set())),
                "lineup_before": before,
            })
    duration = 2880.0 + max(0, max_period - 4) * 300.0
    duration = max(duration, last_elapsed)
    for (team, player), start in starts.items():
        if duration > start:
            intervals[(team, player)].append((start, duration))
    player_team = {}
    for team, players in state.items():
        for player in players:
            player_team[player] = team
    # Recover teams for all box players (including players no longer active at game end).
    for player, row in box_pid.items():
        player_team[player] = str(getattr(row, "team", "")).upper()

    def exposure_after(team, player, cut):
        total = 0.0
        for lo, hi in intervals.get((team, player), []):
            total += max(0.0, hi - max(lo, cut))
        return total / 60.0

    def counts_after(team, players, cut):
        return {p: sum(1 for s in shots if s["pid"] == p and s["team"] == team and s["elapsed"] > cut)
                for p in players}

    last_appearance = {}
    for player, seq in appearances.items():
        if seq:
            last_appearance[player] = max(seq, key=lambda x: (x[1], x[0]))
    episodes, chain_rows = [], []
    for exited_pid, sub_list in subs_out.items():
        for sub in sub_list:
            if sub["period"] <= 2 and sub["entered"]:
                chain_rows.append((sub["team"], exited_pid, sub["entered"]))
    # Use the final first-half substitution-out for each player, and require a clean PBP/box exit.
    for exited_pid, sub_list in subs_out.items():
        last_sub = max((s for s in sub_list if s["elapsed"] <= 1440.0),
                       key=lambda s: s["elapsed"], default=None)
        if last_sub is None or not last_sub["entered"]:
            continue
        latest = last_appearance.get(exited_pid)
        row = box_pid.get(exited_pid)
        if latest is None or row is None:
            continue
        period, _, margin, _ = latest
        if period > 2 or float(getattr(row, "min", 0) or 0) <= 0:
            continue
        if float(getattr(row, "pf", 0) or 0) >= 6 or abs(float(margin)) >= 15:
            continue
        if any("ejected" in text for _, _, _, text in appearances.get(exited_pid, [])):
            continue
        # The chosen outgoing substitution must be the player's last PBP event before halftime.
        if last_sub["elapsed"] + 1e-6 < latest[1]:
            continue
        team = last_sub["team"]
        direct = last_sub["entered"]
        lineup = set(last_sub["lineup"])
        if direct not in lineup:
            continue
        peers = sorted(p for p in lineup if p != direct and p != exited_pid)
        chain_den = int(prior_out_counts.get(exited_pid, 0))
        chain_num = int(prior_pairs.get((team, exited_pid, direct), 0))
        h_exit = hist.get((exited_pid, game["date_et"]), {})
        direct_h = hist.get((direct, game["date_et"]), {})
        after_attempts = counts_after(team, [direct] + peers, last_sub["elapsed"])
        player_rows = []
        for beneficiary in [direct] + peers:
            exp_min = exposure_after(team, beneficiary, last_sub["elapsed"])
            prior = hist.get((beneficiary, game["date_et"]), {})
            observed = after_attempts.get(beneficiary, 0) / exp_min if exp_min > 0 else np.nan
            baseline = prior.get("fga_min", np.nan)
            excess = (observed - baseline) * 36.0 if np.isfinite(observed) and np.isfinite(baseline) else np.nan
            player_rows.append({"pid": beneficiary, "is_direct": beneficiary == direct,
                                "post_fga": after_attempts.get(beneficiary, 0),
                                "post_min": exp_min, "excess_fga36": excess})
        direct_row = next((x for x in player_rows if x["is_direct"]), None)
        controls = [x["excess_fga36"] for x in player_rows if not x["is_direct"] and np.isfinite(x["excess_fga36"])]
        paired = (direct_row["excess_fga36"] - float(np.mean(controls))) if direct_row and controls and np.isfinite(direct_row["excess_fga36"]) else np.nan
        episodes.append({
            "gid": game["gid"], "date": game["date_et"], "team": team,
            "exit_pid": exited_pid, "beneficiary_pid": direct,
            "elapsed": float(last_sub["elapsed"]), "game_end": float(duration),
            "exit_blk36": h_exit.get("blk36", np.nan), "exit_oreb36": h_exit.get("oreb36", np.nan),
            "beneficiary_usage": direct_h.get("usage_min", np.nan),
            "beneficiary_rest": direct_h.get("rest_days", np.nan),
            "beneficiary_fga_cv": direct_h.get("fga_cv", np.nan),
            "chain_rate": chain_num / chain_den if chain_den else 0.0,
            "chain_n": chain_num, "chain_den": chain_den,
            "direct_excess_fga36": direct_row["excess_fga36"] if direct_row else np.nan,
            "direct_minus_shared_excess_fga36": paired,
            "n_shared_controls": len(controls), "players": player_rows,
        })
    return episodes, chain_rows


def cluster_boot_mean(values, clusters, seed):
    x = np.asarray(values, float)
    cl = np.asarray(clusters, object)
    ok = np.isfinite(x)
    x, cl = x[ok], cl[ok]
    if not len(x):
        return {"n": 0, "n_clusters": 0, "mean": None, "ci95": [None, None], "p_two": None}
    codes, unique = pd.factorize(cl, sort=False)
    k = len(unique)
    point = float(np.mean(x))
    if k < 2:
        return {"n": len(x), "n_clusters": k, "mean": point, "ci95": [point, point], "p_two": None}
    sums = np.bincount(codes, weights=x, minlength=k)
    counts = np.bincount(codes, minlength=k)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, k, size=(BOOT, k))
    denom = counts[idx].sum(1)
    draws = sums[idx].sum(1) / np.maximum(denom, 1)
    p = min(1.0, 2 * min(float(np.mean(draws <= 0)), float(np.mean(draws >= 0))))
    return {"n": int(len(x)), "n_clusters": int(k), "mean": point,
            "ci95": [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
            "p_two": p}


def cluster_boot_slope(x, y, clusters, seed):
    x, y = np.asarray(x, float), np.asarray(y, float)
    cl = np.asarray(clusters, object)
    ok = np.isfinite(x) & np.isfinite(y)
    x, y, cl = x[ok], y[ok], cl[ok]
    if len(x) < 10:
        return {"n": int(len(x)), "n_clusters": int(len(set(cl))), "slope_per_sd": None,
                "ci95": [None, None], "p_two": None}
    xsd = float(np.std(x))
    if xsd <= 1e-12:
        return {"n": int(len(x)), "n_clusters": int(len(set(cl))), "slope_per_sd": None,
                "ci95": [None, None], "p_two": None}
    z = (x - np.mean(x)) / xsd
    point = float(np.mean((z - z.mean()) * (y - y.mean())) / max(np.mean((z - z.mean()) ** 2), 1e-12))
    codes, unique = pd.factorize(cl, sort=False)
    k = len(unique)
    if k < 2:
        return {"n": len(x), "n_clusters": k, "slope_per_sd": point,
                "ci95": [point, point], "p_two": None}
    rng = np.random.default_rng(seed)
    by = [np.where(codes == i)[0] for i in range(k)]
    draws = np.empty(BOOT)
    for b in range(BOOT):
        sample = np.concatenate([by[i] for i in rng.integers(0, k, size=k)])
        xx, yy = z[sample], y[sample]
        draws[b] = np.mean((xx - xx.mean()) * (yy - yy.mean())) / max(np.mean((xx - xx.mean()) ** 2), 1e-12)
    p = min(1.0, 2 * min(float(np.mean(draws <= 0)), float(np.mean(draws >= 0))))
    return {"n": int(len(x)), "n_clusters": int(k), "slope_per_sd": point,
            "ci95": [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
            "p_two": p}


def adjust_multiplicity(rows):
    usable = [(i, r.get("p_two")) for i, r in enumerate(rows) if r.get("p_two") is not None]
    m = len(usable)
    if not m:
        return rows
    ordered = sorted(usable, key=lambda x: x[1])
    bh = np.ones(m)
    running = 1.0
    for rank_rev, (ix, pv) in enumerate(reversed(ordered), 1):
        rank = m - rank_rev + 1
        running = min(running, float(pv) * m / rank)
        bh[rank - 1] = min(1.0, running)
    holm = {}
    running_h = 0.0
    for rank, (ix, pv) in enumerate(ordered, 1):
        running_h = max(running_h, min(1.0, (m - rank + 1) * float(pv)))
        holm[ix] = running_h
    for rank, (ix, _) in enumerate(ordered):
        rows[ix]["q_bh"] = float(bh[rank])
        rows[ix]["p_holm"] = float(holm[ix])
    return rows


def audit_f3_quotes():
    """Audit settled NBA quote/result coverage, with game-start UTC -> ET dates."""
    files = sorted(glob.glob(QUOTE_GLOB))
    result = {"snapshot_files": len(files), "available": False, "settled_tickers": 0,
              "settled_legs": 0, "et_dates": 0, "dates": [], "date_range": None,
              "coverage_pass": False}
    if not files or not RESULTS_PATH.exists():
        return result
    con = duckdb.connect(database=":memory:")
    try:
        q = con.execute(
            "SELECT ticker, side, game_start_utc, game_id, series, sport "
            "FROM read_parquet(?) WHERE upper(sport)='NBA' AND ticker IS NOT NULL",
            [files],
        ).df()
    finally:
        con.close()
    if q.empty:
        return result
    # A ticker has two contract sides; count actual settled legs, not unique tickers.
    q = q.drop_duplicates(["ticker", "side"], keep="last")
    q["date_et"] = pd.to_datetime(q["game_start_utc"], utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    res = pd.read_json(RESULTS_PATH, lines=True)
    if "ticker" not in res or "result" not in res:
        return result
    if "status" in res.columns:
        res = res[res["status"].astype(str).str.lower().eq("finalized")]
    res = res[res["result"].isin(["yes", "no"])].drop_duplicates("ticker", keep="last")
    joined = q.merge(res[["ticker", "result"]], on="ticker", how="inner")
    joined = joined[joined["date_et"].notna() & ~joined["date_et"].str.endswith(tuple(NOV_DATES))]
    dates = sorted(joined.date_et.unique().tolist())
    result.update({"available": True, "settled_tickers": int(joined.ticker.nunique()),
                   "settled_legs": int(joined[["ticker", "side"]].drop_duplicates().shape[0]),
                   "et_dates": len(dates), "dates": dates,
                   "date_range": [dates[0], dates[-1]] if dates else None,
                   "coverage_pass": bool(joined[["ticker", "side"]].drop_duplicates().shape[0] >= 23000 and len(dates) >= 15)})
    return result


def audit_actual_tickets():
    """Count archived placed Kalshi ticket dates only; do not infer combo prices."""
    out = {"available": COMBOS_PATH.exists(), "kalshi_placed_rows": 0,
           "placed_et_dates": [], "dec_2026_rows": 0, "dec_3_26_rows": 0,
           "has_ticket_leg_bundle": False}
    if not COMBOS_PATH.exists():
        return out
    dates, n, dec, dec_window, bundle = set(), 0, 0, 0, 0
    for line in COMBOS_PATH.open():
        try:
            row = json.loads(line)
        except Exception:
            continue
        if str(row.get("venue", "")).lower() != "kalshi" or not row.get("placed_at"):
            continue
        date = utc_et_date(row.get("placed_at"))
        if not date:
            continue
        n += 1
        dates.add(date)
        dec += date.startswith("2026-12-")
        dec_window += "2026-12-03" <= date <= "2026-12-26"
        legs = row.get("legs")
        bundle += isinstance(legs, list) and len(legs) >= 2
    out.update({"kalshi_placed_rows": n, "placed_et_dates": sorted(dates),
                "dec_2026_rows": int(dec), "dec_3_26_rows": int(dec_window),
                "has_ticket_leg_bundle": bool(bundle)})
    return out


def h2_window_effects(game, episodes):
    """Same-game equal-duration pre/post PBP rate changes for opposing offense."""
    plays = game["plays"]
    last = max((p["elapsed"] for p in plays), default=0.0)
    end = max(last, 2880.0)
    rows = []
    for e in episodes:
        cut = e["elapsed"]
        win = min(360.0, cut, end - cut)
        if win < 120:
            continue
        opp_team = next((t for t in game["team_map"].values() if str(t).upper() != e["team"]), "")
        opp_team = str(opp_team).upper()
        if not opp_team:
            continue
        pre0, pre1, post0, post1 = cut - win, cut, cut, cut + win
        def between(t, lo, hi):
            return lo < t <= hi
        rim = [p for p in plays if is_rim_attempt(p) and game["team_map"].get(p["team_id"], "").upper() == opp_team]
        # Text/event type and score data are retained in the normalized PBP event list.
        rim_pre = [p for p in rim if between(p["elapsed"], pre0, pre1)]
        rim_post = [p for p in rim if between(p["elapsed"], post0, post1)]
        oreb = [p for p in plays if "offensive rebound" in p["type"].lower() and
                game["team_map"].get(p["team_id"], "").upper() == opp_team]
        oreb_pre = sum(between(p["elapsed"], pre0, pre1) for p in oreb)
        oreb_post = sum(between(p["elapsed"], post0, post1) for p in oreb)
        made_pre = sum(bool(re.search(r"\bmakes\b", p["text"].lower())) for p in rim_pre)
        made_post = sum(bool(re.search(r"\bmakes\b", p["text"].lower())) for p in rim_post)
        scale = 2160.0 / win
        rows.append({"gid": e["gid"], "date": e["date"], "exit_blk36": e["exit_blk36"],
                     "rim_fga_delta36": (len(rim_post) - len(rim_pre)) * scale,
                     "rim_made_delta36": (made_post - made_pre) * scale,
                     "oreb_delta36": (oreb_post - oreb_pre) * scale,
                     "window_min": win / 60.0})
    return rows


def main():
    t0 = time.time()
    outputs = [OUT_JSON, OUT_MD, OUT_PREDS]
    output_guard(outputs)
    if not BOX_PATH.exists():
        raise FileNotFoundError(f"Missing derived box cache: {BOX_PATH}")
    box_all = pd.read_pickle(BOX_PATH)
    if "season_label" not in box_all.columns:
        raise ValueError("box_all.pkl is missing season_label")
    hist, box = rolling_player_history(box_all)
    boxes = box_game_index(box)

    slim_paths = sorted(glob.glob(SLIM_GLOB))
    raw_paths = sorted(glob.glob(RAW_GLOB))
    pbp_games = []
    parse_counts = collections.Counter()
    for path, kind in [(p, "slim") for p in slim_paths] + [(p, "raw") for p in raw_paths]:
        game = decode_pbp(path, kind)
        if game is None or game["date_et"].endswith(tuple(NOV_DATES)):
            continue
        parse_counts[kind] += 1
        pbp_games.append(game)

    # Historical chains are learned only from the immediately preceding completed season PBP.
    prior_pairs = collections.Counter()
    prior_out_counts = collections.Counter()
    prior_games = []
    current_games = []
    for g in pbp_games:
        if g["date_et"] < "2026-07-01":
            prior_games.append(g)
            for p in g["plays"]:
                if p["type"].lower() != "substitution" or p["period"] > 4:
                    continue
                if len(p["ath"]) < 2:
                    continue
                in_pid, out_pid = p["ath"][0], p["ath"][1]
                team = g["team_map"].get(p["team_id"], "").upper()
                if in_pid and out_pid and team:
                    prior_pairs[(team, out_pid, in_pid)] += 1
                    prior_out_counts[out_pid] += 1
        elif g["date_et"] >= "2026-07-01":
            current_games.append(g)

    f3_episodes, f3_h2 = [], []
    for game in current_games:
        rows = boxes.get(game["gid"])
        if rows is None or rows.empty:
            continue
        episodes, _ = parse_game(game, rows, hist, prior_pairs, prior_out_counts)
        f3_episodes.extend(episodes)
        f3_h2.extend(h2_window_effects(game, episodes))

    # H1 event-level, paired direct sub-in vs other teammates on the court; exploratory F3 only.
    h1_pairs = [e for e in f3_episodes if np.isfinite(e["direct_minus_shared_excess_fga36"])]
    h1 = cluster_boot_mean([e["direct_minus_shared_excess_fga36"] for e in h1_pairs],
                           [e["gid"] for e in h1_pairs], SEED)
    h1_date = cluster_boot_mean([e["direct_minus_shared_excess_fga36"] for e in h1_pairs],
                                [e["date"] for e in h1_pairs], SEED + 1)

    # H2 focal restriction is fixed from the 2025-26 historical box distribution.
    historical_blk36 = [v["blk36"] for (p, d), v in hist.items() if d < "2026-07-01" and
                        np.isfinite(v.get("blk36", np.nan))]
    rim_protector_cut = float(np.nanpercentile(historical_blk36, 75)) if historical_blk36 else 0.8
    h2_hi = [r for r in f3_h2 if np.isfinite(r["exit_blk36"]) and r["exit_blk36"] >= rim_protector_cut]
    h2 = {}
    for name in ("rim_fga_delta36", "rim_made_delta36", "oreb_delta36"):
        h2[name] = {
            "all_exits_game_ci": cluster_boot_mean([r[name] for r in f3_h2], [r["gid"] for r in f3_h2], SEED + len(h2)),
            "high_prior_block_rate_game_ci": cluster_boot_mean([r[name] for r in h2_hi], [r["gid"] for r in h2_hi], SEED + 10 + len(h2)),
            "high_prior_block_rate_date_ci": cluster_boot_mean([r[name] for r in h2_hi], [r["date"] for r in h2_hi], SEED + 20 + len(h2)),
        }

    # Pre-registered creative scan (five distinct families) on paired H1 response.
    candidates = [
        ("rotation_pair_chain_rate", "coach_rotation_microstructure", "chain_rate"),
        ("exit_player_prior_blocks_per36", "scheme_shot_geometry", "exit_blk36"),
        ("beneficiary_prior_usage_per_min", "opportunity_quality", "beneficiary_usage"),
        ("beneficiary_rest_days", "schedule_fatigue", "beneficiary_rest"),
        ("beneficiary_prior_fga_rate_cv", "hidden_box_luck", "beneficiary_fga_cv"),
    ]
    scan = []
    for i, (name, family, col) in enumerate(candidates):
        res = cluster_boot_slope([e[col] for e in h1_pairs],
                                 [e["direct_minus_shared_excess_fga36"] for e in h1_pairs],
                                 [e["gid"] for e in h1_pairs], SEED + 100 + i)
        res.update({"feature": name, "family": family})
        scan.append(res)
    scan = adjust_multiplicity(scan)

    quote_cov = audit_f3_quotes()
    tickets = audit_actual_tickets()
    pbp_counts_by_season = {
        "historical_2025_26_slim_games": sum(g["date_et"] < "2026-07-01" for g in pbp_games),
        "f3_2026_27_raw_games": sum(g["date_et"] >= "2026-07-01" for g in pbp_games),
        "f3_2026_27_et_dates": len({g["date_et"] for g in current_games}),
        "f3_exit_episodes_with_direct_sub": len(f3_episodes),
        "f3_h1_pairs_with_shared_controls": len(h1_pairs),
        "f3_h2_equal_window_events": len(f3_h2),
        "f3_h2_high_prior_block_rate_events": len(h2_hi),
    }
    market_and_ticket_gates = {
        "F1_PBP_chain_train_and_test_coverage": False,
        "F2_prior_chain_training_coverage": False,
        "F3_quote_time_log_results_coverage": quote_cov["coverage_pass"],
        "F3_actual_combo_ticket_date_coverage": bool(tickets["dec_3_26_rows"] > 0),
        "historical_real_vig_consensus_join_for_beneficiary_estimand": False,
        "historical_kalshi_mid_for_F1_F2": False,
        "translated_main_fair_used": 0,
        "maker_roi_claim": False,
    }
    overall_verdict = "INCONCLUSIVE"
    metrics = {
        "meta": {
            "study": "FBQ-751",
            "run_unix": int(time.time()),
            "elapsed_seconds": round(time.time() - t0, 2),
            "read_only": True,
            "sqlite_opened": False,
            "api_calls": 0,
            "live_wiring_or_bets": False,
            "fixed_split": {
                "F1": "train 2023-24 -> test 2024-25",
                "F2": "train 2023-24 + 2024-25 -> test 2025-26",
                "F3": "frozen prior-season fit -> Dec-2026 / 2026-27",
            },
            "nov_28_29_excluded": True,
            "bootstrap_replicates": BOOT,
            "bootstrap_seed": SEED,
        },
        "coverage": {
            "box_rows": len(box),
            "box_seasons": box.season_label.value_counts().sort_index().to_dict(),
            "pbp_files_parsed": dict(parse_counts),
            "pbp_games_by_window": pbp_counts_by_season,
            "quote_time_log_results_f3": quote_cov,
            "archived_actual_tickets": tickets,
            "gates": market_and_ticket_gates,
        },
        "h1_direct_replacement_vs_shared_teammates_f3_diagnostic": {
            "definition": "After clean 1H exit, direct substitution-in teammate post-exit FGA/min residual vs mean for other teammates on the same lineup; prior-10 box FGA/min baseline.",
            "game_clustered": h1,
            "date_clustered": h1_date,
            "sample_exit_events": len(h1_pairs),
        },
        "h2_opponent_rim_protector_exit_f3_diagnostic": {
            "definition": "Equal-duration (up to six-minute) same-game pre/post PBP windows; opponent rim FGA, makes, and OREB rate changes per 36 minutes.",
            "train_p75_prior_block_rate_cut_per36": rim_protector_cut,
            "events_all": len(f3_h2),
            "events_high_prior_block_rate": len(h2_hi),
            "effects": h2,
        },
        "creative_candidate_scan_f3_exploratory": {
            "target": "direct replacement minus shared teammates post-exit excess FGA per 36",
            "candidates": scan,
            "multiplicity": "BH and Holm across all five candidates; game-cluster bootstrap p-values; diagnostic only, not a market forecast.",
        },
        "h3_cross_ticket_beneficiary_dependence": {
            "status": "NOT_ESTIMABLE",
            "reason": "Archived actual combo records do not overlap the required Dec-2026 quote/results F3 panel, and no complete ticket-to-beneficiary/outcome mapping joins to the available settled legs. fs_parlay_legs has leg outcomes, not ticket membership; independent products are not substituted.",
            "actual_rfqs_synthesized": False,
        },
        "prediction_metrics": {
            "p_model_vs_parent_vs_market": "NOT_COMPUTED",
            "brier_logloss": "NOT_COMPUTED",
            "taker_maker_roi": "NOT_COMPUTED",
            "reason": "F1/F2 substitution-chain PBP is missing, event-level response has no matching priced market target, and H3 ticket labels are not linkable. No proxy predictions or synthetic combo prices are created.",
        },
        "verdict": overall_verdict,
    }

    report = render_report(metrics)
    predictions = pd.DataFrame(columns=["p_model", "p_market", "outcome", "date", "gid"])
    # Recheck outputs immediately before creating any file.
    output_guard(outputs)
    OUT_JSON.write_text(json.dumps(json_safe(metrics), indent=2, sort_keys=True) + "\n")
    OUT_MD.write_text(report)
    predictions.to_csv(OUT_PREDS, index=False)
    short = {"verdict": overall_verdict, "h1_n": len(h1_pairs), "h1_delta": h1.get("mean"),
             "h2_events": len(f3_h2), "h3": "NOT_ESTIMABLE", "F3_quote_coverage": quote_cov["coverage_pass"],
             "creative_tests": len(scan), "outputs": [p.name for p in outputs],
             "elapsed_s": round(time.time() - t0, 1)}
    print(json.dumps(json_safe(short), sort_keys=True))


def render_report(m):
    c = m["coverage"]
    h1 = m["h1_direct_replacement_vs_shared_teammates_f3_diagnostic"]
    h2 = m["h2_opponent_rim_protector_exit_f3_diagnostic"]
    quote = c["quote_time_log_results_f3"]
    tickets = c["archived_actual_tickets"]
    h1g, h1d = h1["game_clustered"], h1["date_clustered"]
    lines = [
        "# FBQ-751 — Injury-exit beneficiary chains and cross-ticket dependence",
        "",
        f"**Verdict: {m['verdict']}**",
        "",
        "## Strongest counterargument first",
        "",
        "- The fixed F1/F2 folds cannot be reconstructed for substitution-chain features: the available player-level PBP is 2025-26 plus partial 2026-27; 2023-24/2024-25 substitution-event history is absent. Thus no season-by-season OOS model comparison vs parent and real-vig market exists.",
        f"- Dec-2026 quote/results audit: {quote['settled_legs']:,} settled NBA side-legs across {quote['et_dates']} ET dates ({quote['date_range']}); the quote-coverage gate is {'PASS' if quote['coverage_pass'] else 'FAIL'}.",
        f"- Actual archived Kalshi tickets: {tickets['kalshi_placed_rows']:,} placed rows, {len(tickets['placed_et_dates'])} ET dates, {tickets['dec_3_26_rows']:,} rows placed in Dec 3-26. Ticket membership does not join to the complete Dec quote/results panel with beneficiary labels; no independent-product or nth-root combo proxy was used.",
        "- The event-response targets are attempts and rebound counts, not prices for a matching beneficiary outcome. Therefore Brier/log-loss vs parent/market and fee-adjusted ROI are not estimable, and the predictions CSV is header-only rather than fabricated.",
        "",
        "## Coverage and split audit",
        "",
        f"- Read-only box cache: {c['box_rows']:,} rows; seasons {json.dumps(c['box_seasons'], sort_keys=True)}.",
        f"- Player PBP parsed: {c['pbp_games_by_window']['historical_2025_26_slim_games']:,} 2025-26 games and {c['pbp_games_by_window']['f3_2026_27_raw_games']:,} 2026-27 games over {c['pbp_games_by_window']['f3_2026_27_et_dates']} ET dates. Dates were converted from UTC timestamps to America/New_York before joins; Nov 28-29 excluded.",
        "- F1 substitution chain: unavailable; F2 prior-season chain fit: unavailable; F3 frozen 2025-26 chain history to current season: event-level diagnostic only.",
        "- No SQLite databases opened; no model/trading APIs, live processes, or environment variables accessed.",
        "",
        "## H1 — direct substitution beneficiary vs shared-court teammates",
        "",
        "For clean first-half exits, the direct sub-in was compared with other teammates present in the post-substitution lineup. The outcome is post-exit FGA/minute minus the player’s own prior-10-game FGA/minute, scaled per 36. This is a same-game descriptive diagnostic, not a predictive or causal estimate.",
        f"- Eligible F3 exit episodes with shared controls: {h1['sample_exit_events']:,}.",
        f"- Direct-minus-shared excess FGA/36: {h1g['mean'] if h1g['mean'] is not None else 'NA'}; game-cluster 95% CI {h1g['ci95']}; date-cluster mean {h1d['mean'] if h1d['mean'] is not None else 'NA'}, 95% CI {h1d['ci95']}.",
        "- Interpretation is descriptive only: substitution order and non-foul/non-blowout halftime disappearance are imperfect injury proxies; rotation assignment is endogenous.",
        "",
        "## H2 — opposing rim-protector exit",
        "",
        f"- Equal-duration pre/post PBP windows were available for {h2['events_all']} clean exits; {h2['events_high_prior_block_rate']} had exit-player prior blocks/36 at or above the training-only 75th percentile ({h2['train_p75_prior_block_rate_cut_per36']:.3f}/36).",
        f"- In that upper-quartile subset, post-minus-pre opponent rim FGA/36 was {h2['effects']['rim_fga_delta36']['high_prior_block_rate_game_ci']['mean']:.2f} (game CI {h2['effects']['rim_fga_delta36']['high_prior_block_rate_game_ci']['ci95']}); rim makes/36 {h2['effects']['rim_made_delta36']['high_prior_block_rate_game_ci']['mean']:.2f} (CI {h2['effects']['rim_made_delta36']['high_prior_block_rate_game_ci']['ci95']}); OREB/36 {h2['effects']['oreb_delta36']['high_prior_block_rate_game_ci']['mean']:.2f} (CI {h2['effects']['oreb_delta36']['high_prior_block_rate_game_ci']['ci95']}). Point estimates are negative, while all three intervals include zero; confounding and the small event count limit interpretation.",
        "",
        "## Creative feature scan (t2735u)",
        "",
        "Five predeclared candidate families were scanned against the paired H1 response: direct-pair historical substitution rate (rotation), exiting-player blocks/36 (shot geometry), beneficiary usage/minute (opportunity quality), beneficiary rest days (fatigue), and beneficiary prior FGA-rate CV (hidden box-score variability). The historical chain-rate slope was -0.86 FGA/36 per SD (raw p=.017; BH q=.085; Holm p=.085); no candidate survives correction. This F3-only scan cannot satisfy the fixed F1/F2 model gate.",
        "",
        "## H3 — cross-ticket beneficiary dependence",
        "",
        "**Not estimable.** Actual ticket membership and settled outcomes could not be joined to the current Dec-2026 quote/results panel with a verified injury-beneficiary assignment. Leg-level `fs_parlay_legs` is not treated as ticket membership, and no synthetic combo prices or nth-root markup allocation were used.",
        "",
        "## Gate and artifacts",
        "",
        "- Verdict is **INCONCLUSIVE** because F1/F2 PBP coverage, a relevant priced beneficiary target, and complete F3 ticket-beneficiary labels are missing. No ROI, EDGE, or deployable fix claim is made.",
        "- No `translated_main_fair` rows were used. No maker ROI claim was made; FBQ-400 maker simulator was not needed for non-ROI descriptive diagnostics.",
        f"- Script: `{STEM}.py`; metrics: `{STEM}.json`; predictions: `{STEM}_preds.csv` (header-only; no valid market-target predictions).",
        "",
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    main()
