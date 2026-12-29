#!/usr/bin/env python3
"""Round 583: light read-only extraction of the 2026-27 sharp bookmaker tape's
OPEN alternate game-line rungs (NBA/NFL/NHL alternate_spreads + alternate_totals,
one open ladder snapshot per event) joined to the event-level final scores
established in the round 579 outcome join, plus the matched closing consensus
at the same (event, market, rung) for the open-to-close drift look.

Writes only research/model_continuous/round_583/open_game_ladder_panel_583.csv
and extract_meta.json. No model fit, no bootstrap (CoS-108)."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

ROOT = Path("/workspace/master-betting")
ROUND = Path(__file__).resolve().parent
TAPE = ROOT / "research/runpod_gpu/batch14_build/data/sharp_event_odds.parquet"
R579_PANEL = ROOT / "research/model_continuous/round_579/game_ladder_panel_579.csv"

MARKETS = ["alternate_spreads", "alternate_totals"]
SPORTS = ["nba", "nfl", "nhl"]


def imp(p):
    p = pd.to_numeric(p, errors="coerce")
    return np.where(p < 0, -p / (100.0 - p), 100.0 / (p + 100.0))


def pt_date_of(series):
    return pd.to_datetime(series).dt.tz_convert("America/Los_Angeles").dt.strftime("%Y-%m-%d")


def devig_consensus(s):
    """s: raw rows for one kind selection. Returns consensus rung frame."""
    s = s.copy()
    s["imp"] = imp(s["price"])
    s = s[np.isfinite(s["imp"]) & (s["imp"] > 0) & (s["imp"] < 1)].copy()
    parts = []

    # spreads: home/away pair at opposite points; canonical rung = home handicap
    sp = s[s.market == "alternate_spreads"].copy()
    sp = sp[sp.outcome.isin(sp.home_team) | sp.outcome.isin(sp.away_team)].copy()
    sp["side"] = np.where(sp.outcome == sp.home_team, "Home", "Away")
    sp["rung"] = np.where(sp.outcome == sp.home_team, sp.point, -sp.point)
    spg = sp.groupby(["sport", "event_id", "bookmaker", "rung", "side"], as_index=False)["imp"].mean()
    piv = spg.pivot_table(index=["sport", "event_id", "bookmaker", "rung"], columns="side",
                          values="imp", aggfunc="mean").reset_index()
    piv = piv.dropna(subset=["Home", "Away"])
    piv["p"] = piv["Home"] / (piv["Home"] + piv["Away"])
    parts.append(piv[["sport", "event_id", "bookmaker", "rung", "p"]].assign(market="alternate_spreads"))

    # totals: Over/Under at same point
    to = s[s.market == "alternate_totals"].copy()
    to = to[to.outcome.isin(["Over", "Under"])].copy()
    to["rung"] = to.point.astype(float)
    tog = to.groupby(["sport", "event_id", "bookmaker", "rung", "outcome"], as_index=False)["imp"].mean()
    piv = tog.pivot_table(index=["sport", "event_id", "bookmaker", "rung"], columns="outcome",
                          values="imp", aggfunc="mean").reset_index()
    piv = piv.dropna(subset=["Over", "Under"])
    piv["p"] = piv["Over"] / (piv["Over"] + piv["Under"])
    parts.append(piv[["sport", "event_id", "bookmaker", "rung", "p"]].assign(market="alternate_totals"))

    bp = pd.concat(parts, ignore_index=True)
    meta_pair = {"book_pairs": int(len(bp)),
                 "by_sport_market": {f"{k[0]}:{k[1]}": int(v) for k, v in
                                     bp.groupby(["sport", "market"]).size().items()}}
    agg = bp.groupby(["sport", "event_id", "market", "rung"]).agg(
        p_raw=("p", "median"), nbooks=("bookmaker", "nunique"),
        disp=("p", lambda v: v.std(ddof=1) if len(v) >= 2 else np.nan)).reset_index()
    agg["integer_rung"] = (agg.rung % 1 == 0).astype(int)
    return agg, meta_pair


def main():
    cols = ["sport", "kind", "snapshot_ts", "commence_time", "event_id", "home_team", "away_team",
            "bookmaker", "market", "outcome", "point", "price"]
    t = pq.read_table(TAPE, columns=cols).to_pandas()
    base = t[t.sport.isin(SPORTS) & t.market.isin(MARKETS)].copy()
    base["event_id"] = base["event_id"].astype(str)
    base["sport"] = base["sport"].astype(str)
    base["market"] = base["market"].astype(str)

    op = base[base.kind == "open"].copy()
    meta = {
        "raw_rows_by_sport": {k: int(v) for k, v in op.groupby("sport").size().items()},
        "raw_rows_total": int(len(op)),
        "open_events_by_sport": {k: int(v) for k, v in op.groupby("sport").event_id.nunique().items()},
        "open_snapshots_per_event_max": int(op.groupby(["sport", "event_id"]).snapshot_ts.nunique().max()),
        "books": int(op.bookmaker.nunique()),
    }

    agg, meta_pair = devig_consensus(op)
    meta["open_book_pairs"] = meta_pair
    meta["open_consensus_rungs"] = int(len(agg))
    meta["open_consensus_rungs_by_sport_market"] = {f"{k[0]}:{k[1]}": int(v) for k, v in
                                                    agg.groupby(["sport", "market"]).size().items()}

    ev = op.groupby(["sport", "event_id"]).agg(
        commence_time=("commence_time", "first"), home_team=("home_team", "first"),
        away_team=("away_team", "first")).reset_index()
    ev["pt_date"] = pt_date_of(ev.commence_time)
    agg = agg.merge(ev[["sport", "event_id", "pt_date"]], on=["sport", "event_id"], how="left")
    meta["pt_date_range"] = {"min": str(agg.pt_date.min()), "max": str(agg.pt_date.max())}
    meta["events_by_sport_ptdate"] = {f"{k[0]}:{k[1]}": int(v) for k, v in
                                      ev.groupby(["sport", "pt_date"]).size().items()}

    # ---- closing consensus for the same events (close if present else close_alts) ----
    cl_rows = base[base.kind.isin(["close", "close_alts"])].copy()
    kk = cl_rows.groupby(["sport", "event_id"])["kind"].transform(
        lambda v: "close" if (v == "close").any() else "close_alts")
    cl_rows = cl_rows[cl_rows.kind == kk].copy()
    cl_agg, meta_pair_cl = devig_consensus(cl_rows)
    meta["close_book_pairs"] = meta_pair_cl
    meta["close_consensus_rungs"] = int(len(cl_agg))
    cl_agg = cl_agg.rename(columns={"p_raw": "p_close"})[
        ["sport", "event_id", "market", "rung", "p_close"]]

    # ---- outcomes from the round 579 event-level join ----
    r579 = pd.read_csv(R579_PANEL)
    r579["sport"] = r579["sport"].astype(str)
    r579["event_id"] = r579["event_id"].astype(str)
    evy = r579[["sport", "event_id", "pt_date", "hs", "as_", "match_date", "match_src"]].drop_duplicates()
    assert int(evy.groupby(["sport", "event_id"]).hs.nunique().gt(1).sum()) == 0
    assert int(evy.groupby(["sport", "event_id"]).as_.nunique().gt(1).sum()) == 0
    evy = evy.drop_duplicates(["sport", "event_id"])
    meta["r579_unique_events"] = int(len(evy))
    open_events = set(agg.event_id)
    meta["open_events_in_r579"] = int(agg.event_id.isin(set(evy.event_id)).sum())

    p = agg.merge(evy[["sport", "event_id", "hs", "as_", "match_date", "match_src", "pt_date"]],
                  on=["sport", "event_id"], how="inner", suffixes=("", "_r579"))
    meta["events_with_outcome"] = int(p.groupby(["sport", "event_id"]).ngroups)
    meta["pt_date_mismatch_events"] = int((p.pt_date != p.pt_date_r579).sum())
    p = p.drop(columns=["pt_date_r579"])
    meta["rung_rows_with_outcome_before_push"] = int(len(p))

    is_total = p.market == "alternate_totals"
    total_pts = p.hs + p.as_
    margin = p.hs - p.as_
    y = np.where(is_total, (total_pts > p.rung).astype(float), ((margin + p.rung) > 0).astype(float))
    push = np.where(is_total, total_pts == p.rung, (margin + p.rung) == 0)
    p["push"] = push.astype(int)
    p["y"] = y
    meta["push_rows_total"] = int(p.push.sum())
    meta["push_rows_by_sport_market"] = {f"{k[0]}:{k[1]}": int(v) for k, v in
                                         p[p.push == 1].groupby(["sport", "market"]).size().items()}
    p = p[p.push == 0].copy()

    p = p[np.isfinite(p.p_raw) & (p.p_raw > 0) & (p.p_raw < 1)].copy()

    # ---- close consensus join -> prob_drift ----
    p = p.merge(cl_agg, on=["sport", "event_id", "market", "rung"], how="left")
    p["prob_drift"] = p["p_close"] - p["p_raw"]
    meta["close_matched_rows"] = int(p.p_close.notna().sum())
    meta["close_matched_events"] = int(p[p.p_close.notna()].groupby(["sport", "event_id"]).ngroups)
    meta["close_matched_rows_by_sport"] = {k: int(v) for k, v in
                                           p[p.p_close.notna()].groupby("sport").size().items()}

    p = p[["sport", "event_id", "pt_date", "market", "rung", "p_raw", "nbooks", "disp",
           "integer_rung", "p_close", "prob_drift", "y", "hs", "as_", "push", "match_date", "match_src"]]
    p = p.sort_values(["sport", "event_id", "market", "rung"]).reset_index(drop=True)
    p.to_csv(ROUND / "open_game_ladder_panel_583.csv", index=False)

    # ---- descriptive metadata (no fit) ----
    meta["panel_rows"] = int(len(p))
    meta["panel_events"] = int(p.groupby(["sport", "event_id"]).ngroups)
    meta["rows_by_sport_market"] = {f"{k[0]}:{k[1]}": int(v) for k, v in
                                    p.groupby(["sport", "market"]).size().items()}
    meta["events_by_sport"] = {k: int(v) for k, v in p.groupby("sport").event_id.nunique().items()}
    meta["rows_by_sport_ptdate"] = {f"{k[0]}:{k[1]}": int(v) for k, v in
                                    p.groupby(["sport", "pt_date"]).size().items()}
    meta["events_by_sport_ptdate_ok"] = {f"{k[0]}:{k[1]}": int(v) for k, v in
                                         p.drop_duplicates(["sport", "event_id"]).groupby(
                                             ["sport", "pt_date"]).size().items()}
    folds = {
        "train1_le_2026-12-19": p.pt_date <= "2026-12-19",
        "test1_2026-12-20_to_12-22": (p.pt_date >= "2026-12-20") & (p.pt_date <= "2026-12-22"),
        "test2_ge_2026-12-23": p.pt_date >= "2026-12-23",
        "train2_le_2026-12-22": p.pt_date <= "2026-12-22",
    }
    meta["rows_by_fold_bucket"] = {k: int(m.sum()) for k, m in folds.items()}
    meta["events_by_fold_bucket"] = {k: int(p[m].groupby(["sport", "event_id"]).ngroups)
                                     for k, m in folds.items()}
    meta["events_by_sport_fold_bucket"] = {
        k: {s: int(v) for s, v in p[m].groupby("sport").event_id.nunique().items()}
        for k, m in folds.items()}
    meta["nbooks_dist"] = {str(k): int(v) for k, v in p.nbooks.value_counts().sort_index().items()}
    meta["nbooks_stats"] = {
        "n": int(p.nbooks.notna().sum()),
        "single_book_rows": int((p.nbooks == 1).sum()),
        "single_book_share": float((p.nbooks == 1).mean()),
        "median": float(p.nbooks.median()),
        "mean": float(p.nbooks.mean()),
    }
    meta["disp_stats"] = p.disp.describe().to_dict()
    meta["disp_nonmissing_rows"] = int(p.disp.notna().sum())
    meta["disp_nonmissing_test_rows"] = int(p[(p.pt_date >= "2026-12-20") & p.disp.notna()].shape[0])
    meta["drift_stats"] = p.prob_drift.describe().to_dict()
    meta["drift_abs_stats"] = p.prob_drift.abs().describe().to_dict()
    meta["drift_matched_test_rows"] = int(p[(p.pt_date >= "2026-12-20") & p.prob_drift.notna()].shape[0])
    meta["p_raw_stats"] = p.p_raw.describe().to_dict()
    meta["p_close_stats"] = p.p_close.describe().to_dict()
    meta["rung_stats"] = p.rung.describe().to_dict()
    meta["integer_rung_rows"] = int((p.integer_rung == 1).sum())
    meta["integer_rung_share"] = float((p.integer_rung == 1).mean())
    meta["means"] = {f"{k[0]}:{k[1]}": float(v) for k, v in
                     p.groupby(["sport", "market"]).p_raw.mean().items()}
    meta["mean_y"] = {f"{k[0]}:{k[1]}": float(v) for k, v in
                      p.groupby(["sport", "market"]).y.mean().items()}
    meta["factor_describe"] = {
        "p_raw": {"n": int(p.p_raw.notna().sum()), "mean": float(p.p_raw.mean()),
                  "sd": float(p.p_raw.std(ddof=0)), "min": float(p.p_raw.min()),
                  "median": float(p.p_raw.median()), "max": float(p.p_raw.max())},
        "logit_sq": {"n": int(p.p_raw.notna().sum()),
                     "mean": float((np.log(p.p_raw / (1 - p.p_raw)) ** 2).mean()),
                     "sd": float((np.log(p.p_raw / (1 - p.p_raw)) ** 2).std(ddof=0))},
        "disp": {"n": int(p.disp.notna().sum()), "mean": float(p.disp.mean()),
                 "sd": float(p.disp.std(ddof=0)), "median": float(p.disp.median()),
                 "min": float(p.disp.min()), "max": float(p.disp.max())},
        "prob_drift": {"n": int(p.prob_drift.notna().sum()), "mean": float(p.prob_drift.mean()),
                       "sd": float(p.prob_drift.std(ddof=0)),
                       "median": float(p.prob_drift.median()),
                       "min": float(p.prob_drift.min()), "max": float(p.prob_drift.max())},
        "nbooks": {"n": int(p.nbooks.notna().sum()), "mean": float(p.nbooks.mean()),
                   "sd": float(p.nbooks.std(ddof=0)), "min": float(p.nbooks.min()),
                   "median": float(p.nbooks.median()), "max": float(p.nbooks.max())},
    }
    lg = np.log(p.p_raw / (1 - p.p_raw)) ** 2
    meta["leakage_guard_corr_y"] = {
        "p_raw": float(p.p_raw.corr(p.y)),
        "logit_sq": float(lg.corr(p.y)),
        "disp": float(p.disp.corr(p.y)),
        "prob_drift": float(p.prob_drift.corr(p.y)),
        "nbooks": float(p.nbooks.corr(p.y)),
        "integer_rung": float(p.integer_rung.corr(p.y)),
    }
    (ROUND / "extract_meta.json").write_text(json.dumps(meta, indent=2, default=str))
    print(json.dumps({k: meta[k] for k in (
        "raw_rows_total", "open_book_pairs", "open_consensus_rungs", "panel_rows", "panel_events",
        "rows_by_sport_market", "outcome_join" if False else "events_with_outcome",
        "push_rows_total", "pt_date_mismatch_events", "rows_by_fold_bucket",
        "events_by_fold_bucket", "disp_nonmissing_rows", "disp_nonmissing_test_rows",
        "close_matched_rows", "close_matched_events", "drift_matched_test_rows",
        "nbooks_stats", "integer_rung_rows", "integer_rung_share", "leakage_guard_corr_y")},
        indent=2, default=str))


if __name__ == "__main__":
    main()
