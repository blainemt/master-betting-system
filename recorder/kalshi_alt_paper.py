"""Paper T-60m freeze from recorded ladders, with no network or outcome lookahead."""
import json
import math
from datetime import datetime, timedelta, timezone
from .schedule import utc, LOCAL
from models.lab.kalshi_alt import artifact, anchor, fair_probability, fee, eligible, distance_bucket, greedy, bucket
from models.harness import norm_name

TAG='paper:kalshi_alt'
PARLAY='paper:kalshi_alt_parlay'

def in_window(start,now):return 180<=(utc(start)-utc(now)).total_seconds()<=3600

def candidates(event,ladders,quotes,now,parameters,catalog):
    """Fixed decision T-60, two-minute executable quote window, no later backfill."""
    from app import team_match
    decision=utc(event['start_utc'])-timedelta(hours=1)
    output=[]
    if not in_window(event['start_utc'],now):return output
    latest={}
    for l in sorted(ladders,key=lambda l:l['fetched_at'],reverse=True):
        if l['event_id']!=event['event_id']:continue
        age=(decision-utc(l['fetched_at'])).total_seconds()
        if 0<=age<=120:latest.setdefault(l['ticker'],l)
    for l in latest.values():
        market=l['market'];selection='over'
        if market=='COMBO':continue
        if market=='SPREAD':
            import re
            sub=json.loads(l['raw_json']).get('yes_sub_title','')
            team=sub.split(' wins by over ')[0]
            selection=next((side for side in ('home','away') if team_match(team,event[side],event.get(side+'_abbr'))),None)
            if not selection:continue
        a=anchor(quotes,market,l['player'],selection,decision)
        if not a:continue
        main,p,source=a
        # Verify the observed series fee schedule; current forward fills only.
        series=next((s for s in catalog if s.get('ticker')==l['series']),None)
        if not series or series.get('fee_type') not in ('quadratic','quadratic_with_maker_fees') or series.get('fee_multiplier')!=1:continue
        r=parameters.get(event['league']+'|'+market+'|'+bucket(main))
        if market.startswith('PROP:') and (not r or r.get('season_end','9999')>=event['start_utc'][:4]+'-07-01'):continue
        try:
            total_mean=None
            if event['league']=='nhl' and market=='SPREAD':
                from scipy.optimize import brentq
                from scipy.stats import poisson,skellam
                ta=anchor(quotes,'TOTAL','','over',decision)
                ma=anchor(quotes,'ML','','home',decision)
                if not ta or not ma:continue
                total_mean=brentq(lambda mu:poisson.sf(math.floor(ta[0]),mu)-ta[1],1e-8,100)
                # ML includes OT/shootout. Until rules-equivalent regulation anchor exists,
                # Skellam cannot safely model the final margin (tie mass is not a push).
                continue
            fair,sd=fair_probability(event['league'],market,l['line'],main,p,r['dispersion'] if r else None,total_mean)
        except (ValueError,KeyError):continue
        opposite={'over':'under','home':'away','away':'home'}[selection]
        for side,prefix,prob in ((selection,'yes',fair),(opposite,'no',1-fair)):
            ask=l[prefix+'_ask'];size=l[prefix+'_ask_size']
            # In a binary book NO ask depth equals YES bid depth when omitted.
            if prefix=='no' and size is None:size=l['yes_bid_size']
            if size is None or not eligible(prob,ask,0,size):continue
            line=-l['line'] if market=='SPREAD' and prefix=='no' else l['line']
            cost=ask+fee(ask);gap=prob-cost
            key='kalshi-alt:'+l['ticker']+':'+prefix
            output.append(dict(league=event['league'],event_id=event['event_id'],start_utc=event['start_utc'],player=l['player'],market=market,selection=side,line=line,venue='Kalshi',venue_price=ask,venue_implied=cost,fair_prob=prob,p=prob,p_model=prob,p_market=p,abs_edge=gap,rel_edge=prob/cost-1,leg_key=key,book_prices=[dict(ticker=l['ticker'],fetched_at=l['fetched_at'],ask=ask,size=size,anchor_line=main,anchor_probability=p,anchor_source=source,fee=fee(ask))],flags=[distance_bucket(abs(l['line']-main)/sd),'anchor:'+source,'kalshi-ticker:'+l['ticker'],'kalshi-side:'+prefix,'paper only','independence assumed'],ranking_source=TAG,page='scheduler:kalshi_alt'))
    return output

