#!/usr/bin/env python3
"""FBQ-FS-20261228-1733-0021 (V2): exact inverse-side near-miss audit and
walk-forward selector robustness on real Kalshi period quotes.
"""
import os
import sys
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

IN_DIR = Path(os.environ["AGENT37_INPUT_DIR"])
OUT_DIR = Path(os.environ["AGENT37_OUTPUT_DIR"])
OUT_DIR.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(IN_DIR))
import period_loader as PL  # noqa: E402

PL.PERIOD_DIR = str(IN_DIR / "periods")
STUDY = "FBQ-FS-20261228-1733-0021"
FOLDS = [
    ("F1", "2026-11-30", "2026-12-01", "2026-12-10"),
    ("F2", "2026-12-10", "2026-12-11", "2026-12-18"),
    ("F3", "2026-12-18", "2026-12-19", "2026-12-26"),
]
BANDS = [(0.85, 0.87, "85-87"), (0.87, 0.90, "87-90"),
         (0.90, 0.93, "90-93"), (0.93, 0.95, "93-95")]
EARLY = {"1Q", "1H", "1P"}
RNG = np.random.default_rng(20261228)


def bh(p):
    a = np.asarray(p, dtype=float)
    n = len(a)
    if not n:
        return []
    o = np.argsort(a)
    r = a[o]
    q = np.empty(n)
    run = 1.0
    for i in range(n - 1, -1, -1):
        run = min(run, r[i] * n / (i + 1))
        q[i] = min(1.0, run)
    out = np.empty(n)
    out[o] = q
    return out.tolist()


def metrics(price, y, dates, games, B=0):
    p = np.asarray(price, float)
    yy = np.asarray(y, float)
    if len(p) == 0:
        return None
    fee = PL.kalshi_fee_1(p)
    post = (yy - p - fee) / (p + fee)
    cap = (p + fee) / p
    capital = float(cap.sum())
    roi = float(post.sum() / capital)
    d = pd.DataFrame({"date": np.asarray(dates), "post": post, "cap": cap})
    dg = d.groupby("date").agg(post=("post", "sum"), cap=("cap", "sum"))
    droi = (dg["post"] / dg["cap"]).to_numpy(float)
    D = len(droi)
    t = float(np.mean(droi) / (np.std(droi, ddof=1) / math.sqrt(D))) if D >= 3 and np.std(droi, ddof=1) > 1e-12 else 0.0
    pv = float(stats.t.sf(t, df=D - 1)) if D >= 3 else 1.0
    g = pd.DataFrame({"game": np.asarray(games), "post": post, "cap": cap}).groupby("game").agg(post=("post", "sum"), cap=("cap", "sum"))
    groi = (g["post"] / g["cap"]).to_numpy(float)
    G = len(groi)
    gt = float(np.mean(groi) / (np.std(groi, ddof=1) / math.sqrt(G))) if G >= 3 and np.std(groi, ddof=1) > 1e-12 else 0.0
    res = dict(n=int(len(p)), dates=D, games=G, mean_price=float(p.mean()),
               hit=float(yy.mean()), hit_minus_price_pp=float((yy.mean() - p.mean()) * 100),
               roi_post_fee=roi, date_t=t, date_p=pv, game_t=gt,
               brier=float(np.mean((p - yy) ** 2)), mean_fee=float(fee.mean()))
    if B and D >= 3:
        udates = np.unique(dates)
        idx = {d: np.where(np.asarray(dates) == d)[0] for d in udates}
        boot = np.empty(B)
        for b in range(B):
            pick = RNG.choice(udates, size=D, replace=True)
            ii = np.concatenate([idx[x] for x in pick])
            boot[b] = post[ii].sum() / cap[ii].sum()
        res["boot_roi_lo95"] = float(np.quantile(boot, 0.025))
        res["boot_roi_hi95"] = float(np.quantile(boot, 0.975))
    return res


def band_of(p):
    for lo, hi, lab in BANDS:
        if lo <= p < hi:
            return lab
    return None


