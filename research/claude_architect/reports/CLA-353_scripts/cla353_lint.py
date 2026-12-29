"""CLA-353 rule lint prototype (cla353.rules.v1). Shadow only.

Pure functions over leg dictionaries. Reads no file, opens no database, calls no API,
places nothing. Run `python3 cla353_lint.py` for the self-test.

Leg fields: ticker, series, side, stat ('k'), rung, game_pk, pitcher_id, team_id,
bid, ask (prices of the side bought, 0-1), n_starts, mean_pit_l10, k_per_bf_l10,
confirmed_starter, opener_note, short_rank (1 = most short starts of 30),
qh_third, long_third, and optionally kind ('pitcher', 'moneyline', 'total_no_over',
'total_no_under', 'spread') for game legs.
"""

# class-cell hit rates, box lines 2024-2026 (report section 3.2)
CELL = {("EST", "K_HI", 2): 0.987, ("EST", "K_MID", 2): 0.962, ("EST", "K_LO", 2): 0.941,
        ("MID", "K_HI", 2): 0.981, ("MID", "K_MID", 2): 0.948, ("MID", "K_LO", 2): 0.911,
        ("EST", "K_HI", 3): 0.948, ("MID", "K_HI", 3): 0.929}
PROT_TEXT = "designated as protected"
MAX_FLOORS = 3          # X2
PITCHER_SHARE = 0.25    # X3
GAME_SHARE = 0.35       # X3
SHORT_TOP = 6           # V3: top six of 30 by u_short10


def classify(n_starts, mean_pit_l10, k_per_bf_l10):
    if n_starts is None or n_starts < 5 or mean_pit_l10 is None:
        cls = "NEW"
    elif mean_pit_l10 < 80:
        cls = "SHORT"
    elif mean_pit_l10 < 90 or n_starts < 10:
        cls = "MID"
    else:
        cls = "EST"
    k = k_per_bf_l10 if k_per_bf_l10 is not None else 0.0
    kq = "K_HI" if k >= 0.27 else ("K_MID" if k >= 0.22 else "K_LO")
    return cls, kq


def leg_check(leg, floor=0.90, prot_validated=False):
    """Returns the shadow fields for one pitcher leg. Never removes or places a leg."""
    why, tags = [], []
    if leg.get("side") != "yes":
        why.append("V4")
    series = str(leg.get("series") or "")
    if "PROT" not in series or PROT_TEXT not in str(leg.get("rules_secondary") or ""):
        why.append("I1")
    if leg.get("stat") != "k" or leg.get("rung", 99) > 3:
        why.append("I2")
    cls, kq = classify(leg.get("n_starts"), leg.get("mean_pit_l10"), leg.get("k_per_bf_l10"))
    cell = CELL.get((cls, kq, leg.get("rung")))
    if cls == "NEW":
        why.append("V1")
    elif cell is None and cls != "SHORT" and "I2" not in why:
        why.append("I2")
    bid, ask = float(leg["bid"]), float(leg["ask"])
    mid = (bid + ask) / 2.0
    width = round(ask - bid, 2)
    p_leg = min(mid, cell) if cell is not None else mid
    if width >= 0.05:
        why.append("I3_width")
    if p_leg < floor:
        why.append("I3_floor")
    if not prot_validated and ask < 0.96:
        why.append("I4")
    if not leg.get("confirmed_starter") or leg.get("opener_note"):
        why.append("I5")
    if leg.get("quote_age_min") is not None and leg["quote_age_min"] > 30:
        why.append("I6")
    veto = []
    if leg.get("short_rank") is not None and leg["short_rank"] <= SHORT_TOP:
        veto.append("short_start_team")
        tags.append("short_start_team")
    tags.append("qh_third_%s" % leg.get("qh_third"))
    tags.append("long_third_%s" % leg.get("long_third"))
    return dict(schema="cla353.mlb04.leg_rules.v1", leg_key="%s|%s" % (leg.get("ticker"), leg.get("side")),
                cls=cls, kq=kq, cell_rate=cell, mid=round(mid, 4), width=width, p_leg=round(p_leg, 4),
                rule_fail=why, ok=not why, shadow_tags=tags, shadow_veto=bool(veto), veto_reasons=veto,
                replacement_rule="different_pitcher_safest_rung", action="none_shadow_only")


