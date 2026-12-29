"""Stdlib-only Top Picks integration. Reads stored data; never fetches prices."""
from engine import blowout, parlay_rules
import json
import math
import re
import os
import sqlite3
from functools import lru_cache
from datetime import datetime, timedelta, timezone
import picks
import dabble_payouts
import picks_view
import edge_log
import request_data
import time
import copy
from models.harness import norm_name
from models.v2 import runtime

ALIASES = {'pts':'player_points','points':'player_points','reb':'player_rebounds','rebounds':'player_rebounds','ast':'player_assists','assists':'player_assists','3pm':'player_threes','threes':'player_threes','sog':'player_shots_on_goal','shots on goal':'player_shots_on_goal','rec':'player_receptions','receptions':'player_receptions','rec yds':'player_reception_yds','pass yds':'player_pass_yds','rush yds':'player_rush_yds','targets':'targets6'}


def registry_review(rows, now=None):
    from research.calibration_registry.adapters import review
    return review(rows, 'app_ticket', now)

def parse_dabble_board(text):
    good, bad = [], []
    for raw in text.splitlines():
        if not raw.strip(): continue
        parts = re.split(r'[,|]', raw)
        try:
            if len(parts) != 3: raise ValueError()
            player, stat, line = (s.strip() for s in parts)
            market = ALIASES.get(stat.lower(), stat.lower())
            line = float(line)
            if not player or market not in set(ALIASES.values()) or not math.isfinite(line) or line < 0: raise ValueError()
            good.append(dict(player=player, market=market, line=line))
        except ValueError: bad.append(raw)
    return good, bad

def init(c):
    edge_log.init(c)
    c.executescript('''CREATE TABLE IF NOT EXISTS dabble_lines(date TEXT, league TEXT, player TEXT, market TEXT, line REAL, created_at TEXT, UNIQUE(date,league,player,market));
    CREATE TABLE IF NOT EXISTS tickets(id INTEGER PRIMARY KEY, created_at TEXT, mode TEXT, book TEXT, legs_json TEXT, p_joint REAL, ev REAL, status TEXT);''')
    try: c.execute("ALTER TABLE dabble_lines ADD COLUMN source TEXT DEFAULT 'manual'")
    except sqlite3.OperationalError: pass
    for col in ('stake REAL DEFAULT 5','bankroll REAL DEFAULT 500'):
        try: c.execute('ALTER TABLE tickets ADD COLUMN '+col)
        except sqlite3.OperationalError: pass

def events(a, date, league=''):
    with a.db() as c: rows = [dict(e) for e in c.execute('SELECT * FROM events ORDER BY start_utc')]
    return [e for e in rows if datetime.fromisoformat(e['start_utc']).astimezone(a.PT).date().isoformat() == date and (not league or e['league'] == league)]

def nba_daily_player(payload, event, day, player, athlete_id=None):
    """A same-team daily forecast must also belong to this exact NBA game."""
    if not isinstance(payload,dict) or payload.get('league')!='nba' or payload.get('date')!=day:
        return None
    players=payload.get('players')
    if not isinstance(players,dict) or not isinstance(player,str): return None
    pl=players.get(norm_name(player))
    if not isinstance(pl,dict): return None
    labels=(event.get('home_abbr'),event.get('away_abbr'))
    if not all(isinstance(t,str) and t for t in labels): return None
    teams=set(labels)
    native_id=str(pl.get('athlete_id') or '')
    if (event.get('league')!='nba' or not event.get('event_id')
            or str(pl.get('event_id') or '')!=str(event['event_id'])
            or len(teams)!=2 or pl.get('team') not in teams
            or not isinstance(pl.get('display'),str)
            or norm_name(pl['display'])!=norm_name(player) or not native_id.isdigit()
            or (athlete_id is not None and native_id!=str(athlete_id))):
        return None
    return pl

@request_data.memo
def predictions(a, e):
    """Union v1 registry forecasts and every v2 market, including unshipped research."""
    out = {}
    if a._reg:
        for x in a._reg.lock_set(e, {}):
            # Rebuild NBA daily entries below with their native game identity.
            if e['league']=='nba' and str(x.get('model','')).endswith('_v2'): continue
            rt = a._reg.RT.get(e['league'])
            key = norm_name(x['player'])
            pid = getattr(rt, 'byname', {}).get(key, key)
            history = getattr(rt, 'by', {}).get(pid, [])
            if history: x = dict(x, team=history[-1].get('team'), sample_size=len(history))
            out[(key, x['market'])] = x
    dates = a._reg._dates(e)[1:] if a._reg else (e['start_utc'][:10],)
    teams = {e['home_abbr'], e['away_abbr']}
    if e['league'] == 'nhl' and a._reg: teams = {a._reg.NHL_ABBR.get(t,t) for t in teams}
    if e['league'] == 'nfl' and a._reg: teams = {a._reg.nfl.fix(t) for t in teams}
    for date in reversed(dates):
        payload=runtime._load('nba',date) if e['league']=='nba' else None
        daily=payload.get('players',{}) if isinstance(payload,dict) else {}
        if e['league']!='nba': daily=runtime.players(e['league'],date)
        if not isinstance(daily,dict): continue
        for key, pl in daily.items():
            if e['league']=='nba' and nba_daily_player(payload,e,date,key) is None: continue
            if pl.get('team') not in teams: continue
            markets=pl.get('markets',{})
            if not isinstance(markets,dict): continue
            for mk, m in markets.items():
                if not isinstance(m,dict): continue
                mu = m.get('mean')
                if mu is None: continue
                out[(norm_name(pl['display']), mk)] = dict(player=pl['display'], market=mk, mean=mu, vacated_adj=m.get('vacated_adj',0.), flags=m.get('flags',[]), team=pl['team'], prediction_date=date, predictive_sd=m.get('predictive_sd') or (sum((i-mu)**2*v for i,v in enumerate(m['pmf']))**.5 if m.get('pmf') else __import__('statistics').pstdev(m['quantiles']) if m.get('quantiles') else None), sample_size=pl.get('sample_size',pl.get('n',m.get('n'))), line=math.floor(mu)+.5, **{k:pl[k] for k in ('minutes','predicted_minutes','toi','predicted_toi','usage','injury_status','injury_checked','angles','signals','movement','consensus','minutes_trend') if k in pl})
                if e['league']=='nba': out[(norm_name(pl['display']),mk)]['prediction_athlete_id']=str(pl['athlete_id'])
    # Use recorded exposure predictions when supplied, otherwise the same recent
    # playing-time estimate used by the v1 runtime. Unknown exposure stays unknown.
    rt = a._reg.RT.get(e['league']) if a._reg else None
    for pred in out.values():
        key=norm_name(pred['player'])
        pid=getattr(rt,'byname',{}).get(key,key)
        history=getattr(rt,'by',{}).get(pid,[])
        if not pred.get('sample_size') and history: pred['sample_size']=len([h for h in history if h.get('date','')<e['start_utc'][:10]])
        recent=[h for h in history if h.get('date','')<e['start_utc'][:10]][-10:]
        for exposure in ('minutes','toi','usage'):
            values=[h[exposure] for h in recent if isinstance(h.get(exposure),(int,float))]
            if values and exposure not in pred: pred[exposure]=sum(values)/len(values)
    return list(out.values())

@request_data.scoped
def candidates(a, date, league=''):
    out = []
    with a.db() as c:
        boards={(r['league'],norm_name(r['player']),r['market']):dict(r) for r in c.execute('SELECT * FROM dabble_lines WHERE date=?',(date,))}
        for e in events(a,date,league):
            prop_quotes={}
            for row in (q for group in request_data.quotes(c,e['event_id']).values() for q in group if q['market'].startswith('PROP:')):
                prop_quotes.setdefault((row['market'],norm_name(row['player'] or '')),[]).append(dict(row))
            base = dict(event_id=e['event_id'], league=e['league'], game_label=e['away']+' @ '+e['home'], start_utc=e['start_utc'], model_status='testing', closed=bool(e['completed']), started=e['start_utc'] <= datetime.now(timezone.utc).isoformat())
            preds=predictions(a,e)
            known={(norm_name(p['player']),'PROP:'+p['market']) for p in preds}
            for (market,player),quotes in prop_quotes.items():
                if (player,market) not in known:
                    preds.append(dict(player=quotes[0]['player'],market=market[5:],line=quotes[0]['line'],mean=None))
            for pred in preds:
                player, mk = pred['player'], 'PROP:'+pred['market']
                qs = [q for q in prop_quotes.get((mk,norm_name(player)),[]) if q['book'] not in edge_log.DFS and q['book']!='Kalshi']
                board = boards.get((e['league'],norm_name(player),pred['market']))
                auto = sorted([q for q in prop_quotes.get((mk,norm_name(player)),[]) if q['book']=='Dabble'], key=lambda q:q['id'], reverse=True)
                if not board and auto: board = dict(line=auto[0]['line'], source='direct_auto')
                line = board['line'] if board else edge_log.consensus_line(qs) if qs else math.floor(pred['mean'] if pred.get('mean') is not None else pred['line'])+.5
                label = ('Dabble line (auto)' if board.get('source')=='direct_auto' else 'user-entered Dabble line') if board else 'book line' if qs else 'no market line — model line only (not playable as-is)'
                pm = model_over(a,e,pred,line)
                if degenerate(pred): continue
                nv,_,_ = a.prop_consensus(c,e['event_id'],mk,qs[0]['player'] if qs else player,line)
                if nv is None and qs and board:
                    for ref in sorted(qs,key=lambda q:q['line']!=edge_log.consensus_line(qs)):
                        fair,_,_ = a.prop_consensus(c,e['event_id'],mk,ref['player'],ref['line'])
                        if fair is not None:
                            nv = interpolate(lambda ln: model_over(a,e,pred,ln), ref['line'], fair, line)
                            label += ' · interpolated' if nv is not None else ' · incomplete'
                            break
                if qs and nv is None: label += ' · incomplete (no paired book consensus)'
                if pm is None and nv is None: continue
                side = 'over' if (nv if nv is not None else pm) >= .5 else 'under'
                selected_pm = model_side_probability(a,e,pred,line,side,pm)
                q = next((q for q in sorted(qs,key=lambda q: -a.dec_odds(q['price'])) if q['line']==line and q['selection']==side),None)
                out.append(dict(base,id=f"{e['event_id']}:{player}:{mk}:{line}:{side}", player=player,market=mk,line=line,selection=side,projected_stat=pred.get('mean'),vacated_adj=pred.get('vacated_adj',0.),flags=pred.get('flags',[]),predictive_sd=pred.get('predictive_sd'),sample_size=pred.get('sample_size'),team=pred.get('team'),injury_status=pred.get('injury_status'),**{k:pred[k] for k in ('injury_checked','angles','signals','movement','consensus','minutes_trend') if k in pred},p_model=selected_pm,p_market=nv if side=='over' or nv is None else 1-nv,book=q['book'] if q else 'Dabble',price_american=q['price'] if q else None,q=q['id'] if q else None,spread=q.get('spread') if q else None,volume=q.get('volume') if q else None,line_source=label,offer_evidence=dict(origin='model_only_strike' if not board and not qs else 'reference_book_strike' if not board else 'unverified_dabble_board', receipt_id=None, receipt_sha256=None, captured_at=None, native_player_id=None, native_event_id=None, period=None, line=line, side=side, line_type=None, adjusted=None, payout_evidence=None),playable=bool(qs or board) and nv is not None and not float(line).is_integer(), model_confirmed=selected_pm is not None and selected_pm >= .5, incomplete=bool(qs) and nv is None))
            qs = [dict(q) for q in a.latest_quotes(c,e['event_id'])]
            groups = {}
            for q in qs:
                if q['market'].startswith('PROP:'): continue
                groups.setdefault((q['market'],q['selection'],q['line']),[]).append(q)
            gp = None
            for game_date in dict.fromkeys((date,)+a._reg._dates(e)[1:] if a._reg else (date,)):
                gp = runtime.game_prob(game_date,e['league'].upper(),e['home_abbr'],e['away_abbr']) or runtime.game_prob(game_date,e['league'],e['home_abbr'],e['away_abbr'])
                if gp: break
            for (mk,side,line), rows in groups.items():
                q = min(rows,key=lambda q:(a.bookkey(q['book'])[:2],-a.dec_odds(q['price'])))
                pm = gp.get('p_home_win') if gp and mk=='ML' else None
                if pm is not None and side=='away': pm=1-pm
                fair=[a.quote_nv(c,row) for row in rows if row['book'] not in edge_log.DFS and row['book']!='Kalshi']
                fair=[p for p in fair if p is not None]
                consensus=sum(fair)/len(fair) if fair else None
                out.append(dict(base,id='q'+str(q['id']),player=None,market=mk,selection=side,line=line,team=e.get(side+'_abbr'),p_model=pm,p_market=consensus,model_confirmed=pm is not None and pm>=.5,book=q['book'],price_american=q['price'],q=q['id'],line_source='stored quote',playable=consensus is not None,spread=q.get('spread'),volume=q.get('volume')))
    from research.calibration_registry.adapters import observe
    out = [observe(leg) for leg in out]
    for leg in out: projection_gap(leg)
    from engine import injury_gate
    return injury_gate.load().filter([blowout.annotate(l) for l in picks.rank_legs(out) if .03 <= l['p'] <= .97])

