#!/usr/bin/env python3
"""GH-022 independent blind recomputation (DuckDB SQL only, no numpy pipeline reuse).

Recomputes headline taken-leg / ungated metrics from slq037_pools.parquet and compares
them with gh022_xres_venn_abers_sequential_demotion_gate.json. Read-only; writes only
gh022_blind_recompute.json under research/freebuff_runs/.
"""
import json, os
import duckdb

ROOT = "/workspace/master-betting"
RUN = os.path.join(ROOT, "research", "freebuff_runs")
POOL = os.path.join(RUN, "slq037_pools.parquet")
MAIN = os.path.join(RUN, "gh022_xres_venn_abers_sequential_demotion_gate.json")
OUT = os.path.join(RUN, "gh022_blind_recompute.json")

con = duckdb.connect()
base = f"""
with src as (
  select case when price_source is null then 'kalshi_F3' else 'real_vig_consensus' end as src,
         ask, hit, p_cal, p_low, date,
         ceil(7.0 * ask * (1.0 - ask)) / 100.0 as fee,
         greatest(least(ask, 0.99), 0.01) as ask_c,
         greatest(least(p_cal, 0.99), 0.01) as pc,
         greatest(least(p_low, 0.99), 0.01) as pl
  from read_parquet('{POOL}') where fold_oos in ('F1','F2','F3')
)
"""
arms = {"POINT": "pc", "VA_LB": "pl"}
out = {}
for arm, pcol in arms.items():
    q = base + f"""
    , t as (select * from src where {pcol} - ask_c - fee > 0)
    select src, count(*) n,
           sum(hit - ask - fee)/sum(ask) roi_post,
           sum(hit - ask)/sum(ask) roi_pre,
           avg({pcol} - ask_c - fee) pred_edge,
           avg(hit - ask - fee) real_net,
           avg(({pcol} - hit)*({pcol} - hit)) brier_p,
           avg(ask_c - hit)*0 + avg((ask_c - hit)*(ask_c - hit)) brier_ask,
           avg(-(hit*ln({pcol}) + (1-hit)*ln(1-{pcol}))) ll_p,
           avg(-(hit*ln(ask_c) + (1-hit)*ln(1-ask_c))) ll_ask
    from t group by src order by src
    """
    rows = con.sql(q).fetchall()
    cols = ["src", "n", "roi_post", "roi_pre", "pred_edge", "real_net", "brier_p", "brier_ask", "ll_p", "ll_ask"]
    out[arm] = {r[0]: dict(zip(cols[1:], [float(x) if x is not None else None for x in r[1:]])) for r in rows}

# all-rows (un-gated universe) counts for sanity
cnt = con.sql(base + "select src, count(*), count(distinct date) from src group by src order by src").fetchall()
out["universe"] = {r[0]: dict(rows=int(r[1]), dates=int(r[2])) for r in cnt}

main = json.load(open(MAIN))
checks = []
for arm, key in [("POINT", "POINT_ROI_ungated"), ("VA_LB", "VA_LB_ROI_ungated")]:
    for src in ["real_vig_consensus", "kalshi_F3"]:
        m = main["arms"][key][src]
        b = out[arm][src]
        pairs = [("taken_legs", m["taken_legs"], b["n"]),
                 ("ungated_post_fee_roi", m["ungated_post_fee_roi"], b["roi_post"]),
                 ("ungated_pre_fee_roi", m["ungated_pre_fee_roi"], b["roi_pre"]),
                 ("predicted_edge_mean", m["predicted_edge_mean_taken_p_minus_ask_fee"], b["pred_edge"]),
                 ("realized_net_mean", m["realized_net_mean_taken"], b["real_net"]),
                 ("brier_p_taken", m["brier_p_taken"], b["brier_p"]),
                 ("logloss_p_taken", m["logloss_p_taken"], b["ll_p"])]
        for name, mv, bv in pairs:
            diff = abs(float(mv) - float(bv))
            checks.append(dict(arm=arm, src=src, metric=name, main=float(mv), blind=float(bv),
                               abs_diff=diff, match=bool(diff < 1e-9)))
n_match = sum(c["match"] for c in checks)
res = dict(study="GH-022", blind_recompute=out, checks=checks,
           n_checks=len(checks), n_match=n_match, all_match=bool(n_match == len(checks)))
with open(OUT, "w") as f:
    json.dump(res, f, indent=1)
print(json.dumps({"n_checks": len(checks), "n_match": n_match, "all_match": res["all_match"],
                  "universe": out["universe"]}))
bad = [c for c in checks if not c["match"]]
print("mismatches:", json.dumps(bad[:6]))