def ticket_lint(legs):
    """legs: list of dicts with kind, game_pk, pitcher_id (pitcher legs), bid, ask."""
    fail = []
    pit = [l for l in legs if l.get("kind", "pitcher") == "pitcher"]
    seen = set()
    for l in pit:                                    # X1
        key = (l["game_pk"], l["pitcher_id"])
        if key in seen and "X1" not in fail:
            fail.append("X1")
        seen.add(key)
    if len(pit) > MAX_FLOORS or (legs and len(pit) * 3 > len(legs) and len(pit) > 1):
        fail.append("X2")                            # at most 3 floors and one third of the legs
    pit_games = set(l["game_pk"] for l in pit)
    blocks = {}
    for l in legs:
        kind = l.get("kind", "pitcher")
        g = l["game_pk"]
        if kind == "pitcher":
            blocks.setdefault(("p", g, l["pitcher_id"]), []).append(l)
        elif g in pit_games:
            if kind == "total_no_under" and "D4" not in fail:
                fail.append("D4")
            tag = "D2" if kind == "moneyline" else "D3"
            if tag not in fail:
                fail.append(tag)
            # the game leg joins the first pitcher block of that game: one independent block
            first = [k for k in blocks if k[0] == "p" and k[1] == g]
            blocks.setdefault(first[0] if first else ("p", g, None), []).append(l)
        else:
            blocks.setdefault(("x", g, kind, id(l)), []).append(l)
    p_mid = p_ask = 1.0
    for l in legs:                                   # D5: product of mids; same-game blocks need the joint table
        p_mid *= (l["bid"] + l["ask"]) / 2.0
        p_ask *= l["ask"]
    return dict(schema="cla353.mlb04.ticket_lint.v1", n_legs=len(legs), n_mlb_floors=len(pit),
                independent_blocks=len(blocks), p_ticket_mid=round(p_mid, 4), p_ticket_ask=round(p_ask, 4),
                lint_fail=fail, action="none_shadow_only")


def slate_caps(tickets, pitcher_share=PITCHER_SHARE, game_share=GAME_SHARE):
    """tickets: list of dicts {stake_dollars, legs}. Returns dollars per pitcher and per game and the breaches (X3, X4)."""
    total = sum(t["stake_dollars"] for t in tickets)
    by_p, by_g = {}, {}
    for t in tickets:
        ps = set((l["game_pk"], l["pitcher_id"]) for l in t["legs"] if l.get("kind", "pitcher") == "pitcher")
        gs = set(l["game_pk"] for l in t["legs"])
        for p in ps:
            by_p[p] = by_p.get(p, 0.0) + t["stake_dollars"]
        for g in gs:
            by_g[g] = by_g.get(g, 0.0) + t["stake_dollars"]
    breaches = []
    for p, d in sorted(by_p.items()):
        if total > 0 and d / total > pitcher_share + 1e-9:
            breaches.append(dict(rule="X3_pitcher", key=p, dollars=round(d, 2), share=round(d / total, 3),
                                 fix="X4 switch pitcher: safest rung of a different pitcher, never the next rung up"))
    for g, d in sorted(by_g.items()):
        if total > 0 and d / total > game_share + 1e-9:
            breaches.append(dict(rule="X3_game", key=g, dollars=round(d, 2), share=round(d / total, 3), fix="move legs to another game"))
    return dict(total_dollars=round(total, 2), by_pitcher=by_p, by_game=by_g, breaches=breaches, action="none_shadow_only")


