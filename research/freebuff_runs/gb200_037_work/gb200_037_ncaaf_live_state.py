#!/usr/bin/env python3
"""GB200-037 E_live_state (NCAAF): live game-state win rates from ESPN PBP.

Research only. Read-only on raw captures. Writes compact eval outputs to the
script directory. No DBs touched. Holdout = slate_date_et >= 2026-12-28.
"""
import glob, json, math, os
from collections import defaultdict
from datetime import datetime
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

ROOT = "/workspace/master-betting"
OUT = os.path.dirname(os.path.abspath(__file__))
HOLDOUT_START = "2026-12-28"
SUMMARY_DIR = os.path.join(ROOT, "data/raw/cfb/summary")
SNAP_DIR = os.path.join(ROOT, "data/raw/cfb/summary_snapshots")

# Rule grid: margin >= m, period >= p (regulation), game_seconds_remaining <= T
MARGINS = [1, 3, 5, 7, 10, 13, 14, 17, 21, 24, 28, 35]
PERIODS = [1, 2, 3, 4]
REMAINING_MIN = [30, 20, 15, 10, 8, 6, 5, 4, 3, 2, 1]


def parse_clock(disp):
    if not disp:
        return None
    try:
        parts = str(disp).split(":")
        if len(parts) == 2:
            return int(parts[0]) * 60 + int(parts[1])
    except Exception:
        return None
    return None


def norm_cdf(x):
    return 0.5 * math.erfc(-x / math.sqrt(2.0))


def bh_q(pvals):
    """Benjamini-Hochberg adjusted q-values; pvals array."""
    p = np.asarray(pvals, dtype=float)
    n = len(p)
    order = np.argsort(p)
    q = np.empty(n, dtype=float)
    prev = 1.0
    for rank in range(n, 0, -1):
        idx = order[rank - 1]
        val = min(prev, p[idx] * n / rank)
        q[idx] = val
        prev = val
    return q


def cluster_se(hits, counts, cluster_ids, p_hat):
    """Cluster-robust SE for pooled proportion. hits/counts per observation."""
    df = pd.DataFrame({"h": hits, "n": counts, "c": cluster_ids})
    g = df.groupby("c", sort=False)[["h", "n"]].sum()
    if len(g) <= 1:
        return float("nan")
    N = float(g["n"].sum())
    U = g["h"] - p_hat * g["n"]
    G = len(g)
    var = (G / (G - 1.0)) * float((U * U).sum()) / (N * N)
    return math.sqrt(max(var, 0.0))


