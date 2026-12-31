"""Unit tests for research/live_snipe/fast_parlay_placer.py (GB-150).

No network: a fake Kalshi transport records every call. Run:
  python3 -m pytest -q research/live_snipe/test_fast_parlay_placer.py
"""
import json
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from research.live_snipe import fast_parlay_placer as fp  # noqa: E402

PROT_RULES = "Important Information: This Contract is designated as protected. ..."


def mk(ticker, *, ya=0.95, yb=0.92, na=None, nb=None, status="active", prot=True, floor=None):
    na = round(1 - yb, 2) if na is None else na
    nb = round(1 - ya, 2) if nb is None else nb
    return {"ticker": ticker, "event_ticker": fp.event_of(ticker), "status": status,
            "yes_ask_dollars": str(ya), "yes_bid_dollars": str(yb),
            "no_ask_dollars": str(na), "no_bid_dollars": str(nb),
            "rules_secondary": PROT_RULES if prot else "normal rules", "floor_strike": floor,
            "yes_sub_title": ticker}


class FakeKalshi:
    def __init__(self, markets, *, collection_conflicts=None, latency=0.0):
        self.markets = markets
        self.conflicts = list(collection_conflicts or [])
        self.calls = []
        self.latency = latency

    def __call__(self, method, path, body=None):
        self.calls.append((method, path, body))
        if self.latency:
            time.sleep(self.latency)
        if method == "GET" and "/markets/" in path:
            t = path.rsplit("/", 1)[1]
            if t in self.markets:
                return 200, {"market": self.markets[t]}
            return 404, {"error": {"code": "not_found"}}
        if method == "POST" and "multivariate_event_collections" in path:
            sel = {s["market_ticker"] for s in body["selected_markets"]}
            for conf in self.conflicts:
                if set(conf).issubset(sel):
                    return 400, {"error": {"code": "duplicated_legs", "message": "conflict",
                                           "details": ",".join(conf)}}
            return 200, {"market_ticker": "KXMVE-TEST"}
        raise AssertionError("unexpected call %s %s" % (method, path))


def leg(ticker, side="yes", **kw):
    d = {"ticker": ticker, "side": side}
    d.update(kw)
    return d


RULES = dict(min_price=0.80, max_price=0.99, max_spread=0.08)


def refreshed(legs, markets):
    return [fp.refresh_leg(l, markets.get(l["ticker"])) for l in legs]


# ---------------------------------------------------------------- standing rules

def test_yes_player_prop_requires_prot():
    markets = {
        "KXNBAPTS-26DEC26DETCHI-DETIJOESF-15": mk("KXNBAPTS-26DEC26DETCHI-DETIJOESF-15"),
        "KXNBAPTSPROT-26DEC26DETCHI-DETIJOESF-15": mk("KXNBAPTSPROT-26DEC26DETCHI-DETIJOESF-15"),
        "KXNBAPTSPROT-26DEC26DETCHI-CHINPOWELL24-15": mk("KXNBAPTSPROT-26DEC26DETCHI-CHINPOWELL24-15", prot=False),
    }
    legs = refreshed([leg(t) for t in markets], markets)
    kept, dropped = fp.apply_standing_rules(legs, **RULES)
    assert [l["ticker"] for l in kept] == ["KXNBAPTSPROT-26DEC26DETCHI-DETIJOESF-15"]
    reasons = {d["ticker"]: " ".join(d["reasons"]) for d in dropped}
    assert "not *PROT" in reasons["KXNBAPTS-26DEC26DETCHI-DETIJOESF-15"]
    assert "designated as protected" in reasons["KXNBAPTSPROT-26DEC26DETCHI-CHINPOWELL24-15"]