def projection_gap(leg):
    """Raw stat gap always means projection minus line, including under selections."""
    mu, line, sd = leg.get('projected_stat'), leg.get('line'), leg.get('predictive_sd')
    margin = mu-line if mu is not None and line is not None else None
    leg.update(projected_stat=mu, projection_margin=margin,
               projection_margin_sd=margin/sd if margin is not None and sd is not None and sd > 0 else None)
    return leg


def api_candidates(a, qs):
    if qs.get('rankings',[''])[0]=='1': return api_rankings(a,qs)
    date = qs.get('date', [datetime.now(a.PT).date().isoformat()])[0]
    datetime.fromisoformat(date)
    league = qs.get('league', [''])[0]
    mode = qs.get('sort', ['balanced'])[0]
    rows=edge_log.enrich(a,candidates(a,date,league))
    edge_log.log_legs(a,[dict(l,ranking_source=mode,page='/api/picks') for l in rows])
    return picks.rank_legs(rows,mode)


def movement(a,c,q,closed=False):
    """Describe cached snapshots only; a lone opening is not a later stage."""
    missing='Opening: missing → Current: missing'+(' → Closing: missing' if closed else '')
    if q is None: return missing,None
    query="SELECT * FROM quotes WHERE event_id=? AND market=? AND selection=? AND book=? AND ifnull(player,'')=ifnull(?,'') {stage} ORDER BY fetched_at {direction},id {direction} LIMIT 1"
    args=(q['event_id'],q['market'],q['selection'],q['book'],q['player'])
    first=c.execute(query.format(stage='AND pregame=1',direction='ASC'),args).fetchone()
    last=c.execute(query.format(stage='',direction='DESC'),args).fetchone()
    current=last if last is not None and (first is None or last['fetched_at']>first['fetched_at']) else None
    def price(row):
        return f"{a.fmt_price(row['price'])} / {row['line'] if row['line'] is not None else '—'}" if row is not None and row['price'] is not None else 'missing'
    p0=a.quote_nv(c,first) if first is not None else None
    p1=a.quote_nv(c,current) if current is not None else None
    delta=None if p0 is None or p1 is None else p1-p0
    text=f"Opening: {price(first)} → Current: {price(current)}"
    if closed:
        closing=c.execute(query.format(stage='AND pregame=1',direction='DESC'),args).fetchone()
        if first is not None and closing is not None and closing['fetched_at']<=first['fetched_at']:
            closing=None
        text+=f" → Closing: {price(closing)}"
    return text+(f' ({delta*100:+.1f} pts)' if delta is not None else ' (no paired snapshot)'),delta

def venue_pool(a, legs, book):
    """Real venue prices, interpolating sportsbook reference at each prop line."""
    result = []; seen=set()
    with a.db() as c:
        for leg in legs:
            rows=[q for q in request_data.quotes(c,leg['event_id']).get((leg['market'],leg['player'] or ''),[]) if q['selection']==leg['selection'] and q['book'].lower()==book.lower()]
            for row in rows:
                q=dict(row); key=(leg['event_id'],leg['player'],leg['market'],leg['selection'],q['line'])
                if key in seen: continue
                if not leg.get('player') and q['line']!=leg['line']: continue
                seen.add(key); market=leg['p_market']; model=leg['p_model']
                if q['line']!=leg['line']:
                    e=dict(c.execute('SELECT * FROM events WHERE event_id=?',(leg['event_id'],)).fetchone())
                    pred=next((p for p in predictions(a,e) if norm_name(p['player'])==norm_name(leg['player']) and 'PROP:'+p['market']==leg['market']),None)
                    fair,_,_=a.prop_consensus(c,leg['event_id'],leg['market'],leg['player'],q['line'])
                    if fair is None and pred and market is not None:
                        fair=interpolate(lambda ln:model_over(a,e,pred,ln),leg['line'],market if leg['selection']=='over' else 1-market,q['line'])
                    if fair is None: continue
                    market=fair if leg['selection']=='over' else 1-fair
                    over=model_over(a,e,pred,q['line']) if pred else None
                    model=model_side_probability(a,e,pred,q['line'],leg['selection'],over)
                candidate=dict(leg,id='venue:'+str(q['id']),q=q['id'],line=q['line'],book=q['book'],price_american=q['price'],decimal=1/a.kfee(q['ask']) if book=='Kalshi' and q.get('ask') is not None else None,p_market=market,p_model=model,ask=q.get('ask'),spread=q['spread'],volume=q['volume'],playable=market is not None)
                if leg.get('player') and q['line'] is not None and float(q['line']).is_integer():
                    # Enrichment restores base_playable; block both flags here.
                    candidate.update(playable=False,base_playable=False,
                                     flags=list(leg.get('flags') or [])+['Integer prop: push/void settlement probability unavailable'])
                candidate=retarget_probabilities(leg,candidate)
                result.append(candidate)
    for leg in result: projection_gap(leg)
    from engine import injury_gate
    return injury_gate.load().filter([blowout.annotate(l) for l in picks.rank_legs(result) if .03<=l['p']<=.97])


@lru_cache(maxsize=1)
def dabble_rules():
    with open(os.path.join(os.path.dirname(__file__),'data','dabble_payouts.json')) as f:
        return json.load(f).get('rules',{})


def valid(legs, dabble=False, complete=False):
    if any(l.get('player') and (l.get('injury_blocked') or l.get('injury_soft_ok') is False) for l in legs): return False
    if any(l.get('ticket_rules') for l in legs) and parlay_rules.ticket_reasons(legs): return False
    if any(str(l.get("book", "")).lower() == "kalshi" for l in legs):
        if parlay_rules.combo_reasons(legs, complete=complete): return False
    if any(not blowout.eligible(l) for l in legs): return False
    if any(sum(x['event_id']==l['event_id'] for x in legs)>int(os.environ.get('PICKS_MAX_PER_GAME','3')) for l in legs): return False
    if any(picks.conflicting(a,b) for i,a in enumerate(legs) for b in legs[i+1:]): return False
    if dabble:
        for i,a in enumerate(legs):
            for b in legs[i+1:]:
                if a.get('team') and a.get('team')==b.get('team') and a['event_id']==b['event_id'] and a['selection']==b['selection']=='over':
                    if {picks._stat(a),picks._stat(b)} in ({'pass_yds','rec_yds'},{'pass_yds','receptions'}): return False
        rules = dabble_rules()
        if len(legs)>rules.get('max_legs',16): return False
        if rules.get('one_stat_per_player',True) and len({norm_name(l['player']) for l in legs}) != len(legs): return False
        if complete and len({l.get('team') for l in legs}-{None,''})<rules.get('min_teams',2): return False
    return True

_joint_cache = {}

def cached_joint(legs, stake, sims):
    key = (tuple(json.dumps(l,sort_keys=True) for l in legs), stake, sims)
    if key not in _joint_cache:
        if len(_joint_cache)>128: _joint_cache.clear()
        _joint_cache[key] = picks.joint_prob(legs,sims=sims)
    return _joint_cache[key]

def select_legs(pool,n,dab):
    pool, _registry_rejected = registry_review(pool)
    chosen=[]
    for leg in sorted(pool,key=lambda l:(l.get('rel_edge') if l.get('rel_edge') is not None else -math.inf,l['p']),reverse=True):
        if not leg.get('playable',True) or leg.get('started') or not .03<=leg['p']<=.97 or leg.get('excluded_reason') or (picks.strong_disagreement(leg) and not leg.get('include_disagreement')): continue
        if valid(chosen+[leg],dab,complete=len(chosen)+1==n): chosen.append(leg)
        if len(chosen)==n: break
    return chosen if len(chosen)==n and valid(chosen,dab,True) else []

def candidate_pool(pool, limit=80):
    """Bound analytics while keeping games represented when many edges tie."""
    groups={}
    for leg in sorted(pool,key=lambda l:l.get('rel_edge') if l.get('rel_edge') is not None else -math.inf,reverse=True):
        groups.setdefault(leg['event_id'],[]).append(leg)
    out=[]
    for index in range(max((len(v) for v in groups.values()),default=0)):
        for group in groups.values():
            if index < len(group): out.append(group[index])
            if len(out)==limit: return out
    return out


