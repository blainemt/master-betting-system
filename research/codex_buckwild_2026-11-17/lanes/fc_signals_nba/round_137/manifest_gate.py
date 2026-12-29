#!/usr/bin/env python3
"""Offline structural/time gate only; no authentication or trades."""
import datetime as dt
import math
import re
from zoneinfo import ZoneInfo

UTC=dt.timezone.utc
PT=ZoneInfo('America/Los_Angeles')
HASH=re.compile(r'^[0-9a-f]{64}$')
FIELDS=('game_id','player_id','team_id','ticker','rung','source_receipt_id','extraction_receipt_id','schedule_receipt_id','forecast_receipt_id','quote_receipt_id','extraction_version','source_span')
TIMES=('tip','known','source_receipt','extraction_receipt','schedule_receipt','forecast_receipt','quote','decision')

def valid_manifest(m):
    """Return (accepted, failures). Receipt contents and authenticity are not verified."""
    errors=[]
    for f in FIELDS:
        if not isinstance(m.get(f),str) or not m[f].strip(): errors.append('missing_'+f)
    for f in ('source_sha256','extraction_sha256','extraction_source_sha256','forecast_sha256'):
        if not isinstance(m.get(f),str) or not HASH.fullmatch(m[f]): errors.append('invalid_'+f)
    if m.get('source_sha256')!=m.get('extraction_source_sha256'): errors.append('source_hash_mismatch')
    if m.get('published_before_tip') is not True: errors.append('flag')
    if m.get('independent_extraction_receipt') is not True: errors.append('independent_extraction')
    if m.get('signal') not in ('out','doubtful','questionable','rest','min_restriction','return','starting'): errors.append('signal')
    if m.get('side') not in ('yes','no'): errors.append('side')
    if m.get('lead_minutes') not in (5,30,90) or isinstance(m.get('lead_minutes'),bool): errors.append('lead')
    nums=('bid','ask','size','forecast_probability')
    for f in nums:
        v=m.get(f)
        if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v): errors.append('invalid_'+f)
    if not any('invalid_'+x in errors for x in nums):
        if not (0 <= m['bid'] <= m['ask'] < 1 and m['ask'] > 0): errors.append('quote_prices')
        if m['size'] < 1 or not float(m['size']).is_integer(): errors.append('size')
        if not (0 < m['forecast_probability'] < 1): errors.append('forecast_probability_range')
    times={}; uncertainty={}
    for f in TIMES:
        try:
            v=dt.datetime.fromisoformat(m[f].replace('Z','+00:00'))
            if v.tzinfo is None or v.utcoffset() is None or not 2026 <= v.year <= 2100: raise ValueError()
            times[f]=v.astimezone(UTC)
        except (KeyError,TypeError,ValueError,AttributeError): errors.append('invalid_time_'+f)
        u=m.get(f+'_uncertainty_seconds')
        if isinstance(u,bool) or not isinstance(u,(int,float)) or not math.isfinite(u) or not 0<=u<=86400: errors.append('invalid_uncertainty_'+f)
        else: uncertainty[f]=dt.timedelta(seconds=u)
    if len(times)==len(TIMES) and len(uncertainty)==len(TIMES):
        early=lambda f: times[f]-uncertainty[f]
        late=lambda f: times[f]+uncertainty[f]
        dates={early('tip').astimezone(PT).date(),late('tip').astimezone(PT).date()}
        if len(dates)!=1: errors.append('tip_date_ambiguous')
        else:
            day=next(iter(dates))
            if not (dt.date(2026,10,21)<=day<=dt.date(2026,11,23) or day>=dt.date(2026,12,22)): errors.append('outside_permitted_dates')
            if m.get('game_date_pt')!=day.isoformat(): errors.append('game_date_mismatch')
        if m.get('lead_minutes') in (5,30,90) and not isinstance(m.get('lead_minutes'),bool):
            if late('decision')>early('tip')-dt.timedelta(minutes=m['lead_minutes']): errors.append('decision_late')
        for a,b in (('known','source_receipt'),('source_receipt','extraction_receipt'),('extraction_receipt','forecast_receipt'),('forecast_receipt','quote'),('schedule_receipt','decision'),('quote','decision')):
            if late(a)>early(b): errors.append('ordering_'+a+'_'+b)
        if late('decision')-early('quote')>dt.timedelta(seconds=60): errors.append('quote_stale')
    return not errors,errors
