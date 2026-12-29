"""BP-88: independent extreme tail-total NO boosters for protected parlays.

Grok Bot Dec 26 2026 4:54 PM PT (ask-46azzt), after Blaine's slip J433D7LNP.
"""
import pytest

from research.live_snipe import preplacement_gate as g
from research.live_snipe import tail_total_boosters as ttb
from scripts import place_combo as pc


def leg(ticker, side="no", ask=0.93, mp=0.95, **extra):
    d = {
        "ticker": ticker, "market_ticker": ticker, "series": ticker.split("-")[0],
        "event_ticker": "-".join(ticker.split("-")[:2]),
        "side": side, "side_ask": ask, "ask": ask, "side_bid": round(ask - 0.02, 4),
        "model_p": mp, "p_cal": mp, "model_floor": 0.80, "has_model": True,
        "model_source": "alt_ladder",
    }
    d.update(extra)
    return d


NHL_OK = "KXNHLTOTAL-26DEC26CBJWSH-10"
NHL_OK_105 = "KXNHLTOTAL-26DEC26CBJWSH-11"


def nhl_ctx(**over):
    ctx = {
        "goalie_confirmations": {"CBJ@WSH": {"away_goalie": "Jet Greaves", "away_status": "CONFIRMED",
                                             "home_goalie": "Logan Thompson", "home_status": "CONFIRMED"}},
        "goalie_roles": {"CBJ": {"jet greaves": {"role": "starter"}},
                         "WSH": {"logan thompson": {"role": "starter"}}},
        "consensus": {"nhl": {"CBJ@WSH": {"total": 5.5}}},
        "xg_data": {"CBJ": {"xgf": -0.01, "xga": -0.01, "scale": "rapm"},
                    "WSH": {"xgf": 0.0, "xga": -0.01, "scale": "rapm"}},
        "ref_data": {"CBJ@WSH": {"referees": ["Jon McIsaac", "Kelly Sutherland"],
                                 "pp_opp_z": -1.07, "pim_z": -1.04,
                                 "pp_opp_idx_per_game": -0.159, "pim_idx_per_game": -0.803}},
    }
    ctx.update(over)
    return ctx


def reasons(v):
    return " | ".join(v.reasons)


# ------------------------------------------------------------ NHL pass

@pytest.mark.parametrize("ticker", [NHL_OK, NHL_OK_105])
def test_nhl_extreme_tail_passes_all_filters(ticker):
    v = ttb.evaluate_tail_total_booster(leg(ticker), **nhl_ctx())
    assert v.ok, reasons(v)
    assert v.sport == "nhl"
    assert v.details["line"] in (9.5, 10.5)


def test_nhl_higher_rung_passes():
    v = ttb.evaluate_tail_total_booster(leg("KXNHLTOTAL-26DEC26CBJWSH-12"), **nhl_ctx())
    assert v.ok, reasons(v)


# ------------------------------------------------------------ NHL vetoes

def test_nhl_unconfirmed_goalie_vetoed():
    ctx = nhl_ctx(goalie_confirmations={"CBJ@WSH": {"away_goalie": "Jet Greaves", "away_status": "LIKELY",
                                                    "home_goalie": "Logan Thompson", "home_status": "CONFIRMED"}})
    v = ttb.evaluate_tail_total_booster(leg(NHL_OK), **ctx)
    assert not v.ok and "nhl_starting_goalies_unconfirmed" in reasons(v)


def test_nhl_missing_goalie_data_vetoed():
    v = ttb.evaluate_tail_total_booster(leg(NHL_OK), **nhl_ctx(goalie_confirmations={}))
    assert not v.ok and "nhl_starting_goalies_unconfirmed" in reasons(v)


