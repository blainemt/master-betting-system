"""CLA-170 prototype: single-feature walk-forward of a PITCH-LEVEL plate-umpire called-strike index.

STATUS: NEVER EXECUTED. The Claude Architect parallel runner refused python3 and duckdb on 2026-12-27, so this
file was written blind against column names read from parquet footers and from the scripts that built the tables.
Expect small fixes on first run. Run it in the serial runner or by hand:

    python3 research/claude_architect/reports/CLA-170_scripts/cla170_ump_cs_walkforward_proto.py

It reads parquet and JSONL only (no database, no network) and writes one JSON file beside itself.

What it adds to CLA-096_scripts/bt_mlb_ump.py (which tested an OUTCOME-level index built from starter strikeout
residuals): the index here is built from called strikes, which is what catalog item MLB-06 asks for.

Two proxies are built, because the multi-season tables hold no pitch locations:
  cs_take  called strikes minus takes x league called-strike-per-take rate (as of the day before).
           Clean denominator (takes = pitches - swings), blind to where the pitches were.
  cs_zone  (out-of-zone called - out-of-zone pitches x league rate) + (in-zone called - in-zone pitches x league rate).
           Conditions on the in/out-of-zone mix, but the stored denominators count swings too.
Neither is "called-strike rate on borderline takes". That needs the Statcast re-pull with plate_x, plate_z,
sz_top, sz_bot (CLA-095 ticket U2) and CLA-095_scripts/cla095_ump_join_proto.py.

As-of rule: league rates, pitcher baselines and umpire indices use games on strictly earlier dates. 2023 is burn-in.
Pre-registered primary: cs_take with K = 30 plate games. Every other (proxy, K) pair is reported and counted
as a separate test in the multiplicity section of the output.
"""
import importlib.util
import json
import math
import os
import random
from collections import defaultdict

import pyarrow.parquet as pq

HERE = os.path.dirname(os.path.abspath(__file__))
D = "research/freebuff_runs/fbq529_work"
FEAT = "research/claude_architect/reports/CLA-086_scripts/mlb_feat.jsonl"
BT = os.path.join(HERE, "..", "CLA-096_scripts", "bt_mlb_ump.py")
OUT = os.path.join(HERE, "out_ump_cs_wf.json")
K_GRID = (9.0, 30.0, 100.0, 300.0)
PRIMARY = ("cs_take", 30.0)
MIN_UMP = 20
REPS = 300
RUNGS = (("YES 2+", 2, True), ("YES 3+", 3, True), ("YES 4+", 4, True), ("NO 8+", 8, False), ("NO 9+", 9, False), ("NO 10+", 10, False))

_spec = importlib.util.spec_from_file_location("bt_mlb_ump", BT)
bt = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bt)          # safe: bt_mlb_ump.main() only runs under __main__


def days(rows):
    """Yield (i, j) index ranges of rows that share a date. rows must be sorted by date."""
    i = 0
    while i < len(rows):
        j = i
        while j < len(rows) and rows[j]["d"] == rows[i]["d"]:
            j += 1
        yield i, j
        i = j


def load():
    G = bt.precompute()               # sorted by (date, game_pk); carries kres, bbres, rres and starter rows
    ug, sw = {}, defaultdict(float)
    for y in (2023, 2024, 2025, 2026):
        for r in pq.read_table(os.path.join(D, "sc_agg", "ug_%d.parquet" % y)).to_pylist():
            ug[int(r["game_pk"])] = r
        for r in pq.read_table(os.path.join(D, "sc_agg", "pg_%d.parquet" % y), columns=["game_pk", "swing"]).to_pylist():
            sw[int(r["game_pk"])] += r["swing"] or 0
    rows, dropped = [], 0
    for g in G:
        u = ug.get(g["pk"])
        takes = (u["pitches"] - sw[g["pk"]]) if u and u["pitches"] else 0
        if takes < 60 or not u["oz_pitch"] or not u["iz_pitch"]:
            dropped += 1              # no Statcast row, or a shortened game
            continue
        rows.append(dict(g, called=float(u["called"]), takes=float(takes), ozc=float(u["oz_called"]),
                         ozp=float(u["oz_pitch"]), izc=float(u["iz_called"]), izp=float(u["iz_pitch"])))
    return rows, dropped