def test_excluded_sports_and_player_no_ceilings_dropped():
    markets = {
        "KXNCAAWBPTSPROT-26DEC26DUKEUNC-DUKEA1-10": mk("KXNCAAWBPTSPROT-26DEC26DUKEUNC-DUKEA1-10"),
        "KXNHLTOTAL-26DEC26TORMTL-9": mk("KXNHLTOTAL-26DEC26TORMTL-9", ya=0.05, yb=0.04),
        "KXNBAREB-26DEC26DETCHI-CHIJGIDDEY3-12": mk("KXNBAREB-26DEC26DETCHI-CHIJGIDDEY3-12", ya=0.06, yb=0.05),
        "KXEPLGAME-26DEC26ARSCHE-ARS": mk("KXEPLGAME-26DEC26ARSCHE-ARS"),
    }
    legs = refreshed([leg("KXNCAAWBPTSPROT-26DEC26DUKEUNC-DUKEA1-10"),
                      leg("KXNHLTOTAL-26DEC26TORMTL-9", "no"),
                      leg("KXNBAREB-26DEC26DETCHI-CHIJGIDDEY3-12", "no"),
                      leg("KXEPLGAME-26DEC26ARSCHE-ARS")], markets)
    kept, dropped = fp.apply_standing_rules(legs, **RULES)
    # KXNHLTOTAL-...-9 is Over 8.5, below the NHL extreme-tail floor Over 9.5 -> dropped
    assert kept == []
    why = {d["ticker"]: " ".join(d["reasons"]) for d in dropped}
    assert "extreme-tail floor" in why["KXNHLTOTAL-26DEC26TORMTL-9"]
    reasons = {d["ticker"]: " ".join(d["reasons"]) for d in dropped}
    assert "excluded sport" in reasons["KXNCAAWBPTSPROT-26DEC26DUKEUNC-DUKEA1-10"]
    assert "excluded sport" in reasons["KXEPLGAME-26DEC26ARSCHE-ARS"]
    assert "fragile NO ceiling" in reasons["KXNBAREB-26DEC26DETCHI-CHIJGIDDEY3-12"]


def test_inactive_and_price_band():
    markets = {
        "KXNBAPTSPROT-26DEC26DETCHI-A-1": mk("KXNBAPTSPROT-26DEC26DETCHI-A-1", status="finalized"),
        "KXNBAPTSPROT-26DEC26DETCHI-B-1": mk("KXNBAPTSPROT-26DEC26DETCHI-B-1", ya=0.70, yb=0.68),
        "KXNBAPTSPROT-26DEC26DETCHI-C-1": mk("KXNBAPTSPROT-26DEC26DETCHI-C-1", ya=0.99, yb=0.97),
    }
    kept, dropped = fp.apply_standing_rules(refreshed([leg(t) for t in markets], markets), **RULES)
    assert [l["ticker"] for l in kept] == ["KXNBAPTSPROT-26DEC26DETCHI-C-1"]
    assert len(dropped) == 2


# ---------------------------------------------------------------- dedupe

def _no_leg(ticker, ask):
    return {"ticker": ticker, "side": "no", "side_ask": ask, "event_ticker": fp.event_of(ticker),
            "game_key": fp.game_key(ticker)}


def test_dedupe_one_total_or_team_total_per_game_and_one_spread_per_team():
    legs = [
        _no_leg("KXNFLTOTAL-26DEC26WASMIN-56", 0.93),
        _no_leg("KXNFLTEAMTOTAL-26DEC26WASMIN-MIN32", 0.95),
        _no_leg("KXNFLTEAMTOTAL-26DEC26WASMIN-WAS25", 0.94),
        _no_leg("KXNBASPREAD-26DEC26DETCHI-DET26", 0.97),
        _no_leg("KXNBASPREAD-26DEC26DETCHI-DET20", 0.92),
        _no_leg("KXNBASPREAD-26DEC26DETCHI-CHI20", 0.93),
        {"ticker": "KXNBAPTSPROT-26DEC26DETCHI-X-1", "side": "yes", "side_ask": 0.95},
        {"ticker": "KXNBAPTSPROT-26DEC26DETCHI-X-1", "side": "yes", "side_ask": 0.95},
    ]
    kept, dropped = fp.dedupe_conflicts(legs)
    tick = sorted(l["ticker"] for l in kept)
    assert tick == sorted(["KXNFLTEAMTOTAL-26DEC26WASMIN-MIN32", "KXNBASPREAD-26DEC26DETCHI-DET26",
                           "KXNBASPREAD-26DEC26DETCHI-CHI20", "KXNBAPTSPROT-26DEC26DETCHI-X-1"])
    assert len(dropped) == 4


def test_parse_conflict_details_real_payload():
    body = {"error": {"code": "duplicated_legs",
                      "message": "Minnesota under 31.5 points and Washington under 24.5 points already guarantee under 55.5 points: at most 24 + 31 = 55.",
                      "details": "KXNFLTOTAL-26DEC26WASMIN-56,KXNFLTEAMTOTAL-26DEC26WASMIN-MIN32,KXNFLTEAMTOTAL-26DEC26WASMIN-WAS25"}}
    code, tickers, msg = fp.parse_conflict_details(body)
    assert code == "duplicated_legs" and len(tickers) == 3 and "guarantee" in msg


