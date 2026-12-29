#!/usr/bin/env python3
"""Round 587 metadata-only preflight (NO outcomes): size the NFL alternate-spread
close ladder on the 2026-27 sharp bookmaker tape and the key-number 3/7 rung
subsets. Reads only sharp_event_odds.parquet (4.1 MB); writes preflight_587.json.
No fit, no scores, no outcome join."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

ROOT = Path("/workspace/master-betting")
ROUND = Path(__file__).resolve().parent
TAPE = ROOT / "research/runpod_gpu/batch14_build/data/sharp_event_odds.parquet"

KEYS = (3.0, -3.0, 7.0, -7.0)


def imp(p):
    p = pd.to_numeric(p, errors="coerce")
    return np.where(p < 0, -p / (100.0 - p), 100.0 / (p + 100.0))


def pt_date_of(series):
    return pd.to_datetime(series).dt.tz_convert("America/Los_Angeles").dt.strftime("%Y-%m-%d")


def key_sign(rung):
    """Signed key-number inclusion for a rung near a key value m in {+-3,+-7}.
    rung = -m + 0.5 -> the exact-m margin is a home cover (+1);
    rung = -m - 0.5 -> it is excluded (-1); else 0. Returns (sign, key_value)."""
    sign = np.zeros(len(rung), dtype=int)
    keyv = np.full(len(rung), np.nan)
    for m in KEYS:
        rp = -m + 0.5
        rm = -m - 0.5
        a = np.isclose(rung, rp, atol=1e-9)
        b = np.isclose(rung, rm, atol=1e-9)
        sign[a] = 1
        keyv[a] = m
        sign[b] = -1
        keyv[b] = m
    return sign, keyv


def main():
    cols = ["sport", "kind", "snapshot_ts", "commence_time", "event_id", "home_team", "away_team",
            "bookmaker", "market", "outcome", "point", "price"]
    s = pq.read_table(TAPE, columns=cols).to_pandas()
    s = s[(s.sport == "nfl") & (s.market == "alternate_spreads") & s.kind.isin(["close", "close_alts"])].copy()
    # one close ladder per event: close if present else close_alts
    kk = s.groupby("event_id")["kind"].transform(lambda v: "close" if (v == "close").any() else "close_alts")
    s = s[s.kind == kk].copy()
    s["imp"] = imp(s["price"])
    s = s[np.isfinite(s["imp"]) & (s["imp"] > 0) & (s["imp"] < 1)].copy()
    sp = s[s.outcome.isin(s.home_team) | s.outcome.isin(s.away_team)].copy()
    sp["rung"] = np.where(sp.outcome == sp.home_team, sp.point, -sp.point)
    sp["side"] = np.where(sp.outcome == sp.home_team, "Home", "Away")
    piv = sp.pivot_table(index=["event_id", "bookmaker", "rung"], columns="side",
                         values="imp", aggfunc="mean").reset_index()
    piv = piv.dropna(subset=["Home", "Away"])
    piv["p"] = piv["Home"] / (piv["Home"] + piv["Away"])
    agg = piv.groupby(["event_id", "rung"]).agg(
        p_raw=("p", "median"), nbooks=("bookmaker", "nunique"),
        disp=("p", lambda v: v.std(ddof=1) if len(v) >= 2 else np.nan)).reset_index()
    ev = s.groupby("event_id").agg(
        commence_time=("commence_time", "first"), home_team=("home_team", "first"),
        away_team=("away_team", "first"), ladder_kind=("kind", "first"),
        snapshot_ts=("snapshot_ts", "first")).reset_index()
    ev["pt_date"] = pt_date_of(ev.commence_time)
    agg = agg.merge(ev, on="event_id", how="left")
    agg["pt_date"] = pt_date_of(agg.commence_time)

    sign, keyv = key_sign(agg.rung.to_numpy(float))
    agg["key_sign"] = sign
    agg["key_val"] = keyv

    # implied key-number point mass per (event, key value) from adjacent consensus rungs
    idx = agg.set_index(["event_id", "rung"]).p_raw
    mass_map = {}
    for eid, grp in agg.groupby("event_id"):
        rp_by_key = {}
        for m in KEYS:
            rp = -m + 0.5
            rm = -m - 0.5
            if rp in grp.rung.values and rm in grp.rung.values:
                p_rp = grp.loc[grp.rung == rp, "p_raw"].iloc[0]
                p_rm = grp.loc[grp.rung == rm, "p_raw"].iloc[0]
                rp_by_key[m] = float(p_rp - p_rm)
            else:
                rp_by_key[m] = None
        mass_map[eid] = rp_by_key
    def mass_lookup(row):
        if row["key_sign"] == 0:
            return np.nan
        return mass_map[row["event_id"]].get(float(row["key_val"]), np.nan)
    agg["key_implied_mass"] = agg.apply(mass_lookup, axis=1)
    agg["key_implied_mass_signed"] = agg["key_sign"] * agg["key_implied_mass"]

    def fold_bucket(d):
        pt = d.pt_date.astype(str)
        return np.where(pt <= "2026-11-14", "train1_le_1114",
                        np.where(pt <= "2026-12-04", "test1_1115_1204", "test2_ge_1205"))

    agg["fold_bucket"] = fold_bucket(agg)
    out = {
        "nfl_altspread_tape_rows": int(len(s)),
        "nfl_altspread_events": int(agg.event_id.nunique()),
        "consensus_rung_rows": int(len(agg)),
        "rows_by_fold_bucket": {k: int(v) for k, v in agg.fold_bucket.value_counts().sort_index().items()},
        "events_by_fold_bucket": {k: int(v) for k, v in agg.groupby("fold_bucket").event_id.nunique().sort_index().items()},
        "pt_date_min": str(agg.pt_date.min()),
        "pt_date_max": str(agg.pt_date.max()),
        "events_by_pt_date": {str(k): int(v) for k, v in agg.groupby("pt_date").event_id.nunique().sort_index().items()},
        "rows_by_pt_date": {str(k): int(v) for k, v in agg.groupby("pt_date").size().sort_index().items()},
        "rung_values": {str(k): int(v) for k, v in agg.rung.value_counts().sort_index().items()},
        "rungs_per_event": {"min": int(agg.groupby("event_id").size().min()),
                            "median": float(agg.groupby("event_id").size().median()),
                            "max": int(agg.groupby("event_id").size().max())},
        "key_inclusion_rows": int((agg.key_sign != 0).sum()),
        "key_inclusion_plus": int((agg.key_sign == 1).sum()),
        "key_inclusion_minus": int((agg.key_sign == -1).sum()),
        "key_exact_rows": int(agg.rung.isin([-7, -3, 3, 7]).sum()),
        "key_exact_int_rungs": {str(k): int(v) for k, v in
                                 agg[agg.rung.isin([-7, -3, 3, 7])].groupby("rung").size().items()},
        "key_implied_mass_nonmissing_rows": int(np.isfinite(agg.key_implied_mass_signed).sum()),
        "key_implied_mass_nonmissing_events": int(agg[np.isfinite(agg.key_implied_mass_signed)].event_id.nunique()),
        "rows_look_inclusion_by_fold": {str(k): int(v) for k, v in
                                        agg[agg.key_sign != 0].fold_bucket.value_counts().sort_index().items()},
        "rows_look_exact_by_fold": {str(k): int(v) for k, v in
                                    agg[agg.rung.isin([-7, -3, 3, 7])].fold_bucket.value_counts().sort_index().items()},
        "rows_look_mass_by_fold": {str(k): int(v) for k, v in
                                   agg[np.isfinite(agg.key_implied_mass_signed)].fold_bucket.value_counts().sort_index().items()},
        "nbooks_dist": {str(k): int(v) for k, v in agg.nbooks.value_counts().sort_index().items()},
        "p_raw_desc": {"min": float(agg.p_raw.min()), "mean": float(agg.p_raw.mean()),
                       "median": float(agg.p_raw.median()), "max": float(agg.p_raw.max())},
        "ladder_kind_by_events": {str(k): int(v) for k, v in ev.ladder_kind.value_counts().items()},
        "home_team_values": sorted(ev.home_team.unique().tolist()),
    }
    (ROUND / "preflight_587.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
