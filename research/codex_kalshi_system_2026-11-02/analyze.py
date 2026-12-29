#!/usr/bin/env python3
"""Reproducible local-only audit. Writes exclusively beside this file.

Forecasts are chronological retrospective OOS, not a new blind policy test.
Never infer execution from a recorded ask, a touch, or a product of leg prices.
"""
from bisect import bisect_right
from collections import Counter, defaultdict
from datetime import timedelta
import csv
import hashlib
import json
import math
from pathlib import Path
import sys
from zoneinfo import ZoneInfo
import numpy as np

from common import HERE, ROOT, FIX, connect, stamp, number, read_rows, save, write_rows, fee, cost, select
sys.path.insert(0, str(ROOT))
from models.nba_hierarchical import load_games, MARKETS
from models.harness import norm_name

PT = ZoneInfo('America/Los_Angeles')
SEED = 20261102


def digest(p):
    h = hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda: f.read(1024*1024), b''):
            h.update(b)
    return h.hexdigest()


def interval(rows, numerator, denominator, draws=4000):
    grouped = defaultdict(lambda: [0., 0.])
    for r in rows:
        grouped[r['slate']][0] += numerator(r)
        grouped[r['slate']][1] += denominator(r)
    if len(grouped) < 2:
        return None
    a = np.array(list(grouped.values()))
    ix = np.random.default_rng(SEED).integers(0, len(a), (draws, len(a)))
    b = a[ix].sum(1)
    v = b[:, 0]/np.maximum(b[:, 1], 1e-12)
    return [float(x) for x in np.quantile(v, [.025, .975])]


def summary(rows):
    resolved = [r for r in rows if r.get('y') in (0, 1)]
    out = dict(n_selected=len(rows), resolved=len(resolved), unresolved=len(rows)-len(resolved),
               nights=len({r['slate'] for r in resolved}))
    if rows:
        total=sum(r['cost'] for r in rows)
        known=sum(r['y'] for r in resolved)
        out['all_selected_roi_missing_outcome_bounds']=[known/total-1,(known+len(rows)-len(resolved))/total-1]
    if not resolved:
        return out
    s = sum(r['cost'] for r in resolved)
    pnl = sum(r['y']-r['cost'] for r in resolved)
    p = np.clip([r['model_p'] for r in resolved], 1e-8, 1-1e-8)
    y = np.array([r['y'] for r in resolved])
    out.update(outlay=s, pnl=pnl, roi=pnl/s, expected_roi=sum(r['model_p']-r['cost'] for r in resolved)/s,
               roi_date_cluster_95=interval(resolved, lambda r:r['y']-r['cost'], lambda r:r['cost']),
               wins=int(y.sum()), hit_rate=float(y.mean()), mean_p=float(p.mean()),
               brier=float(np.mean((p-y)**2)), logloss=float(np.mean(-y*np.log(p)-(1-y)*np.log1p(-p))))
    closes = [r for r in resolved if r.get('close_nv') is not None]
    out['clv_n'] = len(closes)
    if closes:
        out.update(mean_close_value=float(np.mean([r['close_nv']-r['cost'] for r in closes])),
                   close_value_date_cluster_95=interval(closes,lambda r:r['close_nv']-r['cost'],lambda r:1),
                   mean_market_move=float(np.mean([r['close_nv']-r['market_no_vig'] for r in closes])))
    return out