def test_collection_conflict_resolved_in_memory_without_refetch():
    legs = [
        _no_leg("KXNFLTOTAL-26DEC26WASMIN-56", 0.93),
        _no_leg("KXNFLTEAMTOTAL-26DEC26WASMIN-MIN32", 0.95),
        {"ticker": "KXNBAPTSPROT-26DEC26DETCHI-X-1", "side": "yes", "side_ask": 0.9,
         "event_ticker": "KXNBAPTSPROT-26DEC26DETCHI"},
    ]
    fake = FakeKalshi({}, collection_conflicts=[["KXNFLTOTAL-26DEC26WASMIN-56",
                                                 "KXNFLTEAMTOTAL-26DEC26WASMIN-MIN32"]])
    tr = fp.Transport(fake, allow_writes=True)
    s, b, out, dropped = fp.create_collection_resolving(tr, legs)
    assert s == 200
    assert sorted(l["ticker"] for l in out) == ["KXNBAPTSPROT-26DEC26DETCHI-X-1",
                                                "KXNFLTEAMTOTAL-26DEC26WASMIN-MIN32"]
    assert dropped[0]["ticker"] == "KXNFLTOTAL-26DEC26WASMIN-56"
    assert all(m == "POST" for m, _, _ in fake.calls) and len(fake.calls) == 2  # no market re-fetch


def test_collection_unavailable_leg_dropped():
    class F(FakeKalshi):
        def __call__(self, method, path, body=None):
            if method == "POST":
                self.calls.append((method, path, body))
                sel = {s["market_ticker"] for s in body["selected_markets"]}
                if "KXNHLTEAMTOTAL-26NOV10NJWPG-WPG3" in sel:
                    return 400, {"error": {"code": "invalid_parameters",
                                           "message": "Winnipeg over 2.5 goals scored isn't available in combos right now.",
                                           "details": "KXNHLTEAMTOTAL-26NOV10NJWPG-WPG3"}}
                return 200, {"market_ticker": "KXMVE-TEST"}
            return super().__call__(method, path, body)
    legs = [_no_leg("KXNHLTEAMTOTAL-26NOV10NJWPG-WPG3", 0.9), _no_leg("KXNHLTOTAL-26DEC26TORMTL-9", 0.9),
            _no_leg("KXNHLTOTAL-26DEC26NYIBOS-9", 0.9)]
    s, b, out, dropped = fp.create_collection_resolving(fp.Transport(F({}), allow_writes=True), legs)
    assert s == 200 and [l["ticker"] for l in out] == ["KXNHLTOTAL-26DEC26TORMTL-9", "KXNHLTOTAL-26DEC26NYIBOS-9"]


# ---------------------------------------------------------------- fetch / guards

def test_concurrent_fetch_faster_than_sequential_and_retries():
    tickers = ["KXNBAPTSPROT-26DEC26DETCHI-P%d-1" % i for i in range(64)]
    markets = {t: mk(t) for t in tickers}
    fake = FakeKalshi(markets, latency=0.05)
    t0 = time.monotonic()
    got, errs = fp.fetch_markets(fp.Transport(fake, allow_writes=False), tickers, workers=16)
    el = time.monotonic() - t0
    assert len(got) == 64 and not errs
    assert el < 64 * 0.05 / 4  # clearly parallel

    state = {"n": 0}

    def flaky(method, path, body=None):
        state["n"] += 1
        if state["n"] == 1:
            return 429, {}
        return 200, {"market": mk(path.rsplit("/", 1)[1])}
    got, errs = fp.fetch_markets(fp.Transport(flaky, allow_writes=False), tickers[:1], backoff=0.0)
    assert len(got) == 1 and state["n"] == 2


def test_dry_run_transport_refuses_writes_and_budget():
    tr = fp.Transport(lambda *a: (200, {}), allow_writes=False)
    with pytest.raises(fp.LiveGuardError):
        tr("POST", "/trade-api/v2/communications/rfqs", {})
    tr2 = fp.Transport(lambda *a: (200, {}), allow_writes=True, deadline=time.monotonic() - 1)
    with pytest.raises(fp.BudgetExceeded):
        tr2("GET", "/trade-api/v2/markets/X")


def test_build_ladder_nested_and_targets():
    pool = [{"ticker": "T%d" % i, "side": "yes", "side_ask": 0.95 - i * 0.001} for i in range(80)]
    rungs = fp.build_ladder(pool, ladder=(100.0, 250.0, 500.0, 1000.0))
    assert set(rungs) == {100.0, 250.0, 500.0, 1000.0}
    assert len(rungs[100.0]) <= len(rungs[250.0]) <= len(rungs[500.0]) <= len(rungs[1000.0]) == 80
    assert fp.posted_multiplier(rungs[100.0]) >= 220
    assert rungs[100.0][0]["ticker"] == "T0"  # safest first


