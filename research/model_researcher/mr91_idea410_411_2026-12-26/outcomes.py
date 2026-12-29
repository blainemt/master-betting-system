#!/usr/bin/env python3
"""MR-91 outcome arms: IDEA-411 selected legs, V-411a, IDEA-410, V-410b. Read-only inputs."""
import json, math, glob, os
from collections import defaultdict, Counter
import numpy as np, pandas as pd, duckdb
import common as C

OUT = C.ROOT + "/research/model_researcher/mr91_idea410_411_2026-12-26"
settled, sinfo = C.load_settlements()
rows = C.load_ledger()
grades = C.latest_leg_grades(rows)

def placement_rows():
    out = []
    for i, r in enumerate(rows):
        if r.get("row_type") is not None:
            continue
        legs = r.get("legs")
        if not isinstance(legs, list) or not legs:
            continue
        tag = r.get("tag") or r.get("ticket")
        sd = r.get("slate_date")
        if sd not in ("2026-12-25", "2026-12-26"):
            # combo_fill rows without slate_date: infer from ticker date code
            if any(isinstance(l, dict) and "26DEC26" in str(C.leg_ticker(l)) for l in legs):
                sd = "2026-12-26"
            else:
                continue
        out.append((i, tag, sd, r))
    return out

P = placement_rows()

# ---------------- IDEA-411 selected legs ----------------
FLAGGED = {"KXNFLSPREAD", "KXNFLTOTAL"}  # from slope audit: only flat NFL alt serve flagged; Dec 25 legs predate the 18:38Z Dec 26 switch
sel = {}
for i, tag, sd, r in P:
    for l in r["legs"]:
        if not isinstance(l, dict):
            continue
        t = C.leg_ticker(l); side = (l.get("side") or "yes").lower()
        if not t:
            continue
        k = (t, side)
        if k in sel:
            sel[k]["tickets"].add(str(tag)); continue
        ask = l.get("side_ask", l.get("ask"))
        sel[k] = dict(ticker=t, side=side, series=C.series_of(t), slate=sd, ask=ask, model_p=l.get("model_p"),
                      p_cal=l.get("p_cal"), model_source=l.get("model_source"), basis=l.get("model_p_basis"),
                      quote_ts=l.get("quote_ts"), tickets={str(tag)}, game=C.game_of(t))
for k, s in sel.items():
    s["y"] = C.leg_outcome(s["ticker"], s["side"], settled)

def summ(items):
    st = [s for s in items if s["y"] is not None and s["ask"] is not None]
    un = [s for s in items if s["y"] is None]
    d = {"n_legs": len(items), "n_settled": len(st), "n_unsettled": len(un), "games": len({s["game"] for s in st})}
    if st:
        ha = [s["y"] - s["ask"] for s in st]
        d["hit"] = float(np.mean([s["y"] for s in st])); d["mean_ask"] = float(np.mean([s["ask"] for s in st]))
        d["hit_minus_ask"] = C.boot_mean(ha, [s["game"] for s in st])
        wm = [s for s in st if s["model_p"] is not None]
        if wm:
            d["n_with_model"] = len(wm)
            d["mean_model"] = float(np.mean([s["model_p"] for s in wm]))
            d["hit_minus_model"] = C.boot_mean([s["y"] - s["model_p"] for s in wm], [s["game"] for s in wm])
            d["model_minus_ask"] = float(np.mean([s["model_p"] - s["ask"] for s in wm]))
    return d

idea411 = {"settlements": sinfo, "by_series": {}, "by_slate": {}}
bys = defaultdict(list)
for s in sel.values():
    bys[s["series"]].append(s)
for k, v in sorted(bys.items()):
    idea411["by_series"][k] = summ(v)
for sd in ("2026-12-25", "2026-12-26"):
    idea411["by_slate"][sd] = summ([s for s in sel.values() if s["slate"] == sd])
lad_fams = {"KXNBA3PT", "KXNBAAST", "KXNBAPTS", "KXNBAREB", "KXNHLPTS", "KXNCAAMBSPREAD", "KXNCAAMBTOTAL", "KXNFLSPREAD", "KXNFLTOTAL"}
idea411["selected_in_audited_ladder_families"] = {k: idea411["by_series"].get(k) for k in sorted(lad_fams)}
fl = [s for s in sel.values() if s["series"] in FLAGGED]
un = [s for s in sel.values() if s["series"] in lad_fams and s["series"] not in FLAGGED]
idea411["flagged_selected"] = summ(fl)
idea411["unflagged_ladder_selected"] = summ(un)
f1 = [s for s in fl if s["y"] is not None and s["ask"] is not None]
u1 = [s for s in un if s["y"] is not None and s["ask"] is not None]
idea411["flagged_minus_unflagged_hit_minus_ask"] = C.boot_diff([s["y"]-s["ask"] for s in f1], [s["game"] for s in f1],
                                                            [s["y"]-s["ask"] for s in u1], [s["game"] for s in u1])
