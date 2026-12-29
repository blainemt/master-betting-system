"""Stored-quote edge enrichment and immutable observation ledger (stdlib only)."""
import json
import math
from datetime import datetime, timezone, timedelta
import picks
import request_data
from functools import lru_cache
from models.harness import norm_name

DFS = {'Dabble', 'PrizePicks', 'Underdog', 'DK Pick6'}
PICK_COLS = 'shown_at page ticket_key leg_key league event_id player market selection line venue venue_price venue_implied book_prices_json n_books fair_prob model_prob blended_prob abs_edge rel_edge confidence dabble_line flags projected_stat projection_margin projection_margin_sd start_utc model_version market_nv ranking_source pick_id freeze_slot entry_snapshot_json cal_p'.split()

def init(c):
    from models.v2.market.ledger import Ledger
    Ledger(c)
    c.execute('CREATE TABLE IF NOT EXISTS pick_log(id INTEGER PRIMARY KEY, '+', '.join(k+' '+('REAL' if k in 'line venue_price venue_implied fair_prob model_prob blended_prob abs_edge rel_edge dabble_line projected_stat projection_margin projection_margin_sd market_nv cal_p'.split() else 'INTEGER' if k=='n_books' else 'TEXT') for k in PICK_COLS)+', close_fair REAL, close_at TEXT, result TEXT, actual REAL, graded_at TEXT)')
    for col in ('projected_stat', 'projection_margin', 'projection_margin_sd', 'start_utc', 'model_version', 'market_nv', 'ranking_source', 'pick_id', 'freeze_slot', 'entry_snapshot_json', 'cal_p'):
        if col not in {r[1] for r in c.execute('PRAGMA table_info(pick_log)')}:
            c.execute('ALTER TABLE pick_log ADD COLUMN '+col+(' REAL' if col in ('projected_stat','projection_margin','projection_margin_sd','market_nv','cal_p') else ' TEXT'))
    c.execute('DROP TRIGGER IF EXISTS pick_log_immutable')
    c.execute('CREATE TRIGGER IF NOT EXISTS pick_log_immutable BEFORE UPDATE OF '+','.join(PICK_COLS+['id'])+" ON pick_log BEGIN SELECT RAISE(ABORT, 'immutable pick-time fields'); END")
    c.execute('CREATE TABLE IF NOT EXISTS ticket_log(id INTEGER PRIMARY KEY, shown_at TEXT, venue TEXT, mode TEXT, size INTEGER, legs_keys_json TEXT, p_joint REAL, ev REAL, stake REAL, payout_table_json TEXT, result TEXT, payout REAL, graded_at TEXT)')
    for col in ('legs_ids_json','rules_json'):
        if col not in {r[1] for r in c.execute('PRAGMA table_info(ticket_log)')}: c.execute('ALTER TABLE ticket_log ADD COLUMN '+col+' TEXT')
    c.execute('DROP TRIGGER IF EXISTS ticket_log_immutable')
    c.execute('CREATE INDEX IF NOT EXISTS pick_log_identity ON pick_log(pick_id)')
    c.execute('CREATE INDEX IF NOT EXISTS pick_log_leg_shown ON pick_log(leg_key,shown_at)')
    c.execute('CREATE INDEX IF NOT EXISTS pick_log_day_lookup ON pick_log(leg_key,venue,shown_at,id)')
    for table,cols in [('pick_log',PICK_COLS+['id']),('ticket_log','id shown_at venue mode size legs_keys_json p_joint ev stake payout_table_json legs_ids_json rules_json'.split())]:
        c.execute(f"CREATE TRIGGER IF NOT EXISTS {table}_immutable BEFORE UPDATE OF {','.join(cols)} ON {table} BEGIN SELECT RAISE(ABORT, 'immutable pick-time fields'); END")
        c.execute(f"CREATE TRIGGER IF NOT EXISTS {table}_no_delete BEFORE DELETE ON {table} BEGIN SELECT RAISE(ABORT, 'append-only ledger'); END")

