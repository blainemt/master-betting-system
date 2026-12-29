#!/usr/bin/env python3
"""Harvest + reverse-engineer top Polymarket SPORTS traders (zero LLM tokens).

Data source: Polymarket public Data API **v2** (v1 and lb-api were retired: HTTP 410).
  GET /v2/leaderboard?category=SPORTS&time_period={all,month,week}&sort_by={PNL,VOLUME}
  GET /v2/positions?user=..&status=CLOSED   (mostly redeemed winners)
  GET /v2/positions?user=..&status=OPEN     (superset: live OPEN + settled-unredeemed REDEEMABLE, incl. losers)
  GET /v2/activity?user=..&type=TRADE       (BUY/SELL fills)
  GET /v2/user-stats?user=..

Read-only public HTTP. Never touches any local DB. Research only; no live wiring.

Usage:
  python3 harvest_polymarket_sports_traders.py                 # harvest + analyze
  python3 harvest_polymarket_sports_traders.py --analyze-only  # re-analyze cached corpus
"""
import argparse, gzip, json, os, re, threading, time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor

import requests

HERE = os.path.dirname(os.path.abspath(__file__))
CORPUS = os.path.join(HERE, "corpus")
RAW = os.path.join(CORPUS, "traders_raw.jsonl.gz")
LB_RAW = os.path.join(CORPUS, "leaderboards_raw.json.gz")
UNIVERSE = os.path.join(CORPUS, "universe.json.gz")
METRICS = os.path.join(CORPUS, "trader_metrics.json")
BASE = "https://data-api.polymarket.com/v2"

TARGET_UNIQUE = 500
BOARD_DEPTH = 250
ANALYZE_N = 250
MAX_POS_PAGES = 5
MAX_TRADE_PAGES = 3
WORKERS = 4

_lock = threading.Lock()
_last = [0.0]
MIN_INTERVAL = 0.12
SESSION = requests.Session()
SESSION.headers["User-Agent"] = "master-betting-research/1.0 (read-only)"
STATS = Counter()


def get(path, params, tries=6):
    for i in range(tries):
        with _lock:
            wait = _last[0] + MIN_INTERVAL - time.time()
            if wait > 0:
                time.sleep(wait)
            _last[0] = time.time()
        try:
            r = SESSION.get(BASE + path, params=params, timeout=60)
            STATS["requests"] += 1
            if r.status_code == 200:
                return r.json()
            STATS[f"http_{r.status_code}"] += 1
            if r.status_code in (429, 500, 502, 503, 504):
                ra = r.headers.get("retry-after")
                time.sleep(float(ra) if ra and ra.replace('.', '', 1).isdigit() else 1.5 * (2 ** i))
                continue
            return {"_error": r.status_code, "_body": r.text[:200]}
        except requests.RequestException:
            STATS["net_err"] += 1
            time.sleep(1.5 * (2 ** i))
    return {"_error": "retries_exhausted"}


def paged(path, params, max_pages):
    rows, cursor, pages, complete = [], None, 0, True
    while True:
        p = dict(params)
        if cursor:
            p["cursor"] = cursor
        d = get(path, p)
        if "_error" in d:
            complete = False
            break
        rows.extend(d.get("data") or [])
        pages += 1
        pg = d.get("pagination") or {}
        cursor = pg.get("next_cursor")
        if not pg.get("has_more") or not cursor:
            break
        if pages >= max_pages:
            complete = False
            break
    return rows, complete


SPORT_PREFIX = {}
for s, ps in {
    "NBA": ["nba", "wnba"],
    "NFL": ["nfl"],
    "NHL": ["nhl"],
    "MLB": ["mlb", "kbo", "npb", "wbc"],
    "NCAA": ["cfb", "cbb", "ncaa", "ncaab", "ncaaf", "cwbb"],
    "Tennis": ["atp", "wta", "itf", "tennis"],
    "Esports": ["cs2", "csgo", "lol", "dota2", "val", "codmw", "rl", "ow", "esports"],
    "UFC/MMA/Boxing": ["ufc", "mma", "boxing", "pfl", "bellator"],
    "Soccer": ["fifwc", "fif", "fifaw", "epl", "lal", "ucl", "sea", "bun", "fl1", "uel", "unl", "mls", "elc",
               "tur", "tur2", "efa", "uslc", "spl", "efl", "bra", "bra2", "por", "j2100", "j1100", "swe", "cdr",
               "ere", "lib", "mex", "jap", "col", "col1", "col2", "nor", "uef", "acle", "chi1", "chi", "chi2",
               "egy1", "bl2", "aus", "es2", "itc", "arg", "sud", "afcq", "acn", "mar1", "rou1", "qat1",
               "dfb", "fr2", "scop", "ssc", "idn1", "bul", "isr", "bol1", "rus", "weuro", "copa",
               "concacaf", "cwc", "fac", "ned", "den", "aut", "gre", "sui", "pol", "soccer", "fifa",
               "uwcl", "usc", "ecu", "per", "uru", "kor", "chn", "ksa", "irl", "sco"],
    "Cricket": [],
    "Golf/F1/Other": ["f1", "golf", "pga", "nascar", "chess"],
}.items():
    for p in ps:
        SPORT_PREFIX[p] = s

