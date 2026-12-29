#!/usr/bin/env python3
"""Sweep 23 / H31: Score Kalshi CLV predictive power on clv_ledger.csv (read-only).
Preregistration: research/market_scout/prereg_2026-12-24_H31_clv_ledger_predictive_power.md
"""
import csv, json, math, random, collections

LEDGER = "research/line_movement/clv/clv_ledger.csv"
OUT_JSON = "research/market_scout/sweep23_H31_results_2026-12-24.json"
N_BOOT = 10000
SEED = 20261224

def parse_float(v):
    if v is None or v == "":
        return None
    try:
        x = float(v)
        return x if math.isfinite(x) else None
    except ValueError:
        return None

def parse_hit(res):
    s = (res or "").strip().lower()
    if s in ("win", "hit", "1", "true", "yes"):
        return 1
    if s in ("loss", "miss", "0", "false", "no"):
        return 0
    return None

def load_unique_closed():
    raw_res_vals = collections.Counter()
    by_key = {}
    with open(LEDGER, newline="") as f:
        for row in csv.DictReader(f):
            if row.get("platform") != "kalshi" or row.get("status") != "closed":
                continue
            raw_res_vals[row.get("result", "")] += 1
            hit = parse_hit(row.get("result"))
            if hit is None:
                continue
            ask = parse_float(row.get("pick_ask"))
            close_p = parse_float(row.get("close_prob"))
            if ask is None or close_p is None or not (0.0 < ask < 1.0):
                continue
            k = (
                row.get("sport", ""),
                row.get("event_key", ""),
                row.get("market_type", ""),
                row.get("stat", ""),
                row.get("line", ""),
                row.get("side", ""),
                row.get("leg_desc", ""),
            )
            pts = row.get("pick_ts") or "9999"
            prev = by_key.get(k)
            if prev is None or pts < prev["pick_ts"]:
                fee = 0.07 * ask * (1.0 - ask)
                cost = ask + fee
                clv_pts = parse_float(row.get("clv_pts"))
                if clv_pts is None:
                    clv_pts = close_p - ask
                clv_mid = parse_float(row.get("clv_mid_pts"))
                by_key[k] = {
                    "pick_ts": pts,
                    "slate_date": row.get("slate_date", ""),
                    "sport": row.get("sport", ""),
                    "market_type": row.get("market_type", ""),
                    "event_key": row.get("event_key") or row.get("slate_date") or "unknown",
                    "side": row.get("side", ""),
                    "ask": ask,
                    "fee": fee,
                    "cost": cost,
                    "close_prob": close_p,
                    "clv_pts": clv_pts,
                    "clv_mid_pts": clv_mid,
                    "adverse_flag": row.get("adverse_flag", ""),
                    "steam_flag": row.get("steam_flag", ""),
                    "hit": hit,
                    "gap": hit - ask,
                    "roi": (hit / cost) - 1.0,
                    "ev_1c": hit - cost,
                }
    return list(by_key.values()), dict(raw_res_vals)

def cluster_boot_mean(rows, field, rng):
    if not rows:
        return None
    clusters = collections.defaultdict(list)
    for r in rows:
        clusters[r["event_key"]].append(r[field])
    keys = list(clusters.keys())
    k_n = len(keys)
    # Precompute cluster sums & counts
    csum = [sum(clusters[k]) for k in keys]
    ccnt = [len(clusters[k]) for k in keys]
    obs = sum(csum) / sum(ccnt)
    boots = []
    for _ in range(N_BOOT):
        s = 0.0
        c = 0
        for _j in range(k_n):
            idx = rng.randrange(k_n)
            s += csum[idx]
            c += ccnt[idx]
        boots.append(s / c)
    boots.sort()
    lo = boots[int(0.025 * N_BOOT)]
    hi = boots[int(0.975 * N_BOOT)]
    # Two-sided bootstrap p-value vs 0
    le0 = sum(1 for x in boots if x <= 0.0) / N_BOOT
    ge0 = sum(1 for x in boots if x >= 0.0) / N_BOOT
    p = min(1.0, 2.0 * min(le0, ge0))
    return {"mean": round(obs, 5), "ci95": [round(lo, 5), round(hi, 5)], "p": round(p, 4)}

