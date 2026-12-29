"""Reproducible read-only capture audit and fixed chronological trigger tests.

python3 research/coinflip/analyze.py --refresh-settlements
Public GET only. Source stores are never changed. Artifacts stay in this folder.
"""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timedelta
import gzip
import json
import math
from pathlib import Path
import random
import re
import statistics
import unicodedata
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import urlencode

from common import ROOT, HERE, API, day, epoch, fee, fdr, load, public_get, ro, save, sha, stamp, wilson

TRIGGERS = ['all_coinflip', 'injury_out_60m', 'lineup_60m', 'star_out_60m',
            'teammate_out_60m', 'scheduled_first_10m', 'stale_update_10m',
            'small_ask_size', 'first_capture_pregame', 'back_to_back',
            'nhl', 'cbb', 'cfb', 'model_ge85', 'model_ge90']


def norm(s):
    return ''.join(c for c in unicodedata.normalize('NFKD', str(s or '')).casefold() if c.isalnum())


def settlement(m):
    if m.get('status') not in ('settled', 'finalized'):
        return None
    v = m.get('settlement_value_dollars')
    if v not in (None, ''):
        try:
            v = float(v)
            return int(v) if v in (0., 1.) else None
        except (ValueError, TypeError):
            return None
    return {'yes': 1, 'no': 0}.get(m.get('result'))


def compact(m):
    return {k: m.get(k) for k in ['ticker','status','result','settlement_value_dollars',
            'settlement_ts','close_time','floor_strike','strike_type','rules_primary','rules_secondary']}


def extract():
    master, snap, games = [ro(ROOT/'data'/p) for p in ['master.db','snapshots.db','game_lines.db']]
    events = {str(r['event_id']):dict(r) for r in master.execute('SELECT * FROM events')}
    forecasts = [dict(r) for r in master.execute('SELECT * FROM forecasts')]
    news = [dict(r) for r in snap.execute('SELECT * FROM news_event')]
    # Snapshot high-water IDs make a growing recorder reproducible.
    high = {t:snap.execute('SELECT max(id) FROM '+t).fetchone()[0] for t in
            ['kalshi_ladder_snapshot','line_snapshot','news_event','news_lag']}
    save(HERE/'source_inventory.json', dict(generated_at=stamp(), high_water=high,
        databases={p:dict(bytes=(ROOT/'data'/p).stat().st_size,access='mode=ro; query_only')
                   for p in ['master.db','snapshots.db','game_lines.db']},
        events=len(events), forecasts=len(forecasts), news_events=len(news),
        game_line_groups=[dict(r) for r in games.execute('''SELECT sport,market,is_open,is_close,
             price_assumed,closing_status,count(*) n FROM game_lines GROUP BY 1,2,3,4,5,6''')],
        news_groups=[dict(r) for r in snap.execute('''SELECT sport,kind,new_status,count(*) n
             FROM news_event WHERE id<=? GROUP BY 1,2,3''',(high['news_event'],))],
        lag_groups=[dict(r) for r in snap.execute('''SELECT book,count(*) n,sum(first_move_at IS NOT NULL) moved
             FROM news_lag WHERE id<=? GROUP BY book''',(high['news_lag'],))]))
    save(HERE/'context.json.gz',dict(events=events,forecasts=forecasts,news=news))
    out = HERE/'quotes.jsonl.gz'
    first, count, last_band, band_tickers = {}, Counter(), set(), set()
    print('extracting native quote history', flush=True)
    with gzip.open(out,'wt') as f:
        q = '''SELECT id,league,event_id,start_utc,series,ticker,kalshi_event,market,player,line,threshold,
          yes_bid,yes_ask,yes_ask_size,last_price,fetched_at,
          CASE WHEN yes_ask BETWEEN .35 AND .65 THEN json_extract(raw_json,'$.updated_time') END updated_time,
          CASE WHEN yes_ask BETWEEN .35 AND .65 THEN json_extract(raw_json,'$.volume_fp') END volume,
          CASE WHEN yes_ask BETWEEN .35 AND .65 THEN json_extract(raw_json,'$.status') END status
          FROM kalshi_ladder_snapshot WHERE id<=? ORDER BY id'''
        for row in snap.execute(q,(high['kalshi_ladder_snapshot'],)):
            r=dict(row);count[r['league']]+=1
            first.setdefault(r['ticker'], r['fetched_at'])
            if r['last_price'] is not None and .35<=r['last_price']<=.65:
                last_band.add(r['ticker'])
            if r['yes_ask'] is None or not .35<=r['yes_ask']<=.65:
                continue
            band_tickers.add(r['ticker'])
            r['first_capture']=first[r['ticker']]
            f.write(json.dumps(r)+'\n')
    save(HERE/'extraction.json',dict(rows_by_league=dict(count),native_coinflip_contracts=len(band_tickers),
        last_trade_band_contracts=len(last_band),last_trade_only_contracts=len(last_band-band_tickers),
        extracted_at=stamp(),quote_file_sha256=sha(out)))
    # Reuse public final outcomes, not a chosen-ticket win-rate sample.
    cached={}
    for r in snap.execute("SELECT body FROM kalshi_alt_cache WHERE key LIKE 'settlement:%'"):
        try:
            d=json.loads(r[0]);m=d.get('market',d)
            if m.get('ticker'):cached[m['ticker']]=compact(m)
        except (ValueError,TypeError):pass
    prior=ROOT/'research/codex_scale_plan_2026-11-04/settlements.json.gz'
    if prior.exists():
        for t,m in load(prior).get('markets',{}).items():
            if t not in cached or settlement(cached[t]) is None:cached[t]=compact(m)
    save(HERE/'seed_settlements.json.gz',cached)
    # Full master game-line ask history; finals-only proxies, no invented tickers.
    print('extracting master game-line asks',flush=True)
    with gzip.open(HERE/'master_game_quotes.jsonl.gz','wt') as f:
        q='''SELECT id,event_id,league,market,selection,line,ask,spread,volume,fetched_at,pregame,receipt_id
             FROM quotes WHERE book='Kalshi' AND market IN ('ML','SPREAD','TOTAL','TEAM_TOTAL')
             AND ask BETWEEN .35 AND .65 ORDER BY id'''
        for r in master.execute(q):f.write(json.dumps(dict(r))+'\n')
    for c in (master,snap,games):c.close()