def floor_violations(legs,book,mode='all_in',allow_longshot=False):
    from engine.leg_floor import check_slip
    # Existing sportsbook paper views share the conservative owner floor.
    platform='dabble' if book=='Dabble' else 'kalshi'
    return check_slip([dict(l,entry_mode=mode) for l in legs],platform,
                      allow_longshot=allow_longshot)


def prefer_lines(pool,book):
    from engine.leg_floor import prefer_game_lines
    if book=='Dabble': return pool
    lines=[dict(l,game=l.get('event_id')) for l in pool
           if picks._stat(l).upper() in ('ML','SPREAD') and l.get('event_id')]
    return [l for l in pool if picks._stat(l).upper() not in ('ML','SPREAD')]+prefer_game_lines(lines,'kalshi')


def optimize(pool,n,book,mode='all_in',lock=False,stake=5,bankroll=500,sims=20000):
    pool, _registry_rejected = registry_review(pool)
    if book=='Dabble':
        pool=[l for l in pool if l.get('dabble_standard',False)]
    pool=[l for l in pool if (l.get('rel_edge') is None or l['rel_edge']>=l.get('min_edge',-math.inf)) and not (l.get('rel_edge',0) is not None and l.get('rel_edge',0)>.15 and str(l.get('injury_status','')).lower() in ('out','doubtful','questionable'))]
    pool=candidate_pool(prefer_lines(pool,book))
    chosen=select_legs(pool,n,book=='Dabble')
    if not chosen or floor_violations(chosen,book,mode): return [],None
    joint=cached_joint(chosen,stake,sims) if sims else picks_view.independent_joint(chosen)
    return chosen,picks.entry_ev(chosen,book,stake,mode,joint=joint,bankroll=bankroll)

def degenerate(pred):
    if str(pred.get('injury_status','')).lower() in ('out','doubtful','injured'): return True
    if pred.get('mean') is not None and pred['mean'] < .6: return True
    return any(pred.get(k) is not None and pred[k]<v for k,v in
               [('minutes',12),('predicted_minutes',12),('toi',6),('predicted_toi',6),('usage',.05)])

def model_over(a,e,pred,line):
    if e['league']=='nba' and (pred.get('prediction_date') or a._reg):
        reject=getattr(a._reg,'participation_rejection',None)
        if not pred.get('prediction_date') and reject and reject(e,pred['player'],pred['market']) is not None:
            return None
        dates=(pred['prediction_date'],) if pred.get('prediction_date') else dict.fromkeys(a._reg._dates(e)[1:])
        saw_daily=False
        for day in dates:
            payload=runtime._load('nba',day)
            players=payload.get('players',{}) if isinstance(payload,dict) else {}
            raw=players.get(norm_name(pred['player'])) if isinstance(players,dict) else None
            markets=raw.get('markets',{}) if isinstance(raw,dict) else {}
            if not isinstance(markets,dict) or pred['market'] not in markets: continue
            saw_daily=True
            pl=nba_daily_player(payload,e,day,pred['player'],pred.get('prediction_athlete_id'))
            if pl is None: return None
            if line is None: return None
            m=pl.get('markets',{}).get(pred['market'])
            if not isinstance(m,dict) or not m: return None
            receipt=runtime.participation_review('nba',day,pred['player'],pred['market'],payload=payload)
            if receipt is not None and not receipt['resolved']: return None
            # Use the identity-checked object, avoiding a second mutable-file read.
            if runtime.forecast_skip(pl, m, {}): return None
            if m.get('pmf'):
                k=math.floor(line)+1
                over=1. if k<=0 else max(0.,min(1.,1-sum(m['pmf'][:k])))
                under=sum(m['pmf'][:max(0,math.ceil(line))])
                from models.serve_cap import serve_p_or_none
                return over if serve_p_or_none(over) is not None and serve_p_or_none(under) is not None else None
            q=m.get('quantiles')
            if q:
                n=len(q);below=sum(v<=line for v in q)
                return max(.5/(n+1),min(1-.5/(n+1),1-(below+.5)/(n+1)))
            return None
        if pred.get('prediction_date') or saw_daily: return None
    if pred.get('prediction_date'):
        return runtime.p_over(e['league'],pred['prediction_date'],pred['player'],pred['market'],line)
    return a._reg.prop_prob(e,pred['market'],line,pred['player']) if a._reg else None

def model_side_probability(a,e,pred,line,selection,over):
    """Strict side win probability; equality at an integer strike is a push."""
    if selection not in ('over','under'):
        raise ValueError('Unknown prop selection')
    if selection == 'over' or over is None:
        return over
    if float(line).is_integer():
        over = model_over(a,e,pred,math.nextafter(float(line),-math.inf))
    return None if over is None else 1-over

def retarget_probabilities(source,target):
    """A new prop strike cannot inherit another contract's probability receipt."""
    if not source.get('player') or source.get('line') == target.get('line'):
        return target
    fields = {'raw_model_prob','raw_p','model_p','model_prob','model_probability',
              'hit_prob','prob','cal_p','market_nv','market_nv_used','market_prob',
              'fair_prob','comparator_probabilities','capture_probabilities',
              'entry_snapshot_json','raw_probability','delivery_probability',
              'real_ticket_eligible','probability_label','probability_interval',
              'uncertainty_validated','validation_gate_passed','model_incumbent',
              'probability','model_confirmed','offer_evidence','leg_key','pick_id',
              'alternate_source_evidence'}
    copied = {k:v for k,v in source.items() if k in fields or k.startswith('registry_')}
    if not copied:
        return target
    out=dict(target)
    for k in copied:
        out.pop(k,None)
    out['alternate_source_evidence']=copy.deepcopy(dict(
        contract={k:source.get(k) for k in ('league','event_id','player','market','selection','line')},
        probabilities={k:source.get(k) for k in ('p_model','p_market','p')},fields=copied))
    out['entry_snapshot_json']=json.dumps(
        dict(alternate_source_evidence=out['alternate_source_evidence']),sort_keys=True)
    if 'model_confirmed' in copied:
        p=out.get('p_model')
        out['model_confirmed']=type(p) in (int,float) and math.isfinite(p) and .5<=p<=1
    if 'offer_evidence' in copied:
        out['offer_evidence']=dict(origin='unverified_alternate_strike',
            receipt_id=None,receipt_sha256=None,captured_at=None,
            native_player_id=None,native_event_id=None,period=None,
            line=out.get('line'),side=out.get('selection'),line_type=None,
            adjusted=None,payout_evidence=None)
    if any(k.startswith('registry_') for k in copied):
        from research.calibration_registry.adapters import observe
        out=observe(out)
    return out

def interpolate(over,book_line,fair,target):
    """Translate a half-point CDF only when its paired anchor can be matched."""
    if any(type(v) not in (int,float) or not math.isfinite(v)
           for v in (book_line,fair,target)): return None
    # Integer odds may condition on no push; they cannot anchor this binary CDF.
    if not 0 < fair < 1 or any(v % 1 != .5 for v in (book_line,target)): return None
    def survival(x):
        # Continuous location shift of the model count CDF; interpolate adjacent
        # half-point thresholds so a paired book probability is matched exactly.
        low=math.floor(x-.5)+.5
        try: p0,p1=over(low),over(low+1)
        except (ArithmeticError,ValueError): return None
        if any(type(p) not in (int,float) or not math.isfinite(p) or not 0 <= p <= 1
               for p in (p0,p1)) or p1 > p0: return None
        return p0+(x-low)*(p1-p0)
    lo,hi=-10000.,10000.
    lower=upper=None
    for _ in range(42):
        shift=(lo+hi)/2
        p=survival(book_line-shift)
        if p is None: return None
        if p<fair: lo,lower=shift,p
        else: hi,upper=shift,p
    shift=(lo+hi)/2
    # Search witnesses establish the bracket without new extreme-tail queries.
    if lower is None: lower=survival(book_line-max(-10000.,shift-1))
    if upper is None or upper==fair: upper=survival(book_line-min(10000.,shift+1))
    if lower is None or upper is None or not lower < fair < upper: return None
    anchor=survival(book_line-shift)
    if anchor is None or abs(anchor-fair)>1e-8: return None
    return survival(target-shift)


def save_line(a,form):
    line=float(form['line'][0])
    if not math.isfinite(line) or line<0: raise ValueError('Invalid Dabble line')
    date=form['date'][0];datetime.fromisoformat(date)
    player=form['player'][0];market=form['market'][0].replace('PROP:','');league=form['league'][0]
    if league not in a.LEAGUES or market not in set(ALIASES.values()): raise ValueError('Unknown league or market')
    with a.db() as c: c.execute("INSERT OR REPLACE INTO dabble_lines(date,league,player,market,line,created_at,source) VALUES(?,?,?,?,?,?,?)",(date,league,player,market,line,datetime.now(timezone.utc).isoformat(),'manual'))
    return 'Saved Dabble line'

def inline_line(a,l):
    if not l.get('player'): return '<td>—</td>'
    date=datetime.fromisoformat(l['start_utc']).astimezone(a.PT).date().isoformat()
    fields=dict(date=date,league=l['league'],player=l['player'],market=l['market'])
    return '<td><form method=post action=/picks/dabble_line>'+''.join(f'<input type=hidden name="{k}" value="{a.E(v)}">' for k,v in fields.items())+f'<input aria-label="Dabble line" name=line type=number step=.5 min=0 value="{l["line"]}" style="width:5em"><button>Save</button></form></td>'

def save_board(a,form):
    date=form['date'][0]; league=form.get('league',[''])[0]
    good,bad=parse_dabble_board(form.get('board',[''])[0]); matches={}
    for e in events(a,date,league):
        for p in predictions(a,e): matches[(norm_name(p['player']),p['market'])]=(e['league'],p['player'])
    count=0
    with a.db() as c:
        for row in good:
            match=matches.get((norm_name(row['player']),row['market']))
            if not match: bad.append(f"{row['player']}, {row['market']}, {row['line']}"); continue
            c.execute('INSERT OR REPLACE INTO dabble_lines(date,league,player,market,line,created_at) VALUES(?,?,?,?,?,?)',(date,*match,row['market'],row['line'],datetime.now(timezone.utc).isoformat()));count+=1
    return f'Saved {count} Dabble lines. Unmatched lines: '+('; '.join(bad) if bad else 'none')