SPORT_WORDS = [
    ("NBA", r"\b(nba|wnba)\b"), ("NFL", r"\b(nfl|super bowl)\b"), ("NHL", r"\b(nhl|stanley cup)\b"),
    ("MLB", r"\b(mlb|world series)\b"), ("NCAA", r"\b(ncaa|college football|march madness|cfb)\b"),
    ("Tennis", r"\b(atp|wta|(?<!afc )wimbledon|roland garros)\b"),
    ("Esports", r"\b(counter-strike|cs2|lol:|league of legends|dota|valorant|esports)\b"),
    ("UFC/MMA/Boxing", r"\b(ufc|mma|boxing)\b"),
    ("Soccer", r"\b(fifa|world cup|premier league|la liga|champions league|serie a|bundesliga|ligue 1|mls|europa)\b"),
    ("Cricket", r"\b(cricket|ipl|t20)\b"),
]
NONSPORT_PREFIX = {"bitcoin", "ethereum", "solana", "btc", "eth", "xrp", "elon", "donald", "khamenei",
                   "iran", "military", "israel", "andrew", "megaeth", "aapl"}
NONSPORT_WORDS = re.compile(r"\b(election|president|trump|bitcoin|ethereum|crude oil|nobel|ceasefire|shutdown|prime minister|governor|senate|fed |rate cut)\b")


def classify_sport(slug, title):
    slug = (slug or "").lower()
    title_l = (title or "").lower()
    pre = slug.split("-")[0]
    if pre in SPORT_PREFIX:
        return SPORT_PREFIX[pre]
    if pre.startswith("cric") or pre == "crint":
        return "Cricket"
    if pre in NONSPORT_PREFIX or pre in ("sol", "doge", "highest", "lowest", "hype", "bnb"):
        return "Non-sport"
    if pre.startswith("setka") or pre in ("utr",):
        return "Tennis"
    if pre in ("euroleague", "eurocup", "fiba", "nbl", "eurobasket"):
        return "Basketball (non-NBA)"
    if pre in ("blasttv", "pgl", "iem", "esl", "vct", "lck", "lpl", "lec-esports", "mlbb", "hok"):
        return "Esports"
    if pre in ("pdcdarts", "modus"):
        return "Golf/F1/Other"
    if pre in ("h100", "h200", "b200", "b300", "where", "next", "how", "jensen"):
        return "Non-sport"
    if pre.startswith("bk"):
        return "Basketball (non-NBA)"
    if pre in ("khl", "ahl", "shl", "liiga", "del", "snhl", "cehl", "dehl", "mwoh", "wwoh", "hockeychl"):
        return "Hockey (non-NHL)"
    if pre in ("will", "us", "2026", "2025", "2027") or not slug:
        if re.search(r"\b(us open|wimbledon|roland|french open|australian open|atp|wta|sinner|alcaraz|djokovic|swiatek|sabalenka|zverev)\b", title_l):
            return "Tennis"
        if re.search(r"\b(fury|joshua|paul vs|ufc|khabib|makhachev|canelo|knockout|ko/tko)\b", title_l):
            return "UFC/MMA/Boxing"
        if re.search(r"\b(masters tournament|pga|ryder cup|grand prix|formula 1|f1|drivers champion|verstappen|norris)\b", title_l):
            return "Golf/F1/Other"
    for s, rx in SPORT_WORDS:
        if re.search(rx, title_l) or re.search(rx, slug):
            return s
    if NONSPORT_WORDS.search(title_l) or "temperature" in title_l or "up or down" in title_l \
            or re.search(r"\b(presidential|nomination|republican|democrat|election)\b", title_l):
        return "Non-sport"
    # generic soccer heuristics: club suffixes / soccer market vocabulary
    if re.search(r"\b(fc|cf|sc|afc|fk|sk|club|united|city)\b", title_l) or re.search(r"(exact score|draw at halftime|both teams to score|clean sheet|corners)", title_l):
        return "Soccer"
    if " AND " in (title or ""):
        return "Combo/Parlay"
    if re.search(r"(open|masters|cup|championships?)[:]", title_l) and " vs" in title_l and not re.search(r"(fc|united)", title_l):
        return "Tennis"
    # soccer-style market vocabulary on an otherwise unknown league prefix
    if re.search(r"(total|spread|draw|halftime|exact-score|btts|corners|first-to-score|team-total)", slug) or \
            re.search(r"(o/u|spread:|draw|halftime|exact score|to advance|to score first)", title_l) or \
            re.search(r"^will .+ win on 20\d\d-\d\d-\d\d", title_l):
        return "Soccer"
    return "Other/Unknown"


