#!/usr/bin/env python3
"""Dabble results tracker (executor build): grade every slip delivered to Blaine.

Usage:
  python3 research/dabble_tracking/grade_dabble_exec.py            # grade all slips/*.json, write ledger + summary
  python3 research/dabble_tracking/grade_dabble_exec.py add FILE   # add a new slip manifest (same schema), then grade

Slip manifest schema (research/dabble_tracking/slips/<slip_id>.json):
  {"slip_id": "2026-11-03_d16", "date": "2026-11-03", "mode": "hedge", "placed_status": "delivered", "legs": [
     {"player": "...", "team": "BOS", "league": "nba|nhl|nfl|cfb|null", "market": "threes", "line": 2.5,
      "side": "less|more", "game": "BOS@HOU", "model_p": 0.66, "tap": "0.9x|1.1x|null"}]}
Grading: ESPN final box scores (site.api.espn.com summary), cached in research/dabble_tracking/boxes/.
Dabble rules: DNP / inactive (ESPN 'Out' injury listing) = void, leg drops out and the slip pays at the smaller size;
a push on a whole-number line is also void. Payout tier = data/dabble_payouts.json (hedge table when the slip
has misses or >=13 legs, else all-in) x product of shield/boost taps. Dabble's betslip multiplier is final.
Outputs: data/real_bets/dabble_ledger.csv, data/real_bets/dabble_slips_summary.json (new files, regenerated each run).
"""
import csv, json, math, pathlib, re, sys, time, urllib.request, datetime as dt
import importlib.util
from collections import defaultdict

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from models.grade_evidence import matched_rows, explicit_dnp  # noqa: E402
from models.harness import norm_name  # noqa: E402
_spec = importlib.util.spec_from_file_location('cr_grading', ROOT / 'research/codex_review_2026-11-02/grading.py')
_g = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(_g)
espn_stat = _g.stat

SLIPS = HERE / 'slips'; BOXES = HERE / 'boxes'
LEDGER = ROOT / 'data/real_bets/dabble_ledger.csv'
SUMMARY = ROOT / 'data/real_bets/dabble_slips_summary.json'
PAYOUTS = json.load(open(ROOT / 'data/dabble_payouts.json'))
SPORT = {'nba': 'basketball/nba', 'nhl': 'hockey/nhl', 'nfl': 'football/nfl', 'cfb': 'football/college-football'}
UA = {'User-Agent': 'Mozilla/5.0'}

def fetch(url, path, cache_if):
    if path.exists(): return json.loads(path.read_text())
    err = None
    for i in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                d = json.loads(r.read())
            path.parent.mkdir(parents=True, exist_ok=True)
            if cache_if(d): path.write_text(json.dumps(d))
            return d
        except Exception as e:  # noqa: BLE001
            err = e; time.sleep(1 + i)
    raise RuntimeError(f'{url}: {err}')

def final(d):
    return d.get('header', {}).get('competitions', [{}])[0].get('status', {}).get('type', {}).get('completed') is True

def boxes_for(league, date):
    ymd = date.replace('-', '')
    extra = '&groups=80&limit=300' if league == 'cfb' else ''
    sb = fetch(f'https://site.api.espn.com/apis/site/v2/sports/{SPORT[league]}/scoreboard?dates={ymd}{extra}',
               BOXES / f'sb_{league}_{ymd}.json',
               lambda d: d.get('events') and all(e.get('status', {}).get('type', {}).get('completed') for e in d['events']))
    out = []
    for ev in sb.get('events', []):
        eid = ev['id']
        box = fetch(f'https://site.api.espn.com/apis/site/v2/sports/{SPORT[league]}/summary?event={eid}',
                    BOXES / f'{league}_{eid}.json', final)
        out.append((eid, final(box), ev.get('shortName'), box))
    return out

def dates_for(date):
    d0 = dt.date.fromisoformat(date)
    return [date, (d0 + dt.timedelta(days=1)).isoformat()]  # late / Sunday-night / Monday games

_cache = {}
def games(lg, d):
    if (lg, d) not in _cache: _cache[(lg, d)] = boxes_for(lg, d)
    return _cache[(lg, d)]

