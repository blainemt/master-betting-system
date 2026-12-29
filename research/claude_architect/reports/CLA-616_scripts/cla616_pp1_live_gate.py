"""CLA-616 prototype: PP1 time-on-ice share x live/sharp-market gate (NHL, catalog NHL-04).

RESEARCH / SHADOW ONLY. Pure functions, no network, no orders, no database.
Nothing here raises a leg probability: p_leg is always the last fresh Kalshi mid.

Inputs per leg (dict):
  sport, series, ticker, side ('yes'/'no'), stat ('points'|'goals'|'assists'), rung k (int),
  team, game_id, player_id, slate_date
  pp: {"cls": PP1|PP2|noPP|unknown, "sh10": float, "rk5": int, "na": int, "unit_key": str|None,
       "role_change": up|down|none|None}          # CLA-242 as-of features (strictly before slate date)
  quote: {"bid", "ask", "t_last" (unix s), "mid_t6" (mid at T-6h or None), "mid_first"}
  books: {"snap_utc", "book_last_update_utc", "total_open_eff", "total_now_eff",
          "home_p_open", "home_p_now", "is_home"} or None         # Odds API 5M feed
  news: {"goalies_confirmed": bool, "unit_change_utc": unix|None, "scratch_utc": unix|None,
         "mates_out": int|None}
  live: {"checkpoint": 1|2, "pts_so_far": int, "team_margin": int, "team_ppo_so_far": int,
         "carry_sec": int} or None                                  # research only; cash-out stays OFF
"""
import math

SCHEMA = "cla616.nhl04.live.v1"
CORE6 = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}
LIVE_EXCLUDED = {"ncaab"}           # no NCAAB legs on live tickets (standing order)
PP1_SHARE, PP2_SHARE, MIN_PRIOR = 0.45, 0.15, 3   # CLA-242 pp_class constants (pp1_toi_share.py:37,394-399)
WIDE = 0.05                         # CLA-125 width veto
STALE_QUOTE_MIN = 360               # re-quote if last quote older than 6 h
NEWS_SLACK_MIN = 20                 # CLA-114: Kalshi re-prices 10-20 min after news
ODDS_MAX_AGE_MIN = 10               # 5M feed: two missed pulls -> stale
BOOK_MAX_AGE_MIN = 15               # book_last_update older than this -> stale
DK_TOTAL_UP = 0.10                  # effective-total move (goals) open -> now
KALSHI_FLAT = 0.02
UNIT_CAP_PER_SLIP = 2               # max legs from one PP1 unit per Dabble slip (CLA-242 phi 0.18)


def pp_class(sh10, rk5, na):
    if na is None or na < MIN_PRIOR or sh10 is None:
        return "unknown"
    if rk5 is not None and rk5 <= 5 and sh10 >= PP1_SHARE:
        return "PP1"
    return "PP2" if sh10 >= PP2_SHARE else "noPP"


def pois_lt(lam, need):
    return sum(math.exp(-lam) * lam ** i / math.factorial(i) for i in range(max(need, 0)))


def lam_from_no(p_no, k):
    """Poisson rate with P(X >= k) = 1 - p_no (bisection, 60 steps)."""
    tgt = 1 - p_no
    lo, hi = 1e-6, 10.0
    for _ in range(60):
        m = (lo + hi) / 2
        if 1 - pois_lt(m, k) < tgt:
            lo = m
        else:
            hi = m
    return (lo + hi) / 2


def live_reprice_no(p_no_pre, k, pts_so_far, checkpoint):
    """Intermission re-price of a NO ceiling (points < k). Calibrated in CLA-616 sec. 6:
    P1 86.1 hit vs 85.5 rated (1,691 open legs), P2 91.3 vs 91.2 (1,594)."""
    need = k - pts_so_far
    if need <= 0:
        return 0.0
    rem = {1: 2 / 3.0, 2: 1 / 3.0}[checkpoint]
    return pois_lt(lam_from_no(p_no_pre, k) * rem, need)


