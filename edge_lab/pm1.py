"""PM1 prediction-market round: frozen HYPOTHESES_PM.md (+ Addendum A) scoring.

Run once at acquisition cutoff: python3 -m edge_lab.pm1 [--data-dir DIR]
Writes research/edge_lab/RESULTS_PM.md and results_pm.json. Read-only on data.
Testable with available history: H3/H4 on Kalshi game-winner minute candles
(bid/ask closes, depth unverified). Everything else is scored p=1 with a reason.
"""
import argparse, csv, json, math, os, re, sqlite3, statistics
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
ET = ZoneInfo('America/New_York')
SEED = 20261021
DRAWS = 9999
MON = {m: i + 1 for i, m in enumerate('JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC'.split())}
SERIES = {'KXNBAGAME': 'NBA', 'KXNHLGAME': 'NHL', 'KXNFLGAME': 'NFL'}
ODDS_SPORT = {'NBA': 'basketball_nba', 'NHL': 'icehockey_nhl', 'NFL': 'americanfootball_nfl'}
H3_BUCKETS = {'.05-.20': (.05, .20, False), '.20-.40': (.20, .40, False), '.60-.80': (.60, .80, False), '.80-.95': (.80, .95, True)}


def utc(s):
    return datetime.fromisoformat(s.replace('Z', '+00:00')).astimezone(timezone.utc)


def kfee(p, c=1):
    """Kalshi taker fee in dollars per contract: ceil(100*0.07*C*P*(1-P))/100 / C."""
    return math.ceil(round(100 * 0.07 * c * p * (1 - p), 9)) / 100 / c


def period(start):
    d = start.date().isoformat()
    if d < '2025-07-01':
        return 'initial'
    if d < '2026-01-01':
        return 'dev'
    return 'oos'


def norm(s):
    return re.sub(r'[^a-z0-9 ]', '', s.lower().replace('é', 'e')).strip()


def label_match(label, full):
    """'Los Angeles L' -> Lakers; 'New York' alone is ambiguous when two NY teams exist."""
    lab, f = norm(label), norm(full)
    parts = lab.split()
    if len(parts) > 1 and len(parts[-1]) == 1:
        city = ' '.join(parts[:-1])
        return f.startswith(city + ' ') and f[len(city) + 1:].startswith(parts[-1])
    if lab == 'la':
        return False
    return f.startswith(lab + ' ') or f == lab


def title_labels(title):
    t = re.sub(r'\s*Winner\?\s*$', '', title or '')
    if any(x in t for x in ('Summer League', 'Game ', ':', '?')):
        return None
    parts = re.split(r' vs | at ', t)
    return parts if len(parts) == 2 else None


def schedule(oh, raw):
    """Verified scheduled starts per (sport, ET date). Primary: ESPN scoreboard caches (NBA/NHL)
    and nflverse schedule (NFL, ET gameday+gametime). Cross-check with Odds API commence_time;
    a disagreement > 20 minutes marks the game as start-conflict (excluded)."""
    import csv as _csv, glob, gzip
    sched = defaultdict(list)
    def add(sport, st, home, away, src):
        sched[(sport, st.astimezone(ET).date().isoformat())].append(dict(start=st, home=home, away=away, src=src))
    for f in glob.glob(str(raw / 'games_v2/espn_nba_*.json')):
        for e in json.load(open(f)).get('events', []):
            c = {x['homeAway']: x['team']['displayName'] for x in e['competitions'][0]['competitors']}
            if 'home' in c and 'away' in c:
                add('NBA', utc(e['date']), c['home'], c['away'], 'espn')
    for f in glob.glob(str(raw / 'nhl_espn/*.json.gz')):
        for e in json.load(gzip.open(f)).get('events', []):
            add('NHL', utc(e['date']), e['teams']['home']['name'], e['teams']['away']['name'], 'espn')
    for r in _csv.DictReader(open(raw / 'nfl_games.csv')):
        if r['gameday'] >= '2024-08-01' and r['gametime']:
            st = datetime.fromisoformat(f"{r['gameday']}T{r['gametime']}").replace(tzinfo=ET)
            add('NFL', st, r['home_team'], r['away_team'], 'nflverse')
    odds = defaultdict(list)
    for sport, code in ODDS_SPORT.items():
        for ct, home, away in oh.execute('SELECT commence_time,home,away FROM events WHERE sport=?', (code,)):
            odds[(sport, utc(ct).astimezone(ET).date().isoformat())].append((utc(ct), home, away))
    for key, games in sched.items():
        for g in games:
            if key[0] == 'NFL':
                continue
            o = [t for t, h, a in odds.get(key, []) if norm(h) == norm(g['home']) and norm(a) == norm(g['away'])]
            g['conflict'] = bool(o) and abs((o[0] - g['start']).total_seconds()) > 1200
            g['odds_api_checked'] = bool(o)
    return sched