def table(a,legs,edges=False):
    legs=legs[:80]
    edge_log.log_legs(a,legs)
    rows=[]
    with a.db() as c:
        for i,l in enumerate(legs,1):
            edge=None if l['p_model'] is None or l['p_market'] is None else l['p_model']-l['p_market']
            move,clv='',None
            if l.get('q'):
                q=c.execute('SELECT * FROM quotes WHERE id=?',(l['q'],)).fetchone();move,_=movement(a,c,q)
                if l['closed']:
                    closing=c.execute("SELECT * FROM quotes WHERE event_id=? AND market=? AND selection=? AND book=? AND line IS ? AND ifnull(player,'')=ifnull(?,'') AND pregame=1 ORDER BY fetched_at DESC,id DESC LIMIT 1",(q['event_id'],q['market'],q['selection'],q['book'],q['line'],q['player'])).fetchone()
                    close=a.quote_nv(c,closing) if closing else None
                    opening=c.execute("SELECT * FROM quotes WHERE event_id=? AND market=? AND selection=? AND book=? AND line IS ? AND ifnull(player,'')=ifnull(?,'') AND pregame=1 ORDER BY fetched_at,id LIMIT 1",(q['event_id'],q['market'],q['selection'],q['book'],q['line'],q['player'])).fetchone()
                    open_nv=a.quote_nv(c,opening) if opening else None
                    clv=None if close is None or open_nv is None else close-open_nv
            vals=[i,leg_name(l), l['line'],l['book'],a.pct(l['p_market']),a.pct(edge),a.pct(l['p']),signed_pct(l['ev']),l['confidence'],l['source']+' · '+l.get('calibration_source','')+' · paper-only · '+('model-confirmed · ' if l.get('model_confirmed') else '')+l['line_source']+' · '+l.get('probability_label','UNSUPPORTED · diagnostic forecast only')+liquidity(l),move,a.pct(clv) if l['closed'] else 'pending']
            extra=[l.get('venue','—'),a.pct(l.get('venue_implied')),l.get('book_line'),l.get('agree_books',0),l.get('evidence_count',0),a.pct(l.get('fair_prob')),('—' if l.get('abs_edge') is None else f"{l['abs_edge']*100:+.2f} pts"),signed_pct(l.get('rel_edge')),' · '.join(l.get('flags',[]))]
            if picks_view.probability(l) is None:
                vals[6]='unsupported';vals[7]='unsupported'
                extra[6]='unsupported';extra[7]='unsupported'
            vals+=extra+[round(l[k],3) if l.get(k) is not None else '—' for k in ('projected_stat','projection_margin','projection_margin_sd')]
            vals.append(blowout.label(l))
            rows.append('<tr>'+''.join('<td'+(' title="'+a.E(picks.uncertainty_components(l)[1])+'"' if j==8 else '')+'>'+a.E(str(v if v is not None else '—'))+'</td>' for j,v in enumerate(vals))+inline_line(a,l)+'</tr>')
    heads=['#','Leg','Line','Book','Market','Model edge (unproven)','Model %','Paper EV','Confidence','Source / model status','Line movement','CLV (open → close, same line)']
    heads+=['Target venue','Dabble / venue implied','Book line','Books agreeing','Evidence count','Shrunk fair','Absolute model edge (unproven, pts)','Relative model edge (unproven)','Flags','Projection','Proj − line','Gap / SD','Dabble line']
    heads += ['Blowout risk']
    return '<label class=column-toggle><input type=checkbox data-all-columns>Show all columns</label><div class="tw technical-columns" style="overflow-x:auto"><table class="tbl sortable"><thead><tr>'+''.join('<th>'+s+'</th>' for s in heads)+'</tr></thead><tbody>'+(''.join(rows) or '<tr><td colspan=13>No stored candidates for this date. Load game data and props, or paste a matching Dabble board.</td></tr>')+'</tbody></table></div>'

def ticket_payout_summary(a, n, mode, stake):
    table = dabble_payouts.tables().get(mode, {}).get(n)
    payouts = {0: table} if mode == 'all_in' and table is not None else table
    body = '<article class=card><h3>Saved Dabble payout · '+str(n)+' legs</h3>'
    body += '<p role=alert class=warnbox>Confirm partial-hit multipliers in Dabble app. '+a.E(dabble_payouts.payout_notice(n, mode))+'</p>'
    if not payouts:
        return body+'<p>PLACEHOLDER — multiplier unknown · payout unknown · EV unknown</p></article>'
    body += f'<p>Stake ${stake:.2f} · standard 1.0x picks assumed · $50,000 payout cap</p><table><tr><th>Hits</th><th>Dabble multiplier</th><th>Gross payout</th></tr>'
    for misses, multiplier in sorted(payouts.items()):
        body += f'<tr><td>{n-misses}/{n}</td><td>{multiplier:g}x</td><td>${min(50000, stake*multiplier):,.2f}</td></tr>'
    return body+'</table></article>'


def ticket_rule_pool(a, pool, dabble=False, limit=80):
    """Ticket-only admission audit; never infer Kalshi evidence from Dabble prices."""
    pool, registry_rejected = registry_review(pool)
    accepted, rows = [], []
    for leg in registry_rejected:
        rows.append('<tr><td>'+a.E(leg_name(leg))+'</td><td>unsupported</td><td>FAIL · shared registry</td><td>'+a.E('; '.join(leg['registry_reasons']))+'</td></tr>')
    for leg in pool:
        ok, reasons = parlay_rules.admit(leg)
        if leg.get('excluded_reason'):
            reasons = reasons + [str(leg['excluded_reason'])]
            ok = False
        if dabble and not leg.get('dabble_standard'):
            reasons = reasons + ['Standard Dabble multiplier not established']
            ok = False
        if ok:
            accepted.append(leg)
        badge = 'ADMIT' if ok else 'FAIL · excluded'
        if limit is not None and len(rows) >= limit: continue
        rows.append('<tr><td>'+a.E(leg_name(leg))+'</td><td>'+a.pct(leg.get('p_model'))+'</td><td>'+badge+'</td><td>'+a.E('; '.join(reasons) or 'Passes parlay_rules.admit')+'</td></tr>')
    html = '<details open><summary>Ticket rule admission</summary><p>parlay_rules requires Model ≥ 89%, Kalshi ask evidence and confirmed prop lineup evidence. Missing evidence fails admission; tickets are never padded with rejected legs.</p><table><tr><th>Leg</th><th>Model %</th><th>Rule badge</th><th>Reason</th></tr>'+''.join(rows)+'</table></details>'
    if limit is not None and len(pool)>limit:
        html += f'<p>Showing {limit} of {len(pool)} admission rows; all candidates were checked.</p>'
    return accepted, html


def ticket(a,legs,r,book,mode,n):
    legs, registry_rejected = registry_review(legs)
    if registry_rejected:
        return '<article class=card><h3>No certified ticket</h3><p>Shared registry: unsupported selected-policy or offer evidence; joint chance, executable price and EV unknown.</p></article>'
    if legs and floor_violations(legs,book,mode):
        return '<article class=card><h3>No eligible ticket</h3><p>Leg probability floor not met.</p></article>'
    if legs: legs=edge_log.enrich(a,legs,book,len(legs),mode if book=='Dabble' else 'hedge')
    edge_log.log_ticket(a,legs,r,book,mode)
    title=f'{book} {mode.upper()} - {len(legs)} legs'
    if not legs: return '<article class=card><h3>'+title+'</h3><p>No admitted ticket available; ticket awaiting stored evidence. Selected legs: 0. Joint hit chance: unknown · EV: unknown.</p></article>'
    incomplete=len(legs)!=n or not valid(legs,book=='Dabble',True) or any(not l['playable'] or l['started'] for l in legs)
    if picks.implausible_pricing(r): incomplete=True
    payload=dict(include_disagreement=any(l.get('include_disagreement') for l in legs),book=book,mode=mode,legs=legs,p_joint=r['p_joint'],ev=r['ev'],stake=r.get('stake',5))
    slip=[dict(kind='dabble' if book=='Dabble' else 'line',q=None if book=='Dabble' else l.get('q'),ev=l['event_id'],league=l['league'],start=l['start_utc'],player=l['player'],stat=l['market'].replace('PROP:',''),line=l['line'],side=l['selection'],title=leg_name(l),sub=l['game_label']+' · '+book,price=None if book=='Dabble' else l['price_american'],nv=l['p_market'],model=l['p_model']) for l in legs]
    bars=[];dist=r['miss_count_dist']; payouts=r['payouts']; any_return=sum(p for k,p in enumerate(dist) if payouts.get(k,0)>0) if payouts else None
    for k,p in enumerate(dist):
        y=k*23+18
        bars.append(f'<text x="0" y="{y}" fill="currentColor">{len(legs)-k}/{len(legs)}</text><rect x="55" y="{y-12}" width="{350*p}" height="14" fill="#9d82ff"/><text x="420" y="{y}" fill="currentColor">{p:.1%} · {dabble_payouts.payout_text(payouts,k,r.get("stake",5))}</text>')
    body=f'<article class=card><h3>{title}</h3><p>paper / unproven vs closing lines</p><p>{"Exploratory / incomplete — constraints or playable lines unavailable" if incomplete else "Suggested forecast · heuristic search, no guarantee"}</p><p>P(all {len(legs)}) {a.pct(r["p_joint"])} · Independent {a.pct(r["p_independent"])} · Expected payout {a.usd(r["expected_return"]) if r["expected_return"] is not None else "unknown"} · Paper EV {signed_pct(r["ev"])} · Independent paper EV {signed_pct(r["independent_ev"])} · P(any return) {a.pct(any_return)} · P(profit) {a.pct(r["p_profit"])}</p><p class=muted>Gaussian copula: {r.get("sims", 20000):,} simulations; assumed correlations. Rare top-tier outcomes make simulated EV noisy. Verify the actual entry payout.</p><svg role=img aria-label="Full hit distribution and payouts" viewBox="0 0 620 {len(dist)*23+10}">'+''.join(bars)+'</svg>'
    if book=='Dabble': body+='<p role=alert class=warnbox>'+a.E(dabble_payouts.payout_notice(len(legs),mode))+'</p>'
    if picks.implausible_pricing(r): body+='<p role=alert style="color:#ff3333">implausible — check pricing</p>'
    body+=f'<p class=muted>All-hit Monte Carlo SE: {a.pct(r["se"])}. Flags: {a.E(", ".join(r["flags"])) or "none"}. Confidence tiers describe probability only.</p>'
    if book=='Bovada' and len({l['event_id'] for l in legs})<len(legs): body+='<p>Bovada SGP pricing differs; joint prob via correlation sim</p>'
    body+=ticket_rule_pool(a,legs,book=='Dabble')[1]
    body+=table(a,legs)
    body+=f'<button type=button data-ticket="{a.leg_attr(slip)}">Add ticket to slip</button> <form method=post action=/picks/lock class=ticket-lock><input type=hidden name=ticket value="{a.leg_attr(payload)}"><button>Lock ticket as forecast</button></form></article>'
    return body

_render_cache = {}
_candidate_cache = {}
_enriched_cache = {}


