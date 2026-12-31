#!/usr/bin/env python3
"""GB200-005 refill pass 1 - red-team of prior candidates + live price comparison.

All reads are derived/read-only extracts. Research only; no DB, no bets, no EDGE/ROI claims.
"""
import csv
import json
import math
import os
import resource
import sys
import time

import numpy as np

WORK = "/workspace/master-betting/research/freebuff_runs/gb200_005_refill1_work"
sys.path.insert(0, WORK)
import prep_lib as P

PRIOR_DIR = "/workspace/master-betting/research/freebuff_runs"


def subset_eval(states, mask, exclude_event=None):
    """Return snapshot + game-entry stats, optionally dropping one event (12-game red-team)."""
    idxs = np.flatnonzero(mask)
    y = states["leader_won"]
    if exclude_event is not None and exclude_event in states["event_ids"]:
        ex_code = states["event_ids"].index(exclude_event)
        keep = states["event_code"][idxs] != ex_code
        idxs = idxs[keep]
    n = len(idxs)
    if n == 0:
        return dict(n=0, hit=float("nan"), games=0, game_hit=float("nan"), losses=[])
    hits = int(y[idxs].sum())
    ev = states["event_code"][idxs]
    uniq, first = np.unique(ev, return_index=True)
    eidx = idxs[first]
    gh = int(y[eidx].sum())
    games = len(eidx)
    losses = []
    for i in eidx:
        if int(y[i]) == 0:
            losses.append((states["event_ids"][states["event_code"][i]],
                           states["home"][i], states["away"][i]))
    return dict(n=n, hit=hits / n, games=games, game_hit=gh / games,
                hits=hits, game_hits=gh, losses=losses)


