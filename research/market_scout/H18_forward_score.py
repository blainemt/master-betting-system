#!/usr/bin/env python3
"""H18 Forward Scoring: floor-test grid tickets, realized hits vs ask-product and calibrated model joint.
Prereg: research/market_scout/prereg_2026-12-03_H18_grid_maker_markup_forward.md (incl. Addendum 1).
Read-only on data/real_kalshi_combos.jsonl + public Kalshi GET /trade-api/v2/markets/{ticker}.
"""
import json, math, os, random, statistics, sys, time, urllib.request, urllib.error
from collections import defaultdict

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
COMBOS_PATH = os.path.join(ROOT, "data", "real_kalshi_combos.jsonl")
OUT_JSON = os.path.join(ROOT, "research", "market_scout", "H18_forward_results_2026-12-23.json")

def get_num(r, keys):
    for k in keys:
        v = r.get(k)
        if v is not None and v != "":
            try:
                f = float(v)
                if math.isfinite(f):
                    return f, k
            except (TypeError, ValueError):
                pass
    return None, None

def fetch_market(ticker):
    url = f"https://api.elections.kalshi.com/trade-api/v2/markets/{ticker}"
    req = urllib.request.Request(url, headers={"User-Agent": "kalshi-market-scout/1.0"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                return data.get("market", {})
        except urllib.error.HTTPError as e:
            if e.code == 429:
                time.sleep(1.5 * (attempt + 1))
                continue
            return {"_error": f"HTTP {e.code}"}
        except Exception as e:
            if attempt < 2:
                time.sleep(1.0)
                continue
            return {"_error": str(e)}
    return {"_error": "retries_exhausted"}

def poisson_binomial_pmf(probs):
    """Exact Poisson-binomial PMF via DP."""
    dp = [1.0]
    for p in probs:
        p = max(0.0, min(1.0, float(p)))
        ndp = [0.0] * (len(dp) + 1)
        q = 1.0 - p
        for k, v in enumerate(dp):
            ndp[k] += v * q
            ndp[k + 1] += v * p
        dp = ndp
    return dp

def pb_tails(probs, obs_hits):
    if not probs:
        return {"n": 0, "expected": 0.0, "p_ge": None, "p_le": None, "p_zero": None}
    pmf = poisson_binomial_pmf(probs)
    p_ge = sum(pmf[k] for k in range(obs_hits, len(pmf)))
    p_le = sum(pmf[k] for k in range(0, min(obs_hits + 1, len(pmf))))
    return {
        "n": len(probs),
        "expected": sum(probs),
        "p_ge": p_ge,
        "p_le": p_le,
        "p_zero": pmf[0],
    }

def slate_bootstrap_roi(tickets, reps=2000, seed=20261218):
    by_slate = defaultdict(list)
    for t in tickets:
        by_slate[t["slate_date"]].append(t)
    slates = sorted(by_slate.keys())
    if not slates:
        return {"ci95_slate": None, "ci95_iid": None, "n_slates": 0}
    rng = random.Random(seed)
    slate_rois = []
    for _ in range(reps):
        chosen = [rng.choice(slates) for _ in range(len(slates))]
        cost = 0.0
        won = 0.0
        for s in chosen:
            for t in by_slate[s]:
                cost += t["stake_allin"]
                won += t["payout_won"]
        slate_rois.append((won - cost) / cost if cost > 0 else 0.0)
    slate_rois.sort()
    iid_rois = []
    n = len(tickets)
    for _ in range(reps):
        cost = 0.0
        won = 0.0
        for _ in range(n):
            t = tickets[rng.randrange(n)]
            cost += t["stake_allin"]
            won += t["payout_won"]
        iid_rois.append((won - cost) / cost if cost > 0 else 0.0)
    iid_rois.sort()
    lo_i = int(0.025 * reps)
    hi_i = int(0.975 * reps) - 1
    return {
        "n_slates": len(slates),
        "ci95_slate": [slate_rois[lo_i], slate_rois[hi_i]],
        "ci95_iid": [iid_rois[lo_i], iid_rois[hi_i]],
    }

def summarize_group(tickets, do_boot=False):
    n = len(tickets)
    if n == 0:
        return {"n": 0}
    cost = sum(t["stake_allin"] for t in tickets)
    won = sum(t["payout_won"] for t in tickets)
    roi = (won - cost) / cost if cost > 0 else 0.0
    hits = sum(1 for t in tickets if t["is_win"])
    scalars = sum(1 for t in tickets if t["result"] == "scalar")
    unsettled = sum(1 for t in tickets if t["result"] not in ("yes", "no", "scalar"))
    ask_probs = [t["ask_joint"] for t in tickets if t["ask_joint"] is not None]
    cal_probs = [t["cal_joint"] for t in tickets if t["cal_joint"] is not None]
    paid_probs = [t["price_paid"] for t in tickets if t["price_paid"] is not None]
    markups = [t["maker_markup"] for t in tickets if t["maker_markup"] is not None]
    f2fs = [t["fill_to_fair"] for t in tickets if t["fill_to_fair"] is not None]
    cal_over_ask = [t["cal_joint"] / t["ask_joint"] for t in tickets if t["cal_joint"] is not None and t["ask_joint"] and t["ask_joint"] > 0]
    cal_clears_paid = sum(1 for t in tickets if t["cal_joint"] is not None and t["price_paid"] is not None and t["cal_joint"] > t["price_paid"])
    out = {
        "n": n,
        "slates": sorted(set(t["slate_date"] for t in tickets)),
        "stake_allin": round(cost, 4),
        "payout_won": round(won, 4),
        "net_pnl": round(won - cost, 4),
        "roi": round(roi, 6),
        "hits": hits,
        "scalars": scalars,
        "unsettled": unsettled,
        "pb_ask": pb_tails(ask_probs, hits),
        "pb_cal": pb_tails(cal_probs, hits),
        "pb_paid": pb_tails(paid_probs, hits),
        "median_maker_markup": round(statistics.median(markups), 4) if markups else None,
        "median_fill_to_fair": round(statistics.median(f2fs), 4) if f2fs else None,
        "median_cal_over_ask": round(statistics.median(cal_over_ask), 4) if cal_over_ask else None,
        "cal_clears_paid_n": cal_clears_paid,
        "cal_present_n": len(cal_probs),
    }
    if do_boot:
        out["bootstrap"] = slate_bootstrap_roi(tickets)
    return out

def main():
    buckets = {
        "insample_dec03": [],
        "confirmatory_dec04_17": [],
        "postwindow_dec18_22": [],
    }
    excluded = defaultdict(lambda: {"paper": 0, "unfilled": 0, "dup_order_id": 0, "no_mve": 0})
    seen_orders = set()

    with open(COMBOS_PATH) as f:
        for idx, line in enumerate(f, 1):
            r = json.loads(line)
            if r.get("model_floor") is None:
                continue
            d = str(r.get("slate_date") or "")
            if d == "2026-12-03":
                bname = "insample_dec03"
            elif "2026-12-04" <= d <= "2026-12-17":
                bname = "confirmatory_dec04_17"
            elif "2026-12-18" <= d <= "2026-12-22":
                bname = "postwindow_dec18_22"
            else:
                continue

            if r.get("paper") is True:
                excluded[bname]["paper"] += 1
                continue
            contracts, _ = get_num(r, ["contracts", "filled_contracts", "count"])
            if r.get("placed") is not True or not contracts or contracts <= 0:
                excluded[bname]["unfilled"] += 1
                continue
            oid = r.get("order_id") or (r.get("order_ids")[0] if isinstance(r.get("order_ids"), list) and r.get("order_ids") else None)
            if oid:
                if oid in seen_orders:
                    excluded[bname]["dup_order_id"] += 1
                    continue
                seen_orders.add(oid)
            mve = r.get("mve") or r.get("ticker") or r.get("market_ticker")
            if not mve:
                excluded[bname]["no_mve"] += 1
                continue

            stake, stake_k = get_num(r, ["actual_allin_cost", "stake_allin", "allin", "cost_dollars"])
            if stake is None:
                c_val, _ = get_num(r, ["cost"])
                f_val, _ = get_num(r, ["fee"])
                if c_val is not None:
                    stake = c_val + (f_val or 0.0)
                    stake_k = "cost+fee"
            payout, payout_k = get_num(r, ["payout_if_win", "payout_dollars", "payout", "contracts"])
            price_paid = (stake / payout) if (stake is not None and payout and payout > 0) else None

            ask_joint, ask_k = get_num(r, ["ask_joint"])
            if ask_joint is None:
                pm, pm_k = get_num(r, ["posted_mult"])
                if pm and pm > 0:
                    ask_joint = 1.0 / pm
                    ask_k = f"1/{pm_k}"
            cal_joint, cal_k = get_num(r, ["cal_joint", "cal_joint_p", "cal_hit_prob", "model_joint", "model_joint_p", "model_hit_prob", "adj_model_joint"])

            buckets[bname].append({
                "row": idx,
                "slate_date": d,
                "tag": r.get("tag") or r.get("ticket_id") or r.get("label") or f"row{idx}",
                "order_id": oid,
                "mve": mve,
                "model_floor": float(r["model_floor"]),
                "model_floor_source": r.get("model_floor_source"),
                "target_multiple": r.get("target_multiple"),
                "n_legs": r.get("n_legs") or (len(r["legs"]) if isinstance(r.get("legs"), list) else None),
                "contracts": contracts,
                "stake_allin": stake,
                "stake_key": stake_k,
                "payout_if_win": payout,
                "price_paid": price_paid,
                "ask_joint": ask_joint,
                "ask_key": ask_k,
                "cal_joint": cal_joint,
                "cal_key": cal_k,
                "maker_markup": (price_paid / ask_joint) if (price_paid and ask_joint and ask_joint > 0) else None,
                "fill_to_fair": (ask_joint / price_paid) if (price_paid and ask_joint and price_paid > 0) else None,
            })

    # Fetch settlements from Kalshi public API
    all_mves = sorted(set(t["mve"] for b in buckets.values() for t in b))
    print(f"Fetching {len(all_mves)} unique combo settlements from Kalshi public API...", flush=True)
    m_cache = {}
    for i, mve in enumerate(all_mves):
        m = fetch_market(mve)
        m_cache[mve] = {
            "status": m.get("status"),
            "result": m.get("result"),
            "settlement_value_dollars": m.get("settlement_value_dollars"),
            "error": m.get("_error"),
        }
        if (i + 1) % 25 == 0:
            time.sleep(0.3)

    for bname, tlist in buckets.items():
        for t in tlist:
            info = m_cache[t["mve"]]
            res = (info.get("result") or "").lower()
            t["api_status"] = info.get("status")
            t["result"] = res
            t["api_error"] = info.get("error")
            sv = info.get("settlement_value_dollars")
            t["settlement_value_dollars"] = float(sv) if sv is not None else None
            if res == "yes":
                t["payout_won"] = t["payout_if_win"]
                t["is_win"] = True
            elif res == "scalar" and t["settlement_value_dollars"] is not None:
                t["payout_won"] = t["contracts"] * t["settlement_value_dollars"]
                t["is_win"] = t["settlement_value_dollars"] > 0
            else:
                t["payout_won"] = 0.0
                t["is_win"] = False

    # Compute summaries & slices
    conf = buckets["confirmatory_dec04_17"]
    conf_sum = summarize_group(conf, do_boot=True)

    # Confidence bar per prereg
    conf_level = "low"
    if conf_sum["n"] >= 200 and conf_sum["bootstrap"]["ci95_slate"][0] > 0:
        conf_level = "high"
    elif conf_sum["n"] >= 150 and conf_sum["pb_ask"]["p_ge"] is not None and conf_sum["pb_ask"]["p_ge"] < 0.05:
        conf_level = "medium"

    def floor_bucket(t):
        mf = t["model_floor"]
        if t.get("model_floor_source") == "realized_min":
            return "realized_min(Dec16-17)"
        for b in (0.70, 0.75, 0.80, 0.85):
            if abs(mf - b) < 0.005:
                return f"{int(round(b*100))}%"
        return f"other({mf:.2f})"

    def mult_bucket(t):
        tm = t.get("target_multiple")
        if tm is None:
            return "none"
        tm = float(tm)
        for b in (50, 100, 250, 500, 750, 1000):
            if abs(tm - b) < 1e-6:
                return f"{b}x"
        return f"other({tm:g}x)"

    by_floor = defaultdict(list)
    by_mult = defaultdict(list)
    by_slate = defaultdict(list)
    for t in conf:
        by_floor[floor_bucket(t)].append(t)
        by_mult[mult_bucket(t)].append(t)
        by_slate[t["slate_date"]].append(t)

    # Also check strict grid subset (only explicit 70/75/80/85% floors, Dec 4 & Dec 8)
    strict_grid = [t for t in conf if t.get("model_floor_source") != "realized_min"]

    output = {
        "scored_at_pt": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "prereg": "research/market_scout/prereg_2026-12-03_H18_grid_maker_markup_forward.md",
        "excluded_counts": dict(excluded),
        "confirmatory_dec04_17": {
            "summary": conf_sum,
            "confidence": conf_level,
            "by_slate": {k: summarize_group(v) for k, v in sorted(by_slate.items())},
            "by_model_floor": {k: summarize_group(v) for k, v in sorted(by_floor.items())},
            "by_target_multiple": {k: summarize_group(v) for k, v in sorted(by_mult.items())},
            "strict_grid_floors_only": summarize_group(strict_grid, do_boot=True),
        },
        "insample_dec03": summarize_group(buckets["insample_dec03"]),
        "postwindow_dec18_22_descriptive": summarize_group(buckets["postwindow_dec18_22"], do_boot=True),
        "tickets": buckets,
    }
    with open(OUT_JSON, "w") as f:
        json.dump(output, f, indent=2)

    print("=== EXCLUDED ===", dict(excluded))
    print("=== CONFIRMATORY (Dec 4-17) ===")
    print(json.dumps(conf_sum, indent=2))
    print("CONFIDENCE:", conf_level)
    print("=== BY SLATE (Confirmatory) ===")
    for k, v in sorted(output["confirmatory_dec04_17"]["by_slate"].items()):
        print(f"  {k}: n={v['n']} cost={v['stake_allin']} won={v['payout_won']} hits={v['hits']} E_ask={v['pb_ask']['expected']:.4f} E_cal={v['pb_cal']['expected']:.4f} E_paid={v['pb_paid']['expected']:.4f} med_markup={v['median_maker_markup']}x med_f2f={v['median_fill_to_fair']}")
    print("=== BY FLOOR (Confirmatory) ===")
    for k, v in sorted(output["confirmatory_dec04_17"]["by_model_floor"].items()):
        print(f"  {k}: n={v['n']} cost={v['stake_allin']} won={v['payout_won']} hits={v['hits']} E_ask={v['pb_ask']['expected']:.4f} E_cal={v['pb_cal']['expected']:.4f} (n_cal={v['cal_present_n']}) med_markup={v['median_maker_markup']}x")
    print("=== BY TARGET MULT (Confirmatory) ===")
    for k, v in sorted(output["confirmatory_dec04_17"]["by_target_multiple"].items()):
        print(f"  {k}: n={v['n']} cost={v['stake_allin']} won={v['payout_won']} hits={v['hits']} E_ask={v['pb_ask']['expected']:.4f} E_cal={v['pb_cal']['expected']:.4f} med_markup={v['median_maker_markup']}x")
    print("=== IN-SAMPLE DEC 3 ===")
    is3 = output["insample_dec03"]
    print(f"  n={is3['n']} cost={is3['stake_allin']} won={is3['payout_won']} hits={is3['hits']} E_ask={is3['pb_ask']['expected']:.4f} E_cal={is3['pb_cal']['expected']:.4f} E_paid={is3['pb_paid']['expected']:.4f} med_markup={is3['median_maker_markup']}x")
    print("=== POST-WINDOW DEC 18-22 (DESCRIPTIVE) ===")
    pw = output["postwindow_dec18_22_descriptive"]
    print(f"  n={pw['n']} cost={pw['stake_allin']} won={pw['payout_won']} hits={pw['hits']} E_ask={pw['pb_ask']['expected']:.4f} E_cal={pw['pb_cal']['expected']:.4f} (n_cal={pw['cal_present_n']}) E_paid={pw['pb_paid']['expected']:.4f} med_markup={pw['median_maker_markup']}x")
    # Print any winning or scalar or error tickets
    for bname, tlist in buckets.items():
        for t in tlist:
            if t["is_win"] or t["result"] not in ("yes", "no") or t["api_error"]:
                print("SPECIAL:", bname, t["slate_date"], t["tag"], t["mve"], "res=", t["result"], "status=", t["api_status"], "won=", t["payout_won"], "err=", t["api_error"])

if __name__ == "__main__":
    main()
