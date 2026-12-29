#!/usr/bin/env python3
"""Post-hoc sensitivity (NOT preregistered): refit V-410b weights on training legs with side ask >= 0.70,
the band the selected ticket legs live in. Also report out-of-sample Brier of shrunk vs ask on Dec 3-25 ask>=0.70 legs
using weights fit on earlier dates only is not done here; this is descriptive."""
import json, math
from collections import Counter
import numpy as np, duckdb
import common as C
OUT = C.ROOT + "/research/model_researcher/mr91_idea410_411_2026-12-26"
settled, _ = C.load_settlements()
con = duckdb.connect(); con.execute("set threads=2")
Q = C.ROOT + "/research/model_continuous/quote_time_log/log/snap_*.parquet"
q = con.execute(f"""select snapshot_ts_utc, series, ticker, side, ask, model_p, minutes_to_tip, game_date_pt
  from read_parquet('{Q}', union_by_name=true)
  where model_p is not null and ask_valid and ask > 0 and ask < 1 and minutes_to_tip >= 5 and minutes_to_tip <= 240 and game_date_pt <= '2026-12-25'""").df()
q["d"] = (q.minutes_to_tip - 30).abs()
q = q.sort_values(["ticker", "side", "d", "snapshot_ts_utc"], ascending=[True, True, True, False]).drop_duplicates(["ticker", "side"])
q["mkt"] = q.ticker.map(settled)
q = q[q.mkt.isin(["yes", "no"])].copy()
q["y"] = np.where(q.side == q.mkt, 1.0, 0.0)
grid = np.round(np.arange(0, 1.0001, 0.01), 2)
def fit_w(s):
    a = s.ask.values; m = s.model_p.values; y = s.y.values
    return float(min(grid, key=lambda w: np.mean((a + w * (m - a) - y) ** 2)))
res = {}
for label, sub in (("all", q), ("ask_ge_0.70", q[q.ask >= 0.70]), ("ask_ge_0.70_model_ge_0.80", q[(q.ask >= 0.70) & (q.model_p >= 0.80)])):
    w = {}; n = {}
    for (ser, side), s in sub.groupby(["series", "side"]):
        n[f"{ser}|{side}"] = int(len(s))
        if len(s) >= 200:
            w[f"{ser}|{side}"] = fit_w(s)
    res[label] = {"weights": w, "n": n, "pooled": {sd: fit_w(s) for sd, s in sub.groupby("side")}}
# apply ask>=0.70 weights to Dec 26 recorded tickets
rows = C.load_ledger()
W = res["ask_ge_0.70"]["weights"]; P = res["ask_ge_0.70"]["pooled"]
def wfor(series, side):
    for s in (series, series.replace("PROT", "")):
        if f"{s}|{side}" in W: return W[f"{s}|{side}"]
    return P.get(side, 0.0)
app = []
for r in rows:
    if r.get("row_type") is not None or r.get("slate_date") != "2026-12-26" or not r.get("fair_mult_model"):
        continue
    legs = [l for l in r["legs"] if isinstance(l, dict)]
    lr_raw = lr_shr = lr_cal = lr_cshr = 0.0
    for l in legs:
        a = l["side_ask"]; m = l["model_p"]; pc = l.get("p_cal"); side = l["side"].lower()
        w = wfor(C.series_of(C.leg_ticker(l)), side)
        lr_raw += math.log(m / a); lr_shr += math.log((a + w * (m - a)) / a)
        if pc: lr_cal += math.log(pc / a); lr_cshr += math.log((a + w * (pc - a)) / a)
    app.append(dict(tag=r["tag"], recorded=r["posted_mult"] / r["fair_mult_model"], raw=math.exp(lr_raw), shrunk_raw=math.exp(lr_shr),
                    pcal=math.exp(lr_cal), shrunk_pcal=math.exp(lr_cshr)))
res["apply_ask_ge_070_weights_dec26"] = app
json.dump(res, open(OUT + "/v410b_sensitivity.json", "w"), indent=1)
for k in ("all", "ask_ge_0.70", "ask_ge_0.70_model_ge_0.80"):
    print(k, res[k]["weights"], res[k]["pooled"])
    print("  n", {a: b for a, b in res[k]["n"].items() if a.split("|")[0].startswith(("KXNBA", "KXNHL"))})
for a in app:
    print({k: (round(v, 3) if isinstance(v, float) else v) for k, v in a.items()})
