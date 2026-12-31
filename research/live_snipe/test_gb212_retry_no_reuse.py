"""GB-212: a retry of an unfilled ladder tier must rebuild with the full eligible leg set.

Dec 30 2026 AM: the 500x and 1000x tiers failed (SSL timeout / unfilled quote). On the retry,
leg_policy_v2.screen() rejected 12-13 NO spread/total legs each with "NO contract already on
another ticket" because the sibling tiers of the same ladder (50x/100x/250x) had filled and
were recorded in data/real_bets. The retries filled with only 4-5 YES legs.
"""
import json

from research.live_snipe import leg_policy_v2 as v

SLATE = "2026-12-30"
NO_LEG = {"ticker": "KXNCAAMBSPREAD-26DEC30ARMYHC-ARMY24", "side": "no"}
OTHER_LADDER_NO = {"ticker": "KXNHLTEAMTOTAL-26DEC30BUFFLA-BUF6", "side": "no"}


def _write(d, name, ticket, legs):
    (d / name).write_text(json.dumps({"ticket": ticket, "decision": "PLACED", "placed": True, "legs": legs}))


def _setup(tmp_path):
    # Sibling tiers of the D30_AM ladder filled with the shared NO spread leg.
    for tier in ("50X", "100X", "250X"):
        _write(tmp_path, "2026-12-30_D30_AM_%s.json" % tier, "D30_AM_%s" % tier, [NO_LEG])
    # A different ladder holds another NO contract; that restriction must stay.
    _write(tmp_path, "2026-12-29_D29_NBANHL_50X.json", "D29_NBANHL_50X", [OTHER_LADDER_NO])
    return tmp_path


def _no_key(l):
    return ("no", "-".join(v.parts(l)[:3]))


def test_retry_of_same_ladder_keeps_sibling_no_legs(tmp_path):
    d = _setup(tmp_path)
    prior = v.prior_usage(d, SLATE, ladder_label="D30_AM")
    assert not prior.get(_no_key(NO_LEG)), "sibling tier of the same ladder must not block its NO legs"
    assert prior.get(_no_key(OTHER_LADDER_NO)), "NO legs from a different ladder stay blocked"


def test_retry_label_with_retry_suffix_keeps_sibling_no_legs(tmp_path):
    d = _setup(tmp_path)
    prior = v.prior_usage(d, SLATE, ladder_label="D30_AM_RETRY1")
    assert not prior.get(_no_key(NO_LEG))


def test_new_ladder_still_sees_other_ladder_no_legs(tmp_path):
    d = _setup(tmp_path)
    prior = v.prior_usage(d, SLATE, ladder_label="D30_RERUN")
    assert prior.get(_no_key(NO_LEG))
    legacy = v.prior_usage(d, SLATE)
    assert legacy.get(_no_key(NO_LEG))


def test_screen_retry_does_not_drop_spread_no(tmp_path):
    d = _setup(tmp_path)
    key = _no_key(NO_LEG)
    before = v.prior_usage(d, SLATE)  # old behaviour: sibling tiers count
    after = v.prior_usage(d, SLATE, ladder_label="D30_AM")
    assert before.get(key) and not after.get(key)
    leg = dict(NO_LEG, sport="NCAAB", side_ask=0.90, side_bid=0.89)
    reason = "NO contract already on another ticket"
    cfg = v.load_cfg()
    _, allowed = v.screen([dict(leg)], cfg, SLATE, {}, prior=before)
    assert not any(reason in r for x in allowed for r in x["reasons"])
    strict = dict(cfg, allow_no_reuse_across_ladders=False)
    _, dropped_before = v.screen([dict(leg)], strict, SLATE, {}, prior=before)
    _, dropped_after = v.screen([dict(leg)], strict, SLATE, {}, prior=after)
    assert any(reason in r for x in dropped_before for r in x["reasons"])
    assert not any(reason in r for x in dropped_after for r in x["reasons"])


def test_ladder_family():
    assert v.ladder_family("D30_AM_500X") == "D30_AM"
    assert v.ladder_family("D30_AM_1000X_TOPUP2") == "D30_AM"
    assert v.ladder_family("D30_AM") == "D30_AM"
    assert v.ladder_family("D30_RERUN_50X") == "D30_RERUN"