def classify_type(slug, title):
    s = (slug or "").lower()
    t = (title or "").lower()
    if re.search(r"(points|rebounds|assists|threes|steals|blocks|yards|touchdown|receptions|strikeouts|saves|shots-on|anytime|home-runs|passing|rushing|receiving|double-double|triple-double)", s) \
            and not re.search(r"(total-points|team-total|total-goals|total-rounds)", s):
        return "Player Prop"
    if re.search(r"^[a-z .'-]+:\s.*\b(points|rebounds|assists|yards|touchdowns?|strikeouts|receptions)\b", t) and " vs" not in t:
        return "Player Prop"
    if "spread" in s or t.startswith("spread") or "handicap" in s:
        return "Spread/Handicap"
    if "total" in s or "o/u" in t or "btts" in s or "both teams to score" in t:
        return "Total/BTTS"
    if re.search(r"(winner|champion|mvp|of-the-year|award|to-make|playoff|relegat|top-4|qualify|season|draft|heisman|golden-boot|rookie|sixth-man|coach)", s) \
            or re.search(r"\b(win the 20\d\d|champion|mvp|of the year|make the playoffs|relegated|award)\b", t):
        return "Season Future/Award"
    if "draw" in s or "halftime" in s or "exact-score" in s or "correct-score" in s or "first-half" in s:
        return "Game Side/Derivative"
    return "Game ML"


BUCKETS = [("<15c", 0.0, 0.15), ("15-35c", 0.15, 0.35), ("35-65c", 0.35, 0.65),
           ("65-85c", 0.65, 0.85), (">85c", 0.85, 1.01)]


def bucket(p):
    for name, lo, hi in BUCKETS:
        if lo <= p < hi:
            return name
    return ">85c" if p >= 1.0 else "<15c"


def harvest_leaderboards():
    boards = {}
    for tp in ["all", "month", "week"]:
        for sb in ["PNL", "VOLUME"]:
            rows, cur = [], None
            while len(rows) < BOARD_DEPTH:
                p = {"category": "SPORTS", "time_period": tp, "sort_by": sb, "limit": BOARD_DEPTH}
                if cur:
                    p = {"cursor": cur}
                d = get("/leaderboard", p)
                if "_error" in d:
                    print("leaderboard error", tp, sb, d, flush=True)
                    break
                rows.extend(d.get("data") or [])
                pg = d.get("pagination") or {}
                cur = pg.get("next_cursor")
                if not pg.get("has_more") or not cur:
                    break
            boards[f"{tp}_{sb}"] = rows[:BOARD_DEPTH]
            print(f"board {tp}/{sb}: {len(rows[:BOARD_DEPTH])} rows", flush=True)
    return boards


def build_universe(boards):
    u = {}
    for key, rows in boards.items():
        for r in rows:
            w = r["user_id"].lower()
            e = u.setdefault(w, {"wallet": w, "name": r.get("user_name"), "x": r.get("x_username"),
                                 "boards": {}})
            e["boards"][key] = {"rank": r["rank"], "pnl": r["pnl"], "volume": r["volume"]}
            if not e.get("name") and r.get("user_name"):
                e["name"] = r.get("user_name")
    prof = []
    for e in u.values():
        if any(b["pnl"] > 0 for b in e["boards"].values()):
            e["best_rank"] = min(b["rank"] for b in e["boards"].values())
            e["n_boards"] = len(e["boards"])
            b = e["boards"].get("all_PNL")
            e["best_pnl"] = b["pnl"] if b else max(x["pnl"] for x in e["boards"].values())
            prof.append(e)
    prof.sort(key=lambda e: (e["best_rank"], -e["n_boards"]))
    return prof[:TARGET_UNIQUE], len(u), len(prof)