NFL_ALIAS = {'LAR': 'LA', 'JAC': 'JAX', 'WSH': 'WAS'}


def load_games(pm, oh, raw):
    """One binary market per Kalshi single-game winner event (prefer the one with candles)."""
    sched = schedule(oh, raw)
    with_candles = {m for (m,) in pm.execute("SELECT DISTINCT market_id FROM pm_prices WHERE venue='kalshi' AND interval=1")}
    by_event = defaultdict(list)
    for row in pm.execute("SELECT market_id,event_id,sport,result,metadata FROM pm_markets WHERE venue='kalshi' AND kind='outcome'"):
        by_event[row[1]].append(row)
    games, audit = {}, defaultdict(int)
    for ev, rows in by_event.items():
        rows.sort(key=lambda r: (r[0] not in with_candles, r[0]))
        mid, _, sport, result, meta = rows[0]
        if SERIES.get(ev.split('-')[0]) != sport:
            audit['not single-game winner series'] += 1; continue
        m = json.loads(meta)
        dm = re.match(r'(\d\d)([A-Z]{3})(\d\d)([A-Z]+)$', ev.split('-')[1])
        labels = title_labels(m.get('title'))
        if not dm or not labels:
            audit['unparseable title/date (summer league, series, exhibition)'] += 1; continue
        day = f'20{dm[1]}-{MON[dm[2]]:02d}-{dm[3]}'
        codes, suffix = dm[4], mid.split('-')[-1]
        if codes.startswith(suffix) and not codes.endswith(suffix):
            yes_idx = 0
        elif codes.endswith(suffix) and not codes.startswith(suffix):
            yes_idx = 1
        else:
            audit['YES team ambiguous'] += 1; continue
        cands = []
        for g in sched.get((sport, day), []):
            if sport == 'NFL':
                a, h = NFL_ALIAS.get(codes[:len(codes) - len(g['home'])], codes[:len(codes) - len(g['home'])]), codes[len(codes) - len(g['home']):]
                ok_pair = [(g['away'], g['home'])] if (codes == g['away'] + g['home'] or NFL_ALIAS.get(codes[:-len(g['home'])]) == g['away'] and codes.endswith(g['home'])) else []
                if not ok_pair:
                    for ka, va in NFL_ALIAS.items():
                        if codes.replace(ka, va) == g['away'] + g['home']:
                            ok_pair = [(g['away'], g['home'])]
                if ok_pair:
                    cands.append((g, [g['away'], g['home']]))
            else:
                for x, y in ((g['away'], g['home']), (g['home'], g['away'])):
                    if label_match(labels[0], x) and label_match(labels[1], y):
                        cands.append((g, [x, y]))
        if len(cands) != 1:
            audit['no unique verified-start match'] += 1; continue
        g, ordered = cands[0]
        if g.get('conflict'):
            audit['start conflict ESPN vs Odds API (>20 min)'] += 1; continue
        if result not in ('yes', 'no'):
            audit['void/tie/unsettled (excluded, refunded)'] += 1; continue
        yes_team = ordered[yes_idx]
        canon = sorted([g['home'], g['away']], key=norm)[0]
        games[ev] = dict(game=f"{sport}:{g['start'].isoformat()}:{g['home']}", event=ev, market=mid, sport=sport, start=g['start'],
                         home=g['home'], away=g['away'], yes_team=yes_team, canon_is_yes=(yes_team == canon),
                         yes_won=(result == 'yes'), period=period(g['start']), start_src=g['src'])
        audit['matched'] += 1
    return games, dict(audit)