def refresh():
    tickers=set()
    with gzip.open(HERE/'quotes.jsonl.gz','rt') as f:
        for s in f:tickers.add(json.loads(s)['ticker'])
    for path in [HERE/'live_capture_rows.json.gz',HERE/'last_trade_rows.json.gz']:
        if path.exists():
            for row in load(path):tickers.add(row['ticker'])
    evidence=load(HERE/'settlements.json.gz') if (HERE/'settlements.json.gz').exists() else dict(markets=load(HERE/'seed_settlements.json.gz'),requests=[])
    # Refetch unresolved/missing only. Keep original request provenance.
    needed=sorted(t for t in tickers if settlement(evidence['markets'].get(t,{})) is None)
    batches=[needed[i:i+75] for i in range(0,len(needed),75)]
    errors=[]
    def fetch(batch):
        url=API+'/markets?'+urlencode(dict(tickers=','.join(batch),limit=100))
        try:
            data,receipt=public_get(url)
            return data,receipt,None
        except Exception as e:return {},None,dict(first_ticker=batch[0],error=str(e))
    with ThreadPoolExecutor(max_workers=4) as pool:
        for i,task in enumerate(as_completed([pool.submit(fetch,b) for b in batches]),1):
            data,receipt,error=task.result()
            if receipt:evidence['requests'].append(receipt)
            if error:errors.append(error)
            for m in data.get('markets',[]):evidence['markets'][m['ticker']]=compact(m)
            if i%20==0:print('settlement batches',i,len(batches),flush=True)
    evidence.update(fetched_at=stamp(),errors=errors,requested_contracts=len(tickers),
                    missing=sorted(tickers-set(evidence['markets'])))
    save(HERE/'settlements.json.gz',evidence)


