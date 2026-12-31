#!/usr/bin/env python3
"""GB-221 items 1, 5, 8: auto-grader + side-first logger + daily shadow scoreboard.

Each cycle (default every 10 minutes, so grades land well within ~1 hour of settlement):
 1. Snapshot every new prewarm-pool file (data/prewarm_pool/pool_*.json) into
    research/accel/grader/pool_snapshots/<day>/ with its kept legs AND its dropped legs
    (dropped_detail: prob_gate, tail_vet, injury_out, dedupe). Read-only on the pool files.
 2. Collect placed legs from data/real_bets/<day>_*.json receipts (placed tickets only).
 3. Fetch public Kalshi settlement results (GET /trade-api/v2/markets?tickers=...) for every
    unsettled market and grade each leg: hit if market result == leg side.
 4. Item 5: evaluate side-first status (main-line lean, alt line, alt direction, compliant yes/no)
    for every candidate (pool kept + dropped) and every placed leg, and write it to
    research/accel/grader/side_first/<slate>.jsonl.
 5. Item 8: write the daily shadow scoreboard research/accel/scoreboard/latest.{json,md} and
    <slate>.{json,md}: placed vs unplaced pool legs, hit rate by sport and market.

Never places orders, never writes data/ databases or ledgers. Public GET only."""
import argparse, datetime as dt, glob, json, os, re, sys, time, urllib.parse, urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path('/workspace/master-betting')
G = ROOT/'research/accel/grader'
SNAP = G/'pool_snapshots'
SF = G/'side_first'
SB = ROOT/'research/accel/scoreboard'
CACHE = G/'results_cache.json'
GRADES = G/'leg_grades.jsonl'
HB = G/'heartbeat.json'
PT = ZoneInfo('America/Los_Angeles')
sys.path.insert(0, str(ROOT))
MON = {m: i + 1 for i, m in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split())}
DR = re.compile(r"-(\d\d)([A-Z]{3})(\d\d)")


def now_pt():
    return dt.datetime.now(PT)


def tdate(tk):
    m = DR.search(tk or '')
    return f"20{m.group(1)}-{MON[m.group(2)]:02d}-{int(m.group(3)):02d}" if m else None


def jload(p, default=None):
    try:
        return json.loads(Path(p).read_text())
    except (OSError, ValueError):
        return default


def jdump(p, obj):
    p = Path(p); p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + '.tmp')
    tmp.write_text(json.dumps(obj, indent=1, default=str))
    os.replace(tmp, p)


def market_group(tk, kind=None):
    s = str(tk or '').split('-')[0].upper()
    if 'PROT' in s or (kind in ('prop', 'prot_prop', 'player_prop')):
        return 'player_prop' + ('' if 'PROT' in s else '_unprotected')
    from research.live_snipe.period_model import parse_period
    per = parse_period(s)
    base = ('team_total' if s.endswith('TEAMTOTAL') else 'game_total' if s.endswith('TOTAL') else
            'spread' if s.endswith('SPREAD') else 'moneyline' if s.endswith('GAME') else 'other')
    return f"{per}_{base}" if per and per != 'FG' else base


def sport_of(tk, sport=None):
    if sport:
        return str(sport).upper().replace('CBB', 'NCAAB')
    s = str(tk or '').split('-')[0].upper()
    for k, v in (('NCAAMB', 'NCAAB'), ('NCAAB', 'NCAAB'), ('NCAAF', 'NCAAF'), ('NBA', 'NBA'), ('NHL', 'NHL'),
                 ('NFL', 'NFL'), ('MLB', 'MLB')):
        if k in s:
            return v
    return 'other'