def inventory():
    inv = {}
    for db, tables in [('snapshots', ['kalshi_ladder_snapshot','line_snapshot']),
                       ('master', ['quotes','pick_log']), ('game_lines', ['game_lines'])]:
        c = connect(db); c.execute('BEGIN')
        for t in tables:
            where = " WHERE book='Kalshi'" if t == 'quotes' else " WHERE venue='Kalshi'" if t == 'pick_log' else ''
            lg = 'sport' if db == 'game_lines' else 'league'
            time = 'shown_at' if t == 'pick_log' else 'fetched_at'
            inv[db+':'+t] = [dict(r) for r in c.execute(f'SELECT {lg},count(*) n,min({time}) first,max({time}) last FROM {t}{where} GROUP BY {lg}')]
        c.close()
    c = connect('master')
    inv['logged_Kalshi_probabilities'] = [dict(r) for r in c.execute("SELECT league,market,count(*) n,sum(model_prob is not null) model_n,sum(cal_p is not null) calibrated_n,sum(result in ('win','loss')) binary_graded_n FROM pick_log WHERE venue='Kalshi' GROUP BY league,market")]
    c.close()
    c = connect('game_lines')
    inv['game_line_sources'] = [dict(r) for r in c.execute('SELECT sport,book_or_source,market,count(*) n FROM game_lines GROUP BY sport,book_or_source,market')]
    inv['game_lines_Kalshi_rows'] = c.execute("SELECT count(*) FROM game_lines WHERE lower(book_or_source) like '%kalshi%'").fetchone()[0]
    c.close()
    # Audit file coverage without importing any operational code. Content hashes
    # include every protected real-bet file and every live-snipe file.
    files = []
    for folder in ['data/real_bets','data/live_snipe']:
        for p in sorted((ROOT/folder).rglob('*')):
            if p.is_file() and not p.name.endswith(('-wal','-shm')):
                files.append(dict(path=str(p.relative_to(ROOT)), bytes=p.stat().st_size, sha256=digest(p)))
    inv['file_counts'] = dict(Counter(r['path'].split('/')[1] for r in files))
    save('file_inventory.json', files)
    # Record relevant prior research artifacts, not another copy of raw data.
    refs=[]
    for folder in ['codex_fix_newplayers_2026-11-02','codex_100ideas_2026-11-02','codex_review_2026-11-02','codex_allsports_2026-11-02','kalshi_postmortem']:
        for p in sorted((ROOT/'research'/folder).glob('*')):
            if p.is_file() and p.suffix in ('.json','.md','.gz','.csv'):
                refs.append(dict(path=str(p.relative_to(ROOT)), bytes=p.stat().st_size, sha256=digest(p)))
    save('research_sources.json', refs)
    save('inventory.json', inv)
    return inv


def quote_index():
    """Use every recorded rung for freshness, closes, and touch sensitivity."""
    c=connect('snapshots'); c.execute('BEGIN')
    ix=defaultdict(list)
    fields='league,event_id,start_utc,ticker,market,player,line,yes_bid,yes_ask,no_bid,no_ask,yes_ask_size,no_ask_size,fetched_at'
    for r in c.execute(f'SELECT {fields} FROM kalshi_ladder_snapshot ORDER BY fetched_at,id'):
        q=dict(r); t=stamp(q['fetched_at']); st=stamp(q['start_utc'])
        if t and st:
            q['_t']=t; q['_start']=st; ix[q['ticker']].append(q)
    c.close()
    return ix


def close_for(r, ix):
    st=stamp(r['start_utc']); decision=stamp(r['decision_at'])
    qs=[q for q in ix.get(r['ticker'],[]) if decision < q['_t'] < st and (st-q['_t']).total_seconds()<=15*60
        and number(q.get('yes_ask')) and number(q.get('no_ask'))
        and 0<q['yes_ask']<1 and 0<q['no_ask']<1 and q['yes_ask']+q['no_ask']>=1-1e-6]
    if not qs:
        return None
    q=qs[-1]; yes=r['selection']=='over'
    return dict(close_nv=q['yes_ask' if yes else 'no_ask']/(q['yes_ask']+q['no_ask']),close_at=q['fetched_at'])


def nba_rows(ix):
    games=load_games(ROOT)
    actual={(g['gid'],norm_name(a['name'])):a for g in games for a in g['rows']}
    rows=read_rows(FIX/'kalshi_candidates.jsonl.gz')
    for r in rows:
        r['sport']='nba'
        a=actual.get((r['event_id'],r['player_key']))
        value=a.get(MARKETS[r['market']]) if a else None
        r['y']=None if value is None else int(value>r['line']) if r['selection']=='over' else int(value<r['line'])
        r['actual']=value
        r['cost']=cost(r['ask'])
        r['quote_age_minutes']=(stamp(r['decision_at'])-stamp(r['captured_at'])).total_seconds()/60
        r.update(close_for(r,ix) or {})
        q=next((q for q in ix[r['ticker']] if q['fetched_at']==r['captured_at']),{})
        r['ask_size']=q.get('yes_ask_size' if r['selection']=='over' else 'no_ask_size')
        r['book_bid']=q.get('yes_bid' if r['selection']=='over' else 'no_bid')
    # A center proxy is identified from prices alone; never relabel it main.
    groups=defaultdict(list)
    for r in rows:
        if r['selection']=='over':
            groups[(r['slate'],r['event_id'],r['player_key'],r['market'])].append(r)
    centers={min(v,key=lambda r:(abs(r['market_no_vig']-.5),r['ticker']))['ticker'] for v in groups.values()}
    for r in rows:
        r['is_center_proxy']=r['ticker'] in centers
        r['is_easy_alt']=r['selection']=='over' and r['ask']>=.75 and (r['reference_line'] is None or r['line']<r['reference_line'])
    write_rows('nba_contracts.jsonl.gz',rows)
    return rows


