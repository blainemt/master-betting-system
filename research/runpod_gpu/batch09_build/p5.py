
def estimate_overrounds(od):
    """median two-way overround by (sport, market family) from main two-way markets."""
    out = {}
    d = _latest(od[~od.is_open])
    fam = d.market.astype(str).str.replace("_alternate", "", regex=False)
    d = d.assign(fam=fam)
    for (sp, mk), g in d.groupby(["sport_u", "fam"]):
        if mk == "alternate_spreads":
            a = g[["event_id", "bookmaker", "outcome", "point", "imp"]].copy()
            a["opp_point"] = -a.point
            b = g[["event_id", "bookmaker", "outcome", "point", "imp"]].rename(columns={"outcome": "opp", "point": "opp_point", "imp": "imp_b"})
            m = a.merge(b, on=["event_id", "bookmaker", "opp_point"])
            m = m[m.outcome != m.opp]
            if len(m): out[(sp, mk)] = float((m.imp + m.imp_b - 1).median())
        elif mk == "player_anytime_td":
            continue
        else:
            piv = g.pivot_table(index=["event_id", "bookmaker", "player", "point"], columns="outcome", values="imp", aggfunc="median")
            if "Over" in piv and "Under" in piv:
                s = (piv["Over"] + piv["Under"] - 1).dropna()
                if len(s): out[(sp, mk)] = float(s.median())
    return out

def _close_open(g):
    return g[~g.is_open], g[g.is_open]

def quote_player(idx, event_id, player, market_base, point, want_over, anytime=False):
    g = idx.by_event.get(event_id)
    if g is None: return None
    g = g[g.player == player]
    if not len(g): return None
    close, opn = _close_open(_latest(g))
    ovr_key = (g.sport_u.iloc[0], market_base)
    fb = idx.overround.get(ovr_key)
    def calc(df):
        if anytime:
            a = df[df.market == "player_anytime_td"]
            if not len(a): return None
            bq = _book_quotes(a, None)
            return summarize_books(bq, fb if fb is not None else 0.08)
        main = df[(df.market == market_base) & (df.point == point)]
        alt = df[(df.market == market_base + "_alternate") & (df.point == point)]
        side_a, side_b = ("Over", "Under") if want_over else ("Under", "Over")
        if len(main):
            a = main[main.outcome == side_a]; b = main[main.outcome == side_b]
            if len(a):
                return summarize_books(_book_quotes(a, b), fb)
        if len(alt):
            a = alt[alt.outcome == "Over"]
            if len(a):
                r = summarize_books(_book_quotes(a, None), fb)
                if r is not None and not want_over:
                    for k in ["p_mult", "p_pow", "p_book_median", "p_sharp_novig", "p_pinnacle_novig"]:
                        r[k] = 1 - r[k] if np.isfinite(r[k]) else r[k]
                if r is not None: r["devig"] = "alternate_ladder_one_sided"
                return r
        return None
    rc = calc(close) if len(close) else None
    src = "close"
    if rc is None and len(opn):
        rc = calc(opn); src = "open_only"
    if rc is None: return None
    ro = calc(opn) if len(opn) else None
    rc["snapshot_used"] = src
    rc["move_open_to_close"] = (rc["p_sharp_novig"] - ro["p_sharp_novig"]) if (ro is not None and src == "close") else np.nan
    return rc

def quote_spread(idx, event_id, team_c, point_team):
    """prob that team covers point_team (team handicap, e.g. -5.5)."""
    g = idx.by_event.get(event_id)
    if g is None: return None
    g = g[g.market == "alternate_spreads"].copy()
    if not len(g): return None
    g["oc"] = g.outcome.map(canon_team)
    close, opn = _close_open(_latest(g))
    fb = idx.overround.get((g.sport_u.iloc[0], "alternate_spreads"))
    def calc(df):
        a = df[(df.oc == team_c) & (np.isclose(df.point, point_team))]
        if not len(a): return None
        b = df[(df.oc != team_c) & (np.isclose(df.point, -point_team))]
        return summarize_books(_book_quotes(a, b), fb)
    rc = calc(close) if len(close) else None
    src = "close"
    if rc is None and len(opn):
        rc = calc(opn); src = "open_only"
    if rc is None: return None
    ro = calc(opn) if len(opn) else None
    rc["snapshot_used"] = src
    rc["move_open_to_close"] = (rc["p_sharp_novig"] - ro["p_sharp_novig"]) if (ro is not None and src == "close") else np.nan
    return rc

