"""Frozen, streaming YES/NO coinflip audit. No execution or account endpoints.

See PROTOCOL_ROUND_2.md. Outputs are immutable research snapshots. One process,
small SQLite cache, no pandas/raw cache load. Original round 1 artifacts stay intact.
"""
import argparse
from bisect import bisect_right
from collections import Counter, defaultdict
import gzip
import json
import math
from pathlib import Path
import random
import resource
import statistics
from urllib.parse import urlencode

from common import API, HERE, ROOT, day, epoch, fdr, fee, load, public_get, ro, save, sha, stamp, wilson
from analyze import norm, settlement

RULES = ('all', 'pregame', 'scheduled_live_proxy', 'out_news_60m', 'teammate_out_60m',
         'model_ge85', 'model_ge90', 'sharp_reference_ge85', 'nba', 'nhl', 'nfl',
         'game_lines', 'player_props')
COLS = ('id', 'league', 'event_id', 'start_utc', 'series', 'ticker', 'market',
        'player', 'line', 'threshold', 'floor_strike', 'yes_bid', 'yes_ask',
        'no_bid', 'no_ask', 'yes_bid_size', 'yes_ask_size', 'no_ask_size', 'fetched_at')


def number(value):
    try:
        n = float(value)
        return n if math.isfinite(n) else None
    except (ValueError, TypeError):
        return None


def side_quote(row, side):
    """NO ask is complementary to YES bid, never complementary to YES ask."""
    if side not in ('yes', 'no'):
        raise ValueError('Unknown outcome side')
    ask = number(row.get(side + '_ask'))
    yes_bid, yes_ask = number(row.get('yes_bid')), number(row.get('yes_ask'))
    if ask is None or not 0 < ask < 1:
        return None, None, 'missing_or_invalid_ask'
    if yes_bid is not None and yes_ask is not None and yes_bid > yes_ask + .00001:
        return None, None, 'crossed_quote'
    if side == 'no' and (yes_bid is None or abs(ask + yes_bid - 1) > .00001):
        return None, None, 'nonreciprocal_no_ask'
    depth = number(row.get(side + '_ask_size'))
    if side == 'no' and depth is None:
        depth = number(row.get('yes_bid_size'))
    return ask, depth, None


def side_probability(p, side):
    p = number(p)
    return (p if side == 'yes' else 1 - p) if p is not None and 0 <= p <= 1 else None


def indexes():
    context = load(HERE / 'context.json.gz')
    forecasts, news = defaultdict(list), defaultdict(list)
    for row in context['forecasts']:
        locked, start = epoch(row['locked_at']), epoch(row['start_utc'])
        if locked is None or start is None or locked >= start:
            continue
        key = (row['league'], str(row['event_id']), norm(row['player']), 'PROP:' + row['market'], row['line'])
        forecasts[key].append((locked, int('v2' in row['model']), row['id'], row))
    for key in forecasts:
        forecasts[key].sort(key=lambda x: x[:3])
    for row in context['news']:
        at = epoch(row['first_seen_at'])
        if at is not None:
            news[str(row.get('event_id'))].append((at, row))
    return context, forecasts, news


def exact_forecast(row, forecasts):
    at, start = epoch(row['fetched_at']), epoch(row['start_utc'])
    # An old pregame projection is never a live probability.
    if at is None or start is None or at >= start:
        return None
    floor, threshold = number(row.get('floor_strike')), number(row.get('threshold'))
    if floor is None or threshold is None or floor != threshold - .5 or row['line'] != floor:
        return None
    key = (row['league'], str(row['event_id']), norm(row['player']), row['market'], row['line'])
    candidates = forecasts.get(key, [])
    eligible = [f for f in candidates if f[0] <= at]
    return eligible[-1][-1] if eligible else None


def sharp_index(high_water):
    pairs = defaultdict(dict)
    db = ro(ROOT / 'data/snapshots.db')
    db.execute('PRAGMA cache_size=-16000')
    sql = '''SELECT league,event_id,market,player,line,selection,price,fetched_at
             FROM line_snapshot WHERE id<=? AND source='Pinnacle'
             AND selection IN ('over','under')'''
    for row in db.execute(sql, (high_water,)):
        at, price = epoch(row['fetched_at']), number(row['price'])
        if at is None or price is None or abs(price) < 100:
            continue
        p = 100/(100+price) if price > 0 else -price/(100-price)
        key = (row['league'], str(row['event_id']), norm(row['player']), row['market'], row['line'], at)
        pairs[key][row['selection']] = p
    db.close()
    refs = defaultdict(list)
    for key, pair in pairs.items():
        if pair.get('over') is not None and pair.get('under') is not None:
            refs[key[:-1]].append((key[-1], pair['over'] / sum(pair.values())))
    for key in refs:
        refs[key].sort()
    return refs