KEEP_POS = ["token_id", "condition_id", "avg_price", "total_size", "current_size", "realized_pnl",
            "unrealized_pnl", "total_pnl", "status", "title", "slug", "event_slug", "outcome",
            "outcome_index", "first_entry_at", "last_event_at", "end_date", "current_price"]
KEEP_TR = ["condition_id", "side", "price", "size", "timestamp", "title", "slug", "outcome_index", "token_id", "type"]


def fetch_trader(e):
    w = e["wallet"]
    closed, c_ok = paged("/positions", {"user": w, "status": "CLOSED", "limit": 1000, "sort_by": "TIMESTAMP"}, MAX_POS_PAGES)
    opn, o_ok = paged("/positions", {"user": w, "status": "OPEN", "limit": 1000, "sort_by": "TIMESTAMP"}, MAX_POS_PAGES)
    acts, a_ok = paged("/activity", {"user": w, "type": "TRADE", "limit": 1000, "start": 1}, MAX_TRADE_PAGES)
    st = get("/user-stats", {"user": w})
    return {
        "leaderboard": e,
        "closed": [{k: x.get(k) for k in KEEP_POS} for x in closed],
        "open_or_redeemable": [{k: x.get(k) for k in KEEP_POS} for x in opn],
        "trades": [{k: x.get(k) for k in KEEP_TR} for x in acts],
        "user_stats": st.get("data") if isinstance(st, dict) else None,
        "complete": {"closed": c_ok, "open": o_ok, "trades": a_ok},
        "fetched_at": int(time.time()),
    }


def harvest(analyze_n):
    os.makedirs(CORPUS, exist_ok=True)
    boards = harvest_leaderboards()
    with gzip.open(LB_RAW, "wt") as f:
        json.dump(boards, f)
    universe, total_seen, n_prof = build_universe(boards)
    print(f"unique wallets across boards: {total_seen}; profitable: {n_prof}; universe kept: {len(universe)}", flush=True)
    todo = sorted(universe, key=lambda e: -e["best_pnl"])[:analyze_n]
    done = 0
    t0 = time.time()
    with gzip.open(RAW, "wt") as f, ThreadPoolExecutor(WORKERS) as ex:
        for rec in ex.map(fetch_trader, todo):
            f.write(json.dumps(rec) + "\n")
            done += 1
            if done % 25 == 0:
                print(f"  fetched {done}/{len(todo)} traders; reqs={STATS['requests']} elapsed={time.time()-t0:.0f}s", flush=True)
    meta = {"universe": universe, "total_seen": total_seen, "n_profitable": n_prof, "analyzed": len(todo),
            "board_sizes": {k: len(v) for k, v in boards.items()}, "http": dict(STATS),
            "harvested_at": int(time.time())}
    with gzip.open(UNIVERSE, "wt") as f:
        json.dump(meta, f)
    return meta


def settled_positions(rec):
    out, seen = [], set()
    for x in rec["closed"]:
        if x["token_id"] in seen:
            continue
        seen.add(x["token_id"])
        out.append(x)
    for x in rec["open_or_redeemable"]:
        if x["token_id"] in seen or x.get("status") == "OPEN":
            continue
        seen.add(x["token_id"])
        out.append(x)
    return out


def live_positions(rec):
    return [x for x in rec["open_or_redeemable"] if x.get("status") == "OPEN"]