def leagues_of(leg):
    return [leg['league']] if leg.get('league') else ['nba', 'nhl', 'nfl']

def find_box(leg, date):
    for lg in leagues_of(leg):
        for d in dates_for(date):
            for eid, done, name, box in games(lg, d):
                if leg.get('event_id') and str(leg['event_id']) != str(eid): continue
                if matched_rows(box, lg, leg['player']): return lg, eid, done, name, box
    return None

def injury_listing(leg, date):
    for lg in leagues_of(leg):
        for d in dates_for(date):
            for eid, done, name, box in games(lg, d):
                for t in box.get('injuries', []):
                    for i in t.get('injuries', []):
                        if norm_name(i.get('athlete', {}).get('displayName', '')) == norm_name(leg['player']):
                            return lg, eid, done, name, i.get('status')
    return None

def grade_leg(leg, date):
    f = find_box(leg, date)
    if f is None:
        inj = injury_listing(leg, date)
        if inj and inj[2] and str(inj[4]).lower() in ('out', 'doubtful', 'injured reserve', 'suspension'):
            return {'league': inj[0], 'event_id': inj[1], 'espn_game': inj[3], 'result': 'void',
                    'reason': f'inactive ({inj[4]} on ESPN injury report; Dabble voids)'}
        if leg['market'] in ('anytime_td', 'rush_tds', 'rec_tds') and leg['side'] == 'less':
            return {'result': 'unresolved', 'reason': 'no box row: inactive (void) or active with no touches (hit); confirm in Dabble'}
        return {'result': 'unresolved', 'reason': 'player not in any ESPN box (date or next day)'}
    lg, eid, done, name, box = f
    base = {'league': lg, 'event_id': eid, 'espn_game': name}
    if not done: return {**base, 'result': 'pending', 'reason': 'game not final'}
    if explicit_dnp(box, lg, leg['player']): return {**base, 'result': 'void', 'reason': 'DNP (Dabble voids)'}
    v = espn_stat(box, lg, leg['player'], leg['market'])
    if v is None: return {**base, 'result': 'unresolved', 'reason': 'stat missing in box'}
    if v == leg['line']: return {**base, 'result': 'void', 'actual': v, 'reason': 'push (Dabble voids)'}
    win = v > leg['line'] if leg['side'] == 'more' else v < leg['line']
    return {**base, 'result': 'hit' if win else 'miss', 'actual': v, 'reason': 'final ESPN box'}

def tap_factor(tap):
    if not tap: return 1.0
    if isinstance(tap, (int, float)): return float(tap)
    m = re.search(r'([0-9.]+)x', str(tap))
    return float(m.group(1)) if m else 1.0

def payout(n, misses, taps):
    if n < 2: return 0.0
    if misses == 0 and n <= 12: base = PAYOUTS['all_in'].get(str(n), 0.0)
    else: base = PAYOUTS['hedge'].get(str(n), {}).get(str(misses), 0.0)
    return base * math.prod(taps)

def agg(key, data):
    d = defaultdict(lambda: [0, 0])
    for r in data:
        if r['hit'] == '': continue
        d[key(r)][0] += r['hit']; d[key(r)][1] += 1
    return {k: {'hits': h, 'n': n, 'rate': round(h / n, 3)} for k, (h, n) in sorted(d.items(), key=lambda x: -x[1][1])}

def breakdowns(data):
    return {'overall': agg(lambda r: 'all', data), 'by_sport': agg(lambda r: r['league'], data),
            'by_side': agg(lambda r: r['side'], data), 'by_stat': agg(lambda r: f"{r['league']} {r['stat']}", data),
            'by_stat_side': agg(lambda r: f"{r['league']} {r['stat']} {r['side']}", data)}