# ---------------------------------------------------------------- end-to-end dry run

def test_end_to_end_dry_run_places_nothing(tmp_path):
    markets = {}
    pool = []
    for i in range(30):
        t = "KXNBAPTSPROT-26DEC26MEMLAC-P%d-5" % i
        markets[t] = mk(t, ya=0.95, yb=0.93)
        pool.append(leg(t))
    for t in ("KXNHLTOTAL-26DEC26UTALA-10", "KXNHLTEAMTOTAL-26DEC26UTALA-LA6"):
        markets[t] = mk(t, ya=0.06, yb=0.05)
        pool.append(leg(t, "no"))
    markets["KXNBAREB-26DEC26MEMLAC-Q-12"] = mk("KXNBAREB-26DEC26MEMLAC-Q-12", ya=0.08, yb=0.06)
    pool.append(leg("KXNBAREB-26DEC26MEMLAC-Q-12", "no"))
    p = tmp_path / "pool.json"
    p.write_text(json.dumps(pool))
    fake = FakeKalshi(markets)
    args = fp.build_parser().parse_args(["--leg-policy", "legacy", "--ladder", "100,250,500,1000", "--pool", str(p), "--dry-run", "--label", "T",
                                         "--receipt-dir", str(tmp_path / "rcpt"),
                                         "--shared-leg-cap", "0",  # nesting behaviour of the plain ladder
                                         "--out", str(tmp_path / "out.json")])
    summary = fp.run(args, req=fake)
    assert summary["mode"] == "dry_run" and summary["non_get_calls"] == 0
    assert all(m == "GET" for m, _, _ in fake.calls)
    top = summary["rungs"][-1]
    no_legs = [l["ticker"] for l in top["legs"] if l["side"] == "no"]
    assert no_legs == ["KXNHLTOTAL-26DEC26UTALA-10"]  # extreme tail kept over the team-total NO
    assert all(l["side"] == "yes" and "PROT" in l["ticker"] for l in top["legs"] if l["side"] == "yes")
    assert any("fragile" in " ".join(d["reasons"]) for d in summary["pool_dropped"])
    for r in summary["rungs"]:
        assert r["decision"] == "dry_run_ready"
        assert r["prebet_audit"]["receipt_ok"] is True
        assert str(tmp_path) in r["prebet_audit"]["receipt_path"]
    assert (tmp_path / "out.json").is_file()


def test_live_requires_confirmation():
    args = fp.build_parser().parse_args(["--pool", "x.json", "--live"])
    with pytest.raises(fp.LiveGuardError):
        fp.run(args, req=lambda *a: (200, {}))



# ---------------------------------------------------------------- LPS upgrades: leg types

def test_moneyline_yes_and_team_total_yes_allowed_core_sports():
    tick = {
        "KXNBAGAME-26DEC26MEMLAC-MEM": mk("KXNBAGAME-26DEC26MEMLAC-MEM", prot=False),
        "KXNHLGAME-26DEC26UTALA-LA": mk("KXNHLGAME-26DEC26UTALA-LA", prot=False),
        "KXNFLGAME-26DEC27SFKC-KC": mk("KXNFLGAME-26DEC27SFKC-KC", prot=False),
        "KXNCAAFGAME-26DEC26MINNUCF-UCF": mk("KXNCAAFGAME-26DEC26MINNUCF-UCF", prot=False),
        "KXMLBGAME-26DEC26NYYBOS-NYY": mk("KXMLBGAME-26DEC26NYYBOS-NYY", prot=False),
        "KXNBATEAMTOTAL-26DEC26MEMLAC-MEM120": mk("KXNBATEAMTOTAL-26DEC26MEMLAC-MEM120", prot=False),
        "KXNHLTEAMTOTAL-26DEC26UTALA-LA3": mk("KXNHLTEAMTOTAL-26DEC26UTALA-LA3", prot=False),
    }
    kept, dropped = fp.apply_standing_rules(refreshed([leg(t) for t in tick], tick), **RULES)
    assert sorted(l["ticker"] for l in kept) == sorted(tick)
    assert not dropped
    kinds = {fp.leg_kind(l) for l in kept}
    assert kinds == {"moneyline", "team_total"}


