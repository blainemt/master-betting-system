#!/usr/bin/env python3
"""W3-D27 sharp-consensus discount pockets vs Kalshi (Agent37 Tier 2 job).

Reads exported research parquets from AGENT37_INPUT_DIR and writes one compact JSON
to AGENT37_OUTPUT_DIR. Research only. No SQLite, no live data, cutoff ET date <= 2026-12-26.
"""
import os, sys, re, json, math, unicodedata, time, warnings
import numpy as np
import pandas as pd
warnings.filterwarnings("ignore")

T0 = time.time()
IN = os.environ.get("AGENT37_INPUT_DIR", ".")
OUT = os.environ.get("AGENT37_OUTPUT_DIR", ".")
CUTOFF_ET = "2026-12-26"
TRAIN_END = "2026-12-12"
T0_TS = time.time()

def log(*a):
    print(f"[{time.time()-T0:7.1f}s]", *a, flush=True)

def find_file(name):
    for root, dirs, files in os.walk(IN):
        if name in files:
            return os.path.join(root, name)
    raise FileNotFoundError(name)

# ----------------------------- parsing helpers -----------------------------
MONTHS = {m: i for i, m in enumerate(["JAN","FEB","MAR","APR","MAY","JUN","JUL","AUG","SEP","OCT","NOV","DEC"], 1)}
EV_RE = re.compile(r"^(\d{2})([A-Z]{3})(\d{2})(\d{4})?([A-Z0-9]+)$")
PRO_TEAMS = {
 "NBA": ["ATL","BOS","BKN","CHA","CHI","CLE","DAL","DEN","DET","GSW","HOU","IND","LAC","LAL","MEM","MIA","MIL","MIN","NOP","NYK","OKC","ORL","PHI","PHX","POR","SAC","SAS","TOR","UTA","WAS"],
 "NHL": ["ANA","BOS","BUF","CGY","CAR","CHI","COL","CBJ","DAL","DET","EDM","FLA","LA","MIN","MTL","NSH","NJ","NYI","NYR","OTT","PHI","PIT","SJ","SEA","STL","TB","TOR","UTA","VAN","VGK","WSH","WPG"],
 "NFL": ["ARI","ATL","BAL","BUF","CAR","CHI","CIN","CLE","DAL","DEN","DET","GB","HOU","IND","JAC","KC","LV","LAC","LAR","MIA","MIN","NE","NO","NYG","NYJ","PHI","PIT","SF","SEA","TB","TEN","WAS"],
}
ALIAS = {"NBA": {"GS":"GSW","NO":"NOP","NY":"NYK","SA":"SAS","UTAH":"UTA","WSH":"WAS"},
         "NHL": {"LAK":"LA","NJD":"NJ","SJS":"SJ","TBL":"TB"},
         "NFL": {"JAX":"JAC","WSH":"WAS","LA":"LAR"}}
def kcode(sport, c):
    c = str(c).strip().upper()
    return ALIAS.get(sport, {}).get(c, c)

def parse_event(ev):
    m = EV_RE.match(str(ev))
    if not m:
        return None, None
    yy, mon, dd, hhmm, teams = m.groups()
    if mon not in MONTHS:
        return None, None
    return f"{2000+int(yy):04d}-{MONTHS[mon]:02d}-{int(dd):02d}", teams

def series_sport(series):
    s = str(series or "")
    for pre, sp in (("KXNCAAMB","NCAAB"),("KXNCAAF","NCAAF"),("KXNBA","NBA"),("KXNHL","NHL"),("KXNFL","NFL"),("KXMLB","MLB")):
        if s.startswith(pre):
            return sp
    return None

def market_kind(series):
    s = str(series or "").replace("PROT","")
    if s.endswith("SPREAD"): return "spread"
    if s.endswith("TOTAL"): return "total"
    if s.endswith("GAME"): return "moneyline"
    return "prop"

def split_teams(teams, sport):
    codes = PRO_TEAMS.get(sport)
    if not teams or not codes:
        return None, None
    for k in range(2, len(teams)-1):
        a, b = teams[:k], teams[k:]
        if a in codes and b in codes:
            return a, b
    return None, None

def parse_ticker(t):
    p = str(t).split("-")
    if len(p) < 2 or not p[0].startswith("KX"):
        return None
    series, ev = p[0], p[1]
    d, teams = parse_event(ev)
    sport = series_sport(series); kind = market_kind(series)
    out = {"series":series, "sport":sport, "kind":kind, "ev":ev, "date":d, "teams":teams,
           "sel_team":None, "subj":None, "thr":None}
    rest = p[2:]
    if not rest:
        return out
    if kind == "total":
        m = re.match(r"^(\d+)$", rest[0])
        if m: out["thr"] = float(m.group(1))
    elif kind == "spread":
        m = re.match(r"^([A-Z]+?)(\d+)$", rest[0])
        if m: out["sel_team"], out["thr"] = m.group(1), float(m.group(2))
    elif kind == "moneyline":
        if re.match(r"^[A-Z]+$", rest[0]): out["sel_team"] = rest[0]
    else:
        out["subj"] = rest[0]
        if len(rest) >= 2:
            try: out["thr"] = float(rest[-1])
            except Exception: out["thr"] = None
        codes = PRO_TEAMS.get(sport, [])
        for c in sorted(codes, key=len, reverse=True):
            if str(rest[0]).startswith(c):
                out["sel_team"] = c; break
    return out

