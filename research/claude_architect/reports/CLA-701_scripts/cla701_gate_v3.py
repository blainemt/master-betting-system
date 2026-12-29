"""CLA-701 gate v3: booster engine x live/sharp gate (CLA-643 v1 -> CLA-676 v2 -> v3).

Research prototype. NEVER EXECUTED in the CLA-701 runner (python3 needed approval);
every number in the CLA-701 report comes from the jq stages saved beside this file.
Stdlib only, Python 3.10+.

What v3 adds over CLA-676 `cla676_gate_v2.py` (fix ids refer to
`desk_check_cla676_port.md`):
  * every price / width test uses the SUBMIT-TIME quote only (fix D1)
  * G8 booster choice runs on the PRE-dedupe sibling list (fix D2), hysteresis in
    integer half-cents (fix D3), incumbent and forced-switch dmid recorded (D17, D18)
  * unit cap tested with the new stake included (fix D4)
  * fail-closed start: no reliable start -> HOLD H_NO_START; Kalshi status fallback (fix D5)
  * G4 holds every family when no ESPN event source (fix D6)
  * G3 input is family specific (fix D7); ML_YES is a team leg for G2/G3 (fix D8)
  * HoldTracker releases on ANCHOR/BOOSTER, first hold per key only (fixes D9, D10)
  * jq-style rounding (fix D13), robust UTC parsing (fix D14), None-safe ask (fix D15),
    width 0 ranked tightest (fix D16), WaveLock with per-game dollar exposure (fix D20),
    G1b evaluated at submit time with H_BAD_GAME_KEY (fix D21), zoneinfo PT (fix D22)
  * new: F_WIDE_ASK_TRAP (ask >= 96c with width > 20c; CLA-701 T2b: those legs hit 0.707
    against a 0.973 ask), anchor first-window / 08:00 reconfirmation fields (CLA-701 T1)

With today's feeds (no book `last_update`, no ESPN event stream) every team leg is
HOLD (H_NO_BOOK_STAMP) and every leg is HOLD (H_NO_STATUS_SOURCE). That is the
intended fail-closed state (D11). Replays of past data use `verdict_v1`,
`replay_path_leg`, `replay_cp` and `select_booster_game`, which mirror the jq stages.

p_leg is ALWAYS the submit-time Kalshi mid. No live, sharp, news, age or label input
ever moves it. Research only: this module places nothing and sends no RFQ.
"""
from __future__ import annotations

import datetime as _dt
import math
from dataclasses import dataclass, field
from typing import Any, Iterable
from zoneinfo import ZoneInfo

SCHEMA = "cla701.booster_engine.live.v3"
PT = ZoneInfo("America/Los_Angeles")  # fix D22

CORE_SPORTS = {"NBA", "NFL", "NHL", "NCAAF", "MLB", "NCAAB"}
LIVE_BLOCKED_SPORTS = {"NCAAB"}
PROT_MIN_ASK = 0.96
BOOSTER_MIN_ASK = 0.85
BOOSTER_MAX_ASK = 0.985
MAX_WIDTH_C = 4
WIDE_TRAP_C = 20
QUOTE_MAX_AGE_S = 60
BOOK_MAX_AGE_S = 600
BOOK_MAX_AGE_LAST_HOUR_S = 180
CACHE_PROXY_MAX_MIN = 20
NEWS_WINDOW_S = 1200
NEWS_MIN_MINUTES = 20
UNIT_CAP_DOLLARS = 10.00
HYSTERESIS_HALFCENTS = 2  # 1 cent
DABBLE_BOOK_MAX_AGE_S = 900
DABBLE_SLIP_LEGS = 16
G3_THRESH_PTS = {"NBA": 2.0, "NCAAF": 2.0, "NFL": 1.5, "NHL": 0.25, "MLB": 0.5}
# exact-match set; new YES-only series must be added by hand (desk check note)
YES_ONLY_SERIES: set[str] = set()

TEAM_FAMILIES = {"TAIL_TOTAL_NO", "TOTAL_YES_FLOOR", "ALT_SPREAD_NO", "ML_YES"}  # fix D8
G3_INPUT = {  # fix D7
    "TAIL_TOTAL_NO": "total",
    "TOTAL_YES_FLOOR": "total",
    "ALT_SPREAD_NO": "spread",
    "ML_YES": "spread",
}
RELEASE_VERDICTS = {"ANCHOR", "BOOSTER"}  # fix D9


