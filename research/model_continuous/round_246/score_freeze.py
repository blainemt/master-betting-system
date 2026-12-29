#!/usr/bin/env python3
"""Read-only, fail-closed grader for the sealed December 1 CBB shadow cohort.

Outputs a separate research file; never changes the freeze or an operational DB.
A Start game play is treated as recorded start evidence, not an independent clock audit.
"""
import argparse
import csv
import datetime as dt
import hashlib
import json
import math
import random
import re
import urllib.error
import urllib.request

import numpy as np
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
FREEZE = ROOT / 'research/model_continuous/freeze_2026-12-01'
COMMIT = '669514fd086de6d44d9272661e976e8da73f172b'
COMMIT_AT = '2026-12-01T21:37:19+00:00'
CUTOFF = '2026-12-01T21:35:49.684657+00:00'
PT = dt.timezone(dt.timedelta(hours=-8))

def timestamp(value):
    t = dt.datetime.fromisoformat(str(value).replace('Z', '+00:00'))
    if t.tzinfo is None:
        raise ValueError('timestamp has no offset')
    return t.astimezone(dt.timezone.utc)

def normalize(value):
    return re.sub(r'[^a-z0-9]', '', str(value or '').casefold())

def get(url):
    with urllib.request.urlopen(url, timeout=12) as response:
        return json.load(response)

def grade(row, summary, market=None):
    """Return a scoreable record or a reason; inputs must be original API objects."""
    try:
        if str(summary['header']['id']) != str(row['game_id']):
            return None, 'game_identity_mismatch'
        competition = summary['header']['competitions'][0]
        if (not competition['status']['type'].get('completed') or competition['status']['type'].get('state') != 'post'
                or competition['status']['type'].get('name') != 'STATUS_FINAL'):
            return None, 'not_final'
        if timestamp(competition['date']) != timestamp(row['tip_pt']):
            return None, 'scheduled_tip_changed'
        plays = [p for p in summary.get('plays', []) if p.get('text') == 'Start game'
                 and p.get('period', {}).get('number') == 1 and p.get('clock', {}).get('displayValue') == '20:00'
                 and p.get('wallclock')]
        if len(plays) != 1:
            return None, 'missing_unique_start_play'
        start = timestamp(plays[0]['wallclock'])
        if start <= timestamp(COMMIT_AT) or start.astimezone(PT).date().isoformat() != '2026-12-01':
            return None, 'start_before_commit_or_wrong_day'
        if timestamp(row['model_observed_at']) > timestamp(CUTOFF):
            return None, 'model_after_commit'
        competitors = competition['competitors']
        home = next(x for x in competitors if x['homeAway'] == 'home')
        away = next(x for x in competitors if x['homeAway'] == 'away')
        team = home['team']
        aliases = {normalize(team.get(k)) for k in ('displayName', 'shortDisplayName', 'name', 'location', 'abbreviation')}
        aliases.discard('')
        if normalize(row['home']) not in aliases:
            return None, 'home_identity_unverified'
        away_aliases = {normalize(away['team'].get(k)) for k in ('displayName', 'shortDisplayName', 'name', 'location', 'abbreviation')}
        away_aliases.discard('')
        if normalize(row['away']) not in away_aliases:
            return None, 'away_identity_unverified'
        hs, away_score = int(home['score']), int(away['score'])
        if hs == away_score:
            return None, 'tied_or_void'
        y = int(hs > away_score)
        p = float(row['model_p'])
        if not math.isfinite(p) or not 0 <= p <= 1:
            return None, 'invalid_probability'
        result = {'game_id': row['game_id'], 'ticker': row['ticker'], 'start_evidence': plays[0]['wallclock'],
                  'model_p': p, 'bucket': row['bucket'], 'y': y, 'home_score': hs, 'away_score': away_score}
        if not row['ask']:
            return result, 'unpriced'
        if not market or market.get('ticker') != row['ticker']:
            return None, 'missing_market'
        if market.get('status') not in ('settled', 'finalized') or market.get('result') not in ('yes', 'no'):
            return None, 'market_not_terminal_binary'
        if normalize(market.get('yes_sub_title')) not in aliases:
            return None, 'market_team_unverified'
        rule = str(market.get('rules_primary') or '')
        subtitle = str(market.get('yes_sub_title') or '')
        if (not rule.casefold().startswith(('if '+subtitle+' wins the ').casefold())
                or not any(len(a) >= 4 and a in normalize(rule) for a in away_aliases)):
            return None, 'market_rule_unverified'
        if not market.get('settlement_ts') or timestamp(market['settlement_ts']) <= start:
            return None, 'settlement_time_unverified'
        if int(market['result'] == 'yes') != y:
            return None, 'market_score_disagree'
        ask = float(row['ask'])
        if not 0 < ask < 1 or timestamp(row['ask_observed_at']) > timestamp(CUTOFF):
            return None, 'invalid_ask_or_time'
        result.update(ask=ask, market_result=market['result'], market_status=market['status'],
                      market_settlement_ts=market.get('settlement_ts'))
        return result, 'priced'
    except (KeyError, ValueError, TypeError, StopIteration, IndexError):
        return None, 'missing_or_invalid_evidence'

