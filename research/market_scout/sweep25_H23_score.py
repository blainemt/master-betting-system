#!/usr/bin/env python3
"""
Sweep 25 / H23 Scoring Script:
Per-leg gate "model_p >= side_ask" on NBA-prop combos (prereg_2026-12-10_H23_leg_edge_gate.md).

Preregistered Dec 10 2026 19:50:05 PT (commit 14e7fc6beed896c67c7cb93e68bb26a9442fe907),
addendum Dec 11 2026 11:53:26 PT (commit 30689989ee1f8c98d2b1a42e71fea380fbb51beb).
Scoring date: Dec 25 2026 PT (on or after Dec 25 2026).

Strictly read-only on data/real_kalshi_combos.jsonl.
Outputs: research/market_scout/sweep25_H23_results_2026-12-25.json
"""

import json
import math
import random
import re
from collections import Counter, defaultdict
from pathlib import Path

DATA_PATH = Path("data/real_kalshi_combos.jsonl")
OUT_JSON = Path("research/market_scout/sweep25_H23_results_2026-12-25.json")

PREREG_COMMIT_TS = "2026-12-10T19:50:05-08:00"
BOOT_B = 4000
BOOT_SEED = 20261225

STD_NBA_PROP_SERIES = {
    "KXNBAPTS", "KXNBA3PT", "KXNBAREB", "KXNBAAST",
    "KXNBASTL", "KXNBABLK", "KXNBAPRA", "KXNBASTOCK",
}
PROT_NBA_PROP_SERIES = {
    "KXNBAPTSPROT", "KXNBA3PTPROT", "KXNBAREBPROT",
    "KXNBAASTPROT", "KXNBAPRAPROT",
}
ALL_NBA_PROP_SERIES = STD_NBA_PROP_SERIES | PROT_NBA_PROP_SERIES

DATE_RE = re.compile(r"-(\d{2}[A-Z]{3}\d{2})")
GAME_RE = re.compile(r"-(\d{2}[A-Z]{3}\d{2}[A-Z0-9]+)-")
MONTHS = {
    "JAN": "01", "FEB": "02", "MAR": "03", "APR": "04",
    "MAY": "05", "JUN": "06", "JUL": "07", "AUG": "08",
    "SEP": "09", "OCT": "10", "NOV": "11", "DEC": "12",
}


def mt_date(mt: str):
    m = DATE_RE.search(mt or "")
    if not m:
        return None
    s = m.group(1)
    return f"20{s[:2]}-{MONTHS.get(s[2:5], '??')}-{s[5:7]}"


def game_key(mt: str):
    m = GAME_RE.search(mt or "")
    if m:
        return m.group(1)
    parts = (mt or "").split("-")
    return parts[1] if len(parts) >= 2 else (mt or "UNK")


def kalshi_taker_fee(p: float) -> float:
    """Exact Kalshi taker fee per $1 contract: ceil(0.07 * p * (1 - p) * 100) / 100 (or centicent).
    Wait: Kalshi single-contract taker fee is ceil_cent(0.07 * p * (1-p)) or centicent 0.07*p*(1-p).
    Use exact centicent formula ceil(0.07 * p * (1-p) * 10000) / 10000 (standard in repo sweeps).
    """
    return math.ceil(0.07 * p * (1.0 - p) * 10000.0 - 1e-12) / 10000.0


def leg_net_roi(hit: int, ask: float) -> float:
    fee = kalshi_taker_fee(ask)
    cost = ask + fee
    return (1.0 - cost) / cost if hit == 1 else -1.0