def consensus_line(quotes):
    """Modal latest sportsbook line, one vote per book and side."""
    seen=set();counts={}
    for q in quotes:
        if q['book'] in DFS or q['book']=='Kalshi': continue
        key=(q['book'],q['selection'])
        if key in seen: continue
        seen.add(key);counts[q['line']]=counts.get(q['line'],0)+1
    return max(counts,key=counts.get) if counts else None

@lru_cache(maxsize=64)
def break_even(n=13,mode='hedge'):
    table=picks.load_dabble_payouts()[mode].get(n)
    if table is None: return None
    table={0:table} if mode=='all_in' else table
    lo,hi=0.,1.
    for _ in range(60):
        p=(lo+hi)/2
        ev=sum(math.comb(n,k)*p**(n-k)*(1-p)**k*v for k,v in table.items())
        if ev<1: lo=p
        else: hi=p
    return (lo+hi)/2

def enrich(a,legs,venue=None,n=13,mode='hedge'):
    out=[]
    with a.db() as c:
        news_by_player={}
        for news_row in c.execute('SELECT * FROM news_log ORDER BY first_seen DESC,id DESC'):
            news_by_player.setdefault((news_row['league'],norm_name(news_row['player'] or '')),dict(news_row))
        angles = request_data.once('enrich_angles', lambda: [dict(r) for r in c.execute('SELECT league,market,angle,verdict FROM angles')])
        angles_by_market = {}
        for angle in angles:
            angles_by_market.setdefault((angle['league'], angle['market']), []).append(angle)
        for original in legs:
            l=dict(original); flags=[]
            l.setdefault('base_playable',l.get('playable',True));l['playable']=l['base_playable'];l.pop('excluded_reason',None)
            quotes=request_data.quotes(c,l['event_id']).get((l['market'],l.get('player') or ''),[])
            seen=set(); refs=[]
            for q in quotes:
                key=(q['book'],q['selection'],q['line'])
                if key in seen: continue
                seen.add(key)
                if q['book'] not in DFS: refs.append(q)
            venue_refs=refs
            refs=[q for q in refs if q['book']!='Kalshi']
            same=[q for q in venue_refs if q['selection']==l['selection'] and q['line']==l['line']]
            target=venue if venue in ('Kalshi','Bovada') else 'Dabble' if l.get('player') else ('Kalshi' if any(q['book']=='Kalshi' for q in same) else 'Bovada')
            q=next((q for q in same if q['book']==target),None)
            dabble=[v for v in quotes if v['book']=='Dabble' and v['line']==l['line']]
            dq=next((v for v in dabble if v['selection']==l['selection']),None)
            opposite=next((v for v in dabble if v['selection']!=l['selection']),None)
            pricing=picks.dabble_pricing(dq['price'] if dq else None,opposite['price'] if opposite else None)
            if target=='Dabble':
                if not dabble:
                    flags.append('no Dabble line at this strike')
                    l['playable']=False
                l.update(pricing)
                if not pricing['dabble_standard']:
                    flags.append('non-standard Dabble multiplier — payout unknown')
                    l['playable']=False
            if target=='Dabble': q=dq
            implied=pricing['dabble_implied'] if target=='Dabble' else (a.kfee(q['ask']) if target=='Kalshi' and q.get('ask') is not None else a.implied(q['price'])) if q else None
            # Stored Kalshi American prices already include the taker fee.
            l.update(venue=target,venue_price=(q['ask'] if target=='Kalshi' and q.get('ask') is not None else q['price']) if q else None,venue_implied=implied,book_prices=[dict(book=q['book'],price=q['price'],line=q['line'],selection=q['selection'],quote_id=q.get('id'),captured_at=q.get('fetched_at'),book_last_update=q.get('last_update')) for q in refs],book_line=consensus_line([q for q in refs if q['selection']==l['selection']]))
            reference_line=l['book_line'] if not same else l['line']
            evidence=[q for q in refs if q['selection']==l['selection'] and q['line']==reference_line and q['book']!='Kalshi']
            evidence=[q for q in evidence if q['book']!=target]
            paired=[(q['book'],a.quote_nv(c,q)) for q in evidence]
            paired=[(b,p) for b,p in paired if p is not None]
            probs=[p for b,p in paired]
            weights=picks.consensus_weights(l)
            weighted=[(weights.get(b,0),p) for b,p in paired if weights.get(b,0)>0]
            if weighted and sum(w for w,p in weighted) and reference_line==l['line']:
                l['p_market']=sum(w*p for w,p in weighted)/sum(w for w,p in weighted)
                l['p'],l['source']=picks.true_prob(l)
            else:flags.append('unvalidated equal-book consensus')
            if target=='Bovada':
                l['p_market']=(sum(w*p for w,p in weighted)/sum(w for w,p in weighted)) if weighted else sum(probs)/len(probs) if probs else None
                l['p'],l['source']=picks.true_prob(l)
                if not probs:l['playable']=False
            l['n_books']=len(probs);l['agree_books']=sum(p>=.5 for p in probs);l['evidence_count']=len(refs)
            l['fair_prob']=.5+picks.calibration_params(l)['shrink']*(l['p_market']-.5) if l.get('p_market') is not None else None
            l['abs_edge']=l['p']-implied if implied else None;l['rel_edge']=l['p']/implied-1 if implied else None
            if l.get('player') and l.get('book_line') is not None:
                move=(l['book_line']-l['line'])*(1 if l['selection']=='over' else -1)
                ref_prob=sum(probs)/len(probs) if probs else None
                if ('yds' not in l['market'] and move>=.5) or (ref_prob is not None and l.get('p_market') is not None and l['p_market']-ref_prob>=.03): flags.append('soft line')
            news=news_by_player.get((l['league'],norm_name(l.get('player') or ''))) if l.get('player') else None
            prediction_status=l.get('injury_status')
            l['injury_checked']=bool(news) or bool(l.get('injury_checked'))
            l['injury_status']=prediction_status if str(prediction_status).lower() in ('out','doubtful','injured') else news['status'] if news else prediction_status
            if str(l.get('injury_status','')).lower() in ('out','doubtful','injured'):
                l['excluded_reason']='injury: '+l['injury_status'];l['playable']=False;flags.append(l['excluded_reason'])
            if l.get('p_model') is not None or l.get('p_market') is not None:
                l['p'],l['source']=picks.true_prob(l)
            if picks.strong_disagreement(l):
                flags.append('model disagrees strongly — likely missing info (injury/role/minutes)')
            l['abs_edge']=l['p']-implied if implied else None
            l['rel_edge']=l['p']/implied-1 if implied else None
            if l['rel_edge'] is not None and l['rel_edge']>.15:
                flags.append('verify: possible stale line / news')
                if news and news['status'].lower() in ('out','doubtful','questionable'):
                    l['excluded_reason']='injury: '+news['status'];l['playable']=False;flags.append(l['excluded_reason'])
                elif not news: flags.append('no injury record')
            flags.append(picks.calibration_source(l))
            if l.get('started'): flags.append('started')  # display only; log_legs never freezes it
            l['book_disagreement_sd']=__import__('statistics').pstdev(probs) if len(probs)>1 else None
            l['confidence']=picks.uncertainty_label(l)
            flags=list(dict.fromkeys(list(l.get('flags',[]))+list(l.get('tags',[]))+list(l.get('angle_tags',[]))+flags))
            for angle in (angle for market in dict.fromkeys((l['market'],l['market'].removeprefix('PROP:'))) for angle in angles_by_market.get((l['league'],market),[])):
                flags.append('lab:'+angle['angle']+':'+str(angle['verdict']))
            l['flags']=flags
            l['leg_key']=':'.join(str(l.get(k) or '') for k in ('league','event_id','player','market','selection','line'))
            out.append(l)
    return sorted(out,key=lambda l:(l.get('rel_edge') if l.get('rel_edge') is not None else -math.inf,l['p']),reverse=True)