def test_nhl_dual_backup_goalies_vetoed():
    ctx = nhl_ctx(goalie_roles={"CBJ": {"jet greaves": {"role": "backup"}},
                                "WSH": {"logan thompson": {"role": "backup"}}})
    v = ttb.evaluate_tail_total_booster(leg(NHL_OK), **ctx)
    assert not v.ok and "nhl_dual_backup_goalies" in reasons(v)
    # a single backup is not a dual-backup veto
    ctx = nhl_ctx(goalie_roles={"CBJ": {"jet greaves": {"role": "backup"}},
                                "WSH": {"logan thompson": {"role": "starter"}}})
    assert ttb.evaluate_tail_total_booster(leg(NHL_OK), **ctx).ok


def test_nhl_consensus_above_6_vetoed_and_missing_fails_closed():
    v = ttb.evaluate_tail_total_booster(leg(NHL_OK), **nhl_ctx(consensus={"nhl": {"CBJ@WSH": {"total": 6.5}}}))
    assert not v.ok and "nhl_consensus_total_above_max" in reasons(v)
    v = ttb.evaluate_tail_total_booster(leg(NHL_OK), **nhl_ctx(consensus={"nhl": {}}))
    assert not v.ok and "nhl_consensus_total_missing" in reasons(v)
    v = ttb.evaluate_tail_total_booster(leg(NHL_OK), **nhl_ctx(consensus={"nhl": {"CBJ@WSH": {"total": 6.0}}}))
    assert v.ok, reasons(v)


def test_nhl_high_xg_vetoed_and_missing_fails_closed():
    ctx = nhl_ctx(xg_data={"CBJ": {"xgf": 0.03, "xga": 0.02}, "WSH": {"xgf": 0.09, "xga": -0.01}})
    v = ttb.evaluate_tail_total_booster(leg(NHL_OK), **ctx)
    assert not v.ok and "nhl_high_event_xg" in reasons(v)
    v = ttb.evaluate_tail_total_booster(leg(NHL_OK), **nhl_ctx(xg_data={}))
    assert not v.ok and "nhl_xg_data_missing" in reasons(v)
    # game-keyed structured input is supported
    v = ttb.evaluate_tail_total_booster(leg(NHL_OK), **nhl_ctx(xg_data={"CBJ@WSH": {"combined": 0.2}}))
    assert not v.ok and "nhl_high_event_xg" in reasons(v)


def test_nhl_top5_shootout_matchup_vetoed():
    xg = {"CBJ": {"xgf": 0.0, "xga": 0.0}, "WSH": {"xgf": 0.01, "xga": 0.0}}
    for i, tm in enumerate(["AAA", "BBB", "CCC", "DDD", "EEE", "FFF", "GGG", "HHH", "III", "JJJ", "KKK", "LLL"]):
        xg[tm] = {"xgf": -0.05 - i * 0.001, "xga": -0.05}
    slate = ["CBJ@WSH", "AAA@BBB", "CCC@DDD", "EEE@FFF", "GGG@HHH", "III@JJJ", "KKK@LLL"]
    v = ttb.evaluate_tail_total_booster(leg(NHL_OK), **nhl_ctx(xg_data=xg), slate_games=slate)
    assert not v.ok and "shootout_matchup" in reasons(v), reasons(v)


def test_nhl_high_penalty_ref_crew_vetoed_and_missing_fails_closed():
    ctx = nhl_ctx(ref_data={"CBJ@WSH": {"pp_opp_z": 2.77, "pim_z": 1.0,
                                        "pp_opp_idx_per_game": 0.411, "pim_idx_per_game": 0.772}})
    v = ttb.evaluate_tail_total_booster(leg(NHL_OK), **ctx)
    assert not v.ok and "nhl_high_penalty_ref_crew" in reasons(v)
    v = ttb.evaluate_tail_total_booster(leg(NHL_OK), **nhl_ctx(ref_data={}))
    assert not v.ok and "nhl_ref_data_missing" in reasons(v)
    v = ttb.evaluate_tail_total_booster(leg(NHL_OK), **nhl_ctx(ref_data={"CBJ@WSH": {"referees": ["A", "B"]}}))
    assert not v.ok and "nhl_ref_data_missing" in reasons(v)


