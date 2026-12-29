"""Append-only recovery grading. Public GETs only; operational stores are read-only.

Run from repo root: python3 research/catchup_recovery_2026_11_03/grade.py
Use a NEW --output directory for each later refresh. No source file is rewritten.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import gzip
import hashlib
import json
import math
from pathlib import Path
import sys

import requests

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from research.dabble_tracking import grade_dabble as d


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x') as f:
        json.dump(value, f, indent=2, allow_nan=False, default=str)
        f.write('\n')


def get(url, path):
    if path.exists():
        return json.loads(path.read_text())
    try:
        r = requests.get(url, timeout=25)
        r.raise_for_status()
        body = r.json()
        save(path, body)
        save(path.with_suffix('.receipt.json'), dict(url=url, method='GET', status=r.status_code,
             fetched_at=datetime.now(timezone.utc).isoformat(),
             sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
        return body
    except (requests.RequestException, ValueError) as e:
        save(path.with_suffix('.error.json'), dict(url=url, error=str(e)))
        return {}


class Evidence(d.Evidence):
    def __init__(self, output):
        self.allow_network = True
        self.boxes, self.sources, self.participation = {}, {}, {}
        self.cache = output/'espn'
        self.cache.mkdir(parents=True, exist_ok=True)
        self.manifest = self.cache/'manifest.json'
        self.participation_path = self.cache/'participation.json'
        # Reuse participation proofs without touching the established tracker.
        prior = d.HERE/'evidence/participation.json'
        if prior.exists():
            self.participation = json.loads(prior.read_text())

    def get(self, league, event, period='full_game'):
        # Existing final evidence is immutable. Fresh captured summaries retain
        # first-half linescores and are never replaced by cached in-play scores.
        key = f'{league}_{event}'
        p = self.cache/f'{key}.json'
        if p.exists():
            box = json.loads(p.read_text())
            self.sources[key] = {'url': f'https://site.api.espn.com/apis/site/v2/sports/{d.SPORTS[league]}/summary?event={event}'}
            if d.final(box):
                return box
            # A captured in-play body stays immutable and unresolved. Refresh
            # into a new run directory rather than attaching later finals to it.
            return None
        old = d.HERE/'evidence'/f'{key}{"_1q" if period == "1q" else ""}.json'
        if old.exists() and not p.exists():
            box = json.loads(old.read_text())
            if d.final(box) and (period != '1q' or box.get('plays')):
                self.sources[key] = {'url': f'https://site.api.espn.com/apis/site/v2/sports/{d.SPORTS[league]}/summary?event={event}', 'source':str(old.relative_to(ROOT))}
                target=self.cache/f'{key}{"_1q" if period=="1q" else ""}.json'
                if not target.exists():save(target,box)
                return box
        return super().get(league, event, period)


def kalshi(output):
    tickets, receipt_map = [], {}
    for path in sorted((ROOT/'data/real_bets').glob('*receipt*.json')):
        obj = json.loads(path.read_text())
        for r in obj if isinstance(obj, list) else [obj]:
            r = r.get('receipt', r) if isinstance(r, dict) else r
            if isinstance(r, dict) and r.get('tag'):
                receipt_map[r['tag'].lower()] = (r, path)
    for path in sorted((ROOT/'data/real_bets').glob('*_legs.json')):
        if 'nov2_' not in path.name and 'nov3_' not in path.name:
            continue
        payload = json.loads(path.read_text())
        legs = payload if isinstance(payload, list) else payload['legs']
        receipt_path = path.with_name(path.name.replace('_legs.json', '_receipt.json'))
        if receipt_path.exists():
            receipt = json.loads(receipt_path.read_text())
            receipt = receipt.get('receipt', receipt)
        else:
            tag = path.stem.removeprefix('kalshi_nov3_').removesuffix('_legs')
            receipt, receipt_path = receipt_map.get(tag, ({}, None))
        receipt = dict(receipt)
        receipt.setdefault('tag',path.stem.removeprefix('kalshi_').removesuffix('_legs'))
        if 'yes_price' not in receipt and 'price' in receipt:
            receipt['yes_price'] = receipt['price']
        tickets.append(dict(path=str(path.relative_to(ROOT)), receipt_path=str(receipt_path.relative_to(ROOT)) if receipt_path else None,
                            receipt=receipt, legs=legs))
    tickers = {leg['ticker'] for t in tickets for leg in t['legs']}
    tickers.update(t['receipt']['market'] for t in tickets if t['receipt'].get('market'))
    def fetch(ticker):
        return ticker, get('https://api.elections.kalshi.com/trade-api/v2/markets/'+ticker, output/'kalshi'/f'{ticker}.json').get('market', {})
    with ThreadPoolExecutor(max_workers=6) as pool:
        markets = dict(pool.map(fetch, sorted(tickers)))
    rows = []
    for t in tickets:
        receipt, graded = t['receipt'], []
        for i, leg in enumerate(t.pop('legs'), 1):
            m = markets.get(leg['ticker'], {})
            settled = m.get('ticker') == leg['ticker'] and m.get('status') in ('settled','finalized')
            result = m.get('result') if settled else None
            side = leg.get('side', 'yes')
            grade = ('win' if result == side else 'loss') if result in ('yes','no') and side in ('yes','no') else 'scalar' if result == 'scalar' else 'pending'
            row = dict(leg, ticket=receipt.get('tag') or Path(t['path']).stem, leg_number=i,
                       result=grade, settlement_value=m.get('settlement_value_dollars') if settled else None,
                       official_status=m.get('status'), title=m.get('title'),
                       source_url='https://api.elections.kalshi.com/trade-api/v2/markets/'+leg['ticker'],
                       market_probability_fallback='market-implied fallback' in str(leg.get('probability_source','')))
            graded.append(row)
            rows.append(row)
        counts = Counter(r['result'] for r in graded)
        parent = markets.get(receipt.get('market'), {})
        parent_final = parent.get('ticker') == receipt.get('market') and parent.get('status') in ('settled','finalized')
        payout = None
        if parent_final and parent.get('result') in ('yes','no','scalar'):
            val = parent.get('settlement_value_dollars')
            if val is None and parent['result'] in ('yes','no'):
                val = int(parent['result'] == 'yes')
            if val is not None and receipt.get('contracts') is not None:
                payout = float(val)*float(receipt['contracts'])
        state = ('loss' if parent.get('result') == 'no' else 'win' if parent.get('result') == 'yes' else 'scalar') if parent_final and parent.get('result') else 'loss' if counts['loss'] else 'pending'
        # Canonical physical game for pricing diagnostics (series are not games).
        games = Counter((r.get('sport') or ('nba' if r['ticker'].startswith('KXNBA') else 'nhl' if r['ticker'].startswith('KXNHL') else 'cfb'), r.get('event_id') or ''.join(r.get('game','').split())) for r in graded)
        posted = 1/receipt['prod_ask'] if receipt.get('prod_ask') else None
        prefee = 1/receipt['yes_price'] if receipt.get('yes_price') else None
        allin = receipt.get('max_payout',receipt.get('contracts',0))/receipt['stake'] if receipt.get('stake') else None
        t.update(tag=receipt.get('tag'), counts=dict(counts), status=state, legs=graded,
                 receipt_leg_count_matches=receipt.get('n_legs') == len(graded) if 'n_legs' in receipt else None,
                 official_parent_result=parent.get('result') if parent_final else None,
                 official_payout=payout, profit_including_fees=payout-receipt['stake'] if payout is not None and receipt.get('stake') else None,
                 unique_games=len(games), maximum_legs_same_game=max(games.values(),default=0),
                 posted_multiplier=posted, actual_prefee_multiplier=prefee, actual_allin_multiplier=allin,
                 maker_fraction_of_posted=prefee/posted if prefee and posted else None,
                 losing_legs=[r['ticker'] for r in graded if r['result']=='loss'])
        print(t['tag'],t['status'],dict(counts),flush=True)
    save(output/'kalshi_grades.json', dict(generated_at=datetime.now(timezone.utc).isoformat(), tickets=tickets,
         note='Official finalized parent determines dollar settlement. Component loss can establish a lost ticket before parent finalization; pending/scalar never counted as binary hits.'))
    save(output/'kalshi_legs.json', rows)
    return rows


def dabble(output):
    logs = d.LogIndex(d.normalized_log(d.load_picklog(output)), output)
    evidence = Evidence(output)
    slips = []
    events = set()
    for path in sorted((d.HERE/'slips').glob('*.json')):
        s = json.loads(path.read_text())
        s.setdefault('title',s['slip_id']); s.setdefault('source',str(path.relative_to(ROOT)))
        s['source_file'] = str(path.relative_to(ROOT))
        slips.append(s)
        for leg in s['legs']:
            if leg.get('event_id') and leg.get('league') in d.SPORTS and s['date']>='2026-11-02':
                events.add((leg['league'],str(leg['event_id'])))
    def fetch(item):
        lg,event=item
        return get(f'https://site.api.espn.com/apis/site/v2/sports/{d.SPORTS[lg]}/summary?event={event}', evidence.cache/f'{lg}_{event}.json')
    with ThreadPoolExecutor(max_workers=6) as pool:
        list(pool.map(fetch,sorted(events)))
    payouts = json.loads((ROOT/'data/dabble_payouts.json').read_text())
    benchmark = d.break_even(payouts,16)
    ledger, summaries, delivered = [], [], []
    for s in slips:
        rows = [d.enrich(dict(r,allow_multiday=True,slip_pick=True),s['date'],logs,evidence) for r in s['legs']]
        summ = d.summarize(s,rows,payouts)
        summ['source_file'] = s['source_file']
        summaries.append(summ)
        for i,r in enumerate(rows,1):
            r.update(slip_id=s['slip_id'],date=s['date'],leg_number=i,cohort=s.get('cohort','delivered'))
            ledger.append(r)
        if '2026-10-25'<=s['date']<='2026-11-03' and s.get('cohort','delivered')=='delivered':
            delivered.extend(rows)
        print(s['slip_id'],summ['hits'],summ['counts'],flush=True)
    unique = list({d.contract_key(r):r for r in delivered if r.get('period','full_game')=='full_game'}.values())
    comparisons={}
    refs={d.contract_key(r)[:5] for r in logs if r['venue']=='Dabble' and '2026-10-25'<=(r['game_date'] or '')<='2026-11-03' and d.pregame(r) and r.get('dabble_line')==r['line']}
    for venue in ['Dabble','Kalshi']:
        chosen={}
        for r in logs:
            if r['venue']==venue and '2026-10-25'<=(r['game_date'] or '')<='2026-11-03' and d.pregame(r) and d.contract_key(r)[:5] in refs and (venue!='Dabble' or r.get('dabble_line')==r['line']):
                chosen.setdefault(d.contract_key(r),r)
        graded=[d.enrich(r,r['game_date'],logs,evidence) for r in chosen.values()]
        comparisons[venue]=d.scorecard(graded,benchmark)
        (output/f'normal_line_{venue.lower()}_rows.json.gz').write_bytes(gzip.compress(json.dumps(graded,separators=(',',':')).encode(),mtime=0))
    # Blaine said 11 OR 7. Preserve the 11-leg manifest as delivered; a seven
    # subset identity is unknown and must not silently become placed evidence.
    variant = next(s for s in summaries if s['source_file'].endswith('2026-11-03_delivered16b.json'))
    variant['placement_uncertainty']='Source manifest contains 11 legs; Blaine reports trimming to 11 or 7. Exact final seven-leg receipt is unavailable. Count once in delivered, never in confirmed placed or realized ROI.'
    save(output/'dabble_grades.json',dict(generated_at=datetime.now(timezone.utc).isoformat(),slips=summaries,
         unique_delivered=d.stats(unique,benchmark),scorecard=d.scorecard(unique,benchmark),normal_line_comparisons=comparisons,
         break_even={m:{str(n):d.break_even(payouts,int(n),m) for n in payouts[m]} for m in ['all_in','hedge']},
         note='Delivered accuracy, not verified fills. Wilson intervals are descriptive; same-game/player observations are dependent. Adjusted goals Less taps are not standard payouts. Actual Dabble receipt controls payout.'))
    save(output/'dabble_legs.json',ledger)
    return ledger


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=Path(__file__).resolve().parent/'grading_v1')
    args=parser.parse_args()
    if args.output.exists():
        parser.error('Choose a NEW output directory; existing results are immutable.')
    args.output.mkdir(parents=True)
    kalshi(args.output)
    dabble(args.output)