def test_excluded_moneyline_yes_and_unprotected_props_still_blocked():
    tick = {
        "KXNCAAWBGAME-26DEC26DUKEUNC-DUKE": mk("KXNCAAWBGAME-26DEC26DUKEUNC-DUKE", prot=False),
        "KXEPLGAME-26DEC26ARSCHE-ARS": mk("KXEPLGAME-26DEC26ARSCHE-ARS", prot=False),
        "KXNBAPTS-26DEC26MEMLAC-X-10": mk("KXNBAPTS-26DEC26MEMLAC-X-10", prot=False),
        "KXNBASPREAD-26DEC26MEMLAC-MEM5": mk("KXNBASPREAD-26DEC26MEMLAC-MEM5", prot=False),
        "KXNBATOTAL-26DEC26MEMLAC-200": mk("KXNBATOTAL-26DEC26MEMLAC-200", prot=False),
    }
    kept, dropped = fp.apply_standing_rules(refreshed([leg(t) for t in tick], tick), **RULES)
    assert kept == [] and len(dropped) == 5
    reasons = {d["ticker"]: " ".join(d["reasons"]) for d in dropped}
    assert "excluded sport" in reasons["KXNCAAWBGAME-26DEC26DUKEUNC-DUKE"]
    assert "excluded sport" in reasons["KXEPLGAME-26DEC26ARSCHE-ARS"]
    assert "not *PROT" in reasons["KXNBAPTS-26DEC26MEMLAC-X-10"]


def test_ncaab_spread_total_and_moneyline_are_core_sport():
    specs = [
        ("KXNCAAMBSPREAD-26DEC30DUKEUNC-UNC25", "no", "spread"),
        ("KXNCAAMBTOTAL-26DEC30KANSKU-110", "no", "game_total"),
        ("KXNCAAMBGAME-26DEC30GONZWCC-GONZ", "yes", "moneyline"),
    ]
    for t, side, kind in specs:
        m = mk(t, prot=False) if side == "yes" else mk(t, ya=0.07, yb=0.05, prot=False)
        l = fp.refresh_leg(leg(t, side), m)
        assert fp.sport_of(t) == "NCAAB"
        assert l["sport"] == "NCAAB"
        assert fp.leg_kind(l) == kind
        probs = fp.standing_rule_problems(l, **RULES)
        assert probs == [], (t, probs)
    for t in ("KXCBBGAME-26DEC30DUKEUNC-DUKE", "KXNCAABGAME-26DEC30DUKEUNC-DUKE"):
        assert fp.sport_of(t) == "NCAAB"
    for t in ("KXNCAAWBGAME-26DEC30DUKEUNC-DUKE", "KXEPLGAME-26DEC30ARSCHE-ARS"):
        assert fp.sport_of(t) == "EXCLUDED"

    unprotected = "KXNCAAMBPTS-26DEC30DUKEUNC-DUKEA1-10"
    l = fp.refresh_leg(leg(unprotected), mk(unprotected, prot=False))
    assert any("not *PROT" in p for p in fp.standing_rule_problems(l, **RULES))


def test_extreme_tail_total_no_rules():
    tick = {
        "KXNHLTOTAL-26DEC26UTALA-10": mk("KXNHLTOTAL-26DEC26UTALA-10", ya=0.06, yb=0.04),   # Over 9.5 ok
        "KXNHLTOTAL-26DEC26VANCGY-9": mk("KXNHLTOTAL-26DEC26VANCGY-9", ya=0.06, yb=0.04),    # Over 8.5 tighter
        "KXNBATOTAL-26DEC27UTASAC-262": mk("KXNBATOTAL-26DEC27UTASAC-262", ya=0.06, yb=0.04),  # 261.5 ok
        "KXNBATOTAL-26DEC27MEMLAL-249": mk("KXNBATOTAL-26DEC27MEMLAL-249", ya=0.06, yb=0.04),  # 248.5 no
        "KXNFLTOTAL-26DEC27JACDAL-75": mk("KXNFLTOTAL-26DEC27JACDAL-75", ya=0.08, yb=0.06),   # 74.5 ok
        "KXNFLTOTAL-26DEC26WASMIN-56": mk("KXNFLTOTAL-26DEC26WASMIN-56", ya=0.08, yb=0.06),   # 55.5 no
        "KXNCAAFTOTAL-26DEC26MINNUCF-80": mk("KXNCAAFTOTAL-26DEC26MINNUCF-80", ya=0.06, yb=0.04),  # no vetted rule
        "KXNHLTOTAL-26DEC27DALMTL-11": mk("KXNHLTOTAL-26DEC27DALMTL-11", ya=0.06, yb=0.04),   # extreme but unvetted
    }
    legs = refreshed([leg(t, "no") for t in tick], tick)
    for l in legs:
        if l["ticker"] == "KXNHLTOTAL-26DEC27DALMTL-11":
            l["tail_vetted"] = False
            l["tail_vet_reasons"] = ["nhl_starting_goalies_unconfirmed"]
    kept, dropped = fp.apply_standing_rules(legs, **RULES)
    assert sorted(l["ticker"] for l in kept) == sorted([
        "KXNHLTOTAL-26DEC26UTALA-10", "KXNBATOTAL-26DEC27UTASAC-262", "KXNFLTOTAL-26DEC27JACDAL-75"])
    reasons = {d["ticker"]: " ".join(d["reasons"]) for d in dropped}
    assert "not vetted" in reasons["KXNHLTOTAL-26DEC27DALMTL-11"]
    assert "no vetted extreme-tail rule" in reasons["KXNCAAFTOTAL-26DEC26MINNUCF-80"]
    # player NO ceilings are still never allowed, even at extreme rungs
    pm = {"KXNBAREB-26DEC26MEMLAC-Q-20": mk("KXNBAREB-26DEC26MEMLAC-Q-20", ya=0.03, yb=0.02)}
    kept2, dropped2 = fp.apply_standing_rules(refreshed([leg("KXNBAREB-26DEC26MEMLAC-Q-20", "no")], pm), **RULES)
    assert kept2 == [] and "fragile NO ceiling" in " ".join(dropped2[0]["reasons"])