def singles(rows):
    strategies={}; selections={}
    for age in [15,60,1440]:
        for kind in ['all','main','center_proxy','easy_yes_alt']:
            for haircut in [0.,.05]:
                key=f'{kind}_age{age}_haircut{int(haircut*100)}'
                selected=[]
                for day in sorted({r['slate'] for r in rows}):
                    pool=[r for r in rows if r['slate']==day and r['quote_age_minutes']<=age and
                        (kind=='all' or kind=='main' and r['is_main'] or kind=='center_proxy' and r['is_center_proxy'] or kind=='easy_yes_alt' and r['is_easy_alt'])]
                    selected.extend(select(pool,haircut=haircut))
                selections[key]=selected
                stages={'all':selected,'development':[r for r in selected if r['slate']<='2026-10-28'],
                        'evaluation':[r for r in selected if r['slate']>='2026-10-29']}
                strategies[key]={k:summary(v) for k,v in stages.items()}
    save('singles_metrics.json', strategies)
    write_rows('selected_singles.jsonl.gz',[dict(r,strategy=k) for k,v in selections.items() for r in v])
    cohorts=[]
    for kind, pred in [('all',lambda r:True),('main',lambda r:r['is_main']),('easy_yes_alt',lambda r:r['is_easy_alt'])]:
        for dim in ['all','market','selection']:
            for v in (['all'] if dim=='all' else sorted({r[dim] for r in rows})):
                sub=[r for r in rows if pred(r) and (dim=='all' or r[dim]==v)]
                cohorts.append(dict(kind=kind,dimension=dim,value=v,**summary(sub)))
    save('descriptive_cohorts.json',cohorts)
    # All-side summaries are descriptive; both complementary sides are NOT
    # independent bets and their pooled 50% win rate is a tautology.
    return selections


def maker(rows, selections, ix):
    results={}; extracts=[]
    for strategy in ['all_age15_haircut5','main_age15_haircut5','all_age1440_haircut5']:
        # Reuse fixed candidates, so changing price doesn't secretly select a
        # different set of successful markets with hindsight.
        for discount in [.02,.05]:
            for rate in [0.,.0175]:
                key=f'{strategy}_discount{discount}_maker_rate{rate}'
                offered=[]; touched=[]; adverse=[]
                for base in selections[strategy]:
                    r=dict(base); limit=round(r['ask']-discount,2)
                    if limit<=0:
                        continue
                    r.update(limit_price=limit,cost=cost(limit,rate=rate))
                    offered.append(r)
                    decision,st=stamp(r['decision_at']),stamp(r['start_utc'])
                    field='yes_ask' if r['selection']=='over' else 'no_ask'
                    hits=[q for q in ix[r['ticker']] if decision<q['_t']<st and number(q.get(field)) and 0<q[field]<=limit]
                    if hits:
                        r['touch_at']=hits[0]['fetched_at']; touched.append(r)
                out=dict(offered=len(offered),touched=len(touched),touch_rate=len(touched)/len(offered) if offered else None,
                    all_filled_counterfactual=summary(offered),touch_counterfactual=summary(touched),
                    fill_count_identified=False,interpretation='Touches do not establish fills/queue priority; payoff conditional on touches can be adversely selected.')
                for damage in [0,.02,.05,.10]:
                    s=sum(r['cost'] for r in touched)
                    adverse.append(dict(probability_damage=damage,expected_roi_on_touches=sum(max(0,r['model_p']-damage)-r['cost'] for r in touched)/s if s else None))
                out['adverse_selection_sensitivity']=adverse; results[key]=out
                extracts.extend(dict(r,strategy=key) for r in touched)
    save('maker_metrics.json',results); write_rows('maker_touches.jsonl.gz',extracts)


