#!/usr/bin/env python3
"""Synthetic scheduled-slot accounting; no network or external sports inputs."""
import copy
import datetime as dt
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent

def sha(b):
    return hashlib.sha256(b).hexdigest()

def stamp(s):
    if not isinstance(s, str):
        raise ValueError('timestamp type')
    d = dt.datetime.fromisoformat(s.replace('Z', '+00:00'))
    if d.tzinfo is None or d.utcoffset() is None:
        raise ValueError('naive timestamp')
    return d.astimezone(dt.timezone.utc)

def commitment(e):
    # Exact byte representation of asserted, normalized fields; not an authenticating signature.
    data = [e['combo'], e['slot'], e['asof'], e['received'], e['payload_hash']]
    return sha(json.dumps(data, ensure_ascii=True, separators=(',', ':')).encode())

def roster_commitment(r):
    return sha(json.dumps([r['combos'], r['slots']], ensure_ascii=True,
                          separators=(',', ':')).encode())

def manifest(roster, events):
    combos = roster['combos']
    slots = roster['slots']
    if not combos or not slots or any(not isinstance(x, str) or not x for x in combos) or len(set(combos)) != len(combos):
        raise ValueError('invalid roster identities')
    parsed = [stamp(s) for s in slots]
    if len(set(parsed)) != len(parsed) or parsed != sorted(parsed):
        raise ValueError('invalid slots')
    if (roster.get('witness_verified') is not True or
            roster.get('commitment') != roster_commitment(roster) or
            stamp(roster['witness_at']) >= min(parsed)):
        raise ValueError('unwitnessed or late roster')
    rows = []
    extras = []
    bins = {(c, s): [] for c in combos for s in slots}
    for e in events:
        key = (e.get('combo'), e.get('slot'))
        if key not in bins:
            extras.append({'combo': e.get('combo'), 'slot': e.get('slot')})
        else:
            bins[key].append(e)
    for (combo, slot), found in bins.items():
        reason = 'accepted'
        if not found:
            reason = 'missing'
        elif len(found) != 1:
            reason = 'duplicate'
        else:
            e = found[0]
            try:
                raw = e['payload']
                expected_hash = e['payload_hash']
                if not isinstance(raw, str) or not isinstance(expected_hash, str) or len(expected_hash) != 64 or any(c not in '0123456789abcdef' for c in expected_hash):
                    raise ValueError('invalid payload/hash')
                a, r, d = stamp(e['asof']), stamp(e['received']), stamp(slot)
            except (KeyError, ValueError, TypeError):
                reason = 'malformed'
            else:
                if not a <= r <= d:
                    reason = 'time_violation'
                elif sha(raw.encode('utf-8')) != expected_hash:
                    reason = 'hash_mismatch'
                elif e.get('witness_verified') is not True or 'witness_at' not in e or 'witness_commitment' not in e:
                    reason = 'missing_witness'
                else:
                    try:
                        w = stamp(e['witness_at'])
                        if not r <= w <= d:
                            reason = 'time_violation'
                        elif commitment(e) != e['witness_commitment']:
                            reason = 'commitment_mismatch'
                    except (ValueError, TypeError):
                        reason = 'malformed'
        rows.append({'combo': combo, 'slot': slot, 'status': reason})
    return {'rows': rows, 'unexpected': extras}