def cluster_boot_diff(rows, metric_fn, grp_fn, B=BOOT_B, seed=BOOT_SEED):
    """
    Game-clustered bootstrap for:
      diff = mean(metric | grp == 'lt') - mean(metric | grp == 'ge')
    Also computes 95% CIs for each group's mean.
    """
    by_game = defaultdict(list)
    lt_vals, ge_vals = [], []
    for r in rows:
        g = grp_fn(r)
        v = metric_fn(r)
        by_game[r["game_key"]].append((g, v))
        if g == "lt":
            lt_vals.append(v)
        else:
            ge_vals.append(v)

    n_lt, n_ge = len(lt_vals), len(ge_vals)
    if n_lt == 0 or n_ge == 0:
        return {
            "n_lt": n_lt, "n_ge": n_ge, "n_games": len(by_game),
            "mean_lt": sum(lt_vals) / n_lt if n_lt else None,
            "mean_ge": sum(ge_vals) / n_ge if n_ge else None,
            "diff_lt_minus_ge": None,
            "ci95_diff": None, "ci95_lt": None, "ci95_ge": None,
            "underpowered": True,
        }

    mean_lt = sum(lt_vals) / n_lt
    mean_ge = sum(ge_vals) / n_ge
    obs_diff = mean_lt - mean_ge

    # Pre-aggregate per game for fast cluster bootstrap
    game_stats = []
    for gk, items in sorted(by_game.items()):
        s_lt = sum(v for g, v in items if g == "lt")
        c_lt = sum(1 for g, _ in items if g == "lt")
        s_ge = sum(v for g, v in items if g == "ge")
        c_ge = sum(1 for g, _ in items if g == "ge")
        game_stats.append((s_lt, c_lt, s_ge, c_ge))

    rng = random.Random(seed)
    G = len(game_stats)
    boot_diffs, boot_lts, boot_ges = [], [], []
    for _ in range(B):
        t_slt = t_clt = t_sge = t_cge = 0.0
        for _g in range(G):
            slt, clt, sge, cge = game_stats[rng.randrange(G)]
            t_slt += slt
            t_clt += clt
            t_sge += sge
            t_cge += cge
        if t_clt > 0 and t_cge > 0:
            ml = t_slt / t_clt
            mg = t_sge / t_cge
            boot_lts.append(ml)
            boot_ges.append(mg)
            boot_diffs.append(ml - mg)

    boot_diffs.sort()
    boot_lts.sort()
    boot_ges.sort()

    def pct(arr, q):
        if not arr:
            return None
        idx = int(q * (len(arr) - 1))
        return arr[idx]

    ci_diff = [round(pct(boot_diffs, 0.025), 6), round(pct(boot_diffs, 0.975), 6)]
    ci_lt = [round(pct(boot_lts, 0.025), 6), round(pct(boot_lts, 0.975), 6)]
    ci_ge = [round(pct(boot_ges, 0.025), 6), round(pct(boot_ges, 0.975), 6)]

    return {
        "n_lt": n_lt,
        "n_ge": n_ge,
        "n_total": n_lt + n_ge,
        "n_games": G,
        "mean_lt": round(mean_lt, 6),
        "ci95_lt": ci_lt,
        "mean_ge": round(mean_ge, 6),
        "ci95_ge": ci_ge,
        "diff_lt_minus_ge": round(obs_diff, 6),
        "ci95_diff": ci_diff,
        "underpowered": (n_lt < 150 or n_ge < 150),
        "pass_h23": bool(n_lt >= 150 and n_ge >= 150 and ci_diff[1] < 0.0),
    }


def cluster_boot_mean(rows, metric_fn, B=BOOT_B, seed=BOOT_SEED + 1):
    if not rows:
        return {"n": 0, "n_games": 0, "mean": None, "ci95": None}
    by_game = defaultdict(list)
    vals = []
    for r in rows:
        v = metric_fn(r)
        by_game[r["game_key"]].append(v)
        vals.append(v)
    game_stats = [(sum(vs), len(vs)) for _, vs in sorted(by_game.items())]
    rng = random.Random(seed)
    G = len(game_stats)
    boots = []
    for _ in range(B):
        s = c = 0.0
        for _g in range(G):
            gs, gc = game_stats[rng.randrange(G)]
            s += gs
            c += gc
        if c > 0:
            boots.append(s / c)
    boots.sort()
    return {
        "n": len(vals),
        "n_games": G,
        "mean": round(sum(vals) / len(vals), 6),
        "ci95": [round(boots[int(0.025 * (len(boots) - 1))], 6), round(boots[int(0.975 * (len(boots) - 1))], 6)],
    }


