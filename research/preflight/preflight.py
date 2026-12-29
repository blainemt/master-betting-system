#!/usr/bin/env python3
"""Pre-flight leg checker (READ-ONLY). Never places/cancels, never touches DBs.
Rebuilt 3:4x PM PT Dec 8 2026 from its bytecode after the source was truncated at 15:38 PT.
Usage:
  python3 research/preflight/preflight.py ticket research/live_snipe/dec08_hp/placed_DAa.json
  python3 research/preflight/preflight.py pool   research/live_snipe/dec08_hp/pool.json [--xleg]
  python3 research/preflight/preflight.py staged research/preflight/staged_X.json [--floor 0.70]
  python3 research/preflight/preflight.py dabble research/dabble_tracking/slips/<slip>.json
Free sources: ESPN public injuries, DailyFaceoff goalies (ESPN probables fallback), Kalshi public market endpoint.
Any check that cannot finish -> UNVERIFIED (never blocks placement). Output: research/preflight/<date>_<id>.md
"""
import json, sys, re, unicodedata, datetime as dt, os, urllib.request, collections
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__))
KAL = "https://api.elections.kalshi.com/trade-api/v2/markets/"
ESPN = "https://site.api.espn.com/apis/site/v2/sports/"
NOW = dt.datetime.now(dt.timezone.utc)

def get(url, t=8):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "preflight/1"}), timeout=t) as r:
            return json.load(r)
    except Exception:
        return None

def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z ]", " ", s)
    return " ".join(w for w in s.split() if w not in ("jr", "sr", "ii", "iii", "iv"))

def load_inj():
    inj = {}
    for lg, path in (("nba", "basketball/nba"), ("nhl", "hockey/nhl")):
        d = get(ESPN + path + "/injuries", 15)
        if not d: inj[lg] = None; continue
        m = {}
        for t in d.get("injuries", []):
            for i in t.get("injuries", []):
                m[norm(i["athlete"]["displayName"])] = dict(team=t["displayName"], status=i.get("status"), comment=(i.get("shortComment") or "")[:160], date=i.get("date"))
        inj[lg] = m
    return inj

