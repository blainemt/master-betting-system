#!/usr/bin/env python3
"""Edge Scout nightly OOS grader (read-only on every source; writes only under research/edge_scout/).

  python3 research/edge_scout/oos_grade.py capture   # save pre-tip Dabble NBA board (public feed) to oos_boards/
  python3 research/edge_scout/oos_grade.py grade     # grade EDGE-1058 / EDGE-1052 / E4 blend legs, write oos_latest.json

Frozen specs: SCREEN.md 3d + idea_bank.jsonl frozen_rule (frozen 2026-12-08 15:15 PST). Only games tipping after the freeze.
Board sources: research/edge_scout/oos_boards/nba_*.json (own captures, pre-tip rows only) and
research/dabble_tracking/dabble_offered_pool_<date>.json (Dabble Picks pool, standard lines).
Main line per (player, stat, game) = line whose over/under decimals are closest to even (mode across captures).
avg20 / results: ESPN public athlete gamelog (regular season). Prior-line history (EDGE-1052): boards above +
newest research/daily_grading_*/dabble_snapshot/pick_log_snapshot.json.gz (venue Dabble, dabble_line).
No live DBs touched. No book no-vig (Odds API gone), so the "hit - book no-vig >= 0" leg of the success rule is not checked.
"""
import sys, os, json, glob, gzip, math, re, time, unicodedata, urllib.request
from collections import defaultdict, Counter
from datetime import datetime, timezone, timedelta
ROOT = '/workspace/master-betting'; ES = ROOT + '/research/edge_scout'; BD = ES + '/oos_boards'
FREEZE = datetime(2026, 12, 8, 23, 15, tzinfo=timezone.utc)
BE = 0.5345
STATS = {'points': 'points', 'rebounds': 'totalRebounds', 'assists': 'assists', 'threes': 'threePointFieldGoalsMade-threePointFieldGoalsAttempted'}
UA = {'User-Agent': 'Mozilla/5.0', 'Accept': 'application/json'}

def get(url, tries=4):
    for i in range(tries):
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30))
        except Exception as e:
            if i == tries - 1: raise
            time.sleep(5 * (i + 1))

def norm(n):
    n = unicodedata.normalize('NFKD', n).encode('ascii', 'ignore').decode().lower()
    n = re.sub(r'[^a-z ]', '', n.replace('-', ' '))
    return ' '.join(w for w in n.split() if w not in ('jr', 'sr', 'ii', 'iii', 'iv'))

def stat_of(raw):
    raw = (raw or '').lower().replace('player_', '')
    return {'points': 'points', 'rebounds': 'rebounds', 'total_rebounds': 'rebounds', 'assists': 'assists', 'threes': 'threes',
            'three_made': 'threes', 'three-made': 'threes', 'threes_made': 'threes', 'three_pointers_made': 'threes', '3pt_made': 'threes'}.get(raw)

def capture():
    sys.path.insert(0, ROOT + '/research/dabble_tracking/board')
    import dabble_feed
    rows = dabble_feed.fetch_board(('nba',))
    now = datetime.now(timezone.utc)
    keep = [r for r in rows if not r.get('period') and stat_of(r.get('raw_type')) and datetime.fromisoformat(r['start_utc'].replace('Z', '+00:00')) > now]
    os.makedirs(BD, exist_ok=True)
    out = BD + '/nba_' + now.strftime('%Y%m%dT%H%M%SZ') + '.json'
    json.dump(dict(fetched_at=now.isoformat(), source='api.dabble.com public feed via dabble_tracking/board/dabble_feed.py', rows=keep), open(out, 'w'))
    print('captured', len(keep), 'pre-tip NBA rows ->', out, Counter(r.get('raw_type') for r in keep).most_common(8))

