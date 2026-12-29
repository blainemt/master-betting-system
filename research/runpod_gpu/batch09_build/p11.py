
# ----------------------------------------------------------------------------- bonus audit
def nhl_breakout_audit(dd):
    fp = os.path.join(dd, "fs_nhl_dataset.parquet")
    res = {"file": "fs_nhl_dataset.parquet", "segment": "nhl_player_breakout (Batch 03: src == 'fs_nhl_dataset')"}
    if not os.path.exists(fp):
        res["status"] = "missing"
        return res
    import pyarrow.parquet as pq
    names = pq.ParquetFile(fp).schema.names
    res["columns_price_like"] = [c for c in names if any(k in c.lower() for k in ["ask", "price", "odds", "kalshi", "bid"])]
    h = pd.read_parquet(fp, columns=[c for c in ["date", "n_prior", "y_points", "y_sog", "toi_prior", "point_rate60_prior", "sog_rate60_prior"] if c in names])
    h["date"] = pd.to_datetime(h.date, errors="coerce")
    n0 = len(h)
    h = h[h.date < CUTOFF]
    _audit("fs_nhl_dataset", h, "date", n0)
    h = h[h.n_prior.fillna(0) >= 5]
    from scipy.stats import poisson
    toi = pd.to_numeric(h.toi_prior, errors="coerce").fillna(0).values / 60.0
    rows = []
    for mk, yc, thr, rc in [("nhl_points_2plus", "y_points", 2, "point_rate60_prior"), ("nhl_sog_4plus", "y_sog", 4, "sog_rate60_prior")]:
        lam = pd.to_numeric(h[rc], errors="coerce").fillna(0).values * toi
        p = 1 - poisson.cdf(thr - 1, lam)
        y = (pd.to_numeric(h[yc], errors="coerce") >= thr).astype(float).values
        rows.append({"market": mk, "n": int(len(h)), "poisson_prior_mean": float(np.mean(p)), "hit_rate": float(np.nanmean(y))})
    res["rows"] = rows
    res["has_market_price_column"] = len(res["columns_price_like"]) > 0
    res["conclusion"] = ("SYNTHETIC/DERIVED: fs_nhl_dataset has no ask/price/odds column. Batch 03 built nhl_player_breakout rows with "
                         "price_source='nhl_dataset_baserate' and set the baseline 'ask' to a prior-only Poisson right-tail probability "
                         "(rate per 60 x prior TOI). These are NOT real tradable Kalshi (or sportsbook) asks; any ROI computed on them is not realizable.")
    return res

# ----------------------------------------------------------------------------- reporting
def fmt(x, nd=4):
    if x is None: return "-"
    try:
        if not np.isfinite(x): return "-"
    except Exception:
        return str(x)
    return f"{x:.{nd}f}"