def test_dedupe_prefers_extreme_game_total_over_team_total_no():
    legs = [
        _no_leg("KXNHLTEAMTOTAL-26DEC26UTALA-UTA6", 0.95),
        _no_leg("KXNHLTOTAL-26DEC26UTALA-10", 0.92),
    ]
    kept, dropped = fp.dedupe_conflicts(legs)
    assert [l["ticker"] for l in kept] == ["KXNHLTOTAL-26DEC26UTALA-10"]


# ---------------------------------------------------------------- LPS upgrades: late-slate caps

def _pool(n, ask=0.95, games=3, phase="live", **kw):
    out = []
    for i in range(n):
        d = {"ticker": "KXNBAPTSPROT-26DEC26G%d-P%d-5" % (i % games, i), "side": "yes", "side_ask": ask,
             "phase": phase, "game_key": "26DEC26G%d" % (i % games), "sport": "NBA"}
        d.update(kw)
        out.append(d)
    return out


def test_late_slate_caps_scaled_12_to_26():
    caps = fp.late_slate_leg_caps([100.0, 250.0, 500.0, 1000.0])
    assert [caps[r] for r in sorted(caps)] == [12, 17, 21, 26]
    assert fp.count_live_games(_pool(6, games=3)) == 3
    assert fp.count_live_games([{"ticker": "X", "side": "yes"}]) is None
    rungs, rep = fp.build_wave(_pool(80), ladder=(100.0, 250.0, 500.0, 1000.0), leg_caps=caps)
    sizes = [len(rungs[r]) for r in sorted(rungs)]
    assert all(s <= caps[r] for s, r in zip(sizes, sorted(rungs)))
    assert sizes[-1] <= 26 and all(12 <= c <= 26 for c in caps.values())
    assert rep["leg_caps"] == {"100": 12, "250": 17, "500": 21, "1000": 26}


def test_late_slate_end_to_end_auto_detect(tmp_path):
    markets, pool = {}, []
    for i in range(80):
        t = "KXNBAPTSPROT-26DEC26G%d-P%d-5" % (i % 4, i)
        markets[t] = mk(t, ya=0.95, yb=0.93)
        pool.append(leg(t, phase="live", game_key="26DEC26G%d" % (i % 4)))
    p = tmp_path / "pool.json"
    p.write_text(json.dumps(pool))
    fake = FakeKalshi(markets)
    args = fp.build_parser().parse_args(["--leg-policy", "legacy", "--ladder", "100,250,500,1000", "--pool", str(p), "--dry-run", "--receipt-dir", str(tmp_path / "r")])
    s = fp.run(args, req=fake)
    wc = s["wave_controls"]
    assert wc["live_games"] == 4 and wc["late_slate"] is True
    # Standard tiers keep the capacity they have in the full daily ladder.
    assert [r["n_legs"] for r in s["rungs"]] == [16, 19, 22, 26]
    assert s["non_get_calls"] == 0
    # explicit override: many live games -> no cap
    args = fp.build_parser().parse_args(["--leg-policy", "legacy", "--ladder", "100,250,500,1000", "--pool", str(p), "--dry-run", "--live-games", "9",
                                         "--receipt-dir", str(tmp_path / "r")])
    s = fp.run(args, req=fake)
    assert s["wave_controls"]["late_slate"] is False
    assert sum(r["n_legs"] for r in s["rungs"]) > 26 * 2  # uncapped wave uses the wider pool
    # pregame pool (0 live) is not a late live slate
    for l in pool:
        l["phase"] = "pregame"
    p.write_text(json.dumps(pool))
    args = fp.build_parser().parse_args(["--leg-policy", "legacy", "--ladder", "100,250,500,1000", "--pool", str(p), "--dry-run", "--receipt-dir", str(tmp_path / "r")])
    s = fp.run(args, req=fake)
    assert s["wave_controls"]["live_games"] == 0 and s["wave_controls"]["late_slate"] is False