def small_combos(rows):
    result={}; saved=[]
    for age in [15,1440]:
        for n in [2,3]:
            for markup in [1.,1.25,2.65]:
                selected=[]
                for day in sorted({r['slate'] for r in rows}):
                    # Distinct games/players. Prices, not grades, choose legs.
                    pool=[r for r in rows if r['slate']==day and r['quote_age_minutes']<=age and r['is_main'] and .25<=r['ask']<=.75]
                    legs=select(pool,n=n,max_per_event=1)
                    if len(legs)!=n:
                        continue
                    price=math.prod(r['ask'] for r in legs)*markup
                    if price>=1:
                        continue
                    p=math.prod(r['model_p'] for r in legs)
                    vals=[r['y'] for r in legs]
                    y=0 if 0 in vals else None if None in vals else 1
                    selected.append(dict(slate=day,model_p=p,cost=cost(price),y=y,legs=legs,
                        product_price=price/markup,rfq_price_assumption=price,joint_probability_assumption='independent across games',
                        joint_frechet_bounds=[max(0,sum(r['model_p'] for r in legs)-(n-1)),min(r['model_p'] for r in legs)]))
                key=f'{n}leg_age{age}_markup{markup}'
                result[key]=summary(selected)
                saved.extend(dict(r,strategy=key) for r in selected)
    save('small_combo_metrics.json',result);write_rows('small_combo_replays.jsonl.gz',saved)
    return saved


def logged_other_sports(ix):
    """Join frozen prequential p to the actual same-ticker price at issue.

    Includes ungraded contracts in selection. The saved actual/grade is only
    consulted after the price/forecast join and deduplication.
    """
    prior=read_rows(ROOT/'research/codex_allsports_2026-11-02/graded_rows.jsonl.gz')
    cal={r['raw_id']:r for r in prior if r['source']=='pick_log'}
    qgroups=defaultdict(list)
    for ticker, qs in ix.items():
        for q in qs:
            if q['league'] not in ('nfl','nhl'):
                continue
            key=(q['league'],str(q['event_id']),norm_name(q['player'] or ''),q['market'].removeprefix('PROP:'),q['line'])
            qgroups[key].append(q)
    for qs in qgroups.values():
        qs.sort(key=lambda q:(q['_t'],q['ticker']))
    c=connect('master');excluded=Counter();out=[];seen=set()
    for x in c.execute("SELECT p.id,p.league,p.event_id,p.player,p.market,p.selection,p.line,p.model_prob,p.shown_at,p.start_utc,p.result,p.actual,p.graded_at,p.ranking_source,p.entry_snapshot_json,e.start_utc event_start FROM pick_log p LEFT JOIN events e USING(event_id) WHERE p.venue='Kalshi' AND p.league IN ('nfl','nhl') ORDER BY p.shown_at,p.id"):
        r=dict(x)
        if not r['market'].startswith('PROP:') or not number(r['model_prob']):
            excluded['not_model_prop']+=1;continue
        t=stamp(r['shown_at']);st=stamp(r['start_utc'] or r['event_start'])
        if not t or not st or t>=st or st.astimezone(PT).date().isoformat()>='2026-11-02':
            excluded['nonpregame_or_incident']+=1;continue
        try:meta=json.loads(r['entry_snapshot_json'] or '{}')
        except ValueError:meta={}
        if meta.get('prob_source','model')!='model' or r['ranking_source'] in ('paper_leads','paper:pinnacle_vs_dabble'):
            excluded['non_model_source']+=1;continue
        key=(r['league'],str(r['event_id']),norm_name(r['player'] or ''),r['market'].removeprefix('PROP:'),r['line'])
        qs=[q for q in qgroups.get(key,[]) if q['_t']<=t<q['_start']]
        if not qs or r['selection'] not in ('over','under'):
            excluded['no_exact_quote']+=1;continue
        q=qs[-1];field='yes_ask' if r['selection']=='over' else 'no_ask';ask=q[field]
        if not number(ask) or not 0<ask<1:
            excluded['no_ask']+=1;continue
        uniq=(q['ticker'],r['selection'])
        if uniq in seen:
            excluded['duplicate']+=1;continue
        seen.add(uniq)
        y=None
        if r['result'] in ('win','loss') and number(r['actual']) and r['line']%1==.5:
            actual_y=int(r['actual']>r['line']) if r['selection']=='over' else int(r['actual']<r['line'])
            if actual_y==int(r['result']=='win'):
                y=actual_y
        pc=cal.get(r['id'],{})
        yes=r['selection']=='over';den=(q['yes_ask'] or 0)+(q['no_ask'] or 0)
        v=dict(sport=r['league'],event_id=str(r['event_id']),player=r['player'],player_key=key[2],market=key[3],line=r['line'],selection=r['selection'],
               ticker=q['ticker'],ask=ask,cost=cost(ask),model_p=pc.get('after',r['model_prob']),raw_p=r['model_prob'],
               calibrated_on_prior_grades=pc.get('calibration_applied',False),calibration_prior_n=pc.get('calibration_prior_n',0),
               y=y,actual=r['actual'],slate=st.astimezone(PT).date().isoformat(),decision_at=t.isoformat(),start_utc=st.isoformat(),
               captured_at=q['fetched_at'],quote_age_minutes=(t-q['_t']).total_seconds()/60,
               market_no_vig=ask/den if den else ask,source_pick_id=r['id'],
               outcome_source='saved grade cross-checked against saved actual; no inferred DNP zero')
        v.update(close_for(v,ix) or {});out.append(v)
    c.close();write_rows('other_sports_contracts.jsonl.gz',out)
    result={'exclusions':dict(excluded),'all':{lg:summary([r for r in out if r['sport']==lg]) for lg in ['nfl','nhl','cfb']}}
    for age in [15,1440]:
        for lg in ['nfl','nhl','cfb']:
            pool=[r for r in out if r['sport']==lg and r['quote_age_minutes']<=age]
            chosen=[]
            for day in sorted({r['slate'] for r in pool}):
                chosen.extend(select([r for r in pool if r['slate']==day]))
            result[f'{lg}_age{age}_haircut5']=summary(chosen)
    save('other_sports_metrics.json',result)
    return out