def write_md(rep, path):
    L = []
    L.append(f"# Batch 09 ({rep['version']}): Sharp Sportsbook vs Kalshi Price Discrepancy, Vig-Free Consensus & Joint Parlay Edge")
    L.append("")
    L.append(f"Generated {rep['generated']} PT. Script SHA-256 `{rep['script_sha256']}`. Research/paper only. Smoke={rep['args']['smoke']}.")
    L.append(f"Runtime {rep['runtime_sec']} s. GPU: {rep['env'].get('gpu_name')} device={rep['env'].get('device_used')}.")
    L.append("")
    L.append("## Holdout audit (all inputs < 2026-12-27)")
    L.append("")
    L.append("| input | rows before | rows after | min date | max date |")
    L.append("|---|---|---|---|---|")
    for k, v in rep["holdout"]["audit"].items():
        L.append(f"| {k} | {v['rows_before_filter']} | {v['rows_after_filter']} | {v['min_date']} | {v['max_date']} |")
    L.append("")
    L.append("## Stage 0: sharp-book match coverage by sport x market")
    L.append("")
    L.append(rep["stage0"]["books_note"])
    L.append("")
    L.append("| universe | sport | series | legs | real ask | matched | two-way devig | match rate | top unmatched reason |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for r in rep["stage0"]["coverage"]:
        L.append(f"| {r['universe']} | {r['sport']} | {r['series']} | {r['legs']} | {r['with_real_ask']} | {r['matched']} | {r['matched_two_way']} | {fmt(r['match_rate'])} | {r.get('top_unmatched_reason') or '-'} |")
    L.append("")
    L.append("Match reasons overall: " + json.dumps(rep["stage0"]["match_reasons"], default=_jd))
    L.append("")
    L.append("Devig methods among matched: " + json.dumps(rep["stage0"]["devig_methods"], default=_jd))
    L.append("")
    L.append("## Stage A: single-leg models (walk-forward OOS)")
    L.append("")
    L.append("Folds: " + json.dumps(rep["stageA"]["folds"], default=_jd))
    L.append("")
    L.append("| slice | n | hit | mean ask | " + " | ".join(f"Brier {m}" for m in LEG_MODELS) + " | EV after fee |")
    L.append("|" + "---|" * (5 + len(LEG_MODELS)))
    for r in rep["stageA"]["slices"]:
        L.append(f"| {r['slice']} | {r['n']} | {fmt(r.get('hit_rate'))} | {fmt(r.get('mean_ask'))} | " + " | ".join(fmt(r.get(f'brier_{m}'), 5) for m in LEG_MODELS) + f" | {fmt(r.get('realized_ev_after_fee_all'))} |")
    L.append("")
    L.append("Matched-only sharp vs ask:")
    L.append("")
    for r in rep["stageA"]["slices"]:
        if r.get("matched_n"):
            L.append(f"- {r['slice']}: matched n={r['matched_n']}, mean p_sharp={fmt(r['matched_mean_p_sharp'])}, mean ask={fmt(r['matched_mean_ask'])}, hit={fmt(r['matched_hit_rate'])}, Brier sharp={fmt(r['matched_brier_sharp_novig'],5)} vs ask={fmt(r['matched_brier_ask'],5)}, logloss sharp={fmt(r['matched_logloss_sharp_novig'],5)} vs ask={fmt(r['matched_logloss_ask'],5)}")
    L.append("")
    L.append("### High-probability bust filters")
    L.append("")
    for r in rep["stageA"]["bust_filters"]:
        L.append("- " + json.dumps(r, default=_jd))
    L.append("")
    L.append("### Positive-EV leg selection (realized, after Kalshi fee)")
    L.append("")
    L.append("| selection | n | hit | mean ask | EV after fee | clustered t | fwd n | fwd EV | fwd t |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for r in rep["stageA"]["positive_ev"]:
        L.append(f"| {r['selection']} | {r['n']} | {fmt(r.get('hit'))} | {fmt(r.get('mean_ask'))} | {fmt(r.get('realized_ev_after_fee'))} | {fmt(r.get('clustered_t'),2)} | {r.get('forward_n','-')} | {fmt(r.get('forward_ev_after_fee'))} | {fmt(r.get('forward_clustered_t'),2)} |")
    L.append("")
    L.append("## Stage B: ticket joint hit probability")
    L.append("")
    L.append("Folds: " + json.dumps(rep["stageB"]["folds"], default=_jd))
    L.append("")
    L.append("| slice | tickets | wins | realized | " + " | ".join(f"Brier {m}" for m in JOINT_MODELS) + " | " + " | ".join(f"LL {m}" for m in JOINT_MODELS) + " |")
    L.append("|" + "---|" * (4 + 2 * len(JOINT_MODELS)))
    for r in rep["stageB"]["scores"]:
        L.append(f"| {r['slice']} | {r['tickets']} | {r['wins']} | {fmt(r.get('realized_all_hit'))} | " + " | ".join(fmt(r.get(f'brier_{m}'), 5) for m in JOINT_MODELS) + " | " + " | ".join(fmt(r.get(f'logloss_{m}'), 5) for m in JOINT_MODELS) + " |")
    L.append("")
    L.append("## Stage C: CUDA Monte Carlo on real constructed tickets")
    L.append("")
    s = rep["stageC"]
    L.append(f"Constructed tickets: {s['n_constructed_tickets']}; rules: {s['n_rules']}; CUDA MC trials: {s['mc_trials_total']} (target {s['mc_trials_target']}); dummy top-up: 0. Status: {json.dumps(s['status_counts'])}.")
    L.append("")
    L.append("| rule | legs | max/game | sports | filter | tickets | wins | realized hit | prod ask | MC p(model) | ROI after fee | fwd n | fwd W/L | fwd ROI | fwd t | status |")
    L.append("|" + "---|" * 16)
    for c in s["top_rules"]:
        L.append(f"| {c['rule']} | {c['n_legs']} | {c['max_legs_game']} | {c['sport_filter']} | {c['leg_filter']} | {c['n_tickets']} | {c['wins']} | {fmt(c['realized_hit'])} | {fmt(c['mean_prod_ask'])} | {fmt(c['mean_mc_p_model'])} | {fmt(c['roi_after_fee'])} | {c['forward_n']} | {c['forward_wins']}/{c['forward_losses']} | {fmt(c['forward_roi'])} | {fmt(c['forward_clustered_t'],2)} | {c['status']} |")
    L.append("")
    L.append("Gate: " + json.dumps(rep["gate"]))
    L.append("")
    L.append("## Bonus audit: nhl_player_breakout asks")
    L.append("")
    L.append(rep["bonus_nhl_player_breakout"].get("conclusion", ""))
    L.append("")
    L.append("Rows: " + json.dumps(rep["bonus_nhl_player_breakout"].get("rows"), default=_jd))
    L.append("")
    L.append("## Notes")
    L.append("")
    for n in rep["notes"]:
        L.append(f"- {n}")
    with open(path, "w") as f:
        f.write("\n".join(L) + "\n")
