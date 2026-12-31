#!/usr/bin/env python3
"""GB200-005 refill pass 2 - DISCOVERY ONLY (no holdout rows touched).

NEW variant families (NBA Q4 live states, game-entry unit, clustered by game/date):
  recent_scoring  Q4 sec<=T & lead>=M & trailing/leading/total points in last L s low/high
  history         Q4 sec<=T & lead>=M & wire-to-wire / Q4 wire / led at Q4 start /
                  trailed at Q4 start / came back from >=10
  lead_changes    Q4 sec<=T & lead>=M & cumulative lead-change count <=/>= c
  req_rate        Q4 sec<=T & lead>=M & lead/(minutes remaining) >=/<= r

Hypotheses per variant (one-sided, conservative p = max(snapshot binomial,
game-entry exact binomial, date-level t-test on game-entry rates)):
  H97: leader-win rate <= 0.97
  H80: leader-win rate <= 0.80
BH q=0.10 applied globally across all new parameterizations per hypothesis,
and within family; Bonferroni also recorded. Freeze criteria pre-registered below.
"""
import csv
import hashlib
import json
import math
import os
import resource
import sys
import time

import numpy as np

WORK = "/workspace/master-betting/research/freebuff_runs/gb200_005_refill2_work"
sys.path.insert(0, WORK)
import prep2 as P

FREEZE = dict(
    near97=dict(game_n_min=15, dates_min=5, hit_min=0.97, game_hit_min=0.97,
                fold_game_n_min=3, fold_game_hit_min=0.95, fold_ok_count_min=2,
                min_fold_game_hit_min=0.90, max_unique_freeze=15),
    band80=dict(n_min=100, game_n_min=20, dates_min=5, hit_lo=0.80, hit_hi=0.95,
                game_hit_lo=0.80, game_hit_hi=0.95, wilson_lo_min=0.80,
                game_wilson_lo_min=0.75, fold_game_n_min=5, fold_ok_count_min=2,
                min_fold_game_hit_min=0.75, max_unique_freeze=10,
                require_bh_global=True),
)

T_LIST = [300, 420, 600]
M_LIST_NEW = [8, 10, 12]


def build_variants(discovery_states):
    variants = []

    def add(family, vid, rule_text, rule):
        variants.append(dict(variant_id=vid, family=family, rule=rule_text, spec=rule))

    k = 0
    # 1) recent scoring over last L seconds (thresholds fixed constants in prep2)
    for tgt in ["trail", "lead", "total"]:
        for L in [120, 240]:
            th = P.RECENT_THRESH[L]
            lo = th["total_low"] if tgt == "total" else th["team_low"]
            hi = th["total_high"] if tgt == "total" else th["team_high"]
            for dirn, thr in [("low", lo), ("high", hi)]:
                for T in T_LIST:
                    for M in M_LIST_NEW:
                        k += 1
                        add("recent_scoring", "RR%03d" % k,
                            "Q4 sec<=%d & lead>=%d & %s_pts_%ds %s %.0f" % (
                                T, M, tgt, L, "<=" if dirn == "low" else ">=", thr),
                            dict(kind="recent_scoring", T=T, M=M, L=L, target=tgt,
                                 dir=dirn, thr=thr))
    # 2) history / wire-to-wire / Q4 start carry
    k = 0
    conds = ["wire_all", "not_wire_all", "wire_q4", "led_q4_start",
             "trailed_q4_start", "comeback10"]
    for cond in conds:
        for T in T_LIST:
            for M in M_LIST_NEW:
                k += 1
                add("history", "RH%03d" % k,
                    "Q4 sec<=%d & lead>=%d & %s" % (T, M, cond),
                    dict(kind="history", T=T, M=M, cond=cond))
    # 3) cumulative lead-change count
    k = 0
    for dirn in ["low", "high"]:
        for c in [2, 4, 6]:
            for T in T_LIST:
                for M in M_LIST_NEW:
                    k += 1
                    add("lead_changes", "RL%03d" % k,
                        "Q4 sec<=%d & lead>=%d & lead_changes %s %d" % (
                            T, M, "<=" if dirn == "low" else ">=", c),
                        dict(kind="lead_changes", T=T, M=M, dir=dirn, c=c))
    # 4) required trailing scoring rate: lead / minutes remaining
    k = 0
    for dirn in ["high", "low"]:
        for r in [1.0, 1.5, 2.0, 2.5]:
            for T in T_LIST:
                for M in [6, 8, 10]:
                    k += 1
                    add("req_rate", "RQ%03d" % k,
                        "Q4 sec<=%d & lead>=%d & lead_per_min_rem %s %.1f" % (
                            T, M, ">=" if dirn == "high" else "<=", r),
                        dict(kind="req_rate", T=T, M=M, dir=dirn, r=r))
    return variants, {}


