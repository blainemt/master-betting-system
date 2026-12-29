#!/usr/bin/env python3
"""IDEA-410 + V-410b. Read-only inputs."""
import json, math
from collections import defaultdict, Counter
import numpy as np, pandas as pd, duckdb
import common as C

OUT = C.ROOT + "/research/model_researcher/mr91_idea410_411_2026-12-26"
settled, sinfo = C.load_settlements()
rows = C.load_ledger()

tickets = []
for i, r in enumerate(rows):
    if r.get("row_type") is not None:
        continue
    legs = r.get("legs")
    if not isinstance(legs, list) or not legs or r.get("slate_date") not in ("2026-12-25", "2026-12-26"):
        continue
    if r.get("placed") is False:
        continue
    tickets.append((i, r))

def prod_inv(legs, key):
    p = 1.0
    for l in legs:
        v = l.get(key)
        if v is None or not (0 < v < 1):
            return None
        p *= v
    return 1.0 / p

T = []
for i, r in tickets:
    legs = [l for l in r["legs"] if isinstance(l, dict)]
    tag = r.get("tag") or r.get("ticket")
    ask_mult = prod_inv(legs, "side_ask")
    raw_mult = prod_inv(legs, "model_p")
    cal_mult = prod_inv(legs, "p_cal")
    T.append(dict(idx=i, tag=tag, slate=r["slate_date"], n_legs=len(legs), posted_mult=r.get("posted_mult"),
                  fair_mult_model=r.get("fair_mult_model"), ask_mult_from_legs=ask_mult, raw_model_mult=raw_mult,
                  pcal_mult=cal_mult, legs=legs,
                  recorded_ratio=(r["posted_mult"] / r["fair_mult_model"]) if r.get("posted_mult") and r.get("fair_mult_model") else None,
                  raw_ratio=(ask_mult / raw_mult) if ask_mult and raw_mult else None,
                  pcal_ratio=(ask_mult / cal_mult) if ask_mult and cal_mult else None))

res = {"settlements": sinfo, "tickets": []}
for t in T:
    res["tickets"].append({k: v for k, v in t.items() if k != "legs"})

# ---- leg contributions ----
def leg_table(ticket_subset, contrib_key):
    legs = {}
    for t in ticket_subset:
        L = []
        for l in t["legs"]:
            a = l.get("side_ask"); m = l.get("model_p"); pc = l.get("p_cal")
            tk = C.leg_ticker(l); side = (l.get("side") or "yes").lower()
            if a is None or not (0 < a < 1) or m is None:
                continue
            base = pc if (contrib_key == "p_cal" and pc is not None) else m
            L.append((math.log(base / a), tk, side, l))
        L.sort(key=lambda x: -x[0])
        for rank, (c, tk, side, l) in enumerate(L):
            k = (tk, side)
            e = legs.setdefault(k, dict(ticker=tk, side=side, series=C.series_of(tk), game=C.game_of(tk), ask=l.get("side_ask"),
                                        model_p=l.get("model_p"), p_cal=l.get("p_cal"), slate=t["slate"], top=False, tickets=set(),
                                        basis=l.get("model_p_basis"), model_source=l.get("model_source")))
            e["tickets"].add(t["tag"])
            if rank < 3:
                e["top"] = True
    for e in legs.values():
        e["y"] = C.leg_outcome(e["ticker"], e["side"], settled)
    return legs

def grp(items):
    st = [e for e in items if e["y"] is not None]
    d = {"n": len(items), "settled": len(st), "unsettled": len(items) - len(st), "games": len({e["game"] for e in st})}
    if st:
        d["hit"] = float(np.mean([e["y"] for e in st]))
        d["mean_ask"] = float(np.mean([e["ask"] for e in st]))
        d["mean_model"] = float(np.mean([e["model_p"] for e in st]))
        pc = [e for e in st if e["p_cal"] is not None]
        d["mean_pcal"] = float(np.mean([e["p_cal"] for e in pc])) if pc else None
        d["hit_minus_ask"] = C.boot_mean([e["y"] - e["ask"] for e in st], [e["game"] for e in st])
        d["hit_minus_model"] = C.boot_mean([e["y"] - e["model_p"] for e in st], [e["game"] for e in st])
        if pc:
            d["hit_minus_pcal"] = C.boot_mean([e["y"] - e["p_cal"] for e in pc], [e["game"] for e in pc])
        d["mean_model_minus_ask"] = float(np.mean([e["model_p"] - e["ask"] for e in st]))
    return d

