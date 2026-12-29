
def lineup_vacated_colisting(pg, usage_col, lookback=8, min_hist=3, frac=0.6):
    """Game listings pool both teams and carry no team labels (NBA/NFL prop legs).
    Teammate proxy: q is a teammate of p if q was co-listed with p in >= frac of p's previous
    `lookback` listed games (>= min_hist). Vacated for a game = prior usage of distinct
    teammate-proxy players of today's listed players who are absent from today's listing.
    Uses only games strictly before the current date. Returns one row per gid."""
    pg = pg.dropna(subset=["date"]).copy()
    pg["player"] = pg["player"].astype(str)
    games = pg.groupby("gid").agg(date=("date", "min")).reset_index().sort_values(["date", "gid"])
    members = {g: dict(zip(sub["player"], sub[usage_col].astype(float))) for g, sub in pg.groupby("gid")}
    hist = {}  # player -> list of sets (chronological)
    recs = []
    for _, r in games.iterrows():
        g = r.gid
        present = members[g]
        pset = set(present)
        absent = {}
        for p in pset:
            h = hist.get(p, [])
            if len(h) < min_hist:
                continue
            recent = h[-lookback:]
            cnt = {}
            for s in recent:
                for q in s:
                    if q != p:
                        cnt[q] = cnt.get(q, 0) + 1
            need = max(2, frac * len(recent))
            for q, c in cnt.items():
                if c >= need and q not in pset:
                    absent.setdefault(q, []).append(c)
        # usage of absent players: last known usage from their own history listings
        vac = 0.0
        for q in absent:
            u = last_usage.get(q, np.nan)
            if np.isfinite(u):
                vac += float(u)
        listed_usage = float(np.nansum(np.asarray(list(present.values()), float)))
        recs.append((g, r.date, len(pset), vac, len(absent), listed_usage))
        for p, u in present.items():
            hist.setdefault(p, []).append(pset)
            if np.isfinite(u):
                last_usage[p] = float(u)
    return pd.DataFrame(recs, columns=["gid", "date", "lu_n_listed", "lu_vacated", "lu_n_absent_reg", "lu_listed_usage"])

last_usage = {}