def view_candidates(a, date, league):
    # Only page views opt into the bounded feed snapshot. APIs and lock validation
    # continue reading current candidates. Copies isolate enrichment and filters.
    revision = request_data.once('view_revision', lambda: None)
    if revision is None: return candidates(a, date, league)
    key = (revision, date, league)
    now = time.monotonic()
    cached = _candidate_cache.get(key)
    if cached and now-cached[0] < 90 and datetime.now(timezone.utc).isoformat() < cached[2]:
        request_data.once('view_built_at', lambda: cached[0])
        return copy.deepcopy(cached[1])
    rows = candidates(a, date, league)
    starts = [l['start_utc'] for l in rows if not l.get('started')]
    if len(_candidate_cache) >= 16: _candidate_cache.clear()
    request_data.once('view_built_at', lambda: now)
    _candidate_cache[key] = (now, copy.deepcopy(rows), min(starts, default='9999'))
    return rows


def view_legs(a, date, league, venue, n, mode):
    revision = request_data.once('view_revision', lambda: None)
    if revision is None:
        return edge_log.enrich(a,candidates(a,date,league),venue,n,mode)
    key = (revision,date,league,venue,n,mode)
    now = time.monotonic()
    cached = _enriched_cache.get(key)
    if cached and now-cached[0] < 90 and datetime.now(timezone.utc).isoformat() < cached[2]:
        request_data.once('view_built_at', lambda: cached[0])
        return copy.deepcopy(cached[1])
    rows = edge_log.enrich(a,view_candidates(a,date,league),venue,n,mode)
    starts = [l['start_utc'] for l in rows if not l.get('started')]
    if len(_enriched_cache) >= 16: _enriched_cache.clear()
    _enriched_cache[key] = (request_data.once('view_built_at', lambda: now),copy.deepcopy(rows),min(starts,default='9999'))
    return rows


@request_data.scoped
def view(a, qs, flash=''):
    with a.db() as c:
        # Feed updates are coalesced for 90s; explicit board/ticket/state edits invalidate.
        revision = None
        boards = tuple(tuple(r) for r in c.execute('SELECT * FROM dabble_lines ORDER BY date,league,player,market'))
        news = c.execute('SELECT max(id) FROM news_log').fetchone()[0]
        tickets = c.execute('SELECT max(id) FROM tickets').fetchone()[0]
        event_state = tuple(tuple(r) for r in c.execute('SELECT event_id,start_utc,completed,state FROM events ORDER BY event_id'))
    from recorder.storage import path as snapshot_path
    sp=snapshot_path()
    from engine import injury_gate
    snapshot_revision=(str(sp), injury_gate.load().cache_key())
    key = (picks_view.evidence_revision(), snapshot_revision, a.DB, datetime.now(a.PT).date().isoformat(), repr(sorted(qs.items())), flash, revision, boards, news, tickets, event_state)
    now = time.monotonic()
    cached = _render_cache.get(key)
    if cached and now-cached[0] < 90 and datetime.now(timezone.utc).isoformat() < cached[2]:
        return cached[1]
    request_data.once('view_revision', lambda: key[:4]+key[6:])
    result = _view(a, qs, flash)
    # Do not serve a pregame ticket after the first event starts.
    with a.db() as c:
        start = c.execute('SELECT min(start_utc) FROM events WHERE start_utc>?', (datetime.now(timezone.utc).isoformat(),)).fetchone()[0]
    if len(_render_cache) >= 64: _render_cache.clear()
    _render_cache[key] = (request_data.once('view_built_at', lambda: now), result, start or '9999')
    return result