def _start(value):
    try:
        d=datetime.fromisoformat(str(value).replace('Z','+00:00'))
        return d if d.tzinfo else None
    except (TypeError,ValueError): return None

def pregame_split(a,legs,now=None):
    """(pregame, started) by authoritative events.start_utc, falling back to the leg's own.
    Unknown or unparseable starts cannot be proven pregame, so they are never frozen.
    Rejected input dicts are marked started=True with a 'started' flag for display."""
    from engine.pregame import pregame
    now=now or datetime.now(timezone.utc)
    ids=list({str(l.get('event_id')) for l in legs if l.get('event_id')})
    starts={}; events={}
    if ids:
        with a.db() as c:
            for offset in range(0,len(ids),500):
                chunk=ids[offset:offset+500]
                cursor=c.execute('SELECT * FROM events WHERE event_id IN ('+','.join('?'*len(chunk))+')',chunk)
                names=[col[0] for col in cursor.description]
                for row in cursor:
                    event=dict(zip(names,row)); eid=str(event['event_id'])
                    starts[eid]=event['start_utc'];events[eid]=event
    ok,late=[],[]
    for l in legs:
        start=_start(starts.get(str(l.get('event_id'))) or l.get('start_utc'))
        event=events.get(str(l.get('event_id')), {})
        gate=dict(l);gate.update(event)
        gate['start_utc']=start.isoformat() if start else None
        if pregame(gate, now) and not l.get('result') and not l.get('graded_at'):
            l['start_utc']=start.isoformat()
            ok.append(l);continue
        if isinstance(l,dict):
            l['started']=True
            if isinstance(l.get('flags'),list) and 'started' not in l['flags']: l['flags'].append('started')
        late.append(l)
    return ok,late