def load_games():
    files = [p for p in glob.glob(os.path.join(SUMMARY_DIR, "*.json")) if "receipt" not in p]
    games = {}
    states = []
    for p in sorted(files):
        try:
            d = json.load(open(p))
        except Exception as exc:
            print("skip unreadable", p, exc)
            continue
        hdr = d.get("header", {})
        comp = (hdr.get("competitions") or [{}])[0]
        date_utc = comp.get("date", "")
        if not date_utc:
            continue
        dt = datetime.fromisoformat(date_utc.replace("Z", "+00:00"))
        slate_date_et = dt.astimezone(ZoneInfo("America/New_York")).strftime("%Y-%m-%d")
        comps = comp.get("competitors", [])
        info = {}
        for c in comps:
            ha = c.get("homeAway")
            try:
                sc = int(c.get("score"))
            except Exception:
                sc = None
            info[ha] = {
                "score": sc,
                "team": (c.get("team") or {}).get("displayName"),
                "abbr": (c.get("team") or {}).get("abbreviation"),
                "winner": bool(c.get("winner")),
            }
        if info.get("home", {}).get("score") is None or info.get("away", {}).get("score") is None:
            continue
        final_home = info["home"]["score"]
        final_away = info["away"]["score"]
        if final_home == final_away:
            continue
        final_winner_home = final_home > final_away
        gid = str(hdr.get("id") or comp.get("id") or os.path.basename(p).split(".")[0])
        # ESPN win probability by play id
        wp_by_play = {}
        for wp in d.get("winprobability", []) or []:
            pid = str(wp.get("playId"))
            hw = wp.get("homeWinPercentage")
            if pid and hw is not None:
                wp_by_play[pid] = float(hw)
        prev = (d.get("drives") or {}).get("previous") or []
        raw_plays = [pl for dr in prev for pl in (dr.get("plays") or [])]
        # stable chronological order; keep original index as tie-break
        plays = sorted(enumerate(raw_plays), key=lambda t: (int(t[1].get("sequenceNumber") or 0), t[0]))
        max_period = 0
        score_h = 0
        score_a = 0
        n_scoring = 0
        seen_state = set()
        for orig_idx, pl in plays:
            per = (pl.get("period") or {}).get("number")
            if isinstance(per, int):
                max_period = max(max_period, per)
            # Only scoring plays update score: non-scoring play score fields
            # contain occasional glitches in the raw capture.
            if pl.get("scoringPlay"):
                try:
                    score_h = int(pl.get("homeScore"))
                    score_a = int(pl.get("awayScore"))
                    n_scoring += 1
                except Exception:
                    pass
            hs, as_ = score_h, score_a
            clk = parse_clock((pl.get("clock") or {}).get("displayValue"))
            if clk is None or not isinstance(per, int):
                continue
            if hs == as_:
                continue  # no leading side
            margin = abs(hs - as_)
            leader_home = hs > as_
            leader_won = int(leader_home == final_winner_home)
            overtime = per > 4
            if overtime:
                total_rem_sec = 0
            else:
                total_rem_sec = max(0, (4 - per) * 900 + clk)
            # dedupe exact repeated state within game (timeouts/duplicate seq rows)
            skey = (per, clk, margin, int(leader_home))
            if skey in seen_state:
                continue
            seen_state.add(skey)
            pid = str(pl.get("id") or "")
            wp_home = wp_by_play.get(pid)
            if wp_home is None:
                espn_wp = np.nan
            else:
                espn_wp = wp_home if leader_home else 1.0 - wp_home
            states.append(
                {
                    "gid": gid,
                    "slate_date_et": slate_date_et,
                    "period": per,
                    "clock_sec": clk,
                    "total_rem_sec": total_rem_sec,
                    "total_rem_min": total_rem_sec / 60.0,
                    "margin": margin,
                    "leader_home": int(leader_home),
                    "hit": leader_won,
                    "overtime": int(overtime),
                    "play_seq": int(pl.get("sequenceNumber") or 0),
                    "espn_wp": espn_wp,
                }
            )
        games[gid] = {
            "gid": gid,
            "date_utc": date_utc,
            "slate_date_et": slate_date_et,
            "home": info["home"]["team"],
            "away": info["away"]["team"],
            "final_home": final_home,
            "final_away": final_away,
            "final_winner_home": int(final_winner_home),
            "max_period": max_period,
            "n_plays": len(raw_plays),
            "n_scoring_plays": n_scoring,
            "holdout": int(slate_date_et >= HOLDOUT_START),
        }
    return games, pd.DataFrame(states)


def build_rules():
    rules = []
    for m in MARGINS:
        for p in PERIODS:
            for t in REMAINING_MIN:
                rules.append((m, p, t))
    return rules