def exact_sharp(row, refs):
    key = (row['league'], str(row['event_id']), norm(row['player']), row['market'], row['line'])
    history, at = refs.get(key, []), epoch(row['fetched_at'])
    if at is None:
        return None
    i = bisect_right(history, (at, 2.)) - 1
    return history[i][1] if i >= 0 and 0 <= at-history[i][0] <= 300 else None


def extract(directory, high_water):
    db = ro(ROOT / 'data/snapshots.db')
    db.execute('PRAGMA cache_size=-16000')
    db.execute('PRAGMA temp_store=FILE')
    target = directory / 'quotes.jsonl.gz'
    rows, counts = 0, Counter()
    # Sorting only narrow columns keeps a non-monotone recorder timestamp from
    # making a later observation choose the entry. Include out-of-band quotes
    # for next-observation diagnostics; never hold this table in memory.
    sql = 'SELECT ' + ','.join(COLS) + ' FROM kalshi_ladder_snapshot WHERE id<=? ORDER BY fetched_at,id'
    with gzip.open(target, 'wt', compresslevel=3) as stream:
        for row in db.execute(sql, (high_water,)):
            r = dict(row)
            if not '2026-10-21' <= (day(r['start_utc']) or '') <= '2026-11-04':
                continue
            stream.write(json.dumps(r, separators=(',', ':')) + '\n')
            rows += 1
            counts[r['league']] += 1
    db.close()
    return dict(rows=rows, rows_by_league=dict(counts), path=str(target.relative_to(ROOT)), sha256=sha(target))


def select_entries(quote_path, forecasts, news, events, refs):
    selected, waiting, closes = {}, defaultdict(list), {}
    counts, nights = Counter(), set()
    with gzip.open(quote_path, 'rt') as stream:
        for line in stream:
            row = json.loads(line)
            ticker, at = row['ticker'], epoch(row['fetched_at'])
            start = epoch(row['start_utc'])
            if at is None or start is None:
                counts['bad_timestamp'] += 1
                continue
            # Process the *next* recorded quote without waiting for a favorable one.
            previous = waiting.get(ticker, [])
            still_waiting = []
            for entry in previous:
                lag = at - epoch(entry['fetched_at'])
                if lag <= 0:
                    still_waiting.append(entry)
                    continue
                ask, depth, error = side_quote(row, entry['side'])
                entry['next_observation'] = dict(at=row['fetched_at'], delay_seconds=lag,
                    price=ask, depth=depth, quote_error=error,
                    price_survives_2c=ask is not None and ask <= entry['price'] + .02,
                    depth_ge1=depth is not None and depth >= 1)
            waiting[ticker] = still_waiting
            date = day(row['start_utc'])
            nights.add(date)
            pregame = at < start
            event_news = [n for t, n in news.get(str(row['event_id']), []) if 0 <= at-t <= 3600]
            outs = [n for n in event_news if n['kind']=='injury_status' and n['new_status']=='out']
            event = events.get(str(row['event_id']), {})
            token = ticker.split('-')[-2] if ticker.count('-') >= 3 else ''
            team = next((event.get(s) for s in ('home', 'away')
                         if event.get(s+'_abbr') and token.startswith(event[s+'_abbr'])), None)
            teammate = any(norm(n['team'])==norm(team) and norm(n['player'])!=norm(row['player']) for n in outs) if team else False
            forecast = exact_forecast(row, forecasts)
            sharp = exact_sharp(row, refs)
            for side in ('yes', 'no'):
                ask, depth, error = side_quote(row, side)
                if pregame and error is None:
                    closes[(ticker, side)] = dict(at=row['fetched_at'], price=ask)
                if error:
                    counts[side+':'+error] += 1
                    continue
                if not .35 <= ask <= .65:
                    continue
                counts[side+':band_observations'] += 1
                if depth is None or depth < 1:
                    counts[side+':band_missing_or_low_depth'] += 1
                    continue
                p = side_probability(forecast['prob'], side) if forecast else None
                reference = side_probability(sharp, side)
                tags = ['all', 'pregame' if pregame else 'scheduled_live_proxy', row['league'],
                        'player_props' if row['market'].startswith('PROP:') else 'game_lines']
                if outs:
                    tags.append('out_news_60m')
                if teammate:
                    tags.append('teammate_out_60m')
                if p is not None:
                    counts[side+':exact_model_observations'] += 1
                    if p >= .85:
                        tags.append('model_ge85')
                    if p >= .90:
                        tags.append('model_ge90')
                if reference is not None and reference >= .85:
                    tags.append('sharp_reference_ge85')
                for tag in tags:
                    key = (side, tag, ticker)
                    if key in selected:
                        continue
                    entry = {k:row[k] for k in ('id','ticker','league','event_id','start_utc','series','market','player','line','fetched_at')}
                    entry.update(side=side, trigger=tag, price=ask, depth=depth,
                        model_p=p, model_yes_p=forecast['prob'] if forecast else None,
                        model_id=forecast['id'] if forecast else None,
                        model_version=forecast['model'] if forecast else None,
                        model_at=forecast['locked_at'] if forecast else None,
                        model_stale_after_recent_news=bool(forecast and any(
                            epoch(n['first_seen_at']) > epoch(forecast['locked_at']) for n in event_news
                            if n['kind'] in ('injury_status','lineup_confirmed'))),
                        sharp_reference_p=reference, pregame=pregame, team=team,
                        date=date, game=row['league']+':'+str(row['event_id']), fill_verified=False)
                    selected[key] = entry
                    waiting[ticker].append(entry)
    for entry in selected.values():
        close = closes.get((entry['ticker'], entry['side']))
        entry['last_captured_pregame_ask'] = close if entry['pregame'] and close and epoch(close['at'])>epoch(entry['fetched_at']) else None
    return list(selected.values()), dict(counts), sorted(nights)