def live_and_real():
    scans=[]
    finals=json.loads((ROOT/'data/live_snipe/finals_2026-10-21.json').read_text())
    counts=Counter()
    for p in sorted((ROOT/'data/live_snipe').glob('scans_*.jsonl')):
        seen=set()
        for s in p.open():
            r=json.loads(s);counts['raw_scans']+=1
            if r.get('ticker') in seen:
                continue
            seen.add(r.get('ticker'))
            a=finals.get(r.get('game'),{}).get('_players',{}).get(str(r.get('aid')))
            if not a or r.get('stat') not in a or not number(r.get('est')) or not number(r.get('ask')) or not 0<r['ask']<1:
                counts['unsupported_or_missing_final']+=1;continue
            scans.append(dict(slate=p.stem.removeprefix('scans_'),ticker=r['ticker'],model_p=r['est'],cost=cost(r['ask']),
                y=int(a[r['stat']]>=r['strike']),game=r['game'],ask=r['ask'],captured_at=r.get('scan_pt'),
                note='first scan per ticker; original live estimator, not improved pregame model'))
    write_rows('live_scan_extract.jsonl.gz',scans)
    save('live_metrics.json',dict(inventory=dict(counts),all=summary(scans),apparent_edge=summary([r for r in scans if r['model_p']-r['cost']>=.03]),
        limitation='One night. No repeated scans counted as independent bets. No validated live probability model or execution evidence.'))
    # Read the official historical settlement payload directly, not its old summary.
    raw=json.loads((ROOT/'research/kalshi_postmortem/raw/portfolio.json').read_text())
    settlements=next(v['settlements'] for k,v in raw.items() if 'settlements?' in k)
    official={s['ticker']:s for s in settlements}
    total_cost=sum(float(s['yes_total_cost_dollars'])+float(s['no_total_cost_dollars']) for s in settlements)
    fees=sum(float(s['fee_cost']) for s in settlements)
    revenue=sum(s['revenue'] for s in settlements)/100
    observed=json.loads((ROOT/'data/iteration/real_kalshi.json').read_text())
    save('real_ledger_extract.json',observed)
    receipts=[]
    for p in sorted((ROOT/'data/real_bets').glob('*receipt.json')):
        data=json.loads(p.read_text());r=data.get('receipt',data)
        if isinstance(r,dict):
            receipts.append(dict(path=str(p.relative_to(ROOT)),**{k:r.get(k) for k in ['market','ticker','yes_price','prod_ask','n_legs','cost','fees','stake','max_payout','contracts','placed_at']}))
    save('receipts_extract.json',receipts)
    local=[];seen=set()
    for r in observed:
        k=r.get('market_ticker')
        if k in seen:
            continue
        seen.add(k)
        if r.get('status') in ('won','lost') and number(r.get('stake')) and number(r.get('payout')):
            local.append(r)
    st=sum(r['stake'] for r in local);pay=sum(r['payout'] for r in local)
    ratios=[r['yes_price']/r['prod_ask'] for r in receipts if number(r.get('yes_price')) and number(r.get('prod_ask')) and r['prod_ask']>0]
    yes_only=[s for s in settlements if float(s['yes_count_fp'])>0 and float(s['no_count_fp'])==0]
    save('real_metrics.json',dict(
        official_historical_settlements=dict(n=len(settlements),cost_fields_sum=total_cost,fees=fees,settlement_revenue=revenue,
            settlement_cashflow_arithmetic=revenue-total_cost-fees,account_lifetime_roi=None,
            yes_only_settlements=len(yes_only),yes_only_result_counts=dict(Counter(s['market_result'] for s in yes_only)),
            yes_results=sum(s['market_result']=='yes' for s in settlements),
            first_settled=min(s['settled_time'] for s in settlements),last_settled=max(s['settled_time'] for s in settlements),
            note='Older account history, including three netted YES/NO positions and sells. Settlement cost fields alone do not reconcile lifetime trading cashflows. Do not interpret the arithmetic as a verified account ROI.'),
        current_local_ledger=dict(n=len(local),status_counts=dict(Counter(r.get('status') for r in observed)),outlay=st,payout=pay,pnl=pay-st,roi=pay/st-1 if st else None,
            overlap_with_official=len(seen & set(official)),note='Locally graded observational combos; not added to older account history. Different coverage and scalar/void limitations.'),
        receipt_count=len(receipts),receipt_markup_median=float(np.median(ratios)) if ratios else None,
        receipt_markup_range=[min(ratios),max(ratios)] if ratios else None,
        unquoted_combo_price_identified=False))