@request_data.scoped
def _view(a,qs,flash=''):
    today=datetime.now(a.PT).date();date=qs.get('date',[today.isoformat()])[0]
    try: datetime.fromisoformat(date)
    except ValueError: date=today.isoformat()
    league=qs.get('league',qs.get('sport',['']))[0];league=league if league in a.LEAGUES else ''
    book=qs.get('book',['Dabble'])[0];book=book if book in ('Dabble','Kalshi','Bovada') else 'Dabble'
    mode=qs.get('mode',qs.get('style',['hedge']))[0]
    allowed=('hedge','all_in') if book=='Dabble' else ('lock','core','moonshot')
    if mode not in allowed: mode=allowed[0]
    default=13 if mode in ('hedge','moonshot') else 12 if mode=='all_in' else 2 if mode=='lock' else 6
    try:n=int(qs.get('size',[str(default)])[0])
    except ValueError:n=default
    lo,hi={'hedge':(3,16),'all_in':(2,12),'lock':(2,3),'core':(3,6),'moonshot':(12,16)}[mode];n=max(lo,min(hi,n))
    stake=number(qs,'stake',5); bankroll=number(qs,'bankroll',500)
    legs=view_legs(a,date,league,book if 'book' in qs else None,n,mode if book=='Dabble' else 'hedge')
    try: min_edge=float(qs.get('min_edge',['.08'])[0])
    except ValueError: min_edge=.08
    if min_edge not in (0,.04,.08,.15): min_edge=.08
    legs=[dict(l,include_disagreement=qs.get('include_disagreement',[''])[0]=='1') for l in legs]
    if qs.get('model_filter',[''])[0]=='confirmed': legs=[l for l in legs if l.get('model_confirmed')]
    ranking=qs.get('sort',['balanced'])[0]
    if ranking not in ('balanced','probability','margin','margin_sd'): ranking='balanced'
    if ranking != 'balanced': legs=picks.rank_legs(legs,ranking)
    shown=[l for l in legs if l.get('rel_edge') is not None and l['rel_edge']>=min_edge and l['playable'] and not l.get('excluded_reason')]
    ticket_legs=filter_view_legs(legs,{k:v for k,v in qs.items() if k!='min_edge'})
    legs=filter_view_legs(legs,qs)
    shown=[l for l in shown if l in legs]
    excluded=[l for l in legs if l.get('excluded_reason')]
    edges=qs.get('view',[''])[0]=='edges'
    comparison_panel=''
    body=flash+'<div class="card warnbox">Models are testing. Dabble lines are set near 50/50: per-pick accuracy of 55%+ is needed for big EV and is not proven. Analytics only; no wagering or payments.</div>'
    if book=='Dabble': body+='<p role=alert class=warnbox>'+a.E(dabble_payouts.payout_notice(n,mode))+'</p><p>'+a.E(dabble_payouts.label(n,mode))+' · per-pick break-even under independence</p>'
    from urllib.parse import urlencode
    def link(**updates):
        params={k:v[0] for k,v in qs.items()};params.update(updates)
        return '/picks?'+a.E(urlencode(params))
    body+='<form class="card filter-bar" method=get action=/picks><div class=filter-chips>'
    for d,label in ((today,'Today'),(today+timedelta(days=1),'Tomorrow')):
        body+=f'<a class="chip {"on" if str(d)==date else ""}" href="{link(date=str(d))}">{label}</a>'
    for lg in ('','nfl','nba','nhl','mlb'):
        body+=f'<a class="chip {"on" if league==lg else ""}" href="{link(league=lg)}">{lg.upper() or "All"}</a>'
    body+='</div><details class=more-filters open><summary>Filters &amp; ticket settings</summary><div class=fgrid>'
    for key,v in [('date',date),('league',league)]: body+=f'<input type=hidden name={key} value="{a.E(str(v))}">'
    choices={'book':(['Dabble','Kalshi','Bovada'],book),'mode':(['hedge','all_in','lock','core','moonshot'],mode),'min_edge':([0,.04,.08,.15],min_edge),'model_filter':(['all','confirmed'],qs.get('model_filter',['all'])[0]),'sort':(['balanced','probability','margin','margin_sd'],ranking)}
    for key,(options,current) in choices.items():
        body+='<label>'+key.replace('_',' ').title()+'<select name='+key+'>'+''.join(f'<option value="{v}" {"selected" if str(v)==str(current) else ""}>{v}</option>' for v in options)+'</select></label>'
    markets=sorted({l['market'].removeprefix('PROP:') for l in legs})
    body+='<label>Market/stat<input name=market list=markets value="'+a.E(qs.get('market',[''])[0])+'" placeholder="All markets"><datalist id=markets>'+''.join('<option value="'+a.E(m)+'">' for m in markets)+'</datalist></label>'
    for key,v in [('size',n),('stake',stake),('bankroll',bankroll),('top',view_top(qs))]:body+=f'<label>{key.title()}<input name={key} type=number step=any value="{v}"></label>'
    for key,label in [('include_market_only','Include market only'),('include_disagreement','Include strong model disagreements (Low confidence)')]:body+=f'<label><input type=checkbox name={key} value=1 {"checked" if qs.get(key,[""])[0]=="1" else ""}>{label}</label>'
    body+='<label><input type=checkbox name=view value=edges '+('checked' if edges else '')+'>Model-vs-line discrepancies</label>'
    if qs.get('tickets',[''])[0]=='1':body+='<input type=hidden name=tickets value=1>'
    body+='<div class=filter-actions><button class="btn primary">Apply filters</button><button class=btn name=tickets value=1>Build ticket</button></div></div></details><div class=filter-chips><span class=muted>Ticket style</span>'
    tickets_on=qs.get('tickets',[''])[0]=='1'
    for label,size,target,style in [('Singles',n,book,mode),('Lock 2',2,'Bovada','lock'),('Core 6',6,'Bovada','core'),('10-leg',10,'Dabble','hedge'),('12-leg',12,'Dabble','hedge'),('16-leg',16,'Dabble','hedge')]:body+=f'<a class="chip {"on" if (label=="Singles" and not tickets_on) or (tickets_on and label!="Singles" and size==n and target==book and style==mode) else ""}" href="{link(tickets="0" if label=="Singles" else "1",size=size,book=target,mode=style)}">{label}</a>'
    body+='</div></form><div class=kpis>'
    for label,count in [('Candidates',len(legs)),('Playable',sum(bool(l.get('playable')) for l in legs)),('Model-supported',sum(l.get('p_model') is not None for l in legs)),('Unsupported',sum(picks_view.probability(l) is None for l in legs)),('Excluded',len(excluded))]:body+=f'<div class=kpi><div class=kl>{label}</div><div class=kv>{count}</div></div>'
    body+='</div><details><summary>Paste Dabble board</summary>'+f'<form method=post action=/picks/board><input type=hidden name=date value="{a.E(date)}"><input type=hidden name=league value="{league}"><textarea name=board rows=5 aria-label="Dabble board"></textarea><button>Save board</button></form></details>'
    from urllib.parse import urlencode
    lazy={k:v[0] for k,v in qs.items()};lazy['tickets']='1';lazy['size']=str(n)
    body+='<!--TICKETS-->' if qs.get('tickets',[''])[0]=='1' else '<article class=card><h2>Ticket view · Lock / Core / Moonshot / 10 / 12 / 16 legs</h2><p>Default ticket comparisons assume independence. Load simulations and all six builds on demand.</p><a class="btn primary" href="/picks?'+a.E(urlencode(lazy))+'">Load ticket builds and dependency analysis</a></article>'
    evidence=view_evidence(a,legs,n,mode,stake)
    ranked=picks_view.rankings(evidence,stake,view_top(qs),qs.get("include_market_only",[""])[0]=="1")
    for source in ('most_likely','best_value'):
        edge_log.log_legs(a,[dict(l,ranking_source=source) for l in ranked[source]])
    with a.db() as c:
        for l in ranked['most_likely']+ranked['best_value']:
            if l.get('q'):
                q=c.execute('SELECT * FROM quotes WHERE id=?',(l['q'],)).fetchone()
                if q:
                    l['movement']=movement(a,c,q,closed=bool(l.get('closed')))[0]
    body+=picks_view.render_rankings(ranked,view_alternates(a,ranked['most_likely']+ranked['best_value'],n,mode,stake,limit=None if qs.get('details',[''])[0]=='1' else 5),stake)
    body+='<p class=muted>Up to five alternate lines per pick. <a href="'+link(details='1')+'">Load all alternate lines and detailed tables</a>. Stored views refresh within 90 seconds.</p>'
    body+=picks_view.render_changes(snapshot_changes(a,date,league))
    if edges:
        body+=news_table(a)
        body+='<h2>Model-vs-line discrepancies</h2><p>Model edge (unproven) = model − market. CLV uses the first captured pregame snapshot to the last pregame snapshot at the same book and line; pending until final.</p>'+table(a,([l for l in legs if l['playable'] or l.get('incomplete')] if ranking != 'balanced' else sorted([l for l in legs if l['playable'] or l.get('incomplete')],key=lambda l:abs(l['p_model']-l['p_market']) if l['p_model'] is not None and l['p_market'] is not None else -1,reverse=True)),True)
    else:
        pool=[dict(l,book='Dabble',price_american=None,decimal=None) for l in ticket_legs if l['player'] and l['playable'] and not l['started']] if book=='Dabble' else venue_pool(a,ticket_legs,book)
        pool=edge_log.enrich(a,pool,book,n,mode if book=='Dabble' else 'hedge')
        pool=[dict(l,min_edge=min_edge) for l in pool if qs.get('tickets',[''])[0]=='1' or not l.get('excluded_reason')]
        if qs.get('tickets',[''])[0]=='1':
            pool, rule_audit = ticket_rule_pool(a,pool,book=='Dabble')
            pool = [dict(l, ticket_rules=True) for l in pool]
            body += rule_audit
            if book=='Dabble': body += ticket_payout_summary(a,n,mode,stake)
        def build(*args,**kwargs):
            if qs.get('tickets',[''])[0]!='1' or 'size' not in qs: kwargs['sims']=0
            return optimize(*args,**kwargs)
        builds=[]
        for label,size in ([('Lock',2),('Core',6),('Moonshot',12),('10-leg',10),('12-leg',12),('16-leg',16)] if qs.get('tickets',[''])[0]=='1' else []):
            build_mode='all_in' if size==2 else 'hedge' if book=='Dabble' and (size>12 or mode=='hedge') else 'all_in'
            build_pool=edge_log.enrich(a,pool,book,size,build_mode)
            built=analysis_build(build_pool,size,book,min_edge,lock=label=='Lock',fallback=size>=10,mode=build_mode)
            if built:
                result=picks.entry_ev(built,book,stake,build_mode,joint=picks_view.independent_joint(built),bankroll=bankroll)
                built=[dict(l,ticket_ev=result['ev'],ranking_source=label) for l in built]
                edge_log.log_ticket(a,built,result,book,build_mode)
            builds.append((label,built))
        if builds: body=body.replace('<!--TICKETS-->','<section class=tickets-top>'+picks_view.render_tickets(builds,pool,stake)+'</section>',1) if '<!--TICKETS-->' in body else body+picks_view.render_tickets(builds,pool,stake)
        if book=='Dabble':
            comparisons=[]
            for cm,sizes in ([('hedge',range(3,17)),('all_in',range(2,13))] if qs.get('details',[''])[0]=='1' else [(mode,(n,))]):
                for size in sizes:
                    cl,cr=build(pool,size,book,cm,stake=stake,bankroll=bankroll,sims=4000)
                    if cr: edge_log.log_ticket(a,cl,cr,book,cm)
                    comparisons.append((size,cm,cr))
            strong=sum(l['p']>=.55 for l in pool)
            eligible=[x for x in comparisons if x[2] is not None and x[2].get('recommended_eligible',False) and (strong>=13 or x[0]<=max(2,min(12,strong)))]
            if eligible:
                best=max(eligible,key=lambda x:x[2]['log_growth'])
                body+=f'<p>Recommended: {best[0]}-leg {best[1].upper()} by expected log growth.</p>'
                if 'size' not in qs:
                    body=body.replace(f'value={n}></label><label>Stake',f'value={best[0]}></label><label>Stake')
                    body=body.replace(f'value="{mode}" selected',f'value="{mode}"')
                    body=body.replace(f'value="{best[1]}" >',f'value="{best[1]}" selected>')
                    n,mode=best[:2]
            if strong<13: body+='<p>play fewer legs rather than padding with ~52% legs</p>'
            body+='<p>16-pick Hedge is a lottery-style entry best kept at &lt;= $5 because of the cap. Select size 16 / Hedge to view.</p>'
            comparison_panel='<details><summary>13 vs 16 Hedge comparison</summary><article class=card><h2>13 vs 16 Hedge · $50,000 cap; 16H full top payout only at stakes ≤ $5</h2>'+comparison_table([x for x in comparisons if x[1]=='hedge' and x[0] in (13,16)])+'</article></details>'
            comparison_panel+='<details><summary>All ticket sizes</summary>'+comparison_table(comparisons)+'</details>'
        chosen,r=build(pool,n,book,mode if book=='Dabble' else 'all_in',mode=='lock',stake,bankroll)
        if not chosen:
            counts={lg:sum(l['league']==lg and l['playable'] and not l['started'] and bool(l['player']) for l in legs) for lg in ('nba','nhl','nfl','mlb')}
            largest=max((k for k in range(2,17) if select_legs(pool,k,book=='Dabble')),default=0)
            body+='<p>Need lines: review rule failures and the saved Dabble board; use a smaller size when evidence is insufficient</p><p>Playable legs: '+a.E(str(counts))+f'. Largest fillable entry: {largest} legs.</p>'
        body+=ticket(a,chosen,r,book,mode,n)
        body+='<p class=muted>Kalshi: prefer resting limit orders on liquid rungs; taker fee included in prices. Products of real single-leg quotes are hypothetical combo prices. Same-game parlays at books are priced differently. Research caution: Kalshi combinations above five legs may be overpriced by roughly 3% per leg; this is a heuristic, not a measured adjustment here. LOCK is a mode name, never a guarantee.</p>'
        locks,lr=build([l for l in legs if l.get('decimal') and l.get('rel_edge') is not None and l['rel_edge']>=min_edge and not l.get('excluded_reason')],2,'sportsbook','all_in',True,sims=4000)
        body+=comparison_panel+'<details><summary>Rollover LOCK tickets</summary>'
        if lr:
            roll=picks.rollover_plan(1,[dict(lr,legs=locks)]*3,sims=2000,target=10) if qs.get('tickets',[''])[0]=='1' and 'size' in qs else None
            body+='<div class=card><h3>Rollover LOCK tickets</h3><p>Rolling tickets forward changes variance, not edge. All balance is at risk at each step; cross-ticket independence is assumed.</p>'+(roll_table(roll,3) if roll else '<p>Load ticket builds with a size for rollover simulation.</p>')+'</div>'
        else: body+='<div class=card><h3>Rollover LOCK tickets</h3><p>Rolling tickets forward changes variance, not edge. Awaiting priced legs to simulate.</p></div>'
        body+='</details>'
        if book=='Dabble':
            body+='<details><summary>Kalshi / Bovada alternatives</summary>'
            for target in ('Kalshi','Bovada'):
                alternatives=edge_log.enrich(a,venue_pool(a,candidate_pool(legs),target),target)
                alternatives=[dict(l,min_edge=min_edge) for l in alternatives if l.get('rel_edge') is not None and l['rel_edge']>=min_edge and not l.get('excluded_reason')]
                alt,ar=build(alternatives,2,target,'all_in',stake=stake,bankroll=bankroll,sims=4000)
                body+=ticket(a,alt,ar,target,'lock',2)
            body+='</details>'
        if book=='Dabble':
            # Default legs already have automatic venue enrichment for these terms.
            if 'book' in qs: legs=edge_log.enrich(a,legs,None,n,mode)
            shown=[l for l in legs if l.get('rel_edge') is not None and l['rel_edge']>=min_edge and l['playable'] and not l.get('excluded_reason')]
            excluded=[l for l in legs if l.get('excluded_reason')]
        if ranking != 'balanced': shown=picks.rank_legs(shown,ranking)
        body+='<details><summary>Ranked picks</summary>'+(table(a,shown) if qs.get('details',[''])[0]=='1' else '<a href="'+link(details='1')+'">Load ranked picks</a>')+'</details>'
    if excluded: body+='<details><summary>Excluded by injury check</summary>'+(table(a,excluded) if qs.get('details',[''])[0]=='1' else '<a href="'+link(details='1')+'">Load excluded picks</a>')+'</details>'
    body+='<details><summary>Model-only projections (no market line, not playable)</summary>'+(table(a,[l for l in legs if not l['playable'] and not l.get('incomplete') and not l.get('excluded_reason')]) if qs.get('details',[''])[0]=='1' else '<a href="'+link(details='1')+'">Load model-only projections</a>')+'</details>'
    with a.db() as c: saved=c.execute('SELECT id,mode,book,status FROM tickets ORDER BY id DESC LIMIT 20').fetchall()
    body+='<details><summary>Locked tickets</summary><div class=card><h3>Locked tickets</h3>'+''.join(f'<p>#{t["id"]} {a.E(t["book"])} {a.E(t["mode"])} · {a.E(t["status"])} · paper / unproven vs closing lines</p>' for t in saved)+'</div></details>'
    from pathlib import Path
    score=Path(__import__('os').environ.get('MB_DATA_DIR',Path(__file__).resolve().parent/'data'))/'iteration/pick_scorecard.md'
    if score.exists(): body+='<details><summary>Frozen pick scorecard</summary><pre>'+a.E(score.read_text()[:16000])+'</pre></details>'
    from paper_leads import render as render_paper
    return a.page('Top Picks',body+('<details open>' if qs.get('paper_angle') or qs.get('paper_status') else '<details>')+'<summary>Paper leads</summary>'+render_paper(a,limit=100 if qs.get('details',[''])[0]=='1' else 10,angle=qs.get('paper_angle',[''])[0],status=qs.get('paper_status',[''])[0])+'</details>'+picks_view.render_evidence(),'tickets' if qs.get('tickets',[''])[0]=='1' else 'picks','<div class=toolbar><h1>🎯 Top Picks</h1></div>')

