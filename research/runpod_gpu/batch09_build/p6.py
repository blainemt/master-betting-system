
SHARP_COLS = ["p_sharp_novig", "p_pinnacle_novig", "p_book_median", "p_mult", "p_pow", "book_dispersion_std", "n_books",
              "n_books_two_way", "sharp_book_present", "move_open_to_close"]

def _thr_point(thr_s):
    try:
        v = float(thr_s)
    except Exception:
        return None
    return v - 0.5

def match_leg(idx, code_map, sport, ldate, series, teams, sel, thr_s, side, kind):
    """Return (quote dict or None, reason). Quote probabilities are for the LEG side."""
    yes = side == "YES"
    if kind == "period":
        return None, "period_market_not_in_books"
    if kind == "team_total":
        return None, "team_total_not_in_books"
    if kind == "player":
        mk = PLAYER_MARKETS.get(series)
        if mk is None:
            return None, "player_market_not_in_books"
        (pl, eid), why = idx.find_player(sport, ldate, sel)
        if pl is None:
            return None, why
        if mk == "player_anytime_td":
            q = quote_player(idx, eid, pl, mk, None, True, anytime=True)
        else:
            pt = _thr_point(thr_s)
            if pt is None: return None, "no_threshold"
            q = quote_player(idx, eid, pl, mk, pt, want_over=yes)
        if q is None: return None, "line_not_quoted"
        if mk == "player_anytime_td" and not yes:
            for k in ["p_mult", "p_pow", "p_book_median", "p_sharp_novig", "p_pinnacle_novig"]:
                q[k] = 1 - q[k] if np.isfinite(q[k]) else q[k]
            if np.isfinite(q.get("move_open_to_close", np.nan)): q["move_open_to_close"] = -q["move_open_to_close"]
        q["book_event"] = eid; q["book_entity"] = pl
        return q, "ok"
    # team markets
    code = selection_team_code(sel, teams, sport) if kind in ("spread", "moneyline") else None
    eid = None; why = ""
    if sport in PRO_TEAMS:
        a, b = split_teams(teams, sport)
        if a is None: return None, "team_codes_unparsed"
        eid = idx.find_event_by_team(sport, ldate, canon_team(PRO_TEAMS[sport][a]))
        if eid is None:
            eid = idx.find_event_by_team(sport, ldate, canon_team(PRO_TEAMS[sport][b]))
        if eid is None: return None, "no_book_event_on_date"
    else:
        codes = []
        if code: codes.append(code)
        # other code
        if code and teams and teams.startswith(code): codes.append(teams[len(code):])
        elif code and teams and teams.endswith(code): codes.append(teams[:len(teams) - len(code)])
        eid, why = college_event_lookup(idx, sport, ldate, code_map, codes if codes else [teams])
        if eid is None: return None, why
    home, away = idx.ev_teams[eid]
    if kind == "total":
        pt = _thr_point(sel) if thr_s is None else _thr_point(thr_s)
        # totals ticker: KXNBATOTAL-..-223 -> selection holds the number
        if pt is None:
            m = re.search(r"(\d+)", sel or "")
            pt = float(m.group(1)) - 0.5 if m else None
        if pt is None: return None, "no_threshold"
        q = quote_total(idx, eid, pt, want_over=yes)
        if q is None: return None, "line_not_quoted"
        q["book_event"] = eid; q["book_entity"] = "total"
        return q, "ok"
    # resolve selected team name
    if sport in PRO_TEAMS:
        nm = PRO_TEAMS[sport].get(code)
        team_c = canon_team(nm) if nm else None
    else:
        nm = code_map.get((sport, code))
        team_c = None
        if nm:
            nn = norm_team(nm).replace(" state", " st")
            for t in (home, away):
                tt = t.replace(" state", " st")
                if tt.startswith(nn + " ") or tt == nn or nn.startswith(tt):
                    team_c = t; break
    if team_c is None or team_c not in (home, away):
        return None, "selected_team_unresolved"
    opp_c = away if team_c == home else home
    if kind == "moneyline":
        if yes:
            q = quote_spread(idx, eid, team_c, -0.5)
        else:
            q = quote_spread(idx, eid, opp_c, -0.5)
        if q is None: return None, "moneyline_proxy_spread_-0.5_not_quoted"
        q["devig"] = q.get("devig", "") + "|ml_via_alt_spread_-0.5"
        q["book_event"] = eid; q["book_entity"] = team_c
        return q, "ok"
    if kind == "spread":
        m = re.search(r"(\d+)$", sel or "")
        n = float(thr_s) if thr_s is not None and str(thr_s).isdigit() else (float(m.group(1)) if m else None)
        if n is None: return None, "no_threshold"
        line = n - 0.5
        if yes:
            q = quote_spread(idx, eid, team_c, -line)
        else:
            q = quote_spread(idx, eid, opp_c, line)
        if q is None: return None, "line_not_quoted"
        q["book_event"] = eid; q["book_entity"] = team_c
        return q, "ok"
    return None, "unsupported_kind"

def attach_sharp(legs, idx, code_map, datecol="event_date"):
    rows = []
    cache = {}
    for r in legs.itertuples():
        key = (r.sport, getattr(r, datecol), r.series, r.teams, r.sel, r.thr_s, r.side, r.kind)
        if key not in cache:
            try:
                cache[key] = match_leg(idx, code_map, r.sport, getattr(r, datecol), r.series, r.teams, r.sel, r.thr_s, r.side, r.kind)
            except Exception as e:
                cache[key] = (None, "match_error:" + type(e).__name__)
        q, why = cache[key]
        d = {c: np.nan for c in SHARP_COLS}
        d["match_reason"] = why
        d["devig"] = None; d["snapshot_used"] = None
        if q is not None:
            for c in SHARP_COLS:
                d[c] = q.get(c, np.nan)
            d["devig"] = q.get("devig"); d["snapshot_used"] = q.get("snapshot_used")
        rows.append(d)
    add = pd.DataFrame(rows, index=legs.index)
    out = pd.concat([legs, add], axis=1)
    out["sharp_matched"] = out.p_sharp_novig.notna().astype(int)
    out["sharp_minus_kalshi"] = out.p_sharp_novig - out.ask
    out["kalshi_overprice_ratio"] = out.ask / out.p_sharp_novig
    return out

def coverage_table(legs, label):
    g = legs.groupby(["sport", "series"]).agg(legs=("ask", "size"), with_real_ask=("ask", lambda s: int(s.notna().sum())),
                                             matched=("sharp_matched", "sum"),
                                             matched_two_way=("devig", lambda s: int((s == "two_way").sum())))
    g = g.reset_index()
    g["match_rate"] = (g.matched / g.legs).round(4)
    reasons = legs[legs.sharp_matched == 0].groupby(["sport", "series"]).match_reason.agg(lambda s: s.value_counts().index[0])
    g = g.merge(reasons.rename("top_unmatched_reason").reset_index(), on=["sport", "series"], how="left")
    g["universe"] = label
    return g