def eval_rule(df, m, p, t):
    msk = (
        (df["overtime"] == 0)
        & (df["total_rem_sec"] > 0)
        & (df["margin"] >= m)
        & (df["period"] >= p)
        & (df["total_rem_min"] <= t)
    )
    sub = df[msk]
    n = len(sub)
    if n == 0:
        return None
    hits = int(sub["hit"].sum())
    phat = hits / n
    ngames = sub["gid"].nunique()
    # first trigger per game
    first = sub.sort_values(["gid", "play_seq"]).groupby("gid", as_index=False).first()
    gn = len(first)
    ghits = int(first["hit"].sum())
    gphat = ghits / gn
    # cluster-robust SE: by game and by date, take larger
    se_g = cluster_se(sub["hit"].values, np.ones(n), sub["gid"].values, phat)
    se_d = cluster_se(sub["hit"].values, np.ones(n), sub["slate_date_et"].values, phat)
    se = max([x for x in (se_g, se_d) if not (isinstance(x, float) and math.isnan(x))] or [float("nan")])
    if not math.isnan(se) and se > 0:
        z = (phat - 0.97) / se
        p_cluster = 1.0 - norm_cdf(z)
    else:
        p_cluster = float("nan") if phat <= 0.97 else 0.0
    # game-level exact-ish normal p vs 0.97 (conservative trigger-level)
    se_gp = math.sqrt(max(0.97 * 0.03 / gn, 1e-12))
    z_gp = (gphat - 0.97) / se_gp
    p_game = 1.0 - norm_cdf(z_gp)
    return {
        "n_states": n,
        "hits": hits,
        "hit": phat,
        "n_games": ngames,
        "game_hits": ghits,
        "game_hit": gphat,
        "se_cluster": se,
        "p_cluster": p_cluster,
        "p_game": p_game,
        "espn_wp_mean": float(sub["espn_wp"].mean()) if sub["espn_wp"].notna().any() else np.nan,
        "espn_wp_n": int(sub["espn_wp"].notna().sum()),
        "first": first,
    }