def metrics(rows):
    if not rows:
        return {'n': 0}
    def ll(p, y):
        p = min(1-1e-15, max(1e-15, p))
        return -(y*math.log(p)+(1-y)*math.log(1-p))
    def avg(xs): return sum(xs)/len(xs)
    out = {'n':len(rows), 'hits':sum(r['y'] for r in rows), 'mean_p':avg([r['model_p'] for r in rows]),
           'hit_minus_p':avg([r['y']-r['model_p'] for r in rows]),
           'model_brier':avg([(r['model_p']-r['y'])**2 for r in rows]),
           'model_log_loss':avg([ll(r['model_p'], r['y']) for r in rows])}
    if len(rows) >= 10:
        rng=random.Random(20261201)
        hp=[r['y']-r['model_p'] for r in rows]
        simulated=[avg([hp[rng.randrange(len(rows))] for _ in rows]) for _ in range(2000)]
        out['hit_minus_p_ci']=[float(x) for x in np.percentile(simulated,[2.5,97.5])]
    if all('ask' in r for r in rows):
        db = [(r['model_p']-r['y'])**2-(r['ask']-r['y'])**2 for r in rows]
        dl = [ll(r['model_p'],r['y'])-ll(r['ask'],r['y']) for r in rows]
        out.update(mean_ask=avg([r['ask'] for r in rows]), ask_brier=avg([(r['ask']-r['y'])**2 for r in rows]),
                   ask_log_loss=avg([ll(r['ask'],r['y']) for r in rows]),
                   model_minus_ask_brier=avg(db), model_minus_ask_log_loss=avg(dl))
        # One row per game. Few games cannot support a useful interval.
        if len(rows) >= 10:
            rng=random.Random(20261201)
            sims=[]
            for _ in range(2000):
                idx=[rng.randrange(len(rows)) for _ in rows]
                sims.append((avg([db[i] for i in idx]),avg([dl[i] for i in idx]),
                             avg([rows[i]['y']-rows[i]['model_p'] for i in idx])))
            for i, name in enumerate(('brier_ci','log_loss_ci','hit_minus_p_ci')):
                v=sorted(x[i] for x in sims)
                out[name]=[float(x) for x in np.percentile(v, [2.5, 97.5])]
    return out

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True, help='new grade JSON; never overwritten')
    args=parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    seals = {'freeze.csv':'1738da0f7fc7a1659354e3fe96383e2ae567f88207f5f803b2f3a3db20f07e88',
             'FREEZE.md':'f509eab5345ed8b4b6eab3757e846247812762274ce21e51a85dcdcec4949550'}
    for name, digest in seals.items():
        if hashlib.sha256((FREEZE/name).read_bytes()).hexdigest() != digest:
            raise RuntimeError('freeze seal mismatch: '+name)
    now = dt.datetime.now(dt.timezone.utc)
    rows=list(csv.DictReader((FREEZE/'freeze.csv').open(newline='')))
    scores=[]; decisions=[]; final_receipts={}
    for row in rows:
        if row['status'] != 'INCLUDED' or row['sport'] != 'NCAAB' or not row['model_p']:
            continue
        if timestamp(row['tip_pt']) > now:
            decisions.append({'game_id':row['game_id'],'reason':'scheduled_tip_not_reached'}); continue
        url='https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/summary?event='+row['game_id']
        try:
            summary=get(url)
            # Never query settlement for an ESPN non-final.
            if not summary['header']['competitions'][0]['status']['type'].get('completed'):
                decisions.append({'game_id':row['game_id'],'reason':'not_final'}); continue
            market=None
            if row['ask'] and row['ticker']:
                market=get('https://api.elections.kalshi.com/trade-api/v2/markets/'+row['ticker']).get('market')
            final_receipts[row['game_id']]={'summary':summary, 'market':market}
            score, reason=grade(row,summary,market)
            decisions.append({'game_id':row['game_id'],'reason':reason})
            if score: scores.append(score)
        except (OSError, ValueError, KeyError, IndexError, TypeError) as exc:
            decisions.append({'game_id':row['game_id'],'reason':'fetch_or_parse_failed','error':type(exc).__name__})
    if len({r['game_id'] for r in scores}) != len(scores):
        raise RuntimeError('duplicate scored game ID')
    report={'checked_at_utc':now.isoformat(),'freeze_commit':COMMIT,'decision_counts':dict(Counter(d['reason'] for d in decisions)),
            'decisions':decisions,'scores':scores,'final_receipts':final_receipts,'metrics':{}}
    for label in ('priced','unpriced'):
        subset=[r for r in scores if ('ask' in r)==(label=='priced')]
        groups=defaultdict(list)
        for r in subset: groups[r['bucket']].append(r)
        report['metrics'][label]={'all':metrics(subset),'by_bucket':{k:metrics(v) for k,v in sorted(groups.items())}}
    with args.output.open('x') as out:
        json.dump(report, out, indent=2, allow_nan=False)
        out.write('\n')
    print(json.dumps({'decision_counts':report['decision_counts'],'metrics':report['metrics']},indent=2))

if __name__ == '__main__': main()