def main():
    t0 = time.time()
    st, meta, _ = P.load_discovery_states(include_ot=True)
    qd, qmeta = P.load_quotes(st, P.DISCOVERY_PRICE_FILES, "discovery")
    hs, hmeta, _ = P.load_holdout_states()
    qh, qhmeta = P.load_quotes(hs, P.HOLDOUT_PRICE_FILES, "holdout")
    out = dict(
        discovery_meta=meta, discovery_price_meta=qmeta,
        holdout_meta=hmeta, holdout_price_meta=qhmeta,
    )

    # ---- 1) Re-test prior v1 715 state grid and prior v2 band-state grid ----
    v1_rows = []
    with open(PRIOR_DIR + "/gb200_005_work/ledger_discovery.csv") as f:
        for r in csv.DictReader(f):
            if r.get("family") == "state":
                v1_rows.append(r)
    v2_rows = []
    with open(PRIOR_DIR + "/gb200_005_work/ledger_band_discovery.csv") as f:
        for r in csv.DictReader(f):
            if r.get("family") == "band_state":
                v2_rows.append(r)
    # verify scopes/T/M align
    corr97, corr80 = [], []
    prior_v1_bh = 0
    prior_v1_bonf = 0
    prior_v2_bh = 0
    prior_v2_bonf = 0
    max_ng_diff = 0
    red_rows = []
    for r in v1_rows:
        spec = dict(kind="prior_v1", scope=r["scope"], T=int(float(r["T"])), M=int(float(r["M"])))
        mask = P.rule_mask(st, spec)
        res = P.eval_mask(st, mask, quotes=None, p0s=(0.97, 0.80))
        corr97.append(res["p_cons_by_p0"]["0.97"])
        corr80.append(res["p_cons_by_p0"]["0.8"])
        if r.get("bh_pass_010", "").lower() == "true":
            prior_v1_bh += 1
        if r.get("bonferroni_family_pass_010", "").lower() == "true":
            prior_v1_bonf += 1
        try:
            max_ng_diff = max(max_ng_diff, abs(int(float(r["disc_n"])) - res["disc_n"]))
        except Exception:
            pass
        red_rows.append(dict(variant_id=r["variant_id"], rule=r["rule"],
                             prior_p_cons=r.get("p_cons"), prior_bh_pass=r.get("bh_pass_010"),
                             corrected_disc_n=res["disc_n"], corrected_disc_games=res["disc_games"],
                             corrected_disc_hit=res["disc_hit"],
                             corrected_disc_game_hit=res["disc_game_hit"],
                             corrected_p_cons_97=res["p_cons_by_p0"]["0.97"],
                             corrected_p_cons_80=res["p_cons_by_p0"]["0.8"]))
    q97, rej97 = P.bh_adjust(corr97)
    q80, rej80 = P.bh_adjust(corr80)
    for i, rr in enumerate(red_rows):
        rr["corrected_bh_q_97"] = float(q97[i]); rr["corrected_bh_pass_97"] = bool(rej97[i])
        rr["corrected_bonf_pass_97"] = bool(corr97[i] <= 0.10 / len(corr97))
        rr["corrected_bh_q_80"] = float(q80[i]); rr["corrected_bh_pass_80"] = bool(rej80[i])
        rr["corrected_bonf_pass_80"] = bool(corr80[i] <= 0.10 / len(corr80))
    with open(os.path.join(WORK, "redteam_prior_v1_715.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(red_rows[0].keys()))
        w.writeheader()
        for rr in red_rows:
            w.writerow(rr)
    # prior v2 ledger claimed BH at p0=0.80 on same 715 masks; tally its own flag + corrected
    for r in v2_rows:
        if r.get("bh_pass_010", "").lower() == "true":
            prior_v2_bh += 1
        if r.get("bonferroni_family_pass_010", "").lower() == "true":
            prior_v2_bonf += 1
    out["prior_grid_redteam"] = dict(
        n_v1_state_rows=len(v1_rows), n_v2_band_rows=len(v2_rows),
        prior_v1_claimed_bh_pass=prior_v1_bh, prior_v1_claimed_bonf_family=prior_v1_bonf,
        corrected_v1_p97_bh_pass=int(rej97.sum()),
        corrected_v1_p97_bonf_family=int(sum(1 for x in corr97 if x <= 0.10 / len(corr97))),
        corrected_v1_p97_min_p=float(min(corr97)),
        corrected_v1_p97_best_q=float(min(q97)),
        corrected_v1_p80_bh_pass=int(rej80.sum()),
        corrected_v1_p80_bonf_family=int(sum(1 for x in corr80 if x <= 0.10 / len(corr80))),
        prior_v2_claimed_bh_pass=prior_v2_bh,
        prior_v2_claimed_bonf_family=prior_v2_bonf,
        max_disc_n_diff_vs_prior=max_ng_diff,
    )

    # ---- 2) Prior key 97%+ rules re-scored on updated 13-game holdout (and 12-game subset) ----
    prior_rules = [
        dict(name="v1_R3", rule="period==4 & sec<=300 & lead>=12",
             spec=dict(kind="R_v1", T=300, M=12)),
        dict(name="v1_R5", rule="period==4 & sec<=180 & lead>=10",
             spec=dict(kind="R_v1", T=180, M=10)),
    ]
    prior_out = []
    for pr in prior_rules:
        mask_d = P.rule_mask(st, pr["spec"])
        dres = P.eval_mask(st, mask_d, quotes=None, p0s=(0.97, 0.80))
        mask_h = P.rule_mask(hs, pr["spec"])
        h13 = subset_eval(hs, mask_h)
        h12 = subset_eval(hs, mask_h, exclude_event="401910219")
        pd_ = P.price_stats(st, qd, mask_d)
        ph13 = P.price_stats(hs, qh, mask_h)
        # verdict using prior lane style: CONFIRMED if hold_games>=10 & game_hit>=0.97;
        # NOT CONFIRMED if games>=10 & below; else INCONCLUSIVE
        def vd(h):
            if h["games"] >= 10:
                return "CONFIRMED" if h["game_hit"] >= 0.97 else "NOT CONFIRMED"
            return "INCONCLUSIVE"
        # also compute held/trend breakdown at discovery entry for red-team
        eidx = dres["entry_idx"]
        hold_feats = {}
        for m in (10, 12):
            hv = st["held_%d" % m][eidx] if eidx.size else np.array([])
            hold_feats["held_%d_ge30_share" % m] = float((hv >= 30).mean()) if len(hv) else None
            hold_feats["held_%d_median" % m] = float(np.median(hv)) if len(hv) else None
        av = st["trend_120"][eidx] if eidx.size else np.array([])
        # leave-one-date-out min game hit over discovery
        date_rates = []
        for dc in np.unique(st["date_code"][eidx]) if eidx.size else []:
            sel = st["date_code"][eidx] == dc
            date_rates.append((dc, int(sel.sum()), float(st["leader_won"][eidx][sel].mean())))
        # leave-one-game-out worst case = min leave-one-out game hit
        games_y = st["leader_won"][eidx].astype(float) if eidx.size else np.array([])
        loo = None
        if len(games_y) > 1:
            tot = games_y.sum(); loo = float((tot - games_y.max()) / (len(games_y) - 1))
        prior_out.append(dict(
            name=pr["name"], rule=pr["rule"],
            disc_n=dres["disc_n"], disc_hit=dres["disc_hit"],
            disc_games=dres["disc_games"], disc_game_hit=dres["disc_game_hit"],
            folds=dres["folds"], p_cons_97=dres["p_cons_by_p0"]["0.97"],
            disc_price=pd_,
            hold13=dict(n=h13["n"], hit=h13["hit"], games=h13["games"], game_hit=h13["game_hit"],
                        losses=h13.get("losses"), verdict=vd(h13)),
            hold12=dict(n=h12["n"], hit=h12["hit"], games=h12["games"], game_hit=h12["game_hit"],
                        losses=h12.get("losses"), verdict=vd(h12)),
            hold_price=ph13,
            disc_entry_features=dict(held_ge30=hold_feats,
                                     trend120_median=(float(np.nanmedian(av)) if len(av) else None),
                                     trend120_neg_share=(float((av < 0).mean()) if len(av) else None)),
            disc_loo_game_hit=loo,
            folds_game_hits={k: v["game_hit"] for k, v in dres["folds"].items()},
        ))
    out["prior_key_rules"] = prior_out

    # ---- 3) Prior OpenCode v2 frozen near-lock rules re-scored on 13 vs 12 holdout games ----
    with open(PRIOR_DIR + "/gb200_005_opencode_v2_work/frozen_rules.json") as f:
        ofroz = json.load(f)
    onear = [r for r in ofroz if r.get("tier") == "nearlock97"]
    oc_rows = []
    for r in onear:
        spec = dict(kind="prior_abc", scope=r["scope"], T=int(r["T"]), margin_min=int(r["margin_min"]))
        mask_d = P.rule_mask(st, spec)
        dres = P.eval_mask(st, mask_d, quotes=None, p0s=(0.97, 0.80))
        mask_h = P.rule_mask(hs, spec)
        h13 = subset_eval(hs, mask_h)
        h12 = subset_eval(hs, mask_h, exclude_event="401910219")
        def vd(h, thresh=0.97):
            if h["games"] >= 10:
                return "CONFIRMED" if h["game_hit"] >= thresh else "NOT CONFIRMED"
            return "INCONCLUSIVE"
        oc_rows.append(dict(rule=r["rule"], scope=r["scope"], T=r["T"], margin_min=r["margin_min"],
                            prior_disc_n_games=r.get("disc_n_games"),
                            prior_disc_hit=r.get("disc_hit"),
                            disc_games=dres["disc_games"], disc_game_hit=dres["disc_game_hit"],
                            disc_n=dres["disc_n"], disc_hit=dres["disc_hit"],
                            hold13_games=h13["games"], hold13_game_hit=h13["game_hit"],
                            hold13_n=h13["n"], hold13_hit=h13["hit"],
                            verdict13=vd(h13),
                            hold12_games=h12["games"], hold12_game_hit=h12["game_hit"],
                            verdict12=vd(h12),
                            flip_verdict=(vd(h13) != vd(h12))))
    def vc(rows, key, val):
        return sum(1 for r in rows if r[key] == val)
    out["opencode_v2_nearlock_redteam"] = dict(
        n_rules=len(onear),
        verdict13={v: vc(oc_rows, "verdict13", v) for v in ("CONFIRMED", "NOT CONFIRMED", "INCONCLUSIVE")},
        verdict12={v: vc(oc_rows, "verdict12", v) for v in ("CONFIRMED", "NOT CONFIRMED", "INCONCLUSIVE")},
        flips=[r for r in oc_rows if r["flip_verdict"]],
    )
    with open(os.path.join(WORK, "redteam_opencode_nearlock.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(oc_rows[0].keys()))
        w.writeheader()
        for rr in oc_rows:
            w.writerow(rr)

    # ---- 4) New frozen rules: holdout loss-game identity + post-hoc margin-threshold diagnostic ----
    with open(os.path.join(WORK, "frozen_refill1.json")) as f:
        fr = json.load(f)
    new_frozen = fr["near97_frozen"] + fr["band80_frozen"]
    nf_rows = []
    for r in new_frozen:
        mask_h = P.rule_mask(hs, r["spec"])
        h13 = subset_eval(hs, mask_h)
        nf_rows.append(dict(tier=r["tier"], variant_id=r["variant_id"], rule=r["rule"],
                            hold_games=h13["games"], hold_game_hit=h13["game_hit"],
                            hold_n=h13["n"], hold_hit=h13["hit"],
                            hold_losses=h13.get("losses")))
    out["new_frozen_holdout_losses"] = nf_rows

    # Post-hoc diagnostic only (NOT used to select): evaluate margin thresholds in Q4<=300/<=180
    posthoc = []
    for T, M in [(300, 8), (300, 10), (300, 12), (180, 8), (180, 10), (180, 12), (600, 10), (600, 12)]:
        spec = dict(kind="R_v1", T=T, M=M)
        md = P.rule_mask(st, spec); mh = P.rule_mask(hs, spec)
        dres = P.eval_mask(st, md, quotes=None, p0s=(0.97, 0.80))
        h13 = subset_eval(hs, mh)
        posthoc.append(dict(rule="Q4 sec<=%d & lead>=%d" % (T, M),
                            disc_games=dres["disc_games"], disc_game_hit=dres["disc_game_hit"],
                            disc_n=dres["disc_n"], disc_hit=dres["disc_hit"],
                            hold_games=h13["games"], hold_game_hit=h13["game_hit"],
                            hold_n=h13["n"], hold_hit=h13["hit"],
                            hold_losses=h13.get("losses")))
    out["posthoc_threshold_diagnostic"] = posthoc

    # Holdout failure game trajectory (descriptive red-team)
    ev_target = "401910213"
    idxs = [i for i, c in enumerate(hs["event_code"]) if hs["event_ids"][c] == ev_target]
    traj = []
    if idxs:
        # find states in Q4 at <=600s
        q4 = [i for i in idxs if hs["period"][i] == 4 and hs["sec"][i] <= 600]
        for i in q4:
            traj.append(dict(
                ts=str(hs["fetched_at"][i]), sec=float(hs["sec"][i]),
                home=str(hs["home"][i]), away=str(hs["away"][i]),
                margin_home=int(hs["margin_home"][i]),
                leader="home" if hs["leader_home"][i] == 1 else "away",
                leader_won=int(hs["leader_won"][i]),
                held_10=float(hs["held_10"][i]), held_12=float(hs["held_12"][i]),
                trend_120=float(hs["trend_120"][i]) if not math.isnan(float(hs["trend_120"][i])) else None,
                pos_sec=float(hs["sec"][i]),
            ))
        # thin trajectory for compact output: every 4th plus first/last
        if len(traj) > 18:
            step = max(1, len(traj) // 16)
            traj = traj[:1] + traj[::step] + traj[-1:]
    out["holdout_counterexample_traj"] = dict(event_id=ev_target, n_q4_states_le600=len(q4) if idxs else 0,
                                              thinned_states=traj)

    # ---- 5) Live-price comparison (descriptive only; no EDGE/ROI claims) ----
    def quote_summary(states, q, mask=None, label=""):
        if q["n"] == 0:
            return dict(label=label, n=0)
        if mask is None:
            sel = np.ones(q["n"], dtype=bool)
        elif len(mask) == q["n"]:
            sel = mask
        else:
            sel = mask[q["state_idx"]]
        n = int(sel.sum())
        if n == 0:
            return dict(label=label, n=0)
        yv = q["y_yes"][sel]; av = q["ask_yes"][sel]
        return dict(label=label, n=n,
                    games=len(set(q["event_id"][sel].tolist())),
                    dates=len(set(q["slate_date"][sel].tolist())),
                    hit=float(yv.mean()), ask=float(av.mean()),
                    diff=float(yv.mean() - av.mean()),
                    spread_mean=float(q["spread"][sel].mean()),
                    spread_max=float(q["spread"][sel].max()))
    price_out = dict(
        discovery_panel=quote_summary(st, qd, None, "all_leader_quotes"),
        holdout_panel=quote_summary(hs, qh, None, "all_leader_quotes"),
        discovery_band80_95=quote_summary(st, qd, (qd["ask_yes"] >= 0.80) & (qd["ask_yes"] <= 0.95), "ask 0.80-0.95"),
        holdout_band80_95=quote_summary(hs, qh, (qh["ask_yes"] >= 0.80) & (qh["ask_yes"] <= 0.95), "ask 0.80-0.95"),
    )
    # margin x clock buckets on quotes (descriptive)
    def buckets(states, q, pfx):
        if q["n"] == 0:
            return []
        si = q["state_idx"]
        per = states["period"][si]; sec = states["sec"][si]
        margin = states["margin"][si]
        outb = []
        for cb_name, cb in [("Q4<=180s", (per == 4) & (sec <= 180)),
                            ("Q4 181-420s", (per == 4) & (sec > 180) & (sec <= 420)),
                            ("Q4>420s", (per == 4) & (sec > 420)),
                            ("OT", per >= 5)]:
            for mb_name, lo, hi in [("lead 1-4", 1, 4), ("lead 5-7", 5, 7),
                                    ("lead 8-11", 8, 11), ("lead 12+", 12, 999)]:
                sel = cb & (margin >= lo) & (margin <= hi)
                n = int(sel.sum())
                if n == 0:
                    continue
                yv = q["y_yes"][sel]; av = q["ask_yes"][sel]
                outb.append(dict(panel=pfx, clock=cb_name, margin=mb_name, n=n,
                                 games=len(set(q["event_id"][sel].tolist())),
                                 dates=len(set(q["slate_date"][sel].tolist())),
                                 hit=float(yv.mean()), ask=float(av.mean()),
                                 diff=float(yv.mean() - av.mean())))
        return outb
    price_out["buckets"] = buckets(st, qd, "discovery") + buckets(hs, qh, "holdout")

    # state-rule price comparison for prior key rules and new frozen rules
    rule_prices = []
    for pr in prior_out:
        rule_prices.append(dict(rule=pr["rule"], kind=pr["name"],
                                discovery=pr["disc_price"], holdout=pr["hold_price"]))
    for r in new_frozen:
        mask_d = P.rule_mask(st, r["spec"]); mask_h = P.rule_mask(hs, r["spec"])
        rule_prices.append(dict(rule=r["rule"], kind=r["tier"] + ":" + r["variant_id"],
                                discovery=P.price_stats(st, qd, mask_d),
                                holdout=P.price_stats(hs, qh, mask_h)))
    price_out["rule_prices"] = rule_prices
    out["price_comparison"] = price_out
    out["runtime_s"] = round(time.time() - t0, 2)
    out["maxrss_mb"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)

    with open(os.path.join(WORK, "redteam_summary_refill1.json"), "w") as f:
        json.dump(out, f, indent=1, default=str)

    print("PRIOR GRID REDTEAM:", json.dumps(out["prior_grid_redteam"], indent=1))
    print("PRIOR KEY RULES:")
    for pr in prior_out:
        print(" ", pr["name"], pr["rule"], "disc", pr["disc_games"], pr["disc_game_hit"],
              "hold13", pr["hold13"]["games"], pr["hold13"]["game_hit"], pr["hold13"]["verdict"],
              "hold12", pr["hold12"]["games"], pr["hold12"]["game_hit"], pr["hold12"]["verdict"],
              "losses13", pr["hold13"]["losses"])
    print("OPENCODE V2 NEARLOCK:", out["opencode_v2_nearlock_redteam"]["verdict13"],
          "12-game:", out["opencode_v2_nearlock_redteam"]["verdict12"],
          "flips", len(out["opencode_v2_nearlock_redteam"]["flips"]))
    print("NEW FROZEN LOSSES:")
    for r in nf_rows:
        print(" ", r["variant_id"], r["tier"], r["rule"], r["hold_games"], round(r["hold_game_hit"], 4),
              "losses", r["hold_losses"])
    print("POSTHOC threshold diagnostic:")
    for r in posthoc:
        print(" ", r["rule"], "disc", r["disc_games"], round(r["disc_game_hit"], 4),
              "hold", r["hold_games"], round(r["hold_game_hit"], 4), r["hold_losses"])
    print("PRICE PANELS:", out["price_comparison"]["discovery_panel"],
          out["price_comparison"]["holdout_panel"])
    print("PRICE BAND:", out["price_comparison"]["discovery_band80_95"],
          out["price_comparison"]["holdout_band80_95"])
    print("counterexample q4<=600 states:", len(traj), "listed", len(traj))
    print("runtime_s", out["runtime_s"], "maxrss_mb", out["maxrss_mb"])


if __name__ == "__main__":
    main()