def refresh_settlements(rows, directory, refresh, overlay=None):
    original = load(HERE / 'settlements.json.gz')
    markets = original['markets'].copy()
    if overlay:
        markets.update(load(overlay)['markets'])
    def final_known(m):
        value=number(m.get('settlement_value_dollars'))
        return settlement(m) is not None or (m.get('status') in ('settled','finalized') and value is not None and 0<=value<=1)
    needed = sorted({r['ticker'] for r in rows if not final_known(markets.get(r['ticker'], {}))})
    receipts, errors = [], []
    if refresh:
        # At most one public request at a time, only previously missing results.
        for offset in range(0, len(needed), 75):
            batch = needed[offset:offset+75]
            try:
                data, receipt = public_get(API+'/markets?'+urlencode(dict(tickers=','.join(batch),limit=100)))
                receipts.append(receipt)
                for market in data.get('markets', []):
                    markets[market['ticker']] = {k:market.get(k) for k in
                        ('ticker','status','result','settlement_value_dollars','settlement_ts','floor_strike','strike_type')}
            except Exception as exc:
                errors.append(dict(tickers=batch, error=str(exc)))
    additions = {t:m for t,m in markets.items() if t not in original['markets'] or m!=original['markets'][t]}
    save(directory/'settlement_refresh.json.gz', dict(base=str(HERE/'settlements.json.gz'),
        overlay=str(overlay) if overlay else None,overlay_sha256=sha(overlay) if overlay else None,
        base_sha256=sha(HERE/'settlements.json.gz'),needed=len(needed),markets=additions,requests=receipts,errors=errors))
    for row in rows:
        yes = settlement(markets.get(row['ticker'], {}))
        row['y'] = side_probability(yes, row['side'])
        row['settlement_status'] = markets.get(row['ticker'], {}).get('status')
    return dict(needed=len(needed),requests=len(receipts),errors=len(errors))


def representatives(rows):
    # Pick before filtering missing labels; do not replace an unresolved winner/loser.
    first = {}
    for row in sorted(rows, key=lambda r:(r['ticker'],r['side'],r['fetched_at'])):
        first.setdefault(row['game'], row)
    return list(first.values())