def board_lines():
    """{(normname, stat, gamekey): Counter(line)} with gamekey = start_utc date+teams; also display names."""
    lines = defaultdict(Counter); meta = {}
    for f in sorted(glob.glob(BD + '/nba_*.json')):
        d = json.load(open(f)); fa = datetime.fromisoformat(d['fetched_at'])
        best = {}
        for r in d['rows']:
            st = stat_of(r.get('raw_type'))
            start = datetime.fromisoformat(r['start_utc'].replace('Z', '+00:00'))
            if not st or r.get('period') or start <= fa: continue
            k = (norm(r['player']), st, r['start_utc'][:10] + '|' + r['game'])
            gap = abs(math.log(r['over_price']) - math.log(r['under_price']))
            if k not in best or gap < best[k][0]: best[k] = (gap, r['line'])
            meta[k] = dict(player=r['player'], game=r['game'], start=start.isoformat())
        for k, (g, ln) in best.items(): lines[k][ln] += 1
    for f in sorted(glob.glob(ROOT + '/research/dabble_tracking/dabble_offered_pool_*.json')):
        d = json.load(open(f)); built = datetime.fromisoformat(d['built_pt'])
        seen = set()
        for r in d['entries']:
            if r['league'] != 'nba' or r['stat'] not in STATS: continue
            start = datetime.fromisoformat(r['start_utc'].replace('Z', '+00:00'))
            if start <= built: continue
            k = (norm(r['player']), r['stat'], r['start_utc'][:10] + '|' + r['game'])
            if k in seen: continue
            seen.add(k); lines[k][r['line']] += 1
            meta[k] = dict(player=r['player'], game=r['game'], start=start.isoformat())
    return lines, meta

def prior_line_history(lines, meta):
    """{(normname, stat): {date_pt: modal line}} from boards + pick_log snapshot."""
    h = defaultdict(lambda: defaultdict(Counter))
    for k, c in lines.items():
        d = (datetime.fromisoformat(meta[k]['start']) - timedelta(hours=8)).date().isoformat()
        h[(k[0], k[1])][d][c.most_common(1)[0][0]] += 1
    snaps = sorted(glob.glob(ROOT + '/research/daily_grading_*/dabble_snapshot/pick_log_snapshot.json.gz'))
    if snaps:
        for r in json.load(gzip.open(snaps[-1])):
            if r.get('league') != 'nba' or r.get('venue') != 'Dabble': continue
            st = stat_of((r.get('market') or '').replace('PROP:', ''))
            ln = r.get('dabble_line') if r.get('dabble_line') is not None else r.get('line')
            if st and ln is not None: h[(norm(r['player']), st)][r['game_date']][float(ln)] += 1
    return h, (snaps[-1] if snaps else None)

def athlete_ids():
    ids = {}
    for f in sorted(glob.glob(ROOT + '/data/predictions/nba_2026-12-*.json')):
        if not re.search(r'nba_\d{4}-\d\d-\d\d(_\d{4})?\.json$', f): continue
        try: pl = json.load(open(f)).get('players', {})
        except Exception: continue
        for v in pl.values():
            if v.get('athlete_id') and v.get('display'): ids[norm(v['display'])] = str(v['athlete_id'])
    return ids

def gamelog(aid, cache):
    if aid in cache: return cache[aid]
    j = get('https://site.web.api.espn.com/apis/common/v3/sports/basketball/nba/athletes/%s/gamelog' % aid)
    names = j.get('names', []); games = []
    for s in j.get('seasonTypes', []):
        if 'Regular' not in s.get('displayName', ''): continue
        for c in s.get('categories', []):
            for e in c.get('events', []) or []:
                ev = j['events'].get(e['eventId']);
                if not ev: continue
                row = dict(zip(names, e['stats']))
                vals = {}
                for st, key in STATS.items():
                    v = row.get(key)
                    if v is None: continue
                    vals[st] = float(v.split('-')[0]) if st == 'threes' else float(v)
                games.append(dict(event=e['eventId'], date=ev['gameDate'], vals=vals))
    games.sort(key=lambda g: g['date']); cache[aid] = games
    return games

def wilson(k, n, z=1.96):
    if n == 0: return (None, None)
    p = k / n; d = 1 + z * z / n; c = p + z * z / (2 * n); r = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return ((c - r) / d, (c + r) / d)

def p_one_sided(k, n, p0=BE):
    if n == 0: return None
    return sum(math.comb(n, i) * p0 ** i * (1 - p0) ** (n - i) for i in range(k, n + 1))