def dedup_legs(rows, prob_field):
    """Deduplicate by (market_ticker, side), averaging side_ask and prob_field if they appear on multiple tickets."""
    by_key = defaultdict(list)
    for r in rows:
        by_key[(r["market_ticker"], r["side"])].append(r)
    out = []
    for (mt, sd), items in sorted(by_key.items()):
        # Hit outcome is identical for the same (market_ticker, side)
        hits = {x["hit"] for x in items}
        assert len(hits) == 1, f"Conflicting outcomes for {(mt, sd)}: {hits}"
        avg_ask = sum(x["side_ask"] for x in items) / len(items)
        avg_p = sum(x[prob_field] for x in items) / len(items)
        r0 = dict(items[0])
        r0["side_ask"] = avg_ask
        r0[prob_field] = avg_p
        r0["n_tickets"] = len(items)
        out.append(r0)
    return out


def run_suite(rows, prob_field, label):
    valid = [r for r in rows if r.get(prob_field) is not None and r.get("side_ask") is not None]
    if prob_field == "p_cal":
        valid = [r for r in valid if not r.get("p_cal_ask_fallback")]

    grp_fn = lambda r: "lt" if r[prob_field] < r["side_ask"] else "ge"
    hit_minus_ask = lambda r: r["hit"] - r["side_ask"]
    net_roi = lambda r: leg_net_roi(r["hit"], r["side_ask"])

    res_inst_hma = cluster_boot_diff(valid, hit_minus_ask, grp_fn)
    res_inst_roi = cluster_boot_diff(valid, net_roi, grp_fn)

    uniq = dedup_legs(valid, prob_field)
    res_uniq_hma = cluster_boot_diff(uniq, hit_minus_ask, grp_fn)
    res_uniq_roi = cluster_boot_diff(uniq, net_roi, grp_fn)

    # Extra descriptives per group
    def grp_desc(sub):
        lt = [r for r in sub if grp_fn(r) == "lt"]
        ge = [r for r in sub if grp_fn(r) == "ge"]
        def s(arr):
            if not arr:
                return None
            return {
                "n": len(arr),
                "hit_rate": round(sum(r["hit"] for r in arr) / len(arr), 5),
                "mean_ask": round(sum(r["side_ask"] for r in arr) / len(arr), 5),
                "mean_prob": round(sum(r[prob_field] for r in arr) / len(arr), 5),
                "hit_minus_ask": round(sum(r["hit"] - r["side_ask"] for r in arr) / len(arr), 5),
                "hit_minus_prob": round(sum(r["hit"] - r[prob_field] for r in arr) / len(arr), 5),
                "net_roi_taker": round(sum(leg_net_roi(r["hit"], r["side_ask"]) for r in arr) / len(arr), 5),
            }
        return {"lt": s(lt), "ge": s(ge)}

    return {
        "label": label,
        "prob_field": prob_field,
        "instances_hit_minus_ask": res_inst_hma,
        "instances_net_roi_taker": res_inst_roi,
        "instances_desc": grp_desc(valid),
        "unique_hit_minus_ask": res_uniq_hma,
        "unique_net_roi_taker": res_uniq_roi,
        "unique_desc": grp_desc(uniq),
    }


