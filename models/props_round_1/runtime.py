"""Opt-in pure adapters for ticket builders and normal-line Dabble lists.

Model output is never permission to trade. Missing/freshness/scope evidence
returns eligible=False. No active builder is silently switched to a challenger.
"""
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from . import VERSION
from .calibration import bucket, risk, transform_mass
from .core import State, count_prob, predict_frame
from .data import MARKETS, STATS, stamp


def flatten(projection):
    p = projection
    r = {k: p[k] for k in ('date','sport','pid','team','base_o','sd_o')}
    r.update(p['flags'])
    r.update({'rate_'+s: p['rates'][s] for s in STATS[p['sport']]})
    return pd.DataFrame([r])


def predict(projection, artifact, *, stat, line, side):
    if artifact.get('version') != VERSION or projection.get('version') != VERSION:
        raise ValueError('unsupported model version')
    if projection['sport'] != artifact['sport'] or stat not in STATS[projection['sport']]:
        raise ValueError('unsupported sport/stat')
    if projection.get('features_asof', projection['date']) >= projection['date']:
        raise ValueError('future/same-date features')
    if not math.isfinite(float(line)) or float(line) < 0: raise ValueError('invalid line')
    if side not in ('over','under'): raise ValueError('invalid side')
    pred = predict_frame(flatten(projection), artifact)
    cv2 = projection['three_pct_var']/projection['three_pct']**2 if stat == 'threes' else 0
    mass = count_prob(pred['means'][stat], [line], alpha=artifact['models'][stat]['alpha'], accuracy_cv2=cv2)
    calibrated = transform_mass(mass, artifact['models'][stat].get('calibration', [0, 1]))
    win, loss, push = (float(calibrated[k][0]) for k in (side, 'under' if side == 'over' else 'over', 'push'))
    return dict(version=VERSION, mean=float(pred['means'][stat].mean()), opportunity_mean=float(pred['mean_o'][0]),
        opportunity_nodes=pred['opportunity'][0].tolist(), p_win_if_plays=win, p_loss_if_plays=loss,
        p_push_if_plays=push, p_resolved=win/max(1-push, 1e-12),
        participation_probability=None, probability_scope='conditional_on_appearance',
        mean_training_max=artifact['training_max_date'], calibration_training_before=artifact.get('calibration_training_before'))


