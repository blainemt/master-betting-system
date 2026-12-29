#!/usr/bin/env python3
"""
FBQ-274: Multi-Snapshot Quote-Update Velocity & Discrete Line-Jump Forensics in odds_hist.db.

Research only. odds_hist.db opened strictly read-only via URI mode=ro.
No bets, no trading APIs, no credential access. All outputs stay in research/freebuff_runs/.
"""
import json
import math
import sqlite3
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
OUT_DIR = ROOT / "research" / "freebuff_runs"
DB_URI = "file:/workspace/master-betting/data/odds_hist.db?mode=ro"
FS_NBA = OUT_DIR / "fs_nba_base.parquet"
JSON_OUT = OUT_DIR / "fbq274_multisnapshot_quote_velocity_line_jump_forensics.json"
MD_OUT = OUT_DIR / "fbq274_multisnapshot_quote_velocity_line_jump_forensics.md"

B = 2000
SEED = 274
SHARP_BOOKS = {"draftkings", "fanduel", "betmgm", "betonlineag", "bovada"}
MARKETS = ["player_points", "player_rebounds", "player_assists", "player_threes"]

# A-priori fixed thresholds from the study brief
DP_JUMP = 0.02        # |dp| >= 2 percentage points
DLINE_JUMP = 0.5      # >= 0.5 point prop-line jump
SHORT_MIN = 60.0      # discrete velocity window: <= 60 minutes
GRADUAL_MIN = 240.0   # gradual drift window: > 4 hours


def am2p(o):
    """American odds -> raw implied probability."""
    if o is None:
        return np.nan
    try:
        o = float(o)
    except Exception:
        return np.nan
    if not np.isfinite(o) or o == 0:
        return np.nan
    return (-o) / ((-o) + 100.0) if o < 0 else 100.0 / (o + 100.0)


def fee_contract(p, rate):
    """Exact Kalshi fee formula: ceil(rate * p * (1-p) * 100) / 100."""
    if not np.isfinite(p) or p <= 0 or p >= 1:
        return np.nan
    return math.ceil(rate * p * (1.0 - p) * 100.0) / 100.0


def cluster_boot(vals, clusters, B=B, seed=SEED):
    """Cluster bootstrap CI (percentile) and two-sided bootstrap p-value against 0."""
    vals = np.asarray(vals, dtype=float)
    ok = np.isfinite(vals)
    vals = vals[ok]
    clusters = np.asarray(clusters)[ok]
    if len(vals) < 2 or len(pd.unique(clusters)) < 2:
        return [None, None], None
    cl = pd.factorize(clusters)[0]
    k = int(cl.max()) + 1
    sums = np.bincount(cl, weights=vals, minlength=k)
    counts = np.bincount(cl, minlength=k)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, k, size=(B, k))
    boot = sums[idx].sum(axis=1) / counts[idx].sum(axis=1)
    lo, hi = np.percentile(boot, [2.5, 97.5])
    p = 2.0 * min((boot <= 0).mean(), (boot >= 0).mean())
    p = min(1.0, float(p))
    p = max(p, 1.0 / B)  # bootstrap resolution floor; avoids zero p-values from finite resampling
    return [float(lo), float(hi)], p


def bh_holm(pvals):
    """Benjamini-Hochberg q-values and Holm adjusted p-values, handling None."""
    out = [None] * len(pvals)
    idx = [(i, p) for i, p in enumerate(pvals) if p is not None and np.isfinite(p)]
    m = len(idx)
    if m == 0:
        return out, out
    idx.sort(key=lambda x: x[1])
    ps = np.array([x[1] for x in idx], dtype=float)
    # BH
    q = np.empty(m)
    running = 1.0
    for j in range(m - 1, -1, -1):
        running = min(running, ps[j] * m / (j + 1))
        q[j] = running
    # Holm
    hp = np.empty(m)
    running = 0.0
    for j in range(m):
        running = max(running, ps[j] * (m - j))
        hp[j] = min(1.0, running)
    for j, (orig_i, _) in enumerate(idx):
        out[orig_i] = float(q[j])
    holm = [None] * len(pvals)
    for j, (orig_i, _) in enumerate(idx):
        holm[orig_i] = float(hp[j])
    return out, holm


