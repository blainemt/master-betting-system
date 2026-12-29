#!/usr/bin/env python3
"""Build today's Dabble offered pool from the PUBLIC feed + Blaine's screenshot observations. Read-only on the network;
writes: app_offer_observations_2026-12-08.json (via app_offers.record_observations), ../dabble_offered_pool_2026-12-08.json,
and updates ../app_not_offered.json (archive of removed entries -> ../app_not_offered_archive.json)."""
import json, os, sys, time, collections
from datetime import datetime, timezone
HERE = os.path.dirname(os.path.abspath(__file__)); D = os.path.join(HERE, '..'); sys.path.insert(0, D); sys.path.insert(0, HERE)
import app_offers, dabble_feed, slip_estimator as se, importlib.util
from zoneinfo import ZoneInfo
PT = ZoneInfo('America/Los_Angeles'); TODAY = datetime.now(PT).date(); NOW = time.time()
s = importlib.util.spec_from_file_location('legs', os.path.join(HERE, 'screenshot_legs_20261208.py')); L = importlib.util.module_from_spec(s); s.loader.exec_module(L)
cands = json.load(open(os.path.join(D, 'builders/2026-12-08_dabble/cands.json')))
STAT = {(r['league'], r['raw_type']): r['stat'] for r in cands}
rows = dabble_feed.fetch_board()
fetched = datetime.now(PT).isoformat()
RAW = {('nhl', 'shots_on_goal'): 'shots', ('nba', 'threes'): 'three-made'}
frow = {(r['league'], r['player'], r['raw_type'], r['line']): r for r in rows}
# 1) screenshot observations
obs = []; verified = {}
for lg, p, team, g, stat, raw, line, lm, mm, sel in L.LEGS:
    r = frow.get((lg, p, RAW.get((lg, stat), stat), line)) or next((c for c in cands if c['player'] == p and c['stat'] == stat and c['line'] == line), None)
    start = r['start_utc']
    for side, tag in (('less', lm), ('more', mm)):
        obs.append(dict(league=lg, player=p, team=team, game=g, stat=stat, selection=side, line=line, start_utc=start, offered=True,
                        source='app_screenshot', observed_at=L.OBSERVED_AT, app_multiplier=tag,
                        tag='shield' if tag < 1 else ('boost' if tag > 1 else 'standard'), selected=(side == sel),
                        note='Blaine screenshot 2026-12-08 2:01 PM PT, 15-leg slip; transcribed by main Grok Bot'))
        verified[(lg, p, stat, line, side)] = tag
added = app_offers.record_observations(os.path.join(HERE, 'app_offer_observations_2026-12-08.json'), obs)
# gate check: observation within 15 min is accepted by app_offers.offered()
t = datetime.fromisoformat(L.OBSERVED_AT).astimezone(timezone.utc)
chk = app_offers.offered(dict(league='nhl', player='Kyle Connor', stat='points', selection='more', line=0.5, start_utc=obs[0]['start_utc']), obs, now=t.replace(minute=t.minute + 5))
# 2) pool
NO_LESS05 = lambda lg, st, line, side: lg == 'nhl' and st == 'assists' and side == 'less' and line == 0.5
entries = []; excluded = []
for r in rows:
    if r['period']: continue
    sdt = datetime.fromisoformat(r['start_utc'].replace('Z', '+00:00'))
    if sdt.astimezone(PT).date() != TODAY or sdt.timestamp() < NOW + 300: continue
    lg = r['league']; st = STAT.get((lg, r['raw_type'])) or r['raw_type'].replace('-', '_')
    for side, price, opp in (('more', r['over_price'], r['under_price']), ('less', r['under_price'], r['over_price'])):
        e = dict(league=lg, game=r['game'], start_pt=r['start_pt'], start_utc=r['start_utc'], player=r['player'], stat=st, line=r['line'], side=side,
                 decimal=price, opp_decimal=opp)
        v = verified.get((lg, r['player'], st, r['line'], side))
        if v is not None:
            e.update(est_multiplier=v, kind='shield' if v < 1 else ('boost' if v > 1 else 'standard'), offered='yes', confidence='screenshot_verified',
                     fit_multiplier=se.leg_multiplier(price)[0])
        else:
            m, kind, conf = se.leg_multiplier(price)
            e.update(est_multiplier=m, kind=kind, offered='presumed', confidence='feed_inferred_' + ('fit_range' if conf.startswith('fit') else 'extrapolated' if conf.startswith('extra') else 'standard'))
            if lg == 'nhl' and st == 'points' and side == 'less' and r['line'] == 0.5: e['caveat'] = 'NHL points Less 0.5 often missing in app (Dec 3); 2 of 2 checked today were offered'
        if NO_LESS05(lg, st, r['line'], side):
            e['offered'] = 'likely_not_offered'; excluded.append(e); continue
        entries.append(e)