def cluster_boot_diff(rows_a, rows_b, field, rng):
    if not rows_a or not rows_b:
        return None
    ca = collections.defaultdict(list)
    cb = collections.defaultdict(list)
    for r in rows_a:
        ca[r["event_key"]].append(r[field])
    for r in rows_b:
        cb[r["event_key"]].append(r[field])
    keys = sorted(set(ca.keys()) | set(cb.keys()))
    k_n = len(keys)
    sa = [sum(ca[k]) for k in keys]
    na = [len(ca[k]) for k in keys]
    sb = [sum(cb[k]) for k in keys]
    nb = [len(cb[k]) for k in keys]
    obs = (sum(sa) / sum(na)) - (sum(sb) / sum(nb))
    boots = []
    for _ in range(N_BOOT):
        a_s = a_n = b_s = b_n = 0
        for _j in range(k_n):
            idx = rng.randrange(k_n)
            a_s += sa[idx]; a_n += na[idx]
            b_s += sb[idx]; b_n += nb[idx]
        if a_n > 0 and b_n > 0:
            boots.append((a_s / a_n) - (b_s / b_n))
    boots.sort()
    m = len(boots)
    lo = boots[int(0.025 * m)]
    hi = boots[int(0.975 * m)]
    le0 = sum(1 for x in boots if x <= 0.0) / m
    ge0 = sum(1 for x in boots if x >= 0.0) / m
    p = min(1.0, 2.0 * min(le0, ge0))
    return {"diff": round(obs, 5), "ci95": [round(lo, 5), round(hi, 5)], "p": round(p, 4), "n_a": len(rows_a), "n_b": len(rows_b)}

def cluster_boot_ols(rows, x_field, y_field, rng):
    if len(rows) < 10:
        return None
    clusters = collections.defaultdict(list)
    for r in rows:
        clusters[r["event_key"]].append((r[x_field], r[y_field]))
    keys = list(clusters.keys())
    k_n = len(keys)
    # Precompute cluster sufficient stats: n, sx, sy, sxx, sxy
    stats = []
    for k in keys:
        pts = clusters[k]
        n = len(pts)
        sx = sum(p[0] for p in pts)
        sy = sum(p[1] for p in pts)
        sxx = sum(p[0]*p[0] for p in pts)
        sxy = sum(p[0]*p[1] for p in pts)
        stats.append((n, sx, sy, sxx, sxy))
    def calc(indices):
        n = sx = sy = sxx = sxy = 0.0
        for idx in indices:
            cn, csx, csy, csxx, csxy = stats[idx]
            n += cn; sx += csx; sy += csy; sxx += csxx; sxy += csxy
        denom = n * sxx - sx * sx
        if abs(denom) < 1e-12:
            return None
        return (n * sxy - sx * sy) / denom
    obs = calc(range(k_n))
    boots = []
    for _ in range(N_BOOT):
        b = calc([rng.randrange(k_n) for _j in range(k_n)])
        if b is not None:
            boots.append(b)
    boots.sort()
    m = len(boots)
    lo = boots[int(0.025 * m)]
    hi = boots[int(0.975 * m)]
    le0 = sum(1 for x in boots if x <= 0.0) / m
    ge0 = sum(1 for x in boots if x >= 0.0) / m
    p = min(1.0, 2.0 * min(le0, ge0))
    return {"slope": round(obs, 4), "ci95": [round(lo, 4), round(hi, 4)], "p": round(p, 4), "n": len(rows), "events": k_n}

