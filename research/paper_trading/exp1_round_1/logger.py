"""Append-only local paper observer. This module has no network/trading imports.

Observe exact-line Kalshi/sportsbook gaps. An empty certification allowlist is
intentional: reference odds are never relabeled as our model probabilities.
"""
import argparse
import fcntl
import hashlib
import json
import math
import sqlite3
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BOOKS = {'Pinnacle', 'FanDuel', 'Bovada'}
VERSION = 'exp1_round_1-fresh-exact-strike-v1'


def stamp(value):
    d = datetime.fromisoformat(str(value).replace('Z', '+00:00'))
    if d.tzinfo is None:
        raise ValueError('Timestamps must include a timezone')
    return d.astimezone(timezone.utc)


def norm(value):
    return ''.join(c for c in unicodedata.normalize('NFKD', str(value or '')).lower() if c.isalnum())


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def fee(price, rate=.07):
    return math.ceil((price + rate*price*(1-price))*10000-1e-8)/10000-price


def implied(price):
    p = float(price)
    if not math.isfinite(p) or abs(p) < 100:
        raise ValueError('Expected nonzero American odds with magnitude at least 100')
    return 100/(100+p) if p > 0 else -p/(100-p)


def append_events(path, records):
    """Lock a ledger, append unseen event IDs, fsync; never truncate or rewrite."""
    import os
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    # a+ uses O_APPEND and does not truncate. Reading malformed history fails
    # closed: never repair it by dropping old records.
    with path.open('a+', encoding='utf-8') as f:
        fcntl.flock(f.fileno(), fcntl.LOCK_EX)
        f.seek(0)
        seen = {json.loads(line)['event_id'] for line in f if line.strip()}
        f.seek(0, 2)
        added = 0
        for record in records:
            if record['event_id'] in seen:
                continue
            f.write(json.dumps(record, sort_keys=True, allow_nan=False) + '\n')
            seen.add(record['event_id'])
            added += 1
        f.flush()
        os.fsync(f.fileno())
        return added


