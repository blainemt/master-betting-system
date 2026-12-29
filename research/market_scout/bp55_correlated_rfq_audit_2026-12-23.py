#!/usr/bin/env python3
"""
BP-55 Live Zero-Spend RFQ Probe Audit: FBQ-190 (NFL rec+recyds OO/UU) & SLQ-024 (NBA same-player NO clusters).
Read-only analysis of:
  - research/market_scout/fbq190_nfl_rec_recyds_rfq_probes.jsonl (n=8)
  - research/market_scout/slq024_nba_same_player_no_rfq_probes.jsonl (n=8)
  - research/freebuff_runs/fbq190_correlated_core_maker_breakeven.json
Outputs:
  - research/market_scout/bp55_correlated_rfq_audit_2026-12-23.json
"""
import json, math, statistics
from pathlib import Path

ROOT = Path("/workspace/master-betting")
FBQ_PROBES = ROOT / "research/market_scout/fbq190_nfl_rec_recyds_rfq_probes.jsonl"
SLQ_PROBES = ROOT / "research/market_scout/slq024_nba_same_player_no_rfq_probes.jsonl"
FBQ_REF = ROOT / "research/freebuff_runs/fbq190_correlated_core_maker_breakeven.json"
OUT_JSON = ROOT / "research/market_scout/bp55_correlated_rfq_audit_2026-12-23.json"


def load_jsonl(p: Path):
    with p.open() as f:
        return [json.loads(line) for line in f if line.strip()]


def analyze_probe(r):
    asks = [float(l["side_ask"]) for l in r["legs"]]
    p_post = math.prod(asks)
    p_post_logged = float(r["posted_prob"])
    q_px = float(r["quoted_price"])
    contracts = float(r["quoted_contracts"])
    all_in_dollars = float(r["all_in_dollars"])
    fee_dollars = float(r["fee_dollars"])
    all_in_px = all_in_dollars / contracts
    ff_allin = p_post / all_in_px
    ff_prefee = p_post / q_px
    markup_prefee = q_px / p_post
    markup_allin = all_in_px / p_post

    # Frechet upper bound: P(A1 & ... & Ak) <= min(P(Ai))
    frechet_p = min(asks)
    frechet_max_lift = frechet_p / p_post
    frechet_room = frechet_p - p_post
    frechet_frac_ask = (q_px - p_post) / frechet_room if frechet_room > 0 else None

    # All competing maker quotes
    q_asks = sorted([round(1.0 - float(q["no_bid_dollars"]), 4) for q in r["all_quotes"] if float(q.get("no_bid_dollars", 0)) > 0])
    q_ybids = sorted([round(float(q["yes_bid_dollars"]), 4) for q in r["all_quotes"] if float(q.get("yes_bid_dollars", 0)) > 0], reverse=True)
    best_ybid = q_ybids[0] if q_ybids else None
    mid_px = (best_ybid + q_px) / 2.0 if best_ybid is not None else None
    spread_c = round((q_px - best_ybid) * 100, 2) if best_ybid is not None else None
    mid_markup = (mid_px / p_post) if mid_px is not None else None
    ybid_above_post = (best_ybid > p_post) if best_ybid is not None else None

    return {
        "probe_id": r["probe_id"],
        "player": r["player"],
        "cluster_type": r.get("cluster_type"),
        "pair_type": r.get("pair_type"),
        "n_legs": len(asks),
        "side_asks": asks,
        "p_post": round(p_post, 6),
        "p_post_rel_err": round(abs(p_post - p_post_logged) / p_post, 8),
        "posted_mult": round(1.0 / p_post, 4),
        "best_ybid": best_ybid,
        "best_yask": q_px,
        "spread_cents": spread_c,
        "mid_px": round(mid_px, 4) if mid_px is not None else None,
        "mid_markup": round(mid_markup, 4) if mid_markup is not None else None,
        "ybid_above_p_post": ybid_above_post,
        "all_in_px": round(all_in_px, 5),
        "fee_pct_of_stake": round(fee_dollars / all_in_dollars, 4),
        "markup_prefee": round(markup_prefee, 4),
        "markup_allin": round(markup_allin, 4),
        "fill_fair_prefee": round(ff_prefee, 4),
        "fill_fair_allin": round(ff_allin, 4),
        "frechet_max_p": frechet_p,
        "frechet_max_lift": round(frechet_max_lift, 4),
        "frechet_frac_ask": round(frechet_frac_ask, 4) if frechet_frac_ask is not None else None,
        "n_maker_asks": len(q_asks),
        "median_maker_ask": round(statistics.median(q_asks), 4) if q_asks else None,
        "quote_age_s": r.get("quote_age_s"),
    }


