
# -----------------------------------------------------------------------------
# sportsbook OPEN ladders (Batch 09 extract)
# -----------------------------------------------------------------------------
def norm_team(n):
    s = unicodedata.normalize("NFKD", str(n)).encode("ascii", "ignore").decode().lower()
    s = s.replace("&", " and ").replace("'", "").replace(".", " ")
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    return re.sub(r"\s+", " ", s).strip()

def amer_prob(price):
    price = np.asarray(price, float)
    return np.where(price < 0, -price / (-price + 100.0), 100.0 / (price + 100.0))

class BookLadders:
    """Pregame sportsbook alternate spread/total ladders. Uses OPEN snapshots when taken before the decision time,
    otherwise the CLOSE snapshot only if it precedes the decision time. Devig: two-way power/multiplicative median across books."""
    def __init__(self, dd):
        od = pd.read_parquet(os.path.join(dd, "sharp_event_odds.parquet"))
        n0 = len(od)
        od = od[od.market.isin(["alternate_spreads", "alternate_totals"])].copy()
        od["commence"] = pd.to_datetime(od.commence_time, utc=True, errors="coerce")
        od["snap"] = pd.to_datetime(od.snapshot_ts, utc=True, errors="coerce")
        od = od[od.commence.notna() & od.snap.notna() & (od.commence < CUTOFF_UTC) & (od.snap <= od.commence)]
        od["ldate"] = od.commence.dt.tz_convert("America/New_York").dt.tz_localize(None).dt.normalize()
        _audit("sharp_event_odds_team_ladders", od, "ldate", n0)
        od["sport_u"] = od.sport.astype(str).str.upper()
        od["imp"] = amer_prob(od.price)
        name2code = {}
        for sp, mp in PRO_TEAMS.items():
            for c, nm in mp.items():
                name2code[(sp, norm_team(nm))] = c
        name2code[("NHL", "utah hockey club")] = "UTA"
        od["home_c"] = [name2code.get((s, norm_team(h))) for s, h in zip(od.sport_u, od.home_team)]
        od["away_c"] = [name2code.get((s, norm_team(a))) for s, a in zip(od.sport_u, od.away_team)]
        self.od = od
        self.events = {}
        ev = od[["sport_u", "event_id", "ldate", "home_c", "away_c"]].drop_duplicates()
        for r in ev.itertuples():
            if r.home_c and r.away_c:
                self.events.setdefault((r.sport_u, r.ldate, frozenset([r.home_c, r.away_c])), []).append((r.event_id, r.home_c))
        self.by_event = dict(tuple(od.groupby("event_id")))
        self.cache = {}

    def find(self, sport, date, a, b):
        for dd_ in [0, -1, 1]:
            k = (sport, date + pd.Timedelta(days=dd_), frozenset([a, b]))
            if k in self.events:
                return self.events[k][0]
        return None

    def ladder(self, event_id, decision_ts):
        key = (event_id, decision_ts)
        if key in self.cache: return self.cache[key]
        g = self.by_event.get(event_id)
        res = None
        if g is not None:
            gg = g[g.snap <= decision_ts]
            if len(gg):
                # latest snapshot per kind, prefer the most recent snapshot overall
                last = gg.snap.max()
                gg = gg[gg.snap == last]
                res = {"snap": last, "kind": str(gg.kind.iloc[0]), "rows": gg}
        self.cache[key] = res
        return res

    def prob(self, sport, date, team_a, team_b, decision_ts, kind, sel_team, thr, home_code):
        """Book no-vig P(YES) for a Kalshi team contract."""
        f = self.find(sport, date, team_a, team_b)
        if f is None: return np.nan, None
        eid, book_home = f
        lad = self.ladder(eid, decision_ts)
        if lad is None: return np.nan, None
        rows = lad["rows"]
        code_of = lambda nm: None
        name2code = {(sp, norm_team(n)): c for sp, mp in PRO_TEAMS.items() for c, n in mp.items()}
        name2code[("NHL", "utah hockey club")] = "UTA"
        if kind in ("spread", "moneyline"):
            sp = rows[rows.market == "alternate_spreads"].copy()
            if not len(sp): return np.nan, lad["kind"]
            sp["oc"] = [name2code.get((sport, norm_team(o))) for o in sp.outcome]
            if kind == "moneyline":
                line = -0.5   # team -0.5 == team wins (spread of 0.5)
                want = sel_team
            else:
                line = -(thr - 0.5)  # team wins by >= thr <=> team spread -(thr-0.5)
                want = sel_team
            a = sp[(sp.oc == want) & (np.isclose(sp.point, line))]
            b = sp[(sp.oc != want) & (sp.oc.notna()) & (np.isclose(sp.point, -line))]
            if not len(a): return np.nan, lad["kind"]
            pa = a.groupby("bookmaker").imp.median()
            pb = b.groupby("bookmaker").imp.median() if len(b) else pd.Series(dtype=float)
            vals = []
            for bk, v in pa.items():
                if bk in pb.index: vals.append(v / (v + pb[bk]))
                else: vals.append(v / 1.05)
            return float(np.median(vals)), lad["kind"]
        if kind == "total":
            tt = rows[rows.market == "alternate_totals"].copy()
            if not len(tt): return np.nan, lad["kind"]
            line = thr - 0.5
            o = tt[(tt.outcome.str.lower() == "over") & (np.isclose(tt.point, line))]
            u = tt[(tt.outcome.str.lower() == "under") & (np.isclose(tt.point, line))]
            if not len(o): return np.nan, lad["kind"]
            po = o.groupby("bookmaker").imp.median(); pu = u.groupby("bookmaker").imp.median() if len(u) else pd.Series(dtype=float)
            vals = []
            for bk, v in po.items():
                vals.append(v / (v + pu[bk]) if bk in pu.index else v / 1.05)
            return float(np.median(vals)), lad["kind"]
        return np.nan, lad["kind"]
