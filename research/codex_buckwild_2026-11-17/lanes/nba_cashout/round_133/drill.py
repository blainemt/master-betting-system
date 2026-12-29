#!/usr/bin/env python3
"""Offline synthetic signed-custody drill; never connects to an exchange."""
import copy
import datetime as dt
import hashlib
import importlib.util
import json
import sys
from pathlib import Path
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('old_slot_audit', HERE.parent / 'round_132' / 'slot_audit.py')
old = importlib.util.module_from_spec(spec)
spec.loader.exec_module(old)
KEY = Ed25519PrivateKey.from_private_bytes(bytes(range(32)))
OTHER = Ed25519PrivateKey.from_private_bytes(bytes(range(1, 33)))
PUBLIC = KEY.public_key()

def canon(x):
    return json.dumps(x, sort_keys=True, separators=(',', ':'), ensure_ascii=True, allow_nan=False).encode('ascii')

def clock(s):
    if not isinstance(s, str): raise ValueError('clock type')
    x = dt.datetime.fromisoformat(s.replace('Z', '+00:00'))
    if x.tzinfo is None or x.utcoffset() is None: raise ValueError('naive clock')
    return x.astimezone(dt.timezone.utc)

def digest(s):
    if not isinstance(s, str): raise ValueError('payload type')
    return hashlib.sha256(s.encode('utf-8')).hexdigest()

def signed(domain, fields, key=KEY):
    return key.sign(canon({'domain':domain, 'fields':fields})).hex()

def verify(domain, fields, signature):
    if not isinstance(signature, str): return False
    try:
        PUBLIC.verify(bytes.fromhex(signature), canon({'domain':domain, 'fields':fields}))
        return True
    except (ValueError, TypeError, InvalidSignature): return False

ROSTER_KEYS = {'combos', 'slots', 'first_tip', 'witness_at'}
EVENT_KEYS = {'combo', 'slot', 'asof', 'received', 'witness_at', 'payload_hash'}

def manifest(roster, events):
    """All times and first tip are signed assertions, not trusted facts."""
    try:
        rf = roster['fields']
        if not isinstance(rf, dict) or set(rf) != ROSTER_KEYS or not verify('cashout-roster-v1', rf, roster['signature']):
            raise ValueError('bad roster signature')
        combos, slots = rf['combos'], rf['slots']
        if not isinstance(combos, list) or not combos or any(not isinstance(c,str) or not c for c in combos) or len(set(combos)) != len(combos):
            raise ValueError('bad combos')
        if not isinstance(slots,list) or not slots: raise ValueError('bad slots')
        times = [clock(s) for s in slots]
        if len(set(times)) != len(times) or times != sorted(times): raise ValueError('bad slots')
        witness, tip = clock(rf['witness_at']), clock(rf['first_tip'])
        if not witness < tip or not witness < min(times): raise ValueError('late roster')
    except (KeyError, ValueError, TypeError, OverflowError) as e:
        return {'roster_error':str(e), 'rows':[], 'extras':[]}
    bins = {(c,t):[] for c in combos for t in times}
    extras=[]
    for ev in events:
        try:
            f=ev['fields']
            c=f['combo']
            if not isinstance(c,str) or not c: raise ValueError('identity')
            t=clock(f['slot'])
            if (c,t) not in bins:
                extras.append('unexpected'); continue
            bins[(c,t)].append(ev)
        except (ValueError,KeyError,TypeError,OverflowError):
            extras.append('malformed')
    rows=[]
    for (c,t), found in bins.items():
        status='accepted'
        if not found: status='missing'
        elif len(found)>1: status='duplicate'
        else:
            ev=found[0]
            try:
                f=ev['fields']
                if set(f) != EVENT_KEYS or not verify('cashout-event-v1', f, ev['signature']):
                    status='signature'
                elif digest(ev['payload']) != f['payload_hash']: status='payload'
                else:
                    a,r,w=clock(f['asof']),clock(f['received']),clock(f['witness_at'])
                    if not a <= r <= w <= t: status='time'
                    elif (t-a).total_seconds()>60: status='stale'
            except (KeyError,ValueError,TypeError,OverflowError): status='malformed'
        rows.append({'combo':c,'slot':t.isoformat(),'status':status})
    return {'rows':rows,'extras':extras}

def fmt(x): return x.isoformat().replace('+00:00','Z')

def fixtures():
    rf={'combos':['A','B'], 'slots':['2027-10-01T20:00:10Z','2027-10-01T20:10:10Z'],
        'first_tip':'2027-10-01T19:30:00Z','witness_at':'2027-10-01T19:00:00Z'}
    roster={'fields':rf,'signature':signed('cashout-roster-v1',rf)}
    events=[]
    for c in rf['combos']:
        for slot in rf['slots']:
            t=clock(slot)
            f={'combo':c,'slot':slot,'asof':fmt(t-dt.timedelta(seconds=3)),
               'received':fmt(t-dt.timedelta(seconds=2)),'witness_at':fmt(t-dt.timedelta(seconds=1)),
               'payload_hash':digest('synthetic-book')}
            events.append({'fields':f,'payload':'synthetic-book','signature':signed('cashout-event-v1',f)})
    return roster,events