def log_legs(a,legs,ticket_key=None):
    """Freeze pregame legs only; returns the number of rows actually inserted."""
    from models.v2.market.ledger import Ledger
    stamp=datetime.now(timezone.utc);now=stamp.isoformat()
    legs,_late=pregame_split(a,legs,stamp)
    if not legs: return 0
    prepared=[]
    history_cache={}
    version=model_version() if legs else None
    # Local model lookup uses current pregame inputs only. No historical rows
    # are updated, and a missing model never falls back to a market probability.
    from models.capture_probabilities import freeze as freeze_probabilities
    from models.capture_alias import local_model
    with a.db() as c:
        ids=list({l['event_id'] for l in legs})
        event_cache={}
        for offset in range(0,len(ids),500):
            chunk=ids[offset:offset+500]
            event_cache.update({str(r['event_id']):dict(r) for r in c.execute('SELECT * FROM events WHERE event_id IN ('+','.join('?'*len(chunk))+')',chunk)})
    def lookup(row):
        event=event_cache.get(str(row['event_id']))
        if event and row.get('player') and row['market'].startswith('PROP:'):
            return local_model(a,event,row)
    for l in legs:
        # Only new schema-tagged exports enter this semantics check. Preserve
        # rejected submitted values as evidence, never as calibration trials.
        from models.registry import participation_rejection
        rejection = None
        # pregame_split permits a supplied start when no event row exists.
        # That fallback must not skip tagged-export rejection. Missing team or
        # event identity then produces explicit rejection in the registry.
        event = event_cache.get(str(l['event_id'])) or dict(l, league=l.get('league', l.get('sport', 'unknown')))
        if event and l.get('player') and l['market'].startswith('PROP:'):
            rejection = participation_rejection(event, l['player'], l['market'][5:])
            if rejection is not None:
                # Source timestamps + shown_at recover exact feed age; changing
                # clock-only ages must not duplicate the same rejected capture.
                rejection = {k:v for k,v in rejection.items() if k != 'age_seconds'}
        rejected_values = None
        if rejection is not None:
            fields = ('raw_model_prob','raw_p','p_model','model_p','model_prob',
                      'cal_p','p','prob','raw_probability','delivery_probability')
            rejected_values = {k:l[k] for k in fields if k in l}
            l = dict(l, **{k:None for k in fields})
        l=freeze_probabilities(l,datetime.now(timezone.utc),None if rejection is not None else lookup)
        if rejection is not None:
            l['capture_probabilities'] = dict(l['capture_probabilities'],
                model_status='unresolved participation', participation_reasons=rejection['reasons'])
        l['p_model']=l['raw_model_prob']
        l['p_market']=l['market_nv']
        from models.history_metadata import snapshot
        history_key = (l.get('league'), l.get('player'), l.get('start_utc'))
        if history_key not in history_cache:
            history_cache[history_key] = snapshot(l)
        history = history_cache[history_key]
        l.update(history)
        captured=l.get('entry_snapshot_json') or {}
        if isinstance(captured,str):
            try: captured=json.loads(captured)
            except (ValueError,TypeError): captured={}
        entry=dict(captured) if isinstance(captured,dict) else {}
        entry.update(history)
        if l.get('prob_source') is not None: entry['prob_source']=l['prob_source']
        entry['capture_probabilities']=l['capture_probabilities']
        if rejection is not None:
            entry['participation_rejection'] = rejection
            entry['rejected_probability_fields'] = rejected_values
        entry['offer_evidence'] = l.get('offer_evidence') or dict(origin='unknown_offer_origin', receipt_id=None, receipt_sha256=None, captured_at=None, normal=None, adjusted=None, payout_evidence=None)
        entry['shared_registry'] = {k:v for k,v in l.items() if k.startswith('registry_') or k in ('raw_probability','delivery_probability','probability_label')}
        l['entry_snapshot_json'] = json.dumps(entry, sort_keys=True)
        l['leg_key']=l.get('leg_key') or ':'.join(str(l.get(k) or '') for k in ('league','event_id','player','market','selection','line'))
        l.setdefault('venue',l.get('book','unknown'));l.setdefault('book_prices',[]);l.setdefault('flags',[])
        l.setdefault('p',l.get('prob'));l.setdefault('league',l.get('sport','unknown'))
        l['flags']=[str(v) if not isinstance(v,(dict,list)) else json.dumps(v,sort_keys=True) for v in l['flags']]
        for key in ('angles','signals','clues'):
            value=l.get(key)
            if value: l['flags'].append(key+':'+json.dumps(value,sort_keys=True))
        frozen=Ledger.prepare('decision', dict(sport=l['league'],event_id=l['event_id'],athlete_id=l.get('athlete_id'),team_id=l.get('team'),market=l['market'],period='full_game',side=l['selection'],operator='>' if l['selection']=='over' else '<',line=l['line'],captured_at=now,first_seen_at=now,source_published_at=None,source_url=None,raw_hash=None,parser_version='p0-1',model_version=l.get('family',l.get('source')),ot_rules=None,void_rules=None,p_independent=l.get('p_model'),p_market=l.get('p_market'),p_blend=l['p'],uncertainty_interval=l.get('probability_interval'),book_disagreement_sd=l.get('book_disagreement_sd'),sample_n=l.get('sample_n'),quotes=l.get('book_prices',[]),calibration_source=picks.calibration_source(l),provenance='unknown',**(dict(participation_rejection=rejection,rejected_probability_fields=rejected_values) if rejection is not None else {})))
        values=dict(l,model_version=version,market_nv=l.get('p_market'),ranking_source=l.get('ranking_source','candidates'),pick_id=l.get('pick_id',l['leg_key']+':'+l['venue']),shown_at=now,page=l.get('page','/picks'),ticket_key=ticket_key,venue=l['venue'],book_prices_json=json.dumps(l['book_prices']),model_prob=l.get('p_model'),blended_prob=l['p'],dabble_line=l['line'] if l['venue']=='Dabble' else None,flags=json.dumps(l['flags']+['calibration_shrink='+str(picks.calibration_params(l)['shrink'])]))
        import hashlib
        identity={k:values.get(k) for k in PICK_COLS if k not in ('shown_at','pick_id')}
        # BUG-009: the additive cal_source/cal_applied receipt labels must not change pick_id (dedupe key).
        identity['entry_snapshot_json']=_snapshot_without_cal_labels(identity.get('entry_snapshot_json'))
        values['pick_id']=hashlib.sha256(json.dumps(identity,sort_keys=True,default=str).encode()).hexdigest()
        prepared.append(([values.get(k) for k in PICK_COLS],frozen))
    # Serialization and model work finish before the first INSERT. Bounded
    # transactions prevent a large edges page monopolizing SQLite's writer.
    total_inserted=0
    for offset in range(0,len(prepared),25):
        # Preparation may cross tip-off; do not persist an observation after start.
        write_time=datetime.now(timezone.utc)
        batch=[item for item in prepared[offset:offset+25]
               if _start(item[0][PICK_COLS.index('start_utc')]) > write_time]
        if not batch: continue
        placeholders=','.join('('+','.join('?' for _ in PICK_COLS)+')' for _ in batch)
        sql=f"""WITH incoming({','.join(PICK_COLS)}) AS (VALUES {placeholders})
            INSERT INTO pick_log({','.join(PICK_COLS)})
            SELECT * FROM incoming WHERE NOT EXISTS (
                SELECT 1 FROM pick_log old WHERE old.pick_id=incoming.pick_id)

            RETURNING leg_key,venue"""
        args=[value for values,_ in batch for value in values]
        with a.db() as c:
            # CTE-led INSERTs do not start an implicit sqlite3 transaction.
            c.execute('BEGIN IMMEDIATE')
            returned=c.execute(sql,args).fetchall()
            inserted={tuple(r) for r in returned}
            total_inserted+=len(returned)
            frozen_rows=[frozen for values,frozen in batch
                         if (values[PICK_COLS.index('leg_key')],values[PICK_COLS.index('venue')]) in inserted]
            c.executemany('INSERT OR IGNORE INTO p0_ledger VALUES(?,?,?)',frozen_rows)
    return total_inserted

