
# ----------------------------------------------------------------------------- loading
def load_legs(dd):
    lg = pd.read_parquet(os.path.join(dd, "kalshi_combo_legs.parquet"))
    n0 = len(lg)
    pt = lg.market_ticker.map(parse_ticker)
    lg["event_date"] = [x[0] for x in pt]
    lg["event"] = [x[1] for x in pt]
    lg["sport"] = lg.sport.astype(str).str.upper().replace({"CBB": "NCAAB", "CFB": "NCAAF"})
    bad = lg.groupby("ticker").apply(lambda g: bool(g.event_date.isna().any() or (g.event_date >= CUTOFF).any() or (~g.sport.isin(CORE)).any()))
    bad_t = set(bad[bad].index)
    excl = {"tickets_total": int(lg.ticker.nunique()), "tickets_excluded": len(bad_t)}
    lg = lg[~lg.ticker.isin(bad_t)].copy()
    _audit("kalshi_combo_legs", lg, "event_date", n0)
    lg["side"] = lg.side.astype(str).str.lower()
    lg["series"] = lg.series.astype(str).str.upper()
    lg["prot"] = lg.series.str.contains("PROT").astype(int)
    # placement times from real ticket legs export
    rt = pd.read_csv(os.path.join(dd, "real_ticket_legs_export.csv"))
    rt = rt[rt.platform == "kalshi"].copy()
    rt["key"] = rt.ticket_id.astype(str).str.replace("KXMVECROSSCATEGORY0-", "KXMVECROSSCATEGORY-", regex=False)
    rt["placed"] = pd.to_datetime(rt.time_placed_utc, errors="coerce", utc=True)
    pe = rt.market_or_ticker.map(parse_ticker)
    rt["event_date"] = [x[0] for x in pe]
    n_rt = len(rt)
    rt = rt[rt.event_date.notna() & (rt.event_date < CUTOFF)]
    _audit("real_ticket_legs_export", rt, "event_date", n_rt)
    rt["is_prot_export"] = rt.is_protected.astype(str).str.lower().isin(["yes", "true", "1"]).astype(int)
    r1 = rt[["key", "leg_index", "placed", "fill_price", "closing_market_price", "is_prot_export"]].drop_duplicates(["key", "leg_index"])
    lg = lg.merge(r1, left_on=["ticker", "leg_idx"], right_on=["key", "leg_index"], how="left")
    # legs_all: lead time, in-game flag, placed
    rows = []
    with open(os.path.join(dd, "legs_all.jsonl")) as f:
        for line in f:
            try: rows.append(json.loads(line))
            except Exception: pass
    la = pd.DataFrame(rows)
    la["slate"] = pd.to_datetime(la["slate_date"].fillna(la["date"]), errors="coerce")
    n_la = len(la)
    la = la[la.slate < CUTOFF]
    _audit("legs_all_jsonl", la, "slate", n_la)
    la["placed_la"] = pd.to_datetime(la.placed, errors="coerce", utc=True)
    la2 = la[["combo", "ticker", "lead_h", "placed_in_game", "placed_la", "spread"]].drop_duplicates(["combo", "ticker"])
    lg = lg.merge(la2, left_on=["ticker", "market_ticker"], right_on=["combo", "ticker"], how="left", suffixes=("", "_la"))
    lg["placed"] = lg.placed.fillna(lg.placed_la)
    lg["ask"] = pd.to_numeric(lg.side_ask, errors="coerce")
    lg["ask_source"] = np.where(lg.ask.notna(), "side_ask", None)
    m = lg.ask.isna() & lg.fill_price.notna()
    lg.loc[m, "ask"] = lg.loc[m, "fill_price"]; lg.loc[m, "ask_source"] = "export_fill_price"
    px = lg[lg.ask.notna()].groupby(["market_ticker", "side"]).ask.median()
    m = lg.ask.isna()
    if m.any():
        lg.loc[m, "ask"] = [px.get((a, b), np.nan) for a, b in zip(lg.market_ticker[m], lg.side[m])]
        lg.loc[m & lg.ask.notna(), "ask_source"] = "same_market_other_ticket"
    lg["prot"] = ((lg.prot == 1) | (lg.is_prot_export.fillna(0) == 1)).astype(int)
    lg["outcome"] = lg.outcome.astype(str)
    lg["placed_in_game"] = lg.placed_in_game.map(lambda x: 1 if x is True else (0 if x is False else np.nan))
    excl["leg_ask_sources"] = {str(k): int(v) for k, v in lg.ask_source.value_counts(dropna=False).items()}
    excl["legs_with_placement_time"] = int(lg.placed.notna().sum())
    excl["legs_with_lead_h"] = int(lg.lead_h.notna().sum())
    return lg, excl

def load_snapshots(dd):
    s = pd.read_parquet(os.path.join(dd, "kalshi_pregame_snapshots.parquet"))
    n0 = len(s)
    s["snap_ts"] = pd.to_datetime(s.snapshot_id, format="%Y%m%dT%H%MZ", utc=True, errors="coerce")
    s["start"] = pd.to_datetime(s.game_start_utc, utc=True, errors="coerce")
    s["side"] = s.side.astype(str).str.lower()
    s = s[s.snap_ts.notna() & s.start.notna() & (s.start < CUTOFF_UTC) & (s.snap_ts <= s.start) & (s.pregame == True)].copy()
    s["gdate"] = s.start.dt.tz_convert("America/New_York").dt.tz_localize(None).dt.normalize()
    _audit("kalshi_pregame_snapshots", s, "gdate", n0)
    s = s[s.ask.notna() & (s.ask > 0) & (s.ask < 1)]
    s = s.sort_values(["ticker", "side", "snap_ts"]).drop_duplicates(["ticker", "side", "snap_ts"], keep="last")
    return s

