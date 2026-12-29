
# =============================================================================
# Feature assembly per decision contract
# =============================================================================
def home_away_from_event(sp, teams, team):
    a, b = split_teams(teams, sp)
    if a is None or team is None:
        return None, None, None
    # Kalshi event team order is AWAY then HOME (verified against game logs below)
    return a, b, None

def verify_event_order(D, sched):
    res = {}
    for sp in ("NBA", "NHL", "NFL"):
        ok = 0; rev = 0
        for ev, g in D[D.sport == sp].drop_duplicates("ev").groupby("ev"):
            d = g.date.iloc[0]; teams = g.teams.iloc[0]
            a, b = split_teams(teams, sp)
            if a is None:
                continue
            gb = sched.get((sp, b))
            if gb is None:
                continue
            cur = gb[gb.date == d]
            if not len(cur):
                continue
            if int(cur.home.iloc[0]) == 1: ok += 1
            else: rev += 1
        res[sp] = {"second_team_is_home": ok, "second_team_is_away": rev}
    return res

def add_features(D, dd, boxes, cov):
    sched = build_team_schedule(dd)
    cov["event_order_check"] = verify_event_order(D, sched)
    P = build_player_hist(boxes)
    IR = InjuryReports(dd)
    cov["injury_reports"] = getattr(IR, "info", {"available": False})
    feats = []
    cache_team = {}; cache_abs = {}; cache_use = {}; cache_inj = {}
    for r in D.itertuples(index=False):
        sp = r.sport; date = r.date
        f = {}
        a, b = split_teams(r.teams, sp) if sp in PRO_TEAMS else (None, None)
        away_team, home_team = a, b
        # subject team
        if r.kind == "prop":
            team = r.pteam if isinstance(r.pteam, str) else r.sel_team
        elif r.kind == "total":
            team = home_team
        else:
            team = r.sel_team
        opp = None
        if team is not None and away_team is not None:
            opp = home_team if team == away_team else (away_team if team == home_team else None)
        f["subj_team"] = team; f["opp_team"] = opp
        f["away_team_ev"] = away_team; f["home_team_ev"] = home_team
        if sp in ("NBA", "NHL", "NFL") and team is not None and opp is not None:
            k = (sp, team, opp, date)
            if k not in cache_team:
                cache_team[k] = team_sched_feats(sched, sp, team, opp, date)
            f.update(cache_team[k])
            if r.kind == "total":
                # totals: both teams; expose home/away specific fatigue
                kh = (sp, home_team, away_team, date); ka = (sp, away_team, home_team, date)
                if kh not in cache_team: cache_team[kh] = team_sched_feats(sched, sp, home_team, away_team, date)
                if ka not in cache_team: cache_team[ka] = team_sched_feats(sched, sp, away_team, home_team, date)
                fh, fa = cache_team[kh], cache_team[ka]
                f["home_is_b2b"] = fh.get("is_b2b"); f["away_is_b2b"] = fa.get("is_b2b")
                f["both_b2b"] = int(fh.get("is_b2b", 0) == 1 and fa.get("is_b2b", 0) == 1) if ("is_b2b" in fh and "is_b2b" in fa) else np.nan
                f["any_b2b"] = int(fh.get("is_b2b", 0) == 1 or fa.get("is_b2b", 0) == 1) if ("is_b2b" in fh and "is_b2b" in fa) else np.nan
                f["either_3in4"] = int(fh.get("three_in_four", 0) == 1 or fa.get("three_in_four", 0) == 1) if "three_in_four" in fh else np.nan
                f["away_road_trip_len"] = fa.get("away_streak_len")
        # player workload
        if r.kind == "prop" and sp in ("NBA", "NHL") and r.pid is not None:
            f.update(player_workload(P, sp, r.pid, date))
        # spillover: prior-game absence proxy + pregame injury report
        if sp in ("NBA", "NHL") and team is not None and r.kind in ("prop", "moneyline", "spread", "team_total", "total"):
            teams_for_spill = [team] if r.kind != "total" else [home_team, away_team]
            agg = {"absent_last1_usage": 0.0, "absent_last2_usage": 0.0, "absent_last1_n": 0, "top2_absent_last1": 0,
                   "inj_report_available": 0, "inj_out_usage": 0.0, "inj_dtd_usage": 0.0, "inj_out_n": 0, "top2_out_pregame": 0,
                   "top2_dtd_pregame": 0, "inj_out_usage_opp": 0.0, "top2_out_opp": 0, "self_listed_status": None}
            avail_any = False
            inj_ts, inj = (None, None)
            if sp == "NBA":
                kk = r.snap_ts
                if kk not in cache_inj:
                    cache_inj[kk] = IR.as_of(kk)
                inj_ts, inj = cache_inj[kk]
            for ti, tm in enumerate(teams_for_spill):
                if tm is None:
                    continue
                ka = (sp, tm, date)
                if ka not in cache_abs:
                    cache_abs[ka] = absence_flags(P, sp, tm, date)[0]
                if ka not in cache_use:
                    cache_use[ka] = usage_table(P, sp, tm, date)
                absf = cache_abs[ka]; U = cache_use[ka]
                if not len(U):
                    continue
                tot = float(U.usage.sum()) or np.nan
                U = U.assign(share=U.usage / tot).sort_values("usage", ascending=False)
                top2 = list(U.pid.head(2))
                share = dict(zip(U.pid, U.share))
                self_pid = str(r.pid) if (r.kind == "prop" and r.pid is not None) else None
                for pid, (m1, m2) in absf.items():
                    if pid == self_pid:
                        continue
                    if pid in share:
                        agg["absent_last1_usage"] += share[pid]; agg["absent_last1_n"] += 1
                        if m2: agg["absent_last2_usage"] += share[pid]
                        if pid in top2: agg["top2_absent_last1"] = 1
                if inj is not None and tm in inj:
                    avail_any = True
                    for pid, stt in inj[tm].items():
                        if pid == self_pid:
                            agg["self_listed_status"] = stt
                            continue
                        sh = share.get(pid, 0.0)
                        if stt in ("Out", "Suspension"):
                            agg["inj_out_usage"] += sh; agg["inj_out_n"] += 1
                            if pid in top2: agg["top2_out_pregame"] = 1
                        elif stt == "Day-To-Day":
                            agg["inj_dtd_usage"] += sh
                            if pid in top2: agg["top2_dtd_pregame"] = 1
            # opponent injuries for team markets
            if inj is not None and r.kind in ("moneyline", "spread", "team_total") and opp is not None and opp in inj:
                ka = (sp, opp, date)
                if ka not in cache_use: cache_use[ka] = usage_table(P, sp, opp, date)
                U = cache_use[ka]
                if len(U):
                    tot = float(U.usage.sum()) or np.nan
                    U = U.assign(share=U.usage / tot).sort_values("usage", ascending=False)
                    top2 = list(U.pid.head(2)); share = dict(zip(U.pid, U.share))
                    for pid, stt in inj[opp].items():
                        if stt in ("Out", "Suspension"):
                            agg["inj_out_usage_opp"] += share.get(pid, 0.0)
                            if pid in top2: agg["top2_out_opp"] = 1
            agg["inj_report_available"] = int(avail_any)
            agg["inj_snapshot_ts"] = str(inj_ts) if inj_ts is not None else None
            f.update(agg)
        feats.append(f)
    F = pd.DataFrame(feats, index=D.index)
    D = pd.concat([D, F], axis=1)
    D["team_missing_usage_share"] = D[["inj_out_usage", "absent_last1_usage"]].max(axis=1) if "inj_out_usage" in D else np.nan
    D["top2_missing"] = ((D.get("top2_out_pregame", 0) == 1) | (D.get("top2_absent_last1", 0) == 1)).astype(int)
    # coverage
    props = D[D.kind == "prop"]
    cov["prop_rows"] = int(len(props))
    for sp in ("NBA", "NHL"):
        x = props[props.sport == sp]
        cov[f"{sp}_prop_rows"] = int(len(x))
        cov[f"{sp}_prop_with_absence_proxy"] = int(x.absent_last1_usage.notna().sum()) if "absent_last1_usage" in x else 0
        cov[f"{sp}_prop_with_pregame_injury_report"] = int((x.inj_report_available == 1).sum()) if "inj_report_available" in x else 0
        cov[f"{sp}_prop_top2_absent_last1"] = int((x.top2_absent_last1 == 1).sum()) if "top2_absent_last1" in x else 0
        cov[f"{sp}_prop_top2_out_pregame"] = int((x.top2_out_pregame == 1).sum()) if "top2_out_pregame" in x else 0
    tm = D[D.kind != "prop"]
    cov["team_rows"] = int(len(tm))
    cov["team_rows_with_schedule"] = int(tm.is_b2b.notna().sum()) if "is_b2b" in tm else 0
    cov["prop_rows_with_schedule"] = int(props.is_b2b.notna().sum()) if "is_b2b" in props else 0
    cov["nba_rows_with_pregame_injury_report"] = int((D.inj_report_available == 1).sum()) if "inj_report_available" in D else 0
    return D

