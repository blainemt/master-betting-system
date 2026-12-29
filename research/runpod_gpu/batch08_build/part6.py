
def write_md(r, path):
    L = []
    L.append(f"# Runpod GPU Batch 08 — Protected-Leg Loss Causes & Replacement Strategies ({r['version']})")
    L.append("")
    L.append(f"- smoke: {r['smoke']}  GPU: {r['gpu']} (CUDA used: {r['cuda_used']})")
    L.append(f"- script SHA-256: {r['script_sha256']}")
    L.append(f"- holdout rule: {r['holdout_rule']}")
    L.append("- inputs:")
    for k, v in r["inputs"].items():
        L.append(f"  - {k}: {v['bytes']} bytes, mtime {v['mtime_utc']}, sha256 {v['sha256'][:16]}")
    L.append("- date ranges (min .. max, rows):")
    for k, v in r["date_ranges"].items():
        L.append(f"  - {k}: {v['min']} .. {v['max']} ({v['rows']})")
    L.append(f"- coverage: {json.dumps(r['coverage'])}")
    L.append(f"- models: {json.dumps(r['models'])}")
    L.append(f"- weights: {r['model_weights']}")
    L.append(f"- features ({len(r['features'])}): " + ", ".join(r["features"]))
    L.append(f"- postgame columns used only as diagnostic labels: {', '.join(r['excluded_leakage_columns_postgame_labels_only'])}")
    L.append("")
    L.append("## Stage 1 — Protected gap diagnosis (matched on sport, market family, side, ask band)")
    for k, d in r["stage1_diagnosis"].items():
        if k.startswith("same_line"):
            L.append(f"- {k}: " + json.dumps(d))
            continue
        L.append(f"### {k}: {d.get('label')}")
        for kk in ["protected_raw", "nonprotected_raw", "matched_strata", "protected_match_coverage", "matched",
                   "protected_by_sport", "protected_by_family", "protected_by_band", "protected_by_side",
                   "protected_bust_causes", "matched_nonprotected_bust_causes"]:
            if kk in d:
                L.append(f"- {kk}: {json.dumps(d[kk], default=str)}")
        if d.get("strata_table"):
            L.append("")
            L.append("| sport | family | side | band | n_prot | hit_prot | ask_prot | n_nonprot | hit_nonprot | ask_nonprot |")
            L.append("|---|---|---|---|---|---|---|---|---|---|")
            for s in d["strata_table"][:25]:
                L.append(f"| {s['sport']} | {s['market_family']} | {s['side']} | {s['ask_band']} | {s['n_p']} | {fmt(s['hit_p'])} | {fmt(s['ask_p'])} | {fmt(s['n_np'],0)} | {fmt(s['hit_np'])} | {fmt(s['ask_np'])} |")
        L.append("")
    L.append("## Stage 2 — walk-forward GPU models (binary bust + multiclass bust cause)")
    L.append("| fold | kind | window | train aux/real/prot | test n (prot) | overlap | main LL mkt/ens | main AUC mkt/ens | prot LL mkt/ens | prot AUC mkt/ens | cause LL ens/prior | cause-of-bust acc (n) |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for f in r["stage2_folds"]:
        m = f.get("main_all", {}); p = f.get("main_protected", {})
        L.append(f"| {f['fold']} | {f['kind']} | {f['test_start']}..{f['test_end']} | {f['train_aux_n']}/{f['train_real_n']}/{f['train_protected_n']} | {f['test_n']} ({f['test_protected_n']}) | {f['game_overlap']} | "
                 f"{fmt(m.get('market_logloss'))}/{fmt(m.get('ens_logloss'))} | {fmt(m.get('market_auc'),3)}/{fmt(m.get('ens_auc'),3)} | "
                 f"{fmt(p.get('market_logloss'))}/{fmt(p.get('ens_logloss'))} | {fmt(p.get('market_auc'),3)}/{fmt(p.get('ens_auc'),3)} | "
                 f"{fmt(p.get('cause_multiclass_logloss_ens'))}/{fmt(p.get('cause_multiclass_logloss_prior'))} | {fmt(p.get('cause_of_bust_accuracy'),3)} ({p.get('cause_of_bust_n', 0)}) |")
    for f in r["stage2_folds"]:
        p = f.get("main_protected", {})
        if "cause_of_bust_true_dist" in p:
            L.append(f"- {f['fold']} protected cause-of-bust true {json.dumps(p['cause_of_bust_true_dist'])} predicted {json.dumps(p.get('cause_of_bust_pred_dist'))}")
        s = f.get("ncaab_shadow")
        if s:
            L.append(f"- {f['fold']} NCAAB shadow: n={s['n']} LL mkt/ens {fmt(s.get('market_logloss'))}/{fmt(s.get('ens_logloss'))}")
    L.append("")
    L.append("## Stage 3 — replacement strategies at real Kalshi prices (fee 0.07*P*(1-P))")
    L.append(f"- alternative coverage: {json.dumps(r['alternative_coverage'])}")
    L.append(f"- alternative rules: {json.dumps(r['alternative_rules'])}")
    L.append(f"- veto thresholds: {json.dumps(r['veto_thresholds'])}")
    L.append("")
    L.append("| slice | rule | strategy | status | fwd slice n | fwd played n | fwd actual frac flagged | fwd frac removed/replaced | fwd W/L | fwd pnl | fwd keep pnl | fwd delta | fwd delta t | wf delta | wf delta t | wf frac flagged | bonf p | BH q | reasons |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for c in r["stage3_gate"]["candidates"]:
        L.append(f"| {c['slice']} | {c['rule']} | {c['strategy']} | {c['status']} | {c['forward_n_slice']} | {c['forward_played_n']} | {fmt(c['forward_actual_frac_flagged'],3)} | "
                 f"{fmt(c['forward_actual_frac_removed_or_replaced'],3)} | {c['forward_wins']}/{c['forward_losses']} | {fmt(c['forward_mean_pnl'])} | {fmt(c['forward_keep_mean_pnl'])} | "
                 f"{fmt(c['forward_delta_vs_keep'])} | {fmt(c['forward_delta_t'],2)} | {fmt(c['wf_delta_vs_keep'])} | {fmt(c['wf_delta_t'],2)} | {fmt(c['wf_actual_frac_flagged'],3)} | "
                 f"{fmt(c['bonferroni_p'])} | {fmt(c['bh_q'])} | {','.join(c['reasons'])} |")
    g = r["stage3_gate"]
    L.append("")
    L.append(f"- gate: PROMOTE {g['promote']} / SHADOW {g['shadow']} / REJECT {g['reject']} (Bonferroni over {g['n_tests_bonferroni']} tests)")
    L.append("")
    L.append("## Stage 4 — correlated parlay Monte Carlo")
    s4 = r["stage4_parlay_mc"]
    L.append(f"- protected tickets: {s4.get('tickets')} (eligible real Kalshi tickets: {s4.get('eligible_tickets_all')}); total MC trials: {s4.get('total_trials')}; trials per ticket-strategy: {s4.get('trials_per_ticket_strategy')}")
    L.append(f"- dependence: {s4.get('dependence')}; rhos: {json.dumps(s4.get('rhos'))}")
    L.append(f"- pricing: {s4.get('pricing')}")
    for period, s in s4.get("summary", {}).items():
        L.append(f"### {period}")
        L.append("| strategy | tickets | changed tickets | prot legs changed/total | MC joint hit | indep joint hit | realized joint hit | mean cost | MC return/stake | realized return/stake | d MC hit vs keep | d MC return vs keep | d realized return vs keep | t |")
        L.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
        for strat, v in s.items():
            L.append(f"| {strat} | {v['tickets']} | {v['tickets_changed']} | {v['protected_legs_changed']}/{v['protected_legs']} | {fmt(v['mean_mc_joint_hit'])} | {fmt(v['mean_indep_joint_hit'])} | {fmt(v['realized_joint_hit'])} | "
                     f"{fmt(v['mean_cost'])} | {fmt(v['mean_mc_return_per_stake'])} | {fmt(v['mean_realized_return_per_stake'])} | {fmt(v['delta_mc_hit_vs_keep'])} | {fmt(v['delta_mc_return_vs_keep'])} | "
                     f"{fmt(v['delta_realized_return_vs_keep'])} | {fmt(v['delta_realized_return_t_date_cluster'],2)} |")
        L.append("")
    L.append(f"runtime_secs: {r['runtime_secs']}")
    with open(path, "w") as f:
        f.write("\n".join(L) + "\n")

if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        sys.exit(1)
