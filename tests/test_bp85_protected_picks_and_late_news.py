"""BP-85: Blaine Dec 26 2026 2:04-2:05 PM PT (t3154u / t3152u).

* Protected Picks (*PROT) YES legs are allowed by default.
* place_combo moves YES legs onto a supplied *PROT market by default; NO legs untouched.
* Fail-closed late injury report + NHL starting goalie confirmation gate, with an
  explicit owner override (allow_early_placement + early_placement_reason).
"""
from datetime import datetime, timedelta, timezone

import pytest

from research.live_snipe import preplacement_gate as g
from scripts import place_combo as pc
import test_place_combo as tp

PT = timezone(timedelta(hours=-8))
TIP = datetime(2026, 12, 26, 19, 0, tzinfo=PT)


def leg(ticker, side="yes", ask=0.90, mp=0.94, sport="nba", tip=TIP, **extra):
    series = ticker.split("-")[0]
    d = {
        "ticker": ticker, "market_ticker": ticker, "series": series,
        "event_ticker": "-".join(ticker.split("-")[:2]),
        "side": side, "sport": sport, "side_ask": ask, "ask": ask,
        "side_bid": round(ask - 0.02, 4), "model_p": mp, "model_floor": 0.80,
        "has_model": True, "model_source": "alt_ladder",
    }
    if tip is not None:
        d["tip"] = tip.isoformat()
        d["start_time"] = tip.isoformat()
    d.update(extra)
    return d


def has(result, token):
    reasons = result.reasons if hasattr(result, "reasons") else result
    return any(token in str(r) for r in reasons)


# ------------------------------------------------------------ Protected Picks


def test_prot_yes_allowed_by_default_on_85_and_90_tiers():
    for fl, ask in ((0.85, 0.88), (0.90, 0.92)):
        legs = [
            leg("KXNBAREBPROT-26DEC26LALGSW-LALLJAMES23-6", ask=ask, model_floor=fl),
            leg("KXNBAREB-26DEC26BOSNYK-BOSJTATUM0-6", ask=ask, model_floor=fl),
        ]
        r = g.validate_oos_tier_gate({"model_floor": fl, "legs": legs}, legs=legs, model_floor=fl)
        assert not has(r, "oos_prot_yes_hard_denied"), r.reasons
        assert r.allowed, (fl, r.reasons)
        pg = g.validate_pregame_ticket({"ticket_id": "T", "stake": 1.0, "model_floor": fl, "legs": legs}, require_cash=False)
        assert pg.allowed, (fl, pg.reasons)


def test_prot_yes_still_subject_to_spread_negative_edge_and_filler_guards():
    wide = leg("KXNBAPTSPROT-26DEC26LALGSW-LALLJAMES23-15", ask=0.92, side_bid=0.85)
    r = g.validate_oos_tier_gate({"model_floor": 0.85, "legs": [wide]}, legs=[wide], model_floor=0.85)
    assert not r.allowed and has(r, "oos_spread_exceeds_4c"), r.reasons
    neg = leg("KXNBAREBPROT-26DEC26LALGSW-LALLJAMES23-6", ask=0.92, mp=0.88)
    pg = g.validate_pregame_ticket({"ticket_id": "T", "stake": 1.0, "model_floor": 0.85,
                                    "legs": [neg, leg("KXNBAREB-26DEC26BOSNYK-BOSJTATUM0-6", side="no", ask=0.92)]})
    assert not pg.allowed and has(pg, "negative_edge"), pg.reasons
    filler = leg("KXNBAPTSPROT-26DEC26MIACHI-MIACC5-10", ask=0.95, mp=None)
    pg = g.validate_pregame_ticket({"ticket_id": "T", "stake": 1.0,
                                    "legs": [filler, leg("KXNBAREB-26DEC26BOSNYK-BOSJTATUM0-6", side="no", ask=0.92)]})
    assert not pg.allowed and has(pg, "unmodeled_prot_yes_filler"), pg.reasons


def test_prot_suffix_still_stripped_for_exposure_identity():
    a = leg("KXNBAPTSPROT-26DEC26LALGSW-LALLJAMES23-15")
    b = leg("KXNBAPTS-26DEC26LALGSW-LALLJAMES23-15")
    assert g.canonical_player_market_key(a) == g.canonical_player_market_key(b)
    prior = [{"ticket_id": "P1", "legs": [dict(b, side="yes")]},
             {"ticket_id": "P2", "legs": [dict(b, side="yes")]}]
    r = g.validate_wave_exposure([a], prior_wave_tickets=prior, max_wave_exposure_per_leg=2)
    assert not r.allowed, r.reasons


