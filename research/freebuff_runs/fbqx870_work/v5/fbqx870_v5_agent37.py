#!/usr/bin/env python3
"""FBQ-870 v5 (Agent37 sandbox): 12/16-leg ticket construction study with
game- and date-clustered SE (larger reported).

Pre-registered (fixed before any holdout result was read):
  constructions per date, per pool, per k in {12,16}, 1000 seeded draws each
    random          k distinct legs (tickers), unconstrained
    one_per_game    k distinct games, one random leg each
    anti            one_per_game + at most one over/yes-favourite leg per
                    (ET 2-hour start slot, sport); unknown slot => no slot rule
  pricing: P_eff = prod(ask)/h  (h = fraction of named multiple retained:
           1.0, 0.8, 0.6); cost = P_eff + f*P_eff*(1-P_eff), f = 0.07 taker,
           0.0175 maker-stress; ROI = 1/cost-1 if all legs hit else -1.
  inference: per-date paired diff (construction - random, same pool/date/k);
           cluster SE by game (anchor game) and by date, report the larger.
  splits: train <= 2026-09-30 ; test 2026-10-01..2026-11-30 ;
          holdout 2026-12-01..2026-12-26.
  NOMINATE only if anti-minus-random diff has mean>0 and t>=3.0 in BOTH test and
  holdout, for BOTH k, at h in {0.8,0.6} with taker fee, in BOTH pools
  (all legs and slot-known legs).  Otherwise KILL.
"""
from __future__ import annotations

import json
import math
import os
import zlib
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 20261227 + 870
N_DRAWS = 1000
KS = (12, 16)
HAIRCUTS = (1.0, 0.8, 0.6)
FEES = {"taker": 0.07, "maker_stress": 0.0175}
CONS = ("random", "one_per_game", "anti")
POOLS = ("all", "slotknown")
SPLITS = ("train", "test", "holdout")
TRAIN_END = "2026-09-30"
TEST_END = "2026-11-30"
DATA_END = "2026-12-26"


def find_input() -> Path:
    base = Path(os.environ["AGENT37_INPUT_DIR"])
    for d in (base, base / "input"):
        if (d / "kalshi_legs.jsonl").exists():
            return d
    raise FileNotFoundError("kalshi_legs.jsonl not found")


def split_of(date: str) -> str:
    if date <= TRAIN_END:
        return "train"
    if date <= TEST_END:
        return "test"
    return "holdout"


def load_legs(d: Path, meta: dict) -> pd.DataFrame:
    rows = []
    with open(d / "kalshi_legs.jsonl") as f:
        for line in f:
            if line.strip():
                rows.append(json.loads(line))
    legs = pd.DataFrame(rows)
    meta["rows_raw"] = int(len(legs))
    meta["columns"] = list(legs.columns)
    legs["date"] = pd.to_datetime(legs["date"]).dt.strftime("%Y-%m-%d")
    meta["date_min"] = legs["date"].min()
    meta["date_max"] = legs["date"].max()
    meta["dates_raw"] = int(legs["date"].nunique())
    assert legs["date"].max() <= DATA_END, "post-holdout data present"
    legs["ask"] = legs["ask"].astype(float)
    legs["outcome_hit"] = legs["outcome_hit"].astype(int)
    legs = legs[(legs["ask"] >= 0.85) & (legs["ask"] <= 0.95)]
    meta["rows_in_band"] = int(len(legs))

    sides = legs.groupby("kalshi_ticker")["side"].nunique()
    both = set(sides[sides > 1].index)
    meta["tickers_both_sides"] = int(len(both))
    legs = legs[~legs["kalshi_ticker"].isin(both)]
    n0 = len(legs)
    legs = legs.drop_duplicates(["kalshi_ticker", "side"])
    meta["exact_dups_dropped"] = int(n0 - len(legs))
    return legs.reset_index(drop=True)