def calibration(rows):
    rr = [r for r in rows if r.get('y') is not None and r.get('model_p') is not None]
    if not rr:
        return dict(n=0)
    brier = lambda p,y:(p-y)**2
    logloss = lambda p,y: -y*math.log(max(1e-6,p))-(1-y)*math.log(max(1e-6,1-p))
    games = defaultdict(list)
    for row in rr:
        # Ask is a price benchmark including spread, explicitly not our probability.
        games[row['game']].append((brier(row['model_p'],row['y'])-brier(row['price'],row['y']),
                                  logloss(row['model_p'],row['y'])-logloss(row['price'],row['y'])))
    values = list(games.values())
    rng, draws = random.Random(52026), [[], []]
    for _ in range(1000):
        sample = [values[rng.randrange(len(values))] for _ in values]
        flattened = [v for game in sample for v in game]
        for i in (0,1):
            draws[i].append(sum(v[i] for v in flattened)/len(flattened))
    intervals = []
    for vals in draws:
        vals.sort()
        intervals.append([vals[24], vals[974]])
    return dict(n=len(rr),games=len(games),mean_model_p=statistics.mean(r['model_p'] for r in rr),
        hit_rate=statistics.mean(r['y'] for r in rr),
        brier=statistics.mean(brier(r['model_p'],r['y']) for r in rr),
        log_loss=statistics.mean(logloss(r['model_p'],r['y']) for r in rr),
        ask_benchmark_brier=statistics.mean(brier(r['price'],r['y']) for r in rr),
        ask_benchmark_log_loss=statistics.mean(logloss(r['price'],r['y']) for r in rr),
        model_minus_ask_brier_cluster95=intervals[0],model_minus_ask_logloss_cluster95=intervals[1],
        benchmark_label='Uncalibrated ask-price benchmark, not our pure-model probability',
        stale_after_recent_news=sum(r['model_stale_after_recent_news'] for r in rr))


