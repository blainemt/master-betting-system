"""CLA-838 post-mortem analysis (research only; reads extracts, writes JSON beside itself).

Input : CLA-838_scripts/tl838.jsonl  (9,786 ticket-legs, 254 settled Kalshi combos, Dec 1-26 2026,
        built from CLA-758_scripts/legs758.jsonl with CLA-794 v1 (t1/e1) and v2 (t2/e2) tiers).
Output: CLA-838_scripts/a838_results.json
No database, no network, no result for any game dated Dec 27 2026 or later (filtered by game token).
"""
import json, math, collections, os, re

HERE = os.path.dirname(os.path.abspath(__file__))
PASS = {"A", "B", "F"}
SEALED = re.compile(r"26DEC(2[7-9]|3[01])")


def load():
    rows = [json.loads(l) for l in open(os.path.join(HERE, "tl838.jsonl"))]
    rows = [r for r in rows if not SEALED.search(r["leg"]) and r["d"] <= "2026-12-26"]
    return rows


def cl_z(rows, pkey="a"):
    """mean(y-p) and game-clustered z."""
    if not rows:
        return None
    g = collections.defaultdict(float)
    for r in rows:
        g[r["g"]] += r["y"] - r[pkey]
    s = sum(g.values())
    v = sum(x * x for x in g.values())
    n = len(rows)
    return {"n": n, "games": len(g), "hit": round(sum(r["y"] for r in rows) / n, 4),
            "p": round(sum(r[pkey] for r in rows) / n, 4),
            "gap_pp": round(100 * s / n, 2), "z": round(s / math.sqrt(v), 2) if v > 0 else None,
            "brier": round(sum((r["y"] - r[pkey]) ** 2 for r in rows) / n, 4)}


def block_reason(r):
    return r["t2"]