def main():
    roster = {'combos':['A','B'], 'slots':['2027-10-01T20:00:10Z','2027-10-01T20:10:10Z'],
              'witness_verified':True, 'witness_at':'2027-10-01T19:59:00Z'}
    roster['commitment'] = roster_commitment(roster)
    ev=[]
    for combo in roster['combos']:
        for slot in roster['slots']:
            when = stamp(slot)
            fmt = lambda x: x.isoformat().replace('+00:00','Z')
            e={'combo':combo, 'slot':slot, 'asof':fmt(when-dt.timedelta(seconds=3)),
               'received':fmt(when-dt.timedelta(seconds=2)), 'payload':'synthetic-book',
               'payload_hash':sha(b'synthetic-book'), 'witness_verified':True,
               'witness_at':fmt(when-dt.timedelta(seconds=1))}
            e['witness_commitment'] = commitment(e)
            ev.append(e)
    fixtures=[]
    def check(name, r, events, expected_counts, expected_extras=0, expect_error=False):
        try:
            out=manifest(r,events)
            counts={}
            for row in out['rows']:
                counts[row['status']]=counts.get(row['status'],0)+1
            passed=(not expect_error and len(out['rows'])==4 and counts==expected_counts and len(out['unexpected'])==expected_extras)
            fixtures.append({'case':name,'pass':passed,'counts':counts,'extras':len(out['unexpected'])})
        except (ValueError, KeyError, TypeError) as exc:
            fixtures.append({'case':name,'pass':expect_error,'error':str(exc)})
    def changed(field,value, resign=False):
        x=copy.deepcopy(ev); x[0][field]=value
        if resign: x[0]['witness_commitment']=commitment(x[0])
        return x
    check('valid_grid',roster,ev,{'accepted':4})
    check('missing_all',roster,[],{'missing':4})
    check('duplicate',roster,ev+[copy.deepcopy(ev[0])],{'duplicate':1,'accepted':3})
    check('tampered_payload',roster,changed('payload','modified'),{'hash_mismatch':1,'accepted':3})
    check('changed_identity',roster,changed('combo','C'),{'missing':1,'accepted':3},1)
    check('changed_slot',roster,changed('slot','2027-10-01T21:00:00Z'),{'missing':1,'accepted':3},1)
    check('source_after_receive',roster,changed('asof','2027-10-01T20:00:09Z',True),{'time_violation':1,'accepted':3})
    check('receipt_after_decision',roster,changed('received','2027-10-01T20:00:11Z',True),{'time_violation':1,'accepted':3})
    check('witness_after_decision',roster,changed('witness_at','2027-10-01T20:00:11Z'),{'time_violation':1,'accepted':3})
    check('wrong_commitment',roster,changed('witness_commitment','0'*64),{'commitment_mismatch':1,'accepted':3})
    check('missing_witness',roster,changed('witness_verified',False),{'missing_witness':1,'accepted':3})
    check('malformed_hash',roster,changed('payload_hash','xyz'),{'malformed':1,'accepted':3})
    check('naive_clock',roster,changed('asof','2027-10-01T20:00:07'),{'malformed':1,'accepted':3})
    r=copy.deepcopy(roster); r['combos']=['A','A']; check('duplicate_roster',r,ev,None,expect_error=True)
    r=copy.deepcopy(roster); r['slots']=[r['slots'][0],r['slots'][0]]; check('duplicate_slot',r,ev,None,expect_error=True)
    r=copy.deepcopy(roster); r['witness_at']=r['slots'][0]; check('late_roster_witness',r,ev,None,expect_error=True)
    r=copy.deepcopy(roster); r['combos'][0]='C'; check('tampered_roster',r,ev,None,expect_error=True)
    extra=copy.deepcopy(ev[0]); extra['combo']='C'; check('unexpected_evidence',roster,ev+[extra],{'accepted':4},1)
    checks={'sha256_abc':sha(b'abc')=='ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad',
            'all_fixture_expectations':all(f['pass'] for f in fixtures),
            'valid_grid_four_unique_rows':len({(x['combo'],x['slot']) for x in manifest(roster,ev)['rows']})==4}
    result={'fixture_results':fixtures,'checks':checks,'scope':'synthetic only; no source authentication, quote or economic observation'}
    (HERE/'results.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({'cases':len(fixtures),'passed':sum(f['pass'] for f in fixtures),'checks':checks}))
    if not all(checks.values()): raise SystemExit(1)

if __name__=='__main__': main()