# ---------------------------------------------------------------- 1. pool snapshots with dropped legs
def snapshot_pools(days_back=3):
    seen_p = G/'snapshotted.json'
    seen = set(jload(seen_p, []) or [])
    cutoff = (now_pt() - dt.timedelta(days=days_back)).strftime('%Y%m%d')
    new = 0
    for f in sorted(glob.glob(str(ROOT/'data/prewarm_pool/pool_*.json'))):
        name = os.path.basename(f)
        stamp = name[5:18]
        if name in seen or stamp[:8] < cutoff:
            continue
        d = jload(f)
        if not isinstance(d, dict):
            continue
        legs = []
        for l in d.get('legs') or []:
            tk = l.get('market_ticker') or l.get('ticker')
            legs.append(dict(ticker=tk, side=str(l.get('side') or '').lower(), side_ask=l.get('side_ask'),
                             best_p=l.get('best_p'), model_p=l.get('model_p'), prob_source=l.get('prob_source'),
                             sharp_p=l.get('sharp_p'), sport=l.get('sport'), kind=l.get('kind'),
                             floor_strike=l.get('floor_strike'), line=l.get('line'), status='kept'))
        dropped = []
        for stage, rows in (d.get('dropped_detail') or {}).items():
            for r in rows or []:
                if isinstance(r, dict) and r.get('ticker'):
                    dropped.append(dict(ticker=r['ticker'], side=str(r.get('side') or '').lower() or None,
                                        stage=stage, reason=r.get('reason') or r.get('reasons'), status='dropped'))
        day = stamp[:8]
        jdump(SNAP/day/name, dict(snapshot=name, generated_pt=d.get('generated_pt'), slate_dates=d.get('slate_dates'),
                                 dropped_counts=d.get('dropped'), legs=legs, dropped=dropped,
                                 note='collapse-stage alternate-rung drops are counted in dropped_counts but not listed by ticker in the pool file'))
        seen.add(name); new += 1
    jdump(seen_p, sorted(seen))
    return new


def load_snapshots(slate):
    out = []
    for f in sorted(glob.glob(str(SNAP/'*'/'pool_*.json'))):
        d = jload(f)
        if d:
            out.append(d)
    return out


# ---------------------------------------------------------------- 2. placed legs
def placed_legs(slates):
    out = []
    for slate in slates:
        for f in sorted(glob.glob(str(ROOT/'data/real_bets'/f'{slate}_*.json'))):
            d = jload(f)
            if not isinstance(d, dict) or not d.get('placed'):
                continue
            for l in d.get('legs') or []:
                if not isinstance(l, dict):
                    continue
                tk = l.get('market_ticker') or l.get('ticker')
                out.append(dict(ticker=tk, side=str(l.get('side') or '').lower(), side_ask=l.get('side_ask'),
                                model_p=l.get('model_p'), sport=l.get('sport'), kind=l.get('kind'),
                                floor_strike=l.get('floor_strike'), line=l.get('line'),
                                side_first=l.get('side_first') if isinstance(l.get('side_first'), dict) else None,
                                receipt=os.path.basename(f), tag=d.get('tag'), slate=slate,
                                target=d.get('target_multiple') or d.get('target_mult')))
    return out


# ---------------------------------------------------------------- 3. public results
def fetch_results(tickers, cache):
    todo = sorted(t for t in tickers if t and (cache.get(t) or {}).get('result') not in ('yes', 'no', 'scalar'))
    got = 0
    for i in range(0, len(todo), 100):
        chunk = todo[i:i + 100]
        url = 'https://api.elections.kalshi.com/trade-api/v2/markets?' + urllib.parse.urlencode(
            {'tickers': ','.join(chunk), 'limit': 1000})
        d = None
        for attempt in range(4):
            try:
                with urllib.request.urlopen(url, timeout=40) as r:
                    d = json.load(r)
                break
            except Exception:
                time.sleep(2 + 3 * attempt)
        if not d:
            continue
        for m in d.get('markets', []):
            prev = cache.get(m['ticker']) or {}
            rec = dict(status=m.get('status'), result=m.get('result'), expiration_value=m.get('expiration_value'),
                       close_time=m.get('close_time'), settlement_ts=m.get('settlement_ts'))
            if m.get('result') in ('yes', 'no', 'scalar') and not prev.get('first_seen_settled_pt'):
                rec['first_seen_settled_pt'] = now_pt().isoformat(timespec='seconds')
                got += 1
            elif prev.get('first_seen_settled_pt'):
                rec['first_seen_settled_pt'] = prev['first_seen_settled_pt']
            cache[m['ticker']] = rec
        time.sleep(0.15)
    return len(todo), got


def grade(tk, side, cache):
    r = cache.get(tk) or {}
    res = r.get('result')
    if res in ('yes', 'no') and side in ('yes', 'no'):
        return 'hit' if res == side else 'miss'
    if res == 'scalar':
        return 'scalar'
    return 'pending'