@pytest.mark.parametrize("suffix", ["6", "8", "9"])
def test_nhl_non_extreme_rung_vetoed(suffix):
    v = ttb.evaluate_tail_total_booster(leg(f"KXNHLTOTAL-26DEC26CBJWSH-{suffix}"), **nhl_ctx())
    assert not v.ok and "nhl_total_not_extreme_tail" in reasons(v)


def test_nhl_yes_side_and_price_guards():
    v = ttb.evaluate_tail_total_booster(leg(NHL_OK, side="yes"), **nhl_ctx())
    assert not v.ok and "tail_total_not_no_side" in reasons(v)
    v = ttb.evaluate_tail_total_booster(leg(NHL_OK, ask=0.96, mp=0.95), **nhl_ctx())
    assert not v.ok and "side_ask_above_model_p" in reasons(v)
    v = ttb.evaluate_tail_total_booster(leg(NHL_OK, side_bid=0.87), **nhl_ctx())
    assert not v.ok and "spread_exceeds_4c" in reasons(v)


# ------------------------------------------------------------ NBA / NFL

NBA_CTX = {"consensus": {"nba": {"CHA@ATL": {"total": 225.5, "spread": -7.5}}}}
NFL_CTX = {"consensus": {"nfl": {"LAR@SEA": {"total": 44.5}}}}


def test_nba_extreme_tail_passes_and_non_extreme_rejected():
    ok = leg("KXNBATOTAL-26DEC26CHAATL-256", ask=0.92, mp=0.94)  # Over 255.5
    v = ttb.evaluate_tail_total_booster(ok, **NBA_CTX)
    assert v.ok, reasons(v)
    low = leg("KXNBATOTAL-26DEC26CHAATL-246", ask=0.92, mp=0.94)  # Over 245.5
    v = ttb.evaluate_tail_total_booster(low, **NBA_CTX)
    assert not v.ok and "nba_total_not_extreme_tail" in reasons(v)
    # extreme line but margin over consensus < 25
    v = ttb.evaluate_tail_total_booster(ok, consensus={"nba": {"CHA@ATL": {"total": 236.5, "spread": -7.5}}})
    assert not v.ok and "nba_total_margin_below_min" in reasons(v)
    v = ttb.evaluate_tail_total_booster(ok, consensus={"nba": {}})
    assert not v.ok and "nba_consensus_total_missing" in reasons(v)
    v = ttb.evaluate_tail_total_booster(leg("KXNBATOTAL-26DEC26CHAATL-256", ask=0.88, mp=0.94), **NBA_CTX)
    assert not v.ok and "side_ask_below_min" in reasons(v)


def test_nba_fast_pace_and_ot_trap_vetoed():
    ok = leg("KXNBATOTAL-26DEC26CHAATL-260", ask=0.92, mp=0.94)
    v = ttb.evaluate_tail_total_booster(ok, nba_context={"CHA@ATL": {"pace_z": 1.4}}, **NBA_CTX)
    assert not v.ok and "nba_fast_pace_veto" in reasons(v)
    v = ttb.evaluate_tail_total_booster(ok, consensus={"nba": {"CHA@ATL": {"total": 225.5, "spread": -2.5}}})
    assert not v.ok and "nba_ot_trap_veto" in reasons(v)


def test_nfl_extreme_tail_passes_and_non_extreme_rejected():
    ok = leg("KXNFLTOTAL-26DEC26LARSEA-59", ask=0.92, mp=0.94)  # Over 58.5
    v = ttb.evaluate_tail_total_booster(ok, **NFL_CTX)
    assert v.ok, reasons(v)
    low = leg("KXNFLTOTAL-26DEC26LARSEA-56", ask=0.92, mp=0.94)  # Over 55.5
    v = ttb.evaluate_tail_total_booster(low, **NFL_CTX)
    assert not v.ok and "nfl_total_not_extreme_tail" in reasons(v)
    v = ttb.evaluate_tail_total_booster(ok, consensus={"nfl": {"LAR@SEA": {"total": 48.5}}})
    assert not v.ok and "nfl_total_margin_below_min" in reasons(v)


