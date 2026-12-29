"""CLA-744 Q2 test: book-read age at submit on the Dec 25-26 pool-path placement files that record quote_ts.

Read age = ticket ts_pt - leg quote_ts (seconds). Joined to CLA-695 pl695.jsonl outcomes by (tag, market ticker, side).
Only decision-time fields are read from data/real_bets; outcomes come from pl695 (all <= Dec 26).
Output: CLA-744_scripts/r5_q2_read_age.json
"""
import json, math, collections, datetime, os

B = "/workspace/master-betting/research/claude_architect/reports/"
RB = "/workspace/master-betting/data/real_bets/"
files = sorted(f for f in os.listdir(RB) if f.startswith(("2026-12-25_", "2026-12-26_")) and f.endswith(".json"))
pl = collections.defaultdict(list)
for l in open(B + "CLA-695_scripts/pl695.jsonl"):
    r = json.loads(l)
    pl[(r["tag"], r["mt"], r["sd"])].append(r)


def ts(s):
    return datetime.datetime.fromisoformat(s).timestamp() if s else None


rows = []
for f in files:
    try:
        T = json.load(open(RB + f))
    except Exception:
        continue
    if not isinstance(T, dict):
        continue
    t0 = ts(T.get("ts_pt"))
    tag = T.get("tag")
    for g in T.get("legs") or []:
        if not isinstance(g, dict) or not g.get("quote_ts") or t0 is None:
            continue
        mt = g.get("market_ticker") or g.get("ticker")
        sd = g.get("side", "yes")
        age = t0 - ts(g["quote_ts"])
        tip = ts(g.get("tip") or g.get("start_time"))
        m = pl.get((tag, mt, sd))
        if not m:
            continue
        r = m[0]
        rows.append({"tag": tag, "mt": mt, "sd": sd, "g": r["g"], "lc": r["lc"], "dec": r["dec"], "a": r["a"],
                     "a_file": g.get("side_ask") or g.get("ask"), "y": r["y"], "v": r["v"], "age_s": age,
                     "min_to_tip": None if tip is None else (tip - t0) / 60})


def stats(L):
    L = [r for r in L if r["y"] is not None and r["a"] is not None]
    n = len(L)
    if not n:
        return {"n": 0}
    e = [r["y"] - r["a"] for r in L]
    m = sum(e) / n
    g = collections.defaultdict(float)
    for r, x in zip(L, e):
        g[r["g"]] += x - m
    se = math.sqrt(sum(v * v for v in g.values())) / n
    # exact-ish: Poisson-binomial normal approx on misses
    var = sum(r["a"] * (1 - r["a"]) for r in L)
    z_pb = (sum(r["y"] for r in L) - sum(r["a"] for r in L)) / math.sqrt(var) if var else None
    return {"n": n, "games": len(g), "hit": round(sum(r["y"] for r in L) / n, 4), "ask": round(sum(r["a"] for r in L) / n, 4),
            "hit_minus_ask_pp": round(100 * m, 2), "se_cluster_pp": round(100 * se, 2),
            "z_poisson_binomial": None if z_pb is None else round(z_pb, 2)}


def uniq(L):
    s, o = set(), []
    for r in L:
        k = (r["mt"], r["sd"])
        if k not in s:
            s.add(k)
            o.append(r)
    return o


bands = [("<=60s", 0, 60), ("1-5min", 60, 300), ("5-15min", 300, 900), ("15-60min", 900, 3600), (">60min", 3600, 1e12)]
out = {"files_with_quote_ts": sorted({r["tag"] for r in rows}), "ticket_legs_joined": len(rows),
       "age_s_quantiles": None, "by_band_ticket_legs": {}, "by_band_unique": {}, "by_band_v2_kept_unique": {}}
ages = sorted(r["age_s"] for r in rows)
if ages:
    q = lambda p: round(ages[min(len(ages) - 1, int(p * len(ages)))], 1)
    out["age_s_quantiles"] = {"p10": q(.1), "p50": q(.5), "p90": q(.9), "max": round(ages[-1], 1)}
    out["share_q2_fires_over_60s"] = round(sum(1 for a in ages if a > 60) / len(ages), 4)
for nm, lo, hi in bands:
    L = [r for r in rows if lo <= r["age_s"] < hi]
    out["by_band_ticket_legs"][nm] = stats(L)
    # unique: keep the freshest read per leg in this band
    out["by_band_unique"][nm] = stats(uniq(sorted(L, key=lambda r: r["age_s"])))
    out["by_band_v2_kept_unique"][nm] = stats(uniq(sorted([r for r in L if r["dec"] in ("PASS", "U", "C2")], key=lambda r: r["age_s"])))
out["ask_file_vs_panel_mismatch"] = sum(1 for r in rows if r["a_file"] is not None and r["a"] is not None and abs(r["a_file"] - r["a"]) > 0.005)
out["by_tag_median_age_s"] = {}
bt = collections.defaultdict(list)
for r in rows:
    bt[r["tag"]].append(r["age_s"])
for k, v in sorted(bt.items()):
    v.sort()
    out["by_tag_median_age_s"][k] = round(v[len(v) // 2], 1)
json.dump(out, open(B + "CLA-744_scripts/r5_q2_read_age.json", "w"), indent=1)
print(json.dumps({k: out[k] for k in ("ticket_legs_joined", "age_s_quantiles", "share_q2_fires_over_60s", "ask_file_vs_panel_mismatch")}))