def load_tickets_export(dd):
    t = pd.read_csv(os.path.join(dd, "real_tickets_export.csv"))
    t = t[t.platform == "kalshi"].copy()
    t["key"] = t.ticket_id.astype(str).str.replace("KXMVECROSSCATEGORY0-", "KXMVECROSSCATEGORY-", regex=False)
    t["placed"] = pd.to_datetime(t.time_placed_utc, errors="coerce", utc=True)
    n0 = len(t)
    t = t[t.placed.notna() & (t.placed < CUTOFF_UTC)]
    _audit("real_tickets_export", t.assign(d=t.placed.dt.tz_convert("America/Los_Angeles").dt.tz_localize(None)), "d", n0)
    return t.drop_duplicates("key")

def input_manifest(dd):
    out = []
    for fn in sorted(os.listdir(dd)):
        p = os.path.join(dd, fn)
        if os.path.isfile(p) and not fn.endswith((".db", ".sqlite", "-wal", "-shm")):
            out.append({"file": fn, "bytes": os.stat(p).st_size, "sha256": sha256_file(p)})
    return out

# ----------------------------------------------------------------------------- snapshot path features
def attach_paths(legs, snaps):
    """For each leg, use recorded pregame snapshots of its market+side (Protected legs -> base series proxy)."""
    legs = legs.copy()
    legs["snap_ticker"] = np.where(legs.prot == 1, legs.market_ticker.map(base_ticker), legs.market_ticker)
    legs["snap_proxy"] = (legs.prot == 1).astype(int)
    groups = {k: g for k, g in snaps.groupby(["ticker", "side"])}
    out = {c: [] for c in ["snap_n", "entry_snap_ask", "entry_snap_bid", "first_ask", "close_ask", "close_bid", "later_ask", "later_n",
                           "min_later_ask", "entry_snap_lead_min", "close_lead_min", "no_entry_ask", "no_close_ask", "snap_found"]}
    opp = {"yes": "no", "no": "yes"}
    for r in legs.itertuples():
        g = groups.get((r.snap_ticker, r.side))
        rec = {c: np.nan for c in out}
        rec["snap_found"] = 0; rec["snap_n"] = 0; rec["later_n"] = 0
        if g is not None and len(g):
            ts = g.snap_ts.values
            asks = g.ask.values.astype(float); bids = g.bid.values.astype(float)
            lead = g.minutes_to_tip.values.astype(float)
            rec["snap_found"] = 1; rec["snap_n"] = len(g)
            rec["first_ask"] = asks[0]
            rec["close_ask"] = asks[-1]; rec["close_bid"] = bids[-1]; rec["close_lead_min"] = lead[-1]
            if pd.notna(r.placed):
                p = np.datetime64(pd.Timestamp(r.placed).tz_convert("UTC").tz_localize(None))
                before = np.where(ts <= p)[0]
                after = np.where(ts > p)[0]
                if len(before):
                    i = before[-1]
                    rec["entry_snap_ask"] = asks[i]; rec["entry_snap_bid"] = bids[i]; rec["entry_snap_lead_min"] = lead[i]
                if len(after):
                    rec["later_n"] = len(after)
                    rec["later_ask"] = asks[after[-1]]
                    rec["min_later_ask"] = float(np.min(asks[after]))
            gn = groups.get((r.snap_ticker, opp.get(r.side, "no")))
            if gn is not None and len(gn) and pd.notna(r.placed):
                p = np.datetime64(pd.Timestamp(r.placed).tz_convert("UTC").tz_localize(None))
                b2 = np.where(gn.snap_ts.values <= p)[0]
                if len(b2): rec["no_entry_ask"] = float(gn.ask.values[b2[-1]])
                rec["no_close_ask"] = float(gn.ask.values[-1])
        for c in out:
            out[c].append(rec[c])
    for c in out:
        legs[c] = out[c]
    # lead time: prefer recorded lead_h; else minutes from placement to game start from snapshots
    st = snaps.drop_duplicates("ticker").set_index("ticker").start
    legs["game_start"] = legs.snap_ticker.map(st)
    calc = (legs.game_start - legs.placed).dt.total_seconds() / 3600.0
    legs["lead_h_use"] = legs.lead_h.astype(float)
    legs["lead_h_use"] = legs.lead_h_use.fillna(calc)
    legs["in_game"] = np.where(legs.placed_in_game.notna(), legs.placed_in_game, np.where(legs.lead_h_use.notna(), (legs.lead_h_use < 0).astype(float), np.nan))
    legs["move_entry_to_close"] = legs.close_ask - legs.entry_snap_ask
    legs["move_first_to_entry"] = legs.entry_snap_ask - legs.first_ask
    legs["snap_spread"] = legs.entry_snap_ask - legs.entry_snap_bid
    return legs