def game_models():
    """Join one fixed prior research game model to same-line Kalshi asks.

    G01 is fixed in advance of this audit, not picked as the best of G01-G06.
    Existing data have prices but no ticker in quotes: these are price research,
    not executable recommendations. Some historic game lines were backfilled;
    the fresh strict subset and provenance caveat are retained.
    """
    base=read_rows(ROOT/'research/codex_100ideas_2026-11-02/game_predictions.jsonl.gz')
    base=[r for r in base if r['experiment']=='G01']
    c=connect('master');events=[dict(r) for r in c.execute('SELECT * FROM events')]
    quotes=defaultdict(list)
    for q in c.execute("SELECT id,league,event_id,market,selection,line,ask,fetched_at,pregame FROM quotes WHERE book='Kalshi' AND market IN ('ML','SPREAD','TOTAL')"):
        q=dict(q)
        if number(q['ask']) and 0<q['ask']<1 and q['pregame']:
            quotes[(q['league'],q['event_id'],q['market'],q['selection'],q['line'])].append(q)
    c.close()
    for qs in quotes.values():
        qs.sort(key=lambda q:(q['fetched_at'],q['id']))
    out=[];excluded=Counter()
    for r in base:
        # Source key is normalized away@home; compare full team names to avoid
        # collisions between teams sharing a city or starting at the same time.
        teamkey=r['event_key'].split(':',2)[-1]
        def fixture_keys(e):
            return {''.join(ch for ch in text.lower() if ch.isalnum() or ch=='@') for text in
                    [e['away']+'@'+e['home'],(e.get('away_abbr') or '')+'@'+(e.get('home_abbr') or '')]}
        matches=[e for e in events if e['league']==r['sport'] and stamp(e['start_utc'])==stamp(r['start']) and teamkey in fixture_keys(e)]
        if len(matches)!=1:
            excluded['unmatched_exact_fixture']+=1;continue
        m={'moneyline':'ML','spread':'SPREAD','total':'TOTAL'}.get(r['market']);side='over' if m=='TOTAL' else 'home'
        qs=quotes.get((r['sport'],matches[0]['event_id'],m,side,r['line']),[])
        t=stamp(r['issued']);st=stamp(r['start'])
        available=[q for q in qs if stamp(q['fetched_at'])<=t<st]
        if not available:
            excluded['no_exact_Kalshi_quote_before_model_issue']+=1;continue
        q=available[-1]
        out.append(dict(r,slate=r['game_date'],sport=r['sport'],model_p=r['p'],ask=q['ask'],cost=cost(q['ask']),
            quote_at=q['fetched_at'],quote_age_minutes=(t-stamp(q['fetched_at'])).total_seconds()/60,
            quote_id=q['id'],ticker=None,event_id=matches[0]['event_id'],selection=side))
    write_rows('game_Kalshi_matches.jsonl.gz',out)
    result={'exclusions':dict(excluded)}
    for sport in ['nba','nhl','nfl','cfb']:
        for market in ['moneyline','spread','total']:
            for age in [15,1440]:
                rs=[r for r in out if r['sport']==sport and r['market']==market and r['quote_age_minutes']<=age]
                chosen=[r for r in rs if r['model_p']-.05-r['cost']>=.03]
                result[f'{sport}_{market}_age{age}']=dict(all=summary(rs),edge_selected=summary(chosen))
    save('game_metrics.json',result)
    return out


