"""CLA-900 shadow layer: cla900.td_snap_shadow.v1

UNEXECUTED. Python is refused in the Claude Architect parallel runner, so this
file has never been run. Research/shadow only: it logs, it never blocks, re-ranks,
resizes or places anything, and it must not be imported by live code without
Blaine's sign-off.

Spec: report section 8 (research/claude_architect/reports/
cla-900_walk_forward_validation_red_zone_snap_share.md).
"""

LOW, HIGH = 0.40, 0.70
SHIFT_LOW, SHIFT_HIGH = -0.036, 0.025  # 2026-fold walk-forward shifts (report 4.4)
SCHEMA = "cla900.td_snap_shadow.v1"


def sn4(prior_snap_shares):
    """Mean offensive snap share over the last four earlier games.

    prior_snap_shares: shares (0..1) for the player's earlier games in the same
    or previous season, games with at least one offensive snap only, oldest
    first. Returns (mean or None, games used).
    """
    h = list(prior_snap_shares)[-4:]
    if not h:
        return None, 0
    return sum(h) / len(h), len(h)


def _clip(p):
    return min(0.99, max(0.01, p))


def td_snap_shadow(pos, prior_snap_shares, model_p, market,
                   bid=None, ask=None, asof_ts=None, **ids):
    """Return one shadow row. action is always LOG_ONLY."""
    s, n4 = sn4(prior_snap_shares)
    mid = (bid + ask) / 2 if bid and ask else None
    row = {
        "schema": SCHEMA, "asof_ts": asof_ts, "pos": pos,
        "sn4": s, "n4": n4, "flag": None,
        "p_model": model_p, "p_shadow": model_p,
        "bid": bid, "ask": ask, "mid": mid,
        "width_c": round((ask - bid) * 100) if mid is not None else None,
        "action": "LOG_ONLY", "outcome": None,
    }
    row.update(ids)
    if market != "anytime_td" or pos not in ("WR", "TE") or s is None or n4 < 2:
        return row
    if s < LOW:
        row["flag"] = "LOW_SNAP_WRTE_TD"
        row["p_shadow"] = _clip(model_p + SHIFT_LOW)
    elif s >= HIGH:
        row["flag"] = "HIGH_SNAP_WRTE_TD"
        row["p_shadow"] = _clip(model_p + SHIFT_HIGH)
    return row


def _selftest():
    # Desk-check cases (not run in the authoring session).
    assert sn4([]) == (None, 0)
    assert sn4([0.2, 0.4, 0.6, 0.8, 1.0]) == (0.7, 4)
    r = td_snap_shadow("WR", [0.2, 0.3, 0.3], 0.17, "anytime_td")
    assert r["flag"] == "LOW_SNAP_WRTE_TD" and abs(r["p_shadow"] - 0.134) < 1e-9
    r = td_snap_shadow("RB", [0.2, 0.3, 0.3], 0.17, "anytime_td")
    assert r["flag"] is None and r["p_shadow"] == 0.17
    r = td_snap_shadow("TE", [0.9, 0.8], 0.25, "anytime_td")
    assert r["flag"] == "HIGH_SNAP_WRTE_TD" and abs(r["p_shadow"] - 0.275) < 1e-9
    r = td_snap_shadow("WR", [0.2], 0.17, "anytime_td")
    assert r["flag"] is None  # n4 < 2
    r = td_snap_shadow("WR", [0.2, 0.3], 0.17, "rec_yards")
    assert r["flag"] is None
    assert all(x["action"] == "LOG_ONLY" for x in [r])


if __name__ == "__main__":
    _selftest()
    print("ok")