def test_protected_picks_default_moves_yes_legs_with_supplied_prot_market():
    yes = leg("KXNBAPTS-26DEC26LALGSW-LALLJAMES23-15",
              prot_ticker="KXNBAPTSPROT-26DEC26LALGSW-LALLJAMES23-15")
    no = leg("KXNBAREB-26DEC26BOSNYK-BOSJTATUM0-6", side="no",
             prot_ticker="KXNBAREBPROT-26DEC26BOSNYK-BOSJTATUM0-6")
    out, notes = pc.apply_protected_picks_default([yes, no])
    assert out[0]["ticker"] == "KXNBAPTSPROT-26DEC26LALGSW-LALLJAMES23-15"
    assert out[0]["series"] == "KXNBAPTSPROT" and out[0]["protected_picks"] is True
    assert out[0]["std_ticker"] == "KXNBAPTS-26DEC26LALGSW-LALLJAMES23-15"
    assert out[1]["ticker"] == "KXNBAREB-26DEC26BOSNYK-BOSJTATUM0-6"  # pure NO untouched
    assert notes and pc.PROTECTED_PICKS_YES_DEFAULT is True


def test_protected_picks_default_derives_only_when_prot_available_and_can_be_disabled():
    yes = leg("KXNBAREB-26DEC26BOSNYK-BOSJTATUM0-6")
    out, _ = pc.apply_protected_picks_default([yes])
    assert out[0]["ticker"] == yes["ticker"]  # no known PROT market: unchanged
    out, _ = pc.apply_protected_picks_default([dict(yes, prot_available=True)])
    assert out[0]["ticker"] == "KXNBAREBPROT-26DEC26BOSNYK-BOSJTATUM0-6"
    out, _ = pc.apply_protected_picks_default([dict(yes, prot_available=True)], enabled=False)
    assert out[0]["ticker"] == yes["ticker"]
    out, _ = pc.apply_protected_picks_default([yes], prot_ticker_map={yes["ticker"]: "KXNBAREBPROT-26DEC26BOSNYK-BOSJTATUM0-6"})
    assert out[0]["ticker"] == "KXNBAREBPROT-26DEC26BOSNYK-BOSJTATUM0-6"


def test_place_combo_logs_protected_picks_when_yes_leg_moved_to_prot(tmp_path):
    legs = [_prot_std(1), _prot_std(2)]
    res = tp._dry(legs, tmp_path)
    assert res.protected_picks is True, (res.reasons, res.notes)
    assert any("protected_picks default: YES" in n for n in res.notes), res.notes
    assert not any("oos_prot_yes_hard_denied" in r for r in res.reasons), res.reasons


def _prot_std(i):
    l = tp._leg(i, p=0.95, ask=0.80, team="BOS", tip=tp.TIP)
    l["prot_available"] = True
    return l


def test_place_combo_pure_no_slip_keeps_protected_false(tmp_path):
    legs = [dict(tp._leg(1, p=0.95, ask=0.80, team="BOS", tip=tp.TIP), side="no", prot_available=True),
            dict(tp._leg(2, p=0.95, ask=0.80, team="NYK", tip=tp.TIP), side="no", prot_available=True)]
    res = tp._dry(legs, tmp_path)
    assert res.protected_picks is False


# ------------------------------------------------------------ late news gate

NBA_A = "KXNBAPTS-26DEC26LALGSW-LALLJAMES23-15"
NBA_B = "KXNBAREB-26DEC26BOSNYK-BOSJTATUM0-6"
NHL_A = "KXNHLPTS-26DEC26PITCAR-CARJSTAAL11-2"


def _reports(minutes_before_tip):
    ts = (TIP - timedelta(minutes=minutes_before_tip)).isoformat()
    return {"nba": {"reported_at": ts}, "nhl": {"reported_at": ts}, "nfl": {"reported_at": ts}}


def _late(legs, now, **kw):
    kw.setdefault("injury_reports", _reports(30))
    kw.setdefault("load_repo_data", False)
    return g.validate_late_news_gate({"legs": legs}, legs, now=now, **kw)


def test_late_news_blocks_hours_before_tip():
    legs = [leg(NBA_A), leg(NBA_B, side="no")]
    r = _late(legs, TIP - timedelta(hours=5), injury_reports=_reports(330))
    assert not r.allowed and has(r, "late_injury_report_window_not_open"), r.reasons


def test_late_news_blocks_missing_report_and_missing_tip():
    legs = [leg(NBA_A), leg(NBA_B)]
    r = _late(legs, TIP - timedelta(minutes=40), injury_reports={})
    assert not r.allowed and has(r, "late_injury_report_missing"), r.reasons
    legs = [leg(NBA_A, tip=None), leg(NBA_B)]
    r = _late(legs, TIP - timedelta(minutes=40))
    assert not r.allowed and has(r, "late_injury_tip_missing"), r.reasons


def test_late_news_blocks_early_or_stale_report_inside_window():
    legs = [leg(NBA_A), leg(NBA_B)]
    # inside T-90, but the newest report is the morning one (issued before T-90)
    r = _late(legs, TIP - timedelta(minutes=30), injury_reports=_reports(300))
    assert not r.allowed and has(r, "late_injury_report_not_late"), r.reasons


def test_late_news_passes_when_late_report_confirmed():
    legs = [leg(NBA_A), leg(NBA_B, side="no")]
    r = _late(legs, TIP - timedelta(minutes=30), injury_reports=_reports(45))
    assert r.allowed, r.reasons