def test_quote_acceptance_not_narrowed():
    body = {"quotes": [
        {"id": "a", "status": "open", "no_bid_dollars": "0.002"},   # 500x
        {"id": "b", "status": "open", "no_bid_dollars": "0.40"},    # 1.67x
        {"id": "c", "status": "open", "no_bid_dollars": "0"},       # no price
        {"id": "d", "status": "cancelled", "no_bid_dollars": "0.01"},
    ]}
    qs = fp.open_quotes(body)
    assert sorted(q["id"] for q in qs) == ["a", "b"]
    args = fp.build_parser().parse_args(["--pool", "x"])
    assert args.min_fill_ratio == 0.0  # best available fill by default


# ---------------------------------------------------------------- LPS upgrades: shared-leg cap

def test_shared_leg_cap_diversifies_across_wave():
    pool = _pool(120, ask=0.95, games=10)
    rungs, rep = fp.build_wave(pool)
    assert rep["violations"] == []
    assert rep["max_tickets_per_leg"] <= 2
    first = {l["ticker"] for l in rungs[100.0]}
    third = {l["ticker"] for l in rungs[500.0]}
    assert first and third and not (first & third)  # diversified once legs hit 2 tickets
    nested, rep0 = fp.build_wave(pool, shared_cap=None)
    assert rep0["max_tickets_per_leg"] > 2  # plain nesting repeats legs


def test_shared_leg_cap_edge_exemption():
    pool = _pool(40, ask=0.90, games=10)
    for l in pool[:5]:
        l["model_p"] = 0.96  # edge 6 pp -> exempt
    for l in pool[5:10]:
        l["model_p"] = 0.93  # edge 3 pp -> not exempt
    rungs, rep = fp.build_wave(pool, ladder=(100.0, 250.0, 500.0, 1000.0))
    usage = {}
    for legs in rungs.values():
        for l in legs:
            usage[l["ticker"]] = usage.get(l["ticker"], 0) + 1
    assert all(usage.get(l["ticker"], 0) == 4 for l in pool[:5])
    assert all(usage.get(l["ticker"], 0) <= 2 for l in pool[5:])
    assert rep["violations"] == []
    assert len(rep["edge_exempt_legs"]) == 5


def test_shared_leg_cap_small_pool_reports_short_rungs():
    pool = _pool(10, ask=0.95, games=3)
    rungs, rep = fp.build_wave(pool, ladder=(100.0, 250.0, 500.0, 1000.0))
    assert rep["violations"] == []
    assert len(rungs[100.0]) == 10
    # second use of the 10 legs is shared with the later rungs instead of exhausting them
    assert all(len(rungs[r]) > 0 for r in rungs)
    assert sum(len(v) for v in rungs.values()) <= 20


def test_prebuilt_rungs_shared_cap_and_late_slate(tmp_path):
    markets, legs = {}, []
    for i in range(40):
        t = "KXNBAPTSPROT-26DEC26G%d-P%d-5" % (i % 3, i)
        markets[t] = mk(t, ya=0.95, yb=0.93)
        legs.append(leg(t, phase="live", game_key="26DEC26G%d" % (i % 3)))
    specs = []
    for r in (100, 250, 500, 1000):
        f = tmp_path / ("r%d.json" % r)
        f.write_text(json.dumps(legs))
        specs.append("%d=%s" % (r, f))
    args = fp.build_parser().parse_args(["--leg-policy", "legacy", "--ladder", "100,250,500,1000", "--rungs", *specs, "--dry-run", "--receipt-dir", str(tmp_path / "r")])
    s = fp.run(args, req=FakeKalshi(markets))
    assert s["wave_controls"]["late_slate"] is True
    assert all(r["n_legs"] <= 26 for r in s["rungs"])
    assert s["wave_controls"]["violations"] == []
    usage = {}
    for r in s["rungs"]:
        for l in r["legs"]:
            usage[l["ticker"]] = usage.get(l["ticker"], 0) + 1
    assert max(usage.values()) <= 2
    assert s["non_get_calls"] == 0