def summarize(picks):
    s = [p for p in picks if p['result'] in ('win', 'loss')]
    n = len(s); k = sum(p['result'] == 'win' for p in s)
    lo, hi = wilson(k, n)
    return dict(n=n, wins=k, hit=(k / n if n else None), ci95=[lo, hi], p_one_sided_vs_be=p_one_sided(k, n),
                roi_leg_equiv=((k / n) / BE - 1 if n else None), games=len(set(p['game'] for p in s)),
                dates=sorted(set(p['date_pt'] for p in s)), voids=sum(p['result'] == 'void' for p in picks),
                pending=sum(p['result'] == 'pending' for p in picks))

def grade_unders(now):
    lines, meta = board_lines(); hist, snap = prior_line_history(lines, meta); ids = athlete_ids()
    cache = {}; unresolved = set(); picks = defaultdict(list); considered = 0
    for k, c in sorted(lines.items()):
        start = datetime.fromisoformat(meta[k]['start'])
        if start <= FREEZE: continue
        considered += 1
        aid = ids.get(k[0])
        if not aid: unresolved.add(meta[k]['player']); continue
        line = c.most_common(1)[0][0]
        try: gl = gamelog(aid, cache)
        except Exception as e: unresolved.add(meta[k]['player'] + ' (gamelog error)'); continue
        prior = [g for g in gl if datetime.fromisoformat(g['date']) < start - timedelta(hours=2) and k[1] in g['vals']]
        this = [g for g in gl if abs((datetime.fromisoformat(g['date']) - start).total_seconds()) < 6 * 3600]
        settled = start + timedelta(hours=4) < now
        if this and k[1] in this[0]['vals']:
            a = this[0]['vals'][k[1]]; res = 'win' if a < line else ('loss' if a > line else 'push')
        else:
            a = None; res = 'void' if settled else 'pending'
        date_pt = (start - timedelta(hours=8)).date().isoformat()
        base = dict(player=meta[k]['player'], stat=k[1], game=k[2], date_pt=date_pt, line=line, actual=a, result=res)
        if len(prior) >= 8:
            avg20 = sum(g['vals'][k[1]] for g in prior[-20:]) / len(prior[-20:])
            if (line - avg20) / max(avg20, 1) >= 0.15: picks['EDGE-1058'].append(dict(base, avg20=round(avg20, 3)))
        if prior:
            pg = prior[-1]; pdt = datetime.fromisoformat(pg['date'])
            if start - pdt <= timedelta(days=10):
                pd = (pdt - timedelta(hours=8)).date().isoformat()
                pc = hist.get((k[0], k[1]), {}).get(pd)
                if pc:
                    pl = pc.most_common(1)[0][0]
                    if pl > 0 and line >= 1.15 * pl: picks['EDGE-1052'].append(dict(base, prev_line=pl, prev_date=pd))
    out = {t: dict(summarize(v), picks=v) for t, v in picks.items()}
    for t in ('EDGE-1058', 'EDGE-1052'): out.setdefault(t, dict(summarize([]), picks=[]))
    both = set((p['player'], p['stat'], p['game']) for p in picks['EDGE-1058']) & set((p['player'], p['stat'], p['game']) for p in picks['EDGE-1052'])
    return out, dict(props_considered=considered, unresolved_players=sorted(unresolved), overlap=len(both), pick_log_snapshot=snap,
                     boards=sorted(glob.glob(BD + '/nba_*.json')) + sorted(glob.glob(ROOT + '/research/dabble_tracking/dabble_offered_pool_*.json')))

def kalshi_results():
    res = {}
    for f in (ROOT + '/research/forward_tracker/results.jsonl',):
        if os.path.exists(f):
            for l in open(f):
                try: r = json.loads(l)
                except Exception: continue
                if r.get('result') in ('yes', 'no'): res[r['ticker']] = r['result']
                elif r.get('status') == 'void' or r.get('result') == 'scalar': res.setdefault(r['ticker'], 'void')
    return res