_CAL_LABEL_KEYS = ('cal_source', 'cal_applied')

def _snapshot_without_cal_labels(s):
    """Return entry_snapshot_json as it would be without the BUG-009 cal_source/cal_applied labels (for pick_id only).
    Byte-identical to the input when the labels are absent or the snapshot is not a JSON object."""
    if not isinstance(s, str) or not any(k in s for k in _CAL_LABEL_KEYS): return s
    try: entry = json.loads(s)
    except (ValueError, TypeError): return s
    if not isinstance(entry, dict): return s
    cp = entry.get('capture_probabilities')
    if not isinstance(cp, dict) or not any(k in cp for k in _CAL_LABEL_KEYS): return s
    entry = dict(entry, capture_probabilities={k: v for k, v in cp.items() if k not in _CAL_LABEL_KEYS})
    return json.dumps(entry, sort_keys=True)

def log_ticket(a,legs,r,venue,mode):
    if not legs: return
    # A ticket with any started (or unknown-start) leg is not a pregame forecast.
    if pregame_split(a,[dict(l) for l in legs])[1]: return
    keys=[l.get('leg_key',l.get('id')) for l in legs]; now=datetime.now(timezone.utc).isoformat()
    log_legs(a,legs,venue+':'+mode+':'+','.join(keys))
    values=(venue,mode,len(legs),json.dumps(keys),r['p_joint'],r['ev'],r['stake'],json.dumps(r['payouts'],sort_keys=True))
    with a.db() as c:
        old=c.execute('SELECT * FROM ticket_log WHERE venue=? AND mode=? AND size=? AND legs_keys_json=? AND p_joint IS ? AND ev IS ? AND stake=? AND payout_table_json=?',values).fetchone()
        if old: return
        ticket_key=venue+':'+mode+':'+','.join(keys)
        ids=[c.execute('SELECT id FROM pick_log WHERE leg_key=? AND venue=? AND ticket_key=? ORDER BY id DESC LIMIT 1',(key,venue,ticket_key)).fetchone() for key in keys]
        c.execute('INSERT INTO ticket_log(shown_at,venue,mode,size,legs_keys_json,p_joint,ev,stake,payout_table_json,legs_ids_json,rules_json) VALUES(?,?,?,?,?,?,?,?,?,?,?)',(now,*values,json.dumps([v[0] if v else None for v in ids]),json.dumps(picks.load_dabble_payouts()) if venue=='Dabble' else json.dumps(r.get('rules')) if r.get('rules') else None))

