
# ----------------------------------------------------------------------------- sportsbook odds
def amer_prob(price):
    price = np.asarray(price, float)
    return np.where(price < 0, -price / (-price + 100.0), 100.0 / (price + 100.0))

def power_devig(pa, pb):
    """Power devig of two implied probs; returns fair prob of side a."""
    pa = float(np.clip(pa, 1e-6, 1 - 1e-6)); pb = float(np.clip(pb, 1e-6, 1 - 1e-6))
    if pa + pb <= 1.0:
        return pa / (pa + pb)
    lo, hi = 1.0, 10.0
    for _ in range(40):
        k = 0.5 * (lo + hi)
        if pa ** k + pb ** k > 1.0: lo = k
        else: hi = k
    k = 0.5 * (lo + hi)
    a = pa ** k
    return a / (a + pb ** k)

def load_odds(dd):
    od = pd.read_parquet(os.path.join(dd, "sharp_event_odds.parquet"))
    n0 = len(od)
    od["commence"] = pd.to_datetime(od.commence_time, utc=True, errors="coerce")
    od["snap"] = pd.to_datetime(od.snapshot_ts, utc=True, errors="coerce")
    od = od[od.commence.notna() & (od.commence < CUTOFF_UTC) & (od.snap <= od.commence)].copy()
    od["ldate"] = od.commence.dt.tz_convert("America/New_York").dt.tz_localize(None).dt.normalize()
    _audit("sharp_event_odds_pregame", od, "ldate", n0)
    assert (od.snap <= od.commence).all(), "post-commence sportsbook snapshot"
    od["sport_u"] = od.sport.astype(str).str.upper()
    od["imp"] = amer_prob(od.price)
    od["home_c"] = od.home_team.map(canon_team)
    od["away_c"] = od.away_team.map(canon_team)
    od["is_open"] = od.kind.astype(str).eq("open")
    # latest pregame snapshot per event x kind-group (open vs close)
    return od

def _latest(df):
    """keep, for each event and open/close group, rows from the latest snapshot."""
    key = ["event_id", "is_open"]
    last = df.groupby(key).snap.transform("max")
    return df[df.snap == last]

class OddsIndex:
    def __init__(self, od):
        self.od = od
        ev = od[["sport_u", "event_id", "ldate", "home_c", "away_c"]].drop_duplicates()
        self.events = ev
        self.team_events = {}
        for r in ev.itertuples():
            for t in (r.home_c, r.away_c):
                self.team_events.setdefault((r.sport_u, r.ldate, t), set()).add(r.event_id)
        self.ev_teams = {r.event_id: (r.home_c, r.away_c) for r in ev.itertuples()}
        pl = od[od.player.notna()][["sport_u", "event_id", "player"]].drop_duplicates()
        pl["pk"] = pl.player.map(player_key)
        pl = pl[pl.pk.notna()].merge(ev[["event_id", "ldate"]], on="event_id")
        self.players = {}
        for r in pl.itertuples():
            self.players.setdefault((r.sport_u, r.ldate), []).append((r.pk, r.player, r.event_id))
        self.by_event = dict(tuple(od.groupby("event_id")))
        # overround estimates for one-sided markets: median overround of two-way quotes by (sport, book, family)
        self.overround = {}

    def find_event_by_team(self, sport, ldate, team_c):
        s = self.team_events.get((sport, ldate, team_c))
        if s and len(s) == 1: return next(iter(s))
        return None

    def find_player(self, sport, ldate, sel):
        lst = self.players.get((sport, ldate))
        if not lst: return None, "no_event_or_players_on_date"
        s = str(sel).lower()
        c = [(pk, p, e) for pk, p, e in lst if pk in s]
        if not c: return None, "player_not_in_book_props"
        L = max(len(x[0]) for x in c)
        c = [x for x in c if len(x[0]) == L]
        names = set(x[1] for x in c)
        if len(names) > 1: return None, "ambiguous_player"
        return (c[0][1], c[0][2]), "ok"

def _book_quotes(rows_a, rows_b):
    """rows_a/rows_b: DataFrame with bookmaker, imp for side a and side b (same book). Returns per-book dict."""
    out = {}
    a = rows_a.groupby("bookmaker").imp.median()
    b = rows_b.groupby("bookmaker").imp.median() if rows_b is not None and len(rows_b) else pd.Series(dtype=float)
    for bk, pa in a.items():
        if bk in b.index:
            pb = float(b[bk])
            out[bk] = {"p_mult": float(pa / (pa + pb)), "p_pow": power_devig(pa, pb), "two_way": True, "overround": float(pa + pb - 1)}
        else:
            out[bk] = {"p_raw": float(pa), "two_way": False}
    return out

def summarize_books(bq, fallback_overround):
    if not bq:
        return None
    two = {k: v for k, v in bq.items() if v["two_way"]}
    res = {"n_books": len(bq), "n_books_two_way": len(two)}
    if two:
        pm = np.array([v["p_mult"] for v in two.values()]); pp = np.array([v["p_pow"] for v in two.values()])
        res.update({"p_mult": float(np.median(pm)), "p_pow": float(np.median(pp)), "p_book_median": float(np.median(pp)),
                    "book_dispersion_std": float(np.std(pp)) if len(pp) > 1 else 0.0,
                    "overround": float(np.median([v["overround"] for v in two.values()])), "devig": "two_way"})
        sharp = [v["p_pow"] for k, v in two.items() if k in SHARP_BOOKS]
    else:
        pr = np.array([v["p_raw"] for v in bq.values()])
        ovr = fallback_overround if fallback_overround is not None and np.isfinite(fallback_overround) else 0.06
        adj = np.clip(pr / (1.0 + max(ovr, 0.0)), 1e-4, 1 - 1e-4)
        res.update({"p_mult": float(np.median(adj)), "p_pow": float(np.median(adj)), "p_book_median": float(np.median(adj)),
                    "book_dispersion_std": float(np.std(adj)) if len(adj) > 1 else 0.0, "overround": float(ovr),
                    "devig": "one_sided_overround_adjusted"})
        sharp = [float(np.clip(v["p_raw"] / (1.0 + max(ovr, 0.0)), 1e-4, 1 - 1e-4)) for k, v in bq.items() if k in SHARP_BOOKS]
    res["p_sharp_novig"] = float(np.median(sharp)) if sharp else res["p_pow"]
    res["sharp_book_present"] = int(len(sharp) > 0)
    pin = [v.get("p_pow") for k, v in two.items() if k == "pinnacle"]
    res["p_pinnacle_novig"] = float(pin[0]) if pin else np.nan
    return res
