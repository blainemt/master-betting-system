#!/usr/bin/env python3
"""GB-210 Round 3: real-alt-line leg-type scorecard on real OddsAPI 0.87-0.92 rungs.
Side-first: the leg is the real alt rung on the side the Parliament leans (spread: home/away alt; total: over/under alt).
Props: player identity recovered from prop_dataset by verified stable-sort alignment; real prop alt rungs are Over-only
and fall in Dec 16-27 2026, after the prop OOS ends (Apr 12 2026), so prop rows are reported as book-baseline (no model lean).
Output: research/bettor_society/round3/alt_legtype_scorecard.{json,md} and research/live_snipe/alt_legtype_edge.json (proposal only).
"""
import json, math
from pathlib import Path
import numpy as np
import pandas as pd
import duckdb

BS = Path("/workspace/master-betting/research/bettor_society")
R3 = BS / "round3"
LIVE = Path("/workspace/master-betting/research/live_snipe")
HOLDOUT = pd.Timestamp("2026-12-28")
TIERS = [1.0, 0.5, 0.35, 0.2, 0.1]

def wilson(k, n, z=1.96):
    if n == 0: return (float("nan"), float("nan"))
    p = k / n
    d = 1 + z*z/n
    c = (p + z*z/(2*n)) / d
    h = z*math.sqrt(p*(1-p)/n + z*z/(4*n*n)) / d
    return (c-h, c+h)

def stats(sl):
    n = int(len(sl)); k = int(sl["actual_hit"].sum())
    hit = k / n if n else float("nan")
    ask = float(sl["implied_ask"].mean()) if n else float("nan")
    lo, hi = wilson(k, n)
    roi = float(np.mean(np.where(sl["actual_hit"] > 0.5, 1.0/sl["implied_ask"] - 1.0, -1.0))) if n else float("nan")
    # one-sided p for hit > ask via normal approx
    se = math.sqrt(max(ask*(1-ask), 1e-9) / n) if n else float("nan")
    z = (hit - ask) / se if n else float("nan")
    p_one = 0.5 * math.erfc(z / math.sqrt(2)) if n else float("nan")
    return {"n": n, "hits": k, "hit_rate": hit, "avg_ask": ask, "edge_vs_ask": hit - ask,
            "wilson_lo": lo, "wilson_hi": hi, "flat_roi": roi, "z_vs_ask": z, "p_one_sided_edge_gt0": p_one}

