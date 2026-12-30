#!/usr/bin/env python3
"""FBQ-FS-20261228-1733-0019 v7 refill - game_lines_spread_total (sport ALL).

Research only. Reads the existing read-only entry panel (31,015 rows, ET slate
dates <= 2026-12-26, real Kalshi yes/no bid/ask only; no synthetic ask column).
Adds 38 NEW variants V148-V185 continuing V01-V147 (v1-v6, all NO EDGE).

Pre-declared new angles (thresholds fixed before any ROI in this battery was
computed; only row counts and conditioning distributions were inspected first --
fbq_fs_20261228_1733_0019_work/v7/mask_counts_v7.json):
  1. Own-anchor near rungs: near & depth==0 (a team's own reference rung that
     sits off the game's main line) -- new; v3 tested depth==1 and depth 2..5.
  2. Home vs away near spread rungs (pro sports only; panel_games.home_team).
     Home mask, away is the inverse side.
  3. Ladder distance split by main_line_rank: ==2 (adjacent) vs >=3 (deeper),
     separately for spread and total, both sides (v4 pooled both markets).
  4. YES-price ask bands on near rungs: yes_ask<=0.40 and yes_ask>=0.60,
     spread and total, YES + inverse NO (v4 tested NO side on no_ask bands).
  5. Audit row 01-NFL-04: NFL near spread ML-favorite NO cushion + inverse,
     and NFL near total NO + inverse.
  6. Audit row ROUND-439: NBA near total YES/NO and NBA main total YES/NO.
  7. Near-only ladder shape: near & sigma_ratio>=1.25 -> NO; <=0.75 -> YES
     (V112/V93/V94 used depth>=1 pooled, not the near bucket).
  8. Walk-forward (expanding window, prior-ROI gate) versions of 8 masks.

Dropped after count-only inspection (before any ROI):
  - intra-snapshot ladder monotonicity violation mask: only 1 qualifying row.
  - near & total & depth==0: only 3 qualifying rows.

Reuses run_variants.py conventions verbatim:
  fee(p) = ceil(0.07*p*(1-p)*100 - 1e-12)/100 ; leg roi = (hit-ask-fee)/ask
  t clustered by ET slate date; 1500x date-cluster bootstrap
  Promotion bar: roi>0 AND cluster_t_date>=3.0 AND global BH q<0.05
  (V01-V185; prior p-values recombined from v1-v6 ledgers).

Outputs (new files only; refuses to overwrite):
  - research/freebuff_runs/FBQ-FS-20261228-1733-0019_refill_v7_ladder_structure.csv
  - .../fbq_fs_20261228_1733_0019_work/v7/variant_results_v7.json
  - .../fbq_fs_20261228_1733_0019_work/v7/diag_v7.json
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np
import pandas as pd

WORK = os.path.dirname(os.path.abspath(__file__))
if WORK not in sys.path:
    sys.path.insert(0, WORK)
import run_variants as R  # noqa: E402
import run_v6_variants as V6  # noqa: E402

FR = R.FR
PANEL = os.path.join(WORK, "entry_panel.parquet")
STUDY = "FBQ-FS-20261228-1733-0019"
FAMILY = "game_lines_spread_total"
LATE_CUT = "2026-12-13"
LEDGER = FR / "FBQ-FS-20261228-1733-0019_refill_v7_ladder_structure.csv"
V7DIR = os.path.join(WORK, "v7")

GLOBAL_LEDGERS = [
    FR / "FBQ-FS-20261228-1733-0019_variant_ledger.csv",          # V01-V53
    FR / "FBQ-FS-20261228-1733-0019_variant_ledger_v2.csv",       # V54-V59
    FR / "fbq_fs_20261228_1733_0019_work/refill/variant_ledger_v3.csv",  # V60-V80
    FR / "FBQ-FS-20261228-1733-0019_variant_ledger_v4.csv",       # V81-V101
    FR / "FBQ-FS-20261228-1733-0019_refill_v5_tightwidth_entrytime_midedge.csv",  # V102-V119
    FR / "FBQ-FS-20261228-1733-0019_refill_v6_direction_fav_magnitude.csv",  # V120-V147
]


# ------------------------------------------------------------------ masks
def near(d):
    return d["bucket"] == "near"


def near_spread(d):
    return near(d) & (d["market_type"] == "spread")


def near_total(d):
    return near(d) & (d["market_type"] == "total")


def near_spread_depth0(d):
    return near_spread(d) & (d["depth"] == 0)


def pro(d):
    return d["sport"].isin(["NBA", "NFL", "NHL"])


def near_spread_home(d):
    return near_spread(d) & pro(d) & d["team"].eq(d["home_team"])


def rank2_spread(d):
    return near_spread(d) & (d["main_line_rank"] == 2)


def rank3p_spread(d):
    return near_spread(d) & (d["main_line_rank"] >= 3)


def rank2_total(d):
    return near_total(d) & (d["main_line_rank"] == 2)


def rank3p_total(d):
    return near_total(d) & (d["main_line_rank"] >= 3)


def ya_le(d, mt, tau):
    return near(d) & (d["market_type"] == mt) & (
        pd.to_numeric(d["yes_ask"], errors="coerce") <= tau)


def ya_ge(d, mt, tau):
    return near(d) & (d["market_type"] == mt) & (
        pd.to_numeric(d["yes_ask"], errors="coerce") >= tau)


def nfl_near_spread_fav(d):
    return (d["sport"] == "NFL") & near_spread(d) & d["is_fav"].eq(True)  # noqa: E712


def nfl_near_total(d):
    return (d["sport"] == "NFL") & near_total(d)


def nba_near_total(d):
    return (d["sport"] == "NBA") & near_total(d)


def nba_main_total(d):
    return ((d["sport"] == "NBA") & (d["market_type"] == "total") &
            (d["bucket"] == "main"))


def near_sigma_hi(d):
    sr = pd.to_numeric(d["sigma_ratio"], errors="coerce")
    return near(d) & sr.notna() & (sr >= 1.25)


def near_sigma_lo(d):
    sr = pd.to_numeric(d["sigma_ratio"], errors="coerce")
    return near(d) & sr.notna() & (sr <= 0.75)


SPECS = [
    ("V148", "static", "yes", "near & spread & depth==0 (team's own anchor rung, off game main line)", near_spread_depth0),
    ("V149", "static", "no", "near & spread & depth==0 (inverse)", near_spread_depth0),
    ("V150", "static", "yes", "pro-sports near & spread & team==home", near_spread_home),
    ("V151", "static", "no", "pro-sports near & spread & team==home (inverse = away)", near_spread_home),
    ("V152", "static", "yes", "near & spread & main_line_rank==2 (adjacent rung)", rank2_spread),
    ("V153", "static", "no", "near & spread & main_line_rank==2 (inverse)", rank2_spread),
    ("V154", "static", "yes", "near & spread & main_line_rank>=3 (deeper rung)", rank3p_spread),
    ("V155", "static", "no", "near & spread & main_line_rank>=3 (inverse)", rank3p_spread),
    ("V156", "static", "yes", "near & total & main_line_rank==2 (adjacent rung)", rank2_total),
    ("V157", "static", "no", "near & total & main_line_rank==2 (inverse)", rank2_total),
    ("V158", "static", "yes", "near & total & main_line_rank>=3 (deeper rung)", rank3p_total),
    ("V159", "static", "no", "near & total & main_line_rank>=3 (inverse)", rank3p_total),
    ("V160", "static", "yes", "near & spread & yes_ask<=0.40 (cheap YES)", lambda d: ya_le(d, "spread", 0.40)),
    ("V161", "static", "no", "near & spread & yes_ask<=0.40 (inverse)", lambda d: ya_le(d, "spread", 0.40)),
    ("V162", "static", "yes", "near & spread & yes_ask>=0.60 (expensive YES)", lambda d: ya_ge(d, "spread", 0.60)),
    ("V163", "static", "no", "near & spread & yes_ask>=0.60 (inverse)", lambda d: ya_ge(d, "spread", 0.60)),
    ("V164", "static", "yes", "near & total & yes_ask<=0.40 (cheap YES)", lambda d: ya_le(d, "total", 0.40)),
    ("V165", "static", "no", "near & total & yes_ask<=0.40 (inverse)", lambda d: ya_le(d, "total", 0.40)),
    ("V166", "static", "yes", "near & total & yes_ask>=0.60 (expensive YES)", lambda d: ya_ge(d, "total", 0.60)),
    ("V167", "static", "no", "near & total & yes_ask>=0.60 (inverse)", lambda d: ya_ge(d, "total", 0.60)),
    ("V168", "static", "no", "NFL & near & spread & ML favorite (audit 01-NFL-04 NO cushion)", nfl_near_spread_fav),
    ("V169", "static", "yes", "NFL & near & spread & ML favorite (inverse)", nfl_near_spread_fav),
    ("V170", "static", "no", "NFL & near & total (audit 01-NFL-04)", nfl_near_total),
    ("V171", "static", "yes", "NFL & near & total (inverse)", nfl_near_total),
    ("V172", "static", "yes", "NBA & near & total (audit ROUND-439)", nba_near_total),
    ("V173", "static", "no", "NBA & near & total (inverse)", nba_near_total),
    ("V174", "static", "yes", "NBA & main & total (audit ROUND-439)", nba_main_total),
    ("V175", "static", "no", "NBA & main & total (inverse)", nba_main_total),
    ("V176", "static", "no", "near & sigma_ratio>=1.25 (near-only ladder shape)", near_sigma_hi),
    ("V177", "static", "yes", "near & sigma_ratio<=0.75 (near-only ladder shape)", near_sigma_lo),
    ("V178", "walk_forward", "no", "WF: near & spread & depth==0", near_spread_depth0),
    ("V179", "walk_forward", "no", "WF: near & spread & main_line_rank>=3", rank3p_spread),
    ("V180", "walk_forward", "no", "WF: NFL & near & spread & ML favorite", nfl_near_spread_fav),
    ("V181", "walk_forward", "no", "WF: NFL & near & total", nfl_near_total),
    ("V182", "walk_forward", "no", "WF: near & spread & yes_ask<=0.40", lambda d: ya_le(d, "spread", 0.40)),
    ("V183", "walk_forward", "yes", "WF: pro-sports near & spread & team==home", near_spread_home),
    ("V184", "walk_forward", "no", "WF: near & sigma_ratio>=1.25", near_sigma_hi),
    ("V185", "walk_forward", "yes", "WF: NBA & near & total", nba_near_total),
]


def load_panel():
    n0 = None
    df, wmax, med = V6.load_panel()
    n0 = len(df)
    pg = pd.read_parquet(os.path.join(WORK, "..", "matchup_rating_work",
                                      "panel_games.parquet"),
                         columns=["game_key", "home_team", "away_team"])
    df = df.merge(pg, on="game_key", how="left")
    assert len(df) == n0, f"row duplication in home merge: {len(df)} != {n0}"
    assert "translated_main_fair" not in df.columns, "synthetic ask column present"
    assert str(df["sd"].max()) <= "2026-12-26", "holdout breach by ET slate date"
    return df, wmax, med


def make_row(vid, kind, side, rule, trades, note="", fit_params=None):
    mres, mlate = V6.eval_trades(trades)
    return dict(
        variant_id=vid, family=FAMILY, study=STUDY, kind=kind, side=side,
        rule=rule, fit_params=fit_params or {}, sample="entry_panel.parquet",
        note=note or rule, n=mres["n"], games=mres["games"], dates=mres["dates"],
        ask=mres["ask"], hit=mres["hit"], overpricing=mres["overpricing"],
        fee=mres["fee"], roi=mres["roi"],
        cluster_t_date=mres["cluster_t_date"], cluster_t_game=mres["cluster_t_game"],
        roi_boot95_date=mres["roi_boot95_date"], p_value=mres["p_value"],
        n_late=mlate["n"], dates_late=mlate["dates"], roi_late=mlate["roi"],
        cluster_t_date_late=mlate["cluster_t_date"])


def load_prior_pvals():
    seen, ps, ids = set(), [], []
    for path in GLOBAL_LEDGERS:
        t = pd.read_csv(path)
        for vid, p in zip(t["variant_id"], t["p_value"]):
            if vid in seen:
                continue
            seen.add(vid)
            ids.append(vid)
            ps.append(None if pd.isna(p) else float(p))
    return ids, ps


def diag_v7(df):
    group_masks = {
        "near_spread|depth0": near_spread_depth0,
        "pro_near_spread|home": near_spread_home,
        "near_spread|rank2": rank2_spread,
        "near_spread|rank3+": rank3p_spread,
        "near_total|rank2": rank2_total,
        "near_total|rank3+": rank3p_total,
        "near_spread|yesask<=0.40": lambda d: ya_le(d, "spread", 0.40),
        "near_spread|yesask>=0.60": lambda d: ya_ge(d, "spread", 0.60),
        "near_total|yesask<=0.40": lambda d: ya_le(d, "total", 0.40),
        "near_total|yesask>=0.60": lambda d: ya_ge(d, "total", 0.60),
        "nfl_near_spread|fav": nfl_near_spread_fav,
        "nfl_near_total": nfl_near_total,
        "nba_near_total": nba_near_total,
        "nba_main_total": nba_main_total,
        "near|sigma>=1.25": near_sigma_hi,
        "near|sigma<=0.75": near_sigma_lo,
    }
    rows = []
    base = df[df["y"].notna()]
    for label, fn in group_masks.items():
        sub = base[fn(base)]
        for side in ("yes", "no"):
            if not len(sub):
                rows.append(dict(cell=label, side=side, n=0, dates=0))
                continue
            mm = R.leg_metrics(R.apply_side(sub, side))
            rows.append(dict(cell=label, side=side, n=mm["n"], dates=mm["dates"],
                             games=mm["games"], ask=mm["ask"], hit=mm["hit"],
                             overpricing=mm["overpricing"], fee=mm["fee"],
                             roi=mm["roi"], t=mm["cluster_t_date"]))
    return dict(cells=rows)


def main():
    for target in [LEDGER, os.path.join(V7DIR, "variant_results_v7.json"),
                   os.path.join(V7DIR, "diag_v7.json")]:
        if os.path.exists(target):
            raise SystemExit(f"NO-OVERWRITE guard: refusing existing target {target}")
    df, wmax, med = load_panel()
    fit_meta = dict(
        anchor="depth==0 line per (game_key,market_type,team) (from v6)",
        home="panel_games.home_team code join on game_key (pro sports only)",
        favorite="higher pre-tip ML yes_ask per game (from v6)",
        ask_bands="yes_ask <=0.40 / >=0.60 (fixed before ROI)",
        rank_split="main_line_rank ==2 vs >=3 (fixed before ROI)",
        shape="sigma_ratio >=1.25 / <=0.75 (fixed before ROI)",
        counts_source="v7/mask_counts_v7.json")
    results = []
    for vid, kind, side, rule, mask in SPECS:
        sl = side.lower()
        if kind == "static":
            sub = df[mask(df) & df["y"].notna()]
            trades = R.apply_side(sub, sl) if len(sub) else sub
        else:
            trades = R.wf_mask_rule(df, mask, sl)
            trades = R.apply_side(trades, sl) if len(trades) else trades
        results.append(make_row(vid, kind, side, rule, trades, fit_params=fit_meta))
    results.sort(key=lambda r: int(r["variant_id"][1:]))

    prior_ids, prior_ps = load_prior_pvals()
    all_ps = prior_ps + [r["p_value"] for r in results]
    V6.add_verdicts(results, all_ps)

    os.makedirs(V7DIR, exist_ok=True)
    cols = ["variant_id", "family", "study", "kind", "side", "rule", "fit_params",
            "sample", "note", "n", "games", "dates", "ask", "hit", "overpricing",
            "fee", "roi", "cluster_t_date", "cluster_t_game", "roi_boot95_date",
            "p_value", "q_value_bh", "p_value_holm", "n_late", "dates_late",
            "roi_late", "cluster_t_date_late", "verdict", "q_global_bh"]
    out = pd.DataFrame([{c: r.get(c) for c in cols} for r in results])
    out.to_csv(LEDGER, index=False)
    with open(os.path.join(V7DIR, "variant_results_v7.json"), "w") as f:
        json.dump(results, f, indent=1, default=str)
    diag = diag_v7(df)
    diag["width_identity_max_abs_diff"] = wmax
    with open(os.path.join(V7DIR, "diag_v7.json"), "w") as f:
        json.dump(diag, f, indent=1, default=str)

    summary = dict(
        study=STUDY, family=FAMILY, variants=len(results),
        prior_variants=len(prior_ids), prior_ids_range=[prior_ids[0], prior_ids[-1]],
        by_verdict={v: sum(1 for r in results if r["verdict"] == v)
                    for v in sorted({r["verdict"] for r in results})},
        n_positive=sum(1 for r in results
                       if r["roi"] is not None and np.isfinite(r["roi"]) and r["roi"] > 0),
        n_bh_sig_global=sum(1 for r in results
                            if r["q_global_bh"] is not None and r["q_global_bh"] < 0.05),
        n_candidates=sum(1 for r in results
                         if r["verdict"] == "CANDIDATE (promotion bar met)"),
        panel_rows=int(len(df)), panel_dates=int(df["sd"].nunique()),
        max_sd=str(df["sd"].max()), graded=int(df["y"].notna().sum()),
        width_identity_max_abs_diff=wmax, synthetic_ask_used=False,
        outputs=[str(LEDGER), os.path.join(V7DIR, "variant_results_v7.json"),
                 os.path.join(V7DIR, "diag_v7.json")])
    print(json.dumps(summary, indent=1))
    for r in results:
        print(r["variant_id"], r["kind"], r["side"], "n=", r["n"],
              "dates=", r["dates"],
              "roi=", None if r["roi"] is None else round(r["roi"], 4),
              "t=", None if r["cluster_t_date"] is None else round(r["cluster_t_date"], 2),
              "q_batt=", None if r["q_value_bh"] is None else round(r["q_value_bh"], 4),
              "q_glob=", None if r["q_global_bh"] is None else round(r["q_global_bh"], 4),
              r["verdict"])


if __name__ == "__main__":
    main()