# ---------------------------------------------------------------- 4. side-first logging
def alt_direction(side, line, main):
    if line is None or main is None:
        return None
    if side == 'yes':
        return 'over' if line <= main else 'over_high_line'
    if side == 'no':
        return 'under' if line >= main else 'under_low_line'
    return None


def side_first_rows(slate, candidates, placed):
    from research.live_snipe import side_first_gate as sfg
    ctx = sfg.Context(ROOT, slate, markets={}, fetch=None)
    legs = candidates + placed
    try:
        ctx.preload(legs)
    except Exception:
        pass
    rows = []
    for src, group in (('candidate', candidates), ('placed', placed)):
        for l in group:
            side = str(l.get('side') or '').lower()
            rec = dict(slate=slate, source=src, ticker=l.get('ticker'), side=side,
                       candidate_status=l.get('status'), drop_stage=l.get('stage'), receipt=l.get('receipt'))
            stored = l.get('side_first') if src == 'placed' else None
            try:
                why, detail = ctx.evaluate(l)
            except Exception as e:
                why, detail = None, {'status': 'error', 'error': type(e).__name__}
            if detail is None:
                detail = {'status': 'not_applicable', 'reason': 'moneyline or market without a line'}
            use = stored or detail
            line, main, lean = use.get('line'), use.get('main_line'), use.get('lean')
            status = use.get('status')
            compliant = True if status == 'aligned' else False if status == 'rejected' else None
            rec.update(main_line_lean=lean, main_line=main, alt_line=line,
                       alt_direction=alt_direction(side, line, main), side_first_status=status,
                       compliant=compliant, source_detail='receipt' if stored else 'evaluated_offline',
                       lean_source=use.get('source'))
            rows.append(rec)
    return rows


# ---------------------------------------------------------------- 5. scoreboard
def rate(h, n):
    return round(h / n, 4) if n else None


def bucket_stats(items):
    g = [x for x in items if x['grade'] in ('hit', 'miss')]
    h = sum(1 for x in g if x['grade'] == 'hit')
    asks = [float(x['side_ask']) for x in g if isinstance(x.get('side_ask'), (int, float))]
    return dict(n=len(items), graded=len(g), hits=h, hit_rate=rate(h, len(g)),
                mean_ask=round(sum(asks) / len(asks), 4) if asks else None,
                hit_minus_ask=round(h / len(g) - sum(asks) / len(asks), 4) if g and asks else None)


