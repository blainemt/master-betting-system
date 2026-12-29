#!/usr/bin/env python3
"""CLA-475 niche-repo post-mortem shadow writer (research prototype, NOT EXECUTED).

Port of the jq stages in README.md (stage 1 = rows475.jsonl, pass 2 = ticket
counterfactuals, pass 6 = ticket EV audit). Python was not available to the
worker that wrote it, so parity with the jq outputs is unverified; see README.md
for the expected counts.

Audit-only: no field here changes a leg probability, a selection or a stake.
Reads JSONL files only. Never opens a database, never calls Kalshi.

Usage (when Python is allowed):
  python3 cla475_niche_repo_postmortem.py \
      --legs   ../CLA-467_scripts/rows467.jsonl \
      --trk    ../CLA-286_scripts/s4_trk_flags.jsonl \
      --tickets ../CLA-467_scripts/tickets467.jsonl \
      --out-legs  shadow_legs_port.jsonl \
      --out-tickets shadow_tickets_port.jsonl
"""
from __future__ import annotations

import argparse
import json
import math
from collections import defaultdict

SCHEMA_LEG = "cla475.niche_repo_postmortem.leg.v1"
SCHEMA_TICKET = "cla475.niche_repo_postmortem.ticket.v1"

GAP_WARN = 0.02        # N1 (MODEL_GAP_WARN, ask >= 0.80)
GAP_WARN5 = 0.05       # N2
ISO_GAP = 0.02         # N3 / N4
ISO_MIN_TRAIN = 200    # pooled PAV needs this many earlier placed legs
NEW_CAT_N = 30         # N5
CLV_NEG = -0.02        # N6 (post-game only)


def read_jsonl(path):
    with open(path) as fh:
        return [json.loads(line) for line in fh if line.strip()]


def pav(points):
    """Weighted pool-adjacent-violators on [(x, s, n)] sorted by x.

    Returns blocks [{lo, s, n}]; a block is merged while its rate is >= the
    next block's rate (same strict '<' stop rule as the jq stage).
    """
    blocks = []
    for x, s, n in points:
        blocks.append({"lo": x, "s": s, "n": n})
        while len(blocks) >= 2 and not (
            blocks[-2]["s"] / blocks[-2]["n"] < blocks[-1]["s"] / blocks[-1]["n"]
        ):
            b2 = blocks.pop()
            b1 = blocks.pop()
            blocks.append({"lo": b1["lo"], "s": b1["s"] + b2["s"], "n": b1["n"] + b2["n"]})
    return blocks


def iso_predict(blocks, x):
    """Step function: last block whose lo <= x, else the first block."""
    if not blocks:
        return None
    chosen = blocks[0]
    for b in blocks:
        if b["lo"] <= x:
            chosen = b
    return chosen["s"] / chosen["n"]


def unique_legs(rows):
    seen, out = set(), []
    for r in sorted((r for r in rows if r.get("a") is not None), key=lambda r: r["ts"]):
        k = r["tk"] + "|" + r["sd"]
        if k not in seen:
            seen.add(k)
            out.append(r)
    return out


def build_leg_rows(rows, trk):
    close = {t["tk"] + "|" + t["sd"]: t.get("lm") for t in trk}
    uniq = unique_legs(rows)
    dates = sorted({r["d"] for r in rows})
    iso_by_date, np_by_date = {}, {}
    for d in dates:
        prior = [u for u in uniq if u["d"] < d]
        bins = defaultdict(lambda: [0, 0])
        for u in prior:
            if u.get("mdl") is None:
                continue
            b = math.floor(u["mdl"] * 100)
            bins[b][0] += u["y"]
            bins[b][1] += 1
        pts = [(b / 100, s, n) for b, (s, n) in sorted(bins.items())]
        iso_by_date[d] = (pav(pts), sum(n for _, _, n in pts))
        cnt = defaultdict(int)
        for u in prior:
            cnt[u["sport"] + "|" + u["cls"]] += 1
        np_by_date[d] = cnt

    out = []
    for r in rows:
        a, mdl = r.get("a"), r.get("mdl")
        blocks, ntrain = iso_by_date[r["d"]]
        iso = iso_predict(blocks, mdl) if (mdl is not None and ntrain >= ISO_MIN_TRAIN) else None
        gap = (mdl - a) if (mdl is not None and a is not None) else None
        ig = (iso - a) if (iso is not None and a is not None) else None
        lm = close.get(r["tk"] + "|" + r["sd"])
        clv = (lm - a) if (lm is not None and a is not None) else None
        clv_mm = (lm - r["mid"]) if (lm is not None and r.get("mid") is not None) else None
        npr = np_by_date[r["d"]].get(r["sport"] + "|" + r["cls"], 0)
        nf = []
        if gap is not None and a >= 0.80 and gap >= GAP_WARN:
            nf.append("N1_gap2")
        if gap is not None and a >= 0.80 and gap >= GAP_WARN5:
            nf.append("N2_gap5")
        if ig is not None and ig <= -ISO_GAP:
            nf.append("N3_iso_neg")
        if ig is not None and ig >= ISO_GAP:
            nf.append("N4_iso_pos")
        if npr < NEW_CAT_N and r["cls"] != "PROT_FLOOR_YES":
            nf.append("N5_new_cat")
        if clv is not None and clv <= CLV_NEG:
            nf.append("N6_clv_neg_oracle")
        if gap is not None and gap <= -GAP_WARN:
            nf.append("N7_model_under")
        out.append({
            "schema": SCHEMA_LEG, "ticket": r["ticket"], "tk": r["tk"], "sd": r["sd"],
            "d": r["d"], "sport": r["sport"], "cls": r["cls"], "game": r["game"],
            "a": a, "mid": r.get("mid"), "mdl": mdl, "iso_wf": iso,
            "model_gap": gap, "iso_gap": ig, "cell_prior_n": npr,
            "close_mid": lm, "clv_ask_c": None if clv is None else round(100 * clv, 2),
            "clv_mid_c": None if clv_mm is None else round(100 * clv_mm, 2),
            "f": r.get("f", []), "nf": nf, "y": r.get("y"),
            "audit_only": True,
        })
    return out


