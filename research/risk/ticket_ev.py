"""Ticket EV helpers for research/risk/cluster_overlap.py (BUG-035, Bugs, Dec 10 2026).

A ticket with no cal_joint_p on its jsonl row was counted as cal_joint 0, so the day's policy EV
printed $0.00 (0% of stake) for every Dec 9 and Dec 10 ticket (DEC09A, DEC10B, GB50-GB1000). That is
a fake value: the calibrated joint is unknown, not zero. These helpers rebuild the joint from
leg-level calibrated p where it exists and otherwise mark it unknown, with a raw-model joint kept in
its own field. Raw p is never used as calibrated (DEC10B legs carry cal_p == model_p with
cal_applied False).
"""
import math


def leg_cal_p(leg):
    """Calibrated p for one leg, or None. p_cal wins; cal_p counts only when calibration was applied."""
    p = leg.get('p_cal')
    if p is not None:
        return float(p)
    p = leg.get('cal_p')
    if p is not None and leg.get('cal_applied') is True and str(leg.get('model_p_kind') or '').lower() != 'raw':
        return float(p)
    return None


def leg_raw_p(leg):
    for k in ('model_p', 'pre', 'p_raw', 'model_p_raw', 'p'):
        if leg.get(k) is not None:
            return float(leg[k])
    return None


def joint(legs, fn):
    ps = [fn(l) for l in legs or []]
    if not ps or any(x is None for x in ps):
        return None
    return math.prod(ps)


def fill_cal_joint(t, raw_legs):
    """t is a cluster_overlap ticket dict. If its cal_joint is missing/0, try the legs.
    Sets t['cal_joint'] (0.0 when unknown, so old sums still run), t['cal_known'], t['raw_joint']."""
    have = float(t.get('cal_joint') or 0) > 0
    t['raw_joint'] = joint(raw_legs, leg_raw_p) if raw_legs else None
    if have:
        t['cal_known'] = True
        return t
    cj = joint(raw_legs, leg_cal_p) if raw_legs else None
    t['cal_known'] = cj is not None
    t['cal_joint'] = float(cj) if cj is not None else 0.0
    return t