def norm_name(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii","ignore").decode().upper()
    return re.sub(r"[^A-Z0-9 ]", " ", s).strip()

NBA_FULL = {
 "Atlanta Hawks":"ATL","Boston Celtics":"BOS","Brooklyn Nets":"BKN","Charlotte Hornets":"CHA",
 "Chicago Bulls":"CHI","Cleveland Cavaliers":"CLE","Dallas Mavericks":"DAL","Denver Nuggets":"DEN",
 "Detroit Pistons":"DET","Golden State Warriors":"GSW","Houston Rockets":"HOU","Indiana Pacers":"IND",
 "Los Angeles Clippers":"LAC","Los Angeles Lakers":"LAL","Memphis Grizzlies":"MEM","Miami Heat":"MIA",
 "Milwaukee Bucks":"MIL","Minnesota Timberwolves":"MIN","New Orleans Pelicans":"NOP","New York Knicks":"NYK",
 "Oklahoma City Thunder":"OKC","Orlando Magic":"ORL","Philadelphia 76ers":"PHI","Phoenix Suns":"PHX",
 "Portland Trail Blazers":"POR","Sacramento Kings":"SAC","San Antonio Spurs":"SAS","Toronto Raptors":"TOR",
 "Utah Jazz":"UTA","Washington Wizards":"WAS"}
NFL_FULL = {
 "Arizona Cardinals":"ARI","Atlanta Falcons":"ATL","Baltimore Ravens":"BAL","Buffalo Bills":"BUF",
 "Carolina Panthers":"CAR","Chicago Bears":"CHI","Cincinnati Bengals":"CIN","Cleveland Browns":"CLE",
 "Dallas Cowboys":"DAL","Denver Broncos":"DEN","Detroit Lions":"DET","Green Bay Packers":"GB",
 "Houston Texans":"HOU","Indianapolis Colts":"IND","Jacksonville Jaguars":"JAC","Kansas City Chiefs":"KC",
 "Las Vegas Raiders":"LV","Los Angeles Chargers":"LAC","Los Angeles Rams":"LAR","Miami Dolphins":"MIA",
 "Minnesota Vikings":"MIN","New England Patriots":"NE","New Orleans Saints":"NO","New York Giants":"NYG",
 "New York Jets":"NYJ","Philadelphia Eagles":"PHI","Pittsburgh Steelers":"PIT","San Francisco 49ers":"SF",
 "Seattle Seahawks":"SEA","Tampa Bay Buccaneers":"TB","Tennessee Titans":"TEN","Washington Commanders":"WAS"}
NHL_FULL = {
 "Anaheim Ducks":"ANA","Boston Bruins":"BOS","Buffalo Sabres":"BUF","Calgary Flames":"CGY",
 "Carolina Hurricanes":"CAR","Chicago Blackhawks":"CHI","Colorado Avalanche":"COL","Columbus Blue Jackets":"CBJ",
 "Dallas Stars":"DAL","Detroit Red Wings":"DET","Edmonton Oilers":"EDM","Florida Panthers":"FLA",
 "Los Angeles Kings":"LA","Minnesota Wild":"MIN","Montréal Canadiens":"MTL","Nashville Predators":"NSH",
 "New Jersey Devils":"NJ","New York Islanders":"NYI","New York Rangers":"NYR","Ottawa Senators":"OTT",
 "Philadelphia Flyers":"PHI","Pittsburgh Penguins":"PIT","San Jose Sharks":"SJ","Seattle Kraken":"SEA",
 "St Louis Blues":"STL","Tampa Bay Lightning":"TB","Toronto Maple Leafs":"TOR","Utah Hockey Club":"UTA",
 "Utah Mammoth":"UTA","Vancouver Canucks":"VAN","Vegas Golden Knights":"VGK","Washington Capitals":"WSH",
 "Winnipeg Jets":"WPG"}
FULL2CODE = {
 "nba": {norm_name(k): v for k, v in NBA_FULL.items()},
 "nfl": {norm_name(k): v for k, v in NFL_FULL.items()},
 "nhl": {norm_name(k): v for k, v in NHL_FULL.items()},
}
CODE2FULL = {}
for sp, d in (("nba", NBA_FULL), ("nfl", NFL_FULL), ("nhl", NHL_FULL)):
    inv = {}
    for k, v in d.items():
        inv.setdefault(v, k)
    CODE2FULL[sp] = inv

def code_name_score(code, name):
    code = re.sub(r"[^A-Z]", "", str(code).upper())
    n = norm_name(name)
    words = [w for w in n.split() if w]
    if not code or not words:
        return 0
    initials = "".join(w[0] for w in words)
    full = "".join(words)
    if code == initials: return 100
    if code in full: return 90
    def subseq(c, s):
        it = iter(s)
        return all(ch in it for ch in c)
    if subseq(code, initials): return 80
    if subseq(code, full): return 65
    if code[0] == initials[0]: return 35
    return 0

# ----------------------------- time helpers -----------------------------
def ts_ns_scalar(x):
    t = pd.Timestamp(x)
    if t.tzinfo is None:
        t = t.tz_localize("UTC")
    return int(t.tz_convert("UTC").as_unit("ns").value)

def ts_ns_series(s):
    t = pd.to_datetime(s, utc=True, errors="coerce")
    return t.astype("datetime64[ns, UTC]").astype("int64")

def to_ns(s):
    if isinstance(s, pd.Series):
        return ts_ns_series(s).values
    return ts_ns_scalar(s)

def ns_series(s):
    return ts_ns_series(s)

def american_imp(p):
    p = pd.to_numeric(p, errors="coerce")
    out = np.where(p > 0, 100.0/(p+100.0), np.where(p < 0, (-p)/(-p+100.0), np.nan))
    return out

def fee_taker(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    cents = np.round(0.07 * p * (1.0 - p) * 100.0, 6)
    return np.ceil(cents - 1e-9) / 100.0

# ----------------------------- load Kalshi -----------------------------
log("loading kalshi")
kcols = ["snapshot_id","sport","series","ticker","game_start_utc","minutes_to_tip","pregame","side","bid","ask","market_status"]
k = pd.read_parquet(find_file("kalshi_pregame_snapshots.parquet"), columns=kcols)
for c in ["snapshot_id","sport","series","ticker","side","game_start_utc","market_status"]:
    k[c] = k[c].astype(str)
k = k[k["pregame"].astype(bool) & (pd.to_numeric(k["minutes_to_tip"], errors="coerce") > 0)].copy()
k["snap_ts"] = pd.to_datetime(k["snapshot_id"], format="%Y%m%dT%H%MZ", utc=True, errors="coerce")
k["start"] = pd.to_datetime(k["game_start_utc"], utc=True, errors="coerce")
k = k[k["snap_ts"].notna() & k["start"].notna()].copy()
k["slate_date"] = k["start"].dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
k = k[(k["slate_date"] <= CUTOFF_ET) & (k["snap_ts"] < k["start"])].copy()
log("kalshi rows after cutoff", len(k), "tickers", k["ticker"].nunique())

yes = k[k["side"].str.lower() == "yes"][["snapshot_id","ticker","bid","ask"]].rename(columns={"bid":"yes_bid","ask":"yes_ask"})
no = k[k["side"].str.lower() == "no"][["snapshot_id","ticker","bid","ask"]].rename(columns={"bid":"no_bid","ask":"no_ask"})
for d in (yes, no):
    for c in ["yes_bid","yes_ask","no_bid","no_ask"]:
        if c in d: d[c] = pd.to_numeric(d[c], errors="coerce")
yes = yes.drop_duplicates(["snapshot_id","ticker"])
no = no.drop_duplicates(["snapshot_id","ticker"])
w = yes.merge(no, on=["snapshot_id","ticker"], how="inner")
w = w[(w["yes_ask"]>0)&(w["yes_ask"]<1)&(w["no_ask"]>0)&(w["no_ask"]<1)].copy()
log("kalshi paired snapshot quotes", len(w))

# ticker metadata
tickers = w["ticker"].drop_duplicates().tolist()
metas = {}
rows_m = []
for t in tickers:
    m = parse_ticker(t)
    if m is None:
        continue
    m["ticker"] = t
    metas[t] = m
    rows_m.append(m)
meta = pd.DataFrame(rows_m)
meta["sport_s"] = meta["sport"]
meta["kind"] = meta["kind"]
# attach snapshot times/start via ticker->meta maps
w["ev"] = w["ticker"].map(lambda t: metas[t]["ev"])
w["sport"] = w["ticker"].map(lambda t: metas[t]["sport"])
w["series"] = w["ticker"].map(lambda t: metas[t]["series"])
w["kind"] = w["ticker"].map(lambda t: metas[t]["kind"])
w["snap_ts"] = pd.to_datetime(w["snapshot_id"], format="%Y%m%dT%H%MZ", utc=True)
# start/slate per ticker from k
smap = k.drop_duplicates("ticker").set_index("ticker")[["start","slate_date"]]
w = w.join(smap, on="ticker")
w["snap_ns"] = ts_ns_series(w["snap_ts"])
w["tip_ns"] = ts_ns_series(w["start"])
w["minutes_to_tip"] = (w["tip_ns"] - w["snap_ns"]) / 60e9

# meta time info
meta = meta.join(smap, on="ticker")
meta["start_ns"] = ts_ns_series(meta["start"])

# ----------------------------- event codes / matching -----------------------------
ev_meta = meta.drop_duplicates(["sport","ev"])[["sport","ev","start","slate_date","start_ns"]].copy()
ev_meta = ev_meta[ev_meta["sport"].notna()].copy()
# codes from moneyline/spread selections
sel_codes = meta[meta["kind"].isin(["moneyline","spread"]) & meta["sel_team"].notna()]
code_sets = sel_codes.groupby(["sport","ev"])["sel_team"].apply(lambda s: tuple(sorted(set(str(x) for x in s))))
# for pro, fallback split event teams
codes_map = {}
for r in ev_meta.itertuples(index=False):
    key = (r.sport, r.ev)
    codes = code_sets.get(key)
    if codes is None or len(codes) != 2:
        a, b = split_teams(parse_event(r.ev)[1], r.sport)
        codes = (a, b) if a and b else None
    codes_map[key] = codes
ev_meta["codes"] = [codes_map.get((r.sport, r.ev)) for r in ev_meta.itertuples(index=False)]
ev_meta["raw_teams"] = [parse_event(e)[1] for e in ev_meta["ev"]]

def load_events_file(path, name):
    cols = ["sport","event_id","commence_time","home_team","away_team"]
    df = pd.read_parquet(path, columns=cols)
    df = df.drop_duplicates("event_id").copy()
    for c in cols:
        df[c] = df[c].astype(str)
    df["comm"] = pd.to_datetime(df["commence_time"], utc=True, errors="coerce")
    df = df[df["comm"].notna()].copy()
    df["et_date"] = df["comm"].dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    df = df[df["et_date"] <= CUTOFF_ET].copy()
    df["comm_ns"] = ts_ns_series(df["comm"])
    df["away_n"] = df["away_team"].map(norm_name)
    df["home_n"] = df["home_team"].map(norm_name)
    df["code_a"] = [FULL2CODE.get(sp, {}).get(nm) for sp, nm in zip(df["sport"], df["away_n"])]
    df["code_h"] = [FULL2CODE.get(sp, {}).get(nm) for sp, nm in zip(df["sport"], df["home_n"])]
    df["codes"] = [frozenset([a, h]) if a and h else None for a, h in zip(df["code_a"], df["code_h"])]
    log(name, "events <=cutoff", len(df))
    return df.reset_index(drop=True)

sharp_path = find_file("sharp_event_odds.parquet")
book_path = find_file("book_game_snapshots_dec.parquet")
sharp_ev = load_events_file(sharp_path, "sharp")
book_ev = load_events_file(book_path, "book")

def match_events(ev_df, target_df, sport):
    """Return dict kalshi ev -> (event_id, code->full map, info)."""
    sub = ev_df[ev_df["sport"] == sport]
    tgt = target_df[target_df["sport"] == sport.lower()].sort_values("comm_ns").reset_index(drop=True)
    if len(tgt) == 0:
        return {}
    arr = tgt["comm_ns"].values
    tol = 10 if sport == "NCAAB" else 30
    out = {}
    for r in sub.itertuples(index=False):
        codes = r.codes
        if codes is None or len(codes) != 2:
            continue
        i = int(np.searchsorted(arr, r.start_ns))
        cands = [j for j in (i-1, i) if 0 <= j < len(tgt)]
        best = None
        for j in cands:
            dt = abs(r.start_ns - arr[j]) / 60e9
            if dt > tol:
                continue
            trow = tgt.iloc[j]
            if sport != "NCAAB":
                if trow["codes"] is None or set(codes) != set(trow["codes"]):
                    continue
                a_code, h_code = trow["code_a"], trow["code_h"]
                c2f = {a_code: trow["away_team"], h_code: trow["home_team"]}
                sc = 200
            else:
                # map two kalshi codes to away/home by name score
                c1, c2 = codes
                s1 = code_name_score(c1, trow["away_team"]) + code_name_score(c2, trow["home_team"])
                s2 = code_name_score(c1, trow["home_team"]) + code_name_score(c2, trow["away_team"])
                if s1 >= s2:
                    sc = s1; c2f = {c1: trow["away_team"], c2: trow["home_team"]}
                else:
                    sc = s2; c2f = {c1: trow["home_team"], c2: trow["away_team"]}
                if sc < 40:
                    continue
            if best is None or dt < best[2] or (dt == best[2] and sc > best[3]):
                best = (trow["event_id"], c2f, dt, sc, trow["comm_ns"])
        if best is not None:
            out[r.ev] = {"event_id": best[0], "c2f": best[1], "dt_min": float(best[2]), "score": float(best[3]),
                         "comm_ns": int(best[4])}
    return out

matches_sharp = {}
matches_book = {}
for sp in ["NBA","NFL","NHL","NCAAB"]:
    ms = match_events(ev_meta, sharp_ev, sp)
    mb = match_events(ev_meta, book_ev, sp)
    log("event match", sp, "kalshi", int((ev_meta["sport"]==sp).sum()), "sharp", len(ms), "book", len(mb))
    for ev, v in ms.items(): matches_sharp[(sp, ev)] = v
    for ev, v in mb.items(): matches_book[(sp, ev)] = v

# ----------------------------- outcomes / grading -----------------------------
log("loading outcomes and boxes")
results = {}
with open(find_file("results.jsonl")) as f:
    for line in f:
        line = line.strip()
        if not line: continue
        d = json.loads(line)
        if d.get("status") == "finalized" and d.get("result") in ("yes","no"):
            results[d["ticker"]] = 1 if d["result"] == "yes" else 0

scores = {}
def add_scores(sp, date, home, away, hs, as_):
    if pd.isna(hs) or pd.isna(as_):
        return
    h, a = kcode(sp, home), kcode(sp, away)
    scores[(sp, str(date)[:10], frozenset([h, a]))] = {h: float(hs), a: float(as_)}

g = pd.read_parquet(find_file("nba_games.parquet"), columns=["date","away","home","away_score","home_score"])
g["date"] = g["date"].astype(str).str[:10]
g = g[g["date"] <= CUTOFF_ET]
for r in g.itertuples(index=False):
    add_scores("NBA", r.date, r.home, r.away, r.home_score, r.away_score)
g = pd.read_parquet(find_file("nhl_games.parquet"), columns=["date","away","home","away_score","home_score"])
g["date"] = g["date"].astype(str).str[:10]
g = g[g["date"] <= CUTOFF_ET]
for r in g.itertuples(index=False):
    add_scores("NHL", r.date, r.home, r.away, r.home_score, r.away_score)
g = pd.read_parquet(find_file("nfl_games.parquet"), columns=["gameday","away_team","home_team","away_score","home_score"])
g["gameday"] = g["gameday"].astype(str).str[:10]
g = g[g["gameday"] <= CUTOFF_ET]
for r in g.itertuples(index=False):
    add_scores("NFL", r.gameday, r.home_team, r.away_team, r.home_score, r.away_score)

# boxes
nba_box = pd.read_parquet(find_file("nba_box_player_games.parquet"))
nba_box["date"] = nba_box["date"].astype(str).str[:10]
nba_box = nba_box[nba_box["date"] <= CUTOFF_ET].copy()
nba_box["team_k"] = [kcode("NBA", x) for x in nba_box["team"]]
nba_box["played"] = (~nba_box["dnp"].astype(bool)) & (pd.to_numeric(nba_box["minutes"], errors="coerce").fillna(0) > 0)
nba_box["jersey_s"] = nba_box["jersey"].astype(str).str.replace(r"\.0$", "", regex=True)
for r in nba_box.drop_duplicates(["date","team_k","team_pts","opp_pts","opp"]).itertuples(index=False):
    if pd.notna(r.team_pts) and pd.notna(r.opp_pts):
        add_scores("NBA", r.date, r.team_k, r.opp, r.team_pts, r.opp_pts)
nhl_box = pd.read_parquet(find_file("nhl_box_player_games.parquet"))
nhl_box["date"] = nhl_box["date"].astype(str).str[:10]
nhl_box = nhl_box[nhl_box["date"] <= CUTOFF_ET].copy()
nhl_box["team_k"] = [kcode("NHL", x) for x in nhl_box["team"]]
nhl_box["played"] = pd.to_numeric(nhl_box["minutes"], errors="coerce").fillna(0) > 0
nhl_box["jersey_s"] = nhl_box["jersey"].astype(str).str.replace(r"\.0$", "", regex=True)

def make_box_index(box, sp):
    idx = {}
    for r in box.itertuples(index=False):
        idx.setdefault((sp, r.date, r.jersey_s), []).append(r)
    return idx

box_idx = {"NBA": make_box_index(nba_box, "NBA"), "NHL": make_box_index(nhl_box, "NHL")}

def box_find(sport, date, subj):
    if sport not in ("NBA","NHL") or not isinstance(subj, str):
        return None
    m = re.search(r"(\d+)$", subj)
    if not m:
        return None
    cands = box_idx[sport].get((sport, date, m.group(1)), [])
    cands = [c for c in cands if subj.startswith(str(c.team_k))]
    if len(cands) > 1:
        after = subj[len(str(cands[0].team_k)):len(str(cands[0].team_k))+1].lower()
        c2 = [c for c in cands if after == str(c.player).split()[0][:1].lower()]
        if len(c2) == 1:
            cands = c2
    if len(cands) == 1:
        return cands[0]
    return None

STAT_COL = {"KXNBAPTS":"pts","KXNBAREB":"reb","KXNBAAST":"ast","KXNBA3PT":"tpm","KXNHLPTS":"pts"}
def grade_ticker(row):
    t = row.ticker; sp = row.sport; kind = row.kind
    yh = None; src = None; void = False; pname = None
    if kind == "prop":
        st = STAT_COL.get(row.series)
        brow = box_find(sp, row.date, row.subj)
        if brow is not None:
            pname = str(brow.player)
            if not bool(brow.played):
                return None, "dnp_void", True, pname
            v = getattr(brow, st, None) if st else None
            if v is not None and pd.notna(v) and row.thr is not None:
                yh = int(float(v) >= float(row.thr)); src = "box"
        if yh is None and t in results:
            yh = results[t]; src = "results"
        if yh is None and t in results:
            pass
        gv = results.get(t)
        if yh is not None and gv is not None and kind == "prop" and src == "box":
            if int(gv) != int(yh):
                src = "box_conflict"
    else:
        if t in results:
            yh = results[t]; src = "results"
        else:
            a, b = split_teams(parse_event(row.ev)[1], sp)
            s = scores.get((sp, row.date, frozenset([a, b]))) if a and b else None
            if s is not None:
                if kind == "total":
                    yh = int(sum(s.values()) >= float(row.thr)); src = "score"
                elif row.sel_team in s:
                    ts = s[row.sel_team]
                    oth = [v for k, v in s.items() if k != row.sel_team][0]
                    if kind == "moneyline":
                        yh = int(ts > oth); src = "score"
                    elif kind == "spread":
                        yh = int(ts - oth >= float(row.thr)); src = "score"
    return yh, src, void, pname

log("grading tickers", len(meta))
grad_rows = []
for r in meta.itertuples(index=False):
    yh, src, void, pname = grade_ticker(r)
    grad_rows.append((r.ticker, yh, src, void, pname))
grades = pd.DataFrame(grad_rows, columns=["ticker","yes_hit","grade_src","void","player_box"])
grades["yes_hit"] = pd.to_numeric(grades["yes_hit"], errors="coerce")
grades["void"] = grades["void"].astype(bool)
grade_summary = grades.groupby([meta.set_index("ticker")["sport"], meta.set_index("ticker")["kind"], grades.set_index("ticker")["grade_src"].fillna("missing")]).size()
# simpler summary
meta_g = meta.merge(grades, on="ticker", how="left")
grade_sum = (meta_g.assign(gs=meta_g["grade_src"].fillna("missing"))
             .groupby(["sport","kind","gs"]).size().reset_index(name="n").to_dict("records"))
log("grade coverage", int(grades["yes_hit"].notna().sum()), "of", len(grades))
conflicts = int((grades["grade_src"] == "box_conflict").sum())
grade_map = grades.set_index("ticker")[["yes_hit","grade_src","void","player_box"]].to_dict("index")

# ----------------------------- sharp de-vig: book game -----------------------------
log("loading book_game snapshots")
bcols = ["sport","snapshot_ts","event_id","commence_time","home_team","away_team","bookmaker","market","outcome","point","price"]
bg = pd.read_parquet(book_path, columns=bcols)
for c in ["sport","event_id","home_team","away_team","bookmaker","market","outcome"]:
    bg[c] = bg[c].astype(str)
bg["snap_ts"] = pd.to_datetime(bg["snapshot_ts"], utc=True, errors="coerce")
bg["comm"] = pd.to_datetime(bg["commence_time"], utc=True, errors="coerce")
bg["et_date"] = bg["comm"].dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
bg = bg[(bg["et_date"] <= CUTOFF_ET) & bg["snap_ts"].notna() & bg["comm"].notna() & (bg["snap_ts"] < bg["comm"])].copy()
bg = bg[bg["sport"].isin(["nba","nfl","nhl","ncaab"]) & bg["market"].isin(["h2h","spreads","totals"])].copy()
bg["imp"] = american_imp(bg["price"])
bg = bg[bg["imp"].notna() & (bg["imp"] > 0)].copy()
bg["point"] = pd.to_numeric(bg["point"], errors="coerce").fillna(-9999.0).round(2)
bg["snap_ns"] = ts_ns_series(bg["snap_ts"])
gcols = ["sport","event_id","snap_ts","bookmaker","market"]
grp = bg.groupby(gcols, observed=True)
bg["n"] = grp["imp"].transform("count")
bg["nuniq"] = grp["outcome"].transform("nunique")
bg["sumimp"] = grp["imp"].transform("sum")
bg = bg[(bg["n"] == 2) & (bg["nuniq"] == 2)].copy()
bg["fair"] = bg["imp"] / bg["sumimp"]
log("book de-vig rows", len(bg))

def consensus_book(df, key_cols, book_col="bookmaker"):
    g = df.groupby(key_cols, observed=True)
    out = g.agg(fair_med=("fair","median"), n_books=("fair","size")).reset_index()
    pin = df[df[book_col]=="pinnacle"].groupby(key_cols, observed=True)["fair"].median().rename("fair_pin").reset_index()
    cir = df[df[book_col]=="circasports"].groupby(key_cols, observed=True)["fair"].median().rename("fair_circa").reset_index()
    out = out.merge(pin, on=key_cols, how="left").merge(cir, on=key_cols, how="left")
    return out

book_keys = ["sport","event_id","snap_ts","market","outcome","point"]
book_cons = consensus_book(bg, book_keys)
book_cons["snap_ns"] = ts_ns_series(book_cons["snap_ts"])
log("book consensus rows", len(book_cons))

# ----------------------------- sharp de-vig: sharp_event_odds -----------------------------
log("loading sharp_event_odds")
scols = ["sport","kind","snapshot_ts","commence_time","event_id","home_team","away_team","bookmaker","market","outcome","player","point","price"]
so = pd.read_parquet(sharp_path, columns=scols)
for c in ["sport","kind","event_id","home_team","away_team","bookmaker","market","outcome","player"]:
    so[c] = so[c].astype(str)
so["snap_ts"] = pd.to_datetime(so["snapshot_ts"], utc=True, errors="coerce")
so["comm"] = pd.to_datetime(so["commence_time"], utc=True, errors="coerce")
so["et_date"] = so["comm"].dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
so = so[(so["et_date"] <= CUTOFF_ET) & so["snap_ts"].notna() & so["comm"].notna() & (so["snap_ts"] < so["comm"])].copy()
so = so[so["sport"].isin(["nba","nfl","nhl","ncaab"])].copy()
so["imp"] = american_imp(so["price"]); so = so[so["imp"].notna() & (so["imp"] > 0)].copy()
so["point"] = pd.to_numeric(so["point"], errors="coerce")
so["base_market"] = so["market"].str.replace("_alternate", "", regex=False)
# props subset
prop_mkts = {"player_points","player_rebounds","player_assists","player_threes","player_shots_on_goal"}
is_prop = so["base_market"].isin(prop_mkts) & (((so["sport"]=="nba") & so["base_market"].isin(["player_points","player_rebounds","player_assists","player_threes"])) |
                                                ((so["sport"]=="nhl") & (so["base_market"]=="player_points")))
so_p = so[is_prop & so["outcome"].isin(["Over","Under"]) & so["kind"].isin(["close","open"])].copy()
so_p["is_alt"] = so_p["market"].str.endswith("_alternate")
so_p["point"] = so_p["point"].round(2)
so_p = so_p.sort_values(["is_alt"])
so_p = so_p.drop_duplicates(["sport","event_id","kind","snap_ts","bookmaker","base_market","player","point","outcome"], keep="first")
pk = ["sport","event_id","kind","snap_ts","bookmaker","base_market","player","point"]
gp = so_p.groupby(pk, observed=True)
so_p["n"] = gp["imp"].transform("count"); so_p["nuniq"] = gp["outcome"].transform("nunique"); so_p["sumimp"] = gp["imp"].transform("sum")
so_p = so_p[(so_p["n"]==2)&(so_p["nuniq"]==2)].copy()
so_p["fair"] = so_p["imp"]/so_p["sumimp"]
so_p_over = so_p[so_p["outcome"]=="Over"].copy()
prop_keys = ["sport","event_id","kind","snap_ts","base_market","player","point"]
prop_cons = consensus_book(so_p_over, prop_keys)
prop_cons["snap_ns"] = ts_ns_series(prop_cons["snap_ts"])
log("prop de-vig rows", len(so_p_over), "consensus", len(prop_cons))

# game alt lines subset
is_alt_game = so["base_market"].isin(["alternate_spreads","alternate_totals"]) & so["kind"].isin(["close","close_alts","open"])
so_g = so[is_alt_game].copy()
so_g["market2"] = np.where(so_g["base_market"]=="alternate_spreads", "spread", "total")
so_g["point"] = so_g["point"].round(2)
# dedupe across close/close_alts duplicates per exact key
so_g = so_g.drop_duplicates(["sport","event_id","kind","snap_ts","bookmaker","market2","outcome","point"])
# pair by line key: totals same point; spreads abs(point)
so_g["line_key"] = np.where(so_g["market2"]=="spread", np.abs(so_g["point"]), so_g["point"])
lk = ["sport","event_id","kind","snap_ts","bookmaker","market2","line_key"]
gg = so_g.groupby(lk, observed=True)
so_g["n"] = gg["imp"].transform("count"); so_g["nuniq"] = gg["outcome"].transform("nunique"); so_g["sumimp"] = gg["imp"].transform("sum")
so_g = so_g[(so_g["n"]==2)&(so_g["nuniq"]==2)].copy()
so_g["fair"] = so_g["imp"]/so_g["sumimp"]
alt_keys = ["sport","event_id","kind","snap_ts","market2","outcome","point"]
alt_cons = consensus_book(so_g, alt_keys)
alt_cons["snap_ns"] = ts_ns_series(alt_cons["snap_ts"])
log("alt game de-vig rows", len(so_g), "consensus", len(alt_cons))

# sharp event snap times per kind
sharp_close_ts = sharp_ev.set_index("event_id")
# closing near-tip snapshot time per event from sharp_event_odds
# map (sport,event_id) -> dict kind -> list snap_ts
kind_times = (so[so["kind"].isin(["close","open"])].drop_duplicates(["sport","event_id","kind","snap_ts"])
              .groupby(["sport","event_id","kind"])["snap_ts"].apply(lambda s: sorted(s.unique())))
# closing near-tip snapshot time per event from sharp_event_odds

# ----------------------------- Panel G: game-level tight sync to book -----------------------------
log("building panel G (book game tight sync)")
evals = []   # all evaluated side-level records across panels
audit = {"panels": {}, "events": {}, "stages": {}}

def time_bucket(m):
    if m < 30: return "0-30m"
    if m < 60: return "30-60m"
    if m < 180: return "60-180m"
    if m < 360: return "180-360m"
    return "360m+"

def add_leg(panel, source, sport, kind, series, ticker, side, ask, fair, close_fair, close_mid, minutes_to_tip,
            slate_date, game_id, hit, gap_min, dt_sharp, midpoint):
    disc = fair - ask
    if not np.isfinite(fair) or not np.isfinite(ask) or not (0 < ask < 1):
        return
    evals.append({
        "panel": panel, "source": source, "sport": sport, "market": kind, "series": series,
        "ticker": ticker, "side": side, "ask": round(float(ask), 4), "fair": round(float(fair), 4),
        "discount": round(float(disc), 4), "minutes_to_tip": round(float(minutes_to_tip), 2),
        "time_bucket": time_bucket(float(minutes_to_tip)), "slate_date": slate_date, "game_id": game_id,
        "hit": None if hit is None or (isinstance(hit, float) and not np.isfinite(hit)) else int(hit),
        "clv_sharp": None if close_fair is None or not np.isfinite(close_fair) else round(float(close_fair - fair), 4),
        "clv_kalshi": None if close_mid is None or not np.isfinite(close_mid) else round(float(close_mid - ask), 4),
        "gap_min": None if gap_min is None else round(float(gap_min), 2),
        "dt_sharp": None if dt_sharp is None else round(float(dt_sharp), 2),
        "mid": None if midpoint is None else round(float(midpoint), 4),
    })

# build lookup dict for book consensus restricted to matched events
matched_book_eids = set(v["event_id"] for v in matches_book.values())
bc = book_cons[book_cons["event_id"].isin(matched_book_eids)].copy()
# only use 3 sports + ncaab
# lookup key includes event_id snap_ts market outcome point
bc_idx = {}
book_times = {}
for r in bc.itertuples(index=False):
    kk = (r.event_id, int(r.snap_ns), r.market, r.outcome, round(float(r.point), 2))
    bc_idx[kk] = (r.fair_med, r.n_books, r.fair_pin, r.fair_circa)
    book_times.setdefault(r.event_id, set()).add(int(r.snap_ns))
book_times = {e: np.array(sorted(v), dtype="int64") for e, v in book_times.items()}

def book_lookup_pri(eid, snap_ns, market, outcome, point):
    t = (eid, int(snap_ns), market, outcome, round(float(point), 2))
    rec = bc_idx.get(t)
    if rec is None:
        return None
    med, nb, pin, cir = rec
    fair_pri = pin if (pin is not None and np.isfinite(pin)) else (cir if (cir is not None and np.isfinite(cir)) else (med if (nb is not None and nb >= 3) else np.nan))
    fair_cons = med if (nb is not None and nb >= 3) else np.nan
    src = "pinnacle" if (pin is not None and np.isfinite(pin)) else ("circasports" if (cir is not None and np.isfinite(cir)) else ("consensus" if fair_cons == fair_cons else "none"))
    return fair_pri, fair_cons, src, nb

# last (closing) book consensus per event/key for CLV
bc_sorted = bc.sort_values("snap_ts")
bc_last = bc_sorted.groupby(["event_id","market","outcome","point"], observed=True).tail(1)
bc_last_idx = {}
for r in bc_last.itertuples(index=False):
    med, nb, pin, cir = r.fair_med, r.n_books, r.fair_pin, r.fair_circa
    fair_pri = pin if (pin is not None and np.isfinite(pin)) else (cir if (cir is not None and np.isfinite(cir)) else (med if (nb is not None and nb >= 3) else np.nan))
    bc_last_idx[(r.event_id, r.market, r.outcome, round(float(r.point),2))] = (fair_pri, med if nb >= 3 else np.nan)

# Kalshi game ticker snapshots
game_meta = meta[meta["kind"].isin(["moneyline","spread","total"]) & meta["sport"].isin(["NBA","NFL","NHL","NCAAB"])].copy()
# filter to matched book events
game_meta["book_eid"] = [matches_book.get((r.sport, r.ev), {}).get("event_id") for r in game_meta.itertuples(index=False)]
game_meta["c2f"] = [matches_book.get((r.sport, r.ev), {}).get("c2f") for r in game_meta.itertuples(index=False)]
game_meta = game_meta[game_meta["book_eid"].notna()].copy()
log("panel G game tickers matched to book events", len(game_meta))

w_game = w[w["kind"].isin(["moneyline","spread","total"])].copy()
w_game = w_game[w_game["ticker"].isin(set(game_meta["ticker"]))]
w_by_ticker = {t: g.sort_values("snap_ns") for t, g in w_game.groupby("ticker", sort=False)}
# last kalshi snapshot mid per ticker/side
last_kalshi = {}
for t, g in w_by_ticker.items():
    r = g.iloc[-1]
    mid_yes = (r["yes_bid"] + r["yes_ask"]) / 2.0
    last_kalshi[t] = {"yes_mid": mid_yes, "no_mid": 1.0 - mid_yes, "snap_ns": int(r["snap_ns"])}

n_g_tick = 0; n_g_entry = 0; n_g_qual = 0
for r in game_meta.itertuples(index=False):
    eid = r.book_eid
    if eid not in book_times:
        continue
    n_g_tick += 1
    if r.kind == "moneyline":
        outcome = r.c2f.get(r.sel_team) if r.c2f else None
        if outcome is None: continue
        mkt = "h2h"; pt = -9999.0
    elif r.kind == "spread":
        outcome = r.c2f.get(r.sel_team) if r.c2f else None
        if outcome is None or r.thr is None: continue
        mkt = "spreads"; pt = round(-(float(r.thr) - 0.5), 2)
    else:
        if r.thr is None: continue
        outcome = "Over"; mkt = "totals"; pt = round(float(r.thr) - 0.5, 2)
    g = w_by_ticker.get(r.ticker)
    if g is None or len(g) == 0: continue
    bt = book_times[eid]
    entry = None
    for row in g.sort_values("snap_ns", ascending=False).itertuples(index=False):
        i = int(np.searchsorted(bt, int(row.snap_ns)))
        cands = [j for j in (i-1, i) if 0 <= j < len(bt)]
        if not cands: continue
        j = min(cands, key=lambda x: abs(int(row.snap_ns) - int(bt[x])))
        dt_min = (int(row.snap_ns) - int(bt[j])) / 60e9
        if abs(dt_min) > 10.0: continue
        rec = book_lookup_pri(eid, bt[j], mkt, outcome, pt)
        if rec is None: continue
        fair_pri, fair_cons, src, nb = rec
        if not (np.isfinite(fair_pri) or np.isfinite(fair_cons)):
            continue
        entry = (row, fair_pri, fair_cons, src, nb, dt_min, int(bt[j]))
        break
    if entry is None: continue
    n_g_entry += 1
    row, fair_pri, fair_cons, src, nb, dt_min, tb_ns = entry
    close_pri, close_cons = bc_last_idx.get((eid, mkt, outcome, pt), (np.nan, np.nan))
    gm = grade_map.get(r.ticker, {})
    yh = gm.get("yes_hit"); src_g = gm.get("grade_src")
    if gm.get("void", False): yh = None
    slate = r.slate_date
    game_id = f"{r.sport}:{r.ev}"
    mtt = float(row.minutes_to_tip)
    midpoint = (row.yes_bid + row.yes_ask) / 2.0
    for side, ask, sidetail, close_mid in (
        ("yes", float(row.yes_ask), "yes", last_kalshi.get(r.ticker, {}).get("yes_mid")),
        ("no", float(row.no_ask), "no", last_kalshi.get(r.ticker, {}).get("no_mid"))):
        if not (0 < ask < 1): continue
        hit = None if (yh is None or pd.isna(yh)) else (int(yh) if side == "yes" else 1 - int(yh))
        if np.isfinite(fair_pri):
            f = fair_pri if side == "yes" else 1.0 - fair_pri
            cf = close_pri if side == "yes" else (1.0 - close_pri if np.isfinite(close_pri) else np.nan)
            add_leg("G_book", "sharp_priority", r.sport, r.kind, r.series, r.ticker, side, ask, f, cf, close_mid,
                    mtt, slate, game_id, hit, dt_min, dt_min, midpoint)
        if np.isfinite(fair_cons):
            f = fair_cons if side == "yes" else 1.0 - fair_cons
            cf = close_cons if side == "yes" else (1.0 - close_cons if np.isfinite(close_cons) else np.nan)
            add_leg("G_book", "consensus", r.sport, r.kind, r.series, r.ticker, side, ask, f, cf, close_mid,
                    mtt, slate, game_id, hit, dt_min, dt_min, midpoint)
log("panel G tickers", n_g_tick, "with entry", n_g_entry, "qual legs", n_g_qual)
audit["panels"]["G_book"] = {"tickers_matched": n_g_tick, "tickers_with_entry": n_g_entry, "qualifying_legs": n_g_qual}
audit["events"]["book_matched"] = len(matches_book)

# ----------------------------- Panel P: props + alt game from sharp_event_odds close -----------------------------
log("building panel P (sharp_event_odds close/open)")

def lookup_cons_dict(df, key_cols, val_prefix="fair"):
    # build dict key tuple -> (med, nb, pin, circa)
    out = {}
    for r in df.itertuples(index=False):
        key = tuple(getattr(r, c) for c in key_cols)
        out[key] = (r.fair_med, r.n_books, r.fair_pin, r.fair_circa)
    return out

# restrict consensus tables to events matched to kalshi
matched_sharp_eids = set(v["event_id"] for v in matches_sharp.values())
prop_c = prop_cons[prop_cons["event_id"].isin(matched_sharp_eids)].copy()
alt_c = alt_cons[alt_cons["event_id"].isin(matched_sharp_eids)].copy()
log("matched sharp events", len(matched_sharp_eids), "prop_cons rows", len(prop_c), "alt_cons rows", len(alt_c))

# index keyed by (event_id, kind, base_market, player, point) -> list snap_ts records
prop_index = {}
for r in prop_c.itertuples(index=False):
    key = (r.event_id, r.kind, r.base_market, r.player, round(float(r.point),2))
    prop_index.setdefault(key, []).append((int(r.snap_ns), r.fair_med, int(r.n_books), r.fair_pin, r.fair_circa))
for kk in prop_index:
    prop_index[kk].sort()

alt_index = {}
for r in alt_c.itertuples(index=False):
    key = (r.event_id, r.kind, r.market2, r.outcome, round(float(r.point),2))
    alt_index.setdefault(key, []).append((int(r.snap_ns), r.fair_med, int(r.n_books), r.fair_pin, r.fair_circa))
for kk in alt_index:
    alt_index[kk].sort()

def pick_record(rec_list, ts_ns, max_gap_min=None, require_after=False):
    """rec_list sorted by snap_ns. If require_after: 0<=ts-snap<=max_gap; else nearest within max_gap."""
    if not rec_list:
        return None
    times = [x[0] for x in rec_list]
    i = int(np.searchsorted(times, ts_ns))
    cand = []
    if require_after:
        # sharp snap <= kalshi snap within max_gap
        for j in (i-1,):
            if 0 <= j < len(times):
                gap = (ts_ns - times[j]) / 60e9
                if 0 <= gap <= max_gap_min:
                    cand.append((gap, j))
    else:
        for j in (i-1, i):
            if 0 <= j < len(times):
                gap = abs(ts_ns - times[j]) / 60e9
                if max_gap_min is None or gap <= max_gap_min:
                    cand.append((gap, j))
        # also allow farther if within tolerance: only nearest two suffice mostly
    if not cand:
        return None
    gap, j = min(cand, key=lambda x: x[0])
    return rec_list[j]

def fair_from_rec(rec, side):
    snap, med, nb, pin, cir = rec
    fair_pri = pin if (pin is not None and np.isfinite(pin)) else (cir if (cir is not None and np.isfinite(cir)) else (med if (med is not None and np.isfinite(med) and nb >= 3) else np.nan))
    fair_cons = med if (med is not None and np.isfinite(med) and nb >= 3) else np.nan
    src = "pinnacle" if (pin is not None and np.isfinite(pin)) else ("circasports" if (cir is not None and np.isfinite(cir)) else ("consensus" if np.isfinite(fair_cons) else "none"))
    if side == "no":
        fair_pri = 1.0 - fair_pri if np.isfinite(fair_pri) else np.nan
        fair_cons = 1.0 - fair_cons if np.isfinite(fair_cons) else np.nan
    return fair_pri, fair_cons, src

# sharp close/open timestamp per event (kind)
sharp_kind_times = {}
for (sp, eid, kind), times in kind_times.items():
    sharp_kind_times.setdefault((eid, kind), []).extend([ts_ns_scalar(t) for t in times])

# ---- props ----
PROP_MARKET = {"KXNBAPTS":"player_points","KXNBAREB":"player_rebounds","KXNBAAST":"player_assists","KXNBA3PT":"player_threes","KXNHLPTS":"player_points"}
prop_meta = meta[meta["kind"]=="prop"].copy()
prop_meta["base_market"] = prop_meta["series"].map(PROP_MARKET)
prop_meta = prop_meta[prop_meta["base_market"].notna() & prop_meta["thr"].notna()].copy()
# matched sharp event
prop_meta["sharp_eid"] = [matches_sharp.get((r.sport, r.ev), {}).get("event_id") for r in prop_meta.itertuples(index=False)]
prop_meta = prop_meta[prop_meta["sharp_eid"].notna()].copy()
# sharp player names per event/market
sp_players = {}
for (sport, eid, base_market), grp in so_p_over.groupby(["sport","event_id","base_market"], observed=True):
    sp_players[(eid, base_market)] = list(grp["player"].dropna().unique())

def norm_player(p):
    return re.sub(r"[^a-z]", "", norm_name(p).lower())

def match_sharp_player(subj, box_name, eid, base_market):
    names = sp_players.get((eid, base_market), [])
    if not names:
        return None
    if box_name:
        nb = norm_player(box_name)
        for nm in names:
            if norm_player(nm) == nb:
                return nm
    # parse subj: remove trailing digits, strip team prefix, first initial + lastname
    s = re.sub(r"\d+$", "", str(subj))
    # try to remove known team prefix
    sp_code = None
    for c in sorted(PRO_TEAMS.get("NBA", []) + PRO_TEAMS.get("NHL", []), key=len, reverse=True):
        if s.startswith(c):
            sp_code = c; s = s[len(c):]; break
    if not s:
        return None
    first_i = s[0].lower(); last = re.sub(r"[^a-z]", "", s[1:].lower())
    cands = []
    for nm in names:
        toks = [t for t in re.split(r"[^A-Za-z]+", str(nm)) if t]
        if not toks: continue
        lastn = re.sub(r"[^a-z]", "", toks[-1].lower())
        # handle last name tokens or suffix
        firstn = re.sub(r"[^a-z]", "", toks[0].lower())
        if lastn.startswith(last) or last.startswith(lastn) or lastn == last:
            fi = firstn[0] if firstn else ""
            if fi == first_i:
                cands.append(nm)
        elif any(re.sub(r"[^a-z]", "", t.lower()) == last for t in toks):
            if (toks[0][0].lower() == first_i):
                cands.append(nm)
    if len(cands) == 1:
        return cands[0]
    if len(cands) > 1:
        # prefer box exact
        if box_name:
            nb = norm_player(box_name)
            for nm in cands:
                if norm_player(nm) == nb: return nm
        return cands[0]
    return None

w_prop = w[w["ticker"].isin(set(prop_meta["ticker"]))].copy()
w_prop_by_ticker = {t: g.sort_values("snap_ns") for t, g in w_prop.groupby("ticker", sort=False)}
last_kalshi_prop = {}
for t, g in w_prop_by_ticker.items():
    r = g.iloc[-1]
    mid_yes = (r["yes_bid"] + r["yes_ask"]) / 2.0
    last_kalshi_prop[t] = {"yes_mid": mid_yes, "no_mid": 1.0 - mid_yes}

n_prop_tick = 0; n_prop_pl = 0; n_prop_entry = 0; n_prop_strict_entry = 0; n_prop_open_entry = 0
for r in prop_meta.itertuples(index=False):
    eid = r.sharp_eid; bm = r.base_market
    g = w_prop_by_ticker.get(r.ticker)
    if g is None or len(g) == 0: continue
    n_prop_tick += 1
    gm = grade_map.get(r.ticker, {})
    box_name = gm.get("player_box")
    player = match_sharp_player(r.subj, box_name, eid, bm)
    if player is None: continue
    n_prop_pl += 1
    pt = round(float(r.thr) - 0.5, 2)
    rec_list = prop_index.get((eid, "close", bm, player, pt))
    if not rec_list:
        # try normalized player compare across keys of this event/market/point
        for kk, lst in prop_index.items():
            if kk[0]==eid and kk[1]=="close" and kk[2]==bm and kk[4]==pt and norm_player(kk[3])==norm_player(player):
                rec_list = lst; break
    if not rec_list: continue
    close_times = [x[0] for x in rec_list]
    t_close = max(close_times)
    # P_close: nearest kalshi snapshot within 30 min of sharp close
    snaps = g["snap_ns"].values; sg = g
    i = int(np.searchsorted(snaps, t_close))
    cands = [j for j in (i-1, i) if 0 <= j < len(snaps)]
    if cands:
        j = min(cands, key=lambda x: abs(int(snaps[x]) - t_close))
        if abs(int(snaps[j]) - t_close)/60e9 <= 30.0:
            row = sg.iloc[j]
            gap = (t_close - int(row["snap_ns"])) / 60e9  # positive = kalshi before sharp close
            rec = pick_record(rec_list, int(row["snap_ns"]), max_gap_min=30.0, require_after=False)
            if rec is not None:
                n_prop_entry += 1
                fair_pri_rec = (rec[0], rec[3], rec[4])  # snap, pin, circa; compute manually
                _, med, nb, pin, cir = rec
                fpri0 = pin if (pin is not None and np.isfinite(pin)) else (cir if (cir is not None and np.isfinite(cir)) else (med if (med is not None and np.isfinite(med) and nb >= 3) else np.nan))
                fcons0 = med if (med is not None and np.isfinite(med) and nb >= 3) else np.nan
                gm_out = gm.get("yes_hit")
                if gm.get("void", False): gm_out = None
                hit_yes = None if (gm_out is None or pd.isna(gm_out)) else int(gm_out)
                # closing fair is same as close record here (max snap); use last close record
                last_rec = rec_list[-1]
                _, medc, nbc, pinc, circ = last_rec
                fpc0 = pinc if (pinc is not None and np.isfinite(pinc)) else (circ if (circ is not None and np.isfinite(circ)) else (medc if (medc is not None and np.isfinite(medc) and nbc >= 3) else np.nan))
                fcc0 = medc if (medc is not None and np.isfinite(medc) and nbc >= 3) else np.nan
                mtt = float(row["minutes_to_tip"])
                mid = (row["yes_bid"] + row["yes_ask"]) / 2.0
                slate = r.slate_date; game_id = f"{r.sport}:{r.ev}"
                for side, ask, close_mid in (("yes", float(row["yes_ask"]), last_kalshi_prop[r.ticker]["yes_mid"]),
                                             ("no", float(row["no_ask"]), last_kalshi_prop[r.ticker]["no_mid"])):
                    if not (0 < ask < 1): continue
                    hit = None if hit_yes is None else (hit_yes if side=="yes" else 1-hit_yes)
                    fpri = fpri0 if side=="yes" else (1-fpri0 if np.isfinite(fpri0) else np.nan)
                    fcons = fcons0 if side=="yes" else (1-fcons0 if np.isfinite(fcons0) else np.nan)
                    fpc = fpc0 if side=="yes" else (1-fpc0 if np.isfinite(fpc0) else np.nan)
                    fcc = fcc0 if side=="yes" else (1-fcc0 if np.isfinite(fcc0) else np.nan)
                    if np.isfinite(fpri):
                        add_leg("P_close_props", "sharp_priority", r.sport, "prop", r.series, r.ticker, side, ask, fpri, fpc, close_mid, mtt, slate, game_id, hit, gap, gap, mid)
                    if np.isfinite(fcons):
                        add_leg("P_close_props", "consensus", r.sport, "prop", r.series, r.ticker, side, ask, fcons, fcc, close_mid, mtt, slate, game_id, hit, gap, gap, mid)
    # P_strict_close: kalshi snapshot after sharp close within 15 min
    strict_row = None
    for _, row in sg.iterrows():
        gap_s = (int(row["snap_ns"]) - t_close) / 60e9
        if 0 <= gap_s <= 15.0:
            strict_row = row; break
    if strict_row is not None:
        rec = pick_record(rec_list, int(strict_row["snap_ns"]), max_gap_min=15.0, require_after=True)
        if rec is not None:
            n_prop_strict_entry += 1
            _, med, nb, pin, cir = rec
            fpri0 = pin if (pin is not None and np.isfinite(pin)) else (cir if (cir is not None and np.isfinite(cir)) else (med if (med is not None and np.isfinite(med) and nb >= 3) else np.nan))
            fcons0 = med if (med is not None and np.isfinite(med) and nb >= 3) else np.nan
            gm_out = gm.get("yes_hit")
            if gm.get("void", False): gm_out = None
            hit_yes = None if (gm_out is None or pd.isna(gm_out)) else int(gm_out)
            mtt = float(strict_row["minutes_to_tip"]); mid = (strict_row["yes_bid"] + strict_row["yes_ask"]) / 2.0
            golap = -(int(strict_row["snap_ns"]) - t_close)/60e9
            for side, ask in (("yes", float(strict_row["yes_ask"])), ("no", float(strict_row["no_ask"]))):
                if not (0 < ask < 1): continue
                hit = None if hit_yes is None else (hit_yes if side=="yes" else 1-hit_yes)
                fpri = fpri0 if side=="yes" else (1-fpri0 if np.isfinite(fpri0) else np.nan)
                fcons = fcons0 if side=="yes" else (1-fcons0 if np.isfinite(fcons0) else np.nan)
                if np.isfinite(fpri):
                    add_leg("P_strict_props", "sharp_priority", r.sport, "prop", r.series, r.ticker, side, ask, fpri, fpri, None, mtt, r.slate_date, f"{r.sport}:{r.ev}", hit, golap, golap, mid)
                if np.isfinite(fcons):
                    add_leg("P_strict_props", "consensus", r.sport, "prop", r.series, r.ticker, side, ask, fcons, fcons, None, mtt, r.slate_date, f"{r.sport}:{r.ev}", hit, golap, golap, mid)
    # P_open strict: sharp open <= kalshi snapshot <= open+15m
    rec_list_o = prop_index.get((eid, "open", bm, player, pt))
    if rec_list_o:
        for _, row in sg.iterrows():
            # choose earliest open record where kalshi snapshot after open within 15m
            ok_rec = None
            for recx in rec_list_o:
                gap_o = (int(row["snap_ns"]) - recx[0]) / 60e9
                if 0 <= gap_o <= 15.0:
                    ok_rec = (recx, gap_o); break
            if ok_rec is None: continue
            recx, gap_o = ok_rec
            # only take the first (latest? we iterate ascending snap_ts); use this one then break
            _, med, nb, pin, cir = recx
            fpri0 = pin if (pin is not None and np.isfinite(pin)) else (cir if (cir is not None and np.isfinite(cir)) else (med if (med is not None and np.isfinite(med) and nb >= 3) else np.nan))
            fcons0 = med if (med is not None and np.isfinite(med) and nb >= 3) else np.nan
            if not (np.isfinite(fpri0) or np.isfinite(fcons0)):
                continue
            n_prop_open_entry += 1
            gm_out = gm.get("yes_hit")
            if gm.get("void", False): gm_out = None
            hit_yes = None if (gm_out is None or pd.isna(gm_out)) else int(gm_out)
            # closing fair from close record
            fpc = fcc = np.nan
            if rec_list:
                _, medc, nbc, pinc, circ = rec_list[-1]
                fpc0 = pinc if (pinc is not None and np.isfinite(pinc)) else (circ if (circ is not None and np.isfinite(circ)) else (medc if (medc is not None and np.isfinite(medc) and nbc >= 3) else np.nan))
                fcc0 = medc if (medc is not None and np.isfinite(medc) and nbc >= 3) else np.nan
            mtt = float(row["minutes_to_tip"]); mid = (row["yes_bid"] + row["yes_ask"]) / 2.0
            for side, ask in (("yes", float(row["yes_ask"])), ("no", float(row["no_ask"]))):
                if not (0 < ask < 1): continue
                hit = None if hit_yes is None else (hit_yes if side=="yes" else 1-hit_yes)
                fpri = fpri0 if side=="yes" else (1-fpri0 if np.isfinite(fpri0) else np.nan)
                fcons = fcons0 if side=="yes" else (1-fcons0 if np.isfinite(fcons0) else np.nan)
                cfp = fpc if side=="yes" else (1-fpc if np.isfinite(fpc) else np.nan)
                cfc = fcc if side=="yes" else (1-fcc if np.isfinite(fcc) else np.nan)
                if np.isfinite(fpri):
                    add_leg("P_open_props", "sharp_priority", r.sport, "prop", r.series, r.ticker, side, ask, fpri, cfp, None, mtt, r.slate_date, f"{r.sport}:{r.ev}", hit, gap_o, gap_o, mid)
                if np.isfinite(fcons):
                    add_leg("P_open_props", "consensus", r.sport, "prop", r.series, r.ticker, side, ask, fcons, cfc, None, mtt, r.slate_date, f"{r.sport}:{r.ev}", hit, gap_o, gap_o, mid)
            break
log("props tickers", n_prop_tick, "player matched", n_prop_pl, "P_close entry", n_prop_entry, "strict close", n_prop_strict_entry, "open", n_prop_open_entry)
audit["panels"]["P_props"] = {"tickers_matched": n_prop_tick, "player_matched": n_prop_pl, "close_entry": n_prop_entry,
                               "strict_close_entry": n_prop_strict_entry, "open_entry": n_prop_open_entry}

# ---- alt game lines from sharp_event_odds (close) ----
# game tickers matched to sharp events
gg_meta = meta[meta["kind"].isin(["moneyline","spread","total"]) & meta["sport"].isin(["NBA","NFL","NHL","NCAAB"])].copy()
gg_meta["sharp_eid"] = [matches_sharp.get((r.sport, r.ev), {}).get("event_id") for r in gg_meta.itertuples(index=False)]
gg_meta["c2f"] = [matches_sharp.get((r.sport, r.ev), {}).get("c2f") for r in gg_meta.itertuples(index=False)]
gg_meta = gg_meta[gg_meta["sharp_eid"].notna()].copy()
w_gg = w[w["ticker"].isin(set(gg_meta["ticker"]))]
w_gg_by = {t: g.sort_values("snap_ns") for t, g in w_gg.groupby("ticker", sort=False)}
n_alt_tick = 0; n_alt_entry = 0
for r in gg_meta.itertuples(index=False):
    eid = r.sharp_eid
    if r.kind == "moneyline":
        # no h2h in sharp_event_odds; skip
        continue
    if r.kind == "spread":
        outcome = r.c2f.get(r.sel_team) if r.c2f else None
        if outcome is None or r.thr is None: continue
        m2 = "spread"; pt = round(-(float(r.thr) - 0.5), 2)
    else:
        if r.thr is None: continue
        outcome = "Over"; m2 = "total"; pt = round(float(r.thr) - 0.5, 2)
    g = w_gg_by.get(r.ticker)
    if g is None or len(g) == 0: continue
    n_alt_tick += 1
    # find close-time consensus record list (combine close & close_alts)
    rec_list = []
    for kd in ("close","close_alts"):
        rec_list += alt_index.get((eid, kd, m2, outcome, pt), [])
    if not rec_list: continue
    rec_list.sort()
    t_close = max(x[0] for x in rec_list)
    snaps = g["snap_ns"].values
    i = int(np.searchsorted(snaps, t_close))
    cands = [j for j in (i-1,i) if 0 <= j < len(snaps)]
    if not cands: continue
    j = min(cands, key=lambda x: abs(int(snaps[x])-t_close))
    if abs(int(snaps[j])-t_close)/60e9 > 30.0: continue
    row = g.iloc[j]
    gap = (t_close - int(row["snap_ns"]))/60e9
    gm = grade_map.get(r.ticker, {})
    gm_out = gm.get("yes_hit")
    if gm.get("void", False): gm_out = None
    hit_yes = None if (gm_out is None or pd.isna(gm_out)) else int(gm_out)
    mtt = float(row["minutes_to_tip"]); mid = (row["yes_bid"] + row["yes_ask"]) / 2.0
    close_mid_yes = mid
    # fair from rec_list last (nearest to close)
    _, med, nb, pin, cir = rec_list[-1]
    fpri0 = pin if (pin is not None and np.isfinite(pin)) else (cir if (cir is not None and np.isfinite(cir)) else (med if (med is not None and np.isfinite(med) and nb >= 3) else np.nan))
    fcons0 = med if (med is not None and np.isfinite(med) and nb >= 3) else np.nan
    if np.isfinite(fpri0) or np.isfinite(fcons0):
        n_alt_entry += 1
        for side, ask, close_mid in (("yes", float(row["yes_ask"]), close_mid_yes), ("no", float(row["no_ask"]), 1.0-close_mid_yes)):
            if not (0 < ask < 1): continue
            hit = None if hit_yes is None else (hit_yes if side=="yes" else 1-hit_yes)
            fpri = fpri0 if side=="yes" else (1-fpri0 if np.isfinite(fpri0) else np.nan)
            fcons = fcons0 if side=="yes" else (1-fcons0 if np.isfinite(fcons0) else np.nan)
            if np.isfinite(fpri):
                add_leg("P_close_altgame", "sharp_priority", r.sport, r.kind, r.series, r.ticker, side, ask, fpri, fpri, close_mid, mtt, r.slate_date, f"{r.sport}:{r.ev}", hit, gap, gap, mid)
            if np.isfinite(fcons):
                add_leg("P_close_altgame", "consensus", r.sport, r.kind, r.series, r.ticker, side, ask, fcons, fcons, close_mid, mtt, r.slate_date, f"{r.sport}:{r.ev}", hit, gap, gap, mid)
log("alt game tickers", n_alt_tick, "entry", n_alt_entry)
audit["panels"]["P_close_altgame"] = {"tickers_with_cons": n_alt_tick, "tickers_with_entry": n_alt_entry}

# ----------------------------- evaluate panels -----------------------------
log("evaluating all side-level records", len(evals))
evdf = pd.DataFrame(evals)
if len(evdf) == 0:
    evdf = pd.DataFrame(columns=["panel","source","sport","market","series","ticker","side","ask","fair","discount",
                                 "minutes_to_tip","time_bucket","slate_date","game_id","hit","clv_sharp","clv_kalshi",
                                 "gap_min","dt_sharp","mid"])
for c in ["hit","ask","fair","discount","minutes_to_tip","clv_sharp","clv_kalshi","gap_min","dt_sharp","mid"]:
    if c in evdf: evdf[c] = pd.to_numeric(evdf[c], errors="coerce")
evdf["discount"] = evdf["fair"] - evdf["ask"] if len(evdf) else []
evdf["ask_band"] = pd.cut(evdf["ask"], bins=[0,0.80,0.85,0.90,0.95,1.0], right=False, labels=["<80","80-85","85-90","90-95","95+"])
evdf["settled"] = evdf["hit"].notna()
# diagnostics across all evaluated sides
diag_rows = []
for (panel, source), g in (evdf.groupby(["panel","source"]) if len(evdf) else []):
    hi = g[g["fair"] >= 0.85]
    hi90 = g[g["fair"] >= 0.90]
    diag_rows.append({
        "panel": panel, "source": source, "n_eval_sides": int(len(g)), "n_settled": int(g["settled"].sum()),
        "fair85": int(len(hi)), "fair90": int(len(hi90)),
        "fair85_disc_ge_0": int((hi["discount"] >= 0).sum()),
        "fair85_disc_ge_1c": int((hi["discount"] >= 0.01).sum()),
        "fair85_disc_ge_2c": int((hi["discount"] >= 0.02).sum()),
        "fair85_disc_ge_3c": int((hi["discount"] >= 0.03).sum()),
        "fair85_disc_ge_4c": int((hi["discount"] >= 0.04).sum()),
        "fair85_disc_ge_5c": int((hi["discount"] >= 0.05).sum()),
        "fair85_disc_max": None if len(hi) == 0 else round(float(hi["discount"].max()), 4),
        "fair85_ask_mean": None if len(hi) == 0 else round(float(hi["ask"].mean()), 4),
        "fair85_fair_mean": None if len(hi) == 0 else round(float(hi["fair"].mean()), 4),
        "fair85_hit_mean": None if len(hi) == 0 else (None if not hi["settled"].any() else round(float(hi.loc[hi["settled"],"hit"].mean()), 4)),
    })
# qualifying leg pool: fair>=0.85 and 0<=discount<=0.06 (bands 0-1 .. 5-6)
legs = evdf[(evdf["fair"] >= 0.85) & (evdf["discount"] >= 0) & (evdf["discount"] <= 0.06 + 1e-9)].copy() if len(evdf) else evdf.copy()
if len(legs):
    legs["band"] = pd.cut(legs["discount"], bins=[0,0.01,0.02,0.03,0.04,0.05,0.0600001], right=False,
                          labels=["0-1","1-2","2-3","3-4","4-5","5-6"]).astype(str)
else:
    legs["band"] = []
log("evaluated sides", len(evdf), "fair85+disc0-6 legs", len(legs), "settled", int(legs["settled"].sum()) if len(legs) else 0)
if len(legs):
    log(legs.groupby(["panel","source","band"]).size().to_string())

def clustered_t(x, clusters):
    x = np.asarray(x, float)
    n = len(x)
    if n < 3:
        return float("nan"), 0
    e = pd.Series(x - x.mean()).groupby(np.asarray(clusters)).sum().values
    G = len(e)
    if G < 2:
        return float("nan"), G
    var = (e**2).sum() / n**2 * G / (G-1)
    t = float(x.mean() / math.sqrt(var)) if var > 0 else float("nan")
    return t, G

def p_from_t(t, G):
    try:
        from scipy import stats
    except Exception:
        return float("nan")
    if not np.isfinite(t) or G < 2:
        return float("nan")
    return float(2 * stats.t.sf(abs(t), df=max(G-1,1)))

CELLS = []
def summarize(df, panel, source, threshold, band, dim, sport, market, ask_band, time_bucket):
    d = df
    if dim == "base":
        d = d
    elif dim == "sport":
        d = d[d["sport"] == sport]
    elif dim == "market":
        d = d[d["market"] == market]
    elif dim == "ask_band":
        d = d[d["ask_band"].astype(str) == ask_band]
    elif dim == "time_bucket":
        d = d[d["time_bucket"] == time_bucket]
    elif dim == "sport_market":
        d = d[(d["sport"] == sport) & (d["market"] == market)]
    d = d[d["settled"]]
    n = len(d)
    if n == 0:
        return None
    y = d["hit"].astype(float).values
    p = d["ask"].astype(float).values
    fee = fee_taker(p)
    roi = (y - p - fee) / p
    roi_pre = (y - p) / p
    t_d, Gd = clustered_t(roi, d["slate_date"].values)
    t_g, Gg = clustered_t(roi, d["game_id"].values)
    tr = d[d["slate_date"] <= TRAIN_END]
    te = d[d["slate_date"] > TRAIN_END]
    def sub(m):
        if len(m) == 0: return (0, None, None, None)
        yy = m["hit"].astype(float).values; pp = m["ask"].astype(float).values
        ro = (yy - pp - fee_taker(pp)) / pp
        td, _ = clustered_t(ro, m["slate_date"].values)
        return (len(m), float(yy.mean()) if len(m) else None, float(ro.mean()) if len(m) else None, None if not np.isfinite(td) else td)
    tr_n, tr_h, tr_r, tr_t = sub(tr); te_n, te_h, te_r, te_t = sub(te)
    clv_s = pd.to_numeric(d["clv_sharp"], errors="coerce").dropna()
    clv_k = pd.to_numeric(d["clv_kalshi"], errors="coerce").dropna()
    return {
        "panel": panel, "source": source, "threshold": threshold, "band": band,
        "dim": dim, "sport": sport, "market": market, "ask_band": ask_band, "time_bucket": time_bucket,
        "n": int(n), "games": int(d["game_id"].nunique()), "dates": int(d["slate_date"].nunique()),
        "hit": round(float(y.mean()), 4), "ask": round(float(p.mean()), 4),
        "fair": round(float(d["fair"].mean()), 4), "discount": round(float(d["discount"].mean()), 4),
        "roi_pre_fee": round(float(roi_pre.mean()), 4), "roi_post_fee": round(float(roi.mean()), 4),
        "hit_minus_fair": round(float(y.mean() - d["fair"].mean()), 4),
        "t_date": None if not np.isfinite(t_d) else round(float(t_d), 3),
        "n_date_clusters": int(Gd), "t_game": None if not np.isfinite(t_g) else round(float(t_g), 3),
        "n_game_clusters": int(Gg),
        "clv_sharp": None if len(clv_s) == 0 else round(float(clv_s.mean()), 4),
        "clv_sharp_pos": None if len(clv_s) == 0 else round(float((clv_s > 0).mean()), 3),
        "clv_kalshi": None if len(clv_k) == 0 else round(float(clv_k.mean()), 4),
        "clv_kalshi_pos": None if len(clv_k) == 0 else round(float((clv_k > 0).mean()), 3),
        "gap_min": None if d["gap_min"].dropna().empty else round(float(d["gap_min"].dropna().mean()), 2),
        "dt_sharp": None if d["dt_sharp"].dropna().empty else round(float(d["dt_sharp"].dropna().mean()), 2),
        "train_n": int(tr_n), "train_hit": None if tr_h is None else round(tr_h, 4), "train_roi": None if tr_r is None else round(tr_r, 4),
        "test_n": int(te_n), "test_hit": None if te_h is None else round(te_h, 4), "test_roi": None if te_r is None else round(te_r, 4),
        "test_t_date": None if te_t is None else round(float(te_t), 3),
    }

panels_sources = sorted(set(zip(legs["panel"], legs["source"]))) if len(legs) else []
# predeclared grid: thresholds x bands x dimensions
for panel, source in panels_sources:
    base = legs[(legs["panel"] == panel) & (legs["source"] == source)]
    for th in (0.85, 0.90):
        dth = base[base["fair"] >= th]
        for band in ("0-1","1-2","2-3","3-4","4-5","5-6"):
            db = dth[dth["band"] == band]
            if len(db) == 0:
                continue
            specs = [("base", None, None, None, None)]
            for sp in ["NBA","NFL","NHL","NCAAB"]: specs.append(("sport", sp, None, None, None))
            for mk in ["moneyline","spread","total","prop"]: specs.append(("market", None, mk, None, None))
            for ab in ["<80","80-85","85-90","90-95","95+"]: specs.append(("ask_band", None, None, ab, None))
            for tb in ["0-30m","30-60m","60-180m","180-360m","360m+"]: specs.append(("time_bucket", None, None, None, tb))
            for sp in ["NBA","NFL","NHL","NCAAB"]:
                for mk in ["moneyline","spread","total","prop"]:
                    specs.append(("sport_market", sp, mk, None, None))
            for dim, sp, mk, ab, tb in specs:
                cell = summarize(db, panel, source, th, band, dim, sp, mk, ab, tb)
                if cell is not None:
                    CELLS.append(cell)
log("cells", len(CELLS))

# ----------------------------- ticket simulation -----------------------------
log("ticket simulation")
rng = np.random.default_rng(20261227)
HAIRCUT = {3: 0.10, 5: 0.20, 8: 0.3224, 12: 0.1727}
B = 1000
tickets = []
# pools: panel/source/threshold/band on test-period legs
for panel, source in panels_sources:
    base = legs[(legs["panel"] == panel) & (legs["source"] == source) & (legs["slate_date"] > TRAIN_END)].copy()
    base = base[base["settled"]]
    if len(base) == 0:
        continue
    for th in (0.85, 0.90):
        dth = base[base["fair"] >= th]
        for band in ("0-1","1-2","2-3","3-4","4-5","5-6"):
            pool = dth[dth["band"] == band]
            if len(pool) < 3:
                continue
            # one leg per ticker+side already; group by game
            by_game = {gid: idx.values for gid, idx in pool.reset_index(drop=True).groupby("game_id")}
            n_games = len(by_game)
            for klegs in (3,5,8,12):
                if n_games < klegs:
                    continue
                asks = pool["ask"].values; hits = pool["hit"].values
                game_keys = list(by_game.keys())
                rois_h = []; rois_n = []; tdates = []
                dates_arr = pool["slate_date"].values
                for b in range(B):
                    gsel = rng.choice(len(game_keys), size=klegs, replace=False)
                    chosen = [rng.choice(by_game[game_keys[gi]]) for gi in gsel]
                    a = float(np.prod(asks[chosen]))
                    won = float(np.all(hits[chosen] == 1))
                    fee = float(np.ceil(round(0.07 * a * (1-a) * 100, 6) - 1e-9) / 100.0)
                    h = HAIRCUT[klegs]
                    pnl_h = won * ((1.0 - h) - a - fee) + (1.0 - won) * (-a - fee)
                    pnl_n = won * (1.0 - a - fee) + (1.0 - won) * (-a - fee)
                    rois_h.append(pnl_h / a); rois_n.append(pnl_n / a)
                    tdates.append(dates_arr[chosen][0])
                rois_h = np.array(rois_h); rois_n = np.array(rois_n)
                t_tick, G_tick = clustered_t(rois_h, np.array(tdates))
                tickets.append({
                    "panel": panel, "source": source, "threshold": th, "band": band, "legs": klegs,
                    "n_pool_legs": int(len(pool)), "n_games": int(n_games), "B": B,
                    "avg_prod_ask": round(float(np.mean([np.prod(pool["ask"].values[[rng.choice(len(pool))]]) for _ in range(1)])), 4) if False else None,
                    "roi_no_haircut": round(float(rois_n.mean()), 4),
                    "roi_haircut": round(float(rois_h.mean()), 4),
                    "haircut": HAIRCUT[klegs],
                    "ticket_t_date": None if not np.isfinite(t_tick) else round(float(t_tick), 3),
                    "n_dates": int(len(set(tdates))),
                })
log("ticket sim rows", len(tickets))

# ----------------------------- write output -----------------------------
out = {
    "meta": {
        "study_id": "W3-D27-SHARP",
        "generated_ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "cutoff_et": CUTOFF_ET,
        "train_end": TRAIN_END,
        "fee_formula": "ceil(0.07*C*P*(1-P)*100)/100 per order, C=1 taker",
        "sharp_legs_parquet_present": False,
        "haircuts": HAIRCUT,
        "runtime_s": round(time.time()-T0, 1),
    },
    "audit": audit,
    "grade_summary": grade_sum,
    "grade_box_results_conflicts": conflicts,
    "grade_coverage": {"tickers": int(len(grades)), "graded": int(grades["yes_hit"].notna().sum())},
    "diagnostics": diag_rows,
    "n_evaluated_sides": int(len(evdf)),
    "n_qualifying_legs": int(len(legs)),
    "qualifying_legs_by_panel": legs.groupby(["panel","source","sport","market","band"]).size().reset_index(name="n").to_dict("records") if len(legs) else [],
    "cells": CELLS,
    "tickets": tickets,
}
# compact per-leg detail only for settled legs to allow local audit (small)
if len(evdf):
    keep_cols = ["panel","source","sport","market","series","ticker","side","ask","fair","discount",
                 "ask_band","minutes_to_tip","time_bucket","slate_date","game_id","hit","clv_sharp","clv_kalshi","gap_min","dt_sharp"]
    ll = evdf[keep_cols].copy()
    ll["ask_band"] = ll["ask_band"].astype(str)
    ll.to_csv(os.path.join(OUT, "w3_d27_sharp_evaluated_sides.csv"), index=False)

os.makedirs(OUT, exist_ok=True)
with open(os.path.join(OUT, "w3_d27_sharp_results.json"), "w") as f:
    json.dump(out, f, default=str)
log("done; wrote results", len(CELLS), "cells", len(tickets), "ticket rows")