def context():
    c=load(HERE/'context.json.gz');events=c['events'];fs=defaultdict(list);ns=defaultdict(list)
    for f in c['forecasts']:
        t=epoch(f['locked_at']);start=epoch(f['start_utc'])
        if t is None or start is None or t>=start:continue
        fs[(str(f['event_id']),norm(f['player']),'PROP:'+f['market'],f['line'])].append(f)
    for values in fs.values():values.sort(key=lambda r:(r['locked_at'],'v2' in r['model']))
    for n in c['news']:
        if n.get('event_id'):ns[str(n['event_id'])].append(n)
    # Star designation uses forecasts locked before earlier games only, computed
    # once per news event rather than re-examining outcomes/forecasts per quote.
    prior_points=defaultdict(list)
    for f in c['forecasts']:
        if f['league']=='nba' and f['market']=='player_points' and f.get('mean') is not None:
            a,b=epoch(f['locked_at']),epoch(f['start_utc'])
            if a is not None and b is not None and a<b:prior_points[norm(f['player'])].append(f)
    c['_star_news']=set()
    for n in c['news']:
        t=epoch(n['first_seen_at'])
        prior=[f for f in prior_points[norm(n['player'])] if t is not None and epoch(f['start_utc'])<t]
        if prior and max(prior,key=lambda x:x['locked_at'])['mean']>=20:c['_star_news'].add(n['id'])
    previous={}
    history=defaultdict(set)
    for e in events.values():
        d=day(e['start_utc'])
        for team in (e['home'],e['away']):history[(e['league'],team)].add(d)
    for eid,e in events.items():
        d=day(e['start_utc'])
        prior=(datetime.fromisoformat(d)-timedelta(days=1)).date().isoformat() if d else None
        previous[eid]=any(prior in history[(e['league'],team)] for team in (e['home'],e['away']))
    return c,fs,ns,previous


def annotate(r,c,fs,ns,previous):
    eid=str(r['event_id']);e=c['events'].get(eid,{})
    t=epoch(r['fetched_at']);start=epoch(r.get('start_utc') or e.get('start_utc'))
    if t is None or start is None:return None
    date=day(r.get('start_utc') or e.get('start_utc'))
    if date is None or not '2026-10-21'<=date<='2026-11-04':return None
    recent=[n for n in ns.get(eid,[]) if epoch(n['first_seen_at']) is not None and 0<=t-epoch(n['first_seen_at'])<=3600]
    outs=[n for n in recent if n['kind']=='injury_status' and n['new_status']=='out']
    stars=[n for n in outs if n['id'] in c['_star_news']]
    ticker=r['ticker'];code=ticker.split('-')[-2] if '-' in ticker else ''
    team_code=re.match(r'[A-Z]+',ticker.split('-')[-2] if ticker.count('-')>=3 else '')
    # Prop token is the penultimate piece: TEAM + player initials/name + jersey.
    prop_token=ticker.split('-')[-2] if ticker.count('-')>=3 else ''
    team=next((e.get(side) for side in ('home','away') if e.get(side+'_abbr') and prop_token.startswith(e[side+'_abbr'])),None)
    same_out=[n for n in outs if team and norm(n['team'])==norm(team) and norm(n['player'])!=norm(r.get('player'))]
    matches=[f for f in fs.get((eid,norm(r.get('player')),r['market'],r.get('line')),[]) if epoch(f['locked_at'])<=t]
    model=max(matches,key=lambda x:(x['locked_at'],'v2' in x['model'])) if matches else None
    p=model['prob'] if model else None
    tags=['all_coinflip']
    for tag,yes in [('injury_out_60m',bool(outs)),('lineup_60m',any(n['kind']=='lineup_confirmed' for n in recent)),
        ('star_out_60m',bool(stars)),('teammate_out_60m',bool(same_out)),('scheduled_first_10m',0<=t-start<=600),
        ('stale_update_10m',epoch(r.get('updated_time')) is not None and t-epoch(r['updated_time'])>=600),
        ('small_ask_size',r.get('yes_ask_size') is not None and 0<r['yes_ask_size']<=5),
        ('first_capture_pregame',r.get('first_capture')==r['fetched_at'] and t<start),
        ('back_to_back',previous.get(eid,False)),('nhl',r['league']=='nhl'),('cbb',r['league']=='cbb'),
        ('cfb',r['league']=='cfb'),('model_ge85',p is not None and p>=.85),('model_ge90',p is not None and p>=.90)]:
        if yes:tags.append(tag)
    return dict(r,date=date,tags=tags,model_p=p,model_id=model['id'] if model else None,
                model_version=model['model'] if model else None,game=eid,team=team,
                pregame=t<start,fill_verified=False)


def cluster_ci(rows):
    grouped=defaultdict(list)
    for r in rows:grouped[r['game']].append(r['y'])
    values=list(grouped.values())
    if not values:return [None,None]
    rng=random.Random(41047);draws=[]
    for _ in range(1000):
        sample=[values[rng.randrange(len(values))] for _ in values]
        draws.append(sum(map(sum,sample))/sum(map(len,sample)))
    draws.sort();return [draws[24],draws[974]]