def grade_blend(now):
    files = sorted(glob.glob(ROOT + '/research/live_snipe/*/placed_C*.json')) + sorted(glob.glob(ROOT + '/data/real_bets/*receipt*.json'))
    legs = {}
    for f in files:
        try: d = json.load(open(f))
        except Exception: continue
        for l in (d.get('legs') or []) if isinstance(d, dict) else []:
            if l.get('blend_p') is None or not l.get('ticker') or l.get('ask') is None: continue
            tip = datetime.fromisoformat(l['tip'].replace('Z', '+00:00')) if l.get('tip') else None
            if tip and tip <= FREEZE: continue
            legs.setdefault((l['ticker'], l['side']), dict(ticker=l['ticker'], side=l['side'], ask=float(l['ask']), blend_p=float(l['blend_p']),
                             sport=l.get('sport'), tip=l.get('tip'), game=l.get('game') or l.get('ev'), src=os.path.relpath(f, ROOT)))
    res = kalshi_results(); fetched = 0
    for (t, s), l in legs.items():
        r = res.get(t)
        if r is None and (not l['tip'] or datetime.fromisoformat(l['tip'].replace('Z', '+00:00')) + timedelta(hours=4) < now):
            try:
                m = get('https://api.elections.kalshi.com/trade-api/v2/markets/' + t)['market']; fetched += 1
                if m.get('status') in ('finalized', 'settled') or m.get('result'):
                    r = m.get('result') if m.get('result') in ('yes', 'no') else ('void' if m.get('status') in ('finalized', 'settled') else None)
            except Exception: r = None
        l['result'] = r
    g = [l for l in legs.values() if l['result'] in ('yes', 'no')]
    n = len(g); k = sum(l['result'] == l['side'] for l in g)
    fee = lambda a: 0.07 * a * (1 - a)
    pnl = sum((1 - l['ask'] - fee(l['ask'])) if l['result'] == l['side'] else (-l['ask'] - fee(l['ask'])) for l in g)
    cost = sum(l['ask'] + fee(l['ask']) for l in g)
    lo, hi = wilson(k, n)
    games = set(l['game'] for l in g)
    # game-clustered bootstrap CI on (hit - mean ask)
    import random; rnd = random.Random(20261209); byg = defaultdict(list)
    for l in g: byg[l['game']].append(l)
    keys = list(byg); diffs = []
    if len(keys) >= 5:
        for _ in range(2000):
            smp = [x for kk in (rnd.choice(keys) for _ in keys) for x in byg[kk]]
            diffs.append(sum(x['result'] == x['side'] for x in smp) / len(smp) - sum(x['ask'] for x in smp) / len(smp))
        diffs.sort()
    return dict(n_logged=len(legs), n=n, wins=k, hit=(k / n if n else None), ci95=[lo, hi],
                mean_blend_p=(sum(l['blend_p'] for l in g) / n if n else None), mean_ask=(sum(l['ask'] for l in g) / n if n else None),
                roi_after_fee=(pnl / cost if cost else None), pnl_per_contract_sum=pnl, games=len(games),
                hit_minus_ask_boot95=([diffs[49], diffs[1949]] if diffs else None),
                pending=sum(l['result'] is None for l in legs.values()), voids=sum(l['result'] == 'void' for l in legs.values()),
                kalshi_api_fetches=fetched, by_sport=dict(Counter(l['sport'] for l in g)), files=sorted(set(l['src'] for l in legs.values())))