def lock(a,form):
    # Rebuild from stored inputs instead of trusting posted probabilities.
    req=json.loads(form['ticket'][0]); legs=req['legs']
    if not legs or len(legs)>16: raise ValueError('Invalid ticket size')
    date=datetime.fromisoformat(legs[0]['start_utc']).astimezone(a.PT).date().isoformat()
    available=candidates(a,date)
    current={l['id']:l for l in available+venue_pool(a,available,req['book'])}
    chosen=[current[l['id']] for l in legs]
    book=req['book']; mode=req['mode']
    if book not in ('Dabble','Kalshi','Bovada'): raise ValueError('Invalid book')
    ranges={'hedge':(3,16),'all_in':(2,12),'lock':(2,3),'core':(3,6),'moonshot':(12,16)}
    bounds=ranges.get(mode)
    if bounds is None or not bounds[0]<=len(chosen)<=bounds[1]: raise ValueError('Ticket size outside selected mode range')
    if book=='Dabble':
        if mode not in ('hedge','all_in') or any(not l['player'] for l in chosen): raise ValueError('Invalid Dabble mode / legs')
        chosen=[dict(l,book=book,price_american=None,decimal=None) for l in chosen]
    elif mode not in ('lock','core','moonshot') or any(l['book'].lower()!=book.lower() for l in chosen): raise ValueError('Invalid venue ticket')
    chosen=edge_log.enrich(a,chosen,book,len(chosen),mode if book=='Dabble' else 'hedge')
    if any(l.get('excluded_reason') or (picks.strong_disagreement(l) and not req.get('include_disagreement')) for l in chosen): raise ValueError('Excluded by injury check')
    if not valid(chosen,book=='Dabble',True): raise ValueError('Ticket violates concentration / team / player constraints')
    if any(not l['playable'] for l in chosen): raise ValueError('Market line or complete paired market required')
    if any(l['started'] for l in chosen): raise ValueError('Forecast must be locked before start')
    if floor_violations(chosen,book,mode if book=='Dabble' else 'all_in'):
        raise ValueError('Leg floor guard')
    stake=number({'stake':[req.get('stake',5)]},'stake',5)
    r=picks.entry_ev(chosen,book,stake,mode if book=='Dabble' else 'all_in')
    edge_log.log_ticket(a,chosen,r,book,mode)
    with a.db() as c: c.execute('INSERT INTO tickets(created_at,mode,book,legs_json,p_joint,ev,status,stake) VALUES(?,?,?,?,?,?,?,?)',(datetime.now(timezone.utc).isoformat(),mode,book,json.dumps(chosen),r['p_joint'],r['ev'],'locked' if all(l['playable'] for l in chosen) else 'research_locked',stake))
    return 'Ticket locked as forecast (testing).'

def grade_tickets(a):
    with a.db() as c: tickets=[dict(t) for t in c.execute("SELECT * FROM tickets WHERE status IN ('locked','research_locked')")]
    for t in tickets:
        legs=json.loads(t['legs_json']); outcomes=[]
        with a.db() as c: evs={l['event_id']:c.execute('SELECT * FROM events WHERE event_id=?',(l['event_id'],)).fetchone() for l in legs}
        for l in legs:
            e=evs[l['event_id']]
            result=a.grade(dict(l,manual_result=None),e)
            # Missing box data is unresolved, never silently a DNP.
            outcomes.append(result)
        if any(x is None for x in outcomes): continue
        active=[l for l,o in zip(legs,outcomes) if o!='push'];misses=outcomes.count('loss')
        if not active: gross=1
        elif t['book']=='Dabble':
            table=picks.load_dabble_payouts()[t['mode']].get(len(active))
            if table is None: gross=1 if len(active)<2 else None
            else: gross=(table if misses==0 else 0) if t['mode']=='all_in' else table.get(misses,0)
        else: gross=0 if misses else math.prod(l['decimal'] for l in active)
        with a.db() as c:
            for l in legs:
                if l.get('q'):
                    q=c.execute('SELECT * FROM quotes WHERE id=?',(l['q'],)).fetchone()
                    closing=c.execute("SELECT * FROM quotes WHERE event_id=? AND market=? AND selection=? AND book=? AND line IS ? AND ifnull(player,'')=ifnull(?,'') AND pregame=1 ORDER BY fetched_at DESC,id DESC LIMIT 1",(q['event_id'],q['market'],q['selection'],q['book'],q['line'],q['player'])).fetchone() if q else None
                    close=a.quote_nv(c,closing) if closing else None
                    l['close_nv']=close
                    l['clv']=None if close is None or l['p_market'] is None else close-l['p_market']
        if gross is not None and t['book']=='Dabble' and t.get('stake',5)>0: gross=min(gross,50000/t.get('stake',5))
        status='graded: payout unavailable' if gross is None else f'graded: {len(active)-misses}/{len(active)} · return {gross:g}x'
        with a.db() as c: c.execute('UPDATE tickets SET status=?,legs_json=? WHERE id=?',(status,json.dumps([dict(l,result=o) for l,o in zip(legs,outcomes)]),t['id']))

def lab(a):
    out=['<h2>v2 model families</h2><p>Testing; retrospective metrics and simulations do not establish live profitability. SHIPPED means the runtime holdout rule passed, not validated betting edge.</p>']
    for lg in ('nhl','nfl','nba','games'):
        d=runtime.results(lg)
        if not d: continue
        groups=d.get('leagues',{}) if lg=='games' else {lg:d}
        for league,g in groups.items():
            shipped=runtime.shipped(lg)
            for mk,m in g.get('markets',{}).items():
                out.append(f'<article class=card><h3>{lg.upper()} {league.upper()} · {a.E(mk)}</h3><div class=tw><table class="tbl sortable"><tr><th>Family</th><th>CV log loss</th><th>CV Brier</th><th>Holdout log loss</th><th>CI vs baseline</th><th>Runtime</th></tr>')
                for name,f in m.get('families',{}).items():
                    cv=f.get('cv') or {};h=f.get('holdout') or {};ci=f.get('holdout_ci_vs_baseline',f.get('ci_vs_baseline'))
                    vals=[name+(' · CHOSEN' if name==m.get('chosen') else ''),fmt4(cv.get('logloss')),fmt4(cv.get('brier')),fmt4(h.get('logloss')),format_ci(ci),'SHIPPED' if shipped.get(mk)==name else 'not shipped by prop runtime']
                    cells=['<td>'+a.E(str(v) if v is not None else '—')+'</td>' for v in vals]
                    if name==m.get('chosen'): cells[0]='<td>'+a.E(name)+' <span class="badge test">CHOSEN</span></td>'
                    if shipped.get(mk)==name: cells[-1]='<td><span class="badge ok">SHIPPED</span></td>'
                    out.append('<tr>'+''.join(cells)+'</tr>')
                chosen=m.get('chosen'); family=m.get('families',{}).get(chosen,{})
                ci=family.get('holdout_ci_vs_baseline',family.get('ci_vs_baseline')) or {}
                diff=ci.get('diff')
                comparison=(f"{'beats' if diff<0 else 'trails'} baseline by {abs(diff):.4f} log loss" if isinstance(diff,(int,float)) and diff else 'matches baseline log loss')
                verdict=f"{chosen or 'No family'} {comparison} on the recorded holdout; {'shipped' if shipped.get(mk)==chosen else 'testing, not shipped'}."
                out.append('</table></div><p>'+a.E(verdict)+'</p><h4>Leakage checks</h4>'+''.join('<span class="badge '+('ok' if ch.get('passed') else 'warn')+'" title="'+a.E(str(ch.get('result','')),quote=True)+'">'+('PASS' if ch.get('passed') else 'FAIL')+' '+a.E(ch.get('name',''))+'</span> ' for ch in m.get('leakage_checks',[])))
                if lg=='games':
                    for key,title in [('blend_analysis','Blend analysis'),('betting','Betting simulation summary (bets, ROI, max drawdown, CI)')]:
                        # Exclude large calibration arrays and raw game records.
                        def compact(v):
                            if isinstance(v,dict): return {k:compact(w) for k,w in v.items() if k not in ('calibration','games','bets_detail','daily','trades')}
                            if isinstance(v,list) and len(v)>15: return f'{len(v)} observations'
                            return v
                        out.append('<h4>'+title+'</h4><pre>'+a.E(json.dumps(compact(m.get(key)),indent=2))+'</pre>')
                    out.append('<p>Historical simulation depends on captured odds and selection assumptions; no guarantee of future returns. Game predictions use their recorded model independently of the prop SHIPPED rule.</p>')
                out.append('</article>')
    from pathlib import Path
    summary=Path(os.environ.get('MB_ITERATION_DIR',os.path.join(os.path.dirname(__file__),'data','iteration')))/'latest.md'
    out.insert(0,'<article class=card><h2>Learning loop</h2><p>'+a.E(summary.read_text() if summary.exists() else 'No iteration yet. Run python3 models/iterate.py; 200 evaluation legs required for promotion.')+'</p></article>')
    return ''.join(out)+news_table(a)

STAT_NAMES={'player_points':'Points','player_rebounds':'Rebounds','player_assists':'Assists','player_threes':'3-Pointers','player_points_rebounds_assists':'PRA','player_shots_on_goal':'Shots on goal','player_receptions':'Receptions','player_reception_yds':'Receiving yards','player_pass_yds':'Passing yards','player_rush_yds':'Rushing yards','targets6':'6+ targets'}
def leg_name(l):
    stat=STAT_NAMES.get(l['market'].replace('PROP:',''),l['market'].replace('_',' ').title())
    return f"{l.get('player') or l.get('team') or ''} — {stat} {l['selection'].title()} {l.get('line') if l.get('line') is not None else ''}"
def signed_pct(v): return '—' if v is None else f'{v:+.1%}'
def number(qs,key,default):
    try:
        v=float(qs.get(key,[default])[0])
        return v if math.isfinite(v) and v>0 else default
    except (ValueError,TypeError): return default
def liquidity(l):
    if l.get('book','').lower()!='kalshi': return ''
    spread,vol=l.get('spread'),l.get('volume')
    return ' · spread '+('unknown' if spread is None else f'{spread:.2f}'+(' wide spread' if spread>=.05 else ''))+' · volume '+('unknown' if vol is None else f'{vol:g}'+(' thin' if vol<100 else ''))
def html_table(heads,rows):
    import html
    return '<div class=tw style="overflow-x:auto"><table class="tbl sortable"><tr>'+''.join('<th>'+html.escape(str(v))+'</th>' for v in heads)+'</tr>'+''.join('<tr>'+''.join('<td>'+html.escape(str(v))+'</td>' for v in row)+'</tr>' for row in rows)+'</table></div>'