def compare(legs):
    top = [e for e in legs.values() if e["top"]]
    oth = [e for e in legs.values() if not e["top"]]
    out = {"top": grp(top), "other": grp(oth)}
    ts = [e for e in top if e["y"] is not None]; os_ = [e for e in oth if e["y"] is not None]
    out["top_minus_other_hit_minus_ask"] = C.boot_diff([e["y"]-e["ask"] for e in ts], [e["game"] for e in ts],
                                                      [e["y"]-e["ask"] for e in os_], [e["game"] for e in os_])
    for side in ("yes", "no"):
        out[f"top_{side}"] = grp([e for e in top if e["side"] == side])
        out[f"other_{side}"] = grp([e for e in oth if e["side"] == side])
    out["top_legs_detail"] = [dict(ticker=e["ticker"], side=e["side"], ask=e["ask"], model_p=e["model_p"], p_cal=e["p_cal"], y=e["y"],
                                   tickets=sorted(e["tickets"])) for e in sorted(top, key=lambda e: -(math.log((e["p_cal"] or e["model_p"]) / e["ask"])))]
    return out

main = [t for t in T if t["slate"] == "2026-12-26"]
d25 = [t for t in T if t["slate"] == "2026-12-25"]
hi = [t for t in T if t["tag"] in ("D26_80_500X", "D26_80_1000X")]
res["leg_arm_dec26_pcal_rank"] = compare(leg_table(main, "p_cal"))
res["leg_arm_dec26_model_rank"] = compare(leg_table(main, "model_p"))
res["leg_arm_dec25_model_rank"] = compare(leg_table(d25, "model_p"))
res["leg_arm_high_ratio_tickets"] = compare(leg_table(hi, "p_cal"))
# modeled-only sensitivity: exclude legs whose model_p is a market proxy
def is_proxy(e):
    b = str(e.get("basis") or "") + " " + str(e.get("model_source") or "")
    return ("market" in b.lower()) or ("mid" in b.lower())
lt = leg_table(main, "p_cal")
res["dec26_proxy_model_legs"] = sum(is_proxy(e) for e in lt.values())
res["leg_arm_dec26_modeled_only"] = compare({k: e for k, e in lt.items() if not is_proxy(e)})

# ---- V-410b shrinkage fit on quote_time_log, game_date_pt <= 2026-12-25 ----
con = duckdb.connect(); con.execute("set threads=2"); con.execute("set memory_limit='1GB'")
Q = C.ROOT + "/research/model_continuous/quote_time_log/log/snap_*.parquet"
q = con.execute(f"""select snapshot_ts_utc, series, ticker, side, ask, model_p, minutes_to_tip, game_date_pt, game_key
  from read_parquet('{Q}', union_by_name=true)
  where model_p is not null and ask_valid and ask > 0 and ask < 1 and minutes_to_tip > 0 and game_date_pt <= '2026-12-25'""").df()
q["d"] = (q.minutes_to_tip - 30).abs()
q = q[(q.minutes_to_tip >= 5) & (q.minutes_to_tip <= 240)]
q = q.sort_values(["ticker", "side", "d", "snapshot_ts_utc"], ascending=[True, True, True, False]).drop_duplicates(["ticker", "side"])
q["mkt"] = q.ticker.map(settled)
q = q[q.mkt.isin(["yes", "no"])].copy()
q["y"] = np.where(q.side == q.mkt, 1.0, 0.0)
grid = np.round(np.arange(0, 1.0001, 0.01), 2)
def fit_w(s):
    a = s.ask.values; m = s.model_p.values; y = s.y.values
    best = min(grid, key=lambda w: np.mean((a + w * (m - a) - y) ** 2))
    return float(best)