def analyze_trader(rec):
    lb = rec["leaderboard"]
    pos = settled_positions(rec)
    sports = []
    for x in pos:
        ap = x.get("avg_price")
        if ap is None or not (0.0 <= ap <= 1.0):
            x["avg_price"] = min(max(ap or 0.0, 0.0), 1.0) if (ap is not None and -0.01 <= ap <= 1.01) else None
            if x["avg_price"] is None:
                x["_bad_price"] = True
        x["_sport"] = classify_sport(x.get("slug"), x.get("title"))
        x["_type"] = classify_type(x.get("slug"), x.get("title"))
        if x["_sport"] != "Non-sport":
            sports.append(x)
    st = rec.get("user_stats") or {}
    atp = (st.get("all_time_pnl") or {}) if isinstance(st, dict) else {}
    b_all = lb["boards"].get("all_PNL") or {}
    pnl_all = b_all.get("pnl", lb.get("best_pnl"))
    vol_usdc = atp.get("volume_usdc")

    mk = defaultdict(lambda: {"pnl": 0.0, "cost": 0.0, "tokens": set(), "sport": None, "type": None})
    for x in sports:
        m = mk[x["condition_id"]]
        m["pnl"] += x.get("total_pnl") or 0.0
        m["cost"] += (x.get("avg_price") or 0.0) * (x.get("total_size") or 0.0)
        m["tokens"].add(x.get("outcome_index"))
        m["sport"] = x["_sport"]
        m["type"] = x["_type"]
    n_mk = len(mk)
    pnl_settled = sum(m["pnl"] for m in mk.values())
    cost_settled = sum(m["cost"] for m in mk.values())
    wins = sum(1 for m in mk.values() if m["pnl"] > 0)
    both_sides = sum(1 for m in mk.values() if len(m["tokens"]) > 1)
    pos_pnls = sorted((m["pnl"] for m in mk.values() if m["pnl"] > 0), reverse=True)
    gross_win = sum(pos_pnls)
    top1 = pos_pnls[0] / gross_win if gross_win > 0 else None
    top3 = sum(pos_pnls[:3]) / gross_win if gross_win > 0 else None
    top1_net = pos_pnls[0] / pnl_settled if (pos_pnls and pnl_settled > 0) else None

    buckets = {b[0]: {"positions": 0, "cost": 0.0, "pnl": 0.0, "wins": 0} for b in BUCKETS}
    for x in sports:
        b = buckets[bucket(x.get("avg_price") or 0.0)]
        b["positions"] += 1
        b["cost"] += (x.get("avg_price") or 0.0) * (x.get("total_size") or 0.0)
        b["pnl"] += x.get("total_pnl") or 0.0
        b["wins"] += 1 if (x.get("total_pnl") or 0.0) > 0 else 0
    for b in buckets.values():
        b["roi"] = b["pnl"] / b["cost"] if b["cost"] > 0 else None

    by_sport = defaultdict(lambda: {"markets": 0, "cost": 0.0, "pnl": 0.0, "wins": 0})
    by_type = defaultdict(lambda: {"markets": 0, "cost": 0.0, "pnl": 0.0, "wins": 0})
    for m in mk.values():
        for d, k in ((by_sport, m["sport"]), (by_type, m["type"])):
            d[k]["markets"] += 1
            d[k]["cost"] += m["cost"]
            d[k]["pnl"] += m["pnl"]
            d[k]["wins"] += 1 if m["pnl"] > 0 else 0

    tr = [t for t in rec["trades"] if (t.get("type") or "TRADE") == "TRADE"]
    buys = [t for t in tr if t.get("side") == "BUY"]
    sells = [t for t in tr if t.get("side") == "SELL"]
    buy_usd = sum((t.get("price") or 0) * (t.get("size") or 0) for t in buys)
    sell_usd = sum((t.get("price") or 0) * (t.get("size") or 0) for t in sells)
    tm = defaultdict(lambda: {"n": 0, "outs": set()})
    for t in tr:
        tm[t["condition_id"]]["n"] += 1
        tm[t["condition_id"]]["outs"].add(t.get("outcome_index"))
    avg_tr_per_mkt = (sum(v["n"] for v in tm.values()) / len(tm)) if tm else None
    trade_both = (sum(1 for v in tm.values() if len(v["outs"]) > 1) / len(tm)) if tm else None
    tok_entry = {x["token_id"]: x.get("avg_price") for x in pos}
    exit_up = exit_dn = 0
    for t in sells:
        e = tok_entry.get(t.get("token_id"))
        if e is None:
            continue
        if (t.get("price") or 0) >= e:
            exit_up += 1
        else:
            exit_dn += 1
    wsum = sum((x.get("avg_price") or 0) * (x.get("total_size") or 0) for x in sports)
    avg_entry = (sum((x.get("avg_price") or 0) ** 2 * (x.get("total_size") or 0) for x in sports) / wsum) if wsum > 0 else None
    holds = sorted((x["last_event_at"] - x["first_entry_at"]) / 3600.0 for x in sports
                   if x.get("last_event_at") and x.get("first_entry_at") and x["last_event_at"] >= x["first_entry_at"])
    return {
        "wallet": lb["wallet"], "name": lb.get("name"), "x": lb.get("x"),
        "boards": lb["boards"],
        "sports_pnl_all_lb": pnl_all,
        "lb_volume_shares_all": b_all.get("volume"),
        "profile_volume_usdc": vol_usdc,
        "profile_distinct_markets": st.get("trades") if isinstance(st, dict) else None,
        "profile_trade_count": atp.get("trade_count"),
        "roi_lb": (pnl_all / vol_usdc) if (pnl_all is not None and vol_usdc) else None,
        "settled_positions_all": len(pos), "settled_positions_sports": len(sports),
        "nonsport_position_share": (1 - len(sports) / len(pos)) if pos else None,
        "sports_markets_settled": n_mk,
        "settled_pnl_sports": pnl_settled, "settled_cost_sports": cost_settled,
        "roi_settled": (pnl_settled / cost_settled) if cost_settled > 0 else None,
        "win_rate_market": wins / n_mk if n_mk else None,
        "top1_share_gross_wins": top1, "top3_share_gross_wins": top3, "top1_over_net": top1_net,
        "both_sides_market_share": both_sides / n_mk if n_mk else None,
        "buckets": buckets,
        "by_sport": dict(by_sport), "by_type": dict(by_type),
        "trades_sampled": len(tr), "trades_complete": rec["complete"]["trades"],
        "sell_ratio_count": (len(sells) / len(tr)) if tr else None,
        "sell_ratio_usd": (sell_usd / (buy_usd + sell_usd)) if (buy_usd + sell_usd) > 0 else None,
        "avg_trades_per_market": avg_tr_per_mkt, "trade_both_sides_share": trade_both,
        "sells_above_entry": exit_up, "sells_below_entry": exit_dn,
        "maker_rebate": atp.get("maker_rebate") or 0.0, "taker_rebate": atp.get("taker_rebate") or 0.0,
        "fees_paid": atp.get("fees_paid"),
        "cost_weighted_avg_entry": avg_entry,
        "median_hold_hours": holds[len(holds) // 2] if holds else None,
        "positions_complete": rec["complete"]["closed"] and rec["complete"]["open"],
        "live_open_positions": len(live_positions(rec)),
    }


def classify_archetype(m):
    n = m["sports_markets_settled"]
    t1 = m["top1_share_gross_wins"] or 0
    t3 = m["top3_share_gross_wins"] or 0
    if n < 15 or (n < 30 and t1 >= 0.5):
        arch = "lucky_or_concentrated_whale"
    elif n >= 30 and t3 <= 0.5 and m["settled_pnl_sports"] > 0:
        arch = "repeatable_sharp"
    else:
        arch = "semi_concentrated"
    tags = []
    sr = m["sell_ratio_usd"] or 0
    bs = max(m["both_sides_market_share"] or 0, m["trade_both_sides_share"] or 0)
    atm = m["avg_trades_per_market"] or 0
    if bs >= 0.25 and sr >= 0.15:
        tags.append("two_sided_market_maker")
    elif bs >= 0.25:
        tags.append("both_sides_holder")
    if sr >= 0.30:
        tags.append("active_seller_early_exit")
    elif sr >= 0.08:
        tags.append("occasional_seller")
    else:
        tags.append("buy_and_hold_to_settlement")
    if atm >= 20:
        tags.append("heavy_scaling_or_mm")
    elif atm >= 5:
        tags.append("scales_in")
    else:
        tags.append("single_or_few_entries")
    ae = m["cost_weighted_avg_entry"]
    if ae is not None:
        tags.append("favorite_buyer" if ae >= 0.75 else ("longshot_buyer" if ae <= 0.35 else "mid_price"))
    if (m["profile_trade_count"] or 0) >= 100000:
        tags.append("high_frequency")
    return arch, tags


def analyze():
    with gzip.open(UNIVERSE, "rt") as f:
        meta = json.load(f)
    recs = []
    with gzip.open(RAW, "rt") as f:
        for line in f:
            recs.append(json.loads(line))
    ms = [analyze_trader(r) for r in recs]
    for m in ms:
        m["archetype"], m["style_tags"] = classify_archetype(m)
    with open(METRICS, "w") as f:
        json.dump(ms, f)
    return meta, ms


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--analyze-only", action="store_true")
    ap.add_argument("--analyze-n", type=int, default=ANALYZE_N)
    a = ap.parse_args()
    if not a.analyze_only:
        harvest(a.analyze_n)
    meta, ms = analyze()
    print(json.dumps({"universe": len(meta["universe"]), "analyzed": len(ms),
                      "archetypes": Counter(m["archetype"] for m in ms),
                      "http": meta.get("http")}, default=str))


if __name__ == "__main__":
    main()
