#!/usr/bin/env python3
"""CLA-917 prototype: rink residual shadow feed and reopen-gate monitor (NHL-03).

RESEARCH / SHADOW ONLY. NOT EXECUTED in the worker runner (python3 is refused there).
The jq passes described in README.md are the reference results. Run `--selftest`
in a normal shell before relying on this port.

Never opens a database. Reads JSONL only. Writes JSONL only. Applies nothing to a price.

Input rows (one per finished skater-game), same shape as sk917.jsonl:
  {"d": "2026-12-26", "g": "2026020611", "H": "SJS", "A": "VGK", "hm": true,
   "pid": "8476885", "y": 1, "m": 1.3004, "pre": true}
    d   game date (local)          g   league game id
    H/A home / away team code      hm  skater is on the home team
    y   realized shots on goal     m   production forecast mean
    pre forecast stamped before puck drop

Usage:
  python3 cla917_rink_residual_shadow.py --panel sk917.jsonl --slate slate.jsonl \
      --slate-date 2026-12-27 --out shadow.jsonl
  python3 cla917_rink_residual_shadow.py --panel sk917.jsonl --monitor --cutoff 2026-12-27
  python3 cla917_rink_residual_shadow.py --selftest

A slate row is {"game_id": ..., "home": ..., "away": ..., "neutral_site": false}.
"""
import argparse
import json
import math
import sys
from collections import defaultdict

SCHEMA = "cla917.nhl03.resid.v1"
K_SHOTS = 10000.0          # shrinkage in expected shots; 1 / tau^2 with tau = 1%
BUCKET_CUT = 0.005
HOLDOUT_START = "2026-12-27"   # results from this date on are sealed for research
NEUTRAL_IDS = {"2026020182", "2026020309", "2026020321", "2026020560", "2026020577"}

# Reopen gate (report section 6.4). All four must hold.
G1_MIN_TAU = 0.020
G1_MAX_P = 0.01
G2_MIN_CORR_DD = 0.35
G3_MIN_PERSIST = 0.40