def load_candles(pm, games):
    out = defaultdict(list)
    ids = {g['market']: k for k, g in games.items()}
    for mid, ts, bid, ask in pm.execute("SELECT market_id,ts,yes_bid,yes_ask FROM pm_prices WHERE venue='kalshi' AND interval=1 AND source='candle'"):
        if mid in ids:
            out[ids[mid]].append((int(ts), bid, ask))
    for k, v in out.items():
        v.sort()
        # The collector divided the historical tier's dollar-string 'close' by 100 (verified against
        # raw cache: "close": "0.4000" stored as 0.004). Undo per market when every quote is <= 1c.
        asks = [a for _, _, a in v if a is not None]
        if asks and max(asks) <= 0.0101:
            out[k] = [(t, None if b is None else round(b * 100, 6), None if a is None else round(a * 100, 6)) for t, b, a in v]
    return out


def quote(candles, decision):
    """Latest completed minute close with end ts in [decision-120s, decision]; both sides required."""
    t = int(decision.timestamp())
    best = None
    for ts, bid, ask in candles:
        if ts > t:
            break
        if ts >= t - 120:
            best = (bid, ask)
    if not best or best[0] is None or best[1] is None or not (0 < best[1] < 1) or not (0 < best[0] < 1) or best[0] > best[1]:
        return None
    return best


def buy(g, q, canonical_side):
    """Buy the canonical outcome (True) or its opposite. YES at ask, NO at 1-bid (exact binary complement)."""
    want_yes = (canonical_side == g['canon_is_yes'])
    price = q[1] if want_yes else round(1 - q[0], 4)
    if not 0 < price < 1:
        return None
    won = g['yes_won'] if want_yes else not g['yes_won']
    fee = kfee(price)
    return dict(price=price, fee=fee, cost=price + fee, net=(1.0 if won else 0.0) - price - fee, won=won)


def canon_mid(g, q):
    mid = (q[0] + q[1]) / 2
    return mid if g['canon_is_yes'] else 1 - mid


def build_bets(games, candles):
    bets = defaultdict(list)  # test id -> list of (game key, bet)
    calib = []
    for k, g in games.items():
        c = candles.get(k)
        if not c:
            continue
        s = g['start']
        q60 = quote(c, s - timedelta(minutes=60))
        if q60:
            b = buy(g, q60, True)
            if b:
                calib.append(dict(g=k, sport=g['sport'], period=g['period'], price=b['price'], won=b['won'], start=s.isoformat()))
                for name, (lo, hi, inc) in H3_BUCKETS.items():
                    if lo <= b['price'] < hi or (inc and b['price'] == hi):
                        bets[('H3', g['sport'], name)].append((k, b))
        q6, q10 = quote(c, s - timedelta(hours=6)), quote(c, s - timedelta(minutes=10))
        if q6 and q60 and q10:
            move = canon_mid(g, q60) - canon_mid(g, q6)
            if abs(move) >= .04 - 1e-12:
                for variant, side in (('continue', move > 0), ('fade', move < 0)):
                    b = buy(g, q10, side)
                    if b:
                        bets[('H4', g['sport'], variant)].append((k, b))
    return bets, calib


def bootstrap_weights(games, keys):
    """Shared game-cluster resamples within sport x calendar-month strata (PCG64 seed 20261021)."""
    keys = sorted(keys)
    idx = {k: i for i, k in enumerate(keys)}
    strata = defaultdict(list)
    for k in keys:
        g = games[k]
        strata[(g['sport'], g['start'].strftime('%Y-%m'))].append(idx[k])
    rng = np.random.Generator(np.random.PCG64(SEED))
    W = np.zeros((DRAWS, len(keys)), dtype=np.float32)
    for s in sorted(strata):
        members = np.array(strata[s])
        draws = rng.integers(0, len(members), size=(DRAWS, len(members)))
        for j in range(len(members)):
            np.add.at(W, (np.arange(DRAWS), members[draws[:, j]]), 1)
    stratum_of = {k: (games[k]['sport'], games[k]['start'].strftime('%Y-%m')) for k in keys}
    return W, idx, stratum_of


