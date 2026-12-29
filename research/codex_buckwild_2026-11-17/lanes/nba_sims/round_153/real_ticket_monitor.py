#!/usr/bin/env python3
"""Descriptive, read-only ticket-leg monitor. No orders, API calls, DBs, or promotion.

By design this preliminary adapter accepts only JSONL placement records whose
legs_file points inside data/real_bets, and finalized results embedded in those
leg files. It never reads shared settlement caches or unlinked receipt files.
For seal safety, both placement and ticker game date must be <= 2026-11-30 PT.
A recorded leg quote is indicative and may be stale; hypothetical per-dollar
single-contract economics are NOT actual combo P&L or proven executable prices.
"""
from __future__ import annotations
import argparse
import collections
import datetime as dt
import json
import math
import random
import re
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path('/workspace/master-betting')
CUTOFF = dt.date(2026, 11, 30)
PT = ZoneInfo('America/Los_Angeles')
DATE_RE = re.compile(r'-(26(?:JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC)\d{2})', re.I)
BUCKETS = ((0,.5,'<50%'),(.5,.6,'50–60%'),(.6,.7,'60–70%'),(.7,.8,'70–80%'),(.8,.9,'80–90%'),(.9,.95,'90–95%'),(.95,1.0000001,'95–100%'))


def when(value):
    if not value:
        return None
    try:
        x = dt.datetime.fromisoformat(str(value).replace('Z','+00:00'))
        return x.astimezone(PT) if x.tzinfo else None  # ambiguous timezone: refuse
    except ValueError:
        return None


def prob(x):
    if isinstance(x, bool):
        return None
    try:
        p = float(x)
    except (TypeError, ValueError):
        return None
    return p if math.isfinite(p) and 0 < p < 1 else None


def game_from(ticker):
    parts = ticker.split('-')
    if len(parts) < 3:
        return None, None
    match = DATE_RE.search(ticker)
    if not match:
        return None, None
    try:
        return dt.datetime.strptime(match.group(1).upper(), '%y%b%d').date(), parts[1]
    except ValueError:
        return None, None


def classify(ticker):
    series = ticker.split('-')[0].upper()
    sport = next((s for prefix,s in (('KXNCAAMB','NCAAB'),('KXNCAAWB','NCAAWB'),('KXNCAAF','CFB'),('KXNBA','NBA'),('KXNHL','NHL'),('KXNFL','NFL'),('KXMLB','MLB')) if series.startswith(prefix)), 'other')
    mtype = 'game line' if any(x in series for x in ('GAME','SPREAD','TOTAL')) else 'player prop / other'
    return sport, mtype


def take_leg(leg, ticket, counts):
    if not isinstance(leg, dict):
        counts['non-object leg'] += 1; return None
    ticker = str(leg.get('ticker') or leg.get('kalshi_ticker') or leg.get('market_ticker') or '')
    day, game = game_from(ticker)
    # This check comes BEFORE accessing result or grade fields. No Dec 1 or
    # later game can enter the results path while current seals are in force.
    if day is None or day > CUTOFF:
        counts['invalid or sealed game date'] += 1; return None
    side = str(leg.get('side') or '').lower()
    if side not in ('yes','no'):
        counts['missing or invalid side'] += 1; return None
    p = prob(leg.get('model_p'))
    if p is None:
        counts['missing numeric model_p'] += 1; return None
    # A model_p label alone does not prove independent model custody.
    source = str(leg.get('probability_source') or leg.get('p_method') or leg.get('calibration') or '').lower()
    if any(x in source for x in ('market','book','fallback','implied')):
        counts['explicit market-derived probability'] += 1; return None
    if str(leg.get('market_status') or leg.get('status') or '').lower() not in ('final','settled','finalized'):
        counts['not explicitly final'] += 1; return None
    result = str(leg.get('result') or '').lower()
    if result not in ('yes','no'):
        counts['nonbinary or missing result'] += 1; return None
    y = int(result == side)
    # NO yes_ask inversion, inferred from price, draft quote, or cents guessing.
    quote = prob(leg.get('entry_ask'))
    sport, mtype = classify(ticker)
    counts['included'] += 1
    return {'ticket':ticket, 'ticker':ticker, 'game':game, 'sport':sport, 'market':mtype,
            'p':p, 'y':y, 'ask':quote, 'date':day.isoformat(), 'source':source or 'unspecified'}