def test_late_news_owner_override_requires_reason():
    legs = [leg(NBA_A), leg(NBA_B)]
    now = TIP - timedelta(hours=5)
    r = _late(legs, now, allow_early_placement=True, early_placement_reason="  ")
    assert not r.allowed
    r = _late(legs, now, allow_early_placement=True,
              early_placement_reason="Blaine t3154u: place one now")
    assert r.allowed and any("late_news override" in w for w in r.warnings), (r.reasons, r.warnings)
    assert r.metrics["late_news_override"] is True


def test_nhl_goalies_block_when_unconfirmed_and_pass_when_confirmed():
    legs = [leg(NHL_A, side="no", sport="nhl"), leg(NBA_A)]
    now = TIP - timedelta(minutes=30)
    r = _late(legs, now, nhl_goalie_confirmations={
        "PIT@CAR": {"away_status": "CONFIRMED", "home_status": "LIKELY"}})
    assert not r.allowed and has(r, "nhl_starting_goalies_unconfirmed"), r.reasons
    r = _late(legs, now, nhl_goalie_confirmations={})
    assert not r.allowed and has(r, "nhl_starting_goalies_unconfirmed"), r.reasons
    r = _late(legs, now, nhl_goalie_confirmations={
        "26DEC26PITCAR": {"away_status": "CONFIRMED", "home_status": "CONFIRMED"}})
    assert r.allowed, r.reasons
    r = _late(legs, now, nhl_goalie_confirmations={"PIT@CAR": {"confirmed": True}})
    assert r.allowed, r.reasons


def test_nhl_goalies_owner_override_with_reason():
    legs = [leg(NHL_A, side="no", sport="nhl"), leg(NBA_A)]
    now = TIP - timedelta(minutes=30)
    r = _late(legs, now, nhl_goalie_confirmations={}, allow_early_placement=True,
              early_placement_reason="Blaine asked to place now")
    assert r.allowed, r.reasons


def test_no_nhl_legs_skips_goalie_check():
    legs = [leg(NBA_A), leg(NBA_B)]
    r = _late(legs, TIP - timedelta(minutes=30), nhl_goalie_confirmations={})
    assert r.allowed, r.reasons


def test_pregame_gate_and_place_combo_enforce_late_news(tmp_path):
    legs = [leg(NBA_A), leg(NBA_B, side="no")]
    t = {"ticket_id": "LN", "stake": 1.0, "legs": legs}
    r = g.validate_pregame_ticket(t, enforce_late_news_gate=True, late_news_now=TIP - timedelta(hours=6),
                                  injury_reports=_reports(400))
    assert not r.allowed and has(r, "late_injury_report_window_not_open"), r.reasons
    r = g.validate_pregame_ticket(t, enforce_late_news_gate=True, late_news_now=TIP - timedelta(hours=6),
                                  injury_reports=_reports(400), allow_early_placement=True,
                                  early_placement_reason="Blaine asked now")
    assert not has(r, "late_injury"), r.reasons
    # place_combo wiring: explicit enforcement refuses before any client call.
    res = tp._dry(legs, tmp_path, enforce_late_news_gate=True, now=TIP - timedelta(hours=6),
                  injury_reports=_reports(400))
    assert not res.allowed and any("late_injury_report_window_not_open" in x for x in res.reasons), res.reasons
    res = tp._dry(legs, tmp_path, enforce_late_news_gate=True, now=TIP - timedelta(minutes=30),
                  injury_reports=_reports(45))
    assert not any("late_injury" in x for x in res.reasons), res.reasons
    res = tp._dry(legs, tmp_path, enforce_late_news_gate=True, now=TIP - timedelta(hours=6),
                  injury_reports=_reports(400), allow_early_placement=True,
                  early_placement_reason="Blaine asked to place now")
    assert not any("late_injury" in x for x in res.reasons), res.reasons
    nhl = [leg(NHL_A, side="no", sport="nhl"), leg(NBA_A)]
    res = tp._dry(nhl, tmp_path, enforce_late_news_gate=True, now=TIP - timedelta(minutes=30),
                  injury_reports=_reports(45), nhl_goalie_confirmations={})
    assert not res.allowed and any("nhl_starting_goalies_unconfirmed" in x for x in res.reasons), res.reasons


def test_cli_has_early_placement_flags():
    ap = pc.build_arg_parser()
    a = ap.parse_args(["--legs-json", "x.json"])
    assert a.allow_early_placement is False and a.early_placement_reason is None
    a = ap.parse_args(["--legs-json", "x.json", "--allow-early-placement",
                       "--early-placement-reason", "Blaine asked"])
    assert a.allow_early_placement is True and a.early_placement_reason == "Blaine asked"


def test_repo_loaders_read_saved_reports_and_goalies():
    from datetime import date
    reps = g.load_repo_injury_reports([date(2026, 12, 26)])
    assert "nba" in reps and "nba_official" in reps["nba"]["source"]
    goalies = g.load_repo_nhl_goalies([date(2026, 12, 26)])
    assert goalies and all("home_status" in v for v in goalies.values())