def build_scoreboard(slate, cache):
    snaps = [s for s in load_snapshots(slate)]
    pool = {}
    dropped = {}
    for s in snaps:
        for l in s.get('legs') or []:
            if tdate(l['ticker']) != slate:
                continue
            pool.setdefault((l['ticker'], l['side']), l)
        for l in s.get('dropped') or []:
            if tdate(l['ticker']) != slate or not l.get('side'):
                continue
            dropped.setdefault((l['ticker'], l['side']), l)
    placed = placed_legs([slate])
    pset = {(p['ticker'], p['side']) for p in placed}
    placed_u = {}
    for p in placed:
        placed_u.setdefault((p['ticker'], p['side']), p)

    def mk(l, group):
        x = dict(l); x['grade'] = grade(l['ticker'], l['side'], cache); x['group'] = group
        x['sport_n'] = sport_of(l['ticker'], l.get('sport')); x['market'] = market_group(l['ticker'], l.get('kind'))
        return x

    P = [mk(l, 'placed') for l in placed_u.values()]
    U = [mk(l, 'pool_unplaced') for k, l in pool.items() if k not in pset]
    K = [mk(l, 'pool_all') for l in pool.values()]
    D = [mk(l, 'pool_dropped') for k, l in dropped.items() if k not in pool]
    sb = dict(slate=slate, generated_pt=now_pt().isoformat(timespec='seconds'),
              pool_snapshots=sum(1 for s in snaps if any(tdate(l['ticker']) == slate for l in (s.get('legs') or [])[:50])),
              placed=bucket_stats(P), pool_unplaced=bucket_stats(U), pool_all=bucket_stats(K), pool_dropped=bucket_stats(D),
              by_sport={}, by_market={}, side_first={})
    for dim, keyf in (('by_sport', lambda x: x['sport_n']), ('by_market', lambda x: x['market'])):
        keys = sorted({keyf(x) for x in P + U + D})
        for k in keys:
            sb[dim][k] = dict(placed=bucket_stats([x for x in P if keyf(x) == k]),
                              pool_unplaced=bucket_stats([x for x in U if keyf(x) == k]),
                              pool_dropped=bucket_stats([x for x in D if keyf(x) == k]))
    sfr = SF/f'{slate}.jsonl'
    if sfr.exists():
        rows = [json.loads(x) for x in sfr.read_text().splitlines() if x.strip()]
        grades = {(x['ticker'], x['side']): x['grade'] for x in P + K + D}
        for src in ('candidate', 'placed'):
            sub = [r for r in rows if r['source'] == src]
            comp = [r for r in sub if r.get('compliant') is True]
            non = [r for r in sub if r.get('compliant') is False]
            def hr(rs):
                gs = [grades.get((r['ticker'], r['side'])) for r in rs]
                gs = [g for g in gs if g in ('hit', 'miss')]
                return dict(graded=len(gs), hit_rate=rate(sum(g == 'hit' for g in gs), len(gs)))
            sb['side_first'][src] = dict(rows=len(sub), compliant=len(comp), noncompliant=len(non),
                                        unverified=len(sub) - len(comp) - len(non),
                                        compliance_rate=rate(len(comp), len(comp) + len(non)),
                                        compliant_results=hr(comp), noncompliant_results=hr(non))
    settled = [cache.get(x['ticker'], {}).get('first_seen_settled_pt') for x in P + K]
    sb['grading_note'] = 'graded from public Kalshi settlement; grader polls every 10 minutes'
    return sb


def fmt(b):
    if not b or not b.get('graded'):
        return f"- ({b.get('n', 0) if b else 0} legs, none graded yet)"
    s = f"{b['hits']}/{b['graded']} = {100 * b['hit_rate']:.1f}%"
    if b.get('mean_ask') is not None:
        s += f", avg ask {b['mean_ask']:.2f}, hit minus ask {100 * b['hit_minus_ask']:+.1f}pp"
    return s


def scoreboard_md(sb):
    L = [f"# Shadow scoreboard: {sb['slate']}", '', f"Generated {sb['generated_pt'][:16].replace('T', ' ')} PT. Pool snapshots: {sb['pool_snapshots']}.", '',
         '## Placed vs unplaced pool legs', '',
         f"- Placed legs: {fmt(sb['placed'])}",
         f"- Pool legs not placed: {fmt(sb['pool_unplaced'])}",
         f"- Whole candidate pool: {fmt(sb['pool_all'])}",
         f"- Dropped pool legs (listed drops): {fmt(sb['pool_dropped'])}", '']
    for dim, title in (('by_sport', 'By sport'), ('by_market', 'By market')):
        L += [f'## {title}', '', '| group | placed | pool not placed | dropped |', '|---|---|---|---|']
        for k, v in sb[dim].items():
            L.append(f"| {k} | {fmt(v['placed'])} | {fmt(v['pool_unplaced'])} | {fmt(v['pool_dropped'])} |")
        L.append('')
    if sb.get('side_first'):
        L += ['## Side-first compliance', '']
        for src, v in sb['side_first'].items():
            cr = v['compliance_rate']
            L.append(f"- {src}: {v['compliant']} compliant, {v['noncompliant']} against the lean, {v['unverified']} unverified/not applicable"
                     + (f" ({100 * cr:.1f}% compliant)" if cr is not None else '')
                     + f"; compliant legs hit {v['compliant_results']['hit_rate']}, noncompliant legs hit {v['noncompliant_results']['hit_rate']}")
        L.append('')
    return '\n'.join(L) + '\n'