cnt = lambda f: dict(collections.Counter(f(e) for e in entries))
pool = dict(date=str(TODAY), built_pt=fetched, source='api.dabble.com public feed (read-only) + Blaine screenshots 2:01 PM PT',
    method=dict(per_leg='est_multiplier = screenshot tag when verified, else rounded log-linear fit of feed decimal (shield_fit.py; a=%.4f b=%.4f), 1.0 when decimal 1.95-2.05' % (se._FIT['a'], se._FIT['b']),
        slip='payout ~= base(n) x product(est_multiplier); 16/16 all-standard = 7000x (see slip_estimator.py: estimate_slip); shields are a bracket (estimate..high)',
        offered_levels='yes = screenshot-verified both sides; presumed = both sides on public feed (feed does not prove the app shows a side: Walker/Brown Less were hidden Nov 25); likely_not_offered = excluded by type rule (NHL assists Less 0.5)',
        warning='BLAINE_STANDING_ORDERS: read badges from screenshots, never infer from decimal odds. feed_inferred multipliers are estimates (LOO exact-tag 83%, +-0.1 100% on 30 sides, only inside decimal 1.47-1.67 / 2.50-3.14)',
        slip_rules='<=1 leg per team per stat; one stat per player; shield/boost slips cannot stack same team/game too closely'),
    counts=dict(entries=len(entries), by_league=cnt(lambda e: e['league']), by_confidence=cnt(lambda e: e['confidence']), by_kind=cnt(lambda e: e['league']+':'+e['kind']),
                by_offered=cnt(lambda e: e['offered']), excluded_likely_not_offered=len(excluded)),
    entries=entries, excluded_likely_not_offered=excluded)
json.dump(pool, open(os.path.join(D, 'dabble_offered_pool_2026-12-08.json'), 'w'), indent=1)
# 3) app_not_offered.json
f = os.path.join(D, 'app_not_offered.json'); no = json.load(open(f)); keep = []; gone = []
for e in no['entries']:
    (gone if e.get('player') and e.get('date') == '2026-12-03' else keep).append(e)
for e in keep:
    if e.get('status') == 'unverified_and_likely_missing':
        e['source'] += ' | Dec 8 2:01 PM PT screenshots: Kyle Connor and Roman Josi points Less 0.5 ARE offered (1.6x / 1.4x boost tags); 1.5 points Less offered for Draisaitl/Boldy (0.6x). Still treat as unverified per player.'
        e['date'] = '2026-12-08'
for p, team in (('Kyle Connor', 'WPG'), ('Roman Josi', 'NSH')):
    keep.append(dict(player=p, team=team, league='nhl', market='points', side='less', line=0.5, date='2026-12-08', offered=True, status='confirmed_offered',
                     source='Blaine app screenshots Dec 8 2:01 PM PT (Less tag %sx boost); overrides NHL points Less 0.5 type default for this player' % ('1.6' if p == 'Kyle Connor' else '1.4')))
no['entries'] = keep; json.dump(no, open(f, 'w'), indent=1)
arc = os.path.join(D, 'app_not_offered_archive.json')
json.dump(dict(description='Entries removed from app_not_offered.json on 2026-12-08 as stale (Dec 3 games finished).', entries=gone), open(arc, 'w'), indent=1)
print('obs added', added, 'gate ok', bool(chk), 'verified sides', len(verified)); print(json.dumps(pool['counts'], indent=0)); print('not_offered kept', len(keep), 'archived', len(gone))
nb = collections.Counter((e['league'], e['kind']) for e in entries if e['confidence'] == 'screenshot_verified'); print('verified', dict(nb))
top = sorted([e for e in entries if e['kind'] == 'boost'], key=lambda e: -e['est_multiplier'])[:12]
for e in top: print(e['league'], e['player'], e['stat'], e['line'], e['side'], e['decimal'], e['est_multiplier'], e['confidence'])