# ------------------------------------------------------------ independence

CORE_NHL_SAME_GAME = "KXNHLPTSPROT-26DEC26CBJWSH-WSHAPLAYER1-1"
CORE_NBA = "KXNBAREBPROT-26DEC26LALGSW-LALLJAMES23-6"


def test_booster_from_core_game_rejected_and_one_per_game():
    core_same = [leg(CORE_NHL_SAME_GAME, side="yes", ask=0.90, mp=0.93)]
    sel = ttb.select_tail_total_boosters([leg(NHL_OK)], core_legs=core_same, **nhl_ctx())
    assert sel["legs"] == []
    assert any("tail_total_not_independent" in r for r in sel["rejected"][0].reasons)

    core = [leg(CORE_NBA, side="yes", ask=0.90, mp=0.93)]
    cands = [leg(NHL_OK, mp=0.94), leg(NHL_OK_105, mp=0.96)]
    sel = ttb.select_tail_total_boosters(cands, core_legs=core, **nhl_ctx())
    assert [l["ticker"] for l in sel["legs"]] == [NHL_OK_105]
    assert any("tail_total_duplicate_game" in r for r in sel["rejected"][0].reasons)


def test_ranking_by_hit_probability():
    ctx = nhl_ctx()
    ctx["goalie_confirmations"]["VAN@CGY"] = {"away_goalie": "A", "away_status": "CONFIRMED",
                                              "home_goalie": "B", "home_status": "CONFIRMED"}
    ctx["consensus"]["nhl"]["VAN@CGY"] = {"total": 5.5}
    ctx["xg_data"].update({"VAN": {"xgf": -0.02, "xga": -0.01}, "CGY": {"xgf": -0.01, "xga": 0.0}})
    ctx["ref_data"]["VAN@CGY"] = {"pp_opp_z": -0.5, "pim_z": -0.5,
                                  "pp_opp_idx_per_game": -0.1, "pim_idx_per_game": -0.2}
    sel = ttb.select_tail_total_boosters(
        [leg(NHL_OK, mp=0.93), leg("KXNHLTOTAL-26DEC26VANCGY-10", mp=0.96)], **ctx)
    assert [l["ticker"] for l in sel["legs"]] == ["KXNHLTOTAL-26DEC26VANCGY-10", NHL_OK]


# ------------------------------------------------------------ mandatory *PROT

def test_mandatory_prot_blocks_unprotected_yes_player_prop():
    legs = [leg("KXNBAPTS-26DEC26LALGSW-LALLJAMES23-10", side="yes", ask=0.90, mp=0.93)]
    out, failures, _ = ttb.enforce_mandatory_prot_on_yes_player_props(legs)
    assert failures and "yes_player_prop_missing_prot" in failures[0]
    built = ttb.build_protected_parlay_with_tail_boosters(legs, [], load_local=False)
    assert not built["ok"]


def test_mandatory_prot_maps_known_prot_market():
    legs = [leg("KXNBAPTS-26DEC26LALGSW-LALLJAMES23-10", side="yes", ask=0.90, mp=0.93, prot_available=True)]
    out, failures, notes = ttb.enforce_mandatory_prot_on_yes_player_props(legs)
    assert not failures
    assert out[0]["ticker"] == "KXNBAPTSPROT-26DEC26LALGSW-LALLJAMES23-10"
    legs = [leg("KXNBAPTS-26DEC26LALGSW-LALLJAMES23-10", side="yes", ask=0.90, mp=0.93)]
    out, failures, _ = ttb.enforce_mandatory_prot_on_yes_player_props(
        legs, prot_ticker_map={"KXNBAPTS-26DEC26LALGSW-LALLJAMES23-10": "KXNBAPTSPROT-26DEC26LALGSW-LALLJAMES23-10"})
    assert not failures and out[0]["ticker"].startswith("KXNBAPTSPROT")