def comparison_table(rows):
    warning='<p role=alert style="color:#ff3333">implausible — check pricing</p>' if any(r and picks.implausible_pricing(r) for _,_,r in rows) else ''
    return warning+html_table(['Size','Mode','P(any return)','P(profit)','Paper EV per $1','Log growth'],[(n,m,f"{r['p_any_return']:.1%}",f"{r['p_profit']:.1%}",signed_pct(r['ev']),f"{r['log_growth']:.6f}") if r else (n,m,'Need lines','—','—','—') for n,m,r in rows])
def roll_table(r,steps):
    return html_table(['Steps','P(reach target)','Median final','Mean final','P(bust)'],[(steps,f"{r['p_reaching_target']:.1%}",f"${r['quantiles'][.5]:.2f}",f"${r['expected_value']:.2f}",f"{sum(v==0 for v in r['final_bankroll_distribution'])/len(r['final_bankroll_distribution']):.1%}")])
def news_table(a):
    with a.db() as c: rows=c.execute('SELECT league,source,kind,team,player,status,detail,first_seen FROM news_log ORDER BY id DESC LIMIT 20').fetchall()
    return '<h2>News log — when status changes were first seen</h2>'+html_table(['League','Source','Kind','Team','Player','Status','Detail','First seen (PT)'],[tuple(r)[:-1]+(picks_view.pt(r['first_seen']),) for r in rows])


def fmt4(v): return f'{v:.4f}' if isinstance(v,(int,float)) else '—'
def format_ci(v):
    if isinstance(v,dict) and all(isinstance(v.get(k),(int,float)) for k in ('diff','lo','hi')): return f"{v['diff']:+.4f} [{v['lo']:+.4f}, {v['hi']:+.4f}]"
    return '—'


def view_evidence(a, legs, n, mode, stake):
    """Attach exact offered quotes, keeping storage/model access outside picks_view."""
    out=[]
    be=edge_log.break_even(n,mode if mode in ('hedge','all_in') else 'all_in')
    with a.db() as c:
        for original in legs:
            l=dict(original)
            target=l.get('venue',l['book'])
            quotes=request_data.quotes(c,l['event_id']).get((l['market'],l.get('player') or ''),[])
            q=next((q for q in quotes if q['book']==target and q['selection']==l['selection'] and q['line']==l['line']),None)
            l.update(book=target,venue=target,price_american=q['price'] if q else None,
                     fetched_at=q['fetched_at'] if q else None,break_even=be)
            if target!='Dabble':
                l['decimal']=None
                l['offered_decimal']=(1/a.kfee(q['ask']) if target=='Kalshi' and q.get('ask') is not None else a.dec_odds(q['price'])) if q else None
                if not q: l.update(playable=False,decimal=None)
            out.append(l)
    return out


def view_alternates(a, legs, n, mode, stake, limit=None):
    import picks_view as pv
    out={}
    with a.db() as c:
        for l in legs:
            key=pv.identity(l)
            if key in out: continue
            out[key]=[]
            rows=request_data.quotes(c,l['event_id']).get((l['market'],l.get('player') or ''),[])
            seen=set()
            event=None;pred=None
            for q in rows:
                if q['book']!=l['book'] or q['selection']!=l['selection'] or q['line']==l['line'] or q['line'] in seen: continue
                if limit is not None and len(out[key]) >= limit: break
                seen.add(q['line'])
                alt=dict(l,line=q['line'],price_american=q['price'],fetched_at=q['fetched_at'],decimal=None,offered_decimal=None,p_model=None,p_market=None,p=None)
                if l.get('player'):
                    if event is None:
                        event=dict(c.execute('SELECT * FROM events WHERE event_id=?',(l['event_id'],)).fetchone())
                        pred=next((p for p in predictions(a,event) if norm_name(p['player'])==norm_name(l['player']) and 'PROP:'+p['market']==l['market']),None)
                    pm=model_over(a,event,pred,q['line']) if pred and not degenerate(pred) else None
                    fair,_,_=a.prop_consensus(c,l['event_id'],l['market'],l['player'],q['line'])
                    if fair is None and pred and l.get('p_market') is not None:
                        fair=interpolate(lambda ln:model_over(a,event,pred,ln),l['line'],l['p_market'] if l['selection']=='over' else 1-l['p_market'],q['line'])
                    alt.update(p_model=model_side_probability(a,event,pred,q['line'],l['selection'],pm),p_market=fair if l['selection']=='over' or fair is None else 1-fair)
                else:
                    alt['p_market']=a.quote_nv(c,q)
                if alt['p_model'] is not None or alt['p_market'] is not None: alt['p']=picks.true_prob(alt)[0]
                if l['book']=='Dabble':
                    opposite=next((r for r in rows if r['book']=='Dabble' and r['line']==q['line'] and r['selection']!=q['selection']),None)
                    alt.update(picks.dabble_pricing(q['price'],opposite['price'] if opposite else None))
                if l['book']!='Dabble': alt['offered_decimal']=1/a.kfee(q['ask']) if l['book']=='Kalshi' and q.get('ask') is not None else a.dec_odds(q['price'])
                if l.get('player') and q['line'] is not None and float(q['line']).is_integer():
                    alt.update(p=None,p_model=None,p_market=None,playable=False,base_playable=False,
                               flags=list(alt.get('flags') or [])+['Integer alternate: push/void settlement probability unavailable'])
                alt=retarget_probabilities(l,alt)
                projection_gap(alt)
                edge_log.surface(a,[dict(alt,leg_key=None,venue_price=q['price'],venue_implied=a.implied(q['price']) if q['price'] else None,ranking_source='alternate')],'alternate')
                out[key].append(alt)
    return out


def snapshot_changes(a,date,league):
    from recorder.storage import path
    evs=events(a,date,league)
    lines=[]; injuries=[]
    filename=path()
    if filename.exists():
        try:
            with sqlite3.connect(filename.as_uri()+'?mode=ro',uri=True) as c:
                c.row_factory=sqlite3.Row
                for e in evs:
                    lines.extend(dict(r, source='recorder snapshot: '+r['source']) for r in c.execute('SELECT * FROM line_snapshot WHERE league=? AND event_id=?',(e['league'],str(e['event_id']))))
                injuries=[dict(r,source='recorder snapshot: '+r['source']) for r in c.execute('SELECT * FROM injury_snapshot'+(' WHERE league=?' if league else ''),(league,) if league else ())]
        except sqlite3.Error:
            pass
    with a.db() as c:
        # Existing event/contract history indexes bound reads to selected events.
        for e in evs:
            lines.extend(dict(r,source='app quote history: '+r['book']) for r in c.execute('SELECT id,event_id,league,book,market,player,selection,line,price,fetched_at FROM quotes WHERE event_id=?',(e['event_id'],)))
        injuries.extend(dict(r,fetched_at=r['first_seen'],source='app injury history: '+r['source']) for r in c.execute("SELECT * FROM news_log WHERE status IS NOT NULL AND status != ''"+(' AND league=?' if league else ''),(league,) if league else ()))
    data=picks_view.changes(lines,injuries,evs)
    data['missing']=not lines and not injuries
    return data


def view_top(qs):
    try: return max(1,min(100,int(qs.get('top',['10'])[0])))
    except ValueError: return 10


def analysis_build(pool,n,book,min_edge,lock=False,fallback=False,mode=None):
    pool, _registry_rejected = registry_review(pool)
    mode=mode or ('hedge' if book=='Dabble' and n>12 else 'all_in')
    supported=[dict(l,below_edge_threshold=l.get('rel_edge') is None or l['rel_edge']<min_edge) for l in pool
               if l.get('p_model') is not None and picks_view.probability(l) is not None and l.get('playable') and not l.get('started') and not l.get('excluded_reason') and (book!='Dabble' or l.get('dabble_standard'))
               and (not picks.strong_disagreement(l) or l.get('include_disagreement'))]
    supported=prefer_lines(supported,book)
    strict=[l for l in supported if not l['below_edge_threshold']]
    def choose(rows):
        # Search in probability order. Backtracking avoids greedy dead ends from
        # player uniqueness, game caps and the complete-entry team requirement.
        rows=sorted(rows,key=lambda l:l['p'],reverse=True)
        if len({norm_name(l.get('player') or l['id']) for l in rows})<n: return []
        caps={}
        for l in rows: caps.setdefault(l['event_id'],set()).add(norm_name(l.get('player') or l['id']))
        if sum(min(len(v),int(os.environ.get('PICKS_MAX_PER_GAME','3'))) for v in caps.values())<n: return []
        def search(chosen,start):
            if len(chosen)==n: return chosen if valid(chosen,book=='Dabble',True) and not floor_violations(chosen,book,mode) else None
            if len(rows)-start<n-len(chosen): return None
            for i in range(start,len(rows)):
                leg=rows[i]
                if leg.get('player') and any(norm_name(x.get('player') or '')==norm_name(leg['player']) for x in chosen): continue
                if not valid(chosen+[leg],book=='Dabble'): continue
                found=search(chosen+[leg],i+1)
                if found: return found
            return None
        return search([],0) or []
    if lock: return choose(supported)
    return choose(strict) or (choose(supported) if fallback else [])


@request_data.scoped
def api_rankings(a,qs):
    import picks_view as pv
    date=qs.get('date',[datetime.now(a.PT).date().isoformat()])[0]
    datetime.fromisoformat(date)
    league=qs.get('league',qs.get('sport',['']))[0]
    mode=qs.get('mode',qs.get('style',['hedge']))[0]
    if mode not in ('hedge','all_in','lock','core','moonshot'): mode='hedge'
    try: n=max(2,min(16,int(qs.get('size',['13'])[0])))
    except ValueError: n=13
    stake=number(qs,'stake',5)
    book=qs.get('book',[None])[0]
    legs=edge_log.enrich(a,candidates(a,date,league),book,n,mode if mode in ('hedge','all_in') else 'all_in')
    legs=filter_view_legs(legs,qs)
    legs=view_evidence(a,legs,n,mode,stake)
    result=pv.rankings(legs,stake,view_top(qs),qs.get("include_market_only",[""])[0]=="1")
    for source in ("most_likely","best_value"):
        edge_log.log_legs(a,[dict(l,ranking_source=source,page="/api/picks") for l in result[source]])
    return result


def filter_view_legs(legs,qs):
    market=qs.get('market',[''])[0]
    if 'min_edge' in qs:
        try: threshold=float(qs['min_edge'][0])
        except ValueError: threshold=.08
        legs=[l for l in legs if l.get('rel_edge') is not None and l['rel_edge']>=threshold]
    return [l for l in legs if (not market or l['market'].removeprefix('PROP:')==market.removeprefix('PROP:')) and (qs.get('model_filter',[''])[0]!='confirmed' or l.get('model_confirmed'))]
