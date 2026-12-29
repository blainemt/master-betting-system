"""Grade every saved Dabble slip leg from ESPN boxes (+ NFL from grade ledgers). Writes /tmp/gb151_bt/slip_legs.json."""
import sys, json, glob, os, csv, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import grade_lib as g
DT = g.DT

led = collections.defaultdict(list)
for f in glob.glob(os.path.join(DT, 'builders/*/grade_*/dabble_ledger.csv')):
    for r in csv.DictReader(open(f)):
        led[r['slip_id']].append(r)

def stat_of(l):
    s = l.get('stat') or l.get('market') or ''
    s = s.replace('PROP:player_', '')
    return {'shots': 'shots_on_goal', 'three-made': 'threes'}.get(s, s)

def mult_of(l):
    for k in ('est_multiplier', 'multiplier', 'inferred_multiplier', 'app_multiplier', 'actual_multiplier'):
        v = l.get(k)
        if isinstance(v, (int, float)):
            return float(v)
        if isinstance(v, str):
            try:
                return float(v.lower().rstrip('x'))
            except Exception:
                pass
    return None

def prob(l, *keys):
    for k in keys:
        v = l.get(k)
        if isinstance(v, (int, float)):
            return float(v)
    return None

out = []
for f in sorted(glob.glob(os.path.join(DT, 'slips/*.json'))):
    d = json.load(open(f))
    sid = os.path.basename(f)[:-5]
    legs = d.get('legs') or []
    lrows = led.get(sid) or led.get(d.get('slip_id')) or []
    for i, l in enumerate(legs):
        lg = l.get('league') or l.get('sport')
        stat = stat_of(l)
        side = str(l.get('side') or '').lower()
        eid = l.get('espn_event') or l.get('event_id') or g.find_event(lg, l.get('game'), l.get('start_utc'))
        res, val = None, None
        if lg in ('nba', 'nhl', 'nfl') and eid:
            res, val = g.grade(lg, eid, l.get('player'), stat, side, l.get('line'))
        if (res is None or res in ('no_box', 'not_found', 'unsupported')) and lrows:
            for r in lrows:
                if g.norm(r['player']) == g.norm(l.get('player')) and r['market'].replace('PROP:player_', '') in (stat, l.get('stat')) and r['side'].lower() == side:
                    res, val = r['result'], r['actual']
                    break
        if res is None and lrows:
            for r in lrows:
                if g.norm(r['player']) == g.norm(l.get('player')) and r['side'].lower() == side and abs(float(r['line'] or 0) - float(l.get('line') or 0)) < 1e-9:
                    res, val = r['result'], r['actual']
                    break
        out.append(dict(slip=sid, date=sid[:10], idx=i, n_legs=len(legs), cohort=d.get('cohort'), status=d.get('status'),
                        league=lg, player=l.get('player'), team=l.get('team'), stat=stat, side=side, line=l.get('line'),
                        game=l.get('game'), event=eid, mult=mult_of(l),
                        decimal=prob(l, 'dabble_decimal_at_build', 'dabble_decimal_at_delivery', 'decimal', 'board_decimal'),
                        market_novig=prob(l, 'market_novig_p', 'dabble_novig_p', 'market_p'),
                        p_est=prob(l, 'p_est', 'blend_p'), model_p=prob(l, 'model_p'),
                        sharp=prob(l, 'book_novig_p', 'sharp_p'), result=res, actual=val))
json.dump(out, open('/tmp/gb151_bt/slip_legs.json', 'w'), indent=0, default=str)
c = collections.Counter((o['result']) for o in out)
print(len(out), dict(c))
by = collections.defaultdict(collections.Counter)
for o in out:
    by[o['slip']][o['result']] += 1
for s in sorted(by):
    print(s, dict(by[s]))