def main():
    raw_rows = []
    with DATA_PATH.open() as f:
        for i, line in enumerate(f, 1):
            line = line.strip()
            if line:
                raw_rows.append((i, json.loads(line)))

    # Map placement rows for ticket dates and stake/pnl
    by_oid, by_tk, by_ref = {}, {}, {}
    for _, d in raw_rows:
        if d.get("ref_id"):
            by_ref[d["ref_id"]] = d
        rt = d.get("row_type")
        if rt in (None, "accept_fill", "accept_fill_reconstructed", "combo_fill"):
            oid = d.get("order_id")
            tk = d.get("ticker") or d.get("combo_ticker")
            if oid and oid not in by_oid:
                by_oid[oid] = d
            if tk and tk not in by_tk:
                by_tk[tk] = d

    # 1. Identify Dec 10 legs already finalized BEFORE commit 14e7fc6b (2026-12-10T19:50:05-08:00)
    finalized_before_commit = set()
    for _, d in raw_rows:
        if d.get("row_type") != "leg_grades":
            continue
        if (d.get("graded_at") or "") <= PREREG_COMMIT_TS and (d.get("ref_id") or "").startswith("dec10_"):
            for lg in d.get("legs") or []:
                if lg.get("outcome") in ("hit", "miss", "void"):
                    finalized_before_commit.add((lg.get("market_ticker"), lg.get("side")))

    # 2. Deduplicate leg_grades by base_ref (keeping latest version)
    by_base = defaultdict(list)
    for i, d in raw_rows:
        if d.get("row_type") == "leg_grades":
            base = re.sub(r"_v\d+$", "", d.get("ref_id") or "")
            by_base[base].append((i, d))

    primary_legs = []       # Dec 10 unfinalized at commit + Dec 11-24 combos
    dec11_24_legs = []      # Strict Dec 11-24 combos only
    dec10_unfin_legs = []   # Dec 10 unfinalized legs only
    tickets_h23b = []       # Ticket-level monitoring (Dec 11-24)

    void_excluded = 0
    unfin_excluded = 0
    dec10_pre_excluded = 0
    tickets_included = 0

    for base, lst in sorted(by_base.items()):
        _, d = lst[-1]
        p = by_oid.get(d.get("order_id")) or by_tk.get(d.get("ticker")) or by_ref.get(d.get("settlement_ref_id"))
        p_ts = ""
        if p:
            p_ts = str(p.get("placed_at") or p.get("ts") or p.get("ts_pt") or p.get("created_at") or p.get("slate_date") or "")
        legs = d.get("legs") or []
        dts = sorted({mt_date(lg.get("market_ticker")) for lg in legs if mt_date(lg.get("market_ticker"))})
        p_date = p_ts[:10] if len(p_ts) >= 10 else (dts[0] if dts else "")

        is_dec10 = (p_date == "2026-12-10") or base.startswith("dec10_")
        is_dec11_24 = ("2026-12-11" <= p_date <= "2026-12-24")
        if not (is_dec10 or is_dec11_24):
            continue

        tickets_included += 1

        # Ticket-level H23b check for Dec 11-24 NBA-prop tickets
        if is_dec11_24:
            nba_legs = [lg for lg in legs if (lg.get("series") or "") in ALL_NBA_PROP_SERIES]
            if nba_legs and len(nba_legs) == len(legs):
                if all(lg.get("model_p") is not None and lg.get("side_ask") is not None for lg in legs):
                    prod_mp = 1.0
                    prod_ask = 1.0
                    for lg in legs:
                        prod_mp *= float(lg["model_p"])
                        prod_ask *= float(lg["side_ask"])
                    ratio = prod_mp / prod_ask if prod_ask > 0 else None
                    non_void = [lg for lg in legs if lg.get("outcome") in ("hit", "miss")]
                    tickets_h23b.append({
                        "base_ref": base,
                        "tag": d.get("tag"),
                        "p_date": p_date,
                        "n_legs": len(legs),
                        "n_lt": sum(1 for lg in legs if lg["model_p"] < lg["side_ask"]),
                        "prod_ratio": ratio,
                        "ticket_result": d.get("ticket_result"),
                        "stake": d.get("stake"),
                        "pnl": d.get("pnl"),
                        "mean_leg_hma": (sum((1 if lg["outcome"] == "hit" else 0) - lg["side_ask"] for lg in non_void) / len(non_void)) if non_void else None,
                    })

        for lg in legs:
            ser = lg.get("series") or ""
            if ser not in ALL_NBA_PROP_SERIES:
                continue
            out = lg.get("outcome")
            if out == "void":
                void_excluded += 1
                continue
            if out not in ("hit", "miss"):
                unfin_excluded += 1
                continue

            mt = lg.get("market_ticker") or ""
            sd = lg.get("side")
            if is_dec10 and (mt, sd) in finalized_before_commit:
                dec10_pre_excluded += 1
                continue

            rec = {
                "base_ref": base,
                "tag": d.get("tag"),
                "p_date": p_date,
                "is_dec10": is_dec10,
                "market_ticker": mt,
                "game_key": game_key(mt),
                "series": ser,
                "is_prot": ser in PROT_NBA_PROP_SERIES,
                "side": sd,
                "hit": 1 if out == "hit" else 0,
                "model_p": float(lg["model_p"]) if lg.get("model_p") is not None else None,
                "p_cal": float(lg["p_cal"]) if lg.get("p_cal") is not None else None,
                "p_cal_ask_fallback": bool(lg.get("p_cal_ask_fallback")),
                "side_ask": float(lg["side_ask"]) if lg.get("side_ask") is not None else None,
            }
            primary_legs.append(rec)
            if is_dec11_24:
                dec11_24_legs.append(rec)
            else:
                dec10_unfin_legs.append(rec)

    # Run suites
    suites = {
        "primary_all_nba_props_model_p": run_suite(primary_legs, "model_p", "Primary H23 (Dec 10 unfin + Dec 11-24, all NBA props, raw model_p)"),
        "primary_std_nba_props_model_p": run_suite([r for r in primary_legs if not r["is_prot"]], "model_p", "Primary H23 (Dec 10 unfin + Dec 11-24, standard NBA props, raw model_p)"),
        "primary_prot_nba_props_model_p": run_suite([r for r in primary_legs if r["is_prot"]], "model_p", "Primary H23 (Dec 10 unfin + Dec 11-24, PROT NBA props, raw model_p)"),
        "strict_dec11_24_all_nba_props_model_p": run_suite(dec11_24_legs, "model_p", "Strict Dec 11-24 only (all NBA props, raw model_p)"),
        "strict_dec11_24_std_nba_props_model_p": run_suite([r for r in dec11_24_legs if not r["is_prot"]], "model_p", "Strict Dec 11-24 only (standard NBA props, raw model_p)"),
        "primary_all_nba_props_p_cal": run_suite(primary_legs, "p_cal", "H23 calibrated p_cal (Dec 10 unfin + Dec 11-24, all NBA props)"),
        "primary_std_nba_props_p_cal": run_suite([r for r in primary_legs if not r["is_prot"]], "p_cal", "H23 calibrated p_cal (Dec 10 unfin + Dec 11-24, standard NBA props)"),
        "primary_prot_nba_props_p_cal": run_suite([r for r in primary_legs if r["is_prot"]], "p_cal", "H23 calibrated p_cal (Dec 10 unfin + Dec 11-24, PROT NBA props)"),
    }

    # Breakdown by side (YES vs NO) on primary all NBA props
    by_side = {}
    for sd in ("yes", "no"):
        by_side[f"model_p_{sd}"] = run_suite([r for r in primary_legs if r["side"] == sd], "model_p", f"Primary model_p side={sd}")
        by_side[f"p_cal_{sd}"] = run_suite([r for r in primary_legs if r["side"] == sd], "p_cal", f"Primary p_cal side={sd}")

    # Breakdown by edge bucket (model_p - side_ask) on primary all NBA props
    edge_buckets = [
        ("<-0.10", lambda e: e < -0.10),
        ("[-0.10,-0.05)", lambda e: -0.10 <= e < -0.05),
        ("[-0.05,-0.02)", lambda e: -0.05 <= e < -0.02),
        ("[-0.02,0.00)", lambda e: -0.02 <= e < 0.00),
        ("[0.00,+0.02)", lambda e: 0.00 <= e < 0.02),
        ("[+0.02,+0.05)", lambda e: 0.02 <= e < 0.05),
        (">+0.05", lambda e: e >= 0.05),
    ]
    edge_table_mp = []
    valid_mp = [r for r in primary_legs if r["model_p"] is not None and r["side_ask"] is not None]
    for bname, pred in edge_buckets:
        sub = [r for r in valid_mp if pred(r["model_p"] - r["side_ask"])]
        hma = cluster_boot_mean(sub, lambda r: r["hit"] - r["side_ask"])
        roi = cluster_boot_mean(sub, lambda r: leg_net_roi(r["hit"], r["side_ask"]))
        edge_table_mp.append({
            "bucket": bname,
            "n": len(sub),
            "n_games": hma["n_games"],
            "hit_rate": round(sum(r["hit"] for r in sub) / len(sub), 5) if sub else None,
            "mean_ask": round(sum(r["side_ask"] for r in sub) / len(sub), 5) if sub else None,
            "mean_mp": round(sum(r["model_p"] for r in sub) / len(sub), 5) if sub else None,
            "hit_minus_ask": hma["mean"],
            "ci95_hma": hma["ci95"],
            "net_roi_taker": roi["mean"],
            "ci95_roi": roi["ci95"],
        })

    # H23b ticket-level monitoring
    h23b_summary = {}
    for gname, pred in [("ratio_lt_1", lambda t: t["prod_ratio"] < 1.0), ("ratio_ge_1", lambda t: t["prod_ratio"] >= 1.0)]:
        sub = [t for t in tickets_h23b if t["prod_ratio"] is not None and pred(t)]
        h23b_summary[gname] = {
            "n_tickets": len(sub),
            "n_won": sum(1 for t in sub if t["ticket_result"] == "won"),
            "total_stake": round(sum(float(t["stake"] or 0) for t in sub), 2),
            "total_pnl": round(sum(float(t["pnl"] or 0) for t in sub), 2),
            "median_n_legs": sorted(t["n_legs"] for t in sub)[len(sub)//2] if sub else None,
            "mean_ticket_leg_hma": round(sum(t["mean_leg_hma"] for t in sub if t["mean_leg_hma"] is not None) / max(1, sum(1 for t in sub if t["mean_leg_hma"] is not None)), 5) if sub else None,
        }

    # Addendum #3: Secondary monitoring arm (post-hoc, non-confirmatory)
    # 3PT NO legs at the 3+ and 4+ rungs priced 0.85-0.95
    arm3_rows = []
    for r in primary_legs:
        if r["series"] == "KXNBA3PT" and r["side"] == "no" and r["side_ask"] is not None:
            rung = r["market_ticker"].rsplit("-", 1)[-1]
            if rung in ("3", "4") and 0.85 <= r["side_ask"] <= 0.95:
                arm3_rows.append(r)

    def summarize_arm3(rows_sub, name):
        hma = cluster_boot_mean(rows_sub, lambda r: r["hit"] - r["side_ask"])
        roi = cluster_boot_mean(rows_sub, lambda r: leg_net_roi(r["hit"], r["side_ask"]))
        with_mp = [r for r in rows_sub if r["model_p"] is not None]
        hmp = cluster_boot_mean(with_mp, lambda r: r["hit"] - r["model_p"])
        with_pc = [r for r in rows_sub if r["p_cal"] is not None and not r["p_cal_ask_fallback"]]
        hpc = cluster_boot_mean(with_pc, lambda r: r["hit"] - r["p_cal"])
        return {
            "name": name,
            "n": len(rows_sub),
            "n_games": hma["n_games"],
            "hit_rate": round(sum(r["hit"] for r in rows_sub) / len(rows_sub), 5) if rows_sub else None,
            "mean_ask": round(sum(r["side_ask"] for r in rows_sub) / len(rows_sub), 5) if rows_sub else None,
            "hit_minus_ask": hma,
            "net_roi_taker": roi,
            "hit_minus_model_p": hmp,
            "hit_minus_p_cal": hpc,
        }

    # Deduplicated arm3
    arm3_uniq_map = defaultdict(list)
    for r in arm3_rows:
        arm3_uniq_map[(r["market_ticker"], r["side"])].append(r)
    arm3_uniq = []
    for k, items in sorted(arm3_uniq_map.items()):
        r0 = dict(items[0])
        r0["side_ask"] = sum(x["side_ask"] for x in items) / len(items)
        mps = [x["model_p"] for x in items if x["model_p"] is not None]
        r0["model_p"] = sum(mps) / len(mps) if mps else None
        pcs = [x["p_cal"] for x in items if x["p_cal"] is not None and not x["p_cal_ask_fallback"]]
        r0["p_cal"] = sum(pcs) / len(pcs) if pcs else None
        arm3_uniq.append(r0)

    addendum_arm3 = {
        "instances": summarize_arm3(arm3_rows, "3PT NO 3+/4+ [0.85,0.95] instances"),
        "unique": summarize_arm3(arm3_uniq, "3PT NO 3+/4+ [0.85,0.95] unique (ticker, side)"),
    }

    out = {
        "meta": {
            "scored_at_pt": "2026-12-25",
            "prereg_commit": "14e7fc6beed896c67c7cb93e68bb26a9442fe907",
            "prereg_commit_ts": PREREG_COMMIT_TS,
            "boot_B": BOOT_B,
            "boot_seed": BOOT_SEED,
            "tickets_included": tickets_included,
            "dec10_pre_finalized_unique_legs": len(finalized_before_commit),
            "dec10_pre_excluded_instances": dec10_pre_excluded,
            "void_excluded": void_excluded,
            "unfinalized_excluded": unfin_excluded,
            "n_primary_nba_prop_instances": len(primary_legs),
            "n_dec10_unfin_instances": len(dec10_unfin_legs),
            "n_dec11_24_instances": len(dec11_24_legs),
        },
        "suites": suites,
        "by_side": by_side,
        "edge_buckets_model_p": edge_table_mp,
        "h23b_ticket_monitoring": h23b_summary,
        "addendum_arm3_3pt_no_34": addendum_arm3,
    }

    OUT_JSON.write_text(json.dumps(out, indent=2))
    print(f"Wrote {OUT_JSON}")
    print("\n=== META ===")
    print(json.dumps(out["meta"], indent=2))
    print("\n=== KEY SUITES (hit - side_ask) ===")
    for k, v in suites.items():
        r = v["instances_hit_minus_ask"]
        u = v["unique_hit_minus_ask"]
        roi = v["instances_net_roi_taker"]
        print(f"{k}:")
        print(f"  INST H-A: lt(n={r['n_lt']})={r['mean_lt']:+.4f} vs ge(n={r['n_ge']})={r['mean_ge']:+.4f} | diff={r['diff_lt_minus_ge']:+.4f} CI95={r['ci95_diff']} | PASS={r['pass_h23']} (games={r['n_games']})")
        print(f"  INST ROI: lt={roi['mean_lt']:+.4f} vs ge={roi['mean_ge']:+.4f} | diff={roi['diff_lt_minus_ge']:+.4f} CI95={roi['ci95_diff']}")
        print(f"  UNIQ H-A: lt(n={u['n_lt']})={u['mean_lt']:+.4f} vs ge(n={u['n_ge']})={u['mean_ge']:+.4f} | diff={u['diff_lt_minus_ge']:+.4f} CI95={u['ci95_diff']} | PASS={u['pass_h23']}")
    print("\n=== BY SIDE ===")
    for k, v in by_side.items():
        r = v["instances_hit_minus_ask"]
        print(f"  {k:12s}: lt(n={r['n_lt']})={r['mean_lt']:+.4f} vs ge(n={r['n_ge']})={r['mean_ge']:+.4f} | diff={r['diff_lt_minus_ge']:+.4f} CI95={r['ci95_diff']}")
    print("\n=== EDGE BUCKETS (model_p - side_ask) ===")
    for b in edge_table_mp:
        print(f"  {b['bucket']:14s}: n={b['n']:4d} hit={b['hit_rate']:.4f} ask={b['mean_ask']:.4f} H-A={b['hit_minus_ask']:+.4f} {b['ci95_hma']} ROI={b['net_roi_taker']:+.4f}")
    print("\n=== H23b TICKET MONITORING ===")
    print(json.dumps(h23b_summary, indent=2))
    print("\n=== ADDENDUM ARM 3 (3PT NO 3+/4+ [0.85,0.95]) ===")
    print(json.dumps(addendum_arm3, indent=2))


if __name__ == "__main__":
    main()