def freeze(c,a,now=None):
    import edge_log
    now=utc(now or datetime.now(timezone.utc))
    with a.db() as master:
        events=[dict(e) for e in master.execute('SELECT * FROM events WHERE start_utc>=? AND start_utc<=?',((now+timedelta(minutes=3)).isoformat(),(now+timedelta(hours=1)).isoformat())) if e['league'] in ('nba','nhl','nfl')]
    catalog_row=c.execute("SELECT body FROM kalshi_alt_cache WHERE key='sports_series'").fetchone()
    if not catalog_row:return 0
    catalog=json.loads(catalog_row[0]);params=artifact()['parameters'];total=0
    gates=entry_gates(a,c,now)
    for e in events:
        if c.execute('SELECT 1 FROM kalshi_alt_freeze WHERE event_id=?',(e['event_id'],)).fetchone():continue
        decision=utc(e['start_utc'])-timedelta(hours=1)
        # A missed decision is audited, never entered late against a later quote.
        if (now-decision).total_seconds()>120:
            c.execute('INSERT OR IGNORE INTO kalshi_alt_freeze VALUES(?,?,?,?)',(e['event_id'],now.isoformat(),'missed T-60m; no backfill',0));c.commit();continue
        ladders=[dict(l) for l in c.execute('SELECT * FROM kalshi_ladder_snapshot WHERE event_id=? AND fetched_at<=?',(e['event_id'],decision.isoformat()))]
        with a.db() as master:quotes=[dict(q) for q in master.execute('SELECT * FROM quotes WHERE event_id=? AND pregame=1 AND fetched_at<=?',(e['event_id'],decision.isoformat()))]
        quotes += [dict(q) for q in c.execute('SELECT * FROM line_snapshot WHERE event_id=? AND fetched_at<=?',(e['event_id'],decision.isoformat()))]
        pool=candidates(e,ladders,quotes,now,params,catalog)
        if e['league']=='nfl':
            from .nfl_alt_dist_paper import freeze_event
            try:total+=freeze_event(a,e,ladders,decision)
            except Exception as err:print('nfl_alt_dist freeze failed',e['event_id'],err)
        singles=[dict(l,flags=[TAG]+l['flags']) for l in pool if l['abs_edge']>=.03-1e-12 and not gates.get(TAG)]
        n=edge_log.log_legs(a,singles) if singles else 0
        # Persist the decision-time >=0 pool for AL4. No future fair/price recomputation.
        for l in pool:c.execute('INSERT OR IGNORE INTO kalshi_alt_cache VALUES(?,?,?)',('candidate:'+l['leg_key'],json.dumps(l),now.isoformat()))
        c.execute('INSERT OR IGNORE INTO kalshi_alt_freeze VALUES(?,?,?,?)',(e['event_id'],now.isoformat(),'frozen' if pool else 'ineligible: missing anchor, depth, distribution or nonnegative gap',n));c.commit();total+=n
    slate=now.astimezone(LOCAL).date().isoformat()
    pool=[json.loads(r[0]) for r in c.execute("SELECT body FROM kalshi_alt_cache WHERE key LIKE 'candidate:%'")]
    pool=[l for l in pool if utc(l['start_utc']).astimezone(LOCAL).date().isoformat()==slate and (utc(l['start_utc'])-now).total_seconds()>=180]
    # 6/10/16 are Addendum A AL4; 12 is a report-only forward size Blaine uses (not in the BH family).
    for n in (() if gates.get(PARLAY) else (6,10,12,16)):
        key=f'ticket:{slate}:{n}'
        if c.execute('SELECT 1 FROM kalshi_alt_cache WHERE key=?',(key,)).fetchone():continue
        legs=greedy(pool,n)
        if not legs:continue
        legs=[dict(l,flags=[PARLAY]+l['flags']) for l in legs]
        cost=math.prod(l['venue_implied'] for l in legs);joint=math.prod(l['p'] for l in legs)
        from models.lab.kalshi_alt import copula_joint
        cj=copula_joint(legs)
        edge_log.log_ticket(a,legs,dict(p_joint=joint,ev=joint/cost-1,stake=cost,payouts={0:1/cost},rules=dict(synthetic_price=cost,fair_joint=joint,fair_joint_copula=cj,ev_copula=cj/cost-1,independence=True,report_only=(n==12),rule='Addendum A AL4 greedy; max 2/game; 1/player'+('; size 12 report-only' if n==12 else ''),slate_day=slate)), 'Kalshi',PARLAY)
        c.execute('INSERT OR IGNORE INTO kalshi_alt_cache VALUES(?,?,?)',(key,json.dumps(dict(cost=cost,fair=joint,leg_keys=[l['leg_key'] for l in legs])),now.isoformat()));c.commit()
    return total

def entry_gates(a,c,now):
    """Refresh preregistered stop/go gates from immutable entries and recorded settlements."""
    key='entry_gates'
    previous=c.execute('SELECT body,fetched_at FROM kalshi_alt_cache WHERE key=?',(key,)).fetchone()
    if previous and (now-utc(previous[1])).total_seconds()<300:return json.loads(previous[0])
    from .kalshi_alt_review import scorecards
    with a.db() as master:
        rows=[dict(r) for r in master.execute("SELECT * FROM pick_log WHERE flags LIKE '%paper:kalshi_alt%'")]
        for r in rows:
            settlement=master.execute('SELECT payload FROM pick_settlement WHERE pick_id=?',(r['id'],)).fetchone()
            if settlement:r.update(json.loads(settlement[0]))
        tickets=[dict(t) for t in master.execute('SELECT * FROM ticket_log WHERE mode=?',(PARLAY,))]
    gates={tag:card['pause_new_entries'] for tag,card in scorecards(rows,tickets).items()}
    c.execute('INSERT OR REPLACE INTO kalshi_alt_cache VALUES(?,?,?)',(key,json.dumps(gates),now.isoformat()));c.commit()
    return gates