def score(rows, games, W, idx, stratum_of):
    """ROI, one-sided centred bootstrap p, uncentred CI. rows: [(game key, bet)] OOS only."""
    per = defaultdict(lambda: [0.0, 0.0])
    for k, b in rows:
        per[k][0] += b['net']; per[k][1] += b['cost']
    n_bets, clusters = len(rows), len(per)
    cost = sum(v[1] for v in per.values())
    roi = sum(v[0] for v in per.values()) / cost if cost else float('nan')
    out = dict(n=n_bets, clusters=clusters, roi=roi, hit=(sum(b['won'] for _, b in rows) / n_bets if n_bets else None),
               avg_price=(statistics.mean(b['price'] for _, b in rows) if rows else None))
    if clusters < 30 or not cost:
        out.update(p=1.0, ci=None, status='untestable (<30 OOS clusters)')
        return out
    x = np.zeros(len(idx)); c = np.zeros(len(idx)); xc = np.zeros(len(idx))
    by = defaultdict(list)
    for k, (net, cst) in per.items():
        x[idx[k]] = net; c[idx[k]] = cst; by[stratum_of[k]].append(k)
    for s, ks in by.items():
        mu = statistics.mean(per[k][0] for k in ks)
        for k in ks:
            xc[idx[k]] = per[k][0] - mu
    den = W @ c
    ok = den > 0
    null = (W @ xc)[ok] / den[ok]
    boot = (W @ x)[ok] / den[ok]
    out.update(p=(1 + int((null >= roi).sum())) / (DRAWS + 1), ci=[float(np.percentile(boot, 2.5)), float(np.percentile(boot, 97.5))], status='scored')
    return out


def describe(rows):
    if not rows:
        return dict(n=0)
    cost = sum(b['cost'] for _, b in rows)
    return dict(n=len(rows), clusters=len({k for k, _ in rows}), roi=sum(b['net'] for _, b in rows) / cost,
                hit=sum(b['won'] for _, b in rows) / len(rows), avg_price=statistics.mean(b['price'] for _, b in rows))


def bh(ps, q=.10):
    order = sorted(range(len(ps)), key=lambda i: ps[i])
    m = len(ps); qv = [1.0] * m; prev = 1.0
    for rank in range(m, 0, -1):
        i = order[rank - 1]
        prev = min(prev, ps[i] * m / rank); qv[i] = prev
    return qv


REASONS = {
    'H1C': 'report-only by registration: nflverse closes are date-only (no decision-time pairing)',
    'H1R': 'untestable: recorder Pinnacle game-market history begins 2026-10-21; no overlap with settled PM history',
    'H2': 'untestable: news_event + simultaneous sharp/PM quotes only exist from 2026-10-21; no settled overlap',
    'H5': 'untestable: needs two simultaneous historical books; Polymarket history has no bid/ask',
    'H6': 'untestable: needs simultaneous Pinnacle (none before 2026-10-21)',
    'H7': 'untestable: needs simultaneous Pinnacle (none before 2026-10-21)',
    'H8': 'untestable: needs simultaneous Pinnacle (none before 2026-10-21)',
    'poly': 'untestable: Polymarket price history is last-trade only (bid/ask NULL); no executable ask',
    'AL': 'untestable now: historical Kalshi alt-ladder candles not yet acquired (pm_alt_prices empty at cutoff); forward paper tracking only',
}


def nfl_close_compare(games, candles, gl):
    """H1C report-only descriptive: Kalshi T-60 canonical mid vs nflverse close no-vig, Brier vs outcome."""
    rows = []
    lines = {}
    for date, home, away, hp, ap in gl.execute("SELECT game_date,home,away,home_price,away_price FROM game_lines WHERE sport IN ('nfl','NFL') AND is_close=1 AND market IN ('moneyline','h2h','ML') AND home_price IS NOT NULL AND away_price IS NOT NULL AND book_or_source LIKE 'nflverse%'"):
        lines[(date, away + home)] = (home, away, hp, ap)
    def imp(a):
        return 100 / (a + 100) if a > 0 else -a / (100 - a)
    for k, g in games.items():
        if g['sport'] != 'NFL' or k not in candles:
            continue
        codes = k.split('-')[1][7:]
        hit = None
        for dd in (0, -1, 1):
            day = (g['start'].astimezone(ET).date() + timedelta(days=dd)).isoformat()
            hit = lines.get((day, codes)) or hit
        q = quote(candles[k], g['start'] - timedelta(minutes=60))
        if not hit or not q:
            continue
        home, away, hp, ap = hit
        ph = imp(hp) / (imp(hp) + imp(ap))
        home_won = (g['yes_team'] == g['home']) == g['yes_won']
        kalshi_home = canon_mid(g, q) if sorted([g['home'], g['away']], key=norm)[0] == g['home'] else 1 - canon_mid(g, q)
        rows.append(dict(k=kalshi_home, s=ph, y=1.0 if home_won else 0.0))
    if not rows:
        return dict(n=0)
    return dict(n=len(rows), mean_abs_diff=statistics.mean(abs(r['k'] - r['s']) for r in rows),
                brier_kalshi_t60=statistics.mean((r['k'] - r['y']) ** 2 for r in rows),
                brier_nflverse_close=statistics.mean((r['s'] - r['y']) ** 2 for r in rows))


