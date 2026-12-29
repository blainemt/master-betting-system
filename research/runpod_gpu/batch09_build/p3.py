
# ----------------------------------------------------------------------------- loading Kalshi
def load_kalshi(dd):
    tk = pd.read_parquet(os.path.join(dd, "kalshi_combo_tickets.parquet"))
    lg = pd.read_parquet(os.path.join(dd, "kalshi_combo_legs.parquet"))
    n0 = len(lg)
    pt = lg.market_ticker.map(parse_ticker)
    lg["event_date"] = [x[0] for x in pt]
    lg["event"] = [x[1] for x in pt]
    lg["teams"] = [x[2] for x in pt]
    lg["sel"] = [x[3] for x in pt]
    lg["thr_s"] = [x[4] for x in pt]
    lg["sport"] = lg.sport.astype(str).str.upper().replace({"CBB": "NCAAB", "CFB": "NCAAF"})
    bad = lg.groupby("ticker").apply(lambda g: bool(g.event_date.isna().any() or (g.event_date >= CUTOFF).any() or (~g.sport.isin(CORE)).any()))
    bad_t = set(bad[bad].index)
    excl = {"tickets_total": int(lg.ticker.nunique()), "tickets_excluded_holdout_or_noncore_or_unparsed": len(bad_t)}
    lg = lg[~lg.ticker.isin(bad_t)].copy()
    tk = tk[~tk.ticker.isin(bad_t)].copy()
    _audit("kalshi_combo_legs", lg, "event_date", n0)
    # descriptions / protected flags
    desc, prot = {}, {}
    la_rows = []
    fp = os.path.join(dd, "legs_all.jsonl")
    if os.path.exists(fp):
        with open(fp) as f:
            for line in f:
                try: la_rows.append(json.loads(line))
                except Exception: pass
    la = pd.DataFrame(la_rows)
    if len(la):
        la["slate"] = pd.to_datetime(la["slate_date"].fillna(la["date"]), errors="coerce")
        n_la = len(la)
        la = la[la.slate < CUTOFF]
        _audit("legs_all_jsonl", la, "slate", n_la)
        for t, p in zip(la.ticker, la.player):
            if isinstance(p, str): desc.setdefault(t, p)
        for t, p in zip(la.ticker, la.player):
            if isinstance(p, str) and "PROTECTED" in p.upper(): prot[t] = True
    rt = pd.read_csv(os.path.join(dd, "real_ticket_legs_export.csv"))
    rt = rt[rt.platform == "kalshi"].copy()
    rt["key"] = rt.ticket_id.astype(str).str.replace("KXMVECROSSCATEGORY0-", "KXMVECROSSCATEGORY-", regex=False)
    pe = rt.market_or_ticker.map(parse_ticker)
    rt["event_date"] = [x[0] for x in pe]
    n_rt = len(rt)
    rt = rt[rt.event_date.notna() & (rt.event_date < CUTOFF)]
    _audit("real_ticket_legs_export", rt, "event_date", n_rt)
    for t, p in zip(rt.market_or_ticker, rt.selection_desc):
        if isinstance(p, str): desc.setdefault(t, p)
    for t, p in zip(rt.market_or_ticker, rt.is_protected):
        if str(p).lower() in ("yes", "true", "1"): prot[t] = True
    rt2 = rt[["key", "leg_index", "fill_price", "closing_market_price"]].drop_duplicates(["key", "leg_index"])
    lg = lg.merge(rt2, left_on=["ticker", "leg_idx"], right_on=["key", "leg_index"], how="left")
    lg["ask"] = pd.to_numeric(lg.side_ask, errors="coerce")
    lg["ask_source"] = np.where(lg.ask.notna(), "side_ask", None)
    m = lg.ask.isna() & lg.fill_price.notna()
    lg.loc[m, "ask"] = lg.loc[m, "fill_price"]; lg.loc[m, "ask_source"] = "export_fill_price"
    px = lg[lg.ask.notna()].groupby(["market_ticker", "side"]).ask.median()
    m = lg.ask.isna()
    if m.any():
        lg.loc[m, "ask"] = [px.get((a, b), np.nan) for a, b in zip(lg.market_ticker[m], lg.side[m])]
        lg.loc[m & lg.ask.notna(), "ask_source"] = "same_market_other_ticket"
    lg["cal_any"] = pd.to_numeric(lg.cal_p, errors="coerce")
    for c in ["model_p", "placement_p_alt"]:
        lg["cal_any"] = lg["cal_any"].fillna(pd.to_numeric(lg[c], errors="coerce"))
    lg["side"] = lg.side.astype(str).str.upper()
    lg["series"] = lg.series.astype(str).str.upper()
    lg["desc"] = lg.market_ticker.map(desc)
    lg["prot"] = (lg.series.str.contains("PROT") | lg.market_ticker.map(lambda t: prot.get(t, False))).astype(int)
    lg["kind"] = lg.series.map(leg_kind)
    lg["outcome"] = lg.outcome.astype(str)
    excl["leg_ask_sources"] = {str(k): int(v) for k, v in lg.ask_source.value_counts(dropna=False).items()}
    return tk, lg, excl, desc

def load_forward(dd, desc):
    fp = os.path.join(dd, "fs_parlay_forward_legs.parquet")
    f = pd.read_parquet(fp)
    n0 = len(f)
    f["date"] = pd.to_datetime(f.date, errors="coerce")
    f["sport"] = f.sport.astype(str).str.upper().replace({"CBB": "NCAAB"})
    f = f[(f.date < CUTOFF) & f.sport.isin(CORE) & (f.price_source == "kalshi_ask")].copy()
    f = f[f.ask.notna() & f.hit.isin([0, 1])]
    _audit("fs_parlay_forward_legs", f, "date", n0)
    f["side"] = f.side.astype(str).str.upper()
    return f

def input_manifest(dd):
    out = []
    for fn in sorted(os.listdir(dd)):
        p = os.path.join(dd, fn)
        if os.path.isfile(p) and not fn.endswith((".db", ".sqlite", "-wal", "-shm")):
            st = os.stat(p)
            out.append({"file": fn, "bytes": st.st_size, "sha256": sha256_file(p)})
    return out