weights = {}; train_counts = {}
for (ser, side), s in q.groupby(["series", "side"]):
    train_counts[f"{ser}|{side}"] = int(len(s))
    if len(s) >= 200:
        weights[f"{ser}|{side}"] = fit_w(s)
pooled = {side: fit_w(s) for side, s in q.groupby("side")}
res["v410b_weights"] = weights
res["v410b_train_counts"] = train_counts
res["v410b_pooled_side_weights"] = pooled
res["v410b_train_dates"] = sorted(set(map(str, q.game_date_pt)))
res["v410b_train_n"] = int(len(q))
# training fit quality
def w_for(series, side):
    k = f"{series}|{side}"
    if k in weights:
        return weights[k], "family"
    # protected series map to base series
    base = series.replace("PROT", "")
    if f"{base}|{side}" in weights:
        return weights[f"{base}|{side}"], "family_base_of_prot"
    return pooled.get(side, 0.0), "pooled_side"

vt = []
for t in T:
    rec = {k: t[k] for k in ("tag", "slate", "n_legs", "recorded_ratio", "raw_ratio", "pcal_ratio")}
    lr_raw = 0.0; lr_shr = 0.0; lr_cal = 0.0; lr_calshr = 0.0; ok = True; srcs = Counter()
    for l in t["legs"]:
        a = l.get("side_ask"); m = l.get("model_p"); pc = l.get("p_cal")
        if a is None or m is None or not (0 < a < 1):
            ok = False; break
        side = (l.get("side") or "yes").lower()
        w, src = w_for(C.series_of(C.leg_ticker(l)), side); srcs[src] += 1
        ps = min(max(a + w * (m - a), 1e-4), 1 - 1e-4)
        lr_raw += math.log(a / m); lr_shr += math.log(a / ps)
        if pc:
            pcs = min(max(a + w * (pc - a), 1e-4), 1 - 1e-4)
            lr_cal += math.log(a / pc); lr_calshr += math.log(a / pcs)
    rec["complete"] = ok
    if ok:
        rec.update(ratio_raw_model=math.exp(lr_raw), ratio_shrunk_model=math.exp(lr_shr),
                   ratio_pcal=math.exp(lr_cal) if lr_cal else None, ratio_shrunk_pcal=math.exp(lr_calshr) if lr_calshr else None,
                   weight_sources=dict(srcs))
        if lr_raw != 0:
            rec["share_log_ratio_removed_vs_raw"] = 1 - lr_shr / lr_raw
        if lr_cal:
            rec["share_log_ratio_removed_vs_pcal"] = 1 - lr_calshr / lr_cal
    vt.append(rec)
res["v410b_tickets"] = vt

# shrunk Brier on settled Dec 26 ticket legs (distinct ticker-side)
legs26 = leg_table(main, "p_cal")
st = [e for e in legs26.values() if e["y"] is not None]
br = {"n": len(st)}
if st:
    ys = np.array([e["y"] for e in st]); a = np.array([e["ask"] for e in st]); m = np.array([e["model_p"] for e in st])
    ws = np.array([w_for(e["series"], e["side"])[0] for e in st])
    ps = a + ws * (m - a)
    br["brier_ask"] = float(np.mean((a - ys) ** 2)); br["brier_model"] = float(np.mean((m - ys) ** 2)); br["brier_shrunk"] = float(np.mean((ps - ys) ** 2))
    pcl = [e for e in st if e["p_cal"] is not None]
    if pcl:
        ys2 = np.array([e["y"] for e in pcl]); pc = np.array([e["p_cal"] for e in pcl])
        br["n_pcal"] = len(pcl); br["brier_pcal"] = float(np.mean((pc - ys2) ** 2))
    br["shrunk_minus_ask_brier"] = C.boot_mean(list((ps - ys) ** 2 - (a - ys) ** 2), [e["game"] for e in st])
    br["model_minus_ask_brier"] = C.boot_mean(list((m - ys) ** 2 - (a - ys) ** 2), [e["game"] for e in st])
res["v410b_dec26_brier"] = br

json.dump(res, open(OUT + "/idea410_results.json", "w"), indent=1, default=lambda o: sorted(o) if isinstance(o, set) else str(o))
print("done")
