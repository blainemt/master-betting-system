#!/usr/bin/env python3
"""CLA-798 bet-check shadow prototype (research only).

Turns the anomalies found by the 10 AM PT bet check of 2026-12-28 into
pre-bet features that the parlay builder, the Dabble 16-leg builder and the
pre-bet audit can read from one JSONL shadow file.

Read-only. Reads only JSONL/JSON files given on the command line
(default: data/real_kalshi_combos.jsonl `combo_fill` rows). It never opens a
database, never calls Kalshi, Dabble or the Odds API, and never places,
sells or quotes anything. Output is shadow only: nothing reads it live until
Blaine approves a promotion.

Usage:
  python3 bet_check_shadow.py --combos data/real_kalshi_combos.jsonl \
      --slate 2026-12-28 --haircuts class_haircuts_fit_dec01_26.json \
      --out shadow_2026-12-28.jsonl
  python3 bet_check_shadow.py --self-test
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
import unittest
from collections import defaultdict
from datetime import datetime, timedelta, timezone

SCHEMA_VERSION = "cla798.v1"

# ---------------------------------------------------------------- thresholds
PROT_YES_SAFE_ASK = 0.96      # *PROT YES at or above this ask hit 85/85 (Dec 21-26)
PROT_YES_VETO_ASK = 0.80      # *PROT YES under this ask: 62.2% hit vs 74.7% ask (n=45, 8 games, 36 on Dec 21)
START_GUARD_MIN = 15          # pool start clock was 10 min late on OKC@HOU (Dec 27)
EFF_WARN = 0.75               # fill multiple x ask product; EV ceiling -25%
EFF_BLOCK = 0.50              # EV ceiling -50%
KILL_LEG_ASK = 0.80           # a shared leg this weak is a wave-level single point of failure
KILL_LEG_WAVE_SHARE = 0.50    # ... when it sits on at least half the wave stake
P_CLIP = (0.01, 0.995)
DABBLE_LEGS = 16

# Walk-forward class haircuts (hit minus ask, shrunk with k=50), fit on unique
# graded legs Dec 1-26, 2026. Dec 27+ results are sealed and were not used.
DEFAULT_HAIRCUTS = {
    "GAME_NO": 0.0124,
    "GAME_YES": -0.0001,
    "NCAAB": -0.0275,
    "PLAYER_NO_CEIL": 0.0058,
    "PROT_YES_96UP": 0.0151,
    "PROT_YES_SUB96": -0.0559,
    "UNPROT_YES_PLAYER": -0.0028,
}

GAME_SERIES_RE = re.compile(r"GAME|SPREAD|TOTAL|WINNER|1H|2H")
NCAAB_SERIES_RE = re.compile(r"NCAAMB|NCAAB|CBB")
CORE_SPORTS = {"NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"}


# ------------------------------------------------------------------ helpers
PST = timezone(timedelta(hours=-8))   # December slates: Pacific Standard Time


def parse_ts(s: str | None, naive_tz: timezone = timezone.utc) -> datetime | None:
    """Parse '2026-12-28T06:43:10-08:00', '...+00:00', '...Z' or minute-only forms.

    Some combo_fill rows carry `ts_pt` with no offset (e.g. '2026-12-27T12:21:02.242905');
    pass naive_tz=PST for `ts_pt` so those are read as Pacific, not UTC.
    """
    if not s:
        return None
    s = s.strip().replace("Z", "+00:00")
    for fmt in ("%Y-%m-%dT%H:%M:%S.%f%z", "%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M%z"):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            continue
    try:
        d = datetime.fromisoformat(s)
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=naive_tz)


def series_of(ticker: str) -> str:
    return (ticker or "").split("-")[0].upper()


def game_of(ticker: str) -> str:
    parts = (ticker or "").split("-")
    return parts[1] if len(parts) > 1 else ""


def leg_side(leg: dict) -> str:
    return (leg.get("side") or "yes").lower()


def leg_ask(leg: dict) -> float | None:
    a = leg.get("side_ask")
    if a is None:
        a = leg.get("ask")
    return float(a) if a is not None else None


def classify_leg(leg: dict) -> str:
    """Leg class used by the haircut table and the standing-order lint."""
    ser = series_of(leg.get("ticker", ""))
    side = leg_side(leg)
    ask = leg_ask(leg)
    if NCAAB_SERIES_RE.search(ser) or (leg.get("sport") or "").upper() in ("NCAAB", "CBB"):
        return "NCAAB"
    if GAME_SERIES_RE.search(ser):
        return "GAME_YES" if side == "yes" else "GAME_NO"
    if side == "no":
        return "PLAYER_NO_CEIL"
    if "PROT" in ser:
        return "PROT_YES_96UP" if (ask is not None and ask >= PROT_YES_SAFE_ASK) else "PROT_YES_SUB96"
    return "UNPROT_YES_PLAYER"


def calibrated_p(ask: float, cls: str, haircuts: dict) -> float:
    lo, hi = P_CLIP
    return min(hi, max(lo, ask + float(haircuts.get(cls, 0.0))))


def wave_of(tag: str) -> str:
    return re.sub(r"_[0-9]+X$", "", tag or "")


# ---------------------------------------------------------------- leg level
def leg_features(leg: dict, fill_ts: datetime | None, haircuts: dict) -> dict:
    cls = classify_leg(leg)
    ask = leg_ask(leg)
    start = parse_ts(leg.get("start_utc"))
    lead = None
    if start is not None and fill_ts is not None:
        lead = math.floor((start - fill_ts).total_seconds() / 60.0)
    flags = []
    if ask is None:
        flags.append("MISSING_ASK")
    if cls == "PROT_YES_SUB96":
        flags.append("PROT_YES_SUB96")
        if ask is not None and ask < PROT_YES_VETO_ASK:
            # warning, not a veto: 36 of the 45 graded sub-80c legs come from Dec 21 alone
            flags.append("PROT_YES_SUB80")
    if cls == "UNPROT_YES_PLAYER":
        flags.append("UNPROT_YES_PLAYER_VETO")      # standing order: *PROT on every YES prop
    if cls == "PLAYER_NO_CEIL":
        flags.append("PLAYER_NO_CEIL_VETO")         # standing order: no player NO ceiling traps
    if cls == "NCAAB":
        flags.append("NCAAB_VETO")                  # standing order: no NCAAB on live tickets
    if lead is not None and lead < 0:
        flags.append("STARTED_BEFORE_FILL")
    elif lead is not None and lead < START_GUARD_MIN:
        flags.append("START_GUARD")
    if (leg.get("phase") or "pregame") != "pregame":
        flags.append("NOT_PREGAME")
    p = calibrated_p(ask, cls, haircuts) if ask is not None else None
    return {
        "record": "leg",
        "ticker": leg.get("ticker"),
        "side": leg_side(leg),
        "game_key": leg.get("game_key") or game_of(leg.get("ticker", "")),
        "player": leg.get("player"),
        "cls": cls,
        "ask": ask,
        "cal_p": None if p is None else round(p, 4),
        "lead_min": lead,
        "flags": flags,
        "veto": any(f.endswith("_VETO") or f == "STARTED_BEFORE_FILL" for f in flags),
    }


# ------------------------------------------------------------- ticket level
def ticket_features(fill: dict, haircuts: dict) -> dict:
    ts = parse_ts(fill.get("ts_pt"), naive_tz=PST)
    legs =[leg_features(l, ts, haircuts) for l in (fill.get("legs") or [])]
    stake = fill.get("stake")
    payout = fill.get("payout")
    fm = (payout / stake) if (stake and payout) else None
    priced = [l for l in legs if l["ask"] is not None]
    complete = bool(legs) and len(priced) == len(legs)
    ask_joint = math.exp(sum(math.log(l["ask"]) for l in priced)) if complete else None
    cal_joint = math.exp(sum(math.log(l["cal_p"]) for l in priced)) if complete else None
    eff = fm * ask_joint if (fm and ask_joint) else None
    flag_counts: dict[str, int] = defaultdict(int)
    for l in legs:
        for f in l["flags"]:
            flag_counts[f] += 1
    gov = []
    if fill.get("prebet_audit_verdict") == "BLOCK" and fill.get("decision", "PLACED") == "PLACED":
        gov.append("AUDIT_BLOCK_OVERRIDDEN")
    if fill.get("owner_requested") is not True and not fill.get("blaine_request_id"):
        gov.append("OWNER_REQUEST_UNRECORDED")
    if fill.get("protected_picks") is not True:
        gov.append("PROTECTED_PICKS_NOT_RECORDED")
    price = []
    if eff is not None and eff < EFF_BLOCK:
        price.append("EFF_BLOCK")
    elif eff is not None and eff < EFF_WARN:
        price.append("EFF_WARN")
    return {
        "record": "ticket",
        "tag": fill.get("tag"),
        "wave": wave_of(fill.get("tag")),
        "slate_date": fill.get("slate_date"),
        "fill_ts": fill.get("ts_pt"),
        "n_legs": len(legs),
        "stake_usd": None if stake is None else round(stake, 2),
        "payout_usd": None if payout is None else round(payout, 2),
        "fill_mult": None if fm is None else round(fm, 2),
        "ask_joint": ask_joint,
        "cal_joint": cal_joint,
        "eff": None if eff is None else round(eff, 4),
        "ev_ask_bound": None if eff is None else round(eff - 1.0, 4),
        "ev_cal": None if (fm is None or cal_joint is None) else round(fm * cal_joint - 1.0, 4),
        "flag_counts": dict(flag_counts),
        "n_veto_legs": sum(1 for l in legs if l["veto"]),
        "governance": gov,
        "price_flags": price,
        "_legs": legs,
    }


# --------------------------------------------------------------- wave level
def wave_features(tickets: list[dict]) -> list[dict]:
    out = []
    groups: dict[tuple, list] = defaultdict(list)
    for t in tickets:
        groups[(t["slate_date"], t["wave"])].append(t)
    for (sd, wave), ts in sorted(groups.items(), key=lambda kv: (str(kv[0][0]), kv[0][1])):
        T = len(ts)
        wave_usd = sum(t["stake_usd"] or 0.0 for t in ts)
        legmap: dict[str, dict] = {}
        for t in ts:
            for l in t["_legs"]:
                k = f'{l["ticker"]}|{l["side"]}'
                e = legmap.setdefault(k, {"leg": k, "player": l["player"], "ask": l["ask"],
                                          "cal_p": l["cal_p"], "tags": set(), "usd": 0.0})
                if t["tag"] not in e["tags"]:
                    e["tags"].add(t["tag"])
                    e["usd"] += t["stake_usd"] or 0.0
        on_all = [e for e in legmap.values() if len(e["tags"]) == T]
        ceil_ask = math.prod(e["ask"] for e in on_all if e["ask"] is not None) if on_all else 1.0
        ceil_cal = math.prod(e["cal_p"] for e in on_all if e["cal_p"] is not None) if on_all else 1.0
        kill = sorted(legmap.values(), key=lambda e: (-e["usd"], e["ask"] if e["ask"] is not None else 1.0))
        spof = [e for e in kill if e["ask"] is not None and e["ask"] < KILL_LEG_ASK
                and wave_usd > 0 and e["usd"] / wave_usd >= KILL_LEG_WAVE_SHARE]
        dominated = []
        for a in ts:
            for b in ts:
                if a is b or a["fill_mult"] is None or b["fill_mult"] is None:
                    continue
                if b["n_legs"] <= a["n_legs"] and b["fill_mult"] >= a["fill_mult"] and \
                        (b["n_legs"] < a["n_legs"] or b["fill_mult"] > a["fill_mult"]):
                    dominated.append({"tag": a["tag"], "by": b["tag"]})
                    break
        out.append({
            "record": "wave",
            "slate_date": sd,
            "wave": wave,
            "tickets": T,
            "stake_usd": round(wave_usd, 2),
            "unique_legs": len(legmap),
            "legs_on_all": len(on_all),
            "wave_ceiling_ask": ceil_ask,
            "wave_ceiling_cal": ceil_cal,
            "dominated_rungs": dominated,
            "single_points_of_failure": [
                {"leg": e["leg"], "player": e["player"], "ask": e["ask"], "tickets": len(e["tags"]),
                 "usd_killed": round(e["usd"], 2)} for e in spof],
            "top_kill_legs": [
                {"leg": e["leg"], "player": e["player"], "ask": e["ask"], "tickets": len(e["tags"]),
                 "usd_killed": round(e["usd"], 2)} for e in kill[:5]],
        })
    return out


def slate_ledger(tickets: list[dict]) -> list[dict]:
    by: dict[str, list] = defaultdict(list)
    for t in tickets:
        by[str(t["slate_date"])].append(t)
    return [{"record": "slate", "slate_date": sd, "tickets": len(ts),
             "staked_usd_from_fills": round(sum(t["stake_usd"] or 0 for t in ts), 2),
             "max_payout_usd": round(sum(t["payout_usd"] or 0 for t in ts), 2),
             "ev_cal_usd": round(sum((t["ev_cal"] or 0) * (t["stake_usd"] or 0) for t in ts), 2)}
            for sd, ts in sorted(by.items())]


# ------------------------------------------------------------- Dabble lint
def lint_dabble_slip(legs: list[dict], game_cap: int = 3) -> list[str]:
    """Errors for a Dabble slip given leg records (cls, game_key, sport optional)."""
    errs = []
    if len(legs) != DABBLE_LEGS:
        errs.append(f"LEG_COUNT_{len(legs)}_NOT_16")
    games: dict[str, int] = defaultdict(int)
    for l in legs:
        sport = (l.get("sport") or "").upper()
        if sport and sport not in CORE_SPORTS and sport != "CBB":
            errs.append(f"NON_CORE_SPORT:{l.get('ticker') or l.get('id')}")
        if l.get("cls") == "NCAAB" or sport in ("NCAAB", "CBB"):
            errs.append(f"NCAAB_LEG:{l.get('ticker') or l.get('id')}")
        if l.get("cls") == "PLAYER_NO_CEIL":
            errs.append(f"PLAYER_NO_CEIL_WARN:{l.get('ticker') or l.get('id')}")
        games[l.get("game_key") or ""] += 1
    for g, n in games.items():
        if g and n > game_cap:
            errs.append(f"GAME_CAP:{g}:{n}")
    return errs


# --------------------------------------------------------------------- I/O
def load_fills(path: str, slate: str | None) -> list[dict]:
    out = []
    with open(path, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            if row.get("event") != "combo_fill" or not row.get("legs"):
                continue
            if slate and row.get("slate_date") != slate:
                continue
            out.append(row)
    return out


def run(combos: str, slate: str | None, haircuts: dict, out_path: str) -> int:
    fills = load_fills(combos, slate)
    tickets = [ticket_features(f, haircuts) for f in fills]
    waves = wave_features(tickets)
    slates = slate_ledger(tickets)
    stamp = datetime.now(timezone.utc).isoformat()
    with open(out_path, "w", encoding="utf-8") as fh:
        for rec in slates + waves:
            fh.write(json.dumps({"schema": SCHEMA_VERSION, "generated_utc": stamp, **rec}) + "\n")
        for t in tickets:
            legs = t.pop("_legs")
            fh.write(json.dumps({"schema": SCHEMA_VERSION, "generated_utc": stamp, **t}) + "\n")
            for l in legs:
                fh.write(json.dumps({"schema": SCHEMA_VERSION, "generated_utc": stamp,
                                     "tag": t["tag"], **l}) + "\n")
    print(f"wrote {len(slates)} slate, {len(waves)} wave, {len(tickets)} ticket records to {out_path}")
    return 0


# ------------------------------------------------------------------- tests
class _T(unittest.TestCase):
    H = DEFAULT_HAIRCUTS

    def test_classify(self):
        self.assertEqual(classify_leg({"ticker": "KXNBAASTPROT-26DEC28MINDEN-DENJMURRAY27-2", "side_ask": 0.99}), "PROT_YES_96UP")
        self.assertEqual(classify_leg({"ticker": "KXNBAASTPROT-26DEC28MINDEN-X-2", "side_ask": 0.66}), "PROT_YES_SUB96")
        self.assertEqual(classify_leg({"ticker": "KXNBAREB-26DEC01NYKCHI-X-2", "side_ask": 0.95}), "UNPROT_YES_PLAYER")
        self.assertEqual(classify_leg({"ticker": "KXNBA3PT-26DEC27A-X-5", "side": "no", "side_ask": 0.9}), "PLAYER_NO_CEIL")
        self.assertEqual(classify_leg({"ticker": "KXNHLSPREAD-26DEC28LAK-LA3", "side": "no", "side_ask": 0.9}), "GAME_NO")
        self.assertEqual(classify_leg({"ticker": "KXNBAGAME-26DEC28CLEBOS-BOS", "side_ask": 0.7}), "GAME_YES")
        self.assertEqual(classify_leg({"ticker": "KXNCAAMBTOTAL-26DEC11X-167", "side": "no", "side_ask": 0.9}), "NCAAB")

    def test_calibrated_p_and_clip(self):
        self.assertAlmostEqual(calibrated_p(0.66, "PROT_YES_SUB96", self.H), 0.6041, places=4)
        self.assertEqual(calibrated_p(0.99, "PROT_YES_96UP", self.H), 0.995)
        self.assertEqual(calibrated_p(0.005, "GAME_YES", self.H), 0.01)

    def test_leg_flags_start_guard(self):
        fill = parse_ts("2026-12-27T12:35:00-08:00")
        leg = {"ticker": "KXNBAGAME-26DEC27OKCHOU-HOU", "side_ask": 0.91, "start_utc": "2026-12-27T20:40:00+00:00"}
        f = leg_features(leg, fill, self.H)
        self.assertEqual(f["lead_min"], 5)
        self.assertIn("START_GUARD", f["flags"])
        self.assertFalse(f["veto"])
        leg2 = dict(leg, start_utc="2026-12-27T20:30Z")
        f2 = leg_features(leg2, parse_ts("2026-12-27T12:35:36-08:00"), self.H)
        self.assertIn("STARTED_BEFORE_FILL", f2["flags"])
        self.assertTrue(f2["veto"])

    def test_sub80_veto(self):
        f = leg_features({"ticker": "KXNBAASTPROT-26DEC28A-GOBERT-2", "side_ask": 0.66}, None, self.H)
        self.assertIn("PROT_YES_SUB80", f["flags"])
        self.assertIn("PROT_YES_SUB96", f["flags"])
        self.assertFalse(f["veto"])                                  # candidate only (one-day evidence)

    def _fill(self, tag, n, ask, stake, payout, extra_leg=None):
        legs = [{"ticker": f"KXNBAPTSPROT-26DEC28G{i}-P{i}-10", "side_ask": ask} for i in range(n)]
        if extra_leg:
            legs.append(extra_leg)
        return {"event": "combo_fill", "tag": tag, "slate_date": "2026-12-28", "ts_pt": "2026-12-28T06:43:00-08:00",
                "stake": stake, "payout": payout, "legs": legs, "protected_picks": True,
                "owner_requested": None, "prebet_audit_verdict": "BLOCK", "decision": "PLACED"}

    def test_ticket_eff_and_governance(self):
        # 10 legs at 0.97 (PROT_YES_96UP): ask joint 0.97**10 = 0.737424; fill mult 1.0 -> eff 0.7374
        t = ticket_features(self._fill("W_50X", 10, 0.97, 5.0, 5.0), self.H)
        self.assertAlmostEqual(t["ask_joint"], 0.97 ** 10, places=9)
        self.assertAlmostEqual(t["eff"], 0.7374, places=4)
        self.assertIn("EFF_WARN", t["price_flags"])
        self.assertIn("AUDIT_BLOCK_OVERRIDDEN", t["governance"])
        self.assertIn("OWNER_REQUEST_UNRECORDED", t["governance"])
        self.assertNotIn("PROTECTED_PICKS_NOT_RECORDED", t["governance"])
        # cal joint uses +0.0151 haircut: 0.9851**10
        self.assertAlmostEqual(t["cal_joint"], 0.9851 ** 10, places=9)

    def test_wave_dominated_and_spof(self):
        weak = {"ticker": "KXNBAASTPROT-26DEC28MINDEN-GOBERT-2", "side_ask": 0.66}
        a = ticket_features(self._fill("W_100X", 10, 0.97, 5.0, 500.0, weak), self.H)
        b = ticket_features(self._fill("W_250X", 12, 0.97, 5.0, 1250.0, weak), self.H)
        c = ticket_features(self._fill("W_500X", 14, 0.97, 5.0, 740.0, weak), self.H)   # more legs, pays less than 250X
        w = wave_features([a, b, c])[0]
        self.assertEqual(w["tickets"], 3)
        self.assertEqual(w["legs_on_all"], 11)                      # 10 shared PROT legs + Gobert
        self.assertEqual(w["dominated_rungs"], [{"tag": "W_500X", "by": "W_250X"}])
        self.assertEqual(len(w["single_points_of_failure"]), 1)
        self.assertEqual(w["single_points_of_failure"][0]["usd_killed"], 15.0)
        self.assertAlmostEqual(w["wave_ceiling_ask"], 0.97 ** 10 * 0.66, places=9)

    def test_dabble_lint(self):
        legs = [{"id": i, "cls": "PROT_YES_96UP", "game_key": f"G{i % 8}", "sport": "NBA"} for i in range(16)]
        self.assertEqual(lint_dabble_slip(legs), [])
        self.assertIn("LEG_COUNT_15_NOT_16", lint_dabble_slip(legs[:15]))
        bad = legs[:15] + [{"id": 99, "cls": "NCAAB", "game_key": "G0", "sport": "NCAAB"}]
        errs = lint_dabble_slip(bad, game_cap=2)              # G0 now holds 3 legs
        self.assertTrue(any(e.startswith("NCAAB_LEG") for e in errs))
        self.assertIn("GAME_CAP:G0:3", errs)
        self.assertNotIn("LEG_COUNT_16_NOT_16", errs)

    def test_naive_ts_pt_is_pacific(self):
        d = parse_ts("2026-12-27T12:21:02.242905", naive_tz=PST)
        self.assertEqual(d.astimezone(timezone.utc).hour, 20)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--combos", default="data/real_kalshi_combos.jsonl")
    ap.add_argument("--slate", default=None)
    ap.add_argument("--haircuts", default=None, help="JSON {cls: {h: ...}} or {cls: h}")
    ap.add_argument("--out", default="shadow_bet_check.jsonl")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args(argv)
    if a.self_test:
        res = unittest.main(argv=["x"], exit=False, verbosity=2).result
        return 0 if res.wasSuccessful() else 1
    h = dict(DEFAULT_HAIRCUTS)
    if a.haircuts:
        with open(a.haircuts, "r", encoding="utf-8") as fh:
            raw = json.load(fh)
        h = {k: (v["h"] if isinstance(v, dict) else float(v)) for k, v in raw.items()}
    return run(a.combos, a.slate, h, a.out)


if __name__ == "__main__":
    sys.exit(main())