def lc(n, k):
    if k < 0 or k > n:
        return None
    return math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1)


def ticket_counterfactual(legs, flags):
    by_t = defaultdict(list)
    for r in legs:
        by_t[r["ticket"]].append(r)
    rescued = p_rand = 0.0
    for t in by_t.values():
        L = len(t)
        m = sum(1 for r in t if r["y"] == 0)
        fl = [r for r in t if set(r["f"] + r["nf"]) & set(flags)]
        k, j = len(fl), sum(1 for r in fl if r["y"] == 0)
        if m > 0 and j == m:
            rescued += 1
        if m > 0 and k >= m:
            p_rand += math.exp(lc(L - m, k - m) - lc(L, k))
    return {"flags": flags, "rescued": int(rescued), "rand_rescued": round(p_rand, 2),
            "ratio": round(rescued / (p_rand + 1e-6), 2)}


def ticket_ev_rows(legs, tickets):
    by_t = defaultdict(list)
    for r in legs:
        by_t[r["ticket"]].append(r)
    out = []
    for k in tickets:
        t = by_t.get(k["ticket"], [])
        if k.get("fillmult") is None or not t or any(r["a"] is None or r["mid"] is None for r in t):
            continue
        pm = math.prod(r["mid"] for r in t)
        pmod = math.prod(r["mdl"] if r["mdl"] is not None else r["mid"] for r in t)
        piso = math.prod(r["iso_wf"] if r["iso_wf"] is not None else r["mid"] for r in t)
        out.append({
            "schema": SCHEMA_TICKET, "ticket": k["ticket"], "d": k["d"], "L": len(t),
            "stake_usd": k["stake"], "fill_mult": k["fillmult"],
            "p_mid": pm, "p_model": pmod, "p_iso": piso,
            "ev_mid": pm * k["fillmult"], "ev_model": pmod * k["fillmult"],
            "model_overclaim": pmod / pm if pm > 0 else None,
            "MODEL_EV_GATE_PASS": pmod * k["fillmult"] >= 1.0,
            "MID_EV_GATE_PASS": pm * k["fillmult"] >= 1.0,
            "won": k["won"], "audit_only": True,
        })
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--legs", required=True)
    ap.add_argument("--trk", required=True)
    ap.add_argument("--tickets", required=True)
    ap.add_argument("--out-legs", required=True)
    ap.add_argument("--out-tickets", required=True)
    args = ap.parse_args()
    legs = build_leg_rows(read_jsonl(args.legs), read_jsonl(args.trk))
    tix = ticket_ev_rows(legs, read_jsonl(args.tickets))
    with open(args.out_legs, "w") as fh:
        for r in legs:
            fh.write(json.dumps(r) + "\n")
    with open(args.out_tickets, "w") as fh:
        for r in tix:
            fh.write(json.dumps(r) + "\n")
    s1 = ["G1_prot_sub96", "G2_ncaab", "G3_unprot_yes"]
    for fl in (["G1_prot_sub96"], s1, ["N1_gap2"], ["N3_iso_neg"], ["N4_iso_pos"], ["N5_new_cat"]):
        print(json.dumps(ticket_counterfactual(legs, fl)))


if __name__ == "__main__":
    main()