def reference(candidate, quotes, decision_at):
    """Backward join coherent two-sided book pairs; exact non-push strikes."""
    line = float(candidate['strike'])
    if candidate['market'] != 'ML' and line.is_integer():
        return None, [], 'integer_push_mismatch'
    pairs = defaultdict(dict)
    conflicting = set()
    for q in quotes:
        if q.get('source') not in BOOKS or str(q.get('event_id')) != str(candidate['sports_event_id']):
            continue
        if q.get('market') != candidate['market'] or norm(q.get('player')) != norm(candidate.get('player')):
            continue
        at = stamp(q['fetched_at'])
        if not timedelta(0) <= decision_at-at <= timedelta(minutes=5):
            continue
        selection = q.get('selection')
        qline = float(q['line']) if q.get('line') is not None else 0.
        if candidate['market'] == 'SPREAD':
            # Native YES is team margin > strike; selected team's handicap is -strike.
            selected = candidate['selection']
            target_line = -line if selection == selected else line
        else:
            target_line = 0. if candidate['market'] == 'ML' else line
        if qline != target_line:
            continue
        try:
            p = implied(q['price'])
        except (ValueError, TypeError):
            continue
        key = (q['source'], q['fetched_at'])
        if selection in pairs[key] and pairs[key][selection]['price'] != q['price']:
            conflicting.add(key)
        pairs[key][selection] = dict(q, implied=p)
    selected = candidate.get('selection', 'over')
    other = {'over':'under', 'under':'over', 'home':'away', 'away':'home'}.get(selected)
    if other is None:
        return None, [], 'unknown_orientation'
    latest = {}
    for (book, at), pair in sorted(pairs.items(), key=lambda kv: stamp(kv[0][1])):
        if (book, at) in conflicting or selected not in pair or other not in pair:
            continue
        a,b = pair[selected],pair[other]
        latest[book] = (a['implied']/(a['implied']+b['implied']), [a,b])
    if len(latest) < 2:
        return None, [], 'fewer_than_two_fresh_paired_books'
    ps = sorted(p for p, _ in latest.values())
    p = ps[len(ps)//2] if len(ps)%2 else sum(ps[len(ps)//2-1:len(ps)//2+1])/2
    if candidate['side'] == 'no':
        p = 1-p
    return p, [q for _, qs in latest.values() for q in qs], None


def observe(candidate, quotes, decision_at):
    at = stamp(decision_at)
    c = dict(candidate)
    captured = stamp(c['captured_at'])
    reasons = []
    if c['side'] not in {'yes','no'}:
        raise ValueError('side must be yes or no')
    if not timedelta(0) <= at-captured <= timedelta(seconds=60):
        reasons.append('native_snapshot_stale_or_future')
    if stamp(c['start_utc']) <= at:
        reasons.append('game_started_requires_separate_live_rule')
    if c.get('status') != 'active':
        reasons.append('market_not_active')
    if c.get('league') == 'nba' and c['market'] in {'TOTAL','TEAM_TOTAL'} and c['side'] == 'yes':
        reasons.append('uncertified_nba_total_over')
    ask = float(c['ask'])
    bid = float(c['bid'])
    if not 0 <= bid <= ask < 1 or ask <= 0:
        reasons.append('invalid_or_crossed_book')
    depth = c.get('depth')
    if depth is None or not math.isfinite(float(depth)) or float(depth) < 1:
        reasons.append('missing_or_subcontract_depth')
    ref, used, error = reference(c, quotes, captured)
    if error:
        reasons.append(error)
    net_gap = ref-ask-fee(ask) if ref is not None and 0 < ask < 1 else None
    if net_gap is None or net_gap < .05-1e-12:
        reasons.append('net_price_gap_below_five_cents')
    # This round certifies no family. The observer never treats market reference
    # odds or a caller-supplied p as a certified forecast.
    reasons.append('no_own_model_certificate_in_exp1_round_1')
    identity = dict(version=VERSION, ticker=c['ticker'], side=c['side'], captured_at=c['captured_at'])
    recorded=datetime.now(timezone.utc)
    return dict(event_id=digest(identity), event_type='screened_snapshot', strategy=VERSION,
        recorded_at=recorded.isoformat(), decision_at=at.isoformat(),
        is_replay=abs((recorded-at).total_seconds())>60,candidate=c, reference_quotes=used,
        reference_selected_probability=ref, own_certified_probability=None,
        net_price_gap=net_gap, price_opportunity=net_gap is not None and net_gap >= .05-1e-12,
        admission=False, reasons=reasons, actual_fill=False, real_allocation_dollars=0,
        execution='observed_quote_only', outcome=None)


def readonly(path):
    c = sqlite3.connect('file:'+str(Path(path).resolve())+'?mode=ro', uri=True, timeout=20)
    c.row_factory = sqlite3.Row
    c.execute('pragma query_only=on')
    return c


def scan(snapshots, master, as_of):
    """One bounded read per DB, no HTTP calls or database mutations.

    Native props, totals and oriented spreads use the dedicated ladder table.
    Moneyline depth is absent from this table; record that coverage limitation.
    """
    now = stamp(as_of)
    lo = (now-timedelta(minutes=5)).isoformat()
    hi = now.isoformat()
    with readonly(master) as db:
        events = {r['event_id']:dict(r) for r in db.execute('select * from events')}
    with readonly(snapshots) as db:
        native = [dict(r) for r in db.execute('select * from kalshi_ladder_snapshot where fetched_at>=? and fetched_at<=?', (lo,hi))]
        quotes = [dict(r) for r in db.execute("select * from line_snapshot where source in ('Pinnacle','FanDuel','Bovada') and fetched_at>=? and fetched_at<=?", (lo,hi))]
    latest = {}
    for r in native:
        if stamp(r['fetched_at']) <= now:
            old = latest.get(r['ticker'])
            if old is None or stamp(old['fetched_at']) < stamp(r['fetched_at']):
                latest[r['ticker']] = r
    records = []
    coverage = Counter()
    for r in latest.values():
        e = events.get(str(r.get('event_id')))
        if not e:
            coverage['unresolved_event'] += 1
            continue
        if r['market'] == 'SPREAD':
            tail = r['ticker'].split('-')[-1]
            aliases = {'GS':'GSW','SA':'SAS','NY':'NYK','NO':'NOP','WSH':'WAS','NJ':'NJD','LA':'LAK','TB':'TBL','SJ':'SJS'}
            team = ''.join(x for x in tail if x.isalpha())
            team = aliases.get(team, team)
            home = aliases.get(e.get('home_abbr'),e.get('home_abbr'))
            away = aliases.get(e.get('away_abbr'),e.get('away_abbr'))
            selection = 'home' if team == home else 'away' if team == away else None
            if not selection:
                coverage['unresolved_spread_team'] += 1
                continue
        else:
            selection = 'over'
        raw = json.loads(r['raw_json'])
        for side in ['yes','no']:
            ask, bid = r[side+'_ask'],r[side+'_bid']
            if ask is None or bid is None:
                coverage['missing_price'] += 1
                continue
            depth = r[side+'_ask_size']
            if side == 'no' and depth is None and r['yes_bid'] is not None and abs(ask+r['yes_bid']-1)<1e-8:
                depth = r['yes_bid_size']
            c = dict(ticker=r['ticker'],sports_event_id=r['event_id'],league=r['league'],market=r['market'],
                player=r['player'],strike=r['floor_strike'] if r['floor_strike'] is not None else r['line'],
                side=side,selection=selection,ask=ask,bid=bid,depth=depth,
                captured_at=r['fetched_at'],start_utc=e['start_utc'],status=raw.get('status'),
                source_snapshot_id=r['id'],rules_primary=raw.get('rules_primary'),rules_secondary=raw.get('rules_secondary'))
            records.append(observe(c,quotes,hi))
    audit = dict(event_type='scan_coverage', strategy=VERSION, as_of=hi,
        native_tickers=len(latest), reference_quote_rows=len(quotes), observations=len(records),
        gaps=sum(r['price_opportunity'] for r in records), coverage=dict(coverage),
        moneyline_coverage='not in dedicated ladder table; no invented depth or ticker',
        actual_fills=0,admissions=0,real_allocation_dollars=0)
    audit['event_id']=digest(audit)
    records.append(audit)
    return records


def grade_observations(ledger, master, as_of):
    """Append observed outcomes and explicit one-contract price scenarios.

    No observation is converted into a fill. Positive final counting stats
    prove participation; zero/missing/DNP/scalar outcomes stay unresolved.
    """
    now=stamp(as_of)
    path=Path(ledger)
    with path.open() as f:
        observations=[json.loads(line) for line in f if line.strip()]
    opportunities=[r for r in observations if r.get('event_type')=='screened_snapshot' and r.get('price_opportunity')]
    with readonly(master) as db:
        forecasts=[dict(r) for r in db.execute("select * from forecasts where status='graded' and actual>0 and graded_at is not null")]
        events={r['event_id']:dict(r) for r in db.execute('select * from events where completed=1')}
    actuals=defaultdict(set)
    for r in forecasts:
        if stamp(r['graded_at'])<=now:
            actuals[(r['event_id'],norm(r['player']),'PROP:'+r['market'])].add(float(r['actual']))
    rows=[]
    for r in opportunities:
        c=r['candidate'];market=c['market'];eid=str(c['sports_event_id'])
        if stamp(r['decision_at'])>now:
            continue
        actual=None
        if market.startswith('PROP:'):
            vals=actuals.get((eid,norm(c['player']),market),set())
            if len(vals)==1:
                actual=next(iter(vals))
        else:
            e=events.get(eid)
            if e and e.get('updated_at') and stamp(e['updated_at'])<=now and e['home_score'] is not None and e['away_score'] is not None:
                h,a=float(e['home_score']),float(e['away_score'])
                actual=h+a if market=='TOTAL' else h-a if c['selection']=='home' else a-h
        if actual is None:
            continue
        yes=actual>float(c['strike'])
        value=float(yes if c['side']=='yes' else not yes)
        identity=dict(observation_id=r['event_id'],settlement_value=value,actual=actual,strategy=VERSION)
        rows.append(dict(event_id=digest(identity),event_type='outcome_observation',
            observation_id=r['event_id'],recorded_at=datetime.now(timezone.utc).isoformat(),
            graded_as_of=now.isoformat(),actual=actual,settlement_value=value,
            actual_fill=False,one_contract_ask_fill_scenario_pnl=value-c['ask']-fee(c['ask']),
            scenario_only=True,real_allocation_dollars=0,
            source='captured positive graded stat / completed game score; not exchange settlement confirmation'))
    return rows


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--snapshots',type=Path,default=ROOT/'data/snapshots.db')
    ap.add_argument('--master',type=Path,default=ROOT/'data/master.db')
    ap.add_argument('--as-of',default=datetime.now(timezone.utc).isoformat())
    ap.add_argument('--ledger',type=Path,default=HERE/'ledger.jsonl')
    ap.add_argument('--grade',action='store_true',help='Append known outcomes to an existing ledger; no invented fills')
    args=ap.parse_args()
    target=args.ledger.resolve()
    if not target.is_relative_to(HERE) or target.suffix!='.jsonl':
        ap.error('Ledger must be a .jsonl file inside '+str(HERE))
    rows=grade_observations(target,args.master,args.as_of) if args.grade else scan(args.snapshots,args.master,args.as_of)
    # Explicit provenance also covers ledgers made by the initial smoke test,
    # whose recorded_at field represented the supplied replay time.
    provenance=dict(event_type='execution_provenance',strategy=VERSION,as_of=stamp(args.as_of).isoformat(),
        mode='grade' if args.grade else 'scan',input_databases=[str(args.snapshots.resolve()),str(args.master.resolve())],
        timestamp_note='decision_at/as_of is a replay cutoff; this event records actual execution time; earlier smoke-test recorded_at fields used the replay cutoff')
    provenance['event_id']=digest(provenance)
    provenance['recorded_at']=datetime.now(timezone.utc).isoformat()
    rows.append(provenance)
    added=append_events(target,rows)
    print(json.dumps(dict(added=added,ledger=str(target),last_event=rows[-1] if rows else None),sort_keys=True))


if __name__=='__main__':main()