def summarize(rows, rng):
    if not rows:
        return {"n": 0, "events": 0}
    ev = len({r["event_key"] for r in rows})
    return {
        "n": len(rows),
        "events": ev,
        "hit_rate": round(sum(r["hit"] for r in rows) / len(rows), 5),
        "mean_ask": round(sum(r["ask"] for r in rows) / len(rows), 5),
        "mean_fee": round(sum(r["fee"] for r in rows) / len(rows), 5),
        "gap_hit_minus_ask": cluster_boot_mean(rows, "gap", rng),
        "roi_net_after_fee": cluster_boot_mean(rows, "roi", rng),
        "ev_1c_net_after_fee": cluster_boot_mean(rows, "ev_1c", rng),
    }

def evaluate_slice(rows, rng):
    out = {"overall": summarize(rows, rng)}
    # H31a: paid CLV > 0 vs <= 0
    pos = [r for r in rows if r["clv_pts"] > 0]
    neg = [r for r in rows if r["clv_pts"] <= 0]
    out["H31a_paid_clv"] = {
        "clv_pts_gt_0": summarize(pos, rng),
        "clv_pts_le_0": summarize(neg, rng),
        "diff_gap": cluster_boot_diff(pos, neg, "gap", rng),
        "diff_roi": cluster_boot_diff(pos, neg, "roi", rng),
        "ols_gap_on_clv_pts": cluster_boot_ols(rows, "clv_pts", "gap", rng),
    }
    # H31b: spread-neutral clv_mid_pts
    mrows = [r for r in rows if r["clv_mid_pts"] is not None]
    b_le_m2 = [r for r in mrows if r["clv_mid_pts"] <= -0.02]
    b_m2_0 = [r for r in mrows if -0.02 < r["clv_mid_pts"] < 0.0]
    b_0_p2 = [r for r in mrows if 0.0 <= r["clv_mid_pts"] < 0.02]
    b_ge_p2 = [r for r in mrows if r["clv_mid_pts"] >= 0.02]
    out["H31b_mid_clv"] = {
        "n_with_mid": len(mrows),
        "le_-2pp": summarize(b_le_m2, rng),
        "(-2pp,0)": summarize(b_m2_0, rng),
        "[0,+2pp)": summarize(b_0_p2, rng),
        "ge_+2pp": summarize(b_ge_p2, rng),
        "diff_ge_p2_vs_le_m2_gap": cluster_boot_diff(b_ge_p2, b_le_m2, "gap", rng),
        "diff_ge_p2_vs_le_m2_roi": cluster_boot_diff(b_ge_p2, b_le_m2, "roi", rng),
        "ols_gap_on_clv_mid": cluster_boot_ols(mrows, "clv_mid_pts", "gap", rng),
    }
    # H31c: sport & market_type subgroups
    sub = {}
    for label, pred in [
        ("sport_nba", lambda r: r["sport"] == "nba"),
        ("sport_nhl", lambda r: r["sport"] == "nhl"),
        ("sport_ncaab", lambda r: r["sport"] == "ncaab"),
        ("mtype_player_prop", lambda r: r["market_type"] == "player_prop"),
        ("mtype_game_line", lambda r: r["market_type"] in ("spread", "total", "moneyline")),
    ]:
        sr = [r for r in rows if pred(r)]
        sub[label] = {
            "all": summarize(sr, rng),
            "clv_pts_gt_0": summarize([r for r in sr if r["clv_pts"] > 0], rng),
            "clv_mid_ge_p2": summarize([r for r in sr if r["clv_mid_pts"] is not None and r["clv_mid_pts"] >= 0.02], rng),
        }
    out["H31c_subgroups"] = sub
    # H31d: adverse move veto
    adv_flag = [r for r in rows if str(r["adverse_flag"]).strip().lower() in ("1", "true", "yes")]
    clv_le_m3 = [r for r in rows if r["clv_pts"] <= -0.03]
    out["H31d_adverse"] = {
        "adverse_flag": summarize(adv_flag, rng),
        "clv_pts_le_-3pp": summarize(clv_le_m3, rng),
        "clv_mid_le_-2pp": out["H31b_mid_clv"]["le_-2pp"],
    }
    return out