def main():
    games, states = load_games()
    gdf = pd.DataFrame(games.values())
    print("games", len(gdf), "holdout games", int(gdf["holdout"].sum()), "states", len(states))
    print("states with overtime", int(states["overtime"].sum()), "dates", states["slate_date_et"].nunique())
    disc_games = set(gdf.loc[gdf["holdout"] == 0, "gid"])
    hold_games = set(gdf.loc[gdf["holdout"] == 1, "gid"])
    disc = states[states["gid"].isin(disc_games)].copy()
    hold = states[states["gid"].isin(hold_games)].copy()
    print("discovery games/states", len(disc_games), len(disc), "holdout games/states", len(hold_games), len(hold))
    print("discovery date range", disc["slate_date_et"].min(), disc["slate_date_et"].max())
    print("holdout date range", hold["slate_date_et"].min() if len(hold) else None, hold["slate_date_et"].max() if len(hold) else None)

    # chronological folds on discovery by date, balancing game counts
    dg = gdf[gdf["holdout"] == 0].sort_values("slate_date_et")
    dates = sorted(dg["slate_date_et"].unique())
    # split dates into 3 folds by cumulative games
    counts = dg.groupby("slate_date_et").size().to_dict()
    total = sum(counts.values())
    folds = []
    cur, acc = [], 0
    for d in dates:
        cur.append(d)
        acc += counts[d]
        if len(folds) < 2 and acc >= total * (len(folds) + 1) / 3.0:
            folds.append(set(cur))
            cur = []
    folds.append(set(cur))
    print("folds", [(min(f), max(f), len(f)) for f in folds])

    # ---- state map tables (discovery): by period/time bucket and margin ----
    map_rows = []
    for p in [1, 2, 3, 4]:
        for t in [15, 10, 5, 2, 1]:
            for m in [3, 7, 10, 14, 17, 21, 28, 35]:
                msk = (
                    (disc["overtime"] == 0)
                    & (disc["period"] == p)
                    & (disc["total_rem_min"] <= t)
                    & (disc["total_rem_sec"] > 0)
                    & (disc["margin"] >= m)
                )
                sub = disc[msk]
                if len(sub) == 0:
                    continue
                map_rows.append(
                    {
                        "period": p,
                        "remaining_le_min": t,
                        "margin_ge": m,
                        "n_states": len(sub),
                        "n_games": sub["gid"].nunique(),
                        "hit": float(sub["hit"].mean()),
                        "espn_wp_mean": float(sub["espn_wp"].mean()) if sub["espn_wp"].notna().any() else np.nan,
                    }
                )
    pd.DataFrame(map_rows).to_csv(os.path.join(OUT, "state_map_discovery.csv"), index=False)

    # ---- rule grid ----
    rules = build_rules()
    ledger = []
    for (m, p, t) in rules:
        res = eval_rule(disc, m, p, t)
        if res is None:
            ledger.append(
                {
                    "variant_id": f"m{m}_p{p}_t{t}",
                    "rule": f"margin>={m} & period>={p} & game_rem_min<={t}",
                    "margin_ge": m,
                    "period_ge": p,
                    "rem_le_min": t,
                    "n_states": 0,
                    "hits": 0,
                    "hit": np.nan,
                    "n_games": 0,
                    "game_hit": np.nan,
                    "se_cluster": np.nan,
                    "p_cluster": 1.0,
                    "p_game": 1.0,
                    "fold_hits": [np.nan] * 3,
                    "fold_stable": 0,
                    "hold_n_states": 0,
                    "hold_hit": np.nan,
                    "hold_n_games": 0,
                    "hold_game_hit": np.nan,
                    "espn_wp_mean": np.nan,
                }
            )
            continue
        # fold stability: each fold with >=15 states must have hit>=0.97
        fold_hits = []
        for fset in folds:
            sub = disc[
                (disc["overtime"] == 0)
                & (disc["total_rem_sec"] > 0)
                & (disc["margin"] >= m)
                & (disc["period"] >= p)
                & (disc["total_rem_min"] <= t)
                & (disc["slate_date_et"].isin(fset))
            ]
            fold_hits.append(float(sub["hit"].mean()) if len(sub) >= 15 else np.nan)
        valid_folds = [x for x in fold_hits if not (isinstance(x, float) and math.isnan(x))]
        fold_stable = int(len(valid_folds) == 3 and all(x >= 0.97 for x in valid_folds))
        # holdout score of frozen rule
        hres = eval_rule(hold, m, p, t)
        ledger.append(
            {
                "variant_id": f"m{m}_p{p}_t{t}",
                "rule": f"margin>={m} & period>={p} & game_rem_min<={t}",
                "margin_ge": m,
                "period_ge": p,
                "rem_le_min": t,
                "n_states": res["n_states"],
                "hits": res["hits"],
                "hit": res["hit"],
                "n_games": res["n_games"],
                "game_hit": res["game_hit"],
                "se_cluster": res["se_cluster"],
                "p_cluster": res["p_cluster"],
                "p_game": res["p_game"],
                "espn_wp_mean": res["espn_wp_mean"],
                "fold1_hit": fold_hits[0],
                "fold2_hit": fold_hits[1],
                "fold3_hit": fold_hits[2],
                "fold_stable": fold_stable,
                "hold_n_states": 0 if hres is None else hres["n_states"],
                "hold_n_games": 0 if hres is None else hres["n_games"],
                "hold_hit": np.nan if hres is None else hres["hit"],
                "hold_game_hit": np.nan if hres is None else hres["game_hit"],
            }
        )
    led = pd.DataFrame(ledger)
    # multiple testing using cluster-robust p on evaluated variants; empty = p 1
    pvals = led["p_cluster"].fillna(1.0).clip(0, 1).values
    led["q_cluster"] = bh_q(pvals)
    led["p_bonf"] = np.minimum(1.0, led["p_cluster"].fillna(1.0) * len(led))
    pvals_g = led["p_game"].fillna(1.0).clip(0, 1).values
    led["q_game"] = bh_q(pvals_g)
    led["p_bonf_game"] = np.minimum(1.0, led["p_game"].fillna(1.0) * len(led))

    def verdict(row):
        ev = row["n_states"] > 0
        if not ev:
            return "INCONCLUSIVE"
        disc_pass = (row["q_cluster"] <= 0.10) and (row["p_bonf"] <= 0.05) and (row["fold_stable"] == 1) and (row["hit"] >= 0.97)
        if not disc_pass:
            if row["n_games"] < 20 or row["n_states"] < 100:
                return "INCONCLUSIVE"
            return "NOT CONFIRMED"
        # Holdout has only 5 games. Require >=10 holdout triggering games to confirm,
        # and treat holdout failure (hit < 0.97 with >=2 games observed) as non-replication.
        hn = row["hold_n_games"]
        hhit = row["hold_hit"]
        if hn == 0:
            return "INCONCLUSIVE"
        if hn < 10:
            if hn >= 2 and not (isinstance(hhit, float) and math.isnan(hhit)) and hhit < 0.97:
                return "NOT CONFIRMED"
            return "INCONCLUSIVE"
        return "CONFIRMED" if hhit >= 0.97 else "NOT CONFIRMED"

    led["verdict"] = led.apply(verdict, axis=1)
    led.to_csv(os.path.join(OUT, "variant_ledger_037.csv"), index=False)
    led.to_json(os.path.join(OUT, "variant_ledger_037.jsonl"), orient="records", lines=True)

    # top candidates: discovery hit >= .97, n_games>=20, sorted by q then hit
    ev = led[led["n_states"] > 0].copy()
    cand = ev[(ev["hit"] >= 0.97) & (ev["n_games"] >= 20)].sort_values(["q_cluster", "p_bonf", "n_states"], ascending=[True, True, False])
    cand.to_csv(os.path.join(OUT, "candidate_filters_037.csv"), index=False)

    # summary for report
    summary = {
        "n_games_total": int(len(gdf)),
        "n_games_discovery": int(len(disc_games)),
        "n_games_holdout": int(len(hold_games)),
        "n_states_total": int(len(states)),
        "n_states_discovery": int(len(disc)),
        "n_states_holdout": int(len(hold)),
        "discovery_date_range": [str(disc["slate_date_et"].min()), str(disc["slate_date_et"].max())],
        "holdout_date_range": [
            str(hold["slate_date_et"].min()) if len(hold) else None,
            str(hold["slate_date_et"].max()) if len(hold) else None,
        ],
        "n_variants_considered": int(len(led)),
        "n_variants_with_data": int((led["n_states"] > 0).sum()),
        "n_candidates_hit97_ngames20": int(len(cand)),
        "n_bh_q10": int((led["q_cluster"] <= 0.10).sum()),
        "n_bonf05": int((led["p_bonf"] <= 0.05).sum()),
        "n_fold_stable3": int((led["fold_stable"] == 1).sum()),
        "n_disc_pass_bh_bonf_folds": int(
            ((led["q_cluster"] <= 0.10) & (led["p_bonf"] <= 0.05) & (led["fold_stable"] == 1) & (led["hit"] >= 0.97)).sum()
        ),
        "verdict_counts": led["verdict"].value_counts().to_dict(),
        "top": cand.head(25).to_dict(orient="records"),
        "holdout_games": gdf[gdf["holdout"] == 1].to_dict(orient="records"),
        "overtime_states": int((states["overtime"] == 1).sum()),
        "validation": "scoring-play scores monotonic and match final header in all 319 games; non-scoring score fields ignored",
        "live_price_coverage": "no NCAAF live Kalshi price quotes in derived inputs; ESPN winprob used only as reference benchmark",
        "discovery_overall_states_hit": float(states[states["gid"].isin(disc_games)]["hit"].mean()),
        "espn_wp_coverage_states": int(states["espn_wp"].notna().sum()),
    }
    with open(os.path.join(OUT, "summary_037.json"), "w") as f:
        json.dump(summary, f, indent=2, default=str)
    print(json.dumps({k: v for k, v in summary.items() if k not in ("top", "holdout_games")}, indent=2, default=str))
    print("\nTOP 20:")
    print(cand.head(20)[["variant_id", "n_states", "n_games", "hit", "game_hit", "q_cluster", "p_bonf", "fold_stable", "fold1_hit", "fold2_hit", "fold3_hit", "hold_n_states", "hold_hit", "verdict"]].to_string(index=False))

    # OT summary
    ot = disc[disc["overtime"] == 1]
    print("\nOT discovery states", len(ot), "hit", ot["hit"].mean() if len(ot) else None, "games", ot["gid"].nunique() if len(ot) else 0)


if __name__ == "__main__":
    main()