def main():
    slips = [json.loads(p.read_text()) for p in sorted(SLIPS.glob('*.json'))]
    rows, summ = [], []
    for s in slips:
        c = defaultdict(int); taps = []
        for i, leg in enumerate(s['legs'], 1):
            g = grade_leg(leg, s['date']); r = g['result']; c[r] += 1
            if r in ('hit', 'miss'): taps.append(tap_factor(leg.get('tap')))
            rows.append({'slip_id': s['slip_id'], 'date': s['date'], 'leg_no': i, 'player': leg['player'], 'team': leg.get('team') or '',
                         'league': g.get('league') or leg.get('league') or '', 'game': leg.get('game') or g.get('espn_game') or '',
                         'stat': leg['market'], 'side': leg['side'].capitalize(), 'line': leg['line'], 'actual': g.get('actual', ''),
                         'result': r, 'hit': {'hit': 1, 'miss': 0}.get(r, ''), 'model_p': leg.get('model_p') or '',
                         'tap': leg.get('tap') or '', 'espn_event': g.get('event_id', ''), 'note': g.get('reason', ''),
                         'placed_status': s.get('placed_status', 'delivered')})
        n = c['hit'] + c['miss']; complete = c['pending'] == 0 and c['unresolved'] == 0
        mult = payout(n, c['miss'], taps) if complete else None
        # bounds when some legs are unresolved (each could be hit or void)
        if not complete and c['pending'] == 0:
            lo = payout(n, c['miss'], taps); hi = payout(n + c['unresolved'], c['miss'], taps + [1.0] * c['unresolved'])
        else: lo = hi = mult
        summ.append({'slip_id': s['slip_id'], 'date': s['date'], 'title': s.get('title'), 'placed_status': s.get('placed_status'),
                     'legs': len(s['legs']), 'graded': n, 'hits': c['hit'], 'misses': c['miss'], 'voids': c['void'],
                     'pending': c['pending'], 'unresolved': c['unresolved'], 'full_win': complete and c['miss'] == 0 and n > 0,
                     'est_multiplier': None if mult is None else round(mult, 3),
                     'est_multiplier_range_if_unresolved': None if complete else [lo, hi],
                     'cashed_est': bool(mult and mult >= 1.0), 'stake': s.get('stake'), 'source': s.get('source'), 'note': s.get('note')})
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    with open(LEDGER, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    window = [r for r in rows if r['date'] >= '2026-10-25']
    seen, uniq = set(), []
    for r in window:
        k = (r['date'], r['player'], r['stat'], r['side'], r['line'])
        if k not in seen: seen.add(k); uniq.append(r)
    out = {'generated_at': dt.datetime.now().astimezone().isoformat(timespec='seconds'),
           'payout_note': 'est_multiplier = data/dabble_payouts.json table x product of shield/boost taps. Blaine reported 16/16 standard = 7,000x on Oct 30 (table says 10,000x), so tiers may differ; the Dabble betslip is final.',
           'slips': summ,
           'since_oct25_all_slip_rows': breakdowns(window),
           'since_oct25_unique_picks': breakdowns(uniq),
           'oct21_real_entries': breakdowns([r for r in rows if r['date'] < '2026-10-25'])}
    SUMMARY.write_text(json.dumps(out, indent=1))
    for s in summ:
        print(f"{s['slip_id']:28s} {s['hits']}/{s['graded']} void={s['voids']} pend={s['pending']} unres={s['unresolved']} "
              f"full_win={s['full_win']} est_mult={s['est_multiplier']} range={s['est_multiplier_range_if_unresolved']}")
    print('since Oct 25 (all slip rows):', out['since_oct25_all_slip_rows']['overall'])
    print('since Oct 25 (unique picks):', out['since_oct25_unique_picks']['overall'])

if __name__ == '__main__':
    if LEDGER.exists() or SUMMARY.exists():
        sys.exit('Historical outputs already exist; refusing to overwrite data/real_bets. '
                 'Use grade_dabble.py --output-dir NEW_DIRECTORY for the audited grader.')
    if len(sys.argv) > 2 and sys.argv[1] == 'add':
        s = json.loads(pathlib.Path(sys.argv[2]).read_text())
        dest = SLIPS / f"{s['slip_id']}.json"
        if dest.exists(): sys.exit(f'{dest} already exists; slips are append-only')
        dest.write_text(json.dumps(s, indent=1))
    main()