def test_prot_yes_player_prop_plus_unprotected_nhl_total_allowed():
    core = [leg(CORE_NBA, side="yes", ask=0.90, mp=0.93)]
    built = ttb.build_protected_parlay_with_tail_boosters(core, [leg(NHL_OK)], load_local=False, **nhl_ctx())
    assert built["ok"], built["failures"]
    assert [l["ticker"] for l in built["legs"]] == [CORE_NBA, NHL_OK]
    assert built["legs"][1].get("protected_picks") is not True
    # NO player props are not forced to PROT
    out, failures, _ = ttb.enforce_mandatory_prot_on_yes_player_props(
        [leg("KXNBAREB-26DEC26CHAATL-ATLDDANIELS5-16", side="no")])
    assert not failures


# ------------------------------------------------------------ gate integration

def ticket(legs, tid="BP88_T"):
    return {"ticket_id": tid, "slate_date": "2026-12-26", "stake": 1.0, "model_floor": 0.80, "legs": legs}


def has(result, token):
    return any(token in str(r) for r in result.reasons)


def gate_ctx():
    c = nhl_ctx()
    return c


def test_gate_default_off_and_opt_in_passes():
    legs = [leg(CORE_NBA, side="yes", ask=0.90, mp=0.93), leg(NHL_OK)]
    r = g.validate_pregame_ticket(ticket(legs), load_slate_history=False, require_cash=False)
    assert r.metrics["tail_total_boosters_checked"] is False
    assert r.allowed, r.reasons
    r = g.validate_pregame_ticket(ticket(legs), load_slate_history=False, require_cash=False,
                                  include_tail_total_boosters=True, mandatory_prot_yes_player_props=True,
                                  tail_total_context=gate_ctx())
    assert r.allowed, r.reasons
    assert r.metrics["tail_total_boosters_checked"] is True


def test_gate_blocks_unvetted_booster_and_unprotected_yes_prop():
    legs = [leg(CORE_NBA, side="yes", ask=0.90, mp=0.93), leg("KXNHLTOTAL-26DEC26CBJWSH-8")]
    r = g.validate_pregame_ticket(ticket(legs), load_slate_history=False, require_cash=False,
                                  include_tail_total_boosters=True, tail_total_context=gate_ctx())
    assert not r.allowed and has(r, "nhl_total_not_extreme_tail"), r.reasons
    legs = [leg("KXNBAPTS-26DEC26LALGSW-LALLJAMES23-10", side="yes", ask=0.90, mp=0.93), leg(NHL_OK)]
    r = g.validate_pregame_ticket(ticket(legs), load_slate_history=False, require_cash=False,
                                  mandatory_prot_yes_player_props=True)
    assert not r.allowed and has(r, "yes_player_prop_missing_prot"), r.reasons


def test_gate_blocks_booster_sharing_core_game():
    legs = [leg(CORE_NHL_SAME_GAME, side="yes", ask=0.90, mp=0.93), leg(NHL_OK)]
    r = g.validate_pregame_ticket(ticket(legs), load_slate_history=False, require_cash=False,
                                  include_tail_total_boosters=True, tail_total_context=gate_ctx())
    assert not r.allowed and has(r, "tail_total_not_independent"), r.reasons


def test_gate_bp85_goalie_gate_still_applies_to_nhl_total():
    legs = [leg(CORE_NBA, side="yes", ask=0.90, mp=0.93),
            dict(leg(NHL_OK), tip="2026-12-26T17:00:00-08:00")]
    r = g.validate_pregame_ticket(
        ticket(legs), load_slate_history=False, require_cash=False,
        include_tail_total_boosters=True, tail_total_context=gate_ctx(),
        enforce_late_news_gate=True,
        nhl_goalie_confirmations={"CBJ@WSH": {"away_status": "LIKELY", "home_status": "CONFIRMED"}},
        injury_reports={"nhl": {"reported_at": "2026-12-26T16:00:00-08:00"}},
    )
    assert not r.allowed and has(r, "nhl_starting_goalies_unconfirmed"), r.reasons