def portfolio(selections):
    """Bootstrap entire recorded nights; also show risk of unpriced jackpots."""
    rng=np.random.default_rng(SEED); result={}
    nights=[r['date'] for r in json.loads((FIX/'kalshi_replays.json').read_text())]
    nights=sorted(set(nights));horizon=100;paths=20000
    big={r['date']:r['normal'] for r in json.loads((FIX/'kalshi_replays.json').read_text()) if r.get('normal')}
    for key in ['all_age15_haircut5','main_age15_haircut5','all_age1440_haircut5']:
        chosen=selections[key];by=defaultdict(list)
        for r in chosen:
            by[r['slate']].append(r)
        # $0.10 per single is a unit-normalized *fractional* risk scenario, not
        # an assertion the series supports such an order at a $10 bankroll.
        returns=[];expected=[];history=[]
        for day in nights:
            rs=by.get(day,[])
            # Missing/scalar settlement cannot improve the selected sample by
            # deleting an entire losing night. Primary stress assumes loss.
            ret=sum(.01*((r['y'] if r['y'] is not None else 0)/r['cost']-1) for r in rs)
            ev=sum(.01*(r['model_p']/r['cost']-1) for r in rs)
            returns.append(ret);expected.append(ev)
            history.append(dict(slate=day,n=len(rs),missing_outcomes=sum(r['y'] is None for r in rs),return_fraction=ret,expected_return_fraction=ev))
        result[key+'_fractional_units']=simulate_nights(returns,expected,rng,paths,horizon)
        result[key+'_fractional_units']['history']=history
        # Preserve empty nights. One hypothetical 0.1%-bankroll jackpot on
        # feasible dates only; use product price as explicitly unpriced case.
        mixed=[];mix_ev=[]
        for h in history:
            ret=h['return_fraction'];ev=h['expected_return_fraction'];b=big.get(h['slate'])
            if b and b['outcome']['won'] is not None:
                combo=b['combo'];mult=combo['indicative_gross_multiplier']
                legs=combo['legs'];p=math.prod(x['model_p'] for x in legs)
                ret+=.001*((mult if b['outcome']['won'] else 0)-1)
                ev+=.001*(p*mult-1)
            mixed.append(ret);mix_ev.append(ev)
        result[key+'_plus_unpriced_jackpot']=simulate_nights(mixed,mix_ev,rng,paths,horizon)
    # Model-agnostic capital concentration: a true fair 750x ticket has no
    # profits on 87.5% of 100-entry paths, despite zero pre-fee expected ROI.
    stress={}
    for p in [1/750,1.2/750]:
        for stake_fraction in [.001,.01,.10]:
            w=rng.random((paths,horizon))<p
            factors=1+stake_fraction*(750*w-1)
            wealth=10*np.cumprod(factors,axis=1)
            stress[f'p{p:.7f}_stake{stake_fraction}']=path_metrics(wealth)
    result['jackpot_parametric_stress']=stress
    # The sole fresh main-line selected night happened to win. Resampling it
    # cannot invent a losing night. A separate market-probability scenario
    # explicitly creates unseen losses and preserves within-event dependence.
    from scipy.special import ndtr, ndtri
    scenario={}
    for source in ['model_p','market_no_vig']:
        for rho in [0.,.15]:
            wealth=np.full(5000,10.);trajectory=[]
            for _ in range(horizon):
                picked=rng.integers(0,len(nights),5000)
                daily=np.zeros(5000)
                for i,day in enumerate(nights):
                    mask=np.flatnonzero(picked==i);rs=[r for r in selections['main_age15_haircut5'] if r['slate']==day]
                    if not len(mask) or not rs:
                        continue
                    shocks={event:rng.normal(size=len(mask)) for event in {r['event_id'] for r in rs}}
                    for r in rs:
                        p=r[source]
                        z=math.sqrt(rho)*shocks[r['event_id']]+math.sqrt(1-rho)*rng.normal(size=len(mask))
                        win=z<ndtri(p)
                        daily[mask]+=.01*(win/r['cost']-1)
                wealth*=1+daily;trajectory.append(wealth.copy())
            scenario[f'{source}_within_game_rho{rho}']=path_metrics(np.array(trajectory).T)
    result['fresh_main_probability_scenarios']=scenario
    # Integer-contract quarter-Kelly simulation at the actual $10 bankroll.
    # Depth is not known for every archival quote: this is sizing feasibility,
    # not an assertion of fills. Outcomes/grades never affect allocation.
    from daily_plan import allocate
    policy=json.loads((HERE/'policy.json').read_text())
    feasible={}
    for key in ['main_age15_haircut5','all_age15_haircut5']:
        balances=np.full(5000,10.);trajectory=[];bet_counts=np.zeros(5000,dtype=int)
        # Repeated states are memoized; most zero-stake nights do no work.
        cache={}
        for _ in range(horizon):
            picked=rng.integers(0,len(nights),5000)
            for j,i in enumerate(picked):
                day=nights[i];rs=[r for r in selections[key] if r['slate']==day]
                k=(day,round(float(balances[j]),8))
                if k not in cache:
                    by_ticker={(r['ticker'],'yes' if r['selection']=='over' else 'no'):r for r in rs}
                    candidates=[dict(r,ask_size=r.get('ask_size') if number(r.get('ask_size')) else 1000000) for r in rs]
                    current=float(balances[j]);dd=1-current/10
                    risk_factor=0. if dd>=.20-1e-10 else .5 if dd>=.10-1e-10 else 1.
                    effective=dict(policy)
                    for field in ['kelly_fraction','max_single_bankroll_fraction','max_event_bankroll_fraction','max_daily_bankroll_fraction']:
                        effective[field]*=risk_factor
                    plan=allocate(candidates,current,effective)
                    pnl=sum((by_ticker[(b['ticker'],b['side'])]['y'] or 0)*b['contracts']-b['stake'] for b in plan)
                    cache[k]=(pnl,len(plan))
                pnl,n=cache[k];balances[j]+=pnl;bet_counts[j]+=n
            trajectory.append(balances.copy())
        feasible[key]=dict(path_metrics(np.array(trajectory).T),mean_bets_per_100_nights=float(bet_counts.mean()),
            sizing='quarter Kelly p minus 5pp, 2% per contract idea, 3% game, 10% day, integer contracts; halve at 10% drawdown and stop at 20%; missing outcomes stress as losses')
    result['integer_contract_Kelly_feasibility']=feasible
    result['assumptions']=dict(start_bankroll=10,horizon_nights=horizon,paths=paths,seed=SEED,
        sampling='iid resample complete nights, including no-quote/no-bet nights; historical within-night correlation preserved',
        caveats=['Very few observed nights; no regime changes or unseen tail losses represented.',
                 'Unit-normalized fractional single stakes are not executable-size evidence.',
                 'Product-price combo returns are counterfactual, no RFQ/no execution.',
                 'Bootstrap cannot invent rare jackpot wins; separate Bernoulli sensitivity supplied.',
                 'Missing/scalar outcomes count as losses for portfolio stress, not deletions.',
                 'Current validated policy stakes zero and ends at $10 with zero drawdown.'])
    save('portfolio_simulation.json',result)