def main():
    alts = pd.read_parquet(BS / "data_r2/real_oddsapi_alts.parquet")
    alts["game_date"] = pd.to_datetime(alts["game_date"])
    assert alts["game_date"].max() < HOLDOUT
    rows = []
    matched = {}
    for soc in ["NBA_SPREAD_R2","NBA_TOTAL_R2","NCAAB_SPREAD_R2","NCAAB_TOTAL_R2","NFL_SPREAD_R2","NFL_TOTAL_R2"]:
        oos = pd.read_parquet(BS / f"out_r2/oos_{soc}.parquet")
        oos["game_id"] = oos["game_id"].astype(str)
        oos["side"] = np.where(oos["p_parl"] >= 0.5, "pos", "neg")
        oos["conf"] = (oos["p_parl"] - 0.5).abs()
        a = alts[alts["society"] == soc].copy(); a["game_id"] = a["game_id"].astype(str)
        sport, market = soc.split("_")[0], soc.split("_")[1]
        # book baseline: all rungs both sides
        for side in ["pos", "neg"]:
            b = a[a["side"] == side]
            rows.append({"sport": sport, "market": market, "leg_side": side, "selection": "book_all_rungs", "coverage": "100%", **stats(b)})
        j = oos.merge(a, on=["game_id", "side"], how="inner").sort_values("conf", ascending=False).reset_index(drop=True)
        matched[soc] = j
        for side in ["both", "pos", "neg"]:
            js = j if side == "both" else j[j["side"] == side]
            for cov in TIERS:
                k = min(len(js), max(15, int(round(len(js)*cov))))
                if len(js) < 15: continue
                rows.append({"sport": sport, "market": market, "leg_side": side, "selection": "parliament_side_first",
                             "coverage": f"{int(cov*100)}%", **stats(js.iloc[:k])})
    # props: book baseline only
    for soc in ["NBA_PROP_PTS","NBA_PROP_REB","NBA_PROP_AST","NBA_PROP_3PM"]:
        b = alts[alts["society"] == soc]
        rows.append({"sport": "NBA", "market": soc.replace("NBA_", ""), "leg_side": "pos(Over)", "selection": "book_all_rungs", "coverage": "100%", **stats(b)})

    sc = pd.DataFrame(rows)
    # proposal: boost/penalty in ranking score units (probability points), shrunk toward 0 by sample size
    def propose(r):
        if r["selection"] != "parliament_side_first" or r["leg_side"] != "both":
            return None
        e = r["edge_vs_ask"]; n = r["n"]
        shrink = n / (n + 200.0)
        adj = float(np.clip(e * shrink, -0.03, 0.03))
        sig_pos = r["wilson_lo"] > r["avg_ask"]
        sig_neg = r["wilson_hi"] < r["avg_ask"]
        label = "BOOST" if (e > 0 and sig_pos) else ("PENALTY" if (e < 0 and sig_neg) else ("SMALL_BOOST" if e > 0 else "SMALL_PENALTY"))
        return {"ranking_adjustment": round(adj, 4), "label": label, "significant_95": bool(sig_pos or sig_neg)}
    sc["proposal"] = [propose(r) for r in rows]

    out = {"generated_pt": pd.Timestamp.now().isoformat(), "holdout_touched": False,
           "definition": "edge_vs_ask = real-book hit rate - average implied ask of the 0.87-0.92 rung; parliament_side_first = rung on the side the Round 2 Parliament leans, ranked by lean strength |p-0.5|; coverage = top share of matched games by lean strength",
           "status": "PROPOSAL ONLY - not wired into any live placer or ladder code",
           "rows": rows}
    (R3 / "alt_legtype_scorecard.json").write_text(json.dumps(out, indent=2, default=float))

    # consumable proposal file
    prop = {"generated_pt": out["generated_pt"], "status": "PROPOSAL ONLY - awaiting decision; not consumed by live code",
            "source": "GB-210 Round 3 real OddsAPI 0.87-0.92 alt-line scorecard",
            "usage": "ranking_adjustment is added to a leg's ranking score (probability units) for alt legs priced 0.87-0.92 of that sport/market/coverage; it never overrides the 87% model floor or side-first rule",
            "shrinkage": "edge * n/(n+200), clipped to +/-0.03",
            "leg_types": []}
    for r, p in zip(rows, sc["proposal"]):
        if p is None: continue
        prop["leg_types"].append({"sport": r["sport"], "market": r["market"], "coverage": r["coverage"], "n": r["n"],
                                  "hit_rate": round(r["hit_rate"], 4), "avg_ask": round(r["avg_ask"], 4),
                                  "edge_vs_ask": round(r["edge_vs_ask"], 4), "wilson_lo": round(r["wilson_lo"], 4),
                                  "wilson_hi": round(r["wilson_hi"], 4), **p})
    prop["prop_book_baseline_unfiltered"] = [
        {"market": r["market"], "n": r["n"], "hit_rate": round(r["hit_rate"], 4), "avg_ask": round(r["avg_ask"], 4), "edge_vs_ask": round(r["edge_vs_ask"], 4)}
        for r in rows if r["market"].startswith("PROP")]
    (LIVE / "alt_legtype_edge.json").write_text(json.dumps(prop, indent=2))
    for soc, j in matched.items():
        j.to_parquet(R3 / f"matched_real_alts_{soc}.parquet", index=False)
    sc.drop(columns=["proposal"]).to_csv(R3 / "alt_legtype_scorecard.csv", index=False)
    print(sc.drop(columns=["proposal"]).to_string())

if __name__ == "__main__":
    main()