# ---------------------------------------------------------------- cycle
def cycle(days_back=3):
    t0 = time.time()
    for p in (G, SNAP, SF, SB):
        p.mkdir(parents=True, exist_ok=True)
    new_snaps = snapshot_pools(days_back)
    today = now_pt().date()
    slates = [(today + dt.timedelta(days=1)).isoformat()] + [(today - dt.timedelta(days=i)).isoformat() for i in range(days_back + 1)]
    cache = jload(CACHE, {}) or {}
    if not cache:
        cache = jload(ROOT/'research/accel/market_results.json', {}) or {}
    snaps = load_snapshots(None)
    tick = set()
    cand_by_slate = {s: {} for s in slates}
    for s in snaps:
        for l in (s.get('legs') or []) + (s.get('dropped') or []):
            d = tdate(l['ticker'])
            if d in cand_by_slate and l.get('side'):
                k = (l['ticker'], l['side'])
                prev = cand_by_slate[d].get(k)
                if prev is None or (prev.get('status') == 'dropped' and l.get('status') == 'kept'):
                    cand_by_slate[d][k] = l
                tick.add(l['ticker'])
    placed = placed_legs(slates)
    tick.update(p['ticker'] for p in placed)
    asked, newly = fetch_results(tick, cache)
    jdump(CACHE, cache)

    # grades ledger: append newly graded legs (latest grade per key kept by rewrite of compact file)
    grades = jload(G/'leg_grades_latest.json', {}) or {}
    for slate in slates:
        for (tk, side), l in cand_by_slate[slate].items():
            g = grade(tk, side, cache)
            grades[f'pool|{slate}|{tk}|{side}'] = dict(kind='pool', slate=slate, ticker=tk, side=side, status=l.get('status'),
                                                     grade=g, side_ask=l.get('side_ask'))
        for p in placed:
            if p['slate'] != slate:
                continue
            g = grade(p['ticker'], p['side'], cache)
            grades[f"placed|{slate}|{p['receipt']}|{p['ticker']}|{p['side']}"] = dict(
                kind='placed', slate=slate, ticker=p['ticker'], side=p['side'], receipt=p['receipt'], grade=g,
                side_ask=p['side_ask'])
    jdump(G/'leg_grades_latest.json', grades)
    try:
        from research.telemetry.hooks import emit_grader_outcomes
        emit_grader_outcomes(grades)
    except Exception:
        pass

    sf_counts = {}
    for slate in slates:
        cands = list(cand_by_slate[slate].values())
        pl = [p for p in placed if p['slate'] == slate]
        if not cands and not pl:
            continue
        rows = side_first_rows(slate, cands, pl)
        (SF/f'{slate}.jsonl').write_text(''.join(json.dumps(r, default=str) + '\n' for r in rows))
        sf_counts[slate] = len(rows)

    boards = []
    for slate in slates:
        if not cand_by_slate[slate] and not any(p['slate'] == slate for p in placed):
            continue
        sb = build_scoreboard(slate, cache)
        jdump(SB/f'{slate}.json', sb)
        (SB/f'{slate}.md').write_text(scoreboard_md(sb))
        boards.append(sb)
    # latest = most recent slate that has placed legs or pool legs and is before today if today has no grades yet
    if boards:
        graded = [b for b in boards if (b['placed']['graded'] + b['pool_all']['graded']) > 0]
        latest = max(graded or boards, key=lambda b: b['slate'])
        jdump(SB/'latest.json', latest)
        (SB/'latest.md').write_text(scoreboard_md(latest))
    hb = dict(at=now_pt().isoformat(timespec='seconds'), seconds=round(time.time() - t0, 1), new_snapshots=new_snaps,
              markets_checked=asked, newly_settled=newly, side_first_rows=sf_counts,
              graded_legs=sum(1 for v in grades.values() if v['grade'] in ('hit', 'miss')),
              pending_legs=sum(1 for v in grades.values() if v['grade'] == 'pending'),
              scoreboards=[b['slate'] for b in boards])
    jdump(HB, hb)
    return hb


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--loop', action='store_true')
    ap.add_argument('--interval', type=int, default=600)
    ap.add_argument('--days-back', type=int, default=3)
    a = ap.parse_args()
    while True:
        try:
            print(json.dumps(cycle(a.days_back)), flush=True)
        except Exception as e:
            import traceback; traceback.print_exc()
            jdump(HB, dict(at=now_pt().isoformat(timespec='seconds'), error=repr(e)))
        if not a.loop:
            break
        time.sleep(max(60, a.interval))


if __name__ == '__main__':
    main()