def calibration_table(calib):
    edges = [0, .05, .1, .2, .3, .4, .5, .6, .7, .8, .85, .9, .95, 1.0001]
    out = []
    for lo, hi in zip(edges, edges[1:]):
        rs = [r for r in calib if lo <= r['price'] < hi]
        if rs:
            out.append(dict(bucket=f'{lo:.2f}-{min(hi,1):.2f}', n=len(rs), avg_ask=statistics.mean(r['price'] for r in rs),
                            hit=statistics.mean(1.0 if r['won'] else 0.0 for r in rs),
                            break_even_incl_fee=statistics.mean(r['price'] + kfee(r['price']) for r in rs)))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--data-dir', default=os.environ.get('MB_DATA_DIR', str(ROOT / 'data')))
    ap.add_argument('--out', default=str(ROOT / 'research/edge_lab'))
    a = ap.parse_args(argv)
    d = Path(a.data_dir)
    ro = lambda p: sqlite3.connect(f'file:{p}?mode=ro', uri=True, timeout=60)
    pm, oh, gl = ro(d / 'pm.db'), ro(d / 'odds_hist.db'), ro(d / 'game_lines.db')
    games, audit = load_games(pm, oh, d / 'raw')
    candles = load_candles(pm, games)
    bets, calib = build_bets(games, candles)
    oos_keys = {k for rows in bets.values() for k, _ in rows if games[k]['period'] == 'oos'}
    W, idx, stratum_of = bootstrap_weights(games, oos_keys) if oos_keys else (None, {}, {})
    registry = list(csv.DictReader(open(ROOT / 'research/edge_lab/PM_REGISTRY.csv')))
    results = []
    for r in registry:
        fam, venue, sport, variant = r['family'], r['venue'], r['sport'], r['variant']
        row = dict(id=r['id'], family=fam, venue=venue, sport=sport, decision=r['decision'], variant=variant)
        key = (fam, sport, variant)
        if fam in ('H3', 'H4') and venue == 'kalshi':
            allrows = bets.get(key, [])
            oos = [x for x in allrows if games[x[0]]['period'] == 'oos']
            row.update(score(oos, games, W, idx, stratum_of) if oos and W is not None else dict(n=0, clusters=0, p=1.0, status='untestable (no OOS bets)'))
            row['dev'] = describe([x for x in allrows if games[x[0]]['period'] == 'dev'])
            row['initial'] = describe([x for x in allrows if games[x[0]]['period'] == 'initial'])
            row['cal2025plus'] = describe([x for x in allrows if games[x[0]]['start'].year >= 2025])
            row['execution'] = 'candle bid/ask close; depth/size unverified; fee history unverified -> report-only for survivor rule'
        else:
            row.update(p=1.0, status=REASONS['poly'] if venue == 'polymarket' else REASONS.get(fam, 'untestable'))
        results.append(row)
    for fam, n in (('AL1', 72), ('AL2', 18), ('AL3', 6), ('AL4', 6)):
        for i in range(n):
            results.append(dict(id=f'{fam}-{i+1:03d}', family=fam, p=1.0, status=REASONS['AL'] if fam != 'AL3' else 'untestable: no public Kalshi combo price history acquired; forward capture only'))
    qs = bh([r['p'] for r in results])
    for r, q in zip(results, qs):
        r['q'] = q
        r['survivor'] = bool(q <= .10 and r.get('roi', -1) > 0 and r.get('n', 0) >= 300 and False)  # execution unverified: never a survivor
        r['would_pass_stats'] = bool(q <= .10 and (r.get('roi') or -1) > 0 and r.get('n', 0) >= 300)
    payload = dict(generated=datetime.now(timezone.utc).isoformat(), family_size=len(results), audit=audit,
                   games_with_candles=len(candles), periods={p: sum(1 for k in candles if games[k]['period'] == p) for p in ('initial', 'dev', 'oos')},
                   calibration_t60=calibration_table(calib), calibration_t60_2025plus=calibration_table([c for c in calib if c['start'] >= '2025']),
                   h1c_descriptive=nfl_close_compare(games, candles, gl), results=results)
    out = Path(a.out)
    (out / 'results_pm.json').write_text(json.dumps(payload, indent=1, default=str) + '\n')
    write_md(payload, out / 'RESULTS_PM.md')
    print(json.dumps(dict(family=len(results), scored=sum(r.get('status') == 'scored' for r in results),
                          min_q=min(qs), survivors=sum(r['survivor'] for r in results)), indent=1))