def main():
    rows = load()
    out = {}
    # dedupe check: one row per ticket-leg
    tickets = collections.defaultdict(list)
    for r in rows:
        tickets[r["c"]].append(r)
    out["n_ticket_legs"] = len(rows)
    out["n_tickets"] = len(tickets)
    out["n_unique_legs"] = len({r["leg"] for r in rows})
    wins = [c for c, L in tickets.items() if all(x["y"] == 1 for x in L)]
    out["ticket_wins"] = len(wins)
    out["ticket_wins_list"] = [{"c": c[-12:], "tag": tickets[c][0]["tag"], "n": len(tickets[c]),
                               "pia": math.prod(x["a"] for x in tickets[c])} for c in wins]

    # ---------- 1. leg-level two-sided confusion of the v2 gate (ticket-leg weighted and unique) ----------
    def confusion(rs):
        c = collections.Counter()
        for r in rs:
            c[("PASS" if r["t2"] in PASS else "BLOCK", r["y"])] += 1
        return {"pass_hit": c[("PASS", 1)], "pass_miss": c[("PASS", 0)],
                "block_hit": c[("BLOCK", 1)], "block_miss": c[("BLOCK", 0)]}
    uniq = {}
    for r in rows:
        uniq.setdefault(r["leg"], r)
    U = list(uniq.values())
    out["confusion_ticketlegs"] = confusion(rows)
    out["confusion_unique"] = confusion(U)
    out["confusion_unique_pregame"] = confusion([r for r in U if not r["live"]])

    # by v2 tier, unique legs, pregame vs live
    tiers = {}
    for ph in ("pre", "live"):
        sub = [r for r in U if r["live"] == (ph == "live")]
        for t in sorted({r["t2"] for r in sub}):
            tiers[ph + "|" + t] = cl_z([r for r in sub if r["t2"] == t])
    out["tier_unique"] = tiers

    # ---------- 2. miss attribution on tickets ----------
    att = collections.Counter()
    ticket_rows = []
    for c, L in tickets.items():
        miss = [x for x in L if x["y"] == 0]
        mp = [x for x in miss if x["t2"] in PASS]
        mb = [x for x in miss if x["t2"] not in PASS]
        for x in miss:
            att[x["t2"]] += 1
        ticket_rows.append({"c": c, "tag": L[0]["tag"], "d": L[0]["d"], "n": len(L),
                            "npass": sum(x["t2"] in PASS for x in L),
                            "miss": len(miss), "miss_pass": len(mp), "miss_block": len(mb),
                            "pia": math.prod(x["a"] for x in L),
                            "live_share": sum(x["live"] for x in L) / len(L),
                            "y": int(not miss)})
    out["miss_attribution_ticketlegs"] = dict(att.most_common())
    T = ticket_rows
    out["tickets_by_miss_count"] = dict(sorted(collections.Counter(t["miss"] for t in T).items()))
    out["tickets_one_miss"] = sum(t["miss"] == 1 for t in T)
    out["tickets_all_misses_blocked"] = sum(t["miss"] > 0 and t["miss_pass"] == 0 for t in T)
    out["tickets_any_pass_miss"] = sum(t["miss_pass"] > 0 for t in T)
    out["one_miss_tickets_by_tier_of_miss"] = dict(collections.Counter(
        [x["t2"] for c, L in tickets.items() for x in L if x["y"] == 0
         and sum(1 - z["y"] for z in L) == 1]).most_common())

    # ---------- 3. ticket calibration: realized wins vs product of asks ----------
    exp_wins = sum(t["pia"] for t in T)
    out["ticket_calibration"] = {"tickets": len(T), "wins": sum(t["y"] for t in T),
                                 "sum_prod_ask": round(exp_wins, 3)}
    # leg-level realized-to-priced ratio by v2 class group, unique pregame legs
    def ratio(rs):
        h = sum(r["y"] for r in rs); a = sum(r["a"] for r in rs)
        return (h / a) if a else None
    # ---------- 4. counterfactual replacement ----------
    # CF0: actual. CF1: each BLOCK leg replaced by a PASS-tier leg of identical ask whose hit
    # probability is ask * R_pass (R_pass = realized/priced ratio of PASS pregame legs, measured on
    # dates strictly before the ticket date -> walk-forward). Passing legs keep their realized y.
    # CF2: same but blocked legs priced at their own class realized ratio (sanity: should ~ actual).
    dates = sorted({r["d"] for r in rows})
    def wf_ratio(d, sel):
        prior = [r for r in U if r["d"] < d and not r["live"] and sel(r)]
        if len(prior) < 30:
            return None, len(prior)
        return ratio(prior), len(prior)
    cf = []
    for t in T:
        L = tickets[t["c"]]
        Rp, npri = wf_ratio(t["d"], lambda r: r["t2"] in PASS)
        Rb, _ = wf_ratio(t["d"], lambda r: r["t2"] not in PASS)
        pass_ok = all(x["y"] == 1 for x in L if x["t2"] in PASS)
        blk = [x for x in L if x["t2"] not in PASS]
        if Rp is None:
            continue
        p1 = (1.0 if pass_ok else 0.0) * math.prod(min(0.995, x["a"] * Rp) for x in blk)
        p2 = (1.0 if pass_ok else 0.0) * math.prod(min(0.995, x["a"] * Rb) for x in blk)
        pall = math.prod(min(0.995, x["a"] * Rb) for x in L)
        cf.append({"c": t["c"][-10:], "d": t["d"], "n": t["n"], "nblk": len(blk), "Rp": round(Rp, 4),
                   "Rb": round(Rb, 4), "npri": npri, "pass_ok": pass_ok, "p_cf1": p1, "p_cf2": p2,
                   "p_blockrate_all": pall, "pia": t["pia"], "y": t["y"]})
    out["cf_tickets_scored"] = len(cf)
    out["cf_sum"] = {"actual_wins": sum(c["y"] for c in cf),
                     "E_wins_cf1_replace_blocked_with_pass_rate": round(sum(c["p_cf1"] for c in cf), 3),
                     "E_wins_cf2_blocked_at_block_rate": round(sum(c["p_cf2"] for c in cf), 3),
                     "E_wins_all_at_block_rate": round(sum(c["p_blockrate_all"] for c in cf), 3),
                     "sum_prod_ask": round(sum(c["pia"] for c in cf), 3),
                     "tickets_pass_legs_all_hit": sum(c["pass_ok"] for c in cf)}
    out["cf_ratio_path"] = sorted({(c["d"], c["Rp"], c["Rb"], c["npri"]) for c in cf})
    # ---------- 5. v1 -> v2 admissions (two-sided: what v2 lets in) ----------
    adm = [r for r in U if r["t1"] not in PASS and r["t2"] in PASS]
    rej = [r for r in U if r["t1"] in PASS and r["t2"] not in PASS]
    out["v2_admitted"] = cl_z(adm)
    out["v2_admitted_by_from"] = {k: cl_z([r for r in adm if r["t1"] == k]) for k in sorted({r["t1"] for r in adm})}
    out["v2_admitted_by_cls"] = {k: cl_z([r for r in adm if r["cls"] == k]) for k in sorted({r["cls"] for r in adm})}
    out["v2_rejected"] = cl_z(rej)
    # ---------- 6. F-tier bypass: 98c+ legs that carry a standing-order class ----------
    F = [r for r in U if r["t2"] == "F"]
    out["F_by_cls_sport"] = {k: cl_z([r for r in F if (r["cls"] + "|" + r["s"]) == k])
                             for k in sorted({r["cls"] + "|" + r["s"] for r in F})}
    # ---------- 7. pass-tier legs that missed: full list (the gate's false passes) ----------
    out["false_passes"] = [{k: r[k] for k in ("d", "leg", "a", "e2", "t2", "cls", "live", "inj", "mp")}
                           for r in U if r["t2"] in PASS and r["y"] == 0]
    # ---------- 8. class-group calibration (pregame unique) ----------
    def grp(r):
        if r["s"] == "ncaab":
            return "NCAAB"
        if r["cls"] in ("TT_no", "GT_no"):
            return "TOTAL_NO"
        if r["cls"] == "SPR_no":
            return "SPREAD_NO"
        if r["cls"] == "PROT_YES":
            return "PROT_YES_96+" if r["a"] >= 0.96 else ("PROT_YES_90-95" if r["a"] >= 0.90 else "PROT_YES_<90")
        return r["cls"]
    pre = [r for r in U if not r["live"]]
    out["group_pre"] = {k: cl_z([r for r in pre if grp(r) == k]) for k in sorted({grp(r) for r in pre})}
    live = [r for r in U if r["live"]]
    out["group_live"] = {k: cl_z([r for r in live if grp(r) == k]) for k in sorted({grp(r) for r in live})}
    # ---------- 9. walk-forward by fold for the key cells ----------
    folds = [("F1", "2026-12-01", "2026-12-10"), ("F2", "2026-12-11", "2026-12-17"), ("F3", "2026-12-18", "2026-12-26")]
    out["fold_cells"] = {}
    for k in ("TOTAL_NO", "SPREAD_NO", "PROT_YES_96+", "PROT_YES_90-95", "PROT_YES_<90", "PROP_YES", "PROP_NO_CEIL"):
        out["fold_cells"][k] = {f: cl_z([r for r in pre if grp(r) == k and lo <= r["d"] <= hi]) for f, lo, hi in folds}
    with open(os.path.join(HERE, "a838_results.json"), "w") as f:
        json.dump(out, f, indent=1, default=str)
    with open(os.path.join(HERE, "cf_tickets.jsonl"), "w") as f:
        for c in cf:
            f.write(json.dumps(c) + "\n")


if __name__ == "__main__":
    main()
