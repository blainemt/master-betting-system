#!/usr/bin/env python3
"""IDEA-411 supporting outcome arm: quote_time_log universe (not just selected legs), canonical snapshot per (ticker, side),
minutes_to_tip in [5,240] closest to 30. Realized hit minus ask by family x side, plus model-edge legs (model_p - ask >= 0.05)."""
import json
import numpy as np, pandas as pd, duckdb
import common as C
OUT = C.ROOT + "/research/model_researcher/mr91_idea410_411_2026-12-26"
settled, sinfo = C.load_settlements()
con = duckdb.connect(); con.execute("set threads=2")
Q = C.ROOT + "/research/model_continuous/quote_time_log/log/snap_*.parquet"
q = con.execute(f"""select snapshot_ts_utc, series, ticker, side, ask, model_p, model_source, minutes_to_tip, game_date_pt, game_key
  from read_parquet('{Q}', union_by_name=true)
  where model_p is not null and ask_valid and ask > 0 and ask < 1 and minutes_to_tip >= 5 and minutes_to_tip <= 240
  and series in ('KXNBA3PT','KXNBAAST','KXNBAPTS','KXNBAREB','KXNHLPTS','KXNCAAMBSPREAD','KXNCAAMBTOTAL','KXNFLSPREAD','KXNFLTOTAL')""").df()
q["d"] = (q.minutes_to_tip - 30).abs()
q = q.sort_values(["ticker", "side", "d", "snapshot_ts_utc"], ascending=[True, True, True, False]).drop_duplicates(["ticker", "side"])
q["mkt"] = q.ticker.map(settled)
nun = int((~q.mkt.isin(["yes", "no"])).sum())
q = q[q.mkt.isin(["yes", "no"])].copy()
q["y"] = np.where(q.side == q.mkt, 1.0, 0.0)
def fam(r):
    if r.series in ("KXNFLSPREAD", "KXNFLTOTAL"):
        return r.series + ("|flat_v2frozen" if "v2-games-frozen" in str(r.model_source) else "|alt_dist_v1")
    return r.series
q["family"] = q.apply(fam, axis=1)
q["date"] = q.game_date_pt.astype(str)
res = {"settlements": sinfo, "unsettled_or_nonbinary_canonical_rows": nun, "families": {}}
for (f, side), s in q.groupby(["family", "side"]):
    gk = s.game_key.astype(str).tolist()
    d = {"n": int(len(s)), "games": int(s.game_key.nunique()), "dates": int(s.date.nunique()),
         "hit": float(s.y.mean()), "mean_ask": float(s.ask.mean()), "mean_model": float(s.model_p.mean()),
         "hit_minus_ask": C.boot_mean((s.y - s.ask).tolist(), gk),
         "hit_minus_model": C.boot_mean((s.y - s.model_p).tolist(), gk),
         "brier_model_minus_ask": C.boot_mean((((s.model_p - s.y) ** 2) - ((s.ask - s.y) ** 2)).tolist(), gk)}
    e = s[(s.model_p - s.ask) >= 0.05]
    d["model_edge_ge_5pp"] = {"n": int(len(e)), "games": int(e.game_key.nunique()),
                              "hit_minus_ask": C.boot_mean((e.y - e.ask).tolist(), e.game_key.astype(str).tolist()) if len(e) else None,
                              "mean_model_minus_ask": float((e.model_p - e.ask).mean()) if len(e) else None}
    # selected-like band: side ask >= 0.70
    h = s[s.ask >= 0.70]
    d["ask_ge_070"] = {"n": int(len(h)), "hit_minus_ask": C.boot_mean((h.y - h.ask).tolist(), h.game_key.astype(str).tolist()) if len(h) else None,
                       "hit_minus_model": C.boot_mean((h.y - h.model_p).tolist(), h.game_key.astype(str).tolist()) if len(h) else None}
    dd = s[s.date == "2026-12-26"]
    d["dec26"] = {"n_settled": int(len(dd))}
    res["families"][f"{f}|{side}"] = d
# unsettled Dec 26 canonical rows by family
qq = con.execute(f"""select series, ticker, side, model_source, minutes_to_tip, snapshot_ts_utc, game_date_pt
  from read_parquet('{Q}', union_by_name=true)
  where model_p is not null and ask_valid and ask > 0 and ask < 1 and minutes_to_tip >= 5 and minutes_to_tip <= 240 and game_date_pt = '2026-12-26'""").df()
qq["d"] = (qq.minutes_to_tip - 30).abs()
qq = qq.sort_values(["ticker", "side", "d"], ascending=[True, True, True]).drop_duplicates(["ticker", "side"])
qq["settled"] = qq.ticker.map(lambda t: settled.get(t) in ("yes", "no"))
res["dec26_canonical_unsettled_by_series"] = qq[~qq.settled].groupby("series").size().to_dict()
res["dec26_canonical_settled_by_series"] = qq[qq.settled].groupby("series").size().to_dict()
json.dump(res, open(OUT + "/family_universe.json", "w"), indent=1, default=str)
def f(x):
    if not x: return "-"
    ci = x.get("ci"); return f"{x['mean']:+.4f} [" + (f"{ci[0]:+.4f},{ci[1]:+.4f}" if ci else "na") + "]"
for k, d in res["families"].items():
    print(k, "n", d["n"], "g", d["games"], "d", d["dates"], "hit", round(d["hit"], 3), "ask", round(d["mean_ask"], 3), "model", round(d["mean_model"], 3),
          "| h-a", f(d["hit_minus_ask"]), "| h-m", f(d["hit_minus_model"]), "| dBrier", f(d["brier_model_minus_ask"]),
          "| edge>=5pp n", d["model_edge_ge_5pp"]["n"], f(d["model_edge_ge_5pp"]["hit_minus_ask"]),
          "| ask>=.7 n", d["ask_ge_070"]["n"], f(d["ask_ge_070"]["hit_minus_ask"]), "| dec26 settled", d["dec26"]["n_settled"])
print("unsettled canon", nun)
print("dec26 unsettled", res["dec26_canonical_unsettled_by_series"])
print("dec26 settled", res["dec26_canonical_settled_by_series"])
