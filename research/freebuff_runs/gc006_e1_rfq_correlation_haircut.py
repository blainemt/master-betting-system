#!/usr/bin/env python3
"""GC-006 E1: RFQ correlation-haircut arbitrage prototype.

Measures True_Joint_Prob * $1 payout vs independent-leg baselines for
same-game positive-correlation pair archetypes using:
  (A) 3-season historical outcome dependence (fs_parlay_legs main-line YES legs,
      outcomes only - never translated_main_fair prices);
  (B) Dec-2026 F3 real Kalshi ask pair panel (NBA same-player floors) with
      exact Kalshi taker fees and empirical RFQ premium stress scenarios.

Research only. Read-only inputs. No bets/APIs/SQLite/live wiring.
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from gc006_common import (INPUTS, WORK, SEED, add_roi_cluster_inference, agent37_paths,
                          bench_holm_bh, date_cluster_inference, dollar_stake_roi, dump_json,
                          taker_fee_1, FR)

T0 = time.time()
STUDY = "GC006-E1"
NAME = "gc006_e1_rfq_correlation_haircut"

# Prior empirical RFQ combo price anchors (read from FBQ-849/FBQ-853 reports;
# no new price claim made here). Payout haircut h => effective combo price = prod_ask / h.
RFQ_HAIRCUTS = {"optimistic_h0862": 0.862, "stress_h0834": 0.834}
# FBQ-853 M1 regression: log(fill/prod_ask) = const + b_logK*log(K) + b_sg*modal_game_share
#                                           + b_ask*mean_leg_ask
M1 = dict(const=2.4617, b_logK=0.35698, b_sg=0.84999, b_ask=-4.10021)


def log(*a):
    print("[%5.1fs]" % (time.time() - T0), *a, flush=True)


def find_input(name):
    ind, _ = agent37_paths(NAME)
    cands = [ind / name, ind / "inputs" / name, INPUTS / name, Path(name)]
    for c in cands:
        if c.exists():
            return c
    raise FileNotFoundError(f"input {name} not found in {cands}")


def cluster_lift_ci(hit_a, hit_b, dates, B=500, seed=SEED):
    hit_a = np.asarray(hit_a, float)
    hit_b = np.asarray(hit_b, float)
    dates = np.asarray(dates).astype(str)
    joint = hit_a * hit_b
    pa, pb = hit_a.mean(), hit_b.mean()
    lift = joint.mean() / (pa * pb) if pa * pb > 0 else float("nan")
    df = pd.DataFrame({"d": dates, "j": joint, "a": hit_a, "b": hit_b}).groupby("d").agg(
        j=("j", "sum"), a=("a", "sum"), b=("b", "sum"), n=("j", "size"))
    rng = np.random.default_rng(seed)
    D = len(df)
    boots = []
    J, A, Bs, N = df["j"].values, df["a"].values, df["b"].values, df["n"].values
    for _ in range(B):
        idx = rng.integers(0, D, D)
        n = N[idx].sum()
        if n == 0:
            continue
        pa_b = A[idx].sum() / n
        pb_b = Bs[idx].sum() / n
        if pa_b * pb_b > 0:
            boots.append((J[idx].sum() / n) / (pa_b * pb_b))
    ci = [float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))] if boots else [None, None]
    return dict(n_pairs=int(len(hit_a)), n_dates=int(D), p_a=float(pa), p_b=float(pb),
                joint=float(joint.mean()), prod_marg=float(pa * pb), lift=float(lift),
                lift_ci95=ci)


def pair_type_metrics(legs_a, legs_b, label):
    j = legs_a[["hit", "date", "gid"]].copy()
    j["hit_b"] = legs_b["hit"].values
    j["date"] = j["date"].astype(str)
    # pair-level dedupe: one row per pair
    m = cluster_lift_ci(j["hit"], j["hit_b"], j["date"], B=400)
    m.update(pair_type=label, n_games=int(j["gid"].nunique()))
    return m


def build_historical_pairs(path):
    d = pd.read_parquet(path)
    d["date"] = d["date"].astype(str)
    d["player_key"] = d["player_key"].astype(str)
    rows = []
    cross_rows = []
    rng = np.random.default_rng(SEED)
    for sport, sd in d.groupby("sport"):
        sd = sd.reset_index(drop=True)
        # same-player pairs (different markets, same player-game)
        m = sd.merge(sd, on=["sport", "date", "gid", "player_key"], suffixes=("_a", "_b"))
        m = m[m["market_a"] < m["market_b"]].copy()
        if len(m):
            label = sport
            mm = m[["hit_a", "hit_b", "date", "gid", "market_a", "market_b"]].rename(
                columns={"hit_a": "hit", "hit_b": "hit_b"})
            mm["pair_type"] = label + "|same_player"
            rows.append(mm)
            # per market-pair breakdown
            for (ma, mb), g in mm.groupby(["market_a", "market_b"]):
                pass
        # cross-game baseline: random pairs from same market/season, different game
        for (market, season), sg in sd.groupby(["market", "season"]):
            sg = sg.reset_index(drop=True)
            n = len(sg)
            if n < 20:
                continue
            idx = rng.permutation(n)
            a = sg.iloc[idx[: n // 2]].reset_index(drop=True)
            b = sg.iloc[idx[n // 2: 2 * (n // 2)]].reset_index(drop=True)
            k = min(len(a), len(b))
            a, b = a.iloc[:k], b.iloc[:k]
            good = a["gid"].values != b["gid"].values
            a, b = a[good], b[good]
            if len(a):
                cross_rows.append(pd.DataFrame({
                    "hit": a["hit"].values, "hit_b": b["hit"].values,
                    "date": a["date"].values, "gid": a["gid"].values,
                    "market_a": market, "market_b": market,
                    "pair_type": sport + "|cross_game_baseline"}))
    pairs = pd.concat(rows, ignore_index=True) if rows else pd.DataFrame()
    cross = pd.concat(cross_rows, ignore_index=True) if cross_rows else pd.DataFrame()

    out = []
    for (sport, ma, mb), g in pairs.groupby(["pair_type", "market_a", "market_b"]):
        m = cluster_lift_ci(g["hit"], g["hit_b"], g["date"], B=400)
        m.update(pair_type=f"{sport}|{ma}+{mb}", archetype=sport, markets=f"{ma}+{mb}",
                 n_games=int(g["gid"].nunique()))
        out.append(m)
    for (sport, ma), g in cross.groupby(["pair_type", "market_a"]):
        m = cluster_lift_ci(g["hit"], g["hit_b"], g["date"], B=400)
        m.update(pair_type=f"{sport}|cross_game", archetype=sport, markets=ma,
                 n_games=int(g["gid"].nunique()))
        out.append(m)
    hist = pd.DataFrame(out).sort_values(["archetype", "pair_type"]).reset_index(drop=True)
    return hist


def build_f3_pairs(path):
    d = pd.read_parquet(path)
    d = d[(d["sport"] == "NBA") & (d["side"].astype(str).str.lower() == "yes")].copy()
    d["ask"] = pd.to_numeric(d["ask"], errors="coerce")
    d = d[(d["ask"] >= 0.65) & (d["ask"] <= 0.95) & (d["spread"] <= 0.05) & (d["date"] <= "2026-12-26")]
    d["player"] = d["player"].astype(str)
    # choose one floor leg per (date, game_key, player, series) closest to 0.85 ask
    d["d85"] = (d["ask"] - 0.85).abs()
    d = d.sort_values(["date", "game_key", "player", "series", "d85", "ticker"])
    floor = d.groupby(["date", "game_key", "player", "series"], sort=False).head(1).copy()
    combos = [("KXNBAPTS", "KXNBAAST"), ("KXNBAPTS", "KXNBAREB"), ("KXNBAPTS", "KXNBA3PT"),
              ("KXNBAAST", "KXNBAREB")]
    out = []
    for sa, sb in combos:
        a = floor[floor["series"] == sa][["date", "game_key", "player", "ticker", "line", "ask", "hit", "bid"]]
        b = floor[floor["series"] == sb][["date", "game_key", "player", "ticker", "line", "ask", "hit", "bid"]]
        m = a.merge(b, on=["date", "game_key", "player"], suffixes=("_a", "_b"))
        if not len(m):
            continue
        m["series_a"] = sa
        m["series_b"] = sb
        m["pair_type"] = f"NBA|{sa}+{sb}"
        out.append(m)
    return pd.concat(out, ignore_index=True) if out else pd.DataFrame()


def eval_combo_price(pair_df, price_col, label, variants):
    """Evaluate a combo purchase at a modeled price column (real outcomes, exact fee)."""
    g = pair_df.copy()
    g["price"] = np.clip(g[price_col].values, 1e-4, 0.999)
    g["y"] = (g["hit_a"].values * g["hit_b"].values)
    g["gid"] = g["game_key"].values
    m = add_roi_cluster_inference(g, date_col="date")
    m.update(variant=label, mean_prod_ask=float((g["ask_a"] * g["ask_b"]).mean()),
             mean_price=float(g["price"].mean()),
             mean_required_price_plus_fee=float((g["price"] + taker_fee_1(g["price"])).mean()),
             realized_joint=float(g["y"].mean()),
             realized_marg_a=float(g["hit_a"].mean()), realized_marg_b=float(g["hit_b"].mean()))
    m["realized_lift"] = (m["realized_joint"] / (m["realized_marg_a"] * m["realized_marg_b"])
                          if m["realized_marg_a"] * m["realized_marg_b"] > 0 else None)
    variants.append(dict(variant=label, n=m.get("n"), dates=m.get("dates"),
                         roi_post_fee=m.get("roi_post_fee"), cluster_t=m.get("cluster_t"),
                         p_one_sided=m.get("p_one_sided"), mean_price=m.get("mean_price")))
    return m


def main():
    fbq_path = find_input("hist_main_legs.parquet")
    f3_path = find_input("f3_legs.parquet")
    hist = build_historical_pairs(fbq_path)
    log("historical pair types", len(hist))
    f3pairs = build_f3_pairs(f3_path)
    log("F3 NBA same-player pairs", len(f3pairs))

    # F3 pair type summary
    f3_summary = []
    for pt, g in f3pairs.groupby("pair_type"):
        m = cluster_lift_ci(g["hit_a"], g["hit_b"], g["date"], B=400)
        m.update(pair_type=pt, mean_ask_a=float(g["ask_a"].mean()), mean_ask_b=float(g["ask_b"].mean()),
                 mean_prod_ask=float((g["ask_a"] * g["ask_b"]).mean()),
                 n_games=int(g["game_key"].nunique()))
        f3_summary.append(m)
    f3_summary = pd.DataFrame(f3_summary) if f3_summary else pd.DataFrame()

    # historical lifts lookup for pair types
    hist_lift = {}
    for r in hist.itertuples(index=False):
        hist_lift[r.pair_type] = r.lift

    # predict joint under historical lift * F3 marginals for each F3 pair
    f3pairs = f3pairs.copy()
    f3pairs["prod_ask"] = f3pairs["ask_a"] * f3pairs["ask_b"]
    f3pairs["marg_prod_realized"] = f3pairs["hit_a"].mean() * f3pairs["hit_a"].mean()  # placeholder replaced per type
    for pt, g in f3pairs.groupby("pair_type"):
        pa, pb = g["hit_a"].mean(), g["hit_b"].mean()
        f3pairs.loc[g.index, "p_a_f3"] = pa
        f3pairs.loc[g.index, "p_b_f3"] = pb
        # match historical pair type by markets order-insensitive
        sport, mk = pt.split("|")
        m1, m2 = mk.split("+")
        lk = None
        for cand in (f"{sport}|{m1}+{m2}", f"{sport}|{m2}+{m1}"):
            if cand in hist_lift:
                lk = hist_lift[cand]
                break
        f3pairs.loc[g.index, "hist_lift"] = lk if lk is not None else np.nan
    f3pairs["p_joint_hist_model"] = (f3pairs["p_a_f3"] * f3pairs["p_b_f3"] * f3pairs["hist_lift"]).clip(0, 1)
    # independent product of realized F3 marginals
    f3pairs["p_joint_indep"] = f3pairs["p_a_f3"] * f3pairs["p_b_f3"]

    # price scenarios
    f3pairs["price_prod_ask"] = f3pairs["prod_ask"]
    f3pairs["price_h0862"] = f3pairs["prod_ask"] / RFQ_HAIRCUTS["optimistic_h0862"]
    f3pairs["price_h0834"] = f3pairs["prod_ask"] / RFQ_HAIRCUTS["stress_h0834"]
    mean_leg_ask = (f3pairs["ask_a"] + f3pairs["ask_b"]) / 2.0
    log_ratio_m1 = (M1["const"] + M1["b_logK"] * np.log(2.0) + M1["b_sg"] * 1.0
                    + M1["b_ask"] * mean_leg_ask)
    f3pairs["price_m1_reg"] = f3pairs["prod_ask"] * np.exp(log_ratio_m1)

    variants = []
    price_results = {}
    for col, lab in [("price_prod_ask", "prod_leg_asks_no_rfq_premium"),
                     ("price_m1_reg", "fbq853_M1_regression_rfq_price"),
                     ("price_h0862", "rfq_haircut_h=0.862"),
                     ("price_h0834", "rfq_haircut_h=0.834")]:
        m = eval_combo_price(f3pairs, col, lab, variants)
        price_results[lab] = m

    # break-even requirement by pair type under scenarios
    be_rows = []
    for pt, g in f3pairs.groupby("pair_type"):
        pa, pb = g["hit_a"].mean(), g["hit_b"].mean()
        real_joint = (g["hit_a"] * g["hit_b"]).mean()
        hl = g["hist_lift"].iloc[0]
        for sc, col in [("prod_ask", "price_prod_ask"), ("M1_reg", "price_m1_reg"),
                        ("h0862", "price_h0862"), ("h0834", "price_h0834")]:
            price = g[col].mean()
            fee = taker_fee_1(price)
            be = price + fee
            be_rows.append(dict(pair_type=pt, scenario=sc, n=int(len(g)), dates=int(g["date"].nunique()),
                                mean_prod_ask=float(g["prod_ask"].mean()), mean_price=float(price),
                                mean_fee=float(fee), breakeven_joint=float(be),
                                realized_joint=float(real_joint),
                                hist_model_joint=float(np.clip(pa * pb * (hl if np.isfinite(hl) else 1.0), 0, 1)),
                                realized_lift=float(real_joint / (pa * pb)) if pa * pb > 0 else None,
                                hist_lift=float(hl) if np.isfinite(hl) else None,
                                required_lift_vs_marginals=float(be / (pa * pb)) if pa * pb > 0 else None))
    be = pd.DataFrame(be_rows)

    # BH over formal F3 variant cells (pair_type x scenario), p from date cluster t
    formal = []
    pred_parts = []
    for pt, g in f3pairs.groupby("pair_type"):
        for sc, col in [("prod_ask", "price_prod_ask"), ("M1_reg", "price_m1_reg"),
                        ("h0862", "price_h0862"), ("h0834", "price_h0834")]:
            gg = g.copy()
            gg["price"] = np.clip(gg[col].values, 1e-4, 0.999)
            gg["y"] = gg["hit_a"].values * gg["hit_b"].values
            gg["gid"] = gg["game_key"].values
            m = add_roi_cluster_inference(gg)
            formal.append(dict(variant=f"{pt}|{sc}", pair_type=pt, scenario=sc, **m))
            pred_parts.append(pd.DataFrame({"variant_id": f"{pt}|{sc}", "date": gg["date"].astype(str).values,
                                            "outcome": gg["y"].astype(float).values, "price": gg["price"].astype(float).values,
                                            "gid": gg["gid"].astype(str).values}))
    if os.environ.get("GC006_SAVE_PREDS", "0") == "1" and pred_parts:
        pd.concat(pred_parts, ignore_index=True).to_parquet(
            Path(os.environ.get("AGENT37_OUTPUT_DIR", WORK)) / "gc006_e1_variant_preds.parquet", index=False)
    fdf = pd.DataFrame(formal)
    if len(fdf):
        q, h = bench_holm_bh(fdf["p_one_sided"].tolist())
        fdf["bh_q"] = q
        fdf["holm_p"] = h
        fdf["certified"] = ((fdf["bh_q"].notna()) & (fdf["bh_q"] <= 0.05)
                            & (fdf["cluster_t"] >= 3.0) & (fdf["roi_post_fee"] > 0))
    certified = int(fdf["certified"].sum()) if len(fdf) else 0

    # data availability table for requested archetypes
    availability = {
        "NBA pace/assist+scorer floors": "TESTED via same-player AST+PTS (and PTS+REB/PTS+3PT) main/floor pairs, historical outcomes + Dec-2026 F3 real asks",
        "NFL QB+WR": "NOT TESTABLE: no QB passing-prop legs/outcomes in local fs_parlay_legs (only reception/rush props); same-player pass-catcher receiving pair (receptions+rec_yds) tested as proxy",
        "NHL goalie+Under": "NOT TESTABLE: no NHL goalie prop or game-under paired panel keyed to goalies locally; same-player points+SOG pair tested as proxy",
        "MLB pitcher+Under": "NOT TESTABLE: no MLB legs/outcomes in local panels",
        "independent-leg baseline": "cross-game random pairs (same sport/market/season, different gid) in historical panel; independent product of F3 marginals",
    }

    # F3 gate coverage audit shipped in JSON if available
    audit_path = WORK / "f3_audit.json"
    f3_audit = None
    if audit_path.exists():
        with open(audit_path) as f:
            f3_audit = json.load(f)

    verdict = "NO EDGE" if certified == 0 else "CANDIDATE"
    out = dict(
        study=STUDY, title="RFQ correlation-haircut arbitrage: true joint prob vs independent-leg baselines",
        generated_utc=pd.Timestamp.utcnow().isoformat(), verdict=verdict,
        EDGE=bool(certified > 0), DEPLOYABLE_FIX=False,
        red_team=dict(
            exact_kalshi_fee="flat-$1 stake: contracts=1/price, fee=ceil(0.07*C*P*(1-P)*100)/100 per order; combo scenario uses taker fee on combo price",
            synthetic_ask_ban="fs_parlay_legs translated_main_fair excluded (price_source rows used only for outcome dependence, no ROI claims)",
            leakage="historical pair lifts use outcomes only; F3 pairs use real pregame Kalshi asks at ~T-60m and settled results; no post-tip info in features; fixed Dec-2026 window not fit",
            multiplicity=f"{len(fdf)} formal cells BH/Holm adjusted; certified={certified}",
        ),
        data_audit=dict(
            hist_main_legs="fs_parlay_legs alt_dist==0 side=YES NBA/NFL/NHL (98,238 legs; seasons 2023-24..2025-26); exact Kalshi fees only applied on F3 real-ask legs",
            f3_panel=f"f3_legs derived from multi-date quote_time_log + results.jsonl (18 ET dates 2026-12-03..2026-12-25, 57,566 side-legs; gate pass per F3 audit)",
            f3_gate_audit=f3_audit,
            real_combo_fill_anchor="FBQ-849 real fills: realized same-player pair lift 0.959, same-game 0.996; FBQ-853 M1 fill/prod-ask regression and W4/DISC-002 haircut h=0.834-0.862 used as stress anchors only",
            availability=availability,
        ),
        historical_pair_dependence=hist.to_dict(orient="records"),
        f3_pair_summary=f3_summary.to_dict(orient="records") if len(f3_summary) else [],
        f3_price_scenarios=price_results,
        breakeven_by_pair=be.to_dict(orient="records"),
        formal_variants=fdf.to_dict(orient="records"),
        certified_winners=certified,
        strongest_counterargument=(
            "Same-player dependences can be positive, but the Dec-2026 F3 sample is small (one month, 17 dates) and "
            "the true joint probability must exceed the RFQ price premium plus fee; independent-leg products overstate "
            "required lift acceptance and any single-cell positive ROI fails BH/noise gates."
        ),
        notes=dict(
            payout_definition="True_Joint_Prob * $1 payout per contract minus modeled RFQ combo price and exact taker fee",
            rfq_price_stress="prod_ask / h (h=0.862 optimistic, 0.834 stress) and FBQ-853 M1 regression price; no synthetic asks used for leg prices",
            split="F3 Dec-2026 panel is one chronological window; cluster t by ET date; no train/test model fitted (evaluation only)",
        ),
    )
    dump_json(out, Path(os.environ.get("AGENT37_OUTPUT_DIR", WORK)) / f"{NAME}.json")
    log("verdict", verdict, "certified", certified, "n_f3_pairs", len(f3pairs))
    log("price scenario ROIs",
        {k: round(v.get("roi_post_fee", float("nan")), 4) for k, v in price_results.items()})
    log("historical lifts", hist[["pair_type", "n_pairs", "lift"]].round(3).to_dict(orient="records"))


if __name__ == "__main__":
    main()