def load(root, start, through):
    counts = collections.Counter(); output = []; seen = set()
    bases = (root / 'data' / 'real_bets').resolve()
    with (root / 'data' / 'real_kalshi_combos.jsonl').open(encoding='utf-8') as f:
        for line in f:
            try: row = json.loads(line)
            except json.JSONDecodeError:
                counts['invalid JSONL'] += 1; continue
            if not isinstance(row,dict) or row.get('event') in ('settlement','close'):
                continue
            placed = when(row.get('placed_at') or row.get('fill_time_utc'))
            if not placed or not start <= placed.date() <= through or placed.date() > CUTOFF:
                counts['no eligible placement timestamp'] += 1; continue
            ident = str(row.get('order_id') or '')
            rel = row.get('legs_file')
            if not ident or not rel:
                counts['no order id or linked legs file'] += 1; continue
            if ident in seen:
                counts['duplicate order id'] += 1; continue
            path = Path(str(rel)); path = path if path.is_absolute() else root / path
            path = path.resolve()
            if not path.is_relative_to(bases) or not path.name.endswith('_legs.json'):
                counts['unapproved linked path'] += 1; continue
            try: doc = json.loads(path.read_text(encoding='utf-8'))
            except (OSError, json.JSONDecodeError):
                counts['unreadable linked file'] += 1; continue
            legs = doc if isinstance(doc,list) else doc.get('legs',[]) if isinstance(doc,dict) else []
            if not isinstance(legs,list):
                counts['unsupported legs payload'] += 1; continue
            seen.add(ident)
            for leg in legs:
                r = take_leg(leg,ident,counts)
                if r is not None: output.append(r)
    return output, counts


def mean(vals):
    return sum(vals)/len(vals) if vals else None


def clustered_ci(rows, measure, draws=2000):
    groups = collections.defaultdict(list)
    for r in rows: groups[r['sport'] + ':' + r['game']].append(measure(r))
    if len(groups) < 2: return None
    g = list(groups.values()); rnd = random.Random(153); n = len(g); sims = []
    for _ in range(draws):
        sample = [g[rnd.randrange(n)] for _ in range(n)]
        sims.append(sum(map(sum,sample)) / sum(map(len,sample)))
    sims.sort()
    return [sims[int(.025*(draws-1))], sims[int(.975*(draws-1))]]


def summarize(rows):
    n = len(rows)
    if not n: return {'n':0}
    out = {'n':n,'games':len({(r['sport'],r['game']) for r in rows}), 'tickets':len({r['ticket'] for r in rows}),
           'mean_model':mean([r['p'] for r in rows]), 'hit_rate':mean([r['y'] for r in rows]),
           'calibration_error':mean([r['y']-r['p'] for r in rows]),
           'model_brier':mean([(r['p']-r['y'])**2 for r in rows]),
           'model_log_loss':mean([-math.log(r['p'] if r['y'] else 1-r['p']) for r in rows]),
           'calibration_ci_game_clustered':clustered_ci(rows, lambda r:r['y']-r['p'])}
    priced = [r for r in rows if r['ask'] is not None]
    out['n_indicative_entry_ask'] = len(priced)
    if priced:
        for r in priced:
            a = r['ask']; r['cost'] = a + .07*a*(1-a)
        out.update({'priced_model_brier':mean([(r['p']-r['y'])**2 for r in priced]),
                    'ask_brier':mean([(r['ask']-r['y'])**2 for r in priced]),
                    'mean_indicative_ask':mean([r['ask'] for r in priced]),
                    'priced_model_log_loss':mean([-math.log(r['p'] if r['y'] else 1-r['p']) for r in priced]),
                    'ask_log_loss':mean([-math.log(r['ask'] if r['y'] else 1-r['ask']) for r in priced]),
                    'brier_difference_ci_game_clustered':clustered_ci(priced,lambda r:(r['p']-r['y'])**2-(r['ask']-r['y'])**2),
                    'log_loss_difference_ci_game_clustered':clustered_ci(priced,lambda r:-math.log(r['p'] if r['y'] else 1-r['p'])+math.log(r['ask'] if r['y'] else 1-r['ask'])),
                    'hypothetical_one_contract_net_dollars':sum(r['y']-r['cost'] for r in priced),
                    'hypothetical_one_contract_cost_dollars':sum(r['cost'] for r in priced)})
        out['hypothetical_roi'] = out['hypothetical_one_contract_net_dollars']/out['hypothetical_one_contract_cost_dollars']
        stress = [min(1., r['ask'] + .01) for r in priced]
        stressed_cost = sum(a + .07*a*(1-a) for a in stress)
        out['hypothetical_roi_plus_1c'] = (sum(r['y'] for r in priced)-stressed_cost)/stressed_cost
    return out


def run(root, start, through):
    if through > CUTOFF or start > through:
        raise ValueError('date range invalid or crosses the hard 2026-11-30 seal cutoff')
    rows, counts = load(root,start,through)
    groups = collections.defaultdict(list)
    for r in rows:
        bucket = next(label for low,high,label in BUCKETS if low <= r['p'] < high)
        groups[(r['sport'],r['market'],bucket)].append(r)
    return {'label':'live-tier only, understates historical loss (-$2.8k lifetime)',
            'notice':'DESCRIPTIVE exposed ticket-leg sample; repeated ticket exposure; unknown model custody and quote timing; not OOS; hypothetical single-contract dollars, not combo P&L or actual fills; fees unrounded proxy',
            'start':start.isoformat(),'through':through.isoformat(),'counts':dict(counts),
            'groups':[{'sport':s,'market':m,'bucket':b,**summarize(g)} for (s,m,b),g in sorted(groups.items())]}


def main():
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument('--start', required=True, type=dt.date.fromisoformat)
    a.add_argument('--through', required=True, type=dt.date.fromisoformat)
    args = a.parse_args()
    print(json.dumps(run(ROOT,args.start,args.through),indent=2,sort_keys=True,allow_nan=False))

if __name__ == '__main__': main()