def main():
    df = PL.load_period_panel()
    assert df["et_date"].max() <= "2026-12-26"
    assert (df["quote_ts"] < df["tip_ts"]).all()
    df = df[df["spread"] <= 0.05].copy()
    df["fold"] = ""
    for fid, _, ts, te in FOLDS:
        df.loc[(df["et_date"] >= ts) & (df["et_date"] <= te), "fold"] = fid

    frames = []
    for side, price, y, inv_price, inv_y in [
        ("YES", df["ask"].to_numpy(float), df["y"].to_numpy(float),
         1.0 - df["bid"].to_numpy(float), 1 - df["y"].to_numpy(float)),
        ("NO", 1.0 - df["bid"].to_numpy(float), 1 - df["y"].to_numpy(float),
         df["ask"].to_numpy(float), df["y"].to_numpy(float)),
    ]:
        t = df.copy()
        t["side"] = side
        t["price"] = price
        t["y"] = y
        t["inv_price"] = inv_price
        t["inv_y"] = inv_y
        frames.append(t)
    legs = pd.concat(frames, ignore_index=True)
    legs["band"] = [band_of(x) for x in legs["price"]]
    legs = legs[legs["band"].notna()].copy()
    inv_fee = PL.kalshi_fee_1(legs["inv_price"].to_numpy(float))
    legs["inv_post"] = (legs["inv_y"] - legs["inv_price"] - inv_fee) / (legs["inv_price"] + inv_fee)
    legs["hi_post"] = (legs["y"] - legs["price"] - PL.kalshi_fee_1(legs["price"].to_numpy(float))) / \
                      (legs["price"] + PL.kalshi_fee_1(legs["price"].to_numpy(float)))
    legs["is_early"] = legs["period"].isin(EARLY)

    def pair_metrics(g, boot=False):
        hi = metrics(g["price"], g["y"], g["et_date"], g["game_key"], B=500 if boot else 0)
        inv = metrics(g["inv_price"], g["inv_y"], g["et_date"], g["game_key"], B=0)
        diff = g["hi_post"].to_numpy(float) - g["inv_post"].to_numpy(float)
        d = pd.DataFrame({"date": g["et_date"].to_numpy(), "diff": diff})
        dg = d.groupby("date")["diff"].mean().to_numpy(float)
        t = float(np.mean(dg) / (np.std(dg, ddof=1) / math.sqrt(len(dg)))) if len(dg) >= 3 and np.std(dg, ddof=1) > 1e-12 else 0.0
        return dict(hi=hi, exact_inverse=inv, paired_roi_diff=float(np.mean(diff)),
                    paired_date_t=t, paired_date_p=float(stats.t.sf(t, df=len(dg) - 1)) if len(dg) >= 3 else 1.0)

    # 1. All base cells: hi side + exact same-ticker inverse on OOS folds
    cells = []
    for key, g in legs.groupby(["sport", "period", "mtype", "band", "side"]):
        if len(g) < 45 or g["et_date"].nunique() < 6:
            continue
        tr = g[g["et_date"] <= FOLDS[-1][1]]
        oos = g[g["fold"] != ""]
        if len(oos) < 30 or oos["et_date"].nunique() < 6:
            continue
        tr_m = metrics(tr["price"], tr["y"], tr["et_date"], tr["game_key"])
        near_miss = bool(tr_m and tr_m["n"] >= 30 and tr_m["roi_post_fee"] > 0 and tr_m["date_t"] < 3.0)
        pm = pair_metrics(oos)
        cells.append(dict(cell="|".join(map(str, key)), sport=key[0], period=key[1],
                          mtype=key[2], band=key[3], side=key[4],
                          early=bool(g["is_early"].iloc[0]), near_miss_train=near_miss,
                          train_roi=tr_m["roi_post_fee"], train_t=tr_m["date_t"], train_n=tr_m["n"],
                          oos=pm["hi"], exact_inverse=pm["exact_inverse"],
                          paired_roi_diff=pm["paired_roi_diff"],
                          paired_date_t=pm["paired_date_t"], paired_date_p=pm["paired_date_p"]))
    q = bh([c["paired_date_p"] for c in cells])
    for c, qq in zip(cells, q):
        c["paired_bh_q"] = float(qq)
    cells.sort(key=lambda c: c["oos"]["roi_post_fee"], reverse=True)

    # 2. Walk-forward near-miss selector (strict train-only selection)
    sel_rows = []
    fold_summaries = []
    for fid, tr_end, ts, te in FOLDS:
        train = legs[legs["et_date"] <= tr_end]
        test = legs[(legs["fold"] == fid)]
        cand = []
        for key, g in train.groupby(["sport", "period", "mtype", "band", "side"]):
            if len(g) < 25 or g["et_date"].nunique() < 5:
                continue
            m = metrics(g["price"], g["y"], g["et_date"], g["game_key"])
            if m["roi_post_fee"] > 0 and m["date_t"] < 3.0:
                cand.append((key, m["roi_post_fee"], m["date_t"]))
        cand.sort(key=lambda x: x[1], reverse=True)
        top = [x[0] for x in cand[:8]]
        te_sel = pd.concat([test[(test["sport"] == k[0]) & (test["period"] == k[1]) &
                                 (test["mtype"] == k[2]) & (test["band"] == k[3]) &
                                 (test["side"] == k[4])] for k in top], ignore_index=True) if top else test.iloc[0:0]
        if len(te_sel):
            pm = pair_metrics(te_sel)
        else:
            pm = None
        fold_summaries.append(dict(fold=fid, train_end=tr_end, n_candidates=len(cand),
                                   selected=len(top), n_test_legs=int(len(te_sel)),
                                   hi=pm["hi"] if pm else None,
                                   exact_inverse=pm["exact_inverse"] if pm else None,
                                   paired_roi_diff=pm["paired_roi_diff"] if pm else None))
        if len(te_sel):
            sel_rows.append(te_sel)
    sel_all = pd.concat(sel_rows, ignore_index=True) if sel_rows else legs.iloc[0:0]
    sel_summary = pair_metrics(sel_all, boot=True) if len(sel_all) else None

    # 3. Robustness on top candidate + early-period benchmark
    targets = ["NBA|3Q|TOTAL|85-87|YES", "NBA|1H|TEAMTOTAL|85-87|YES",
               "NBA|1H|TEAMTOTAL|87-90|YES", "NBA|1Q|TOTAL|90-93|YES"]
    robust = []
    for cname in targets:
        parts = cname.split("|")
        g = legs[(legs["sport"] == parts[0]) & (legs["period"] == parts[1]) &
                 (legs["mtype"] == parts[2]) & (legs["band"] == parts[3]) & (legs["side"] == parts[4])]
        oos = g[g["fold"] != ""]
        if len(oos) < 10:
            continue
        pm = pair_metrics(oos, boot=True)
        dates = sorted(oos["et_date"].unique())
        loo = []
        for d in dates:
            gd = oos[oos["et_date"] != d]
            loo.append(metrics(gd["price"], gd["y"], gd["et_date"], gd["game_key"])["date_t"])
        r = dict(cell=cname, oos=pm["hi"], exact_inverse=pm["exact_inverse"],
                 paired_roi_diff=pm["paired_roi_diff"], paired_date_t=pm["paired_date_t"],
                 leave_one_date_out_t_min=float(min(loo)), leave_one_date_out_t_max=float(max(loo)),
                 fold_test_roi={fid: (metrics(oos[oos["fold"] == fid]["price"],
                                              oos[oos["fold"] == fid]["y"],
                                              oos[oos["fold"] == fid]["et_date"],
                                              oos[oos["fold"] == fid]["game_key"])["roi_post_fee"]
                                 if len(oos[oos["fold"] == fid]) else None)
                                for fid, *_ in FOLDS})
        robust.append(r)

    out = dict(study=STUDY, phase="V2_exact_inverse", generated_utc=pd.Timestamp.now(tz="UTC").isoformat(),
               guardrails=dict(max_date="2026-12-26", real_asks_only=True, synthetic_ask_used=False,
                               maker_roi_claim=False, exact_inverse="same ticker opposite side at 1-bid/ask",
                               fee="exact Kalshi taker ceil(0.07*p*(1-p)*100)/100 per contract",
                               split="3 expanding ET-date folds (train-only near-miss selection)"),
               n_base_cells=len(cells),
               near_miss_cells=int(sum(1 for c in cells if c["near_miss_train"])),
               top_cells=cells,
               top_early_cells=[c for c in cells if c["early"]],
               top_near_miss_cells=[c for c in cells if c["near_miss_train"]],
               walk_forward_selector=dict(folds=fold_summaries, pooled_oos=sel_summary),
               robustness_targets=robust)
    (OUT_DIR / "result_v2.json").write_text(json.dumps(out, indent=2, default=str))

    lines = ["# V2 exact inverse summary", "",
             f"base cells={len(cells)} near_miss_train={out['near_miss_cells']}", "",
             "## Top near-miss train cells (OOS hi vs exact same-ticker inverse)",
             "| cell | n | hi roi | hi t | inverse roi | inverse price | paired diff | paired t | paired q |",
             "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for c in [x for x in cells if x["near_miss_train"]][:15]:
        h, iv = c["oos"], c["exact_inverse"]
        lines.append(f"| {c['cell']} | {h['n']} | {h['roi_post_fee']*100:+.2f}% | {h['date_t']:.2f} | {iv['roi_post_fee']*100:+.2f}% | {iv['mean_price']:.3f} | {c['paired_roi_diff']*100:+.2f}pp | {c['paired_date_t']:.2f} | {c['paired_bh_q']:.3g} |")
    lines += ["", "## Walk-forward top-8 near-miss selector",
              "| fold | cands | legs | hi roi | hi t | inverse roi |", "|---|---:|---:|---:|---:|---:|"]
    for f in fold_summaries:
        h = f["hi"]; iv = f["exact_inverse"]
        lines.append(f"| {f['fold']} | {f['n_candidates']} | {f['n_test_legs']} | {(h['roi_post_fee']*100 if h else 0):+.2f}% | {(h['date_t'] if h else 0):.2f} | {(iv['roi_post_fee']*100 if iv else 0):+.2f}% |")
    s = sel_summary
    if s:
        lines += ["", f"Pooled selector OOS: n={s['hi']['n']} hi roi={s['hi']['roi_post_fee']*100:+.2f}% "
                  f"boot95=[{s['hi']['boot_roi_lo95']*100:+.2f}%,{s['hi']['boot_roi_hi95']*100:+.2f}%] "
                  f"date_t={s['hi']['date_t']:.2f} | exact inverse roi={s['exact_inverse']['roi_post_fee']*100:+.2f}%"]
    lines += ["", "## Robustness targets", "| cell | n | roi | boot95 | date_t | game_t | LOO t range | inverse roi |",
              "|---|---:|---:|---|---:|---:|---:|---:|"]
    for r in robust:
        h = r["oos"]
        lines.append(f"| {r['cell']} | {h['n']} | {h['roi_post_fee']*100:+.2f}% | [{h['boot_roi_lo95']*100:+.2f}%,{h['boot_roi_hi95']*100:+.2f}%] | {h['date_t']:.2f} | {h['game_t']:.2f} | [{r['leave_one_date_out_t_min']:.2f},{r['leave_one_date_out_t_max']:.2f}] | {r['exact_inverse']['roi_post_fee']*100:+.2f}% |")
    (OUT_DIR / "summary_v2.md").write_text("\n".join(lines) + "\n")
    print("V2 DONE", len(cells), "near_miss", out["near_miss_cells"])


if __name__ == "__main__":
    main()