# --------------------------------------------------------------------------- helpers
def jround(x: float) -> int:
    """jq `round`: half away from zero (fix D13)."""
    return int(math.copysign(math.floor(abs(x) + 0.5), x))


def parse_utc(s: Any) -> float | None:
    """ISO string -> epoch seconds; None on anything unparseable (fix D14)."""
    if not isinstance(s, str) or len(s) < 19:
        return None
    try:
        d = _dt.datetime.fromisoformat(s[:19]).replace(tzinfo=_dt.timezone.utc)
    except (ValueError, TypeError):
        return None
    return d.timestamp()


def cents(x: float) -> int:
    return jround(x * 100)


def halfcents(x: float) -> int:
    return jround(x * 200)


def width_class(ask: float | None, bid: float | None) -> str:
    """one_sided | le4c | 5_7c | 8_20c | gt20c, width = ask - bid in integer cents."""
    if ask is None or bid is None or bid <= 0:
        return "one_sided"
    w = cents(ask - bid)
    if w <= 4:
        return "le4c"
    if w <= 7:
        return "5_7c"
    if w <= 20:
        return "8_20c"
    return "gt20c"


def mid_of(ask: float | None, bid: float | None) -> float | None:
    if ask is None or bid is None or bid <= 0:
        return None
    return (ask + bid) / 2


def game_day_from_ticker(ticker: str) -> _dt.date | None:
    """`KXNBA...-26DEC20AAABBB-...` -> 2026-12-20 (fix D21: None -> H_BAD_GAME_KEY)."""
    try:
        tok = ticker.split("-")[1][:7]
        return _dt.datetime.strptime(tok, "%y%b%d").date()
    except (IndexError, ValueError, AttributeError):
        return None


def _as_date(d: Any) -> _dt.date:
    if isinstance(d, _dt.date):
        return d
    return _dt.date.fromisoformat(str(d)[:10])