def quote_total(idx, event_id, point, want_over):
    g = idx.by_event.get(event_id)
    if g is None: return None
    g = g[(g.market == "alternate_totals") & np.isclose(g.point, point)]
    if not len(g): return None
    close, opn = _close_open(_latest(g))
    fb = idx.overround.get((g.sport_u.iloc[0], "alternate_totals"))
    sa, sb = ("Over", "Under") if want_over else ("Under", "Over")
    def calc(df):
        a = df[df.outcome == sa]
        if not len(a): return None
        return summarize_books(_book_quotes(a, df[df.outcome == sb]), fb)
    rc = calc(close) if len(close) else None
    src = "close"
    if rc is None and len(opn):
        rc = calc(opn); src = "open_only"
    if rc is None: return None
    ro = calc(opn) if len(opn) else None
    rc["snapshot_used"] = src
    rc["move_open_to_close"] = (rc["p_sharp_novig"] - ro["p_sharp_novig"]) if (ro is not None and src == "close") else np.nan
    return rc

# ----------------------------------------------------------------------------- college team-code map
def build_college_code_map(legs):
    """Learn Kalshi college team code -> sportsbook-style name from leg descriptions ('A@B ...', 'X wins')."""
    votes = {}
    col = legs[legs.sport.isin(["NCAAB", "NCAAF"])]
    for r in col[["sport", "teams", "sel", "desc", "kind"]].drop_duplicates().itertuples():
        d = r.desc if isinstance(r.desc, str) else ""
        selcode = re.match(r"([A-Z]+)", r.sel or "")
        selcode = selcode.group(1) if selcode else None
        if not selcode or not r.teams: continue
        m = re.match(r"\s*([^@]+?)@([^@]+?)\s+(SPREAD|TOTAL|ML)", d)
        if m and r.kind in ("spread",):
            a_name, b_name = m.group(1).strip(), m.group(2).strip()
            mm = re.search(r"\((.+?) wins by", d)
            if mm:
                sel_name = mm.group(1).strip()
                votes.setdefault((r.sport, selcode), {}).setdefault(sel_name, 0)
                votes[(r.sport, selcode)][sel_name] += 1
        m2 = re.match(r"\s*(.+?) wins", d)
        if m2 and r.kind in ("moneyline", "spread"):
            nm = m2.group(1).strip()
            if " by " not in nm and len(nm) < 40:
                votes.setdefault((r.sport, selcode), {}).setdefault(nm, 0)
                votes[(r.sport, selcode)][nm] += 1
        if r.kind == "moneyline" and d and "@" not in d and "wins" not in d and len(d) < 40:
            nm = re.sub(r"\s*\(.*\)\s*", "", d).strip()
            votes.setdefault((r.sport, selcode), {}).setdefault(nm, 0)
            votes[(r.sport, selcode)][nm] += 1
    return {k: max(v.items(), key=lambda x: x[1])[0] for k, v in votes.items()}

def college_event_lookup(idx, sport, ldate, code_map, codes):
    """Find event whose two teams match the learned names for the two Kalshi codes (fuzzy prefix match)."""
    names = [code_map.get((sport, c)) for c in codes if c]
    names = [n for n in names if n]
    if not names: return None, "college_code_unmapped"
    evs = idx.events[(idx.events.sport_u == sport) & (idx.events.ldate == ldate)]
    if not len(evs): return None, "no_book_events_on_date"
    hits = []
    for r in evs.itertuples():
        teams = [r.home_c, r.away_c]
        ok = 0
        for n in names:
            nn = norm_team(n).replace(" state", " st")
            for t in teams:
                tt = t.replace(" state", " st")
                if tt.startswith(nn + " ") or tt == nn or nn.startswith(tt):
                    ok += 1; break
        if ok == len(names) and ok > 0:
            hits.append(r.event_id)
    hits = list(set(hits))
    if len(hits) == 1: return hits[0], "ok"
    return None, ("college_event_ambiguous" if hits else "college_event_not_found")