def capture_close(a,now=None):
    now=now or datetime.now(timezone.utc)
    with a.db() as c:
        rows=c.execute('SELECT p.*,e.start_utc AS event_start FROM pick_log p JOIN events e USING(event_id) WHERE close_at IS NULL').fetchall()
        for l in rows:
            start=datetime.fromisoformat(l['event_start'])
            if not timedelta(0)<=now-start<=timedelta(minutes=30): continue
            qs=c.execute("SELECT * FROM quotes WHERE event_id=? AND market=? AND selection=? AND line IS ? AND ifnull(player,'')=ifnull(?,'') AND fetched_at<? AND pregame=1 ORDER BY fetched_at DESC,id DESC",(l['event_id'],l['market'],l['selection'],l['line'],l['player'],l['event_start'])).fetchall()
            seen=set(); ps=[]
            for q in qs:
                if q['book'] in seen or q['book'] in DFS or q['book']=='Kalshi': continue
                seen.add(q['book']); p=a.quote_nv(c,q)
                if p is not None: ps.append(p)
            if ps: c.execute('UPDATE pick_log SET close_fair=?,close_at=? WHERE id=?',(.5+picks.calibration_params(dict(market=l['market'],player=l['player']))['shrink']*(sum(ps)/len(ps)-.5),now.isoformat(),l['id']))


