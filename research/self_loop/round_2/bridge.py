#!/usr/bin/env python3
"""Research-only public GET capture. No account access, orders or shared writes.

entry freezes a fixture cohort, then exact probe identities and own forecasts.
follow reacquires those identities at individually fixed five-minute horizons.
verify checks immutable evidence, without making a network request.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_CEILING
from email.utils import parsedate_to_datetime
import gzip
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import sqlite3
import time
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

import numpy as np
import requests
from scipy.stats import norm

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PT = ZoneInfo('America/Los_Angeles')
BASE = 'https://api.elections.kalshi.com/trade-api/v2'
DAY = '2026-11-03'
PATHS = dict(nba='basketball/nba', nhl='hockey/nhl', nfl='football/nfl', cfb='football/college-football')
PREFIX = dict(nba='KXNBA', nhl='KXNHL', nfl='KXNFL', cfb='KXNCAAF')
FAMILIES = dict(ML='GAME', SPREAD='SPREAD', TOTAL='TOTAL', TEAM_TOTAL='TEAMTOTAL')
ALIASES = [('GS','GSW'), ('NO','NOP'), ('NY','NYK'), ('SA','SAS'), ('WAS','WSH'),
           ('PHO','PHX'), ('UTAH','UTA'), ('BRK','BKN'), ('LA','LAK','LAR'),
           ('SJ','SJS'), ('TB','TBL'), ('NJ','NJD'), ('JAC','JAX'), ('MOH','MOHIO')]
MODEL_FILE = ROOT/'research/self_loop/round_1/model_artifacts.json'
SCORE_FILE = ROOT/'research/self_loop/round_1/input_scores.json.gz'
MODEL_CODE = ROOT/'research/self_loop/round_1/experiment.py'


def now():
    return datetime.now(timezone.utc)


def stamp(s):
    try:
        t = datetime.fromisoformat(s.replace('Z', '+00:00'))
        return t.astimezone(timezone.utc) if t.tzinfo else None
    except (AttributeError, TypeError, ValueError):
        return None


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def save(name, x):
    with (HERE/name).open('x') as f:
        json.dump(x, f, indent=2, allow_nan=False)
        f.write('\n')


def load(name):
    return json.loads((HERE/name).read_text())


def normname(s):
    return re.sub('[^a-z0-9]', '', s.lower())


def aliases(s):
    s = re.sub('[^A-Z0-9]', '', s.upper())
    for g in ALIASES:
        if s in g:
            return set(g)
    return {s}


def fetch(url, stage, label):
    """No retries conceal failures. Every attempt has its own immutable receipt."""
    folder = HERE/'raw'/stage
    folder.mkdir(parents=True, exist_ok=True)
    t0 = now()
    label = re.sub('[^A-Za-z0-9_.-]', '_', label)
    stem = folder/label
    if stem.with_suffix('.receipt.json').exists():
        raise RuntimeError('Refusing to overwrite request receipt: '+label)
    rec = dict(url=url, method='GET', request_start=t0.isoformat(), status=None,
               error=None, response_headers={}, body_path=None, sha256=None)
    data = None
    try:
        response = requests.get(url, timeout=20, allow_redirects=False,
                                headers={'User-Agent':'MBResearchCapture/round2', 'Cache-Control':'no-cache'})
        rec.update(status=response.status_code, response_headers=dict(response.headers))
        body = stem.with_suffix('.body')
        with body.open('xb') as f:
            f.write(response.content)
        rec.update(body_path=str(body.relative_to(HERE)), sha256=sha(body))
        if response.status_code == 200:
            try:
                data = response.json()
            except ValueError:
                rec['error'] = 'invalid_json'
        else:
            rec['error'] = 'http_'+str(response.status_code)
    except requests.RequestException as ex:
        rec['error'] = type(ex).__name__+': '+str(ex)
    rec['received_at'] = now().isoformat()
    rec['elapsed_seconds'] = (stamp(rec['received_at'])-t0).total_seconds()
    try:
        rec['server_clock_minus_receipt_seconds'] = (parsedate_to_datetime(rec['response_headers']['Date'])-stamp(rec['received_at'])).total_seconds()
    except (KeyError, TypeError, ValueError):
        rec['server_clock_minus_receipt_seconds'] = None
    rp = stem.with_suffix('.receipt.json')
    with rp.open('x') as f:
        json.dump(rec, f, indent=2)
        f.write('\n')
    rec['receipt_path'] = str(rp.relative_to(HERE))
    return data, rec


def get_schedules():
    def one(item):
        sport, path = item
        q = dict(dates=DAY.replace('-',''), limit=1000)
        if sport == 'cfb':
            q['groups'] = 80
        return sport, fetch('https://site.api.espn.com/apis/site/v2/sports/'+path+'/scoreboard?'+urlencode(q), 'schedule', sport)
    with ThreadPoolExecutor(max_workers=4) as pool:
        responses = list(pool.map(one, PATHS.items()))
    freeze = now()
    fixtures, excluded, receipts = [], [], {}
    for sport, (body, rec) in responses:
        receipts[sport] = rec
        if body is None:
            continue
        for event in body.get('events', []):
            start = stamp(event.get('date'))
            reason = None
            if not start:
                reason = 'no_scheduled_start'
            elif start.astimezone(PT).date().isoformat() != DAY:
                reason = 'other_PT_date'
            elif event.get('status',{}).get('type',{}).get('state') != 'pre':
                reason = 'not_pregame'
            elif start < freeze+timedelta(minutes=30):
                reason = 'less_than_30_minutes_at_freeze'
            comps = event.get('competitions', [{}])[0].get('competitors', [])
            teams = {x['homeAway']: x['team'] for x in comps if x.get('homeAway') in ('home','away')}
            if set(teams) != {'home','away'}:
                reason = 'ambiguous_teams'
            if reason:
                excluded.append(dict(sport=sport, event_id=event['id'], reason=reason))
                continue
            f = dict(sport=sport, event_id=event['id'], fixture_id=sport+':'+event['id'],
                     date=DAY, start=start.isoformat(), schedule_received=rec['received_at'])
            for side, team in teams.items():
                f[side] = {k: team.get(k) for k in ('id','abbreviation','displayName','location','name')}
            fixtures.append(f)
    save('cohort.json', dict(frozen_at=freeze.isoformat(), fixtures=fixtures, excluded=excluded, receipts=receipts))
    return fixtures, freeze


def price(m, key):
    try:
        v = m.get(key+'_dollars')
        return float(v) if v is not None else float(m[key])/100
    except (KeyError, TypeError, ValueError):
        return None


def paired(m):
    y, n = price(m,'yes_ask'), price(m,'no_ask')
    return y is not None and n is not None and 0 < y < 1 and 0 < n < 1 and y+n >= 1-1e-9


def semantics(m, fixture, family):
    """Strict dated tokens, both team names in rules, oriented native strikes."""
    if m.get('market_type') != 'binary' or m.get('status') not in ('open','active') or m.get('result'):
        return None
    et = m.get('event_ticker','')
    series = PREFIX[fixture['sport']]+FAMILIES[family]
    if et.split('-')[0] != series or not m.get('ticker','').startswith(et+'-'):
        return None
    a, h = aliases(fixture['away']['abbreviation']), aliases(fixture['home']['abbreviation'])
    day = datetime.fromisoformat(fixture['date']).strftime('%y%b%d').upper()
    if et.split('-')[-1] not in {day+aa+hh for aa in a for hh in h}:
        return None
    rp, rs = m.get('rules_primary',''), m.get('rules_secondary','')
    if not rp or not rs:
        return None
    txt = normname(rp)
    if any(not team.get('location') or normname(team['location']) not in txt
           for team in (fixture['home'],fixture['away'])):
        return None
    suffix = m['ticker'].rsplit('-',1)[-1]
    team = re.sub('[0-9].*$', '', suffix)
    orient = 'home' if team in h and team not in a else 'away' if team in a and team not in h else None
    strike = m.get('floor_strike')
    if family == 'ML':
        if m.get('strike_type') != 'structured' or orient is None or 'wins' not in m.get('title','').lower():
            return None
        if normname(fixture[orient]['location']) not in normname(m.get('title','')):
            return None
        return dict(quantity='margin', threshold=0., yes_upper=orient=='home', team_side=orient)
    if m.get('strike_type') != 'greater' or not isinstance(strike,(float,int)) or abs(strike%1-.5)>1e-9:
        return None
    title = m.get('yes_sub_title','').lower()
    if family == 'SPREAD':
        if orient is None or 'wins by over '+str(float(strike)) not in title:
            return None
        if normname(fixture[orient]['location']) not in normname(title):
            return None
        return dict(quantity='margin', threshold=strike if orient=='home' else -strike,
                    yes_upper=orient=='home', team_side=orient)
    if not re.search(r'over\s+'+re.escape(str(float(strike)))+r'\b',title):
        return None
    if family == 'TOTAL':
        return dict(quantity='total', threshold=strike, yes_upper=True, team_side=None)
    if orient is None:
        return None
    if normname(fixture[orient]['location']) not in normname(title):
        return None
    return dict(quantity=orient+'_score', threshold=strike, yes_upper=True, team_side=orient)


def discover():
    def one(item):
        sport, family = item
        series = PREFIX[sport]+FAMILIES[family]
        fee, fee_rec = fetch(BASE+'/series/'+series,'discovery',series+'_fee')
        markets, receipts, cursor = [], [], ''
        for page in range(10):
            query = dict(series_ticker=series,status='open',limit=1000)
            if cursor:
                query['cursor'] = cursor
            body, rec = fetch(BASE+'/markets?'+urlencode(query), 'discovery',series+'_page'+str(page))
            receipts.append(rec)
            if body is None:
                break
            markets.extend(dict(m, _receipt=rec) for m in body.get('markets',[]))
            cursor = body.get('cursor','')
            if not cursor:
                break
        return series, dict(sport=sport,family=family,markets=markets,receipts=receipts,
                            fee=(fee or {}).get('series'),fee_receipt=fee_rec,truncated=bool(cursor))
    with ThreadPoolExecutor(max_workers=4) as pool:
        result = dict(pool.map(one,[(s,f) for s in PATHS for f in FAMILIES]))
    save('discovery.json',result)
    return result


def parse_book(body):
    if not isinstance(body,dict):
        return None
    book = body.get('orderbook_fp')
    mode = 'fixed_point'
    if not isinstance(book,dict):
        book = body.get('orderbook')
        mode = 'legacy'
    if not isinstance(book,dict):
        return None
    levels = {}
    try:
        for side in ('yes','no'):
            raw = book.get(side+'_dollars')
            dollars = raw is not None
            if raw is None:
                raw = book.get(side)
            if not raw:
                return None
            valid = [(float(p) if dollars else float(p)/100,float(q)) for p,q in raw]
            if any(not np.isfinite(p+q) or not 0 < p < 1 or q <= 0 for p,q in valid):
                return None
            levels[side] = max(valid,key=lambda x:x[0])
    except (ValueError,TypeError):
        return None
    yb, ys = levels['yes']
    nb, ns = levels['no']
    if yb+nb>1+1e-9:
        return None
    return dict(yes_bid=yb,no_bid=nb,yes_ask=round(1-nb,8),no_ask=round(1-yb,8),
                yes_ask_size=ns,no_ask_size=ys,yes_bid_size=ys,no_bid_size=ns,source=mode)


def make_forecaster():
    spec = importlib.util.spec_from_file_location('round1_g01',MODEL_CODE)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    with gzip.open(SCORE_FILE,'rt') as f:
        scores=json.load(f)
    arts=json.loads(MODEL_FILE.read_text())
    histories={sp:mod.all_histories(scores[sp],sp) for sp in PATHS}
    def forecast(f,sem):
        sport=f['sport']
        art=arts[sport]
        def key(side):
            t=f[side]
            return t['id'] if sport=='cfb' else t['displayName'] if sport=='nba' else mod.canonical_team(t['abbreviation'],sport)
        home,away=key('home'),key('away')
        if any(t not in histories[sport] for t in (home,away)):
            return None
        x,cutoff=mod.features(histories[sport],sport,f['date'],2026,home,away)
        if max(cutoff,art['residual_cutoff'],art['train_cutoff'])>=f['date']:
            raise RuntimeError('Future forecast inputs')
        mu=np.array(art['coef'])@((np.array(x)-art['feature_mean'])/art['feature_scale'])+art['intercept']
        quantity=sem['quantity']
        if quantity in ('margin','total'):
            center=float(mu[0]-mu[1] if quantity=='margin' else mu.sum())
            sd=art['residual_sd'][quantity]
            p=mod.tail(center,sd,sem['threshold'])
        else:
            j=0 if quantity=='home_score' else 1
            center=float(mu[j]);sd=float(np.sqrt(art['residual_covariance'][j][j]))
            p=float(norm.sf((sem['threshold']-center)/sd))
        if not sem['yes_upper']:
            p=1-p
        return dict(policy='G01-frozen-research-only',generated_at=now().isoformat(),features_asof=cutoff,
                    train_cutoff=art['train_cutoff'],residual_cutoff=art['residual_cutoff'],
                    home_key=home,away_key=away,features=x,home_mean=float(mu[0]),away_mean=float(mu[1]),
                    yes_p=p,no_p=1-p,center=center,sd=sd,model_artifact_sha256=sha(MODEL_FILE),
                    scores_sha256=sha(SCORE_FILE),validated=False,
                    team_total_unvalidated_extension=quantity.endswith('_score'),
                    moneyline_tie_handling='original_G01_condition_on_no_push' if sem['threshold']==0 and quantity=='margin' else None)
    return forecast


def fee_cost(ask,fee):
    if not fee or fee.get('fee_type')!='quadratic' or not isinstance(fee.get('fee_multiplier'),(int,float)) or fee['fee_multiplier']<0:
        return None
    p=Decimal(str(ask));m=Decimal(str(fee['fee_multiplier']))
    return float(((p+Decimal('.07')*m*p*(1-p))/Decimal('.0001')).to_integral_value(rounding=ROUND_CEILING)*Decimal('.0001'))


def complete_reasons(row):
    reasons=[]
    if not row.get('ticker'):
        return ['no_verified_matching_market']
    if not row.get('semantics'):
        reasons.append('unverified_semantics')
    if row.get('forecast') is None:
        reasons.append('no_exact_prior_team_forecast')
    b=row.get('book')
    if b is None:
        reasons.append('no_valid_two_sided_book')
    elif min(b['yes_ask_size'],b['no_ask_size'])<1:
        reasons.append('less_than_one_contract_depth')
    elif fee_cost(b['yes_ask'],row.get('fee')) is None:
        reasons.append('unsupported_or_missing_series_fee')
    br=row.get('book_receipt')
    mr=row.get('metadata_receipt')
    if br is None or mr is None:
        reasons.append('missing_request_receipt')
    else:
        age=(stamp(br['received_at'])-stamp(mr['received_at'])).total_seconds()
        if not 0<=age<=120:
            reasons.append('metadata_book_span_over_120s_or_reversed')
        if stamp(br['received_at'])>=stamp(row['fixture']['start']):
            reasons.append('not_prestart')
    return reasons


def passive(fixtures,cutoff):
    c=sqlite3.connect(f'file:{ROOT}/data/snapshots.db?mode=ro',uri=True)
    c.row_factory=sqlite3.Row
    rows=[]
    for r in c.execute("SELECT id,league,market,ticker,kalshi_event,raw_json,fetched_at FROM kalshi_ladder_snapshot WHERE fetched_at>=? AND fetched_at<=? AND market IN ('ML','SPREAD','TOTAL','TEAM_TOTAL')",((cutoff-timedelta(minutes=15)).isoformat(),cutoff.isoformat())):
        r=dict(r)
        try:m=json.loads(r['raw_json'])
        except (ValueError,TypeError):continue
        for f in fixtures:
            if f['sport']!=r['league']:
                continue
            sem=semantics(m,f,r['market'])
            if sem is not None and paired(m):
                rows.append(dict(fixture_id=f['fixture_id'],family=r['market'],ticker=r['ticker'],
                    id=r['id'],captured_at=r['fetched_at'],fresh_paired_quote=True,
                    original_own_forecast=False,full_book_response=False,series_fee_response=False,
                    evidence_complete=False))
    c.close()
    save('passive_baseline.json',dict(cutoff=cutoff.isoformat(),rows=rows,
        limitation='Only snapshots ladder source; no claim of exchange-wide or all-recorder-source coverage. Existing summaries do not contain a full book and original G01 issuance.'))


def entry():
    if (HERE/'entry_lock.json').exists():
        raise RuntimeError('Entry already sealed; do not re-run the trial')
    fixtures,cutoff=get_schedules()
    print('Frozen fixtures:',len(fixtures),flush=True)
    passive(fixtures,cutoff)
    forecast=make_forecaster()
    discovery=discover()
    slots=[]
    for f in fixtures:
        for family in FAMILIES:
            d=discovery[PREFIX[f['sport']]+FAMILIES[family]]
            candidates=[]
            for m in d['markets']:
                sem=semantics(m,f,family)
                unique=sum(semantics(m,ff,family) is not None for ff in fixtures if ff['sport']==f['sport'])==1 if sem is not None else False
                if sem is not None and paired(m) and unique:
                    y,n=price(m,'yes_ask'),price(m,'no_ask')
                    candidates.append((abs(y/(y+n)-.5),m['ticker'],m,sem))
            row=dict(fixture=f,family=family,slot_id=f['fixture_id']+':'+family,ticker=None,
                     matching_candidates=len(candidates),fee=d['fee'],fee_receipt=d['fee_receipt'])
            if candidates:
                _,ticker,m,sem=min(candidates,key=lambda z:(z[0],z[1]))
                row.update(ticker=ticker,market=m,semantics=sem,metadata_receipt=m['_receipt'],forecast=forecast(f,sem))
            slots.append(row)
    def probe(row):
        if row['ticker']:
            body,rec=fetch(BASE+'/markets/'+row['ticker']+'/orderbook?depth=100','entry',row['ticker'])
            row.update(book=parse_book(body),book_receipt=rec,
                       follow_target=(stamp(rec['received_at'])+timedelta(seconds=300)).isoformat())
        row['reasons']=complete_reasons(row)
        row['complete']=not row['reasons']
        return row
    with ThreadPoolExecutor(max_workers=4) as pool:
        slots=list(pool.map(probe,slots))
    save('entry.json',slots)
    names=['PROMPT.md','bridge.py','cohort.json','passive_baseline.json','discovery.json','entry.json']
    paths=[HERE/n for n in names]+sorted((HERE/'raw').rglob('*'))
    hashes={str(p.relative_to(HERE)):sha(p) for p in paths if p.is_file()}
    external={str(p.relative_to(ROOT)):sha(p) for p in (MODEL_FILE,SCORE_FILE,MODEL_CODE)}
    save('entry_lock.json',dict(sealed_at=now().isoformat(),hashes=hashes,external_hashes=external,
                              follow_horizon_seconds=300,window_seconds=120))
    print(json.dumps(dict(slots=len(slots),tickers=sum(bool(r['ticker']) for r in slots),
                          complete=sum(r['complete'] for r in slots),
                          targets=[r['follow_target'] for r in slots if r.get('follow_target')][:2])),flush=True)


def verify():
    lock=load('entry_lock.json')
    for name,digest in lock['hashes'].items():
        if sha(HERE/name)!=digest:
            raise RuntimeError('Changed sealed entry artifact: '+name)
    for name,digest in lock['external_hashes'].items():
        if sha(ROOT/name)!=digest:
            raise RuntimeError('Changed model/input: '+name)
    return True


def follow():
    verify()
    if (HERE/'follow.json').exists():
        raise RuntimeError('Follow-up already recorded; cannot rerun')
    rows=load('entry.json')
    def probe(row):
        if not row['ticker']:
            return dict(slot_id=row['slot_id'],ticker=None,complete=False,reasons=['no_entry_ticker'])
        target=stamp(row['follow_target'])
        while now()<target:
            time.sleep(min(10,max(.01,(target-now()).total_seconds())))
        # Identity and book requests are contemporaneous but are not atomic.
        m,mr=fetch(BASE+'/markets/'+row['ticker'],'follow',row['ticker']+'_market')
        b,br=fetch(BASE+'/markets/'+row['ticker']+'/orderbook?depth=100','follow',row['ticker']+'_book')
        market=(m or {}).get('market')
        new=dict(row,market=market,metadata_receipt=mr,book_receipt=br,book=parse_book(b))
        reasons=complete_reasons(new)
        dt=(stamp(br['received_at'])-target).total_seconds()
        if not 0<=dt<=120 or stamp(mr['request_start'])<target:
            reasons.append('missed_follow_window')
        if market is None or any(market.get(k)!=row['market'].get(k) for k in ('ticker','event_ticker','floor_strike','strike_type','market_type','rules_primary','rules_secondary')):
            reasons.append('identity_or_rules_changed')
        elif semantics(market,row['fixture'],row['family'])!=row['semantics']:
            reasons.append('semantics_changed')
        return dict(slot_id=row['slot_id'],ticker=row['ticker'],market=market,
                    book=new['book'],metadata_receipt=mr,book_receipt=br,
                    seconds_after_target=dt,reasons=reasons,complete=not reasons)
    with ThreadPoolExecutor(max_workers=4) as pool:
        result=list(pool.map(probe,rows))
    save('follow.json',result)
    paths=[HERE/'follow.json']+sorted((HERE/'raw'/'follow').rglob('*'))
    save('follow_lock.json',dict(sealed_at=now().isoformat(),entry_lock_sha256=sha(HERE/'entry_lock.json'),
                               hashes={str(p.relative_to(HERE)):sha(p) for p in paths if p.is_file()}))
    print('Follow-up recorded:',sum(r['complete'] for r in result),'complete probes',flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('stage',choices=['entry','follow','verify'])
    args=p.parse_args()
    {'entry':entry,'follow':follow,'verify':verify}[args.stage]()