def path_metrics(wealth):
    paths=wealth.shape[0]
    v=np.column_stack([np.full(paths,10.),wealth]);peak=np.maximum.accumulate(v,axis=1)
    dd=np.max(1-v/peak,axis=1);end=v[:,-1]
    return dict(final_bankroll_quantiles={str(q):float(np.quantile(end,q)) for q in [.05,.25,.5,.75,.95]},
        p_finish_below_start=float(np.mean(end<10)),p_ever_below_5=float(np.mean(v.min(1)<5)),
        max_drawdown_quantiles={str(q):float(np.quantile(dd,q)) for q in [.5,.95]},
        mean_final_bankroll=float(end.mean()))


def simulate_nights(returns,expected,rng,paths,horizon):
    if not returns:
        return {'nights':0}
    a=np.array(returns);idx=rng.integers(0,len(a),(paths,horizon))
    wealth=10*np.cumprod(1+a[idx],axis=1)
    return dict(nights=len(a),observed_mean_daily_return=float(a.mean()),daily_sd=float(a.std(ddof=1)),
        model_expected_mean_daily_return=float(np.mean(expected)),**path_metrics(wealth))


def run():
    print('Inventory and recorded quote index',flush=True)
    inventory();ix=quote_index()
    print('NBA revised model contracts, singles, maker touches, small combos',flush=True)
    rows=nba_rows(ix);chosen=singles(rows);maker(rows,chosen,ix);small_combos(rows)
    print('NFL/NHL logged calibrated forecasts, live scans, real receipts',flush=True)
    logged_other_sports(ix);live_and_real()
    print('Game-line price matching and historical-night simulations',flush=True)
    game_models();portfolio(chosen)
    print('Complete; research outputs only',flush=True)


if __name__=='__main__':
    run()