@request_data.memo
def model_version():
    """Hash actual coefficient/config bytes alongside the running checkout."""
    import hashlib, subprocess
    from pathlib import Path
    root=Path(__file__).resolve().parent
    sha=subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip()
    h=hashlib.sha256()
    for p in sorted((root/'models').rglob('*.json')):
        h.update(str(p.relative_to(root)).encode());h.update(p.read_bytes())
    return sha+':'+h.hexdigest()


def surface(a, rows, source):
    """Normalize UI/source records without inventing a probability or offer."""
    legs=[]
    with a.db() as c:
        for original in rows:
            l=dict(original)
            if not l.get('event_id'): l['event_id']='unresolved:'+source+':'+str(l.get('id',l.get('player','unknown')))
            l.setdefault('venue',l.get('book') or 'unknown')
            l.setdefault('venue_price',l.get('price'));l.setdefault('venue_implied',a.implied(l['venue_price']) if l.get('venue_price') else None)
            l.setdefault('p_model',l.get('model_prob'));l.setdefault('p_market',l.get('nv_prob'))
            l.setdefault('p',l.get('p_model') if l.get('p_model') is not None else l.get('p_market'))
            l.setdefault('ranking_source',source);l.setdefault('page',source)
            l.setdefault('flags',l.get('tags',[]));l.setdefault('book_prices',[])
            if not l.get('start_utc'):
                event=c.execute('SELECT start_utc FROM events WHERE event_id=?',(l.get('event_id'),)).fetchone()
                l['start_utc']=event[0] if event else None
            if not l['book_prices'] and l.get('event_id'):
                l['book_prices']=[dict(q) for q in request_data.quotes(c,l['event_id']).get((l['market'],l.get('player') or ''),[])]
            legs.append(l)
    log_legs(a,legs)