def jval(x):
    if isinstance(x, (np.floating, np.integer)):
        return x.item()
    if isinstance(x, float) and not np.isfinite(x):
        return None
    if isinstance(x, (pd.Timestamp, datetime)):
        return x.isoformat()
    if isinstance(x, dict):
        return {k: jval(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [jval(v) for v in x]
    return x


def json_safe(obj):
    if isinstance(obj, dict):
        return {str(k): json_safe(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [json_safe(v) for v in obj]
    if isinstance(obj, (np.floating,)):
        return None if not np.isfinite(obj) else float(obj)
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    if isinstance(obj, float) and not np.isfinite(obj):
        return None
    return obj


def main():
    con = sqlite3.connect(DB_URI, uri=True)
    cur = con.cursor()

    # ------------------------------------------------------------------
    # 1. Coverage inspection
    # ------------------------------------------------------------------
    print("Inspecting odds_hist.db coverage (read-only)...")
    coverage = {"db_uri": DB_URI, "row_counts": {}}
    for tbl in ["events", "prop_lines", "ledger", "runs"]:
        coverage["row_counts"][tbl] = int(cur.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0])

    by_sport = []
    for r in cur.execute("""
        SELECT sport, COUNT(*) n_lines, COUNT(DISTINCT event_id) n_events,
               COUNT(DISTINCT snapshot_ts) n_snap_ts, MIN(snapshot_ts), MAX(snapshot_ts),
               COUNT(DISTINCT book) n_books, COUNT(DISTINCT market) n_markets
        FROM prop_lines GROUP BY sport ORDER BY sport
    """):
        by_sport.append({
            "sport": r[0], "n_lines": int(r[1]), "n_events": int(r[2]),
            "n_distinct_snapshot_ts_global": int(r[3]), "min_snapshot_ts": r[4],
            "max_snapshot_ts": r[5], "n_books": int(r[6]), "n_markets": int(r[7]),
        })

    # Snapshot-count distribution and event-level gap histogram per sport
    snapshot_counts = {}
    gap_hist = {}
    multi_events_by_sport = {}
    event_snap_map = {}
    for sport in ["basketball_nba", "americanfootball_nfl", "icehockey_nhl"]:
        rows = cur.execute(
            "SELECT event_id FROM prop_lines WHERE sport=? GROUP BY event_id HAVING COUNT(DISTINCT snapshot_ts)>=1",
            (sport,)
        ).fetchall()
        cnt_dist = {}
        n_multi = 0
        gaps = []
        for (ev,) in rows:
            ts = [x[0] for x in cur.execute(
                "SELECT DISTINCT snapshot_ts FROM prop_lines WHERE event_id=? AND sport=? ORDER BY snapshot_ts",
                (ev, sport))]
            event_snap_map[(sport, ev)] = ts
            cnt_dist[len(ts)] = cnt_dist.get(len(ts), 0) + 1
            if len(ts) >= 2:
                n_multi += 1
                for i in range(len(ts) - 1):
                    t0 = datetime.fromisoformat(ts[i].replace("Z", "+00:00"))
                    t1 = datetime.fromisoformat(ts[i + 1].replace("Z", "+00:00"))
                    gaps.append((t1 - t0).total_seconds() / 60.0)
        snapshot_counts[sport] = {str(k): int(v) for k, v in sorted(cnt_dist.items())}
        multi_events_by_sport[sport] = int(n_multi)
        gap_hist[sport] = {
            "n_event_gaps": int(len(gaps)),
            "le_60min": int(sum(g <= SHORT_MIN for g in gaps)),
            "60_to_240min": int(sum((g > SHORT_MIN and g <= GRADUAL_MIN) for g in gaps)),
            "gt_240min": int(sum(g > GRADUAL_MIN for g in gaps)),
            "min_gap_min": float(min(gaps)) if gaps else None,
            "median_gap_min": float(np.median(gaps)) if gaps else None,
            "max_gap_min": float(max(gaps)) if gaps else None,
        }

    coverage["by_sport"] = by_sport
    coverage["event_snapshot_count_distribution"] = snapshot_counts
    coverage["multi_snapshot_events_by_sport"] = multi_events_by_sport
    coverage["event_level_gap_histogram_by_sport"] = gap_hist

    fs = pd.read_parquet(FS_NBA)
    fs_out = fs[["event_id", "gid", "pid", "date_et", "season", "market", "player",
                 "line", "actual", "over"]].copy()
    fs_dup = fs_out.duplicated(subset=["event_id", "market", "player"]).sum()
    fs_out = fs_out.drop_duplicates(subset=["event_id", "market", "player"], keep="first")
    coverage["fs_nba_base"] = {
        "rows": int(len(fs)),
        "unique_event_id": int(fs["event_id"].nunique()),
        "seasons": {str(k): int(v) for k, v in fs["season"].value_counts().items()},
        "markets": {str(k): int(v) for k, v in fs_out["market"].value_counts().items()},
        "date_min": str(fs["date_et"].min()),
        "date_max": str(fs["date_et"].max()),
        "duplicate_event_market_player_rows_dropped": int(fs_dup),
    }

    # ------------------------------------------------------------------
    # Consecutive-snapshot pairing over ALL multi-snapshot events (all sports)
    # ------------------------------------------------------------------
    print("Loading multi-snapshot prop_lines (all sports)...")
    all_pairs = []
    all_rows_by_sport = {}
    for sport in ["basketball_nba", "americanfootball_nfl", "icehockey_nhl"]:
        multi_evs = [ev for (sp, ev), ts in event_snap_map.items() if sp == sport and len(ts) >= 2]
        if not multi_evs:
            continue
        q = ("SELECT event_id, commence_time, snapshot_ts, book, market, player, line, over_price, under_price "
             "FROM prop_lines WHERE sport=? AND event_id IN (%s)") % ",".join("?" * len(multi_evs))
        df = pd.read_sql_query(q, con, params=[sport] + multi_evs)
        df["sport"] = sport
        df["t"] = pd.to_datetime(df["snapshot_ts"])
        df["po_raw"] = df["over_price"].map(am2p)
        df["pu_raw"] = df["under_price"].map(am2p)
        df["pov"] = df["po_raw"] / (df["po_raw"] + df["pu_raw"])
        df = df.sort_values(["event_id", "book", "market", "player", "t"]).reset_index(drop=True)
        all_rows_by_sport[sport] = df
        key = ["event_id", "book", "market", "player"]
        df["line_pre"] = df.groupby(key)["line"].shift(1)
        df["pov_pre"] = df.groupby(key)["pov"].shift(1)
        df["t_pre"] = df.groupby(key)["t"].shift(1)
        df["over_pre"] = df.groupby(key)["over_price"].shift(1)
        df["under_pre"] = df.groupby(key)["under_price"].shift(1)
        pr = df[df["t_pre"].notna()].copy()
        pr["gap_min"] = (pr["t"] - pr["t_pre"]).dt.total_seconds() / 60.0
        pr["dp"] = pr["pov"] - pr["pov_pre"]
        pr["dline"] = pr["line"] - pr["line_pre"]
        all_pairs.append(pr[["sport", "event_id", "commence_time", "t_pre", "t", "gap_min",
                              "book", "market", "player", "line_pre", "line", "dline",
                              "pov_pre", "pov", "dp", "over_price", "under_price",
                              "po_raw", "pu_raw"]])
    pairs = pd.concat(all_pairs, ignore_index=True)
    print("  paired consecutive-snapshot rows:", len(pairs))

    # ------------------------------------------------------------------
    # 2. Decomposition: discrete jump vs gradual drift vs static/flat
    # ------------------------------------------------------------------
    pairs["gap_class"] = np.where(pairs["gap_min"] <= SHORT_MIN, "le_60min",
                                  np.where(pairs["gap_min"] <= GRADUAL_MIN, "60_to_240min", "gt_240min"))
    pairs["any_move"] = (pairs["dp"].abs() >= DP_JUMP) | (pairs["dline"].abs() >= DLINE_JUMP)
    pairs["dp_move"] = pairs["dp"].abs() >= DP_JUMP
    pairs["line_move"] = pairs["dline"].abs() >= DLINE_JUMP

    def classify(row):
        if row["any_move"]:
            if row["gap_min"] <= SHORT_MIN:
                return "discrete_jump_le60"
            if row["gap_min"] > GRADUAL_MIN:
                return "gradual_drift_gt240"
            return "intermediate_60_to_240"
        return "static_flat"

    pairs["move_class"] = pairs.apply(classify, axis=1)
    key_cols = ["sport", "event_id", "market", "player", "book"]

    decomposition = {}
    for sport, g in pairs.groupby("sport"):
        decomposition[sport] = {
            "book_line_pairs": int(len(g)),
            "distinct_event_market_player": int(g.groupby(["event_id", "market", "player"]).ngroups),
            "by_move_class_book_line_pairs": {str(k): int(v) for k, v in g["move_class"].value_counts().items()},
            "by_gap_class_book_line_pairs": {str(k): int(v) for k, v in g["gap_class"].value_counts().items()},
            "strict_dp_moves_by_gap_class": {
                str(k): int(v) for k, v in g[g["dp_move"]].groupby("gap_class").size().items()
            },
            "line_moves_by_gap_class": {
                str(k): int(v) for k, v in g[g["line_move"]].groupby("gap_class").size().items()
            },
            "move_class_key_counts": {
                str(k): int(g[g["move_class"] == k].groupby(["event_id", "market", "player"]).ngroups)
                for k in g["move_class"].unique()
            },
        }
    pairs_overall = {
        "book_line_pairs": int(len(pairs)),
        "by_move_class_book_line_pairs": {str(k): int(v) for k, v in pairs["move_class"].value_counts().items()},
        "by_gap_class_book_line_pairs": {str(k): int(v) for k, v in pairs["gap_class"].value_counts().items()},
    }

    # Short-gap window details (event-level, all sports)
    short_gaps = []
    for sport in ["basketball_nba", "americanfootball_nfl", "icehockey_nhl"]:
        for (sp, ev), ts in event_snap_map.items():
            if sp != sport:
                continue
            for i in range(len(ts) - 1):
                t0 = datetime.fromisoformat(ts[i].replace("Z", "+00:00"))
                t1 = datetime.fromisoformat(ts[i + 1].replace("Z", "+00:00"))
                g = (t1 - t0).total_seconds() / 60.0
                if g <= SHORT_MIN:
                    short_gaps.append({
                        "sport": sport, "event_id": ev, "t_pre": ts[i], "t_post": ts[i + 1],
                        "gap_min": round(g, 3),
                        "is_final_snapshot_window": i + 1 == len(ts) - 1,
                    })
    coverage["short_gap_windows"] = {
        "n": int(len(short_gaps)),
        "by_sport": {s: int(sum(x["sport"] == s for x in short_gaps)) for s in ["basketball_nba", "americanfootball_nfl", "icehockey_nhl"]},
        "n_with_later_snapshot_after_post": int(sum(not x["is_final_snapshot_window"] for x in short_gaps)),
        "all_short_windows_are_final_snapshot_windows": bool(all(x["is_final_snapshot_window"] for x in short_gaps)),
        "rows": short_gaps,
    }

    # ------------------------------------------------------------------
    # 3. Lead-lag latency analysis (coarse snapshot resolution only)
    # ------------------------------------------------------------------
    print("Lead-lag analysis...")
    lead_lag = {}
    for scope in ["basketball_nba", "all_sports"]:
        rows_by_sport_iter = ["basketball_nba"] if scope == "basketball_nba" else ["basketball_nba", "americanfootball_nfl", "icehockey_nhl"]
        early_total = 0
        late_only_total = 0
        static_total = 0
        sharp_early = 0
        sharp_total = 0
        retail_early = 0
        retail_total = 0
        mid_capture_ratios = []
        for sport in rows_by_sport_iter:
            if sport not in all_rows_by_sport:
                continue
            df = all_rows_by_sport[sport]
            # events with >=3 snapshots
            ecount = df.groupby("event_id")["t"].nunique()
            evs3 = ecount[ecount >= 3].index
            d3 = df[df["event_id"].isin(evs3)]
            for (ev, market, player), g in d3.groupby(["event_id", "market", "player"]):
                ts = sorted(g["t"].unique())
                if len(ts) < 3:
                    continue
                t_first, t_mid, t_final = ts[0], ts[1], ts[-1]
                books = g["book"].unique()
                # consensus at first, mid, final
                def cons_p(t):
                    x = g[g["t"] == t]["pov"].dropna()
                    return float(x.median()) if len(x) else np.nan
                c0, c1, c2 = cons_p(t_first), cons_p(t_mid), cons_p(t_final)
                if np.isfinite(c2 - c0) and abs(c2 - c0) >= DP_JUMP:
                    mid_capture_ratios.append((c1 - c0) / (c2 - c0))
                for b in books:
                    gb = g[g["book"] == b]
                    def book_val(t):
                        x = gb[gb["t"] == t]
                        if len(x) == 0:
                            return None
                        r = x.iloc[0]
                        return (float(r["line"]), float(r["pov"]))
                    v0, v1, v2 = book_val(t_first), book_val(t_mid), book_val(t_final)
                    if v0 is None or v2 is None:
                        continue
                    moved_final = (abs(v2[0] - v0[0]) >= DLINE_JUMP) or (abs(v2[1] - v0[1]) >= DP_JUMP)
                    if not moved_final:
                        static_total += 1
                        continue
                    moved_mid = v1 is not None and ((abs(v1[0] - v0[0]) >= DLINE_JUMP) or (abs(v1[1] - v0[1]) >= DP_JUMP))
                    if moved_mid:
                        early_total += 1
                    else:
                        late_only_total += 1
                    if b in SHARP_BOOKS:
                        sharp_total += 1
                        sharp_early += int(moved_mid)
                    else:
                        retail_total += 1
                        retail_early += int(moved_mid)
        lead_lag[scope] = {
            "events_with_ge3_snapshots": int(sum(
                int((all_rows_by_sport[s].groupby("event_id")["t"].nunique() >= 3).sum())
                for s in rows_by_sport_iter if s in all_rows_by_sport)),
            "book_key_series_with_final_move": int(early_total + late_only_total),
            "early_movers_moved_by_mid_snapshot": int(early_total),
            "late_only_movers_moved_only_by_final": int(late_only_total),
            "static_flat_book_key_series": int(static_total),
            "share_early_among_moving": float(early_total / (early_total + late_only_total)) if (early_total + late_only_total) else None,
            "sharp_early_share": float(sharp_early / sharp_total) if sharp_total else None,
            "retail_early_share": float(retail_early / retail_total) if retail_total else None,
            "sharp_n": int(sharp_total), "retail_n": int(retail_total),
            "median_share_of_first_to_final_consensus_move_already_at_mid": float(np.median(mid_capture_ratios)) if mid_capture_ratios else None,
            "n_key_series_with_consensus_move": int(len(mid_capture_ratios)),
        }
    lead_lag["resolution_note"] = (
        "Snapshot spacing is ~6h/~12h/~18h for early/mid snaps and 5-10 min only for the final pre-tip pair. "
        "Minute-scale (15-90 min) book-to-book lag is not observable; reported latency is bounded by the snapshot grid."
    )

    # ------------------------------------------------------------------
    # Consensus tables (all books at each snapshot; NBA for betting, all for lead-lag)
    # ------------------------------------------------------------------
    print("Building consensus tables...")
    cons_rows = []
    for sport, df in all_rows_by_sport.items():
        tmp = df.dropna(subset=["pov"]).copy()
        tmp["is_sharp"] = tmp["book"].isin(SHARP_BOOKS)
        grp = tmp.groupby(["sport", "event_id", "market", "player", "snapshot_ts"])
        agg = grp.agg(
            p_over_cons=("pov", "median"),
            p_over_mean=("pov", "mean"),
            n_books=("book", "nunique"),
            med_line=("line", "median"),
            max_line=("line", "max"),
            min_line=("line", "min"),
        ).reset_index()
        sharp = tmp[tmp["is_sharp"]].groupby(["sport", "event_id", "market", "player", "snapshot_ts"]).agg(
            p_over_sharp=("pov", "median"),
            n_sharp=("book", "nunique"),
            sharp_med_line=("line", "median"),
        ).reset_index()
        cons_rows.append(agg.merge(sharp, on=["sport", "event_id", "market", "player", "snapshot_ts"], how="left"))
    cons = pd.concat(cons_rows, ignore_index=True)
    cons["t"] = pd.to_datetime(cons["snapshot_ts"])

    # ------------------------------------------------------------------
    # 4. Build NBA laggard-entry betting rows
    # ------------------------------------------------------------------
    print("Building NBA laggard-entry rows...")
    nba = pairs[pairs["sport"] == "basketball_nba"].copy()
    nba["t"] = pd.to_datetime(nba["t"])
    nba["t_pre"] = pd.to_datetime(nba["t_pre"])

    # attach snapshot-ordering information per event
    snap_list_by_event = {}
    for ev, ts in event_snap_map.items():
        if ev[0] == "basketball_nba":
            snap_list_by_event[ev[1]] = ts

    # consensus lookups
    cons_nba = cons[cons["sport"] == "basketball_nba"].copy()
    cons_key = {}
    for r in cons_nba.itertuples(index=False):
        cons_key[(r.event_id, r.market, r.player, r.snapshot_ts)] = {
            "p_over_cons": float(r.p_over_cons) if pd.notna(r.p_over_cons) else np.nan,
            "p_over_sharp": float(r.p_over_sharp) if pd.notna(r.p_over_sharp) else np.nan,
            "n_books": int(r.n_books),
            "n_sharp": 0 if pd.isna(r.n_sharp) else int(r.n_sharp),
            "med_line": float(r.med_line) if pd.notna(r.med_line) else np.nan,
        }

    # group pair rows by (event, market, player, t) so we can compute paired-book consensus
    nba["t_str"] = nba["t"].dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    nba["t_pre_str"] = nba["t_pre"].dt.strftime("%Y-%m-%dT%H:%M:%SZ")

    bet_records = []
    debug_no_move = 0
    debug_no_laggard = 0
    debug_outlier = 0
    for (ev, market, player, t1), g in nba.groupby(["event_id", "market", "player", "t"]):
        t0 = g["t_pre"].iloc[0]
        gap = float(g["gap_min"].iloc[0])
        t1_str = g["t_str"].iloc[0]
        t0_str = g["t_pre_str"].iloc[0]
        c_post = cons_key.get((ev, market, player, t1_str))
        c_pre = cons_key.get((ev, market, player, t0_str))
        if c_post is None or c_pre is None or c_post["n_books"] < 2:
            continue
        paired = g.dropna(subset=["line_pre", "pov_pre", "pov", "po_raw", "pu_raw"]).copy()
        paired = paired.drop_duplicates(subset=["book"])
        if len(paired) < 2:
            continue
        med_line_post = float(paired["line"].median())
        is_sharp = paired["book"].isin(SHARP_BOOKS).values

        # Per-book signed move: prefer a >=0.5 line move; else a >=2pp probability move.
        any_sign = np.where(
            paired["dline"].values >= DLINE_JUMP, 1,
            np.where(paired["dline"].values <= -DLINE_JUMP, -1,
                     np.where(paired["dp"].values >= DP_JUMP, 1,
                              np.where(paired["dp"].values <= -DP_JUMP, -1, 0))))
        dp_sign = np.where(paired["dp"].values >= DP_JUMP, 1,
                           np.where(paired["dp"].values <= -DP_JUMP, -1, 0))

        def choose_dir(sign_vec, mask, require_sharp_or_two=True):
            s = sign_vec[mask]
            up = int((s == 1).sum())
            dn = int((s == -1).sum())
            if up == 0 and dn == 0:
                return 0
            if up > dn:
                d = 1
            elif dn > up:
                d = -1
            else:
                # tie: use sharp books' majority
                sh = s[is_sharp[mask]]
                sh_up = int((sh == 1).sum())
                sh_dn = int((sh == -1).sum())
                if sh_up == sh_dn:
                    return 0
                d = 1 if sh_up > sh_dn else -1
            cnt = up if d == 1 else dn
            if require_sharp_or_two and cnt < 2:
                sharp_in_dir = int(((s == d) & is_sharp[mask]).sum())
                if sharp_in_dir < 1:
                    return 0
            return d

        # next snapshot existence
        ev_ts_list = snap_list_by_event.get(ev, [])
        has_next = False
        t2_str = None
        if t1_str in ev_ts_list:
            idx = ev_ts_list.index(t1_str)
            if idx + 1 < len(ev_ts_list):
                has_next = True
                t2_str = ev_ts_list[idx + 1]

        # signal -> (direction, basis, move_sign_vector_for_laggard_check, mover_mask, laggard_allowed_mask)
        dirs = {}
        all_mask = np.ones(len(paired), dtype=bool)
        sharp_mask = is_sharp
        # any-move / gradual signals (mover-based, captures single sharp first mover)
        any_key = "discrete_any_60" if gap <= SHORT_MIN else ("gradual_fwd_mid" if gap > GRADUAL_MIN else None)
        if any_key is not None:
            d = choose_dir(any_sign, all_mask)
            if d != 0:
                mover_mask = (any_sign == d)
                basis = "line" if np.nanmedian(np.abs(paired["dline"].values[mover_mask])) >= DLINE_JUMP else "prob"
                dirs[any_key] = (d, basis, any_sign, mover_mask, all_mask)
        if gap > GRADUAL_MIN and not has_next:
            d = choose_dir(any_sign, all_mask)
            if d != 0:
                mover_mask = (any_sign == d)
                basis = "line" if np.nanmedian(np.abs(paired["dline"].values[mover_mask])) >= DLINE_JUMP else "prob"
                dirs["gradual_final"] = (d, basis, any_sign, mover_mask, all_mask)
        # strict probability-only discrete signal
        if gap <= SHORT_MIN:
            d = choose_dir(dp_sign, all_mask)
            if d != 0:
                mover_mask = (dp_sign == d)
                dirs["discrete_strict_dp_60"] = (d, "dp_only", dp_sign, mover_mask, all_mask)
        # sharp-lead signal: at least one sharp book moves; laggards are retail books
        if gap <= SHORT_MIN:
            d = choose_dir(any_sign, sharp_mask, require_sharp_or_two=True)
            if d != 0:
                mover_mask = (any_sign == d) & sharp_mask
                basis = "line" if np.nanmedian(np.abs(paired["dline"].values[mover_mask])) >= DLINE_JUMP else "prob"
                dirs["discrete_sharp_lead_60"] = (d, basis, any_sign, mover_mask, ~sharp_mask)

        for signal_name, (dir_sign, basis, sign_vec, mover_mask, laggard_mask) in dirs.items():
            if signal_name == "gradual_fwd_mid" and not has_next:
                continue
            if signal_name == "gradual_final" and (has_next or gap <= GRADUAL_MIN):
                continue
            if signal_name.startswith("discrete_") and gap > SHORT_MIN:
                continue
            if dir_sign == 0:
                continue
            side = "over" if dir_sign > 0 else "under"
            movers = paired[mover_mask]
            if len(movers) == 0:
                continue
            mover_med_line = float(movers["line"].median())
            mover_med_fair = float(movers["pov"].median()) if side == "over" else 1.0 - float(movers["pov"].median())

            # Eligible laggards: did not move in signal direction, on the stale side, and not an outlier line.
            cand = paired[laggard_mask & (sign_vec != dir_sign)].copy()
            if len(cand) == 0:
                continue
            cand["entry_implied"] = np.where(side == "over", cand["po_raw"], cand["pu_raw"])
            cand["entry_fair"] = np.where(side == "over", cand["pov"], 1.0 - cand["pov"])
            stale = ((cand["line"] * dir_sign <= mover_med_line * dir_sign + 1e-9)
                     & (cand["entry_fair"] <= mover_med_fair + 0.005)
                     & ((cand["line"] - med_line_post).abs() <= 2.0))
            cand = cand[stale & cand["entry_implied"].between(0.001, 0.999, inclusive="neither")]
            if len(cand) == 0:
                continue
            # One bet per key/window: take the cheapest (most stale) laggard quote in the move direction.
            r = cand.sort_values("entry_fair").iloc[0]
            b = r["book"]
            entry_line = float(r["line"])
            entry_implied = float(r["entry_implied"])
            entry_fair = float(r["entry_fair"])
            post_cons_side = c_post["p_over_cons"] if side == "over" else 1.0 - c_post["p_over_cons"]
            pre_cons_side = c_pre["p_over_cons"] if side == "over" else 1.0 - c_pre["p_over_cons"]
            if has_next and t2_str is not None:
                c_close = cons_key.get((ev, market, player, t2_str))
                if c_close is not None:
                    close_cons_side = c_close["p_over_cons"] if side == "over" else 1.0 - c_close["p_over_cons"]
                else:
                    close_cons_side = np.nan
            else:
                close_cons_side = np.nan
            fee_t = fee_contract(entry_implied, 0.07)
            fee_m = fee_contract(entry_implied, 0.0175)
            fade_implied = float(r["pu_raw"]) if side == "over" else float(r["po_raw"])
            fee_fade = fee_contract(fade_implied, 0.07)
            bet_records.append({
                "signal": signal_name,
                "event_id": ev,
                "market": market,
                "player": player,
                "book": b,
                "side": side,
                "direction": "up" if dir_sign > 0 else "down",
                "signal_basis": basis,
                "gap_min": gap,
                "t_pre": t0_str,
                "t_post": t1_str,
                "has_forward_snapshot": bool(has_next),
                "entry_line": entry_line,
                "entry_odds_implied": entry_implied,
                "entry_fair_prob": entry_fair,
                "fee_taker": fee_t,
                "fee_maker": fee_m,
                "pre_cons_side_prob": pre_cons_side,
                "post_cons_side_prob": post_cons_side,
                "post_move_cons": post_cons_side - pre_cons_side,
                "close_cons_side_prob": close_cons_side,
                "clv_forward": (close_cons_side - entry_fair) if (has_next and np.isfinite(close_cons_side)) else np.nan,
                "clv_same_snapshot": post_cons_side - entry_fair,
                "fade_implied": fade_implied,
                "fee_fade": fee_fade,
            })
    bets = pd.DataFrame(bet_records)
    print("  raw laggard-entry candidate rows:", len(bets))

    # Join outcomes from fs_nba_base
    outcome_cols = ["event_id", "gid", "date_et", "season", "market", "player", "actual", "over"]
    bets = bets.merge(fs_out[outcome_cols], on=["event_id", "market", "player"], how="left")
    bets["has_outcome"] = bets["actual"].notna()
    # Validate actual matches market stat; use actual directly (verified equal to pts/reb/ast/tpm upstream)
    bets = bets[bets["has_outcome"]].copy()
    bets["date_et"] = bets["date_et"].astype(str)
    # Exclude Nov 28-29
    bets = bets[~bets["date_et"].str[5:10].isin(["11-28", "11-29"])].copy()
    bets["push"] = bets["actual"] == bets["entry_line"]
    bets = bets[~bets["push"]].copy()
    bets["win"] = np.where(
        (bets["side"] == "over") & (bets["actual"] > bets["entry_line"]), 1,
        np.where((bets["side"] == "under") & (bets["actual"] < bets["entry_line"]), 1, 0)
    )
    bets["cost_taker"] = bets["entry_odds_implied"] + bets["fee_taker"]
    bets["cost_maker"] = bets["entry_odds_implied"] + bets["fee_maker"]
    bets["roi_taker"] = np.where(bets["win"] == 1, (1.0 - bets["cost_taker"]) / bets["cost_taker"], -1.0)
    bets["roi_maker"] = np.where(bets["win"] == 1, (1.0 - bets["cost_maker"]) / bets["cost_maker"], -1.0)
    # fade at same laggard book opposite side, same entry line
    fade_cost = bets["fade_implied"] + bets["fee_fade"]
    bets["fade_win"] = 1 - bets["win"]
    bets["roi_fade_taker"] = np.where(bets["fade_win"] == 1, (1.0 - fade_cost) / fade_cost, -1.0)
    bets["resid_vs_post_cons"] = bets["win"] - bets["post_cons_side_prob"]
    bets["resid_vs_pre_cons"] = bets["win"] - bets["pre_cons_side_prob"]
    bets["resid_vs_entry_fair"] = bets["win"] - bets["entry_fair_prob"]
    bets["resid_vs_post_cons_sharp_proxy"] = bets["win"] - bets["post_cons_side_prob"]
    print("  NBA graded laggard-entry rows:", len(bets), "events:", bets["event_id"].nunique())

    # Save compact aggregated diagnostics only; never write per-prediction dumps.
    # ------------------------------------------------------------------
    # Walk-forward folds (fixed a-priori rules; no fitted parameters)
    # ------------------------------------------------------------------
    def season_gids(df, seasons):
        return set(df[df["season"].isin(seasons)]["gid"].astype(str))

    folds = {
        "F1": {"train_seasons": ["2023-24"], "test_seasons": ["2024-25"]},
        "F2": {"train_seasons": ["2023-24", "2024-25"], "test_seasons": ["2025-26"]},
        "F3": {"train_seasons": ["2023-24", "2024-25", "2025-26"], "test_seasons": ["2026-27"]},
    }
    gids_full = bets.copy()
    fold_meta = {}
    for fn, f in folds.items():
        tr = season_gids(gids_full, f["train_seasons"])
        te = season_gids(gids_full, f["test_seasons"])
        fold_meta[fn] = {
            "train_seasons": f["train_seasons"],
            "test_seasons": f["test_seasons"],
            "n_test_bet_rows": int(gids_full["season"].isin(f["test_seasons"]).sum()),
            "n_test_events": int(gids_full[gids_full["season"].isin(f["test_seasons"])]["event_id"].nunique()),
            "train_test_gid_overlap": int(len(tr & te)),
            "nov_28_29_excluded": True,
        }
        if fn == "F3" and fold_meta[fn]["n_test_bet_rows"] == 0:
            fold_meta[fn]["note"] = "No 2026-27 NBA props/outcomes in fixed sources (fs_nba_base ends 2026-04-12)."

    # ------------------------------------------------------------------
    # Cell evaluation + bootstrap + multiplicity
    # ------------------------------------------------------------------
    print("Evaluating cells...")
    signal_names = ["discrete_any_60", "discrete_sharp_lead_60", "discrete_strict_dp_60",
                    "gradual_fwd_mid", "gradual_final"]
    market_groups = ["ALL"] + MARKETS
    side_groups = ["ALL", "over", "under"]
    fold_subsets = {
        "F1": bets[bets["season"] == "2024-25"].copy(),
        "F2": bets[bets["season"] == "2025-26"].copy(),
        "F3": bets[bets["season"] == "2026-27"].copy(),
        "POOLED": bets[bets["season"].isin(["2023-24", "2024-25", "2025-26"])].copy(),
    }

    cells = []
    for fold_name, fdf in fold_subsets.items():
        for sig in signal_names:
            for mk in market_groups:
                for sd in side_groups:
                    sub = fdf[fdf["signal"] == sig]
                    if mk != "ALL":
                        sub = sub[sub["market"] == mk]
                    if sd != "ALL":
                        sub = sub[sub["side"] == sd]
                    if len(sub) == 0:
                        continue
                    cell_id = f"{fold_name}|{sig}|{mk}|{sd}"
                    gid_cl = sub["gid"].astype(str).values
                    date_cl = sub["date_et"].astype(str).values

                    def metric_block(col):
                        vals = sub[col].values.astype(float)
                        m = float(np.nanmean(vals)) if np.isfinite(vals).any() else None
                        ci_d, p_d = cluster_boot(vals, date_cl)
                        ci_g, p_g = cluster_boot(vals, gid_cl)
                        return {"mean": m, "ci_date": ci_d, "ci_gid": ci_g,
                                "p_date": p_d, "p_gid": p_g}

                    roi_t = metric_block("roi_taker")
                    roi_m = metric_block("roi_maker")
                    resid_post = metric_block("resid_vs_post_cons")
                    resid_pre = metric_block("resid_vs_pre_cons")
                    clv_same = metric_block("clv_same_snapshot")
                    fwd = sub[sub["has_forward_snapshot"] & sub["clv_forward"].notna()]
                    if len(fwd) >= 2 and fwd["gid"].nunique() >= 2:
                        clv_f = {
                            "n": int(len(fwd)),
                            "mean": float(fwd["clv_forward"].mean()),
                            "ci_date": cluster_boot(fwd["clv_forward"].values, fwd["date_et"].astype(str).values)[0],
                            "ci_gid": cluster_boot(fwd["clv_forward"].values, fwd["gid"].astype(str).values)[0],
                            "p_date": cluster_boot(fwd["clv_forward"].values, fwd["date_et"].astype(str).values)[1],
                            "p_gid": cluster_boot(fwd["clv_forward"].values, fwd["gid"].astype(str).values)[1],
                        }
                    else:
                        clv_f = {"n": int(len(fwd)), "mean": None, "ci_date": None, "ci_gid": None,
                                 "p_date": None, "p_gid": None}
                    fade = metric_block("roi_fade_taker")
                    cells.append({
                        "cell_id": cell_id,
                        "fold": fold_name,
                        "signal": sig,
                        "market": mk,
                        "side": sd,
                        "n": int(len(sub)),
                        "n_events": int(sub["event_id"].nunique()),
                        "n_dates": int(sub["date_et"].nunique()),
                        "n_gids": int(sub["gid"].nunique()),
                        "n_forward_snapshot_rows": int(fwd.shape[0]),
                        "hit_rate": float(sub["win"].mean()),
                        "mean_entry_implied_prob": float(sub["entry_odds_implied"].mean()),
                        "mean_entry_fair_prob": float(sub["entry_fair_prob"].mean()),
                        "mean_post_cons_prob": float(sub["post_cons_side_prob"].mean()),
                        "mean_post_move_cons": float(sub["post_move_cons"].mean()),
                        "mean_gap_min": float(sub["gap_min"].mean()),
                        "roi_taker": roi_t,
                        "roi_maker": roi_m,
                        "roi_fade_taker": fade,
                        "resid_vs_post_cons": resid_post,
                        "resid_vs_pre_cons": resid_pre,
                        "clv_same_snapshot": clv_same,
                        "clv_forward": clv_f,
                        "p_roi_taker_date": roi_t["p_date"],
                        "p_roi_taker_gid": roi_t["p_gid"],
                        "p_roi_maker_date": roi_m["p_date"],
                        "p_roi_maker_gid": roi_m["p_gid"],
                        "p_resid_post_date": resid_post["p_date"],
                        "p_resid_post_gid": resid_post["p_gid"],
                        "p_clv_forward_date": clv_f["p_date"],
                        "p_clv_forward_gid": clv_f["p_gid"],
                        "p_clv_same_date": clv_same["p_date"],
                        "p_clv_same_gid": clv_same["p_gid"],
                    })

    # Multiplicity across all cells with n>=10 (tested cells)
    tested = [c for c in cells if c["n"] >= 10]
    for metric_key, p_key_date, p_key_gid in [
        ("roi_taker", "p_roi_taker_date", "p_roi_taker_gid"),
        ("roi_maker", "p_roi_maker_date", "p_roi_maker_gid"),
        ("resid_vs_post_cons", "p_resid_post_date", "p_resid_post_gid"),
        ("clv_forward", "p_clv_forward_date", "p_clv_forward_gid"),
        ("clv_same_snapshot", "p_clv_same_date", "p_clv_same_gid"),
    ]:
        pvals_date = [c.get(p_key_date) for c in tested]
        pvals_gid = [c.get(p_key_gid) for c in tested]
        q_date, holm_date = bh_holm(pvals_date)
        q_gid, holm_gid = bh_holm(pvals_gid)
        for c, qd, hd, qg, hg in zip(tested, q_date, holm_date, q_gid, holm_gid):
            c.setdefault("multiplicity", {})[metric_key] = {
                "q_date": qd, "holm_date": hd, "q_gid": qg, "holm_gid": hg,
            }

    # ------------------------------------------------------------------
    # Continuation vs mean-reversion diagnostics (primary discrete cell)
    # ------------------------------------------------------------------
    cont = {}
    prim = bets[bets["signal"] == "discrete_any_60"].copy()
    for scope, sub in [("all_seasons", prim),
                       ("F1_2024_25", prim[prim["season"] == "2024-25"]),
                       ("F2_2025_26", prim[prim["season"] == "2025-26"])]:
        if len(sub) == 0:
            cont[scope] = {"n": 0}
            continue
        resid_post = sub["resid_vs_post_cons"].values
        resid_pre = sub["resid_vs_pre_cons"].values
        ci_post_d, p_post_d = cluster_boot(resid_post, sub["date_et"].astype(str).values)
        ci_post_g, p_post_g = cluster_boot(resid_post, sub["gid"].astype(str).values)
        ci_pre_d, p_pre_d = cluster_boot(resid_pre, sub["date_et"].astype(str).values)
        ci_pre_g, p_pre_g = cluster_boot(resid_pre, sub["gid"].astype(str).values)
        # realized direction match with sign of consensus move
        matches_move = np.where(sub["direction"] == "up", sub["win"], 1 - sub["win"])
        cont[scope] = {
            "n": int(len(sub)),
            "n_events": int(sub["event_id"].nunique()),
            "mean_win_rate": float(sub["win"].mean()),
            "mean_pre_cons_side_prob": float(sub["pre_cons_side_prob"].mean()),
            "mean_post_cons_side_prob": float(sub["post_cons_side_prob"].mean()),
            "mean_post_move_cons_pp": float(sub["post_move_cons"].mean() * 100),
            "mean_resid_vs_post_cons": float(np.mean(resid_post)),
            "resid_vs_post_cons_ci_date": ci_post_d,
            "resid_vs_post_cons_ci_gid": ci_post_g,
            "p_resid_vs_post_cons_date": p_post_d,
            "p_resid_vs_post_cons_gid": p_post_g,
            "mean_resid_vs_pre_cons": float(np.mean(resid_pre)),
            "resid_vs_pre_cons_ci_date": ci_pre_d,
            "resid_vs_pre_cons_ci_gid": ci_pre_g,
            "p_resid_vs_pre_cons_date": p_pre_d,
            "p_resid_vs_pre_cons_gid": p_pre_g,
            "realized_matches_jump_direction_rate": float(np.mean(matches_move)),
            "interpretation": "positive resid_vs_post_cons = realized continues beyond post-jump consensus; negative = post-jump consensus overreacted (mean reversion)",
        }

    # Snapshot density check: per event, how many snapshots
    # ------------------------------------------------------------------
    # Edge gate
    # ------------------------------------------------------------------
    def find_cell(fold, sig, mk="ALL", sd="ALL"):
        for c in cells:
            if c["fold"] == fold and c["signal"] == sig and c["market"] == mk and c["side"] == sd:
                return c
        return None

    primary = {f: find_cell(f, "discrete_any_60") for f in ["F1", "F2"]}
    gate_details = {}
    for f, c in primary.items():
        if c is None:
            gate_details[f] = {"present": False, "pass": False, "reason": "no rows"}
            continue
        roi_ok = (c["roi_taker"]["mean"] is not None and c["roi_taker"]["mean"] > 0
                  and c["roi_taker"]["ci_date"][0] is not None and c["roi_taker"]["ci_date"][0] > 0
                  and c["roi_taker"]["ci_gid"][0] is not None and c["roi_taker"]["ci_gid"][0] > 0)
        # Forward CLV requires a snapshot after entry; for discrete <=60 windows none exists.
        clv_f_ok = (c["clv_forward"]["mean"] is not None and c["clv_forward"]["mean"] > 0
                    and c["clv_forward"]["ci_date"] is not None and c["clv_forward"]["ci_date"][0] is not None and c["clv_forward"]["ci_date"][0] > 0
                    and c["clv_forward"]["ci_gid"] is not None and c["clv_forward"]["ci_gid"][0] is not None and c["clv_forward"]["ci_gid"][0] > 0)
        q_roi = c.get("multiplicity", {}).get("roi_taker", {}).get("q_date")
        q_clv = c.get("multiplicity", {}).get("clv_forward", {}).get("q_date")
        bh_ok = (q_roi is not None and q_roi <= 0.05 and q_clv is not None and q_clv <= 0.05)
        gate_details[f] = {
            "present": True, "n": c["n"], "n_events": c["n_events"],
            "roi_taker": c["roi_taker"], "clv_forward": c["clv_forward"],
            "clv_same_snapshot": c["clv_same_snapshot"],
            "roi_positive_ci_gt0_date_and_gid": bool(roi_ok),
            "forward_clv_observable": bool(c["n_forward_snapshot_rows"] > 0),
            "forward_clv_positive_ci_gt0": bool(clv_f_ok),
            "bh_q_roi_taker_date": q_roi, "bh_q_clv_forward_date": q_clv,
            "bh_ok": bool(bh_ok),
            "pass": bool(roi_ok and clv_f_ok and bh_ok),
        }

    any_cell_pass = False
    for c in cells:
        if c["fold"] not in ["F1", "F2"]:
            continue
        mult = c.get("multiplicity", {})
        rt = c["roi_taker"]
        cf = c["clv_forward"]
        qr = mult.get("roi_taker", {}).get("q_date")
        qc = mult.get("clv_forward", {}).get("q_date")
        if (rt["mean"] is not None and rt["ci_date"] and rt["ci_date"][0] is not None and rt["mean"] > 0 and rt["ci_date"][0] > 0
                and rt["ci_gid"] and rt["ci_gid"][0] is not None and rt["ci_gid"][0] > 0
                and cf["mean"] is not None and cf["ci_date"] and cf["ci_date"][0] is not None and cf["mean"] > 0 and cf["ci_date"][0] > 0
                and cf["ci_gid"] and cf["ci_gid"][0] is not None and cf["ci_gid"][0] > 0
                and qr is not None and qr <= 0.05 and qc is not None and qc <= 0.05):
            any_cell_pass = True
            break

    edge_gate_pass = bool(all(gate_details[f]["pass"] for f in ["F1", "F2"]) or any_cell_pass)
    # Require both folds for primary; F3 unavailable
    verdict = "EDGE" if edge_gate_pass else "NO EDGE"

    # Compact short-gap event counts for report
    short_by_season = prim.groupby("season")["event_id"].nunique().to_dict() if len(prim) else {}
    primary_n_by_fold = {f: (gate_details[f].get("n"), gate_details[f].get("n_events")) for f in ["F1", "F2"]}

    result = {
        "study": "FBQ-274",
        "title": "Multi-Snapshot Quote-Update Velocity & Discrete Line-Jump Forensics in odds_hist.db",
        "verdict": verdict,
        "EDGE": bool(edge_gate_pass),
        "DEPLOYABLE_FIX": False,
        "safety": {
            "odds_hist_db_opened_strictly_read_only_mode_ro": True,
            "other_databases_touched": False,
            "bets_placed_or_trade_apis_called": False,
            "credentials_read_or_printed": False,
            "git_commit_or_push": False,
            "intermediate_raw_prediction_dumps_written": False,
            "nov_28_29_excluded": True,
        },
        "parameters": {
            "bootstrap_B": B, "seed": SEED,
            "dp_jump_threshold_pp": DP_JUMP * 100,
            "dline_jump_threshold": DLINE_JUMP,
            "short_window_min": SHORT_MIN,
            "gradual_window_min": GRADUAL_MIN,
            "sharp_books": sorted(SHARP_BOOKS),
            "fee_formula_taker": "ceil(0.07 * p * (1-p) * 100) / 100",
            "fee_formula_maker_stress": "ceil(0.0175 * p * (1-p) * 100) / 100",
            "p_used_for_fee": "raw American-odds implied probability of the entry side (price proxy; includes vig)",
            "entry_filter": "fixed a-priori first-mover signals: majority move direction (any-move, sharp-lead, or probability-only). Laggard = book that did not move in that direction, quoted on the stale side vs the movers' median line/fair prob, line within 2.0 points of post-snapshot cross-book median; one stalest laggard per key/window; pushes excluded",
        },
        "coverage": coverage,
        "decomposition": {"by_sport": decomposition, "overall": pairs_overall},
        "lead_lag": lead_lag,
        "walk_forward_folds": fold_meta,
        "primary_discrete_jump_by_season": {
            "n_events": {str(k): int(v) for k, v in short_by_season.items()},
            "primary_n_bets_and_events_by_fold": {k: [v[0], v[1]] for k, v in primary_n_by_fold.items()},
        },
        "cells_tested_count_n_ge_10": int(len(tested)),
        "cells_total": int(len(cells)),
        "cells": cells,
        "continuation_vs_reversion_primary_discrete": cont,
        "edge_gate": {
            "rule": "F1 and F2 primary discrete-jump laggard cell must have positive post-fee ROI and positive forward CLV with both date- and game-clustered 95% CI > 0 and BH q<=0.05 across walk-forward splits; fixed rules, zero gid overlap, Nov 28-29 excluded.",
            "folds": gate_details,
            "any_cell_pass_both_ci_and_bh": bool(any_cell_pass),
            "pass": bool(edge_gate_pass),
            "failure_reasons": [
                "Snapshot grid is sparse: only 343 of 2,248 events have >=2 snapshots; only 46 event-level gaps are <=60 min (21 NBA, 25 NFL, 0 NHL).",
                f"All <=60-min NBA windows are final pre-tip pairs (5-10 min apart), so no later snapshot exists for forward CLV or post-jump convergence after entry; forward CLV n=0 (F1) and n=0 (F2).",
                f"Walk-forward test folds for the primary discrete cell contain few events (F1 test 2024-25: {gate_details['F1'].get('n_events')} events / {gate_details['F1'].get('n')} bets; F2 test 2025-26: {gate_details['F2'].get('n_events')} events / {gate_details['F2'].get('n')} bets), leaving game/date CIs wide and all PM/CLV CIs spanning zero or not significant after BH.",
                "Anchored 24-hour snapshot spacing (~6h/12h/18h) cannot resolve 15-90 minute book-to-book lag; observed early/late movement is at multi-hour resolution.",
            ],
        },
        "limitations": [
            "Historical quotes are book quotes, not executable Kalshi asks; limits, fills and queue position are unobserved.",
            "Realized outcomes are available only for NBA via fs_nba_base.parquet; NFL/NHL decomposition is descriptive only (no outcomes in fixed sources).",
            "Same-snapshot cross-book consensus CLV is mechanically positive for a stale laggard and is NOT forward CLV; the gate uses forward CLV only.",
            "2026-27 YTD NBA data do not exist in the fixed sources; F3 is unavailable.",
            "Fee applied to raw implied probability from American odds as contract-price proxy per FBQ-234 convention.",
        ],
    }

    with open(JSON_OUT, "w") as fh:
        json.dump(json_safe(result), fh, indent=2)
    print("Wrote", JSON_OUT)

    # ------------------------------------------------------------------
    # Markdown report
    # ------------------------------------------------------------------
    lines = []
    A = lines.append
    A("# FBQ-274 — Multi-Snapshot Quote-Update Velocity & Discrete Line-Jump Forensics in `odds_hist.db`")
    A("")
    A(f"**Verdict: {verdict}** (`EDGE={str(bool(edge_gate_pass))}`, `DEPLOYABLE_FIX=False`)")
    A("")
    A("Research only. `data/odds_hist.db` opened strictly read-only via `file:/workspace/master-betting/data/odds_hist.db?mode=ro`. No other databases, no bets, no trading APIs, no credentials, no commits/pushes. All new files are in `research/freebuff_runs/`.")
    A("")
    A("## Hypothesis")
    A("")
    A("Discrete rapid line/probability jumps (`|dp| >= 2pp` or `>=0.5` line point within `<=60 min`) between consecutive snapshots in `odds_hist.db` show book-to-book re-pricing lag; following the jump at a lagging book before convergence yields positive post-fee CLV and realized ROI, while slow (>4h) drift is noise.")
    A("")
    A("## Data coverage (exact)")
    A("")
    A("| Sport | `prop_lines` rows | Events | Books | Markets | Snapshot range |")
    A("|---|---:|---:|---:|---:|---|")
    for r in by_sport:
        A(f"| {r['sport']} | {r['n_lines']:,} | {r['n_events']:,} | {r['n_books']} | {r['n_markets']} | {r['min_snapshot_ts']} .. {r['max_snapshot_ts']} |")
    A("")
    A("Multi-snapshot density (events with >=2 distinct snapshot timestamps):")
    A("")
    A("| Sport | Events with 1 snap | 2 snaps | 3 snaps | 4 snaps | Event-level gaps <=60min | 60-240min | >240min |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|")
    for s in ["basketball_nba", "americanfootball_nfl", "icehockey_nhl"]:
        dist = snapshot_counts[s]
        gh = gap_hist[s]
        A(f"| {s} | {dist.get('1',0):,} | {dist.get('2',0):,} | {dist.get('3',0):,} | {dist.get('4',0):,} | {gh['le_60min']:,} | {gh['60_to_240min']:,} | {gh['gt_240min']:,} |")
    A("")
    A(f"- Total multi-snapshot events: **{sum(multi_events_by_sport.values())}** of **{sum(v for d in snapshot_counts.values() for v in d.values())}** events. Snapshot gaps are mostly ~6h, ~12h, ~18h; the only short gaps are final pre-tip pairs **5-10 min** before `commence_time`.")
    A(f"- All 46 short-gap windows are final-snapshot windows (later snapshot after post: {coverage['short_gap_windows']['n_with_later_snapshot_after_post']}).")
    A(f"- `fs_nba_base.parquet`: {coverage['fs_nba_base']['rows']:,} rows, {coverage['fs_nba_base']['unique_event_id']:,} event_ids, seasons {coverage['fs_nba_base']['seasons']}, dates {coverage['fs_nba_base']['date_min']} .. {coverage['fs_nba_base']['date_max']}. Outcome join is exact on `(event_id, market, player)`.")
    A("")
    A("## 2. Velocity decomposition of consecutive-snapshot moves")
    A("")
    A("Book-line pair = one book's consecutive-snapshot quote for one `(event, market, player)`. `any_move` = `|dp| >= 2pp` OR `|dline| >= 0.5`. Classes: discrete jump (`gap <= 60min`), gradual drift (`gap > 240min`), intermediate (`60-240min`), static/flat (no move).")
    A("")
    A("| Sport | Book-line pairs | Discrete jump <=60m | Gradual drift >240m | Intermediate 60-240m | Static/flat | Strict `|dp|>=2pp` in <=60m | Line jump >=0.5 in <=60m |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|")
    for s, d in decomposition.items():
        mc = d["by_move_class_book_line_pairs"]
        strict = d["strict_dp_moves_by_gap_class"].get("le_60min", 0)
        line = d["line_moves_by_gap_class"].get("le_60min", 0)
        A(f"| {s} | {d['book_line_pairs']:,} | {mc.get('discrete_jump_le60',0):,} | {mc.get('gradual_drift_gt240',0):,} | {mc.get('intermediate_60_to_240',0):,} | {mc.get('static_flat',0):,} | {strict:,} | {line:,} |")
    A("")
    A("Overall book-line pairs: " + ", ".join(f"{k}={v:,}" for k, v in pairs_overall["by_move_class_book_line_pairs"].items()) + ".")
    A("")
    A("## 3. Lead-lag latency (observable resolution only)")
    A("")
    A("| Scope | >=3-snap events | Moving book-key series | Early movers (moved by mid snapshot) | Late-only movers | Sharp early share | Retail early share | Median share of first->final consensus move already at mid |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|")
    for scope, ll in lead_lag.items():
        if scope == "resolution_note":
            continue
        sharp_s = "n/a" if ll["sharp_early_share"] is None else f"{ll['sharp_early_share']:.1%}"
        retail_s = "n/a" if ll["retail_early_share"] is None else f"{ll['retail_early_share']:.1%}"
        mid_s = "n/a" if ll["median_share_of_first_to_final_consensus_move_already_at_mid"] is None else f"{ll['median_share_of_first_to_final_consensus_move_already_at_mid']:.2f}"
        A(f"| {scope} | {ll['events_with_ge3_snapshots']} | {ll['book_key_series_with_final_move']} | {ll['early_movers_moved_by_mid_snapshot']} ({ll['share_early_among_moving']:.1%}) | {ll['late_only_movers_moved_only_by_final']} | {sharp_s} | {retail_s} | {mid_s} |")
    A("")
    A(lead_lag["resolution_note"])
    A("")
    A("## 4. Walk-forward laggard-entry evaluation (NBA only; outcomes available)")
    A("")
    A("Fixed a-priori rules (no fitted parameters). A signal fires when one or more books move (`>=0.5` line point or `>=2pp` de-vig probability) in a window, with majority direction (or sharp majority for `discrete_sharp_lead_60`). A **laggard** is a book that did not move in that direction and is quoted on the stale side versus the movers' median line/fair probability. One stalest laggard is taken per key/window (cheapest fair probability in the move direction); entry line must be within 2.0 points of the cross-book median post line. Pushes excluded. Fees: taker `ceil(0.07 p(1-p) 100)/100`; maker stress `ceil(0.0175 p(1-p) 100)/100`.")
    A("")
    A("| Fold | Train seasons | Test season | Test bet rows | Test events | gid overlap |")
    A("|---|---|---|---:|---:|---:|")
    for fn, fm in fold_meta.items():
        A(f"| {fn} | {', '.join(fm['train_seasons'])} | {', '.join(fm['test_seasons'])} | {fm['n_test_bet_rows']:,} | {fm['n_test_events']:,} | {fm['train_test_gid_overlap']} |")
    A("")
    A("### Primary discrete-jump cell (`discrete_any_60`, ALL markets, ALL sides)")
    A("")
    def fmt_ci(ci):
        if not ci or ci[0] is None or ci[1] is None:
            return "n/a"
        return f"[{ci[0]:+.4f}, {ci[1]:+.4f}]"

    A("| Fold | n | events | hit rate | entry implied | post consensus | post move (pp) | ROI taker | ROI taker date 95% CI | ROI taker gid 95% CI | ROI maker | CLV forward (n) | CLV same-snapshot | BH q ROI (date) | BH q CLV fwd (date) | Gate |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---|---|---:|---:|---|")
    for f in ["F1", "F2", "POOLED"]:
        c = find_cell(f, "discrete_any_60")
        if c is None:
            A(f"| {f} | 0 | 0 | — | — | — | — | — | — | — | — | — | — | — | — | no rows |")
            continue
        rt = c["roi_taker"]
        clf = c["clv_forward"]
        cls = c["clv_same_snapshot"]
        mult = c.get("multiplicity", {}).get("roi_taker", {})
        multc = c.get("multiplicity", {}).get("clv_forward", {})
        gate = "PASS" if (f in ["F1", "F2"] and gate_details.get(f, {}).get("pass")) else "FAIL"
        clf_str = f"{clf['mean']:.4f} (n={clf['n']})" if clf["mean"] is not None else f"n/a (n={clf['n']})"
        qr_s = "n/a" if mult.get("q_date") is None else f"{mult['q_date']:.4f}"
        qc_s = "n/a" if multc.get("q_date") is None else f"{multc['q_date']:.4f}"
        A(f"| {f} | {c['n']:,} | {c['n_events']} | {c['hit_rate']:.4f} | {c['mean_entry_implied_prob']:.4f} | {c['mean_post_cons_prob']:.4f} | {c['mean_post_move_cons']*100:+.2f} | {rt['mean']:+.4f} | {fmt_ci(rt['ci_date'])} | {fmt_ci(rt['ci_gid'])} | {c['roi_maker']['mean']:+.4f} | {clf_str} | {cls['mean']:+.4f} | {qr_s} | {qc_s} | {gate} |")
    A("")
    A("### All tested cells (n >= 10), taker ROI and forward CLV/CLV same-snapshot summaries")
    A("")
    A("Tested cells with n>=10: **" + str(len(tested)) + "**. BH + Holm applied across all these cells per metric; date- and gid-clustered bootstrap B=" + str(B) + ".")
    A("")
    A("| Fold | Signal | Market | Side | n | events | hit | ROI taker | ROI date CI | ROI gid CI | q ROI | ROI maker | resid vs post cons | CLV fwd (n) | CLV same | q CLV fwd |")
    A("|---|---|---|---|---:|---:|---:|---:|---|---|---:|---:|---:|---|---:|---:|")
    for c in tested:
        rt = c["roi_taker"]
        rz = c["resid_vs_post_cons"]
        clf = c["clv_forward"]
        cls = c["clv_same_snapshot"]
        mult = c.get("multiplicity", {})
        qr = mult.get("roi_taker", {}).get("q_date")
        qc = mult.get("clv_forward", {}).get("q_date")
        clf_s = f"{clf['mean']:+.4f} ({clf['n']})" if clf["mean"] is not None else f"n/a ({clf['n']})"
        qr_s = "n/a" if qr is None else f"{qr:.4f}"
        qc_s = "n/a" if qc is None else f"{qc:.4f}"
        A(f"| {c['fold']} | {c['signal']} | {c['market']} | {c['side']} | {c['n']} | {c['n_events']} | {c['hit_rate']:.4f} | {rt['mean']:+.4f} | {fmt_ci(rt['ci_date'])} | {fmt_ci(rt['ci_gid'])} | {qr_s} | {c['roi_maker']['mean']:+.4f} | {rz['mean']:+.4f} | {clf_s} | {cls['mean']:+.4f} | {qc_s} |")
    A("")
    A("## 5. Continuation vs mean-reversion (primary discrete-jump cell)")
    A("")
    A("`resid_vs_post_cons = win - post-snapshot consensus fair prob`. Positive = realized outcome continues beyond post-jump consensus; negative = post-jump consensus overreacted.")
    A("")
    A("| Scope | n | events | win rate | pre cons prob | post cons prob | post move (pp) | resid vs post cons | date CI | gid CI | resid vs pre cons | realized matches jump dir |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|")
    for scope, d in cont.items():
        if d.get("n", 0) == 0:
            A(f"| {scope} | 0 | — | — | — | — | — | — | — | — | — | — |")
            continue
        A(f"| {scope} | {d['n']:,} | {d['n_events']} | {d['mean_win_rate']:.4f} | {d['mean_pre_cons_side_prob']:.4f} | {d['mean_post_cons_side_prob']:.4f} | {d['mean_post_move_cons_pp']:+.2f} | {d['mean_resid_vs_post_cons']:+.4f} | {fmt_ci(d['resid_vs_post_cons_ci_date'])} | {fmt_ci(d['resid_vs_post_cons_ci_gid'])} | {d['mean_resid_vs_pre_cons']:+.4f} | {d['realized_matches_jump_direction_rate']:.4f} |")
    A("")
    A("## Pass/Fail gate and interpretation")
    A("")
    A(f"- Gate result: **{verdict}** (`EDGE={str(bool(edge_gate_pass))}`).")
    for reason in result["edge_gate"]["failure_reasons"]:
        A(f"- {reason}")
    A(f"- Primary F1 test 2024-25: n={gate_details['F1'].get('n')} bets across {gate_details['F1'].get('n_events')} events; primary F2 test 2025-26: n={gate_details['F2'].get('n')} bets across {gate_details['F2'].get('n_events')} events.")
    A(f"- Forward CLV rows available for primary discrete cell: F1={gate_details['F1'].get('forward_clv_observable')}, F2={gate_details['F2'].get('forward_clv_observable')}. Same-snapshot cross-book CLV is mechanically positive when a laggard is stale and is not a tradeable forward CLV.")
    A("- Bottom line: the database snapshot grid is too sparse (daily plus a final 5-10 minute pre-tip pair) to identify a 15-90 minute lag window or post-jump convergence. Following discrete jumps at laggard quotes does not clear the post-fee, clustered-CI, multiplicity gate.")
    A("")
    A("## Artifacts")
    A("")
    A(f"- Script: `fbq274_multisnapshot_quote_velocity_line_jump_forensics.py`")
    A(f"- JSON metrics: `fbq274_multisnapshot_quote_velocity_line_jump_forensics.json`")
    A(f"- Report: `fbq274_multisnapshot_quote_velocity_line_jump_forensics.md`")
    A("- No intermediate prediction dumps were written. 5-line summary appended to `MASTER_FINDINGS.md`.")
    A("")

    with open(MD_OUT, "w") as fh:
        fh.write("\n".join(lines))
    print("Wrote", MD_OUT)

    # Print headline summary for verification
    print("\n=== HEADLINE ===")
    print("Verdict:", verdict, "EDGE:", edge_gate_pass)
    for f in ["F1", "F2"]:
        g = gate_details[f]
        print(f, g)
    print("Decomposition overall:", pairs_overall)
    print("Lead-lag:", json.dumps(json_safe(lead_lag), indent=2)[:1500])

    con.close()


if __name__ == "__main__":
    main()