def add_slots(legs: pd.DataFrame, d: Path, meta: dict) -> pd.DataFrame:
    snap = pd.read_parquet(d / "kalshi_pregame_snapshots.parquet",
                           columns=["ticker", "game_start_utc"])
    start = snap.groupby("ticker")["game_start_utc"].min()
    ts = pd.to_datetime(legs["kalshi_ticker"].map(start), utc=True, errors="coerce")
    has = ts.notna().to_numpy()
    et = ts.dt.tz_convert("America/New_York")
    slate = et.dt.strftime("%Y-%m-%d").fillna("").to_numpy()
    hh = et.dt.hour.fillna(0).to_numpy().astype(int)
    mm = et.dt.minute.fillna(0).to_numpy().astype(int)
    slot = np.where(has, (hh * 60 + mm) // 120, -1)
    mismatch = has & (slate != legs["date"].to_numpy())
    meta["snapshot_matched_legs"] = int(has.sum())
    meta["snapshot_slate_mismatch_dropped"] = int(mismatch.sum())
    legs = legs.assign(slot=slot, has_slot=has)
    legs = legs[~mismatch].reset_index(drop=True)
    meta["slot_known_legs"] = int((legs["slot"] >= 0).sum())
    return legs


def add_direction(legs: pd.DataFrame) -> pd.DataFrame:
    lt = legs["leg_type"].astype(str)
    is_ou = lt.str.startswith("game_total") | lt.str.startswith("player")
    side = legs["side"].astype(str).str.lower()
    direction = np.where(is_ou, np.where(side == "yes", "over", "under"),
                         np.where(side == "yes", "team_yes", "team_no"))
    cls = np.isin(direction, ["over", "team_yes"])
    sport_code = legs["sport"].astype("category").cat.codes.to_numpy().astype(int)
    bkey = np.where(cls & (legs["slot"].to_numpy() >= 0),
                    legs["slot"].to_numpy() * 10 + sport_code, -1)
    game_code = legs["game"].astype("category").cat.codes.to_numpy().astype(int)
    legs = legs.assign(direction=direction, cls=cls, bkey=bkey, game_code=game_code)
    return legs


def draw_random(n, k, rng):
    return rng.choice(n, size=k, replace=False)


def draw_one_per_game(game, k, rng):
    n = len(game)
    perm = rng.permutation(n)
    _, first = np.unique(game[perm], return_index=True)
    if len(first) < k:
        return None
    return perm[np.sort(first)[:k]]


def draw_anti(game, cls, bkey, k, rng):
    n = len(game)
    used_g, used_b, out = set(), set(), []
    for i in rng.permutation(n):
        g = game[i]
        if g in used_g:
            continue
        b = bkey[i] if cls[i] else -1
        if b >= 0 and b in used_b:
            continue
        out.append(i)
        used_g.add(g)
        if b >= 0:
            used_b.add(b)
        if len(out) == k:
            return np.array(out)
    return None


def roi_vec(prod: np.ndarray, hit: np.ndarray, h: float, fee: float):
    p_eff = prod / h
    cost = p_eff + fee * p_eff * (1.0 - p_eff)
    assert np.all(cost < 1.0), "ticket cost >= 1"
    return np.where(hit == 1, 1.0 / cost - 1.0, -1.0)


def cluster_se_arrays(sums: np.ndarray, ns: np.ndarray, m: float):
    n = float(ns.sum())
    if n <= 0:
        return float("nan"), 0
    mask = ns > 0
    G = int(mask.sum())
    if G < 2:
        return float("nan"), G
    ss = float(np.sum((sums[mask] - ns[mask] * m) ** 2))
    se = math.sqrt(ss / (n * n) * (G / (G - 1.0)))
    return se, G


def new_acc(D, G):
    return [np.zeros(D, dtype=float), np.zeros(D, dtype=np.int64),
            np.zeros(G, dtype=float), np.zeros(G, dtype=np.int64)]


def per_date_rows(legs: pd.DataFrame, D: int, G: int):
    rows, lift_acc = [], {s: np.zeros(6) for s in SPLITS}
    dates = sorted(legs["date"].unique())
    date_idx = {d: i for i, d in enumerate(dates)}
    acc_level, acc_diff = {}, {}
    for pool in POOLS:
        P = legs if pool == "all" else legs[legs["slot"] >= 0]
        for date, g in P.groupby("date", sort=True):
            game = g["game_code"].to_numpy()
            cls = g["cls"].to_numpy()
            bkey = g["bkey"].to_numpy()
            ask = g["ask"].to_numpy()
            hit = g["outcome_hit"].to_numpy()
            n = len(g)
            sp = split_of(date)
            di = date_idx[date]
            for k in KS:
                rng = np.random.default_rng(SEED + zlib.crc32(f"{pool}|{date}|{k}".encode()))
                prods = {c: [] for c in CONS}
                hits = {c: [] for c in CONS}
                anchors = {c: [] for c in CONS}
                for _ in range(N_DRAWS):
                    for c in CONS:
                        if c == "random":
                            idx = draw_random(n, k, rng) if n >= k else None
                        elif c == "one_per_game":
                            idx = draw_one_per_game(game, k, rng)
                        else:
                            idx = draw_anti(game, cls, bkey, k, rng)
                        if idx is not None:
                            prods[c].append(float(np.prod(ask[idx])))
                            hits[c].append(int(hit[idx].all()))
                            anchors[c].append(int(game[idx].min()))
                prods = {c: np.array(prods[c], dtype=float) for c in CONS}
                hits = {c: np.array(hits[c], dtype=int) for c in CONS}
                anchors = {c: np.array(anchors[c], dtype=np.int64) for c in CONS}
                rois = {}
                for c in CONS:
                    for h in HAIRCUTS:
                        for fn, fr in FEES.items():
                            rois[(c, h, fn)] = (roi_vec(prods[c], hits[c], h, fr)
                                                if len(prods[c]) else np.array([]))
                for h in HAIRCUTS:
                    for fn in FEES:
                        var = f"h{h}_{fn}"
                        for c in CONS:
                            if not len(rois[(c, h, fn)]):
                                continue
                            key = (pool, k, c, var, sp)
                            a = acc_level.setdefault(key, new_acc(D, G))
                            roi = rois[(c, h, fn)]
                            an = anchors[c]
                            a[0][di] += float(roi.sum())
                            a[1][di] += len(roi)
                            np.add.at(a[2], an, roi)
                            np.add.at(a[3], an, 1)
                        for c2 in ("one_per_game", "anti"):
                            if not len(rois[(c2, h, fn)]) or not len(rois[("random", h, fn)]):
                                continue
                            key = (pool, k, c2, var, sp)
                            a = acc_diff.setdefault(key, new_acc(D, G))
                            z = rois[(c2, h, fn)] - rois[("random", h, fn)]
                            an = anchors[c2]
                            a[0][di] += float(z.sum())
                            a[1][di] += len(z)
                            np.add.at(a[2], an, z)
                            np.add.at(a[3], an, 1)
                for c in CONS:
                    row = {"pool": pool, "date": date, "split": sp, "k": k, "cons": c,
                           "n_draws": int(len(prods[c])), "n_legs_pool": int(n),
                           "n_games_pool": int(len(np.unique(game))),
                           "mean_prod": float(prods[c].mean()) if len(prods[c]) else np.nan,
                           "hit_rate": float(hits[c].mean()) if len(hits[c]) else np.nan}
                    for h in HAIRCUTS:
                        for fn in FEES:
                            r = rois[(c, h, fn)]
                            row[f"roi_h{h}_{fn}"] = float(r.mean()) if len(r) else np.nan
                    rows.append(row)
            if n >= 2:
                same = (game[:, None] == game[None, :])
                off = ~np.eye(n, dtype=bool)
                ms, md = same & off, (~same) & off
                x = hit.astype(float)
                acc = lift_acc[sp]
                acc[0] += ms.sum(); acc[1] += (x[:, None] * ms).sum(); acc[2] += (x[:, None] * ms * x[None, :]).sum()
                acc[3] += md.sum(); acc[4] += (x[:, None] * md).sum(); acc[5] += (x[:, None] * md * x[None, :]).sum()
    return pd.DataFrame(rows), lift_acc, acc_level, acc_diff


def stats_row(kind, pool, c, ref, k, h, fn, sp, y, hit, prod, acc=None):
    n = int(len(y))
    if acc is None or acc[1].sum() == 0:
        return {"kind": kind, "pool": pool, "construction": c, "vs": ref or "",
                "k": k, "haircut": h, "pricing": fn, "split": sp, "n_dates": 0,
                "n_tickets": 0, "mean": np.nan, "se_date_clustered": np.nan,
                "se_game_clustered": np.nan, "se_larger": np.nan,
                "t": np.nan, "p_normal": np.nan, "mean_hit_rate": np.nan,
                "mean_prod_ask": np.nan}
    ds, dn, gs, gn = acc
    dmask = dn > 0
    n_dates = int(dmask.sum())
    n_tickets = int(dn.sum())
    m = float(ds.sum() / dn.sum())
    se_date, _ = cluster_se_arrays(ds, dn, m)
    se_game, _ = cluster_se_arrays(gs, gn, m)
    cands = [x for x in (se_date, se_game) if np.isfinite(x)]
    se = max(cands) if cands else float("nan")
    t = m / se if np.isfinite(se) and se > 0 else float("nan")
    p = math.erfc(abs(t) / math.sqrt(2.0)) if np.isfinite(t) else float("nan")
    return {"kind": kind, "pool": pool, "construction": c, "vs": ref or "",
            "k": k, "haircut": h, "pricing": fn, "split": sp, "n_dates": n_dates,
            "n_tickets": n_tickets, "mean": m, "se_date_clustered": se_date,
            "se_game_clustered": se_game, "se_larger": se, "t": t, "p_normal": p,
            "mean_hit_rate": float(np.nanmean(hit)) if len(hit) else np.nan,
            "mean_prod_ask": float(np.nanmean(prod)) if len(prod) else np.nan}


def ledger_and_tests(per: pd.DataFrame, acc_level, acc_diff):
    ledger = []
    for pool in POOLS:
        for c in CONS:
            for k in KS:
                for h in HAIRCUTS:
                    for fn in FEES:
                        var = f"h{h}_{fn}"
                        for sp in SPLITS:
                            s = per[(per.pool == pool) & (per.cons == c) & (per.k == k) & (per.split == sp)]
                            s = s[s.n_draws > 0]
                            y = s[f"roi_h{h}_{fn}"].to_numpy(float)
                            ledger.append(stats_row("level", pool, c, None, k, h, fn, sp, y,
                                                    s["hit_rate"].to_numpy(float),
                                                    s["mean_prod"].to_numpy(float),
                                                    acc_level.get((pool, k, c, var, sp))))
    for pool in POOLS:
        for c2 in ("one_per_game", "anti"):
            for k in KS:
                for h in HAIRCUTS:
                    for fn in FEES:
                        var = f"h{h}_{fn}"
                        for sp in SPLITS:
                            a = per[(per.pool == pool) & (per.cons == c2) & (per.k == k) & (per.split == sp)].set_index("date")
                            b = per[(per.pool == pool) & (per.cons == "random") & (per.k == k) & (per.split == sp)].set_index("date")
                            common = a.index.intersection(b.index)
                            a = a.loc[common]; b = b.loc[common]
                            ok = (a.n_draws > 0) & (b.n_draws > 0)
                            d = (a[f"roi_h{h}_{fn}"] - b[f"roi_h{h}_{fn}"])[ok].to_numpy(float)
                            ledger.append(stats_row("diff", pool, c2, "random", k, h, fn, sp, d,
                                                    np.array([]), np.array([]),
                                                    acc_diff.get((pool, k, c2, var, sp))))
    led = pd.DataFrame(ledger)
    p = led["p_normal"].to_numpy(float)
    m = np.isfinite(p)
    q = np.full(len(p), np.nan)
    if m.sum():
        pv = p[m]
        order = np.argsort(pv)
        ranked = pv[order] * len(pv) / np.arange(1, len(pv) + 1)
        ranked = np.minimum.accumulate(ranked[::-1])[::-1]
        tmp = np.empty(len(pv)); tmp[order] = np.clip(ranked, 0, 1)
        q[m] = tmp
    led["q_bh_all_variants"] = q
    return led


def verdict(led: pd.DataFrame):
    checks = {}
    ok_all = True
    for pool in POOLS:
        for k in KS:
            for h in (0.8, 0.6):
                for sp in ("test", "holdout"):
                    r = led[(led.kind == "diff") & (led.pool == pool) & (led.construction == "anti")
                            & (led.k == k) & (led.haircut == h) & (led.pricing == "taker") & (led.split == sp)]
                    r = r.iloc[0]
                    passed = bool(r["mean"] > 0 and r["t"] >= 3.0)
                    checks[f"{pool}|k{k}|h{h}|{sp}"] = {"mean": float(r["mean"]), "t": float(r["t"]),
                                                       "n_dates": int(r["n_dates"]), "pass": passed}
                    ok_all = ok_all and passed
    return ("NOMINATE" if ok_all else "KILL"), checks


def main():
    out = Path(os.environ["AGENT37_OUTPUT_DIR"])
    out.mkdir(parents=True, exist_ok=True)
    d = find_input()
    meta = {}
    legs = load_legs(d, meta)
    legs = add_slots(legs, d, meta)
    legs = add_direction(legs)
    meta["legs_final"] = int(len(legs))
    meta["dates_final"] = int(legs["date"].nunique())
    meta["games_final"] = int(legs["game"].nunique())
    meta["split_legs"] = {s: int((legs["date"].map(split_of) == s).sum()) for s in SPLITS}
    meta["split_dates"] = {s: int(legs.loc[legs["date"].map(split_of) == s, "date"].nunique()) for s in SPLITS}
    meta["direction_counts"] = {k: int(v) for k, v in legs["direction"].value_counts().items()}
    meta["slot_known_split_legs"] = {s: int(((legs["date"].map(split_of) == s) & (legs["slot"] >= 0)).sum()) for s in SPLITS}
    D = int(legs["date"].nunique())
    G = int(legs["game_code"].max()) + 1

    per, lift_acc, acc_level, acc_diff = per_date_rows(legs, D, G)
    per.to_csv(out / "fbqx870_v5_per_date.csv", index=False)
    led = ledger_and_tests(per, acc_level, acc_diff)
    led.to_csv(out / "fbqx870_v5_ledger.csv", index=False)

    lift = {}
    for sp, a in lift_acc.items():
        n_s, a_s, b_s, n_d, a_d, b_d = [float(v) for v in a]
        lift[sp] = {
            "same_game_pairs": int(n_s), "diff_game_pairs": int(n_d),
            "same_game_cohit_lift": (b_s * n_s / a_s ** 2) if a_s > 0 else None,
            "diff_game_cohit_lift": (b_d * n_d / a_d ** 2) if a_d > 0 else None,
        }
    v, checks = verdict(led)
    valid = led[np.isfinite(led["se_larger"])]
    game_gt_date = int((valid["se_game_clustered"] > valid["se_date_clustered"]).sum())
    summary = {"meta": meta, "cohit_lift_descriptive": lift, "variants": int(len(led)),
               "verdict": v, "verdict_checks": checks,
               "se_comparison": {"rows_finite": int(len(valid)),
                                 "rows_game_se_gt_date_se": game_gt_date,
                                 "max_game_over_date_ratio": float((valid["se_game_clustered"] / valid["se_date_clustered"]).max()) if len(valid) else None},
               "eligible_date_counts": per[per.n_draws > 0].groupby(["pool", "cons", "k", "split"]).size().reset_index(name="n").to_dict(orient="records")}
    (out / "fbqx870_v5_results.json").write_text(json.dumps(summary, indent=2, default=str))
    print(json.dumps({"verdict": v, "variants": int(len(led)), "legs_final": meta["legs_final"],
                      "dates_final": meta["dates_final"], "split_dates": meta["split_dates"],
                      "game_gt_date": game_gt_date}, sort_keys=True))


if __name__ == "__main__":
    main()