def main():
    roster,ev=fixtures()
    def resign(e,key=KEY,domain='cashout-event-v1'): e['signature']=signed(domain,e['fields'],key)
    def reroster(r): r['signature']=signed('cashout-roster-v1',r['fields'])
    def mutant(field,value,sign=False):
        e=copy.deepcopy(ev); e[0]['fields'][field]=value
        if sign: resign(e[0])
        return e
    cases=[]
    def check(name,r,e,counts=None,extras=0,error=False):
        out=manifest(r,e)
        observed={}
        for row in out['rows']: observed[row['status']]=observed.get(row['status'],0)+1
        ok=(bool(out.get('roster_error')) if error else not out.get('roster_error') and len(out['rows'])==4 and observed==counts and len(out['extras'])==extras)
        cases.append({'case':name,'pass':bool(ok),'counts':observed,'extras':out['extras'],'roster_error':out.get('roster_error')})
    check('valid',roster,ev,{'accepted':4})
    check('all_missing',roster,[],{'missing':4})
    check('duplicate',roster,ev+[copy.deepcopy(ev[0])],{'duplicate':1,'accepted':3})
    e=copy.deepcopy(ev); e[0]['payload']='changed'; check('payload_changed',roster,e,{'payload':1,'accepted':3})
    check('signed_time_changed',roster,mutant('witness_at','2027-10-01T20:00:08Z'),{'signature':1,'accepted':3})
    check('changed_identity',roster,mutant('combo','C'),{'missing':1,'accepted':3},1)
    check('changed_slot',roster,mutant('slot','2027-10-01T21:00:00Z'),{'missing':1,'accepted':3},1)
    e=copy.deepcopy(ev); resign(e[0],OTHER); check('wrong_key',roster,e,{'signature':1,'accepted':3})
    e=copy.deepcopy(ev); e[0]['signature']=''; check('unsigned',roster,e,{'signature':1,'accepted':3})
    r=copy.deepcopy(roster); r['fields']['witness_at']='2027-10-01T19:45:00Z'; reroster(r); check('post_tip_roster',r,ev,error=True)
    r=copy.deepcopy(roster); r['fields']['witness_at']=r['fields']['first_tip']; reroster(r); check('exact_tip_roster',r,ev,error=True)
    check('stale_61_seconds',roster,mutant('asof','2027-10-01T19:59:09Z',True),{'stale':1,'accepted':3})
    check('exactly_60_seconds',roster,mutant('asof','2027-10-01T19:59:10Z',True),{'accepted':4})
    check('future_source',roster,mutant('asof','2027-10-01T20:00:11Z',True),{'time':1,'accepted':3})
    check('late_receipt',roster,mutant('received','2027-10-01T20:00:11Z',True),{'time':1,'accepted':3})
    check('late_witness',roster,mutant('witness_at','2027-10-01T20:00:11Z',True),{'time':1,'accepted':3})
    check('unhashable_identity',roster,mutant('combo',[]),{'missing':1,'accepted':3},1)
    r=copy.deepcopy(roster); r['fields']['slots'].append('2027-10-01T13:00:10-07:00'); reroster(r); check('equivalent_slot',r,ev,error=True)
    r=copy.deepcopy(roster); r['fields']['combos'][0]='C'; check('roster_tamper',r,ev,error=True)
    e=copy.deepcopy(ev); e[0]['fields']['combo']='C'; resign(e[0]); check('unexpected_identity',roster,e,{'missing':1,'accepted':3},1)
    e=copy.deepcopy(ev); resign(e[0],domain='other-protocol'); check('wrong_domain',roster,e,{'signature':1,'accepted':3})
    # Old API accepts a roster without a first-tip field; these times are synthetic.
    oldr={'combos':roster['fields']['combos'],'slots':roster['fields']['slots'],'witness_verified':True,'witness_at':'2027-10-01T19:45:00Z'}
    oldr['commitment']=old.roster_commitment(oldr)
    oldev=[]
    for e in ev:
        f=e['fields']; x={'combo':f['combo'],'slot':f['slot'],'asof':f['asof'],'received':f['received'],
                          'witness_at':f['witness_at'],'payload':e['payload'],'payload_hash':f['payload_hash'],'witness_verified':True}
        x['witness_commitment']=old.commitment(x); oldev.append(x)
    old_attacks=[]
    def attack(name,r,e):
        try:
            out=old.manifest(r,e); status=out['rows'][0]['status']; outcome='accepted' if status=='accepted' else status
        except Exception as exc: outcome='crash:'+type(exc).__name__
        old_attacks.append({'case':name,'outcome':outcome})
    attack('post_declared_tip',oldr,oldev)
    e=copy.deepcopy(oldev); e[0]['asof']='2027-09-01T00:00:00Z'; e[0]['witness_commitment']=old.commitment(e[0]); attack('stale',oldr,e)
    attack('fabricated_witness_and_hash',oldr,oldev)
    e=copy.deepcopy(oldev); e[0]['combo']=[]; attack('unhashable_identity',oldr,e)
    checks={'sha256_abc':digest('abc')=='ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad',
            'all_cases':all(x['pass'] for x in cases),
            'denominator_control':len(manifest(roster,ev)['rows'])==4}
    result={'cases':cases,'old_attacks':old_attacks,'checks':checks,'scope':'synthetic only; signatures do not establish trusted clocks, real venue semantics or independent custody'}
    (HERE/'results.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({'cases':len(cases),'passed':sum(c['pass'] for c in cases),'old_attacks':old_attacks,'checks':checks}))
    if not all(checks.values()): raise SystemExit(1)
if __name__=='__main__': main()