def main():
    t0 = time.time()
    st, meta, _rows = P.load_discovery_states(include_ot=True)
    qd, qmeta = P.load_quotes(st, P.DISCOVERY_PRICE_FILES, "discovery")
    variants, _ = build_variants(st)
    print("DISCOVERY states", st["n"], "games", len(st["event_ids"]),
          "dates", len(st["dates"]), "dropped", meta["dropped"],
          "date_mismatch", meta["date_mismatch"])
    print("DISCOVERY quotes", qd["n"], "games", qmeta["n_events"], "dates", qmeta["n_dates"],
          "outcome_mismatch", qmeta["n_outcome_mismatch"], "spread_max", qmeta["spread_max"])
    print("variants", len(variants),
          "families", {f: sum(1 for v in variants if v["family"] == f)
                       for f in sorted(set(v["family"] for v in variants))})

    ledger = []
    for v in variants:
        mask = P.rule_mask(st, v["spec"])
        st_res = P.eval_mask(st, mask, quotes=None, p0s=(0.97, 0.80))
        msig = hashlib.md5(",".join(st_res["entry_game_ids"]).encode()).hexdigest()[:12]
        row = dict(
            variant_id=v["variant_id"], family=v["family"], rule=v["rule"],
            mask_sig=msig, disc_n=st_res["disc_n"], disc_hits=st_res["disc_hits"],
            disc_hit=st_res["disc_hit"], disc_wilson_lo=st_res["disc_wilson_lo"],
            disc_games=st_res["disc_games"], disc_dates=st_res["disc_dates"],
            disc_game_hit=st_res["disc_game_hit"],
            disc_game_wilson_lo=st_res["disc_game_wilson_lo"],
            p_cons_97=st_res["p_cons_by_p0"]["0.97"],
            p_binom_97=st_res["p_binom_by_p0"]["0.97"],
            p_game_97=st_res["p_game_by_p0"]["0.97"],
            p_date_97=st_res["p_date_by_p0"]["0.97"],
            p_cons_80=st_res["p_cons_by_p0"]["0.8"],
            p_binom_80=st_res["p_binom_by_p0"]["0.8"],
            p_game_80=st_res["p_game_by_p0"]["0.8"],
            p_date_80=st_res["p_date_by_p0"]["0.8"],
            folds=st_res["folds"], spec=v["spec"],
        )
        for f in ("F1", "F2", "F3"):
            fv = st_res["folds"].get(f, dict(n=0, hit=float("nan"), games=0,
                                             game_hit=float("nan")))
            row[f + "_n"] = fv["n"]
            row[f + "_hit"] = fv["hit"]
            row[f + "_games"] = fv["games"]
            row[f + "_game_hit"] = fv["game_hit"]
            row["folds"].setdefault(f, fv)
        ledger.append(row)

    n = len(ledger)
    for hyp, pcol in [("97", "p_cons_97"), ("80", "p_cons_80")]:
        pv = np.array([r[pcol] for r in ledger], dtype=float)
        qval, rej = P.bh_adjust(pv)
        for r, qv, ok in zip(ledger, qval, rej):
            r["bh_q_" + hyp] = float(qv)
            r["bh_pass_" + hyp] = bool(ok)
            r["bonf_global_pass_" + hyp] = bool(r[pcol] <= 0.10 / n)
            r["bonf_global_2hyp_pass_" + hyp] = bool(r[pcol] <= 0.10 / (2 * n))
        for fam in sorted(set(r["family"] for r in ledger)):
            idx = [i for i, r in enumerate(ledger) if r["family"] == fam]
            pv_f = np.array([ledger[i][pcol] for i in idx], dtype=float)
            q_f, rej_f = P.bh_adjust(pv_f)
            for j, i in enumerate(idx):
                ledger[i]["bh_family_q_" + hyp] = float(q_f[j])
                ledger[i]["bh_family_pass_" + hyp] = bool(rej_f[j])
                ledger[i]["bonf_family_pass_" + hyp] = bool(ledger[i][pcol] <= 0.10 / len(idx))

    def fold_ok(r, c, hit_bar):
        f_ok = [v for v in r["folds"].values() if v["games"] >= c["fold_game_n_min"]]
        cnt = sum(1 for v in f_ok if v["game_hit"] >= hit_bar)
        mn = min((v["game_hit"] for v in f_ok), default=float("nan"))
        return cnt, mn

    near_cands = []
    for r in ledger:
        c = FREEZE["near97"]
        cnt, mn = fold_ok(r, c, c["fold_game_hit_min"])
        if (r["disc_games"] >= c["game_n_min"] and r["disc_dates"] >= c["dates_min"]
                and r["disc_hit"] >= c["hit_min"] and r["disc_game_hit"] >= c["game_hit_min"]
                and cnt >= c["fold_ok_count_min"]
                and (not math.isnan(mn)) and mn >= c["min_fold_game_hit_min"]):
            near_cands.append(r)
    near_cands.sort(key=lambda r: (r["disc_games"], r["disc_hit"], r["disc_n"]), reverse=True)
    near_bh = [r for r in near_cands if r["bh_pass_97"]]
    near_frozen, seen = [], set()
    for r in near_bh + near_cands:
        if len(near_frozen) >= FREEZE["near97"]["max_unique_freeze"]:
            break
        if r["mask_sig"] in seen:
            continue
        seen.add(r["mask_sig"])
        near_frozen.append(r)

    band_cands = []
    for r in ledger:
        c = FREEZE["band80"]
        cnt, mn = fold_ok(r, c, 0.80)
        if (r["disc_n"] >= c["n_min"] and r["disc_games"] >= c["game_n_min"]
                and r["disc_dates"] >= c["dates_min"]
                and c["hit_lo"] <= r["disc_hit"] <= c["hit_hi"]
                and c["game_hit_lo"] <= r["disc_game_hit"] <= c["game_hit_hi"]
                and r["disc_wilson_lo"] >= c["wilson_lo_min"]
                and r["disc_game_wilson_lo"] >= c["game_wilson_lo_min"]
                and cnt >= c["fold_ok_count_min"]
                and (not math.isnan(mn)) and mn >= c["min_fold_game_hit_min"]
                and ((not c["require_bh_global"]) or r["bh_pass_80"])):
            band_cands.append(r)
    band_cands.sort(key=lambda r: (r["disc_games"], r["disc_hit"], r["disc_n"]), reverse=True)
    band_frozen, seen = [], set()
    for r in band_cands:
        if len(band_frozen) >= FREEZE["band80"]["max_unique_freeze"]:
            break
        if r["mask_sig"] in seen:
            continue
        seen.add(r["mask_sig"])
        band_frozen.append(r)

    def pack_frozen(rows, tier):
        out = []
        for r in rows:
            mask = P.rule_mask(st, r["spec"])
            ps = P.price_stats(st, qd, mask)
            out.append(dict(
                tier=tier, variant_id=r["variant_id"], family=r["family"], rule=r["rule"],
                spec=r["spec"], mask_sig=r["mask_sig"],
                disc_n=r["disc_n"], disc_hits=r["disc_hits"], disc_hit=r["disc_hit"],
                disc_wilson_lo=r["disc_wilson_lo"], disc_games=r["disc_games"],
                disc_dates=r["disc_dates"], disc_game_hit=r["disc_game_hit"],
                disc_game_wilson_lo=r["disc_game_wilson_lo"],
                p_cons_97=r["p_cons_97"], bh_q_97=r["bh_q_97"], bh_pass_97=r["bh_pass_97"],
                p_cons_80=r["p_cons_80"], bh_q_80=r["bh_q_80"], bh_pass_80=r["bh_pass_80"],
                folds=r["folds"],
                disc_price=dict(n=ps["pn"], games=ps["pg"], dates=ps["pd"],
                                hit=ps["phit"], ask=ps["pask"], diff=ps["pdiff"]),
            ))
        return out

    frozen = dict(
        generated="discovery-only; holdout untouched at freeze time",
        freeze_criteria=FREEZE,
        near97_frozen=pack_frozen(near_frozen, "near97"),
        band80_frozen=pack_frozen(band_frozen, "band80"),
    )
    with open(os.path.join(WORK, "frozen_refill2.json"), "w") as f:
        json.dump(frozen, f, indent=1, default=str)

    cols = ["variant_id", "family", "rule", "mask_sig", "disc_n", "disc_hits", "disc_hit",
            "disc_wilson_lo", "disc_games", "disc_dates", "disc_game_hit",
            "disc_game_wilson_lo", "p_cons_97", "p_binom_97", "p_game_97", "p_date_97",
            "bh_q_97", "bh_pass_97", "bonf_global_pass_97", "bh_family_q_97",
            "bh_family_pass_97", "p_cons_80", "bh_q_80", "bh_pass_80",
            "bonf_global_pass_80", "bh_family_q_80", "bh_family_pass_80",
            "F1_n", "F1_hit", "F1_games", "F1_game_hit",
            "F2_n", "F2_hit", "F2_games", "F2_game_hit",
            "F3_n", "F3_hit", "F3_games", "F3_game_hit", "spec"]
    with open(os.path.join(WORK, "ledger_discovery_refill2.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for r in ledger:
            rr = dict(r)
            rr["spec"] = json.dumps(r["spec"], sort_keys=True)
            w.writerow(rr)

    def fam_counts(hyp):
        return {fam: int(sum(1 for r in ledger if r["family"] == fam and r["bh_pass_" + hyp]))
                for fam in sorted(set(r["family"] for r in ledger))}

    summary = dict(
        data_meta=meta, price_meta=qmeta,
        n_states=st["n"], n_games=len(st["event_ids"]), n_dates=len(st["dates"]),
        variant_count=len(ledger),
        families={f: sum(1 for r in ledger if r["family"] == f)
                  for f in sorted(set(r["family"] for r in ledger))},
        hypotheses_per_variant=2, total_hypothesis_tests=2 * len(ledger),
        bh_pass_97_total=sum(1 for r in ledger if r["bh_pass_97"]),
        bh_pass_97_by_family=fam_counts("97"),
        bonf_family_97_total=sum(1 for r in ledger if r["bonf_family_pass_97"]),
        bonf_global_97_total=sum(1 for r in ledger if r["bonf_global_pass_97"]),
        bonf_global_2hyp_97_total=sum(1 for r in ledger if r["bonf_global_2hyp_pass_97"]),
        bh_pass_80_total=sum(1 for r in ledger if r["bh_pass_80"]),
        bh_pass_80_by_family=fam_counts("80"),
        bonf_family_80_total=sum(1 for r in ledger if r["bonf_family_pass_80"]),
        bonf_global_80_total=sum(1 for r in ledger if r["bonf_global_pass_80"]),
        bonf_global_2hyp_80_total=sum(1 for r in ledger if r["bonf_global_2hyp_pass_80"]),
        near97_criteria_param=len(near_cands), near97_bh_pass=len(near_bh),
        near97_frozen_unique=len(near_frozen),
        near97_frozen=[(r["variant_id"], r["family"], r["rule"], r["disc_games"],
                        round(r["disc_hit"], 4), round(r["disc_game_hit"], 4),
                        round(r["p_cons_97"], 4)) for r in near_frozen],
        band80_criteria_param=len(band_cands), band80_frozen_unique=len(band_frozen),
        band80_frozen=[(r["variant_id"], r["family"], r["rule"], r["disc_games"],
                        round(r["disc_hit"], 4), round(r["disc_game_hit"], 4),
                        round(r["p_cons_80"], 6), round(r["bh_q_80"], 4)) for r in band_frozen],
        runtime_s=round(time.time() - t0, 2),
        maxrss_mb=round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1),
    )
    with open(os.path.join(WORK, "discovery_summary_refill2.json"), "w") as f:
        json.dump(summary, f, indent=1, default=str)

    print("HYPOTHESIS TESTS: variants", len(ledger), "x2 =", 2 * len(ledger))
    print("H97 BH pass total", summary["bh_pass_97_total"], "by fam", summary["bh_pass_97_by_family"])
    print("H80 BH pass total", summary["bh_pass_80_total"], "by fam", summary["bh_pass_80_by_family"])
    print("NEAR97 criteria param", len(near_cands), "bh", len(near_bh),
          "frozen unique", len(near_frozen))
    for x in summary["near97_frozen"]:
        print("  NEAR97", x)
    print("BAND80 criteria param", len(band_cands), "frozen unique", len(band_frozen))
    for x in summary["band80_frozen"]:
        print("  BAND80", x)
    print("runtime_s", summary["runtime_s"], "maxrss_mb", summary["maxrss_mb"])


if __name__ == "__main__":
    main()
