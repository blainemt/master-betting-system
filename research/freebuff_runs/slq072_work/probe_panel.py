#!/usr/bin/env python3
"""SLQ-072 probe: F3 panel coverage + per-slate instrument feasibility (read-only)."""
import json, math, collections
from pathlib import Path
import numpy as np
import pandas as pd
import duckdb

ROOT = Path("/workspace/master-betting")
ET_TZ = "America/New_York"
BAD = {"11-28", "11-29"}
SPORTS = ("NBA", "NHL", "NCAAB")
FEE = 0.07


def fee(p):
    p = float(np.clip(p, 1e-6, 1 - 1e-6))
    return math.ceil(FEE * p * (1 - p) * 100) / 100


def f3_pool():
    con = duckdb.connect()
    d = con.sql("""
    with d as (
      select ticker, game_key, game_start_utc,
             arg_max(ask, snapshot_ts_utc) ask,
             arg_max(bid, snapshot_ts_utc) bid,
             arg_max(model_p, snapshot_ts_utc) model_p,
             arg_max(sport, snapshot_ts_utc) sport,
             arg_max(side, snapshot_ts_utc) side,
             arg_max(injury_status, snapshot_ts_utc) injury_status,
             arg_max(minutes_to_tip, snapshot_ts_utc) minutes_to_tip
      from read_parquet('research/model_continuous/quote_time_log/log/*.parquet', union_by_name=true)
      where pregame and ask between 0.01 and 0.99 and model_p is not null
      group by ticker, game_key, game_start_utc
    )
    select ticker, game_key, game_start_utc, ask, bid, model_p, sport, side, injury_status, minutes_to_tip
    from d
    """).df()
    con.close()
    res = {}
    with open(ROOT / "research/forward_tracker/results.jsonl") as f:
        for line in f:
            try:
                x = json.loads(line)
            except json.JSONDecodeError:
                continue
            t, r = x.get("ticker"), x.get("result")
            if t and r in ("yes", "no"):
                res[t] = int(r == "yes")
    d["hit"] = d["ticker"].map(res)
    n_settled_all = int(d.hit.notna().sum())
    et = pd.to_datetime(d["game_start_utc"], utc=True).dt.tz_convert(ET_TZ)
    d["slate_date"] = et.dt.strftime("%Y-%m-%d")
    d["tip_hour_et"] = et.dt.hour.astype(float)
    d = d[d.hit.notna() & ((d.ask - d.bid).abs() <= 0.05) & (~d.slate_date.str[5:10].isin(BAD)) &
          (d.injury_status != "Out")].copy()
    n_after_quality = len(d)
    n_dates_all = int(d.slate_date.nunique())
    d = d[d.sport.isin(SPORTS)].copy()
    d["p_model"] = d["model_p"].astype(float)
    d["ask"] = d["ask"].astype(float)
    d["hit"] = d["hit"].astype(int)
    d["gid"] = d["game_key"].astype(str)
    d["entity"] = d["ticker"].astype(str)
    meta = dict(n_settled_joined_all_sports=n_settled_all, n_after_quality_all_sports=n_after_quality,
                n_dates_all_sports=n_dates_all, n_legs=int(len(d)), n_dates=int(d.slate_date.nunique()),
                date_min=str(d.slate_date.min()), date_max=str(d.slate_date.max()),
                n_games=int(d.gid.nunique()), n_excl_dnp_out=int((d.injury_status == "Out").sum()))
    meta["full_f3_coverage_gate"] = bool(meta["n_dates"] >= 15 and n_after_quality >= 23000)
    return d, meta


def main():
    d, meta = f3_pool()
    print("META", json.dumps(meta, indent=1))
    d["cost"] = d["ask"].apply(fee) + d["ask"]
    d["edge"] = d["p_model"] - d["cost"]
    print("edge over cost: mean=%.5f med=%.5f frac_pos=%.3f" % (d.edge.mean(), d.edge.median(), (d.edge > 0).mean()))
    core = d[(d.ask >= 0.83) & (d.ask <= 0.92)]
    print("core band legs=%d dates=%d mean_edge=%.5f frac_pos=%.3f" % (
        len(core), core.slate_date.nunique(), core.edge.mean(), (core.edge > 0).mean()))
    # per-date feasibility
    rows = []
    for date, g in d.groupby("slate_date"):
        gc = g[(g.ask >= 0.83) & (g.ask <= 0.92)]
        # distinct games among core, top5 by edge
        core_top = gc.sort_values("edge", ascending=False).drop_duplicates("gid").head(5)
        dab = g[(g.p_model >= 0.25) & (g.p_model <= 0.75)].sort_values("edge", ascending=False)
        dab = dab.drop_duplicates("gid").head(6)
        # combo feasibility: distinct-game legs, prod(asks) in (0.04, 0.5]
        cand = g.drop_duplicates("gid")
        asks = cand.ask.to_numpy(float)
        n = len(asks)
        best = None
        import itertools
        for k in (2, 3, 4):
            if n < k:
                continue
            for ix in itertools.combinations(range(n), k):
                pr = float(np.prod(asks[list(ix)]))
                if 0.04 < pr < 0.5:
                    m = 1.0 / pr
                    sc = abs(math.log(m / 3.0))
                    if best is None or sc < best[0]:
                        best = (sc, k, m)
        rows.append(dict(date=date, legs=len(g), games=g.gid.nunique(), core=len(gc),
                         core_top5=len(core_top), dab=len(dab),
                         combo=None if best is None else round(best[2], 3),
                         edge_mean=float(g.edge.mean()), edge_pos=float((g.edge > 0).mean())))
    df = pd.DataFrame(rows)
    print(df.to_string(index=False))
    print("dates with core_top5<5:", int((df.core_top5 < 5).sum()), " dab<6:", int((df.dab < 6).sum()),
          " combo None:", int(df.combo.isna().sum()))
    print("core_top5 dist:", df.core_top5.describe().to_dict())
    # distribution of model_p for top-edge legs
    print("top5 edge per date (all-universe) describe:",
          d.sort_values("edge", ascending=False).groupby("slate_date").head(5).edge.describe().to_dict())


if __name__ == "__main__":
    main()