def anchor_window(t: Any, game_day_pt: Any) -> str:
    """a_prior | b_gd_lt08 | c_08_12 | d_12_15 | e_15p (jq `win` in st_a).

    `t` as int/float is a PT-as-UTC epoch (CLA-675 paths convention: true epoch
    minus 28,800 s in December). `t` as a datetime is converted to Pacific time.
    """
    if isinstance(t, _dt.datetime):
        loc = t.astimezone(PT) if t.tzinfo else t
        qd, h = loc.date(), loc.hour
    else:
        qd = _dt.datetime.fromtimestamp(t, _dt.timezone.utc).date()
        h = int((t % 86400) // 3600)
    gd = _as_date(game_day_pt)
    if gd > qd:
        return "a_prior"
    if 8 > h:
        return "b_gd_lt08"
    if 12 > h:
        return "c_08_12"
    if 15 > h:
        return "d_12_15"
    return "e_15p"


def family(lt: str | None) -> str:
    if lt == "prot_yes_floor":
        return "PROT_YES"
    if lt in ("team_total_no", "tail_total_no", "game_total_no"):
        return "TAIL_TOTAL_NO"
    if lt == "team_total_yes":
        return "TOTAL_YES_FLOOR"
    if lt == "spread_no":
        return "ALT_SPREAD_NO"
    if lt == "moneyline_yes":
        return "ML_YES"
    return "OTHER"


# --------------------------------------------------------------------------- v1 parity
def verdict_v1(row: dict) -> dict:
    """Mirror of CLA-676 Stage V on a pool_panel row (keys lt, sp, a, bi, w, ph, lead, pr, inj)."""
    f = family(row.get("lt"))
    a, bi, w = row.get("a"), row.get("bi"), row.get("w")
    blk: list[str] = []
    if row.get("sp") == "NCAAB":
        blk.append("B_NCAAB")
    if f == "PROT_YES" and 0.96 > (a if a is not None else 0):
        blk.append("B_PROT_LT96")
    if f == "PROT_YES" and row.get("pr") is not True:
        blk.append("B_PROT_FLAG_FALSE")
    if row.get("ph") != "pregame":
        blk.append("B_LIVE")
    if row.get("lead") is not None and 0 > row["lead"]:
        blk.append("B_STARTED")
    inj = row.get("inj") or ""
    if "Out" in inj or "Doubtful" in inj:
        blk.append("B_OWN_STATUS")
    hld: list[str] = []
    if (1 if w is None or w is False else w) > 0.0401:
        hld.append("H_WIDE_GT4C")
    if a is None or bi is None or bi == 0:
        hld.append("H_NO_TWO_SIDED")
    if blk:
        v = "BLOCK"
    elif hld:
        v = "HOLD"
    elif f == "ALT_SPREAD_NO":
        v = "SHADOW"
    elif f == "TAIL_TOTAL_NO" and (a or 0) >= BOOSTER_MIN_ASK:  # fix D15
        v = "BOOSTER"
    elif f == "PROT_YES":
        v = "ANCHOR"
    else:
        v = "FILLER"
    mid = (a + bi) / 2 if a is not None and bi is not None else None
    return {"fam": f, "mid": mid, "blk": blk, "hld": hld, "v": v}


# --------------------------------------------------------------------------- v3 gate
@dataclass
class Quote:
    ask: float | None
    bid: float | None
    ts: float | None  # true epoch seconds of the submit-time orderbook read


@dataclass
class Ctx:
    now: float  # true epoch seconds
    commence_ts: float | None = None  # Odds API commence_time
    start_source: str | None = None
    start_utc: Any = None  # pool start_utc
    kalshi_status: str | None = None
    book_last_update: float | None = None
    sharp_age_min: float | None = None
    book_move_pts: dict = field(default_factory=dict)  # {"total": x, "spread": y} adverse-positive
    status_source: str | None = None  # "espn_event" | "pool_label" | None
    own_status_evt: str | None = None
    news_events: list = field(default_factory=list)  # [{"ts":..,"minutes":..,"status":"Out"}]
    goalies_confirmed: bool | None = None
    game_exposure_dollars: float = 0.0
    stake_dollars: float = 0.0


def _start_ts(leg: dict, ctx: Ctx) -> float | None:
    if ctx.commence_ts is not None:
        return ctx.commence_ts
    if leg.get("start_source") == "odds_api_commence" or ctx.start_source == "odds_api_commence":
        s = parse_utc(leg.get("start_utc") if ctx.start_utc is None else ctx.start_utc)
        if s is not None:
            return s
        return parse_utc(leg.get("sharp_commence_utc"))
    return None


def gate_leg_v3(leg: dict, q: Quote, ctx: Ctx) -> dict:
    """Gate one leg on the submit-time quote. Returns verdict, block, hold, flag, p_leg."""
    blk: list[str] = []
    hold: list[str] = []
    flag: list[str] = []
    fam = family(leg.get("leg_type"))
    sport = (leg.get("sport") or "").upper()
    side = (leg.get("side") or "yes").lower()
    ticker = leg.get("ticker") or ""

    # G0 compliance
    if sport not in CORE_SPORTS:
        blk.append("B_NON_CORE")
    if sport in LIVE_BLOCKED_SPORTS:
        blk.append("B_NCAAB")
    ask, bid = q.ask, q.bid  # fix D1: never the pool build's side_ask / side_bid
    if ask is None:
        hold.append("H_NO_SUBMIT_QUOTE")
    if fam == "PROT_YES":
        if leg.get("protected") is not True:
            blk.append("B_PROT_FLAG_FALSE")
        if 0.96 > (ask if ask is not None else 0):
            blk.append("B_PROT_LT96")
    if side == "no" and leg.get("series") in YES_ONLY_SERIES:
        blk.append("B_NO_ON_YES_ONLY")
    st = _start_ts(leg, ctx)
    status = (ctx.kalshi_status or leg.get("status") or "").lower()
    if status and status not in ("active", "open", "initialized"):
        blk.append("B_MARKET_NOT_OPEN")
    if st is None:
        hold.append("H_NO_START")  # fix D5: fail closed
        flag.append("F_START_UNRELIABLE")
    elif ctx.now >= st:
        blk.append("B_STARTED")
    if ctx.game_exposure_dollars + ctx.stake_dollars > UNIT_CAP_DOLLARS + 1e-9:  # fix D4
        blk.append("B_GAME_CAP_SWITCH_PLAYER")  # never a tighter rung
    pool_inj = leg.get("injury_status") or ""
    if "Out" in pool_inj or "Doubtful" in pool_inj:
        blk.append("B_OWN_STATUS")
        flag.append("F_LABEL_ONLY_STATUS")
    own = ctx.own_status_evt or ""
    if "Out" in own or "Doubtful" in own:
        blk.append("B_OWN_STATUS_EVT")

    # G1 quote hygiene
    wc = width_class(ask, bid)
    w_c = cents(ask - bid) if wc != "one_sided" else None
    if wc == "one_sided":
        hold.append("H_NO_TWO_SIDED")
    elif w_c > MAX_WIDTH_C:
        hold.append("H_WIDE_GT4C")
    if ask is not None and ask >= PROT_MIN_ASK and wc == "gt20c":
        flag.append("F_WIDE_ASK_TRAP")
    if q.ts is None or ctx.now - q.ts > QUOTE_MAX_AGE_S:
        hold.append("H_QUOTE_STALE")

    # G1b anchor build window, evaluated at submit time (fix D21)
    gd = game_day_from_ticker(ticker)
    aw = None
    if fam == "PROT_YES":
        if gd is None:
            hold.append("H_BAD_GAME_KEY")
        else:
            aw = anchor_window(_dt.datetime.fromtimestamp(ctx.now, _dt.timezone.utc), gd)
            if aw in ("a_prior", "b_gd_lt08"):
                hold.append("H_TOO_EARLY_FOR_ANCHOR")

    # G2 book stamp (fail closed) and G3 adverse book move
    if fam in TEAM_FAMILIES:
        if ctx.sharp_age_min is not None and ctx.sharp_age_min <= CACHE_PROXY_MAX_MIN:
            flag.append("F_CACHE_FRESH_PROXY")  # never a pass
        if ctx.book_last_update is None:
            hold.append("H_NO_BOOK_STAMP")
        else:
            cap = BOOK_MAX_AGE_LAST_HOUR_S if (st is not None and st - ctx.now <= 3600) else BOOK_MAX_AGE_S
            if ctx.now - ctx.book_last_update > cap:
                hold.append("H_BOOK_STALE")
            mv = ctx.book_move_pts.get(G3_INPUT[fam])
            thr = G3_THRESH_PTS.get(sport)
            if mv is not None and thr is not None and mv >= thr:
                hold.append("H_ADVERSE_BOOK_MOVE")

    # G4 news window: ESPN event stream only, every family (fix D6)
    news_open = False
    if ctx.status_source != "espn_event":
        hold.append("H_NO_STATUS_SOURCE")
    else:
        for ev in ctx.news_events:
            if (ev.get("status") == "Out" and (ev.get("minutes") or 0) >= NEWS_MIN_MINUTES
                    and 0 <= ctx.now - ev["ts"] <= NEWS_WINDOW_S
                    and (q.ts is None or q.ts < ev["ts"] + NEWS_WINDOW_S)):
                news_open = True
        if news_open:
            hold.append("H_NEWS_WINDOW")

    # G5 NHL goalies
    if sport == "NHL" and ctx.goalies_confirmed is not True:
        hold.append("H_GOALIE_UNCONFIRMED")

    if ask is not None and ask >= 0.99:
        flag.append("F_MAKER_RISK_99C")

    if blk:
        v = "BLOCK"
    elif hold:
        v = "HOLD"
    elif fam == "ALT_SPREAD_NO":
        v = "SHADOW"
    elif fam == "TAIL_TOTAL_NO" and BOOSTER_MIN_ASK <= (ask or 0) <= BOOSTER_MAX_ASK:
        v = "BOOSTER"
    elif fam == "PROT_YES":
        v = "ANCHOR"
    else:
        v = "FILLER"
    m = mid_of(ask, bid)
    return {"verdict": v, "block": blk, "hold": hold, "flag": flag, "family": fam,
            "sport": sport, "mid": m, "p_leg": m, "w_c": w_c, "w_class": wc,
            "anchor_window": aw, "news_open": news_open, "start_ts": st,
            "live_started_submit": (st is not None and ctx.now >= st)}


# --------------------------------------------------------------------------- G8 booster choice
def _sib_key(s: dict) -> str:
    return f"{s['ticker']}:{s.get('side', 'no')}"


def booster_eligible(s: dict) -> bool:
    a, b = s.get("ask"), s.get("bid")
    if a is None or b is None or b <= 0:
        return False
    return BOOSTER_MIN_ASK <= a <= BOOSTER_MAX_ASK and cents(a - b) <= MAX_WIDTH_C


def choose_booster(siblings: Iterable[dict], incumbent: dict | str | None, rule: str = "hyst1c") -> dict:
    """G8 on the PRE-dedupe same-game sibling list (fix D2).

    siblings: [{ticker, side, ask, bid}], all tail/team/game-total NO rungs of ONE game.
    incumbent: key "TICKER:side" or a dict {key, mid} carrying its last known mid (fix D18).
    rule: maxmid | maxask_prod | hyst1c | lock.
    """
    el = [dict(s, key=_sib_key(s), mid=mid_of(s["ask"], s["bid"]), w_c=cents(s["ask"] - s["bid"]))
          for s in siblings if booster_eligible(s)]
    inc_key = incumbent.get("key") if isinstance(incumbent, dict) else incumbent
    inc_mid_known = incumbent.get("mid") if isinstance(incumbent, dict) else None
    if not el:
        return {"chosen": None, "incumbent": inc_key, "switch": inc_key is not None,
                "switch_halfcents": None, "rule": rule, "n_eligible": 0, "flag": []}
    by_mid = sorted(el, key=lambda s: (-halfcents(s["mid"]), s["w_c"], s["key"]))  # fix D16: w_c 0 is tightest
    best = by_mid[0]
    inc = next((s for s in el if s["key"] == inc_key), None)
    if rule == "maxmid":
        ch = best
    elif rule == "maxask_prod":  # production fast_parlay_placer.dedupe_conflicts: (-ask, ticker)
        ch = sorted(el, key=lambda s: (-s["ask"], str(s["ticker"])))[0]
    elif rule == "lock":
        ch = inc if inc is not None else best
    elif rule == "hyst1c":
        if inc is not None and halfcents(best["mid"]) - halfcents(inc["mid"]) < HYSTERESIS_HALFCENTS:  # fix D3
            ch = inc
        else:
            ch = best
    else:
        raise ValueError(f"unknown rule {rule}")
    ref_mid = inc["mid"] if inc is not None else inc_mid_known
    sw = inc_key is not None and ch["key"] != inc_key
    return {"chosen": ch["key"], "chosen_mid": ch["mid"], "incumbent": inc_key,  # fix D17
            "switch": sw,
            "switch_halfcents": (halfcents(ch["mid"]) - halfcents(ref_mid)) if (sw and ref_mid is not None) else (0 if not sw and inc_key else None),
            "rule": rule, "n_eligible": len(el), "siblings": [s["key"] for s in el],
            "flag": ["F_DEDUPE_SWITCH"] if sw else []}  # fix D19


class WaveLock:
    """Booster id fixed per game at wave start; exposure counted per game_key in dollars (fix D20).

    The lock persists across later waves of the same slate, so a game's tail risk never
    sits on two sibling tickers. Per-wave per-game cap: $10.00. At the cap the caller must
    switch to another game or player, never a tighter rung of the same game.
    """

    def __init__(self, cap_dollars: float = UNIT_CAP_DOLLARS):
        self.cap = cap_dollars
        self.locked: dict[str, str] = {}
        self.exposure: dict[tuple[str, str], float] = {}
        self.total_by_game: dict[str, float] = {}
        self.unlocks: list[dict] = []

    def lock_wave(self, wave_id: str, choices: dict[str, str]) -> None:
        for gk, key in choices.items():
            self.locked.setdefault(gk, key)
            self.exposure.setdefault((wave_id, gk), 0.0)

    def unlock(self, game_key: str, reason: str) -> None:
        """Only when the locked leg fails a gate (BLOCK); recorded for the audit."""
        if game_key in self.locked:
            self.unlocks.append({"game_key": game_key, "key": self.locked.pop(game_key), "reason": reason})

    def propose(self, wave_id: str, game_key: str, key: str, stake_dollars: float) -> tuple[bool, str]:
        lk = self.locked.get(game_key)
        if lk is not None and lk != key:
            return False, "R_LOCKED_OTHER_RUNG"
        cur = self.exposure.get((wave_id, game_key), 0.0)
        if cur + stake_dollars > self.cap + 1e-9:
            return False, "R_GAME_CAP_SWITCH_GAME"
        self.locked.setdefault(game_key, key)
        self.exposure[(wave_id, game_key)] = cur + stake_dollars
        self.total_by_game[game_key] = self.total_by_game.get(game_key, 0.0) + stake_dollars
        return True, "OK"

    def game_exposure(self, wave_id: str, game_key: str) -> float:
        return self.exposure.get((wave_id, game_key), 0.0)


class HoldTracker:
    """F3 hold -> release pairs, first HOLD per key only (fixes D9, D10)."""

    def __init__(self):
        self.open: dict[str, dict] = {}
        self.done: dict[str, dict] = {}

    def observe(self, key: str, ts: float, verdict: str, mid: float | None, started: bool = False) -> str:
        if key in self.done:
            return self.done[key]["state"]
        if key in self.open:
            h = self.open[key]
            if verdict in RELEASE_VERDICTS:
                h.update(state="released", release_ts=ts, release_mid=mid,
                         hold_wait_min=jround((ts - h["hold_start_ts"]) / 60),
                         release_dmid=(mid - h["hold_mid"]) if (mid is not None and h["hold_mid"] is not None) else None)
                self.done[key] = self.open.pop(key)
            elif started or verdict == "BLOCK":
                h.update(state="expired", release_ts=None)
                self.done[key] = self.open.pop(key)
            return h["state"]
        if verdict == "HOLD":
            self.open[key] = {"state": "held", "hold_start_ts": ts, "hold_mid": mid,
                              "release_ts": None, "release_mid": None}
            return "held"
        return "none"

    def state(self, key: str) -> dict:
        return self.done.get(key) or self.open.get(key) or {"state": "none"}


# --------------------------------------------------------------------------- replay parity (jq stages)
def _el_q(x: dict) -> bool:
    return x["a"] >= 0.96 and x["w"] is not None and 0.0401 >= x["w"]


def replay_path_leg(r: dict) -> dict | None:
    """Python mirror of st_a_anchor_paths.jq on one CLA-675 paths row (None = filtered)."""
    if not (r["d"] < "2026-12-27" and r["l"].endswith(":yes") and r["s"] in ("nba", "nhl")
            and r["mk"].startswith("player")):
        return None
    tip = r["tip"]
    Q = []
    for e in r["q"]:
        t, a, b = e[0], e[1], e[2]
        if not (tip > t and a is not None):
            continue
        two = b is not None and b > 0
        Q.append({"t": t, "a": a, "b": b, "w": (a - b) if two else None,
                  "m": ((a + b) / 2) if two else a,
                  "win": anchor_window(t, _dt.datetime.fromtimestamp(tip, _dt.timezone.utc).date()),
                  "ld": jround((tip - t) / 60)})
    if not Q:
        return None
    fe = next((i for i, x in enumerate(Q) if _el_q(x)), None)
    fc = next((i for i, x in enumerate(Q) if x["a"] >= 0.96), None)
    z = Q[-1]
    rl = None
    if fc is not None and not _el_q(Q[fc]):
        rl = next((i for i in range(fc, len(Q)) if _el_q(Q[i])), None)
    late = ("c_08_12", "d_12_15", "e_15p")
    e08 = [x for x in Q if _el_q(x) and x["win"] in late]
    g = lambda i, k: Q[i][k] if i is not None else None  # noqa: E731
    return {"l": r["l"], "s": r["s"], "mk": r["mk"], "g": r["g"], "pl": r.get("pl"), "d": r["d"], "y": r["y"],
            "nq": len(Q), "any_elig": fe is not None, "fe_win": g(fe, "win"), "fe_mid": g(fe, "m"),
            "fe_a": g(fe, "a"), "fe_ld": g(fe, "ld"),
            "wins_elig": sorted({x["win"] for x in Q if _el_q(x)}),
            "last_mid": z["m"], "last_a": z["a"], "last_w": z["w"], "last_ld": z["ld"], "last_elig": _el_q(z),
            "has_cand": fc is not None, "fc_win": g(fc, "win"), "fc_mid": g(fc, "m"), "fc_a": g(fc, "a"),
            "fc_w": g(fc, "w"), "held": fc is not None and not _el_q(Q[fc]), "released": rl is not None,
            "rel_mid": g(rl, "m"),
            "rel_wait": jround((Q[rl]["t"] - Q[fc]["t"]) / 60) if rl is not None else None,
            "rel_ld": g(rl, "ld"), "elig_08p": len(e08) > 0,
            "mid_08p_first": e08[0]["m"] if e08 else None}


def _snap(r: dict, ld: int) -> dict | None:
    xs = [e for e in r["q"] if e[1] is not None and (r["tip"] - ld * 60) >= e[0]]
    if not xs:
        return None
    x = xs[-1]
    two = x[2] is not None and x[2] > 0
    return {"a": x[1], "b": x[2], "w": (x[1] - x[2]) if two else None,
            "m": ((x[1] + x[2]) / 2) if two else None, "ld": jround((r["tip"] - x[0]) / 60)}


def replay_cp(r: dict) -> dict | None:
    """Python mirror of st_c_ncaab_no_cp.jq (NCAAB lab only; NCAAB stays blocked live)."""
    if not (r["s"] == "ncaab" and r["mk"] == "total" and r["l"].endswith(":no") and r["d"] < "2026-12-27"):
        return None
    return {"l": r["l"], "g": r["g"], "d": r["d"], "y": r["y"],
            "k": float(r["l"].split(":")[0].split("-")[-1]),
            "c360": _snap(r, 360), "c180": _snap(r, 180), "c060": _snap(r, 60), "last": _snap(r, 0)}


def _el_cp(rows: list[dict], c: str) -> list[dict]:
    return [x for x in rows if x[c] is not None and x[c]["m"] is not None and x[c]["a"] >= 0.85
            and 0.985 >= x[c]["a"] and x[c]["w"] is not None and 0.0401 >= x[c]["w"]]


def select_booster_game(cp_rows: list[dict]) -> list[dict]:
    """Python mirror of st_c_g8_games.jq (float semantics kept for parity).

    The jq hysteresis `inc + 0.0099 > max` equals `halfcents(max) - halfcents(inc) < 2`
    for half-cent mids, so choose_booster(rule="hyst1c") gives the same pick.
    """
    out = []
    games: dict[str, list[dict]] = {}
    for r in cp_rows:  # stable, then sorted by game id as jq group_by
        games.setdefault(r["g"], []).append(r)
    o = lambda x: {"l": x["l"], "y": x["y"], "m": x["last"]["m"], "k": x["k"]}  # noqa: E731
    for gid in sorted(games):
        G = games[gid]
        EL = _el_cp(G, "last")
        if not EL:
            continue
        mx = sorted(EL, key=lambda x: (-x["last"]["m"], x["last"]["w"], x["l"]))[0]
        mn = sorted(EL, key=lambda x: (x["last"]["m"], x["l"]))[0]
        tf = sorted(EL, key=lambda x: x["l"])[0]
        E1 = _el_cp(G, "c180")
        inc = sorted(E1, key=lambda x: (-x["c180"]["m"], x["c180"]["w"], x["l"]))[0] if E1 else None
        incL = next((x for x in EL if x["l"] == inc["l"]), None) if inc is not None else None
        lock = incL if incL is not None else mx
        hy = incL if (incL is not None and incL["last"]["m"] + 0.0099 > mx["last"]["m"]) else mx
        out.append({"g": G[0]["g"], "d": G[0]["d"], "nel": len(EL), "has_inc": inc is not None,
                    "inc_ok": incL is not None, "mx": o(mx), "mn": o(mn), "tf": o(tf), "lock": o(lock),
                    "hy": o(hy), "others": [o(x) for x in EL if x["l"] != mx["l"]]})
    return out


# --------------------------------------------------------------------------- Dabble
def power_devig(dec_a: float, dec_b: float) -> float:
    """Power devig of a two-way book price; returns the fair probability of side a."""
    pa, pb = 1 / dec_a, 1 / dec_b
    lo, hi = 0.1, 10.0  # k < 1 covers an underround book
    for _ in range(100):
        k = (lo + hi) / 2
        if pa ** k + pb ** k > 1:
            lo = k
        else:
            hi = k
    k = (lo + hi) / 2
    return pa ** k


def dabble_leg_ok(leg: dict, now: float) -> tuple[bool, float | None, str]:
    """Dabble leg: book rung price stamped <= 15 min; probability = power-devig book price.

    Never the pool's derived sharp_p (moves on 12-40% of 15-min pairs without the market).
    """
    if (leg.get("sport") or "").upper() not in CORE_SPORTS - LIVE_BLOCKED_SPORTS:
        return False, None, "R_SPORT"
    blu = leg.get("book_last_update")
    if blu is None:
        return False, None, "R_NO_BOOK_STAMP"
    if now - blu > DABBLE_BOOK_MAX_AGE_S:
        return False, None, "R_BOOK_STALE"
    da, db = leg.get("book_dec_side"), leg.get("book_dec_other")
    if not da or not db or da <= 1 or db <= 1:
        return False, None, "R_NO_BOOK_PRICE"
    return True, power_devig(da, db), "OK"


def dabble_slip_ok(legs: list[dict], now: float, nhl_goalie_report_seen: bool = True) -> tuple[bool, str]:
    if len(legs) != DABBLE_SLIP_LEGS:
        return False, "R_NOT_16_LEGS"
    keys = {(l.get("ticker"), l.get("side")) for l in legs}
    if len(keys) != len(legs):
        return False, "R_DUPLICATE_LEG"
    if any((l.get("sport") or "").upper() == "NHL" for l in legs) and not nhl_goalie_report_seen:
        return False, "R_WAIT_NHL_GOALIE_REPORT"
    for l in legs:
        ok, _, why = dabble_leg_ok(l, now)
        if not ok:
            return False, why
    return True, "OK"


# --------------------------------------------------------------------------- shadow row
SHADOW_FIELDS = [
    "schema", "ts", "build_id", "wave_id", "ticker", "side", "sport", "family", "game_key",
    "q_submit_ask", "q_submit_bid", "q_submit_w_c", "q_submit_ts", "q_age_s", "w_class", "mid", "p_leg",
    "anchor_window", "anchor_first_window", "anchor_reconfirmed_08p", "start_source", "start_reliable",
    "live_started_submit", "status_source", "news_open", "book_last_update", "sharp_age_min",
    "booster_siblings", "booster_rule", "booster_chosen", "booster_incumbent", "switch_halfcents",
    "game_exposure_dollars", "game_tickers_in_wave", "hold_state", "hold_start_ts", "release_ts",
    "release_mid", "verdict", "block", "hold", "flag", "dabble_eligible", "dabble_p", "outcome", "graded_ts",
]


def shadow_row_v3(leg: dict, q: Quote, ctx: Ctx, g: dict, *, build_id: str | None = None,
                  wave_id: str | None = None, g8: dict | None = None, hold_state: dict | None = None,
                  anchor_first_window: str | None = None, anchor_reconfirmed_08p: bool | None = None,
                  game_tickers_in_wave: list | None = None, dabble: tuple | None = None) -> dict:
    g8 = g8 or {}
    hs = hold_state or {"state": "none"}
    row = {
        "schema": SCHEMA, "ts": ctx.now, "build_id": build_id, "wave_id": wave_id,
        "ticker": leg.get("ticker"), "side": leg.get("side"), "sport": g["sport"], "family": g["family"],
        "game_key": leg.get("game_key"), "q_submit_ask": q.ask, "q_submit_bid": q.bid,
        "q_submit_w_c": g["w_c"], "q_submit_ts": q.ts,
        "q_age_s": (ctx.now - q.ts) if q.ts is not None else None, "w_class": g["w_class"],
        "mid": g["mid"], "p_leg": g["p_leg"], "anchor_window": g["anchor_window"],
        "anchor_first_window": anchor_first_window, "anchor_reconfirmed_08p": anchor_reconfirmed_08p,
        "start_source": leg.get("start_source") or ctx.start_source,
        "start_reliable": g["start_ts"] is not None, "live_started_submit": g["live_started_submit"],
        "status_source": ctx.status_source, "news_open": g["news_open"],
        "book_last_update": ctx.book_last_update, "sharp_age_min": ctx.sharp_age_min,
        "booster_siblings": g8.get("siblings"), "booster_rule": g8.get("rule"),
        "booster_chosen": g8.get("chosen"), "booster_incumbent": g8.get("incumbent"),
        "switch_halfcents": g8.get("switch_halfcents"),
        "game_exposure_dollars": round(ctx.game_exposure_dollars, 2),
        "game_tickers_in_wave": game_tickers_in_wave, "hold_state": hs.get("state"),
        "hold_start_ts": hs.get("hold_start_ts"), "release_ts": hs.get("release_ts"),
        "release_mid": hs.get("release_mid"), "verdict": g["verdict"], "block": list(g["block"]),
        "hold": list(g["hold"]), "flag": list(g["flag"]) + list(g8.get("flag", [])),
        "dabble_eligible": dabble[0] if dabble else None, "dabble_p": dabble[1] if dabble else None,
        "outcome": None, "graded_ts": None,  # post-mortem job only, holdout-allowed dates only
    }
    assert list(row) == SHADOW_FIELDS
    return row