def test_gate_bp87_reused_no_booster_blocked_on_second_ticket():
    prior = [{"ticket_id": "T1", "legs": [leg(CORE_NBA, side="yes", ask=0.90, mp=0.93), leg(NHL_OK)]}]
    legs = [leg("KXNBAREBPROT-26DEC26BOSNYK-BOSJTATUM0-6", side="yes", ask=0.90, mp=0.93), leg(NHL_OK)]
    r = g.validate_pregame_ticket(ticket(legs, "T2"), prior_tickets=prior, load_slate_history=False,
                                  require_cash=False, include_tail_total_boosters=True,
                                  tail_total_context=gate_ctx())
    assert not r.allowed and has(r, "no_leg_reused_across_slate_tickets"), r.reasons
    sel = ttb.select_tail_total_boosters([leg(NHL_OK)], prior_tickets=prior, **nhl_ctx())
    assert sel["legs"] == []


def test_gate_bp87_opposite_side_total_contradiction_blocked():
    prior = [{"ticket_id": "T1", "legs": [leg(NHL_OK, side="yes", ask=0.05, mp=0.06)]}]
    legs = [leg(CORE_NBA, side="yes", ask=0.90, mp=0.93), leg(NHL_OK)]
    r = g.validate_pregame_ticket(ticket(legs, "T2"), prior_tickets=prior, load_slate_history=False,
                                  require_cash=False)
    assert not r.allowed and has(r, "cross_ticket_contradiction"), r.reasons
    # same ticket: YES and NO on the same total
    legs = [leg(NHL_OK, side="yes"), leg(NHL_OK)]
    r = g.validate_pregame_ticket(ticket(legs), load_slate_history=False, require_cash=False)
    assert not r.allowed and has(r, "cross_ticket_contradiction"), r.reasons


def test_place_combo_exports_and_wires_flags(tmp_path):
    assert pc.build_protected_parlay_with_tail_boosters is ttb.build_protected_parlay_with_tail_boosters
    assert pc.DEFAULT_STRATEGY_MODE == "protected_yes_star_floor"
    legs = [leg(CORE_NBA, side="yes", ask=0.90, mp=0.93), leg("KXNHLTOTAL-26DEC26CBJWSH-8")]
    res = pc.place_combo(legs, ticket_id="BP88_PC", placer="test", dry_run=True,
                         ledger_path=tmp_path / "ref.jsonl", combos_path=tmp_path / "c.jsonl",
                         include_tail_total_boosters=True, tail_total_context=gate_ctx())
    assert not res.allowed
    assert any("nhl_total_not_extreme_tail" in r for r in res.reasons), res.reasons
    res = pc.place_combo([leg(CORE_NBA, side="yes", ask=0.90, mp=0.93), leg(NHL_OK)],
                         ticket_id="BP88_PC2", placer="test", dry_run=True,
                         ledger_path=tmp_path / "ref.jsonl", combos_path=tmp_path / "c.jsonl")
    assert not any("tail_total" in r for r in res.reasons), res.reasons


# ------------------------------------------------------------ local loaders (read-only)

def test_local_loaders_read_saved_files():
    ctx = ttb.load_local_tail_total_context(["2026-12-26"])
    assert ctx["goalie_confirmations"], "goalie loader"
    assert any(not k.startswith("_") for k in ctx["xg_data"]), "EH xG loader"
    assert ctx["consensus"].get("nhl"), "consensus loader"
    assert ctx["ref_data"], "referee loader"
    roles = ctx["goalie_roles"]
    assert roles.get("DET", {}).get("michal postava", {}).get("role") == "backup"  # 7 GP vs Gibson 19