def fmt(x, pct=True):
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return '–'
    return f'{100*x:+.1f}%' if pct else f'{x:.3f}'


def write_md(p, path):
    L = ['# PM1 results — prediction markets vs outcomes (frozen HYPOTHESES_PM.md + Addendum A)', '',
         f"Generated {p['generated']} (UTC). Single BH family of {p['family_size']} IDs, q=0.10. Untestable IDs have p=1 and stay in the denominator.", '',
         '## Coverage', '', f"Mapping audit: `{json.dumps(p['audit'])}`", '',
         f"Kalshi game-winner markets with minute candles: {p['games_with_candles']} (by period: {p['periods']}).", '',
         'Execution caveat: historical Kalshi candles give bid/ask closes without depth, and dated fee schedules are unverified, so by the registration no historical test can be a survivor; `would_pass_stats` shows whether the statistics alone would pass.', '',
         '## Scored tests (Kalshi, OOS 2026-01-01 → cutoff)', '',
         '| ID | Sport | Test | OOS N | Clusters | Avg ask | Hit | ROI | 95% CI | p | q | Dev N / ROI | 2025+ N / ROI |', '|---|---|---|---:|---:|---:|---:|---:|---|---:|---:|---|---|']
    for r in p['results']:
        if r['family'] not in ('H3', 'H4') or r['venue'] != 'kalshi':
            continue
        ci = f"[{r['ci'][0]*100:+.1f}%, {r['ci'][1]*100:+.1f}%]" if r.get('ci') else '–'
        L.append(f"| {r['id']} | {r['sport']} | {r['family']} {r['variant']} | {r.get('n',0)} | {r.get('clusters',0)} | {fmt(r.get('avg_price'),False)} | {fmt(r.get('hit'),False)} | {fmt(r.get('roi'))} | {ci} | {r['p']:.4f} | {r['q']:.3f} | {r['dev'].get('n',0)} / {fmt(r['dev'].get('roi'))} | {r['cal2025plus'].get('n',0)} / {fmt(r['cal2025plus'].get('roi'))} |")
    L += ['', '## Calibration: Kalshi game-winner ask at T−60m vs realized (all periods, canonical side)', '',
          '| Ask bucket | N | Avg ask | Hit rate | Break-even incl. fee |', '|---|---:|---:|---:|---:|']
    for c in p['calibration_t60']:
        L.append(f"| {c['bucket']} | {c['n']} | {c['avg_ask']:.3f} | {c['hit']:.3f} | {c['break_even_incl_fee']:.3f} |")
    L += ['', f"## H1C descriptive (report-only): Kalshi NFL T−60m mid vs nflverse close no-vig", '', f"`{json.dumps(p['h1c_descriptive'])}`", '',
          '## Untestable / report-only families', '']
    seen = set()
    for r in p['results']:
        key = (r['family'], r.get('venue'), r['status'])
        if r['status'] != 'scored' and key not in seen and not (r['family'] in ('H3', 'H4') and r.get('venue') == 'kalshi'):
            seen.add(key); L.append(f"- {r['family']} {r.get('venue','kalshi')}: {r['status']}")
    surv = [r for r in p['results'] if r['would_pass_stats']]
    L += ['', f"## Verdict", '', f"Survivors: {sum(r['survivor'] for r in p['results'])}. Statistically passing (execution unverified): {', '.join(r['id'] for r in surv) or 'none'}.", '']
    path.write_text('\n'.join(L) + '\n')


if __name__ == '__main__':
    main()