def load_goalies():
    """DailyFaceoff starting goalies (Confirmed/Likely) + opponent map; ESPN probables fallback."""
    g = {}
    try:
        req = urllib.request.Request("https://www.dailyfaceoff.com/starting-goalies", headers={"User-Agent": "Mozilla/5.0"})
        h = urllib.request.urlopen(req, timeout=12).read().decode()
        d = json.loads(re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', h, re.S).group(1))
        games = []
        def walk(o):
            if isinstance(o, dict):
                if "homeGoalieName" in o: games.append(o); return
                for v in o.values(): walk(v)
            elif isinstance(o, list):
                for v in o: walk(v)
        walk(d)
        fix = {"SJS": "SJ", "TBL": "TB", "NJD": "NJ", "LAK": "LA"}
        for x in games:
            a = fix.get(x["awayTeamAbbreviation"], x["awayTeamAbbreviation"]); h_ = fix.get(x["homeTeamAbbreviation"], x["homeTeamAbbreviation"])
            for me, opp, side in ((a, h_, "away"), (h_, a, "home")):
                try: sv = float(x.get(side + "GoalieSavePercentage"))
                except Exception: sv = None
                g[me] = dict(goalie=x[side + "GoalieName"], status=x.get(side + "NewsStrengthName"), sv=sv, opp=opp, src="DailyFaceoff")
    except Exception:
        pass
    return g or None

# ---- teammate role-shift watch (update by hand from the 30-min official NBA report) ----
ROLE_WATCH = {
    "MEM": {"q": ["jerami grant", "cedric coward", "scotty pippen"], "out": ["ty jerome", "cameron boozer", "gg jackson"],
            "note": "MEM Coward/Grant/Pippen still Questionable on official 6:45 PM ET (3:45 PM PT) and 7:00 PM ET (4:00 PM PT) reports; Jerome OUT -> Spencer/guards usage up, model predates it"},
    "ATL": {"q": [], "out": ["luguentz dort", "cj mccollum", "mouhamed gueye", "asa newell", "henri veesaar"],
            "note": "ATL thin: Dort/McCollum/bigs out -> usage up for Flemings/NAW/Johnson, Okongwu heavy minutes"},
    "SA": {"q": [], "out": ["tobias harris", "luke kornet", "jayden quaintance"], "note": "SA Harris/Kornet/Quaintance out"},
}
# ESPN injury status contradicts official (comment says questionable) -> keep official value; hand-noted:
ESPN_STATUS_UNRELIABLE = {"jerami grant", "scotty pippen"}

def kal_market(t):
    d = get(KAL + t, 6)
    return d.get("market") if d else None

def _team(t):
    return {"SJS": "SJ"}.get(t, t)

def check_legs(legs, floor, inj, goalies, placed=False, xleg=True):
    tick = sorted({l["t"] for l in legs}); mk = {}
    with ThreadPoolExecutor(16) as ex:
        for t, m in zip(tick, ex.map(kal_market, tick)): mk[t] = m
    out = []
    for l in legs:
        flags, verdict, unver = [], "PASS", []
        def F(level, msg):
            nonlocal verdict
            flags.append(f"{level}: {msg}")
            if level == "UNVERIFIED":
                unver.append(True); return
            order = ["PASS", "PASS*", "CAUTION", "DROP"]
            new = {"INFO": "PASS", "CAUTION": "CAUTION", "DROP": "DROP"}[level]
            if order.index(new) > order.index(verdict): verdict = new
        lg = l.get("lg"); name = norm(l.get("player") or "")
        if not l.get("tip") and mk.get(l["t"]) and mk[l["t"]].get("occurrence_datetime"):
            l["tip"] = mk[l["t"]]["occurrence_datetime"]
        try:
            tip = dt.datetime.fromisoformat(l["tip"].replace("Z", "+00:00"))
            mins = (tip - NOW).total_seconds() / 60
            if mins <= 0 and l.get("retro"): F("INFO", "retro: game already played")
            elif mins <= 0: F("INFO" if placed else "DROP", f"game already tipped {-mins:.0f} min ago")
            elif mins < 8 and not placed: F("CAUTION", f"tips in {mins:.0f} min")
        except Exception: F("UNVERIFIED", "tip time missing")
        if lg in ("nba", "nhl") and name:
            im = inj.get(lg)
            if im is None: F("UNVERIFIED", "ESPN injuries fetch failed")
            else:
                r = im.get(name)
                if r:
                    st = r["status"]
                    if st in ("Out", "Injured Reserve", "Suspension"): F("DROP", f"ESPN {st}: {r['comment'][:90]}" + (" (already placed: keep, log for Loss Autopsy)" if placed else ""))
                    else: F("CAUTION", f"ESPN {st}: {r['comment'][:90]}")
        if lg == "nba" and name:
            w = ROLE_WATCH.get(l.get("team"))
            if w:
                if w["q"] and name not in w["q"]: F("CAUTION", "role-shift risk, teammates questionable: " + ", ".join(w["q"]))
                if w["out"] and name not in w["out"]: F("CAUTION", "teammates OUT shift role/usage (model p may be stale): " + w["note"][:110])
        if lg == "nhl":
            own = (goalies or {}).get(_team(l.get("team"))); opg = (goalies or {}).get((own or {}).get("opp"))
            if not opg and goalies: F("INFO", "own team not in today's goalie feed (other date) - goalie check skipped")
            elif not opg: F("UNVERIFIED", "goalie feed unavailable")
            else:
                if opg["status"] != "Confirmed": F("UNVERIFIED", f"opp goalie {opg['goalie']} only '{opg['status']}' ({opg['src']})")
                sv = opg["sv"]
                if sv is not None and l["side"] == "no" and sv < 0.890: F("CAUTION", f"points-NO vs weak opp goalie {opg['goalie']} (sv% {sv:.3f}, {opg['status']})")
                if sv is not None and l["side"] == "yes" and sv > 0.915: F("CAUTION", f"points-YES vs strong opp goalie {opg['goalie']} (sv% {sv:.3f})")
        if lg == "nba" and l.get("side") == "yes" and (l.get("ser") or "").startswith("KXNBA") and not any(x in (l.get("ser") or "") for x in ("SPREAD", "TOTAL", "GAME")):
            F("CAUTION", "NBA YES prop: CLV LOSES to close (-0.56 pts, n=751)")
        if lg in ("cbb", "ncaab"): F("UNVERIFIED", "NCAAB: no injury/lineup feed")
        cu = l.get("cal_use")
        if cu is None and l.get("model_p") is None and l.get("p_alt") is not None and not l.get("market_only") and l["lg"] in ("cbb", "ncaab"):
            cu = l["p_alt"] - 0.02   # conservative proxy: builder p minus haircut
            l["cal_use"] = cu; flags.append(f"INFO: cal_use missing; proxy = placed p {l['p_alt']:.3f} - 0.02")
        if cu is None and l.get("p_alt") is not None and not l.get("market_only"):
            cu = l["p_alt"]; l["cal_use"] = cu
            flags.append(f"INFO: cal_use missing; using model p {cu:.3f} ({l.get('p_source') or 'p'})")
        tk_u = (l.get("t") or "").upper()
        no_cal = (cu is None) and (l.get("model_p") is None)
        # Dec 8 grading rules
        if "NCAAMBTOTAL" in tk_u and l.get("side") == "yes":
            F("CAUTION", "NCAAB overs 32% miss Dec 8, no injury feed")
        if "KXNHLPTS" in tk_u and l.get("side") == "no" and cu is not None and cu < 0.80:
            F("CAUTION", f"NHL pts NO 26% miss Dec 8 (cal {cu:.3f} < 0.80)")
        elif cu is None: F("UNVERIFIED", "no calibrated p")
        elif cu < floor: F("INFO" if placed else "DROP", f"cal_use {cu:.3f} < floor {floor}")
        mp = l.get("model_p")
        if mp is not None and cu is not None and mp - cu > 0.10: F("CAUTION", f"raw model {mp:.3f} vs cal {cu:.3f} (>10 pt shrink)")
        m = mk.get(l["t"])
        if m is None: F("UNVERIFIED", "Kalshi public market fetch failed")
        else:
            settled_m = bool(l.get("retro")) or m.get("status") in ("finalized", "settled", "determined", "closed")
            if settled_m: F("INFO", f"market status {m.get('status')} (game over; not a pre-tip problem)")
            elif m.get("status") not in ("active", "open") and not placed: F("DROP", f"market status {m.get('status')}")
            elif m.get("status") not in ("active", "open") and not settled_m: F("CAUTION", f"market status {m.get('status')}")
            key = "yes_ask_dollars" if l["side"] == "yes" else "no_ask_dollars"
            try:
                now_ask = float(m[key]); l["now_ask"] = now_ask
                if not settled_m and l.get("ask") is not None and not placed and now_ask - l["ask"] > 0.03: F("CAUTION", f"stale price: ask {l['ask']:.2f} -> {now_ask:.2f} now")
                if not settled_m and not placed and now_ask > 0.95: F("CAUTION", f"side ask {now_ask:.2f} leaves no edge")
            except Exception: F("UNVERIFIED", "side ask missing")
            if m.get("result") and (placed or settled_m): F("INFO", f"settled result={m['result']} -> {'HIT' if m['result'] == l['side'] else 'MISSED'}")
        if unver and verdict == "PASS": verdict = "PASS*"
        if no_cal and verdict != "DROP":   # any leg without a calibrated model p is UNMODELED (incl. CAUTION), unless DROP-level
            verdict = "UNMODELED"
            flags.append("UNMODELED: no calibrated model p (market_fallback/price-only); not a KEEP/PASS")
        if unver: flags.append("UNVERIFIED CHECKS: " + str(len(unver)))
        out.append(dict(l, verdict=verdict, flags=flags, unverified=bool(unver)))
    if not xleg: return out
    def X(o, msg):
        o["flags"].append("DROP: " + msg); o["verdict"] = "DROP"
    byp = collections.defaultdict(list)
    for o in out:
        if o.get("player"): byp[o["player"]].append(o)
    for p, ls in byp.items():
        by_stat = collections.defaultdict(list)
        for o in ls: by_stat[o.get("mk")].append(o)
        for k, xs in by_stat.items():
            for o in xs[1:]: X(o, f"BP1 duplicate rung/stat for {p} {k}")
    ev = collections.defaultdict(list)
    for o in out:
        if (o.get("t") or "").startswith(("KXNCAAMBTOTAL", "KXNBATOTAL")): ev[o.get("ev")].append(o)
    for e, ls in ev.items():
        for o in ls[1:]: X(o, "BP1 two thresholds of one game total")
    ast = collections.Counter()
    for o in out:
        if o.get("lg") == "nba" and "AAST" in (o.get("t") or "") and o["side"] == "no":
            ast[o["team"]] += 1
            if ast[o["team"]] > 2: X(o, "BP4 >2 assists-NO legs for team")
    nhl_t = collections.defaultdict(set)
    for o in out:
        if o.get("lg") == "nhl": nhl_t[o["team"]].add(o["side"])
    for o in out:
        if o.get("lg") == "nhl" and len(nhl_t[o["team"]]) > 1:
            o["flags"].append("CAUTION: BP5 teammate points YES vs NO")
            if o["verdict"] not in ("DROP", "UNMODELED"): o["verdict"] = "CAUTION"
    return out

def norm_placed(d):
    legs = []
    for l in d["legs"]:
        lgx = {"cbb": "cbb", "nhl": "nhl", "nba": "nba"}.get(l.get("sport"), l.get("sport"))
        legs.append(dict(t=l["ticker"], ev=l.get("ev"), side=l["side"], ask=l.get("side_ask") or l.get("ask"), cal_use=l.get("cal_use"),
                         model_p=l.get("model_p"), player=l.get("leg") if lgx in ("nhl", "nba") else None, team=l.get("team"), lg=lgx,
                         mk=l.get("market"), tip=l.get("tip"), leg=l.get("leg"), ser=l.get("market"),
                         p_source=l.get("p_source"), p_alt=(l.get("cal_use") if l.get("cal_use") is not None else l.get("p")),
                         market_only=(l.get("p_source") == "market_fallback") or bool(l.get("market_only")),
                         live=bool(l.get("live_ingame") or l.get("p_source") == "live_ingame")))
    return legs

def norm_pool(d):
    return [dict(t=l["t"], ev=l.get("ev"), side=l["side"], ask=l["ask"], cal_use=l.get("cal_use"), model_p=l.get("model_p"), player=l["player"], team=l["team"],
                 lg=l["lg"], mk=l["mk"], k=l.get("k"), tip=l["tip"], ser=l["ser"], leg=f"{l['player']} {l['mk']} {l.get('k')}+ {l['side']}",
                 p_source=l.get("p_source"), market_only=(l.get("p_source") == "market_fallback") or bool(l.get("market_only")),
                 p_alt=(l.get("cal_use") if l.get("cal_use") is not None else l.get("p"))) for l in d["legs"]]

def write(path, title, rows, extra=""):
    c = collections.Counter(r["verdict"] for r in rows)
    L = [f"# {title}", f"Generated {dt.datetime.now().strftime('%Y-%m-%d %I:%M %p')} PT. Read-only pre-flight. Verdicts: PASS / PASS* (passed, some checks UNVERIFIED) / CAUTION / DROP / SWAP. Never blocks placement.", "", f"Summary: {dict(c)}", extra, ""]
    L += ["| # | leg | side | ask(now) | cal | verdict | flags |", "|---|---|---|---|---|---|---|"]
    for i, r in enumerate(rows, 1):
        fl = "; ".join(r["flags"])[:500]
        L.append(f"| {i} | {(r.get('leg') or r['t'])[:70]} | {r['side']} | {r.get('now_ask','')} | {r.get('cal_use') and round(r['cal_use'],3)} | {r['verdict']} | {fl} |")
    open(path, "w").write("\n".join(L) + "\n")

# ---------------- reject log ----------------
REJECT_LOG = os.path.join(HERE, "REJECT_LOG.jsonl")

def log_rejects(ticket, rows, date):
    """Append one JSON line per flagged leg (DROP / SWAP / CAUTION). Dedupe on (ticket, leg, verdict)."""
    flagged_at = dt.datetime.now().strftime("%Y-%m-%d %I:%M %p PT")
    seen = set()
    if os.path.exists(REJECT_LOG):
        for line in open(REJECT_LOG):
            try:
                r = json.loads(line); seen.add((r.get("ticket_or_slip"), r.get("leg"), r.get("verdict")))
            except Exception: pass
    n = 0
    with open(REJECT_LOG, "a") as fh:
        for r in rows:
            if r["verdict"] not in ("DROP", "SWAP", "CAUTION"): continue
            leg = r.get("leg") or r["t"]
            if r.get("side") and f" {r['side']}" not in leg[-5:]: leg = f"{leg} {r['side']}"
            key = (ticket, leg, r["verdict"])
            if key in seen: continue
            seen.add(key)
            fh.write(json.dumps(dict(date=date, ticket_or_slip=ticket, leg=leg, market=r.get("t"), verdict=r["verdict"],
                                     reason="; ".join(r["flags"])[:600], swap_suggested=r.get("swap_suggested"),
                                     swapped=r.get("swapped"), flagged_at=flagged_at)) + "\n")
            n += 1
    return n


# ---------------- candidates mode (before-fill gate, CoS-030) ----------------
def _load_candidates(args):
    """args: json file path(s) and/or Kalshi tickers (optionally TICKER:side). Returns list of leg dicts."""
    legs = []
    for a in args:
        if os.path.exists(a):
            d = json.load(open(a))
            if isinstance(d, dict):
                for k in ("legs", "candidates", "items"):
                    if isinstance(d.get(k), list): d = d[k]; break
            for l in d:
                if isinstance(l, str): legs.append(dict(t=l))
                else: legs.append(dict(l))
        else:
            for tok in a.split(","):
                tok = tok.strip()
                if not tok: continue
                if ":" in tok and not tok.startswith("KX"): pass
                t, _, sd = tok.partition(":")
                legs.append(dict(t=t, side=sd.lower() or None))
    out = []
    for l in legs:
        t = l.get("t") or l.get("ticker") or l.get("market_ticker")
        lg = (l.get("lg") or l.get("sport") or "").lower()
        if not lg:
            u = t.upper()
            lg = "nfl" if "NFL" in u else "cbb" if "NCAAMB" in u else "cfb" if "NCAAF" in u else "nhl" if "NHL" in u else "nba" if "NBA" in u else "?"
        side = (l.get("side") or "yes").lower()
        live = bool(l.get("live_ingame") or l.get("live") or (l.get("p_source") == "live_ingame") or re.search(r"\b(P[1-3]|OT|Q[1-4]|H[12]) \d+:\d\d", str(l.get("leg", ""))))
        player = l.get("player")
        if not player and lg in ("nba", "nhl", "cbb") and l.get("leg") and ":" in str(l.get("leg")) and not str(l.get("leg")).startswith(("Over","Under")):
            player = None
        if not player and lg in ("nba", "nhl") and "TEAMTOTAL" not in t.upper() and not any(x in t.upper() for x in ("SPREAD", "TOTAL-", "GAME")):
            parts = str(l.get("leg") or "").split(":")[0].split()
            k = 0
            while k < len(parts) and not re.search(r"\d", parts[k]): k += 1
            player = " ".join(parts[:k]) or None
        team = l.get("team")
        if lg in ("nba", "nhl") and player:
            m2 = re.match(r"KX[A-Z0-9]+-\d{2}[A-Z]{3}\d\d[A-Z]+-([A-Z]{2,3})", t)
            if m2 and (not team or len(str(team)) > 3): team = m2.group(1)
        out.append(dict(t=t, ev=l.get("ev") or t.rsplit("-", 1)[0], side=side, ask=l.get("ask", l.get("side_ask")), cal_use=l.get("cal_use"),
                        model_p=l.get("model_p"), player=player, team=team, lg=lg, mk=l.get("market") or t.split("-")[0], tip=l.get("tip"),
                        leg=l.get("leg") or l.get("name") or t, ser=l.get("market") or t.split("-")[0], live=live,
                        k=l.get("k"), market_only=(l.get("p_source") == "market_fallback") or bool(l.get("market_only")), p_alt=(l.get("cal_use") if l.get("cal_use") is not None else l.get("p"))))
    return out

def run_candidates(args, floor, tag, nolog=False):
    import time
    t0 = time.time()
    legs = _load_candidates(args)
    retro = "RETRO" in (tag or "").upper()
    for l in legs: l["retro"] = retro
    modeled = [l for l in legs if not (l["live"] or l["lg"] == "nfl")]
    with ThreadPoolExecutor(3) as ex:
        fi = ex.submit(load_inj); fg = ex.submit(load_goalies)
        inj = fi.result(); gl = fg.result()
    rows = check_legs(modeled, floor, inj, gl, placed=False, xleg=True) if modeled else []
    bym = {id(r): r for r in rows}
    res = []; ri = 0
    for l in legs:
        if l["live"] or l["lg"] == "nfl":
            why = "live_ingame leg" if l["live"] else "NFL prop/leg"
            res.append(dict(l, verdict="UNMODELED", reason=f"{why}: no pre-flight model; UNVERIFIED, not a KEEP"))
            continue
        r = rows[ri]; ri += 1
        v = r["verdict"]
        gate = "SWAP" if v == "DROP" else "UNMODELED" if v == "UNMODELED" else "KEEP"
        note = {"DROP": "DROP -> swap out", "CAUTION": "keep with caution", "PASS*": "keep, some checks UNVERIFIED", "PASS": "keep", "UNMODELED": "no calibrated model p (market_fallback/price-only); UNVERIFIED, not a KEEP"}[v]
        res.append(dict(r, verdict=gate, internal=v, reason=f"[{v}] {note}: " + ("; ".join(r["flags"]) or "no flags")))
    date = dt.datetime.now().strftime("%Y-%m-%d")
    stamp = dt.datetime.now().strftime("%H%M%S")
    L = [f"# Pre-flight CANDIDATES gate {tag or ''} ({dt.datetime.now().strftime('%Y-%m-%d %I:%M %p')} PT)",
         "Verdicts: KEEP (incl. CAUTION) / SWAP (= DROP-level problem) / UNMODELED (live_ingame or NFL; never counted as KEEP). Never blocks placement.", "",
         "| # | leg | ticker | side | gate | reason |", "|---|---|---|---|---|---|"]
    for i, r in enumerate(res, 1):
        L.append(f"| {i} | {str(r.get('leg'))[:60]} | {r['t']} | {r['side']} | {r['verdict']} | {r['reason'][:420]} |")
    c = collections.Counter(r["verdict"] for r in res)
    L.insert(3, f"Summary: {dict(c)}; elapsed {time.time()-t0:.1f}s")
    path = os.path.join(HERE, f"{date}_candidates_{tag or stamp}.md")
    open(path, "w").write("\n".join(L) + "\n")
    # reject log: SWAP + UNMODELED + CAUTION
    flagged_at = dt.datetime.now().strftime("%Y-%m-%d %I:%M %p PT")
    n = 0
    if nolog or retro:
        for r in res: print(f"{r['verdict']:9} | {str(r.get('leg'))[:55]:55} | {r['t']} {r['side']} | {r['reason'][:200]}")
        print(f"summary {dict(c)} | {time.time()-t0:.1f}s | file {path} | reject-log rows +0 ({'--nolog' if nolog else 'RETRO tag: not logged'})"); return
    with open(REJECT_LOG, "a") as fh:
        for r in res:
            if r["verdict"] == "KEEP" and r.get("internal") != "CAUTION": continue
            fh.write(json.dumps(dict(date=date, ticket_or_slip=(tag or "candidates") + " (gate)", leg=f"{r.get('leg')} {r['side']}", market=r["t"],
                                     verdict=r["verdict"] if r["verdict"] != "KEEP" else "CAUTION", reason=r["reason"][:600],
                                     swap_suggested=None, swapped=None, flagged_at=flagged_at)) + "\n"); n += 1
    for r in res: print(f"{r['verdict']:9} | {str(r.get('leg'))[:55]:55} | {r['t']} {r['side']} | {r['reason'][:200]}")
    print(f"summary {dict(c)} | {time.time()-t0:.1f}s | file {path} | reject-log rows +{n}")

# ---------------- Dabble slips ----------------
def check_dabble(slip, inj, goalies):
    rows = []; legs = slip["legs"]
    seen = collections.Counter(norm(l["player"]) for l in legs)
    nba_less = collections.Counter()
    nhl_dir = collections.defaultdict(set)
    for l in legs:
        if l["league"] == "nhl" and l["stat"] == "points": nhl_dir[l["team"]].add(l["side"])
    for l in legs:
        flags, v, unver = [], "PASS", []
        def F(level, msg):
            nonlocal v
            flags.append(f"{level}: {msg}")
            if level == "UNVERIFIED":
                unver.append(True); return
            order = ["PASS", "PASS*", "CAUTION", "SWAP", "DROP"]
            new = {"INFO": "PASS", "CAUTION": "CAUTION", "SWAP": "SWAP", "DROP": "DROP"}[level]
            if order.index(new) > order.index(v): v = new
        lg, nm = l["league"], norm(l["player"])
        try:
            if dt.datetime.fromtimestamp(l["start_ts"], dt.timezone.utc) < NOW: F("DROP", "game already tipped")
        except Exception: F("UNVERIFIED", "no tip ts")
        im = inj.get(lg)
        if im is None: F("UNVERIFIED", "ESPN injuries failed")
        else:
            r = im.get(nm)
            if r: F("DROP" if r["status"] in ("Out", "Injured Reserve", "Suspension") else "CAUTION", f"ESPN {r['status']}: {r['comment'][:80]}")
        if seen[nm] > 1: F("DROP", "DP1 duplicate player on slip")
        if lg == "nba":
            w = ROLE_WATCH.get(l["team"])
            if w and w["out"]:
                F("CAUTION", "teammates out: " + w["note"][:90])
                if l["team"] == "ATL" and l["side"] == "less" and l["stat"] in ("points", "points_rebounds_assists", "rebounds", "points_assists"):
                    F("SWAP", "UNDER on ATL player while Dort/McCollum/bigs out (usage/minutes up)")
            if l["side"] == "less":
                nba_less[l["short"]] += 1
                if nba_less[l["short"]] > 2: F("SWAP", "DP2 >2 NBA 'less' legs in one game on slip")
            F("CAUTION", "Dabble NBA props LOSE to close (CLV -1.1 pts, n=86)")
            if l.get("model_p") is None: F("UNVERIFIED", "no model p, no-vig only")
        if lg == "nhl":
            own = (goalies or {}).get(_team(l["team"])); opg = (goalies or {}).get((own or {}).get("opp"))
            if not opg: F("UNVERIFIED", "goalie feed missing")
            else:
                if opg["status"] != "Confirmed": F("UNVERIFIED", f"opp goalie {opg['goalie']} '{opg['status']}'")
                sv = opg["sv"]
                if sv and l["side"] == "less" and sv < 0.890: F("CAUTION", f"UNDER vs weak opp goalie {opg['goalie']} sv% {sv:.3f}")
                if sv and l["side"] == "more" and sv > 0.915: F("CAUTION", f"OVER vs strong opp goalie {opg['goalie']} sv% {sv:.3f}")
            if l["stat"] == "points" and len(nhl_dir[l["team"]]) > 1: F("CAUTION", "DP3 teammate points less+more on slip")
        mp, bp = l.get("model_p"), l.get("blend_p")
        if mp is not None and l.get("market_novig_p") is not None and abs(mp - l["market_novig_p"]) > 0.15: F("CAUTION", f"model {mp:.2f} vs market {l['market_novig_p']:.2f} gap >15pts")
        if any("ROLE SHIFT" in f for f in (l.get("flags") or [])): F("CAUTION", "slip builder flagged ROLE SHIFT/TOI change")
        if unver and v == "PASS": v = "PASS*"
        if unver: flags.append("UNVERIFIED CHECKS: " + str(len(unver)))
        rows.append(dict(t=l["player"], leg=f"{l['player']} ({l['team']}) {l['stat']} {l['side']} {l['line']} {l['start_pt']}", side=l["side"], cal_use=bp, verdict=v, flags=flags))
    return rows

def run_audit(argv):
    """PFC-2: 4-pillar pre-bet audit + immutable receipt (shared module prebet_audit.py).
    python3 research/preflight/preflight.py audit <ticket.json> [--venue kalshi|dabble]
        [--sharp offline|live|none] [--no-write] [--out-dir DIR] [--verify]"""
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    try:
        from research.preflight import prebet_audit
    except ImportError:
        sys.path.insert(0, HERE)
        import prebet_audit
    return prebet_audit.main(argv)

if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "audit":
    sys.exit(run_audit(sys.argv[2:]))

if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "candidates":
    a = sys.argv[2:]
    floor = 0.70; tag = None
    if "--floor" in a:
        i = a.index("--floor"); floor = float(a[i+1]); del a[i:i+2]
    if "--tag" in a:
        i = a.index("--tag"); tag = a[i+1]; del a[i:i+2]
    nolog = "--nolog" in a
    a = [x for x in a if x != "--nolog"]
    run_candidates(a, floor, tag, nolog)
    sys.exit(0)

if __name__ == "__main__":
    mode, f = sys.argv[1], sys.argv[2]
    floor = float(sys.argv[sys.argv.index("--floor") + 1]) if "--floor" in sys.argv else 0.70
    d = json.load(open(f)); inj, gl = load_inj(), load_goalies()
    date = dt.datetime.now().strftime("%Y-%m-%d")
    if mode == "ticket":
        legs = norm_placed(d); fl = d.get("model_floor", floor)
        rows = check_legs(legs, fl, inj, gl, placed=True)
        tid = d.get("tag") or os.path.basename(f)
        log_rejects(tid, rows, date)
        write(os.path.join(HERE, f"{date}_{tid}.md"), f"Pre-flight {date} ticket {tid} ({d.get('ticker')}) {len(legs)} legs, floor {fl}, target {d.get('target_multiple')}x, PLACED", rows)
    elif mode in ("pool", "staged"):
        legs = [l for l in norm_pool(d) if l["lg"] in ("nba", "nhl")]
        if mode == "pool":
            rows = check_legs(legs, 0.0, inj, gl, xleg=("--xleg" in sys.argv))
            write(os.path.join(HERE, f"{date}_POOL_nba_nhl.md"), "Pre-flight candidate pool NBA/NHL (not yet placed); availability/status/stale-price screen", rows)
        else:
            rows = check_legs(legs, floor, inj, gl, xleg=True)
            name = os.path.basename(f).replace("staged_", "").replace(".json", "")
            log_rejects(name + " (staged)", rows, date)
            write(os.path.join(HERE, f"{date}_{name}_STAGED.md"), f"Pre-flight STAGED (not placed) candidate ticket {name}, floor {floor}", rows)
    elif mode == "dabble":
        rows = check_dabble(d, inj, gl)
        log_rejects(d["slip_id"], rows, d["date"])
        write(os.path.join(HERE, f"{d['date']}_{d['slip_id'].replace(d['date']+'_','')}.md"), f"Pre-flight Dabble slip {d['slip_id']} ({d['title']}) - {d['placed_status']}", rows)
    print("done", mode)