def add_resid(rows):
    """Game residuals against the league rate as of the day before (season to date, blended with last season early)."""
    cur = defaultdict(lambda: [0.0] * 7)          # called, takes, ozc, ozp, izc, izp, games
    fin = {}
    fields = ("called", "takes", "ozc", "ozp", "izc", "izp")
    for i, j in days(rows):
        S = rows[i]["s"]
        c, p = cur[S], fin.get(S - 1)

        def rate(a, default):
            now = c[a] / c[a + 1] if c[a + 1] > 0 else None
            if p is None:
                return default if now is None else now
            w = min(c[6] / 150.0, 1.0)
            return w * (p[a // 2] if now is None else now) + (1 - w) * p[a // 2]

        rt, ro, rz = rate(0, 0.32), rate(2, 0.07), rate(4, 0.33)   # defaults matter on 2023 day one only
        for g in rows[i:j]:
            g["cs_take"] = g["called"] - g["takes"] * rt
            g["cs_zone"] = (g["ozc"] - g["ozp"] * ro) + (g["izc"] - g["izp"] * rz)
        for g in rows[i:j]:
            for k, f in enumerate(fields):
                c[k] += g[f]
            c[6] += 1
        if j == len(rows) or rows[j]["s"] != S:
            fin[S] = (c[0] / c[1], c[2] / c[3], c[4] / c[5])


def index(rows, assign, key, K):
    """(prior plate games, shrunk mean residual) per game under a game -> umpire assignment."""
    uh = defaultdict(lambda: [0.0, 0])
    out = []
    for i, j in days(rows):
        for g in rows[i:j]:
            h = uh[assign[g["pk"]]]
            out.append((h[1], h[0] / (h[1] + K)))
        for g in rows[i:j]:
            h = uh[assign[g["pk"]]]
            h[0] += g[key]
            h[1] += 1
    return out


def stability(rows, key):
    us = defaultdict(list)
    for g in rows:
        us[(g["ump"], g["s"])].append(g[key])
    a, b = [], []
    for (u, s), v in us.items():
        nx = us.get((u, s + 1))
        if len(v) >= 15 and nx and len(nx) >= 15:
            a.append(sum(v) / len(v))
            b.append(sum(nx) / len(nx))
    big = [v for v in us.values() if len(v) >= 20]
    means = [sum(v) / len(v) for v in big]
    mm = sum(means) / len(means)
    v_obs = sum((m - mm) ** 2 for m in means) / len(means)
    sdg2 = sum(g[key] ** 2 for g in rows) / len(rows)
    v_noise = sum(sdg2 / len(v) for v in big) / len(big)
    rel = max(v_obs - v_noise, 0.0) / v_obs
    nbar = sum(len(v) for v in big) / len(big)
    return {"pairs": len(a), "yoy_corr": round(bt.corr(a, b), 3), "game_sd": round(math.sqrt(sdg2), 3),
            "true_sd_between_umps": round(math.sqrt(max(v_obs - v_noise, 0.0)), 3), "reliability_one_season": round(rel, 3),
            "implied_shrink_games": round(nbar * (1 - rel) / rel, 1) if rel > 0 else None}


def evaluate(rows, idx, close, quotes):
    ev = [(g, x) for g, x in zip(rows, idx) if g["s"] >= 2024 and x[0] >= MIN_UMP]
    dk = [g["d"] for g, x in ev]
    xs = [x[1] for g, x in ev]
    out = {"eval_games": len(ev), "idx_mean_sd": [round(sum(xs) / len(xs), 4), round(math.sqrt(sum(v * v for v in xs) / len(xs)), 4)]}
    out["G1_persistence"] = {k: bt.slope(xs, [g[k] for g, x in ev], dk) for k in ("cs_take", "cs_zone")}
    out["G2_response"] = {k: bt.slope(xs, [g[k] for g, x in ev], dk) for k in ("kres", "bbres", "rres")}
    for S in (2024, 2025, 2026):
        e = [(g, x) for g, x in ev if g["s"] == S]
        if len(e) > 200:
            out["G2_response"]["kres_%d" % S] = bt.slope([x[1] for g, x in e], [g["kres"] for g, x in e], [g["d"] for g, x in e])
            out["G2_response"]["bbres_%d" % S] = bt.slope([x[1] for g, x in e], [g["bbres"] for g, x in e], [g["d"] for g, x in e])

    # rung cells: tercile cuts from index values of all earlier seasons; response theta fitted on earlier seasons only
    recs = []
    for S in (2024, 2025, 2026):
        hist = [(g, x) for g, x in zip(rows, idx) if g["s"] < S and x[0] >= MIN_UMP]
        cuts = bt.terc([x[1] for g, x in hist])
        theta = bt.bslope([x[1] for g, x in hist], [g["kres"] for g, x in hist]) if len(hist) >= 300 else 0.0
        for g, x in ev:
            if g["s"] == S:
                for s in g["st"]:
                    if s["nprior"] >= 5:
                        recs.append(dict(K=s["K"], lam=s["lam"], d=g["d"], s=S, idx=x[1], t=bt.tnum(x[1], cuts), th=theta))
    t3 = {"starter_rows": len(recs)}
    for name, k, yes in RUNGS:
        blk = {}
        for scope in ("all", 2024, 2025, 2026):
            sub = [r for r in recs if scope == "all" or r["s"] == scope]
            cells = []
            for t in (0, 1, 2):
                c = [r for r in sub if r["t"] == t]
                m = bt.cl([1.0 if (r["K"] >= k) == yes else 0.0 for r in c], [r["d"] for r in c]) if len(c) > 50 else (float("nan"), float("nan"), 0)
                cells.append([len(c), round(100 * m[0], 2), round(100 * m[1], 2)])
            dd, se = cells[2][1] - cells[0][1], math.sqrt(cells[2][2] ** 2 + cells[0][2] ** 2)
            blk[str(scope)] = {"low_mid_high_n_hit_se": cells, "high_minus_low_pp": round(dd, 2), "se": round(se, 2), "z": round(dd / se, 2) if se > 0 else None}
        base = [(bt.pois_ge(k, r["lam"]) - (1.0 if r["K"] >= k else 0.0)) ** 2 for r in recs]
        alt = [(bt.pois_ge(k, r["lam"] + r["th"] * r["idx"] / 2.0) - (1.0 if r["K"] >= k else 0.0)) ** 2 for r in recs]
        c = bt.cl([a - b for a, b in zip(base, alt)], [r["d"] for r in recs])
        blk["brier_base"] = round(sum(base) / len(base), 5)
        blk["brier_gain_walkforward_theta_gain_se_z"] = [round(c[0], 6), round(c[1], 6), round(c[0] / c[1], 2) if c[1] > 0 else None]
        t3[name] = blk
    out["T3_starter_rungs"] = t3

    # real 2026 Kalshi strikeout legs, quote width under 5c, at two price floors
    hist = [x[1] for g, x in zip(rows, idx) if g["s"] < 2026 and x[0] >= MIN_UMP]
    c26 = bt.terc(hist)
    by = {}
    for g, x in ev:
        if g["s"] == 2026:
            for s in g["st"]:
                if s["nprior"] >= 5:
                    by[(g["pk"], s["nm"])] = (g["d"], x[1])
    t4 = {}
    for floor in (0.85, 0.90):
        legs = {"yes_floor": [], "no_ceiling": []}
        for q in quotes:
            r = by.get((int(q["game_pk"]), bt.norm((q["title"] or "").split(":")[0])))
            w = q["yes_ask_pre"] - q["yes_bid_pre"]
            if r is None or w < 0 or w >= 0.05 - 1e-9:
                continue
            mid = 0.5 * (q["yes_ask_pre"] + q["yes_bid_pre"])
            if q["yes_ask_pre"] >= floor:
                legs["yes_floor"].append(dict(d=r[0], t=bt.tnum(r[1], c26), idx=r[1], y=1.0 if q["result"] == "yes" else 0.0, mid=mid, ask=q["yes_ask_pre"], g=int(q["game_pk"])))
            if 1.0 - q["yes_bid_pre"] >= floor:
                legs["no_ceiling"].append(dict(d=r[0], t=bt.tnum(r[1], c26), idx=r[1], y=1.0 if q["result"] == "no" else 0.0, mid=1.0 - mid, ask=1.0 - q["yes_bid_pre"], g=int(q["game_pk"])))
        for name, L in legs.items():
            blk = {"n": len(L), "dates": len({x["d"] for x in L}), "games": len({x["g"] for x in L})}
            for t, lab in ((0, "low"), (1, "mid"), (2, "high")):
                s = [x for x in L if x["t"] == t]
                if len(s) < 50:
                    continue
                c = bt.cl([x["y"] - x["mid"] for x in s], [x["d"] for x in s])
                blk[lab] = {"n": len(s), "hit_pct": round(100 * sum(x["y"] for x in s) / len(s), 2), "mid_pct": round(100 * sum(x["mid"] for x in s) / len(s), 2),
                            "ask_pct": round(100 * sum(x["ask"] for x in s) / len(s), 2), "hit_minus_mid_pp": round(100 * c[0], 2), "se": round(100 * c[1], 2),
                            "brier_mid": round(sum((x["mid"] - x["y"]) ** 2 for x in s) / len(s), 5)}
            if len(L) > 200:
                blk["slope_hit_minus_mid_on_idx_game_clusters"] = bt.slope([x["idx"] for x in L], [x["y"] - x["mid"] for x in L], [x["g"] for x in L])
            t4["%s_ask_ge_%.2f" % (name, floor)] = blk
    out["T4_kalshi_legs_2026"] = t4

    tg = [(g, x) for g, x in ev if g["pk"] in close]
    c23 = bt.terc([x[1] for g, x in zip(rows, idx) if g["s"] == 2023 and x[0] >= MIN_UMP] or [0.0, 0.0, 0.0])
    t5 = {"games_with_close": len(tg), "resid_on_idx": bt.slope([x[1] for g, x in tg], [close[g["pk"]] for g, x in tg], [g["d"] for g, x in tg])}
    for nm, f in (("NO_Over_close_plus_4.5", lambda r: r < 4.5), ("NO_Over_close_plus_6.5", lambda r: r < 6.5), ("NO_Over_close_plus_8.5", lambda r: r < 8.5), ("NO_Under_close_minus_4.5", lambda r: r > -4.5)):
        cells = []
        for t in (0, 1, 2):
            s = [(g, x) for g, x in tg if bt.tnum(x[1], c23) == t]
            c = bt.cl([1.0 if f(close[g["pk"]]) else 0.0 for g, x in s], [g["d"] for g, x in s])
            cells.append([len(s), round(100 * c[0], 2), round(100 * c[1], 2)])
        dd, se = cells[2][1] - cells[0][1], math.sqrt(cells[2][2] ** 2 + cells[0][2] ** 2)
        t5[nm] = {"low_mid_high_n_hit_se": cells, "high_minus_low_pp": round(dd, 2), "se": round(se, 2), "z": round(dd / se, 2)}
    out["T5_totals_vs_close"] = t5
    return out


def headline(rows, idx):
    ev = [(g, x) for g, x in zip(rows, idx) if g["s"] >= 2024 and x[0] >= MIN_UMP]
    xs = [x[1] for g, x in ev]
    return [bt.bslope(xs, [g["cs_take"] for g, x in ev]), bt.bslope(xs, [g["kres"] for g, x in ev]), bt.bslope(xs, [g["bbres"] for g, x in ev]), bt.bslope(xs, [g["rres"] for g, x in ev])]


def main():
    rows, dropped = load()
    add_resid(rows)
    real = {g["pk"]: g["ump"] for g in rows}
    close = {}
    for line in open(FEAT):
        r = json.loads(line)
        if r.get("tl") is not None and r.get("tot") is not None and r.get("inn", 9) >= 9:
            close[r["pk"]] = r["tot"] - r["tl"]
    quotes = [q for q in pq.read_table(os.path.join(D, "kalshi_k_quotes.parquet")).to_pylist()
              if q["game_pk"] is not None and q["result"] in ("yes", "no") and q["yes_bid_pre"] is not None and q["yes_ask_pre"] is not None]
    out = {"status": "first run; check idx_mean_sd is centred near 0 before reading anything else", "games": len(rows), "dropped_no_statcast_or_short": dropped,
           "primary": {"proxy": PRIMARY[0], "K": PRIMARY[1]}, "stability": {k: stability(rows, k) for k in ("cs_take", "cs_zone", "kres", "bbres")}, "runs": {}}
    for key in ("cs_take", "cs_zone"):
        for K in K_GRID:
            out["runs"]["%s_K%d" % (key, K)] = evaluate(rows, index(rows, real, key, K), close, quotes)
    out["tests_counted_for_multiplicity"] = "8 (proxy, K) runs x every slope, cell contrast and Brier gain inside each run"

    random.seed(170)
    obs = headline(rows, index(rows, real, PRIMARY[0], PRIMARY[1]))
    bys = defaultdict(list)
    for g in rows:
        bys[g["s"]].append(g["pk"])
    sims = []
    for _ in range(REPS):
        a = {}
        for s, pks in bys.items():
            u = [real[p] for p in pks]
            random.shuffle(u)
            a.update(zip(pks, u))
        sims.append(headline(rows, index(rows, a, PRIMARY[0], PRIMARY[1])))
    pl = {}
    for i, nm in enumerate(("G1_cs_take_slope", "kres_slope", "bbres_slope", "rres_slope")):
        v = [s[i] for s in sims]
        m = sum(v) / len(v)
        sd = math.sqrt(sum((x - m) ** 2 for x in v) / (len(v) - 1))
        more = sum(1 for x in v if (x >= obs[i] if obs[i] >= m else x <= obs[i]))
        pl[nm] = {"observed": round(obs[i], 4), "placebo_mean": round(m, 4), "placebo_sd": round(sd, 4), "z_vs_placebo": round((obs[i] - m) / sd, 2), "p_one_sided": round((more + 1) / (REPS + 1), 4)}
    out["placebo_shuffled_umpires_within_season_primary"] = pl
    with open(OUT, "w") as fh:
        json.dump(out, fh, indent=1)
    print(json.dumps({"written": OUT, "games": len(rows), "primary_G1": out["runs"]["%s_K%d" % PRIMARY]["G1_persistence"]}, indent=1))


if __name__ == "__main__":
    main()