def ledger():
    o = json.load(open(ES + '/oos_latest.json')); bb = json.load(open(ES + '/bullbear_grade_summary.json'))
    f = lambda x, d=4: 'n/a' if x is None else '%.*f' % (d, x)
    L = ['', '## %s (nightly run, oos_grade.py)' % o['run_at_pt'],
         '| Theory | n settled | hit | break-even / mean ask | ROI after fee | 95% CI | games/dates | note |', '|---|---|---|---|---|---|---|---|']
    for t, lab in (('EDGE-1058', 'NBA UNDER, line >= 15% above avg20, Dabble'), ('EDGE-1052', 'NBA UNDER, line raised >= 15% vs prev, Dabble')):
        u = o['unders'][t]
        L.append('| %s (%s) | %d | %s | .5345 | %s (leg-equivalent hit/.5345-1) | Wilson [%s, %s]; one-sided p %s | %d games; %s | %d pending, %d void; overlap 1058&1052 = %d picks; target >= 300 picks / 60 games; book no-vig check not possible (no Odds API) |' % (
            t, lab, u['n'], f(u['hit']), ('%+.1f%%' % (100 * u['roi_leg_equiv'])) if u['roi_leg_equiv'] is not None else 'n/a', f(u['ci95'][0]), f(u['ci95'][1]), f(u['p_one_sided_vs_be'], 3),
            u['games'], ','.join(u['dates']) or 'none', u['pending'], u['voids'], o['unders_info']['overlap']))
    L.append('| EDGE-0500 (NBA REB UNDER, Kalshi) | - | - | - | - | - | - | Not graded: no frozen_rule in idea_bank.jsonl (screen_status fail_screen). |')
    if bb.get('logistic'):
        Lg, T = bb['logistic'], bb['top_tercile']
        L.append('| E7 Bull/bear (bullbear_grade.py --exclude-late) | %d used of %d logged | top-tercile miss %s vs exp %s (n=%d); rest %s vs %s (n=%d) | blend_p | - | bear_strength coef %s, game-clustered [%s, %s]; LR %s; AUC %s | %d games | verdict at >= 300 legs / >= 5 days |' % (
            bb['n_used'], bb['n_logged'], f(T['miss_rate'], 3), f(T['expected_miss_from_blend'], 3), T['n'], f(T['rest_miss_rate'], 3), f(T['rest_expected_miss_from_blend'], 3), T['rest_n'],
            f(Lg['full_coef']['bear_strength'], 3), f(Lg['bear_strength_boot_ci95_game_clustered'][0], 2), f(Lg['bear_strength_boot_ci95_game_clustered'][1], 2), f(Lg['lr_stat_1df'], 3), f(bb.get('auc_miss_bear_strength'), 3), Lg['n_games']))
    else:
        L.append('| E7 Bull/bear | %s graded of %s logged | - | - | - | - | - | %s |' % (bb.get('n_graded'), bb.get('n_logged'), bb.get('note', '')))
    b = o['blend']
    L.append('| E4 Blend legs (blend_p; %d files) | %d (%d logged) | %s | mean ask %s (mean blend_p %s) | %s | Wilson [%s, %s]; hit-ask game-clustered %s | %d games | %d pending, %d void; by sport %s |' % (
        len(b['files']), b['n'], b['n_logged'], f(b['hit']), f(b['mean_ask']), f(b['mean_blend_p']), ('%+.1f%%' % (100 * b['roi_after_fee'])) if b['roi_after_fee'] is not None else 'n/a',
        f(b['ci95'][0]), f(b['ci95'][1]), ('[%s, %s]' % (f(b['hit_minus_ask_boot95'][0]), f(b['hit_minus_ask_boot95'][1]))) if b.get('hit_minus_ask_boot95') else 'n/a', b['games'], b['pending'], b['voids'], json.dumps(b['by_sport'])))
    open(ES + '/OOS_LEDGER.md', 'a').write(chr(10).join(L) + chr(10))
    print('ledger appended')

if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'grade'
    if cmd == 'capture': capture(); sys.exit()
    if cmd == 'ledger': ledger(); sys.exit()
    now = datetime.now(timezone.utc)
    unders, info = grade_unders(now); blend = grade_blend(now)
    out = dict(run_at=now.isoformat(), run_at_pt=(now - timedelta(hours=8)).strftime('%Y-%m-%d %H:%M PST'), unders=unders, unders_info=info, blend=blend)
    json.dump(out, open(ES + '/oos_latest.json', 'w'), indent=1, default=str)
    brief = {t: {k: v for k, v in d.items() if k != 'picks'} for t, d in unders.items()}
    print(json.dumps(dict(unders=brief, info={k: v for k, v in info.items() if k != 'boards'}, n_boards=len(info['boards']),
                          blend={k: v for k, v in blend.items() if k != 'files'}), indent=1, default=str))
