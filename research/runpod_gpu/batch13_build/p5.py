
# -----------------------------------------------------------------------------
# Stage B: cross-market consistency at the same pregame snapshot
# -----------------------------------------------------------------------------
ARB_EPS = 1e-9

def _ok_ask(x):
    return x is not None and np.isfinite(x) and 0 < x < 1

def consistency_scan(W, team_meta, ev_scores, graded, max_examples=25):
    """W: wide snapshot quotes for team markets. Returns summary + examples + executable portfolio rows."""
    res = {"snapshots_scanned": 0, "event_snapshots_scanned": 0,
           "yes_no": {"pairs": 0, "crossed_book": 0, "sum_asks_lt_1": 0, "executable_after_fee": 0, "complement_identity_violations": 0},
           "winners": {"pairs": 0, "yes_sum_asks_lt_1": 0, "yes_executable_after_fee": 0, "no_sum_asks_lt_1": 0, "no_executable_after_fee": 0,
                       "mid_sum_dev_gt_3c": 0},
           "spread_ladder": {"adjacent_pairs": 0, "mid_monotonicity_violations": 0, "executable_after_fee": 0, "asks_inconsistent_before_fee": 0},
           "total_ladder": {"adjacent_pairs": 0, "mid_monotonicity_violations": 0, "executable_after_fee": 0, "asks_inconsistent_before_fee": 0},
           "ml_vs_spread": {"pairs": 0, "executable_after_fee": 0, "mid_inconsistent_gt_3c": 0},
           "team_total_vs_related": {"note": "team-total markets are not present in the pregame snapshot export; evaluated from recorded combo-leg asks only where timestamps coincide (see team_total_recorded)"}}
    by_sport = {}
    examples = {"executable": [], "inconsistent_not_executable": []}
    port = []   # executable portfolios: list of legs
    W = W[W.series.map(market_kind).isin(["moneyline", "spread", "total"])].copy()
    meta_cols = W.ticker.map(lambda t: team_meta.get(t))
    W["kind"] = [m["kind"] if m else None for m in meta_cols]
    W["sel_team"] = [m["sel_team"] if m else None for m in meta_cols]
    W["thr"] = [m["thr"] if m else None for m in meta_cols]
    res["snapshots_scanned"] = int(W.snapshot_id.nunique())
    for (sid, ev), g in W.groupby(["snapshot_id", "event"], sort=False):
        res["event_snapshots_scanned"] += 1
        sport = g.sport.iloc[0]
        bs = by_sport.setdefault(sport, {"event_snapshots": 0, "executable": 0, "inconsistent": 0})
        bs["event_snapshots"] += 1
        snap_ts = g.snap_ts.iloc[0]
        # YES vs NO
        for r in g.itertuples():
            if _ok_ask(r.yes_ask) and _ok_ask(r.no_ask):
                res["yes_no"]["pairs"] += 1
                if np.isfinite(r.yes_bid) and np.isfinite(r.no_bid) and abs((r.yes_ask + r.no_bid) - 1) > 1e-6:
                    res["yes_no"]["complement_identity_violations"] += 1
                if np.isfinite(r.yes_bid) and r.yes_bid > r.yes_ask + 1e-9:
                    res["yes_no"]["crossed_book"] += 1
                c = r.yes_ask + r.no_ask
                if c < 1 - ARB_EPS:
                    res["yes_no"]["sum_asks_lt_1"] += 1
                    if c + fee_of(r.yes_ask) + fee_of(r.no_ask) < 1 - ARB_EPS:
                        res["yes_no"]["executable_after_fee"] += 1; bs["executable"] += 1
                        port.append({"type": "yes_no", "snapshot_id": sid, "snap_ts": snap_ts, "sport": sport, "event": ev,
                                     "legs": [(r.ticker, "yes", r.yes_ask), (r.ticker, "no", r.no_ask)], "min_payout": 1.0})
        # mutually exclusive winners
        ml = g[(g.kind == "moneyline") & g.sel_team.notna()]
        if ml.sel_team.nunique() == 2 and len(ml) >= 2:
            a, b = ml.drop_duplicates("sel_team").iloc[0], ml.drop_duplicates("sel_team").iloc[1]
            if _ok_ask(a.yes_ask) and _ok_ask(b.yes_ask):
                res["winners"]["pairs"] += 1
                c = a.yes_ask + b.yes_ask
                if c < 1 - ARB_EPS:
                    res["winners"]["yes_sum_asks_lt_1"] += 1
                    if c + fee_of(a.yes_ask) + fee_of(b.yes_ask) < 1 - ARB_EPS and sport != "NFL":
                        res["winners"]["yes_executable_after_fee"] += 1; bs["executable"] += 1
                        port.append({"type": "winners_yes", "snapshot_id": sid, "snap_ts": snap_ts, "sport": sport, "event": ev,
                                     "legs": [(a.ticker, "yes", a.yes_ask), (b.ticker, "yes", b.yes_ask)], "min_payout": 1.0})
                if _ok_ask(a.no_ask) and _ok_ask(b.no_ask):
                    cn = a.no_ask + b.no_ask
                    if cn < 1 - ARB_EPS:
                        res["winners"]["no_sum_asks_lt_1"] += 1
                        if cn + fee_of(a.no_ask) + fee_of(b.no_ask) < 1 - ARB_EPS:
                            res["winners"]["no_executable_after_fee"] += 1; bs["executable"] += 1
                            port.append({"type": "winners_no", "snapshot_id": sid, "snap_ts": snap_ts, "sport": sport, "event": ev,
                                         "legs": [(a.ticker, "no", a.no_ask), (b.ticker, "no", b.no_ask)], "min_payout": 1.0})
                if all(np.isfinite(x) for x in [a.yes_bid, b.yes_bid]):
                    mid_sum = (a.yes_ask + a.yes_bid) / 2 + (b.yes_ask + b.yes_bid) / 2
                    if abs(mid_sum - 1) > 0.03:
                        res["winners"]["mid_sum_dev_gt_3c"] += 1; bs["inconsistent"] += 1
                        if len(examples["inconsistent_not_executable"]) < max_examples:
                            examples["inconsistent_not_executable"].append({"type": "winners_mid_sum", "snapshot_id": sid, "event": ev,
                                "a": a.ticker, "b": b.ticker, "mid_sum": round(float(mid_sum), 4)})
        # spread ladders per team: YES(team wins by >= k) easier for smaller k
        sp = g[(g.kind == "spread") & g.thr.notna() & g.sel_team.notna()]
        for team, gg in sp.groupby("sel_team"):
            gg = gg.sort_values("thr")
            thrs = gg.thr.values; ya = gg.yes_ask.values; na = gg.no_ask.values; yb = gg.yes_bid.values; tks = gg.ticker.values
            for i in range(len(gg) - 1):
                j = i + 1
                res["spread_ladder"]["adjacent_pairs"] += 1
                if np.isfinite(yb[i]) and np.isfinite(yb[j]):
                    mi, mj = (ya[i] + yb[i]) / 2, (ya[j] + yb[j]) / 2
                    if mj > mi + 0.005:
                        res["spread_ladder"]["mid_monotonicity_violations"] += 1; bs["inconsistent"] += 1
                        if len(examples["inconsistent_not_executable"]) < max_examples:
                            examples["inconsistent_not_executable"].append({"type": "spread_mid_nonmono", "snapshot_id": sid,
                                "easier": tks[i], "harder": tks[j], "mid_easier": round(float(mi), 4), "mid_harder": round(float(mj), 4)})
                # executable: buy YES easier + NO harder (pays >= 1)
                if _ok_ask(ya[i]) and _ok_ask(na[j]):
                    c = ya[i] + na[j]
                    if c < 1 - ARB_EPS:
                        res["spread_ladder"]["asks_inconsistent_before_fee"] += 1
                        if c + fee_of(ya[i]) + fee_of(na[j]) < 1 - ARB_EPS:
                            res["spread_ladder"]["executable_after_fee"] += 1; bs["executable"] += 1
                            port.append({"type": "spread_ladder", "snapshot_id": sid, "snap_ts": snap_ts, "sport": sport, "event": ev,
                                         "legs": [(tks[i], "yes", ya[i]), (tks[j], "no", na[j])], "min_payout": 1.0})
                # non-adjacent: compare easiest vs hardest too (covered partly by adjacency; add full pair check)
            for i in range(len(gg)):
                for j in range(i + 2, len(gg)):
                    if _ok_ask(ya[i]) and _ok_ask(na[j]):
                        c = ya[i] + na[j]
                        if c + fee_of(ya[i]) + fee_of(na[j]) < 1 - ARB_EPS:
                            res["spread_ladder"]["executable_after_fee"] += 1; bs["executable"] += 1
                            port.append({"type": "spread_ladder_nonadj", "snapshot_id": sid, "snap_ts": snap_ts, "sport": sport, "event": ev,
                                         "legs": [(tks[i], "yes", ya[i]), (tks[j], "no", na[j])], "min_payout": 1.0})
        # total ladders: YES(total >= N) easier for smaller N
        tt = g[(g.kind == "total") & g.thr.notna()].sort_values("thr")
        thrs = tt.thr.values; ya = tt.yes_ask.values; na = tt.no_ask.values; yb = tt.yes_bid.values; tks = tt.ticker.values
        for i in range(len(tt) - 1):
            j = i + 1
            res["total_ladder"]["adjacent_pairs"] += 1
            if np.isfinite(yb[i]) and np.isfinite(yb[j]):
                mi, mj = (ya[i] + yb[i]) / 2, (ya[j] + yb[j]) / 2
                if mj > mi + 0.005:
                    res["total_ladder"]["mid_monotonicity_violations"] += 1; bs["inconsistent"] += 1
                    if len(examples["inconsistent_not_executable"]) < max_examples:
                        examples["inconsistent_not_executable"].append({"type": "total_mid_nonmono", "snapshot_id": sid,
                            "easier": tks[i], "harder": tks[j], "mid_easier": round(float(mi), 4), "mid_harder": round(float(mj), 4)})
            if _ok_ask(ya[i]) and _ok_ask(na[j]):
                c = ya[i] + na[j]
                if c < 1 - ARB_EPS:
                    res["total_ladder"]["asks_inconsistent_before_fee"] += 1
                    if c + fee_of(ya[i]) + fee_of(na[j]) < 1 - ARB_EPS:
                        res["total_ladder"]["executable_after_fee"] += 1; bs["executable"] += 1
                        port.append({"type": "total_ladder", "snapshot_id": sid, "snap_ts": snap_ts, "sport": sport, "event": ev,
                                     "legs": [(tks[i], "yes", ya[i]), (tks[j], "no", na[j])], "min_payout": 1.0})
        for i in range(len(tt)):
            for j in range(i + 2, len(tt)):
                if _ok_ask(ya[i]) and _ok_ask(na[j]):
                    c = ya[i] + na[j]
                    if c + fee_of(ya[i]) + fee_of(na[j]) < 1 - ARB_EPS:
                        res["total_ladder"]["executable_after_fee"] += 1; bs["executable"] += 1
                        port.append({"type": "total_ladder_nonadj", "snapshot_id": sid, "snap_ts": snap_ts, "sport": sport, "event": ev,
                                     "legs": [(tks[i], "yes", ya[i]), (tks[j], "no", na[j])], "min_payout": 1.0})
        # ML vs spread: ML(team) == spread(team, thr=1) when no ties; spread thr>=2 is harder than ML
        for r in ml.drop_duplicates("sel_team").itertuples():
            spt = sp[sp.sel_team == r.sel_team]
            for s2 in spt.itertuples():
                if not (_ok_ask(r.yes_ask) and _ok_ask(r.no_ask) and _ok_ask(s2.yes_ask) and _ok_ask(s2.no_ask)):
                    continue
                res["ml_vs_spread"]["pairs"] += 1
                if s2.thr >= 2 or sport in ("NBA", "NCAAB", "NHL"):
                    # ML easier (or equal if thr==1): YES ML + NO spread
                    c = r.yes_ask + s2.no_ask
                    if c + fee_of(r.yes_ask) + fee_of(s2.no_ask) < 1 - ARB_EPS:
                        res["ml_vs_spread"]["executable_after_fee"] += 1; bs["executable"] += 1
                        port.append({"type": "ml_vs_spread", "snapshot_id": sid, "snap_ts": snap_ts, "sport": sport, "event": ev,
                                     "legs": [(r.ticker, "yes", r.yes_ask), (s2.ticker, "no", s2.no_ask)], "min_payout": 1.0})
                if s2.thr <= 1:
                    # spread thr<=1 easier or equal: YES spread + NO ML
                    c = s2.yes_ask + r.no_ask
                    if c + fee_of(s2.yes_ask) + fee_of(r.no_ask) < 1 - ARB_EPS and sport != "NFL":
                        res["ml_vs_spread"]["executable_after_fee"] += 1; bs["executable"] += 1
                        port.append({"type": "spread_vs_ml", "snapshot_id": sid, "snap_ts": snap_ts, "sport": sport, "event": ev,
                                     "legs": [(s2.ticker, "yes", s2.yes_ask), (r.ticker, "no", r.no_ask)], "min_payout": 1.0})
                if s2.thr == 1 and np.isfinite(r.yes_bid) and np.isfinite(s2.yes_bid):
                    d = abs((r.yes_ask + r.yes_bid) / 2 - (s2.yes_ask + s2.yes_bid) / 2)
                    if d > 0.03:
                        res["ml_vs_spread"]["mid_inconsistent_gt_3c"] += 1; bs["inconsistent"] += 1
    # dedupe portfolios: keep first snapshot per (type, legs)
    seen = set(); ded = []
    for p in sorted(port, key=lambda p: p["snap_ts"]):
        k = (p["type"], tuple(sorted(p["legs"])))
        if k in seen: continue
        seen.add(k); ded.append(p)
    for p in ded[:max_examples]:
        examples["executable"].append({"type": p["type"], "snapshot_id": p["snapshot_id"], "sport": p["sport"], "event": p["event"],
                                       "legs": [(t, s, float(a)) for t, s, a in p["legs"]]})
    res["by_sport"] = by_sport
    res["executable_portfolios_distinct"] = len(ded)
    res["executable_portfolios_raw"] = len(port)
    return res, examples, ded

def settle_portfolios(ded, team_meta, ev_scores, graded):
    rows = []
    for p in ded:
        cost = sum(a + fee_of(a) for _, _, a in p["legs"])
        pay = 0.0; ok = True
        for t, s, a in p["legs"]:
            y, src = settle_yes(team_meta[t], ev_scores, graded, t)
            if y is None: ok = False; break
            pay += y if s == "yes" else (1 - y)
        rows.append({"type": p["type"], "sport": p["sport"], "event": p["event"], "snapshot_id": p["snapshot_id"],
                     "cost_with_fee": float(cost), "locked_profit_expected": float(p["min_payout"] - cost),
                     "settled": ok, "payout": float(pay) if ok else None, "realized_profit": float(pay - cost) if ok else None,
                     "gdate": p.get("gdate")})
    return rows