# =============================================================================
# Within-player ladder skew (leave-one-rung-out) at the decision snapshot
# =============================================================================
def add_ladder(D):
    D = D.copy()
    D["ladder"] = np.where(D.kind == "prop", D.sport + "|" + D.series + "|" + D.ev + "|" + D.subj.astype(str), D.sport + "|" + D.series + "|" + D.ev)
    D["p_ladder_loo"] = np.nan; D["n_rungs"] = 1
    pr = D[(D.kind == "prop") & D.thr.notna()]
    loo = {}
    for lad, g in pr.groupby("ladder"):
        # ladder rungs must come from the same snapshot; decision snapshots can differ per ticker -> use each ticker's own decision quote
        gg = g.drop_duplicates("thr").sort_values("thr")
        n = len(gg)
        for t in g.ticker:
            D.loc[D.ticker == t, "n_rungs"] = n
        if n >= 3:
            o, fams, dsp = ladder_loo(gg.thr.astype(int).values, gg.mid.values)
            for t, thr in zip(gg.ticker, gg.thr):
                pass
            m = dict(zip(gg.thr, o))
            for t, thr in zip(g.ticker, g.thr):
                loo[t] = m.get(thr, np.nan)
    D["p_ladder_loo"] = D.ticker.map(loo)
    D["loo_resid_mid"] = D.mid - D.p_ladder_loo
    return D