def _selftest():
    base = dict(ticker="KXMLBKSPROT-27APR01XXXYYY-P1-2", series="KXMLBKSPROT", rules_secondary="... designated as protected ...",
                side="yes", stat="k", rung=2, game_pk=1, pitcher_id=11, team_id=100, bid=0.96, ask=0.97,
                n_starts=40, mean_pit_l10=94.0, k_per_bf_l10=0.29, confirmed_starter=True, opener_note=False,
                short_rank=20, qh_third=1, long_third=2, quote_age_min=12)
    r = leg_check(base)
    assert r["ok"] and r["cls"] == "EST" and r["kq"] == "K_HI" and abs(r["p_leg"] - 0.965) < 1e-9, r
    assert leg_check(dict(base, series="KXMLBKS"))["rule_fail"] == ["I1"]
    assert "V4" in leg_check(dict(base, side="no"))["rule_fail"]
    assert "I2" in leg_check(dict(base, rung=4))["rule_fail"]
    assert "I2" in leg_check(dict(base, rung=3, k_per_bf_l10=0.24))["rule_fail"]      # 3+ needs K_HI
    r3 = leg_check(dict(base, rung=3))                                                # 3+ with K_HI: capped at the cell rate
    assert r3["ok"] and abs(r3["p_leg"] - 0.948) < 1e-9, r3
    assert "V1" in leg_check(dict(base, n_starts=3))["rule_fail"]
    assert "I4" in leg_check(dict(base, bid=0.93, ask=0.95))["rule_fail"]
    assert "I4" not in leg_check(dict(base, bid=0.93, ask=0.95), prot_validated=True)["rule_fail"]
    assert "I3_width" in leg_check(dict(base, bid=0.92, ask=0.97))["rule_fail"]
    assert "I3_floor" in leg_check(dict(base, bid=0.86, ask=0.88), prot_validated=True)["rule_fail"]
    assert "I5" in leg_check(dict(base, opener_note=True))["rule_fail"]
    v = leg_check(dict(base, short_rank=3))
    assert v["shadow_veto"] and v["ok"] and v["action"] == "none_shadow_only"        # shadow veto never fails the leg
    # ticket lint
    p1 = dict(kind="pitcher", game_pk=1, pitcher_id=11, bid=0.96, ask=0.97)
    p1b = dict(kind="pitcher", game_pk=1, pitcher_id=11, bid=0.90, ask=0.91)
    p2 = dict(kind="pitcher", game_pk=1, pitcher_id=12, bid=0.96, ask=0.97)
    p3 = dict(kind="pitcher", game_pk=2, pitcher_id=21, bid=0.96, ask=0.97)
    ml = dict(kind="moneyline", game_pk=1, bid=0.60, ask=0.62)
    ov = dict(kind="total_no_over", game_pk=1, bid=0.80, ask=0.82)
    un = dict(kind="total_no_under", game_pk=1, bid=0.85, ask=0.87)
    far = dict(kind="total_no_over", game_pk=9, bid=0.80, ask=0.82)
    other = [dict(kind="spread", game_pk=30 + i, bid=0.5, ask=0.52) for i in range(6)]
    assert "X1" in ticket_lint([p1, p1b] + other)["lint_fail"]
    t = ticket_lint([p1, p2, p3] + other)
    assert t["lint_fail"] == [] and t["n_mlb_floors"] == 3 and t["independent_blocks"] == 9, t
    assert "X2" in ticket_lint([p1, p2, p3, dict(p3, pitcher_id=22, game_pk=3)] + other)["lint_fail"]
    t = ticket_lint([p1, ml, ov] + other)
    assert "D2" in t["lint_fail"] and "D3" in t["lint_fail"] and t["independent_blocks"] == 7, t
    assert "D4" in ticket_lint([p1, un] + other)["lint_fail"]
    assert ticket_lint([p1, far] + other)["lint_fail"] == []
    assert abs(ticket_lint([p1, p3])["p_ticket_mid"] - 0.965 * 0.965) < 1e-4
    # slate caps: 24 tickets at $2.50, pitcher on 7 of them breaches 25% ($15 of $60)
    tk = [dict(stake_dollars=2.5, legs=[p1] + other) for _ in range(7)] + [dict(stake_dollars=2.5, legs=[p3] + other[:1]) for _ in range(17)]
    s = slate_caps(tk)
    assert s["total_dollars"] == 60.0 and any(b["rule"] == "X3_pitcher" and b["key"] == (1, 11) for b in s["breaches"]), s
    tk = [dict(stake_dollars=2.5, legs=[p1]) for _ in range(6)] + [dict(stake_dollars=2.5, legs=[dict(p3, game_pk=40 + i, pitcher_id=400 + i)]) for i in range(18)]
    assert not [b for b in slate_caps(tk)["breaches"] if b["key"] == (1, 11)]
    print("cla353_lint self-test: all assertions passed")


if __name__ == "__main__":
    _selftest()