def summary(rows,nights):
    graded=[r for r in rows if r.get('y') in (0,1)]
    n=len(graded);w=sum(r['y'] for r in graded)
    reps={}
    for r in sorted(rows,key=lambda r:(r['ticker'],r['fetched_at'])):reps.setdefault(r['game'],r)
    independent=[r for r in reps.values() if r.get('y') in (0,1)]
    gn=len(independent);gw=sum(r['y'] for r in independent)
    from scipy.stats import binomtest
    economics={}
    for slip in [0.,.02,.05]:
        cost=[min(.99,r['yes_ask']+slip)+fee(min(.99,r['yes_ask']+slip)) for r in graded]
        debit=sum(cost)
        economics[str(slip)]=dict(contracts=n,outlay=debit,pnl=w-debit,roi=(w/debit-1) if debit else None,
                                  label='hypothetical one-contract taker fills, not realized ROI')
    return dict(selected=len(rows),settled_binary=n,unresolved_scalar_or_missing=len(rows)-n,wins=w,
        hit_rate=w/n if n else None,wilson95=wilson(w,n),game_cluster_bootstrap95=cluster_ci(graded),
        distinct_games=len(reps),representative_games_n=gn,representative_games_wins=gw,
        representative_games_rate=gw/gn if gn else None,representative_games_wilson95=wilson(gw,gn),
        p85=binomtest(gw,gn,.85,alternative='greater').pvalue if gn else 1.,
        p65=binomtest(gw,gn,.65,alternative='greater').pvalue if gn else 1.,
        median_ask=statistics.median([r['yes_ask'] for r in rows]) if rows else None,
        mean_model_p=statistics.mean([r['model_p'] for r in rows if r.get('model_p') is not None]) if any(r.get('model_p') is not None for r in rows) else None,
        nights=nights,contracts_per_captured_night=len(rows)/nights if nights else None,
        games_per_captured_night=len(reps)/nights if nights else None,
        displayed_size_ge1=sum((r.get('yes_ask_size') or 0)>=1 for r in rows),economics=economics)


def capture_audit(markets):
    paths=sorted(p for p in (ROOT/'research/live_snipe').rglob('*.json') if p.is_file())
    manifest=[];rows=[]
    def legs(d):
        if isinstance(d,list):return [r for r in d if isinstance(r,dict)]
        if isinstance(d,dict):
            for k in ['legs','candidates','markets']:
                if isinstance(d.get(k),list):return [r for r in d[k] if isinstance(r,dict)]
        return []
    for path in paths:
        try:d=json.loads(path.read_text())
        except (ValueError,OSError):continue
        values=legs(d)
        manifest.append(dict(path=str(path.relative_to(ROOT)),sha256=sha(path),rows=len(values)))
        for r in values:
            ticker=r.get('ticker',r.get('kalshi_ticker',r.get('market_ticker')))
            if not ticker:continue
            price=r.get('ask_now',r.get('price',r.get('ask',r.get('yes_ask'))))
            p=r.get('p',r.get('model_prob',r.get('p_model')))
            try:price=float(price);p=float(p) if p is not None else None
            except (ValueError,TypeError):continue
            if .35<=price<=.65:
                rows.append(dict(ticker=ticker,price=price,p=p,source=str(path.relative_to(ROOT)),
                                 quote_at=r.get('quote_ts',r.get('quote_at',r.get('fetched_at'))),
                                 state_at=r.get('state_ts',r.get('state_at')),y=settlement(markets.get(ticker,{}))))
    unique={}
    for r in rows:unique.setdefault(r['ticker'],r)
    high=[r for r in unique.values() if r['p'] is not None and r['p']>=.85]
    graded=[r for r in high if r['y'] is not None]
    result=dict(files=len(manifest),coinflip_appearances=len(rows),coinflip_unique_contracts=len(unique),
        high_model_unique=len(high),high_model_graded=len(graded),high_model_wins=sum(r['y'] for r in graded),
        high_model_wilson95=wilson(sum(r['y'] for r in graded),len(graded)),
        explicit_quote_and_state_time=sum(r['quote_at'] is not None and r['state_at'] is not None for r in high),
        limitation='Chosen/candidate captures are selection-biased; mtime is never a quote timestamp. Not OOS evidence.')
    save(HERE/'live_capture_manifest.json',manifest);save(HERE/'live_capture_rows.json.gz',rows)
    return result