idea411["flagged_legs_detail"] = [dict(ticker=s["ticker"], side=s["side"], slate=s["slate"], ask=s["ask"], model_p=s["model_p"], y=s["y"], tickets=sorted(s["tickets"])) for s in fl]

# ---------------- V-411a ----------------
CUT = pd.Timestamp("2026-12-26T18:38:00Z")
v = []
def scan(src, tag, ts, legs):
    for l in legs:
        if not isinstance(l, dict):
            continue
        t = str(C.leg_ticker(l) or "")
        if t.startswith(("KXNFLSPREAD", "KXNFLTOTAL")) and "26DEC26" in t:
            v.append(dict(src=src, tag=tag, ticket_ts=str(ts), ticker=t, side=l.get("side"), ask=l.get("side_ask", l.get("ask")),
                          model_p=l.get("model_p"), quote_ts=l.get("quote_ts")))
for i, tag, sd, r in P:
    scan(f"ledger#{i}", tag, r.get("ts_pt") or r.get("ts"), r["legs"])
for f in sorted(glob.glob(C.ROOT + "/data/real_bets/2026-12-26*.json")):
    d = json.load(open(f))
    if isinstance(d, dict) and isinstance(d.get("legs"), list):
        scan("receipt:" + os.path.basename(f), d.get("tag") or d.get("ticket"), d.get("ts_pt") or d.get("ts"), d["legs"])
con = duckdb.connect(); con.execute("set threads=2")
Q = C.ROOT + "/research/model_continuous/quote_time_log/log/snap_*.parquet"
for x in v:
    q = con.execute(f"select snapshot_ts_utc, model_source, model_p, ask, side from read_parquet('{Q}', union_by_name=true) where ticker=? order by snapshot_ts_utc", [x["ticker"]]).df()
    x["quote_log_sources"] = sorted(set(map(str, q.model_source.dropna()))) if len(q) else []
    tt = pd.Timestamp(x["ticket_ts"]) if x["ticket_ts"] not in ("None", "") else None
    if tt is not None and tt.tzinfo is None:
        tt = tt.tz_localize("America/Los_Angeles")
    x["ticket_ts_utc"] = str(tt.tz_convert("UTC")) if tt is not None else None
    if len(q) and tt is not None:
        qq = q.copy(); qq["ts"] = pd.to_datetime(qq.snapshot_ts_utc, utc=True)
        before = qq[qq.ts <= tt.tz_convert("UTC")]
        if len(before):
            last = before[before.ts == before.ts.max()]
            x["last_snapshot_before_ticket"] = str(last.ts.iloc[0]); x["source_at_ticket"] = sorted(set(map(str, last.model_source)))
            sd = str(x["side"]).lower()
            m = last[last.side == sd]
            if len(m):
                x["served_model_p_side_at_ticket"] = float(m.model_p.iloc[0]) if pd.notna(m.model_p.iloc[0]) else None
                x["served_ask_side_at_ticket"] = float(m.ask.iloc[0]) if pd.notna(m.ask.iloc[0]) else None
    x["priced_before_1838Z"] = bool(tt is not None and tt.tz_convert("UTC") < CUT)
    x["y"] = C.leg_outcome(x["ticker"], x["side"], settled)
# ticket outcomes for slips holding NFL alt legs
tick = {}
for x in v:
    g = grades.get(x["tag"])
    if g:
        tick[x["tag"]] = dict(ticket_result=g.get("ticket_result"), graded_at=g.get("graded_at"),
                              outcomes=dict(Counter(l.get("outcome") for l in g.get("legs") or [])))
v411a = {"nfl_alt_legs_on_dec26_slips": v, "n_legs": len(v), "n_priced_before_1838Z": sum(x["priced_before_1838Z"] for x in v),
         "slips": sorted({x["tag"] for x in v}), "ticket_grades": tick}

json.dump({"idea411": idea411, "v411a": v411a}, open(OUT + "/idea411_outcomes.json", "w"), indent=1, default=str)
print(json.dumps({"idea411": idea411, "v411a": v411a}, indent=1, default=str)[:9000])