def main():
    fbq_ref = json.loads(FBQ_REF.read_text())

    ref_map = {}
    for c in fbq_ref["cells"]:
        if c.get("sport") == "NFL" and c.get("core") == "rec+recyds" and c.get("pat") in ("OO", "UU") and not c.get("gated"):
            key = f"{c['pat']}_{c['fold']}"
            ref_map[key] = {
                "n": c["n"],
                "J_model": c["J_model"],
                "J_freq": c["J_freq"],
                "J_gid_ci": c["J_gid_ci"],
                "Hstar_taker": c["Hstar_taker"],
                "hsT_gid_ci": c["hsT_gid_ci"],
                "Hstar_maker": c["Hstar_maker"],
                "Hstar_nofee": c["Hstar_nofee"],
            }

    fbq_rows = [analyze_probe(r) for r in load_jsonl(FBQ_PROBES)]
    for row in fbq_rows:
        pt = row["pair_type"]  # OO or UU
        for fold in ("F1", "F2"):
            ref = ref_map[f"{pt}_{fold}"]
            J = ref["J_model"]
            Jf = ref["J_freq"]
            H_star = ref["Hstar_taker"]
            # FBQ-190 defines H = p_post / q_px (pre-fee haircut), with taker fee added on top.
            # Exact implied net ROI at live all-in price: (p_post * J) / all_in_px - 1 = J * fill_fair_allin - 1
            roi_allin_Jmodel = J * row["fill_fair_allin"] - 1.0
            roi_allin_Jfreq = Jf * row["fill_fair_allin"] - 1.0
            alpha_prefee_Jmodel = math.log(row["markup_prefee"]) / math.log(J)
            alpha_mid_Jmodel = math.log(row["mid_markup"]) / math.log(J) if row["mid_markup"] else None
            alpha_prefee_Jfreq = math.log(row["markup_prefee"]) / math.log(Jf)
            row[f"vs_{fold}"] = {
                "J_model": round(J, 4),
                "J_freq": round(Jf, 4),
                "Hstar_taker": round(H_star, 4),
                "clears_Hstar_taker_prefee": row["fill_fair_prefee"] >= H_star,
                "gap_prefee_vs_Hstar_pp": round((row["fill_fair_prefee"] - H_star) * 100, 2),
                "implied_net_roi_Jmodel_pct": round(roi_allin_Jmodel * 100, 2),
                "implied_net_roi_Jfreq_pct": round(roi_allin_Jfreq * 100, 2),
                "alpha_corr_prefee_Jmodel": round(alpha_prefee_Jmodel, 3),
                "alpha_corr_mid_Jmodel": round(alpha_mid_Jmodel, 3) if alpha_mid_Jmodel is not None else None,
                "alpha_corr_prefee_Jfreq": round(alpha_prefee_Jfreq, 3),
            }

    slq_rows = [analyze_probe(r) for r in load_jsonl(SLQ_PROBES)]

    def summarize(rows):
        return {
            "n": len(rows),
            "median_p_post": round(statistics.median(r["p_post"] for r in rows), 4),
            "median_markup_prefee": round(statistics.median(r["markup_prefee"] for r in rows), 4),
            "median_mid_markup": round(statistics.median(r["mid_markup"] for r in rows if r["mid_markup"] is not None), 4),
            "median_fill_fair_prefee": round(statistics.median(r["fill_fair_prefee"] for r in rows), 4),
            "median_fill_fair_allin": round(statistics.median(r["fill_fair_allin"] for r in rows), 4),
            "min_fill_fair_allin": round(min(r["fill_fair_allin"] for r in rows), 4),
            "max_fill_fair_allin": round(max(r["fill_fair_allin"] for r in rows), 4),
            "median_spread_cents": round(statistics.median(r["spread_cents"] for r in rows if r["spread_cents"] is not None), 2),
            "ybid_above_p_post_count": sum(1 for r in rows if r["ybid_above_p_post"]),
            "median_frechet_max_lift": round(statistics.median(r["frechet_max_lift"] for r in rows), 4),
            "median_frechet_frac_ask": round(statistics.median(r["frechet_frac_ask"] for r in rows if r["frechet_frac_ask"] is not None), 4),
            "median_n_maker_asks": round(statistics.median(r["n_maker_asks"] for r in rows), 1),
        }

    fbq_oo = [r for r in fbq_rows if r["pair_type"] == "OO"]
    fbq_uu = [r for r in fbq_rows if r["pair_type"] == "UU"]
    slq_2 = [r for r in slq_rows if r["n_legs"] == 2]
    slq_3 = [r for r in slq_rows if r["n_legs"] == 3]

    out = {
        "generated_pt": "2026-12-23 18:05 PT",
        "source_commit": "7b83b3ecd",
        "fbq190_ref": ref_map,
        "fbq190_summary": {
            "OO": {
                **summarize(fbq_oo),
                "clears_F1_Hstar_taker": sum(1 for r in fbq_oo if r["vs_F1"]["clears_Hstar_taker_prefee"]),
                "clears_F2_Hstar_taker": sum(1 for r in fbq_oo if r["vs_F2"]["clears_Hstar_taker_prefee"]),
                "median_implied_roi_Jmodel_F1_pct": round(statistics.median(r["vs_F1"]["implied_net_roi_Jmodel_pct"] for r in fbq_oo), 2),
                "median_implied_roi_Jmodel_F2_pct": round(statistics.median(r["vs_F2"]["implied_net_roi_Jmodel_pct"] for r in fbq_oo), 2),
                "median_implied_roi_Jfreq_F1_pct": round(statistics.median(r["vs_F1"]["implied_net_roi_Jfreq_pct"] for r in fbq_oo), 2),
                "median_implied_roi_Jfreq_F2_pct": round(statistics.median(r["vs_F2"]["implied_net_roi_Jfreq_pct"] for r in fbq_oo), 2),
                "median_alpha_corr_prefee_Jmodel_F1": round(statistics.median(r["vs_F1"]["alpha_corr_prefee_Jmodel"] for r in fbq_oo), 3),
                "median_alpha_corr_mid_Jmodel_F1": round(statistics.median(r["vs_F1"]["alpha_corr_mid_Jmodel"] for r in fbq_oo), 3),
            },
            "UU": {
                **summarize(fbq_uu),
                "clears_F1_Hstar_taker": sum(1 for r in fbq_uu if r["vs_F1"]["clears_Hstar_taker_prefee"]),
                "clears_F2_Hstar_taker": sum(1 for r in fbq_uu if r["vs_F2"]["clears_Hstar_taker_prefee"]),
                "median_implied_roi_Jmodel_F1_pct": round(statistics.median(r["vs_F1"]["implied_net_roi_Jmodel_pct"] for r in fbq_uu), 2),
                "median_implied_roi_Jmodel_F2_pct": round(statistics.median(r["vs_F2"]["implied_net_roi_Jmodel_pct"] for r in fbq_uu), 2),
                "median_implied_roi_Jfreq_F1_pct": round(statistics.median(r["vs_F1"]["implied_net_roi_Jfreq_pct"] for r in fbq_uu), 2),
                "median_implied_roi_Jfreq_F2_pct": round(statistics.median(r["vs_F2"]["implied_net_roi_Jfreq_pct"] for r in fbq_uu), 2),
                "median_alpha_corr_prefee_Jmodel_F1": round(statistics.median(r["vs_F1"]["alpha_corr_prefee_Jmodel"] for r in fbq_uu), 3),
                "median_alpha_corr_prefee_Jmodel_F2": round(statistics.median(r["vs_F2"]["alpha_corr_prefee_Jmodel"] for r in fbq_uu), 3),
                "median_alpha_corr_prefee_Jfreq_F1": round(statistics.median(r["vs_F1"]["alpha_corr_prefee_Jfreq"] for r in fbq_uu), 3),
                "median_alpha_corr_mid_Jmodel_F1": round(statistics.median(r["vs_F1"]["alpha_corr_mid_Jmodel"] for r in fbq_uu), 3),
            },
        },
        "slq024_summary": {
            "2leg_pts_tpm_NO_highprob": summarize(slq_2),
            "3leg_pts_reb_tpm_NO_highprob": summarize(slq_3),
            "all_8_highprob": summarize(slq_rows),
            "leg_side_ask_min": min(a for r in slq_rows for a in r["side_asks"]),
            "leg_side_ask_max": max(a for r in slq_rows for a in r["side_asks"]),
            "leg_side_ask_median": round(statistics.median(a for r in slq_rows for a in r["side_asks"]), 3),
            "study_band": [0.45, 0.65],
            "n_legs_in_study_band": sum(1 for r in slq_rows for a in r["side_asks"] if 0.45 <= a <= 0.65),
            "n_legs_total": sum(len(r["side_asks"]) for r in slq_rows),
        },
        "fbq190_probes": fbq_rows,
        "slq024_probes": slq_rows,
    }
    OUT_JSON.write_text(json.dumps(out, indent=2))
    print(json.dumps({
        "fbq190_summary": out["fbq190_summary"],
        "slq024_summary": out["slq024_summary"],
    }, indent=2))


if __name__ == "__main__":
    main()