def main():
    rng = random.Random(SEED)
    rows, raw_res = load_unique_closed()
    post_dec8 = [r for r in rows if r["slate_date"] >= "2026-12-09"]
    res = {
        "raw_result_counts_closed_kalshi": raw_res,
        "full_sample": evaluate_slice(rows, rng),
        "post_dec8_oos": evaluate_slice(post_dec8, rng),
    }
    with open(OUT_JSON, "w") as f:
        json.dump(res, f, indent=2)
    # Print concise summary
    print("RAW result counts:", raw_res)
    for name in ("full_sample", "post_dec8_oos"):
        s = res[name]
        print(f"\n=== {name} (n={s['overall']['n']}, events={s['overall']['events']}) ===")
        ov = s["overall"]
        print(f"  Overall: hit={ov['hit_rate']:.4f} ask={ov['mean_ask']:.4f} gap={ov['gap_hit_minus_ask']['mean']:+.4f} {ov['gap_hit_minus_ask']['ci95']} | ROI={ov['roi_net_after_fee']['mean']:+.4f} {ov['roi_net_after_fee']['ci95']}")
        h1 = s["H31a_paid_clv"]
        for k in ("clv_pts_gt_0", "clv_pts_le_0"):
            d = h1[k]
            if d["n"]:
                print(f"  H31a {k}: n={d['n']} ev={d['events']} gap={d['gap_hit_minus_ask']['mean']:+.4f} {d['gap_hit_minus_ask']['ci95']} | ROI={d['roi_net_after_fee']['mean']:+.4f} {d['roi_net_after_fee']['ci95']}")
        print("  H31a diff_gap:", h1["diff_gap"], "OLS:", h1["ols_gap_on_clv_pts"])
        h2 = s["H31b_mid_clv"]
        for k in ("le_-2pp", "(-2pp,0)", "[0,+2pp)", "ge_+2pp"):
            d = h2[k]
            if d["n"]:
                print(f"  H31b {k}: n={d['n']} ev={d['events']} gap={d['gap_hit_minus_ask']['mean']:+.4f} {d['gap_hit_minus_ask']['ci95']} | ROI={d['roi_net_after_fee']['mean']:+.4f} {d['roi_net_after_fee']['ci95']}")
        print("  H31b diff_gap(+2 vs -2):", h2["diff_ge_p2_vs_le_m2_gap"], "OLS:", h2["ols_gap_on_clv_mid"])
        for sg, sv in s["H31c_subgroups"].items():
            d1 = sv["clv_pts_gt_0"]
            d2 = sv["clv_mid_ge_p2"]
            s1 = f"n={d1['n']} ROI={d1['roi_net_after_fee']['mean']:+.4f} {d1['roi_net_after_fee']['ci95']}" if d1["n"] else "n=0"
            s2 = f"n={d2['n']} ROI={d2['roi_net_after_fee']['mean']:+.4f} {d2['roi_net_after_fee']['ci95']}" if d2["n"] else "n=0"
            print(f"  H31c {sg}: clv>0 ({s1}) | mid>=+2 ({s2})")
        h4 = s["H31d_adverse"]
        for k in ("adverse_flag", "clv_pts_le_-3pp"):
            d = h4[k]
            if d["n"]:
                print(f"  H31d {k}: n={d['n']} ev={d['events']} gap={d['gap_hit_minus_ask']['mean']:+.4f} {d['gap_hit_minus_ask']['ci95']} | ROI={d['roi_net_after_fee']['mean']:+.4f} {d['roi_net_after_fee']['ci95']}")

if __name__ == "__main__":
    main()