def evaluate():
    c,fs,ns,previous=context()
    evidence=load(HERE/'settlements.json.gz') if (HERE/'settlements.json.gz').exists() else dict(markets=load(HERE/'seed_settlements.json.gz'))
    markets=evidence['markets'];selected={};quote_counts=Counter();night_set=set()
    print('annotating coinflip entries',flush=True)
    with gzip.open(HERE/'quotes.jsonl.gz','rt') as f:
        for i,s in enumerate(f):
            r=annotate(json.loads(s),c,fs,ns,previous)
            if r is None:continue
            quote_counts[r['league']]+=1;night_set.add(r['date'])
            for tag in r['tags']:
                key=(tag,r['ticker'])
                if key not in selected or r['fetched_at']<selected[key]['fetched_at']:selected[key]=r
    for r in selected.values():r['y']=settlement(markets.get(r['ticker'],{}))
    rows=[dict(r,trigger=tag) for (tag,ticker),r in selected.items()]
    with gzip.open(HERE/'entries.jsonl.gz','wt') as f:
        for r in rows:f.write(json.dumps(r)+'\n')
    results=[]
    for split in ['discovery','holdout']:
        nights=len([d for d in night_set if (d<'2026-10-29')==(split=='discovery')])
        for tag in TRIGGERS:
            rr=[r for r in rows if r['trigger']==tag and (r['date']<'2026-10-29')==(split=='discovery')]
            results.append(dict(split=split,trigger=tag,**summary(rr,nights)))
    hold=[r for r in results if r['split']=='holdout']
    for null in ['85','65']:
        for dependent,label in [(False,'bh'),(True,'by')]:
            qs=fdr([r['p'+null] for r in hold],dependent)
            for r,q in zip(hold,qs):r[label+'_q'+null]=q
    # No exact state/quote pair gate can be established by these coarse cohorts.
    policy=dict(marker='coinflip_round_1',generated_at=stamp(),minimum_probability=.85,
                certified_triggers=[],status='forward evidence required',
                reason='Broad historical trigger cohorts do not certify a synchronized exact-contract model edge.',
                tests=hold)
    save(HERE/'policy.json',policy)
    print('auditing master game-line proxies',flush=True)
    proxies={}
    with gzip.open(HERE/'master_game_quotes.jsonl.gz','rt') as f:
        for s in f:
            q=json.loads(s);e=c['events'].get(str(q['event_id']),{})
            q.update(ticker='master:'+':'.join(str(q[k]) for k in ['event_id','market','selection','line']),yes_ask=q['ask'],player='',start_utc=e.get('start_utc'))
            r=annotate(q,c,fs,ns,previous)
            if r is None:continue
            h,a=e.get('home_score'),e.get('away_score');y=None
            if e.get('completed') and h is not None and a is not None:
                if r['market'] in ('ML','SPREAD') and r['selection'] in ('home','away'):
                    value=(h-a)*(1 if r['selection']=='home' else -1)+(float(r['line'] or 0) if r['market']=='SPREAD' else 0)
                    if value!=0:y=int(value>0)
                elif r['market']=='TOTAL' and r['selection'] in ('over','under'):
                    value=(h+a-float(r['line']))*(1 if r['selection']=='over' else -1)
                    if value!=0:y=int(value>0)
            r.update(y=y,native_ticker=False,grade_basis='stored_finals_proxy_unverified_contract_mapping')
            for tag in r['tags']:proxies.setdefault((tag,r['ticker']),r)
    proxy_results=[]
    for tag in TRIGGERS:
        rr=[r for (t,k),r in proxies.items() if t==tag and r['date']>='2026-10-29']
        proxy_results.append(dict(trigger=tag,**summary(rr,len([d for d in night_set if d>='2026-10-29']))))
    save(HERE/'master_game_proxy_results.json',proxy_results)
    capture=capture_audit(markets)
    save(HERE/'results.json',dict(marker='coinflip_round_1',generated_at=stamp(),native_results=results,
        native_quote_counts=dict(quote_counts),captured_nights=sorted(night_set),live_captures=capture,
        certified_triggers=[],settlements_available=len(markets),
        temporal_holdout_is_pristine=False,source_quote_sha256=sha(HERE/'quotes.jsonl.gz')))
    print(json.dumps(dict(results=str(HERE/'results.json'),capture=capture)),flush=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--refresh-settlements',action='store_true')
    p.add_argument('--reuse-extract',action='store_true')
    p.add_argument('--extract-only',action='store_true')
    args=p.parse_args()
    if not args.reuse_extract:extract()
    if args.extract_only:return
    if args.refresh_settlements:refresh()
    evaluate()


if __name__=='__main__':main()