def assess_leg(leg, projection, artifact, certificates, *, decision_at, required_rate=.8, max_projection_age_hours=24):
    """Same adapter for Kalshi and Dabble; conditional probability is labelled.

    Required evidence fields: versioned projection metadata, event/start/team,
    injury/news check timestamp, and explicit settlement/DNP policy. Nothing is
    inferred from a missing status or a low history count.
    """
    reasons = []
    stat = MARKETS.get(str(leg.get('market','')).removeprefix('PROP:'), leg.get('stat'))
    sport = leg.get('league', leg.get('sport')); venue = leg.get('venue')
    if sport != projection.get('sport') or stat not in STATS.get(sport, ()):
        return dict(eligible=False, reasons=['unsupported_or_mismatched_prop'])
    try:
        now, start = stamp(decision_at), stamp(leg['start_utc'])
        generated = stamp(projection['generated_at'])
        news = stamp(leg['news_checked_at'])
        if not generated <= now < start: reasons.append('not_fresh_pregame')
        if not 0 <= (now-generated).total_seconds()/3600 <= max_projection_age_hours: reasons.append('stale_projection')
        if not 0 <= (now-news).total_seconds()/3600 <= 6: reasons.append('stale_news')
        if projection.get('event_id') != leg.get('event_id'): reasons.append('event_mismatch')
        if str(projection.get('team')) != str(leg.get('team')): reasons.append('team_mismatch')
        if str(projection.get('pid')) != str(leg.get('pid')): reasons.append('player_mismatch')
        if projection['date'] != start.date().isoformat() and sport == 'nba': reasons.append('date_mismatch')
    except (KeyError, ValueError, TypeError): reasons.append('missing_or_invalid_provenance')
    if str(leg.get('injury_status','unknown')).lower() not in ('available','active','not listed'):
        reasons.append('availability_unresolved')
    if leg.get('minutes_restriction') is not False: reasons.append('restriction_unresolved')
    if projection.get('news_scenario'): reasons.append('uncertified_news_scenario')
    if leg.get('blowout_risk_checked') is not True: reasons.append('blowout_risk_unresolved')
    if leg.get('high_blowout_risk') is not False: reasons.append('uncertified_blowout_scenario')
    if leg.get('dnp_policy') not in ('void','loss'): reasons.append('unknown_settlement_policy')
    try:
        pred = predict(projection, artifact, stat=stat, line=leg['line'], side=leg['selection'])
    except (KeyError, ValueError, TypeError) as exc:
        return dict(eligible=False, reasons=reasons+['invalid_model_input:'+str(exc)])
    rr = dict(projection['flags'], total_n=projection['total_n']); group = risk(rr)
    claim_p = pred['p_resolved']
    cells = [c for c in certificates.get('cells', []) if
        (c['sport'],c['stat'],c['venue'],c['kind'],c['side'],c['risk'],c['bucket']) ==
        (sport,stat,venue,'captured',leg['selection'],group,bucket(claim_p))]
    cell = cells[0] if len(cells) == 1 else None
    if certificates.get('version') != VERSION or not cell or not cell.get('certified'):
        reasons.append('no_matching_certified_bucket')
    if cell:
        if decision_at[:10] <= cell['evaluation_through']: reasons.append('certificate_uses_future_outcomes')
        if cell['certified_rate'] < required_rate: reasons.append('certified_rate_below_floor')
    if leg.get('dnp_policy') == 'loss':
        # A conditional-on-appearance certificate cannot establish an unconditional win rate.
        reasons.append('participation_model_not_certified')
    market = leg.get('market_probability')
    if market is not None and (not isinstance(market, (int,float)) or not 0 < market < 1 or claim_p-market > .15):
        reasons.append('market_disagreement_or_invalid_market')
    return dict(pred, eligible=not reasons, reasons=sorted(set(reasons)), risk=group,
        certified_rate=cell['certified_rate'] if cell else None,
        wilson95=cell['wilson95'] if cell else None, venue=venue,
        certificate_scope='resolved_non_DNP_contracts')


def kalshi_n_plus_line(n):
    """An integer N+ rung is X >= N, represented by strict Over N-0.5."""
    if isinstance(n,bool) or not isinstance(n,int) or n < 1: raise ValueError('positive integer N required')
    return n-.5


def load_snapshot(directory, *, asof):
    """Load the shipped offline snapshot, excluding decision-day outcomes.

    Caller still supplies current, timestamped event/lineup evidence. Merely
    loading a historical snapshot never makes its projections fresh today.
    """
    directory = Path(directory)
    payload = json.loads((directory/'model_artifact.json').read_text())
    cert = json.loads((directory/'certified_buckets.json').read_text())
    cc = json.loads((directory/'evidence/college.json').read_text())
    panel = pd.read_json(directory/'evidence/input_boxes.jsonl.gz',lines=True,convert_dates=False)
    states = {s:State(s,cc['profiles'],cc['drafts']) for s in STATS}
    rows = panel[panel.date.astype(str).lt(asof[:10])].sort_values(['date','gid','pid'])
    for sport, state in states.items():
        records = rows[rows.sport.eq(sport)].to_dict('records')
        for r in records:
            r['pid']=str(r['pid']);r['gid']=str(r['gid']);r['team']=str(r['team'])
        state.update(records)
    return states,payload['models'],cert


def review_candidates(rows, projections, artifacts, certificates, *, decision_at, required_rate=.8):
    """Return explicit eligible/rejected rows for either existing builder.

    Keys for projections are (sport,event_id,pid). The caller owns identity and
    current data ingestion. Rejected legs cannot inherit the original hit_prob.
    """
    output=[]
    for row in rows:
        sport=row.get('league',row.get('sport'))
        key=(sport,str(row.get('event_id')),str(row.get('pid')))
        projection=projections.get(key)
        if projection is None or sport not in artifacts:
            review=dict(eligible=False,reasons=['missing_matching_projection'])
        else:
            review=assess_leg(row,projection,artifacts[sport],certificates,
                decision_at=decision_at,required_rate=required_rate)
        output.append(dict(row,eligible=review['eligible'],prop_review=review,
            hit_prob=review.get('certified_rate') if review['eligible'] else None,
            probability_source=VERSION+':certified' if review['eligible'] else VERSION+':abstain'))
    return output