def read_jsonl(path):
    with open(path, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                yield json.loads(line)


def load_panel(path, cutoff, allow_sealed=False):
    """Rows strictly before `cutoff`, neutral sites removed."""
    if cutoff > HOLDOUT_START and not allow_sealed:
        # A slate dated after the seal may still be scored from data before the seal.
        cutoff_used = HOLDOUT_START
    else:
        cutoff_used = cutoff
    rows = [r for r in read_jsonl(path)
            if r["d"] < cutoff_used and str(r["g"]) not in NEUTRAL_IDS]
    return rows, cutoff_used


def sums(rows, keyfn):
    out = defaultdict(lambda: [0.0, 0.0, set()])
    for r in rows:
        k = keyfn(r)
        if k is None:
            continue
        s = out[k]
        s[0] += r["y"]
        s[1] += r["m"]
        s[2].add(r["g"])
    return out


def phi(sy, sm, rho, k=K_SHOTS):
    if sm <= 0:
        return 0.0
    return (sy - rho * sm) / (rho * sm + k)


def bucket(x):
    if x >= BUCKET_CUT:
        return "hi"
    if x <= -BUCKET_CUT:
        return "lo"
    return "mid"


def shadow_rows(rows, slate, slate_date, cutoff_used):
    """One row per slate game. Uses only rows already filtered to dates before the cutoff."""
    if any(r["d"] >= slate_date for r in rows):
        raise ValueError("leak guard: panel holds rows on or after the slate date")
    ly = sum(r["y"] for r in rows)
    lm = sum(r["m"] for r in rows)
    rho = ly / lm if lm > 0 else 1.0
    s_all = sums(rows, lambda r: r["H"])
    s_vis = sums(rows, lambda r: r["H"] if not r["hm"] else None)
    last = max((r["d"] for r in rows), default=None)
    for g in slate:
        neutral = bool(g.get("neutral_site")) or str(g["game_id"]) in NEUTRAL_IDS
        a = s_all.get(g["home"], [0.0, 0.0, set()])
        v = s_vis.get(g["home"], [0.0, 0.0, set()])
        pa = None if neutral else round(phi(a[0], a[1], rho), 6)
        pv = None if neutral else round(phi(v[0], v[1], rho), 6)
        yield {
            "schema": SCHEMA,
            "slate_date": slate_date,
            "game_id": str(g["game_id"]),
            "home": g["home"],
            "away": g["away"],
            "neutral_site": neutral,
            "asof_cutoff": last,
            "cutoff_used": cutoff_used,
            "league_ratio": round(rho, 6),
            "n_games_rink": len(a[2]),
            "phi_all_k10000": pa,
            "phi_vis_k10000": pv,
            "bucket": None if pa is None else bucket(pa),
            "applied": False,
        }


# ---------- monitor ----------

def game_sides(rows):
    agg = {}
    for r in rows:
        k = (r["g"], r["hm"])
        s = agg.setdefault(k, {"g": r["g"], "d": r["d"], "H": r["H"], "A": r["A"],
                               "hm": r["hm"], "Y": 0.0, "M": 0.0})
        s["Y"] += r["y"]
        s["M"] += r["m"]
    return list(agg.values())


def ratio(rows, pred):
    y = sum(r["y"] for r in rows if pred(r))
    m = sum(r["m"] for r in rows if pred(r))
    return y / m if m > 0 else 1.0


def cluster_est(units):
    """units: list of (R, M) per game, R already centred on the league ratio."""
    g = len(units)
    sm = sum(u[1] for u in units)
    if g < 2 or sm <= 0:
        return None
    dl = sum(u[0] for u in units) / sm
    v = sum((u[0] - dl * u[1]) ** 2 for u in units) / sm ** 2 * g / (g - 1)
    return dl, v


def pearson(a, b):
    n = len(a)
    if n < 3:
        return None
    ma, mb = sum(a) / n, sum(b) / n
    sab = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    saa = sum((x - ma) ** 2 for x in a)
    sbb = sum((y - mb) ** 2 for y in b)
    if saa <= 0 or sbb <= 0:
        return None
    return sab / math.sqrt(saa * sbb)


def chi2_sf(x, df):
    """Upper tail of chi-square by the Wilson-Hilferty normal approximation."""
    if df <= 0:
        return None
    z = ((x / df) ** (1.0 / 3.0) - (1 - 2.0 / (9 * df))) / math.sqrt(2.0 / (9 * df))
    return 0.5 * math.erfc(z / math.sqrt(2.0))


def excess_table(gs, rh, rr):
    """Per team: a1 visitors at its rink, a2 hosts when it visits, h own at home, r own on road."""
    teams = sorted({s["H"] for s in gs})
    out = {}
    for t in teams:
        def ex(sel, rho):
            y = sum(s["Y"] for s in gs if sel(s))
            m = sum(s["M"] for s in gs if sel(s))
            return None if m <= 0 else y / m - rho
        a1 = ex(lambda s: s["H"] == t and not s["hm"], rr)
        a2 = ex(lambda s: s["A"] == t and s["hm"], rh)
        h = ex(lambda s: s["H"] == t and s["hm"], rh)
        r = ex(lambda s: s["A"] == t and not s["hm"], rr)
        if None in (a1, a2, h, r):
            continue
        out[t] = {"a1": a1, "a2": a2, "h": h, "r": r,
                  "ddv": a1 - a2, "ddh": h - r, "e": (a1 - a2 + h - r) / 2}
    return out


def monitor(rows, split_date=None):
    rh = ratio(rows, lambda r: r["hm"])
    rr = ratio(rows, lambda r: not r["hm"])
    gs = game_sides(rows)
    # G1: both benches pooled per game at the rink
    per_game = defaultdict(lambda: [0.0, 0.0, None])
    for s in gs:
        rho = rh if s["hm"] else rr
        u = per_game[s["g"]]
        u[0] += s["Y"] - rho * s["M"]
        u[1] += s["M"]
        u[2] = s["H"]
    by_rink = defaultdict(list)
    for u in per_game.values():
        by_rink[u[2]].append((u[0], u[1]))
    est = [e for e in (cluster_est(v) for v in by_rink.values()) if e]
    n = len(est)
    mean_dl = sum(e[0] for e in est) / n
    var_raw = sum((e[0] - mean_dl) ** 2 for e in est) / (n - 1)
    mean_v = sum(e[1] for e in est) / n
    tau2 = var_raw - mean_v
    chi2 = sum((e[0] - mean_dl) ** 2 / e[1] for e in est if e[1] > 0)
    p_chi = chi2_sf(chi2, n - 1)
    # G2: shared-recorder correlation
    tab = excess_table(gs, rh, rr)
    keys = sorted(tab)
    corr_bench = pearson([tab[k]["a1"] for k in keys], [tab[k]["h"] for k in keys])
    corr_dd = pearson([tab[k]["ddv"] for k in keys], [tab[k]["ddh"] for k in keys])
    # G3: split persistence of the shared estimate
    persist = None
    if split_date is None:
        dates = sorted({s["d"] for s in gs})
        split_date = dates[len(dates) // 2] if dates else None
    if split_date:
        t1 = excess_table([s for s in gs if s["d"] < split_date], rh, rr)
        t2 = excess_table([s for s in gs if s["d"] >= split_date], rh, rr)
        both = sorted(set(t1) & set(t2))
        persist = pearson([t1[k]["e"] for k in both], [t2[k]["e"] for k in both])
    tau = math.sqrt(tau2) if tau2 > 0 else 0.0
    g1 = tau >= G1_MIN_TAU and p_chi is not None and p_chi < G1_MAX_P
    g2 = corr_dd is not None and corr_dd >= G2_MIN_CORR_DD
    g3 = persist is not None and persist >= G3_MIN_PERSIST
    return {
        "schema": SCHEMA, "kind": "league",
        "n_rinks": n, "n_games": len(per_game),
        "sd_raw": round(math.sqrt(var_raw), 5), "sampling_sd": round(math.sqrt(mean_v), 5),
        "tau_all": round(tau, 5), "chi2_all": round(chi2, 2), "df": n - 1,
        "p_chi2": None if p_chi is None else round(p_chi, 4),
        "corr_bench": None if corr_bench is None else round(corr_bench, 3),
        "corr_dd": None if corr_dd is None else round(corr_dd, 3),
        "persist_split": None if persist is None else round(persist, 3),
        "split_date": split_date,
        "G1": g1, "G2": g2, "G3": g3, "G4": False,   # G4 (a listed SOG or saves market) is set by hand
        "gate_status": "REOPEN_REVIEW" if (g1 and g2 and g3) else "CLOSED",
        "applied": False,
    }


# ---------- selftest ----------

def _selftest():
    rows = []
    teams = ["AAA", "BBB", "CCC", "DDD"]
    gid = 0
    for rnd in range(6):
        for i, h in enumerate(teams):
            a = teams[(i + 1 + rnd) % 4]
            if a == h:
                continue
            gid += 1
            d = "2026-11-%02d" % (1 + rnd * 4 + i)
            for hm in (True, False):
                for p in range(3):
                    # rink AAA records 20% more for both benches
                    y = 2 + (1 if (h == "AAA" and p == 0) else 0)
                    rows.append({"d": d, "g": str(gid), "H": h, "A": a, "hm": hm,
                                 "pid": "%s%d%d" % (h if hm else a, p, gid), "y": y, "m": 2.0,
                                 "pre": True})
    slate = [{"game_id": "9001", "home": "AAA", "away": "BBB"},
             {"game_id": "9002", "home": "CCC", "away": "DDD"},
             {"game_id": "9003", "home": "BBB", "away": "AAA", "neutral_site": True}]
    out = list(shadow_rows(rows, slate, "2026-12-01", "2026-12-01"))
    assert out[0]["phi_all_k10000"] > 0 > out[1]["phi_all_k10000"], out
    assert out[2]["phi_all_k10000"] is None and out[2]["bucket"] is None
    assert all(o["applied"] is False for o in out)
    try:
        list(shadow_rows(rows, slate, "2026-11-10", "2026-11-10"))
    except ValueError:
        pass
    else:
        raise AssertionError("leak guard did not fire")
    m = monitor(rows)
    assert m["gate_status"] in ("CLOSED", "REOPEN_REVIEW")
    assert m["corr_bench"] is None or m["corr_bench"] > 0   # both benches inflated at AAA
    assert abs(chi2_sf(44.99, 31) - 0.05) < 0.01
    print("selftest ok")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--panel")
    ap.add_argument("--slate")
    ap.add_argument("--slate-date")
    ap.add_argument("--out")
    ap.add_argument("--monitor", action="store_true")
    ap.add_argument("--cutoff")
    ap.add_argument("--split-date")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        _selftest()
        return 0
    if not a.panel:
        ap.error("--panel is required")
    if a.monitor:
        rows, used = load_panel(a.panel, a.cutoff or HOLDOUT_START)
        res = monitor(rows, a.split_date)
        res["cutoff_used"] = used
        print(json.dumps(res))
        return 0
    if not (a.slate and a.slate_date and a.out):
        ap.error("--slate, --slate-date and --out are required for the shadow feed")
    rows, used = load_panel(a.panel, a.slate_date)
    slate = list(read_jsonl(a.slate))
    with open(a.out, "w", encoding="utf-8") as fh:
        for row in shadow_rows(rows, slate, a.slate_date, used):
            fh.write(json.dumps(row) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