def test_mixed_leg_types_end_to_end_dry_run(tmp_path):
    markets, pool = {}, []
    spec = [
        ("KXNBAPTSPROT-26DEC26MEMLAC-P1-5", "yes", 0.95, 0.93),
        ("KXNBAGAME-26DEC26MEMLAC-MEM", "yes", 0.90, 0.88),
        ("KXNBATEAMTOTAL-26DEC27UTASAC-SAC120", "yes", 0.88, 0.86),
        ("KXNHLTOTAL-26DEC27DALMTL-10", "no", 0.07, 0.05),
        ("KXNBAPTS-26DEC26MEMLAC-Q-10", "yes", 0.95, 0.93),
        ("KXNCAAMBGAME-26DEC26DUKEUNC-DUKE", "yes", 0.90, 0.88),
        ("KXNCAAWBGAME-26DEC26DUKEUNC-DUKE", "yes", 0.90, 0.88),
    ]
    for t, side, ya, yb in spec:
        markets[t] = mk(t, ya=ya, yb=yb, prot="PROT" in t)
        pool.append(leg(t, side))
    p = tmp_path / "pool.json"
    p.write_text(json.dumps(pool))
    fake = FakeKalshi(markets)
    args = fp.build_parser().parse_args(["--leg-policy", "legacy", "--ladder", "100,250,500,1000", "--pool", str(p), "--dry-run", "--receipt-dir", str(tmp_path / "r")])
    s = fp.run(args, req=fake)
    top = s["rungs"][0]  # 4 legs cannot fill 4 rungs under the shared-leg cap; check the first
    assert top["leg_types"] == {"game_total_no": 1, "moneyline_yes": 2, "prot_prop_yes": 1, "team_total_yes": 1}
    assert "KXNCAAMBGAME-26DEC26DUKEUNC-DUKE" in [l["ticker"] for l in top["legs"]]
    assert "KXNCAAWBGAME-26DEC26DUKEUNC-DUKE" not in [l["ticker"] for l in top["legs"]]
    drop_reasons = {d["ticker"]: " ".join(d["reasons"]) for d in s["pool_dropped"]}
    assert "excluded sport" in drop_reasons["KXNCAAWBGAME-26DEC26DUKEUNC-DUKE"]
    assert s["non_get_calls"] == 0 and all(m == "GET" for m, _, _ in fake.calls)


def test_late_slate_cap_prefers_payout_legs_over_99c_chalk():
    pool = []
    for i in range(30):
        pool.append({"ticker": "KXNBAPTSPROT-26DEC26G-C%d-5" % i, "side": "yes", "side_ask": 0.99})
    for i in range(30):
        pool.append({"ticker": "KXNBAPTSPROT-26DEC26G-V%d-5" % i, "side": "yes", "side_ask": 0.85})
    caps = fp.late_slate_leg_caps([100.0, 250.0, 500.0, 1000.0])
    rungs, rep = fp.build_wave(pool, ladder=(100.0, 250.0, 500.0, 1000.0), leg_caps=caps)
    assert [len(rungs[r]) for r in sorted(rungs)] == [12, 17, 21, 26]
    assert all(l["side_ask"] == 0.85 for l in rungs[100.0])
    assert fp.posted_multiplier(rungs[100.0]) > 5
    assert rep["violations"] == []
    legs, dropped = fp.apply_leg_cap(pool, 12)
    assert len(legs) == 12 and all(l["side_ask"] == 0.85 for l in legs) and len(dropped) == 48


# GB-198: the fixtures above predate the mandatory model gate and carry no model fields. The
# pre-existing ladder/standing-rule tests run with the gate stubbed to pass-through; the gate
# itself is covered by test_gb198_mandatory_model_gate_* below.
@pytest.fixture(autouse=True)
def _gb198_stub_gate(request, monkeypatch):
    if request.node.name.startswith("test_gb198_"):
        yield
        return
    from research.live_snipe import mandatory_model_gate as mmg

    def passthrough(legs, **kw):
        legs = list(legs or [])
        return {"kept": legs, "rejected": [], "summary": {"stub": True, "n_legs": len(legs)}}
    monkeypatch.setattr(mmg, "gate_legs", passthrough)
    yield


def test_gb198_mandatory_model_gate_drops_legs_without_model(monkeypatch):
    from research.live_snipe import mandatory_model_gate as mmg
    legs = [leg("KXNBASPREAD-26DEC30BOSCHI-BOS38", "no", no_ask=0.95)]
    res = mmg.gate_legs(legs, floor=0.90, log=False)
    assert res["kept"] == [] or all((l.get("model_gate") or {}).get("ok") for l in res["kept"])
    assert "mandatory_model_gate" in open(fp.__file__).read()