def summarize(rows, nights):
    from scipy.stats import binomtest
    rr = [r for r in rows if r.get('y') is not None]
    n, w = len(rr), sum(r['y'] for r in rr)
    games = [r for r in representatives(rows) if r.get('y') is not None]
    gn, gw = len(games), sum(r['y'] for r in games)
    economics = {}
    for slip in (0.,.02,.05):
        outlay = sum(min(.99,r['price']+slip)+fee(min(.99,r['price']+slip)) for r in rr)
        economics[str(slip)] = dict(n=n,outlay=outlay,pnl=w-outlay,roi=w/outlay-1 if outlay else None)
    nexts = [r['next_observation'] for r in rows if r.get('next_observation')]
    near = [r for r in nexts if 0 < r['delay_seconds'] <= 120]
    closes = [r['last_captured_pregame_ask']['price']-r['price'] for r in rows if r.get('last_captured_pregame_ask')]
    return dict(selected=len(rows),binary=n,wins=w,missing_scalar_or_unresolved=len(rows)-n,
        hit_rate=w/n if n else None,wilson95=wilson(w,n),games_selected=len(representatives(rows)),
        independent_games_n=gn,independent_games_wins=gw,independent_games_wilson95=wilson(gw,gn),
        p85=float(binomtest(int(gw),gn,.85,alternative='greater').pvalue) if gn else 1.,
        median_ask=statistics.median(r['price'] for r in rows) if rows else None,
        captured_nights=nights,contracts_per_night=len(rows)/nights if nights else None,
        economics=economics,model_calibration=calibration(rows),
        next_observation=dict(n=len(nexts),missing=len(rows)-len(nexts),
            median_delay_seconds=statistics.median(r['delay_seconds'] for r in nexts) if nexts else None,
            within_120s=len(near),price_and_depth_survives_2c_within_120s=sum(
                r['price_survives_2c'] and r['depth_ge1'] for r in near),
            interpretation='Subsequent observations only; sparse captures cannot establish fill probability'),
        pregame_ask_movement=dict(n=len(closes),mean=statistics.mean(closes) if closes else None,
            interpretation='Last captured pregame ask minus entry, not a verified closing line or fill'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', required=True, type=Path)
    parser.add_argument('--refresh-settlements', action='store_true')
    parser.add_argument('--reuse-quotes',type=Path,help='Reuse immutable narrow-column extract, with SHA retained')
    parser.add_argument('--settlement-overlay',type=Path,help='Reuse earlier public settlement receipt artifact')
    args = parser.parse_args()
    args.output_dir = args.output_dir.resolve()
    args.output_dir.mkdir(parents=True, exist_ok=False)
    high = load(HERE/'source_inventory.json')['high_water']
    save(args.output_dir/'run.json',dict(marker='coinflip_round_2',started_at=stamp(),
        protocol_sha256=sha(HERE/'PROTOCOL_ROUND_2.md'),high_water=high,
        source_access='SQLite mode=ro; query_only; 16MB cache; disk temp; streaming narrow columns'))
    if args.reuse_quotes:
        quote_path = args.reuse_quotes.resolve()
        extraction = dict(path=str(quote_path.relative_to(ROOT)),sha256=sha(quote_path),reused=True)
    else:
        extraction = extract(args.output_dir, high['kalshi_ladder_snapshot'])
        quote_path = args.output_dir/'quotes.jsonl.gz'
    print(json.dumps(dict(stage='extracted',**extraction)),flush=True)
    context, forecasts, news = indexes()
    refs = sharp_index(high['line_snapshot'])
    rows, counts, nights = select_entries(quote_path, forecasts, news, context['events'], refs)
    refresh = refresh_settlements(rows,args.output_dir,args.refresh_settlements,args.settlement_overlay)
    with gzip.open(args.output_dir/'entries.jsonl.gz','wt') as stream:
        for row in rows:
            stream.write(json.dumps(row,separators=(',',':'))+'\n')
    tests = []
    for split in ('discovery','holdout'):
        split_nights = sum((date<'2026-10-29')==(split=='discovery') for date in nights)
        for side in ('yes','no'):
            for tag in RULES:
                rr = [r for r in rows if r['side']==side and r['trigger']==tag and
                      (r['date']<'2026-10-29')==(split=='discovery')]
                tests.append(dict(split=split,side=side,trigger=tag,**summarize(rr,split_nights)))
    prior = [r['p85'] for r in load(HERE/'results.json')['native_results'] if r['split']=='holdout']
    prior += [r['p85'] for r in load(HERE/'directed_diagnostics.json')['tests']]
    holdout = [r for r in tests if r['split']=='holdout']
    qs = fdr(prior+[r['p85'] for r in holdout],dependent=True)[len(prior):]
    for row,q in zip(holdout,qs):
        row['expanded_by_q85'] = q
        lo = row['independent_games_wilson95'][0]
        row['statistical_gate_passed'] = (row['independent_games_n']>=100 and lo is not None and lo>=.85 and q<=.05 and
            (row['economics']['0.05']['roi'] or -1)>0)
    breakdown = []
    for side,series in sorted({(r['side'],r['series']) for r in rows if r['trigger']=='all' and r['date']>='2026-10-29'}):
        rr=[r for r in rows if r['side']==side and r['series']==series and r['trigger']=='all' and r['date']>='2026-10-29']
        # Descriptive subgroup table, excluded from candidate promotion.
        rr_graded=[r for r in rr if r['y'] is not None]
        breakdown.append(dict(side=side,series=series,selected=len(rr),binary=len(rr_graded),wins=sum(r['y'] for r in rr_graded),
            wilson95=wilson(sum(r['y'] for r in rr_graded),len(rr_graded)),exploratory=True))
    result=dict(marker='coinflip_round_2',finished_at=stamp(),paper_only=True,order_ready=False,
        peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        extraction=extraction,counts=counts,settlement_refresh=refresh,
        expanded_fdr_family_size=len(prior)+len(holdout),tests=tests,series_breakdown=breakdown,
        certified_triggers=[],promotion='NONE; retrospective calibration/fill/CLV proof is insufficient',
        source_hashes={str(p.relative_to(ROOT)):sha(p) for p in
            [HERE/'context.json.gz',HERE/'source_inventory.json',HERE/'settlements.json.gz',HERE/'PROTOCOL_ROUND_2.md']})
    save(args.output_dir/'results.json',result)
    print(json.dumps(dict(stage='complete',counts=counts,settlement_refresh=refresh,
        holdout=[{k:r[k] for k in ('side','trigger','selected','binary','wins','independent_games_n','expanded_by_q85')} for r in holdout]),indent=2))


if __name__ == '__main__':
    main()