def evaluate(leg, now_utc):
    flags, notes = [], []
    q = leg.get("quote") or {}
    bid, ask = q.get("bid"), q.get("ask")
    mid = (bid + ask) / 2 if bid is not None and ask is not None else None
    pp = leg.get("pp") or {}
    cls = pp.get("cls") or pp_class(pp.get("sh10"), pp.get("rk5"), pp.get("na"))
    sport = (leg.get("sport") or "").lower()
    series = leg.get("series") or ""
    side = leg.get("side")
    verdict = "PASS"

    def hard(v, f):
        nonlocal verdict
        order = {"PASS": 0, "REQUOTE": 1, "HOLD": 2, "SHADOW_ONLY": 3, "VETO": 4}
        flags.append(f)
        if order[v] > order[verdict]:
            verdict = v

    # G0 standing orders
    if sport not in CORE6:
        hard("VETO", "NOT_CORE6")
    if sport in LIVE_EXCLUDED:
        hard("VETO", "NCAAB_LIVE_EXCLUDED")
    is_player = leg.get("stat") in ("points", "goals", "assists", "sog")
    if is_player and side == "yes" and not series.endswith("PROT"):
        hard("VETO", "YES_PROP_NOT_PROT")          # NHL has no *PROT series (CLA-432) -> always vetoed on Kalshi
    if is_player and side == "no":
        hard("SHADOW_ONLY", "PLAYER_NO_CEILING")   # never on a Kalshi ticket; Dabble Less candidate only
    # G1 book quality
    if bid is None or bid <= 0:
        hard("VETO", "EMPTY_BOOK")
    elif ask - bid > WIDE + 1e-9:
        hard("VETO", "WIDE_QUOTE")
    age_min = (now_utc - q["t_last"]) / 60.0 if q.get("t_last") else None
    if age_min is None or age_min > STALE_QUOTE_MIN:
        hard("REQUOTE", "STALE_QUOTE")
    # G2 news (procedural)
    news = leg.get("news") or {}
    if sport == "nhl" and not news.get("goalies_confirmed", False):
        hard("HOLD", "GOALIES_NOT_CONFIRMED")      # BP-85: T-90 and both goalies CONFIRMED
    for key in ("unit_change_utc", "scratch_utc"):
        ts = news.get(key)
        if ts is not None and q.get("t_last") is not None and ts >= q["t_last"] - NEWS_SLACK_MIN * 60:
            hard("REQUOTE", "NEWS_AFTER_QUOTE_" + key.split("_")[0].upper())
    if news.get("mates_out"):
        notes.append("PP1_MATE_OUT")               # no p shift: walk-forward sign flip (sec. 4)
    # G3 sharp steam from the Odds API 5M feed (notes only)
    bk = leg.get("books")
    move_t6 = None
    if mid is not None:
        ref = q.get("mid_t6") if q.get("mid_t6") is not None else q.get("mid_first")
        move_t6 = mid - ref if ref is not None else None
    dk_total_move = dk_team_move = None
    if bk:
        snap_age = (now_utc - bk["snap_utc"]) / 60.0
        book_age = (now_utc - bk["book_last_update_utc"]) / 60.0 if bk.get("book_last_update_utc") else None
        if snap_age > ODDS_MAX_AGE_MIN or (book_age is not None and book_age > BOOK_MAX_AGE_MIN):
            notes.append("ODDS_FEED_STALE")
        else:
            dk_total_move = bk["total_now_eff"] - bk["total_open_eff"]
            hp = bk["home_p_now"] - bk["home_p_open"]
            dk_team_move = hp if bk.get("is_home") else -hp
            if cls == "PP1" and side == "no" and dk_total_move >= DK_TOTAL_UP and (move_t6 is None or abs(move_t6) < KALSHI_FLAT):
                notes.append("DK_TOTAL_UP_KALSHI_FLAT_PP1_NO")   # shadow lead (sec. 3), WF untestable
    # G4 exposure
    if cls == "PP1" and pp.get("unit_key"):
        notes.append("EXPOSURE_GROUP")
    # G5 live (research only)
    lv = leg.get("live")
    p_live = None
    if lv and side == "no" and leg.get("stat") == "points" and mid is not None:
        p_live = live_reprice_no(mid, leg["k"], lv["pts_so_far"], lv["checkpoint"])
        if lv.get("carry_sec", 0) > 0 and cls == "PP1":
            notes.append("PP_CARRY_INTO_P3")
        if lv.get("team_margin") == -1 and lv["checkpoint"] == 2 and cls == "PP1":
            notes.append("PP1_TRAIL1_P2")          # dead in walk-forward; post-mortem tag only
    return {
        "schema": SCHEMA, "eval_utc": now_utc, "ticker": leg.get("ticker"), "side": side, "k": leg.get("k"),
        "stat": leg.get("stat"), "team": leg.get("team"), "game_id": leg.get("game_id"), "player_id": leg.get("player_id"),
        "pp_class": cls, "pp_share_l10": pp.get("sh10"), "pp_rank5": pp.get("rk5"), "pp_role_change": pp.get("role_change"),
        "exposure_group": ("nhl:pp1:%s:%s" % (leg.get("slate_date"), leg.get("team"))) if cls == "PP1" else None,
        "pp1_unit_key": pp.get("unit_key"),
        "p_book": mid, "bid": bid, "ask": ask, "width": (ask - bid) if mid is not None else None,
        "quote_age_min": age_min, "move_t6": move_t6,
        "dk_total_move": dk_total_move, "dk_team_prob_move": dk_team_move,
        "mates_out": news.get("mates_out"), "p_live": p_live,
        "verdict": verdict, "flags": flags, "notes": notes,
        "p_leg": mid,   # never shifted
    }


def slip_unit_lint(rows, cap=UNIT_CAP_PER_SLIP):
    """Dabble slip lint: returns unit keys over the cap (switch player, never tighten a rung)."""
    cnt = {}
    for r in rows:
        u = r.get("pp1_unit_key")
        if r.get("pp_class") == "PP1" and u:
            cnt[u] = cnt.get(u, 0) + 1
    return sorted(u for u, n in cnt.items() if n > cap)
