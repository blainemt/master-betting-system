"""Strict screening of supplied, pre-audited JSON objects; no IO or venue calls.

This is not authentication: callers must independently verify source receipts,
identity/rule mappings, all exclusion lists, clocks, finality and custody.
"""
from datetime import datetime, timezone, timedelta
from decimal import Decimal, InvalidOperation
import hashlib
from zoneinfo import ZoneInfo

class Rejected(ValueError): pass

def number(x):
    if isinstance(x,bool): raise Rejected('numeric boolean')
    try: d=Decimal(str(x))
    except (InvalidOperation,ValueError): raise Rejected('invalid number')
    if not d.is_finite(): raise Rejected('nonfinite number')
    return d

def instant(s):
    if not isinstance(s,str): raise Rejected('missing timestamp')
    try: d=datetime.fromisoformat(s.replace('Z','+00:00'))
    except ValueError: raise Rejected('invalid timestamp')
    if d.tzinfo is None or d.utcoffset() is None: raise Rejected('naive timestamp')
    return d.astimezone(timezone.utc)

def check_receipt(r, decision, max_age):
    if not isinstance(r,dict): raise Rejected('receipt absent')
    try:
        observed=instant(r['observed_at']); ingested=instant(r['ingested_at'])
        payload=r['payload']; digest=r['sha256']
    except KeyError: raise Rejected('receipt incomplete')
    if not isinstance(payload,bytes) or not isinstance(digest,str) or hashlib.sha256(payload).hexdigest()!=digest.lower(): raise Rejected('receipt digest')
    if not observed<=ingested<=decision or decision-observed>max_age: raise Rejected('receipt timing')
    return True

def admit(row, discovery_games=(), split='discovery'):
    try: return _admit(row,discovery_games,split)
    except (KeyError,TypeError): raise Rejected('missing or malformed field')

def _admit(r, discovery_games, split):
    d=instant(r['decision_at']); start=instant(r['game_start'])
    windows={'discovery':('2024-10-01','2025-06-30'),'validation':('2025-10-01','2026-06-30')}
    if split not in windows: raise Rejected('unknown or sealed split')
    local=start.astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat()
    if not windows[split][0]<=local<=windows[split][1]: raise Rejected('outside split')
    if d>=start: raise Rejected('not pregame')
    for key in ('game','ticker','market','participant','rules_id'):
        if not isinstance(r[key],str) or not r[key].strip(): raise Rejected('missing identity')
    if r['game'] in discovery_games: raise Rejected('split overlap')
    if r['side'] not in ('yes','no'): raise Rejected('side')
    ask=number(r['ask']); size=number(r['ask_size']); strike=number(r['strike'])
    if not 0<ask<1 or size<=0: raise Rejected('price or depth')
    if r['settlement'] not in (0,1) or isinstance(r['settlement'],bool): raise Rejected('not binary')
    if r['identity_verified'] is not True or r['rules_verified'] is not True or r['settlement_final'] is not True or r['exclusion_checked'] is not True: raise Rejected('missing attestation')
    if r['native']['side'] != r['side'] or r['native']['ticker']!=r['ticker'] or number(r['native']['ask'])!=ask or number(r['native']['ask_size'])!=size: raise Rejected('native mismatch')
    check_receipt(r['native']['receipt'],d,timedelta(minutes=30))
    books=r['books']
    if not isinstance(books,list) or len(books)<2: raise Rejected('book count')
    bookids=set()
    for b in books:
        if not isinstance(b['independence_id'],str) or not b['independence_id'].strip(): raise Rejected('book identity')
        if b['independence_id'] in bookids: raise Rejected('book duplication')
        bookids.add(b['independence_id'])
        if any(b[k]!=r[k] for k in ('game','market','participant','rules_id')) or number(b['strike'])!=strike or b['side']!=r['side']: raise Rejected('book mapping')
        if number(b['over_decimal'])<=1 or number(b['under_decimal'])<=1: raise Rejected('book pair')
        if not isinstance(b['receipts'],list) or not b['receipts']: raise Rejected('book receipt')
        for receipt in b['receipts']: check_receipt(receipt,d,timedelta(minutes=30))
    return True

def economics(ask,outcome,slip='0'):
    p=number(ask)+number(slip)
    if not 0<p<1 or outcome not in (0,1) or isinstance(outcome,bool): raise Rejected('unfillable or nonbinary')
    fee=Decimal('.07')*p*(1-p)
    return {'profit':outcome-p-fee,'cost':p+fee}
