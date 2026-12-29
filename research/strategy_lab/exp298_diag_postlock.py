#!/usr/bin/env python3
"""Exp 298 POST-LOCK diagnostic (not in exp298_SPEC.md; descriptive, 0 cells): upper bound on the share of placed legs bought >8h out when legs with no tip/quote source (NFL TD, CFB, NBA team total, NHL goal pre-snapshot...) are assumed all early if placed on an earlier calendar day than the game."""
import json, os, datetime as dt, collections
H = os.path.dirname(os.path.abspath(__file__)); R = json.load(open(os.path.join(H, 'exp298_data', 'legs.json')))
def stats(rows, label):
    pg = [r for r in rows if r['tip'] is not None and r['lead'] is not None and r['lead'] > 0]; nt = [r for r in rows if r['tip'] is None and r['gdate']]
    gap = lambda r: (dt.date.fromisoformat(r['gdate']) - dt.date.fromisoformat(r['pdate'])).days
    early_nt = [r for r in nt if gap(r) >= 1]; live_nt = [r for r in nt if gap(r) < 0]
    meas = sum(1 for r in pg if r['lead'] > 8)
    den_meas = len(pg); den_ub = len(pg) + len(nt) - len(live_nt)
    return dict(label=label, tip_known_pregame=len(pg), early_gt8h_measured=meas, share_measured=round(meas / den_meas, 4), no_tip_legs=len(nt), no_tip_placed_calendar_day_or_more_before_game=len(early_nt), no_tip_same_day=len(nt) - len(early_nt) - len(live_nt),
                share_upper_bound_if_all_early_nt_are_gt8h=round((meas + len(early_nt)) / den_ub, 4), by_series_early_nt=dict(collections.Counter(r['series'] for r in early_nt).most_common(8)),
                by_sport_early_nt=dict(collections.Counter(r['sport'] for r in early_nt)))
out = dict(non_barred=stats([r for r in R if not r['barred']], 'non-barred'), all_incl_barred=stats(R, 'all incl barred Nov 28-29'))
json.dump(out, open(os.path.join(H, 'exp298_diag_postlock.json'), 'w'), indent=1); print(json.dumps(out, indent=1))
