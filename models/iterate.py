"""Daily offline learning loop. Run: python3 models/iterate.py"""
import json
import math
import os
import sys
from pathlib import Path
from datetime import datetime, timezone
ROOT=Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path: sys.path.insert(0,str(ROOT))
import picks


def metrics(rows,key):
    pairs=[(max(1e-9,min(1-1e-9,r[key])),int(r['result']=='win')) for r in rows if r.get(key) is not None and r.get('result') in ('win','loss')]
    if not pairs: return dict(n=0,log_loss=None,brier=None,bins=[])
    return dict(n=len(pairs),hit_rate=sum(y for p,y in pairs)/len(pairs),predicted=sum(p for p,y in pairs)/len(pairs),log_loss=sum(-y*math.log(p)-(1-y)*math.log(1-p) for p,y in pairs)/len(pairs),brier=sum((p-y)**2 for p,y in pairs)/len(pairs),bins=[dict(bucket=f'{i/10:.1f}-{(i+1)/10:.1f}',n=len(b),predicted=sum(p for p,y in b)/len(b),actual=sum(y for p,y in b)/len(b)) for i in range(10) if (b:=[(p,y) for p,y in pairs if i/10<=p<(i+1)/10])])


def grade_pending(a):
    from models.real_entries import load, report
    load(a)
    from models import real_kalshi
    try:
        real_kalshi.load(a)
    except (KeyError, TypeError, ValueError) as ex:
        # A malformed real-entry file must not block frozen forecast settlement.
        a.slog('real-kalshi-import-error', type(ex).__name__)
    now=datetime.now(timezone.utc).isoformat()
    with a.db() as c:
        rows=[dict(r) for r in c.execute('SELECT * FROM pick_log WHERE result IS NULL')]
        real_ids = {ident for t in c.execute("SELECT legs_ids_json FROM ticket_log WHERE mode IN ('real:hedge','real:kalshi_combo')")
                    for ident in json.loads(t['legs_ids_json'] or '[]')}
    grade_pick_rows(a, rows, real_ids, now)
    with a.db() as c:
        for t in c.execute('SELECT * FROM ticket_log WHERE result IS NULL').fetchall():
            if t['mode'] in ('real:hedge','real:kalshi_combo'): continue  # Payout rules unknown; report legs only.
            legs=[c.execute('SELECT * FROM pick_log WHERE leg_key=? AND venue=? AND shown_at<=? ORDER BY id DESC LIMIT 1',(key,t['venue'],t['shown_at'])).fetchone() for key in json.loads(t['legs_keys_json'])]
            if t['legs_ids_json']:
                legs=[c.execute('SELECT * FROM pick_log WHERE id=?',(ident,)).fetchone() for ident in json.loads(t['legs_ids_json'])]
            if any(l is None or l['result'] is None for l in legs): continue
            active=[l for l in legs if l['result'] not in ('push','void')]; misses=sum(l['result']=='loss' for l in active)
            if not active: mult=1
            elif t['venue']=='Dabble':
                rules=json.loads(t['rules_json']) if t['rules_json'] else picks.load_dabble_payouts()
                table=rules['all_in' if t['mode']=='lock' else t['mode']].get(str(len(active)),rules['all_in' if t['mode']=='lock' else t['mode']].get(len(active)))
                if isinstance(table,dict): table={int(k):v for k,v in table.items()}
                if table is None: mult=1 if len(active)<2 else None
                else: mult=(table if not misses else 0) if t['mode'] in ('all_in','lock') else table.get(misses,0)
            else:
                if any(not l['venue_implied'] for l in active): continue
                mult=0 if misses else math.prod(1/l['venue_implied'] for l in active)
            if mult is None: continue
            payout=t['stake']*mult
            if t['venue']=='Dabble': payout=min(50000,payout)
            c.execute('UPDATE ticket_log SET result=?,payout=?,graded_at=? WHERE id=?',('profit' if payout>t['stake'] else 'return' if payout else 'loss',payout,now,t['id']))

    report(a)
    real_kalshi.report(a)

def grade_pick_rows(a, rows, real_ids=(), now=None):
    """Settle an explicit pick cohort through the normal guarded grading writes.

    No real-entry imports, ticket changes, report writes, or venue API calls.
    Callers may preload verified final boxes for a fully offline backfill.
    """
    now = now or datetime.now(timezone.utc).isoformat()
    for r in rows:
        with a.db() as c: e=c.execute('SELECT * FROM events WHERE event_id=?',(r['event_id'],)).fetchone()
        if not e: continue
        from models.real_voids import grade_real
        handled, real_result, real_actual = grade_real(a, r, dict(e), now) if r['id'] in real_ids else (False, None, None)
        if handled:
            if real_result is not None:
                with a.db() as c:
                    c.execute('UPDATE pick_log SET result=?,actual=?,graded_at=? WHERE id=? AND result IS NULL',
                              (real_result, real_actual, now, r['id']))
            continue
        if any(word in str(e['status']).lower() for word in ('cancel','abandon')):
            with a.db() as c: c.execute("UPDATE pick_log SET result='void',graded_at=? WHERE id=? AND result IS NULL",(now,r['id']))
            continue
        if not e['completed']: continue
        if any(t in json.loads(r.get('flags') or '[]') for t in ('paper:kalshi_alt','paper:kalshi_alt_parlay','paper:nfl_alt_dist')):
            # Venue settlement handles DNP fair-value resolutions; no invented binary loss.
            from recorder.kalshi_alt_review import settled
            result,actual=settled(r)
            if result:
                with a.db() as c:c.execute('UPDATE pick_log SET result=?,actual=?,graded_at=? WHERE id=? AND result IS NULL',(result,actual,now,r['id']))
            continue
        result=a.grade(dict(r,manual_result=None),e)
        parts = None
        if r['market'] in ('PROP:player_points_rebounds_assists','PROP:player_points_rebounds'):
            parts=[a.box_stat(e,r['player'],stat) for stat in (('player_points','player_rebounds') if r['market']=='PROP:player_points_rebounds' else ('player_points','player_rebounds','player_assists'))]
            if all(x is not None for x in parts):
                actual=sum(parts);result='push' if actual==r['line'] else 'win' if (actual>r['line'])==(r['selection']=='over') else 'loss'
            elif result != 'void':
                result=None  # Never settle a partial combo, including via older adapters.
        if result is None: continue
        actual=None if result == 'void' else sum(parts) if parts is not None else a.box_stat(e,r['player'],r['market'][5:]) if r['market'].startswith('PROP:') else e['home_score']+e['away_score'] if r['market']=='TOTAL' else e['home_score']-e['away_score']
        with a.db() as c: c.execute('UPDATE pick_log SET result=?,actual=?,graded_at=? WHERE id=? AND result IS NULL',(result,actual,now,r['id']))

def edge_bucket(r):
    x=r.get('rel_edge') or 0
    return '<4%' if x<.04 else '4-8%' if x<.08 else '8-15%' if x<=.15 else '>15%'


def predict(r,params):
    # fair_prob is stored after pick-time shrink; recover the raw reference.
    raw=r.get('raw_fair',r.get('fair_prob'))
    leg = dict(r, p_market=raw, p_model=r.get('model_prob'))
    leg['calibration'] = picks.version_params(leg, params) if 'params' in params else params
    return picks.true_prob(leg)[0]


def fit_log_loss(rows, params):
    """The metrics log-loss objective without constructing unused reliability bins."""
    # Predict every row first, matching the existing list-comprehension behavior,
    # including exceptions for rows whose outcomes are later excluded.
    predictions = [predict(r, params) for r in rows]
    pairs = [(max(1e-9, min(1-1e-9, p)), int(r['result'] == 'win'))
             for r, p in zip(rows, predictions)
             if p is not None and r.get('result') in ('win', 'loss')]
    if not pairs:
        return None
    return sum(-y*math.log(p)-(1-y)*math.log(1-p) for p, y in pairs)/len(pairs)


def promotion_gate(ev,old_params,new_params,draws=2000,seed=20261028):
    import random
    from zoneinfo import ZoneInfo
    def ll(r, ps):
        params = ps if 'params' in ps else {'params': ps}
        p = max(1e-9, min(1-1e-9, predict(r, params)))
        y = int(r['result'] == 'win')
        return -(y*math.log(p)+(1-y)*math.log(1-p))
    rows = [r for r in ev if r.get('raw_fair') is not None
            and r.get('result') in ('win', 'loss') and r.get('event_id') is not None]
    if any(not (r.get('event_start_utc') or r.get('start_utc') or r.get('slate_date')) for r in rows):
        return {'pass': False, 'reason': 'missing game/slate date metadata'}
    dates = {datetime.fromisoformat(r.get('event_start_utc') or r.get('start_utc') or r.get('slate_date')).astimezone(
        ZoneInfo('America/Los_Angeles')).date() for r in rows}
    if not rows:
        return {'pass': False, 'reason': 'eval spans 0 slate date(s)'}
    by = {}
    for r in rows:
        by.setdefault(r['event_id'], []).append(ll(r, new_params)-ll(r, old_params))
    if len(by) < 2:
        return {'pass': False, 'reason': 'fewer than 2 game clusters'}
    clusters = [(sum(v), len(v)) for v in by.values()]
    rnd = random.Random(seed)
    stats = []
    for _ in range(draws):
        sample = [rnd.choice(clusters) for _ in clusters]
        stats.append(sum(v for v,n in sample)/sum(n for v,n in sample))
    stats.sort()
    lo, hi = stats[int(.025*draws)], stats[min(draws-1, int(.975*draws))]
    diff = sum(v for v,n in clusters)/sum(n for v,n in clusters)
    return {'pass': hi < 0 and len(dates) >= 2, 'diff': diff, 'ci95': [lo, hi],
            'games': len(by), 'dates': len(dates),
            'reason': f'mean diff {diff:+.5f}, 95% upper {hi:+.5f}, {len(by)} games, {len(dates)} slate date(s)'}


def paired_book_probabilities(a, row, payload):
    """Read exact-line two-sided sportsbook quotes from heterogeneous payloads.

    Kalshi anchors are contract metadata, not sportsbook prices. Malformed or
    incomplete records cannot supply one side of a fitted consensus.
    """
    try:
        quotes = json.loads(payload or '[]')
    except (ValueError, TypeError):
        return {}
    if not isinstance(quotes, list):
        return {}
    paired = {}
    excluded = {'Dabble', 'PrizePicks', 'Underdog', 'DK Pick6', 'Kalshi', row.get('venue')}
    for quote in quotes:
        if not isinstance(quote, dict):
            continue
        book, side, price = (quote.get(k) for k in ('book', 'selection', 'price'))
        if (not isinstance(book, str) or not book or book in excluded
                or side not in ('over', 'under') or quote.get('line') != row.get('line')
                or isinstance(price, bool) or not isinstance(price, (int, float))
                or not math.isfinite(price) or abs(price) < 100):
            continue
        paired.setdefault(book, {})[side] = price
    books = {}
    for book, sides in paired.items():
        if 'over' in sides and 'under' in sides:
            fair = a.novig(sides['over'], sides['under'])[0]
            books[book] = fair if row['selection'] == 'over' else 1-fair
    return books


def run_iteration(a=None,output_dir=None,*,offline=False,through=None):
    if offline and through is None:
        raise ValueError('offline replay requires an explicit through PT date')
    if a is None:
        os.environ['SCHEDULER']='0'
        import app as a
        if not offline:a.init()
    if not offline:
        grade_pending(a);a.grade_forecasts()
        import daily_top50
        daily_top50.grade(a)
        from scripts.pregame_freeze_check import report as freeze_report
        from zoneinfo import ZoneInfo
        print(freeze_report(a.DB, datetime.now(ZoneInfo('America/Los_Angeles')).date().isoformat()))
        from paper_leads import generate
        generate(a)
        try:
            from recorder.news import daily_report
            daily_report(output_dir)
        except Exception as ex:
            print('news lag report unavailable:',type(ex).__name__)
        from models.pick_tracking import update
        update(a,output_dir)
        from models.lab.snapshots import status as snapshot_status
        print(snapshot_status())
    dest=Path(output_dir or os.environ.get('MB_ITERATION_DIR',Path(os.environ.get('MB_DATA_DIR',ROOT/'data'))/'iteration'));dest.mkdir(parents=True,exist_ok=True)
    path=dest/'registry.json'
    if offline and path.resolve() == (ROOT/'data/iteration/registry.json').resolve():
        raise ValueError('offline replay requires a separate output directory')
    registry=json.loads(path.read_text()) if path.exists() else dict(current='v1',versions=[dict(version='v1',params={'prop':{'shrink':.85,'w':.35},'game':{'shrink':.85,'w':.15}},fit_window=None,metrics={},promoted_at=None)])
    current=next(v for v in registry['versions'] if v['version']==registry['current'])
    with a.db() as c:
        # Book payloads are needed only for eligible per-market weight fits.
        # Fetch those one at a time below, instead of retaining ~1.8 GB here.
        columns=[r[1] for r in c.execute('PRAGMA table_info(pick_log)') if r[1] != 'book_prices_json']
        select=','.join('p."'+col+'"' for col in columns)
        cutoff=None
        if through is not None:
            from datetime import date, timedelta
            from zoneinfo import ZoneInfo
            cutoff=datetime.combine(date.fromisoformat(through)+timedelta(days=1),datetime.min.time(),ZoneInfo('America/Los_Angeles')).astimezone(timezone.utc).isoformat()
        boundary=' AND e.start_utc<? AND p.shown_at<?' if cutoff else ''
        allrows=[dict(r) for r in c.execute(f"SELECT {select}, e.start_utc AS event_start_utc FROM pick_log p LEFT JOIN events e USING(event_id) WHERE p.result IN ('win','loss') AND (e.start_utc IS NULL OR p.shown_at<e.start_utc) AND ifnull(p.flags,'') NOT LIKE '%placed_in_game%'"+boundary+' ORDER BY p.shown_at,p.id',(cutoff,cutoff) if cutoff else ())]  # pre-game shows only: post-start logging is not a pick
        tickets=[dict(r) for r in c.execute('SELECT * FROM ticket_log WHERE graded_at IS NOT NULL'+(' AND shown_at<?' if cutoff else ''),(cutoff,) if cutoff else ())]
    # One outcome per leg per day avoids overweighting repeated price changes/venues.
    unique={}
    for r in allrows: unique.setdefault((r['shown_at'][:10],r['leg_key']),r)
    rows=list(unique.values());rows.sort(key=lambda r:r['shown_at'])
    for r in rows:
        kind='prop' if r['player'] else 'game';old=current['params'][kind]
        shrink=next((float(f.split('=',1)[1]) for f in json.loads(r['flags'] or '[]') if f.startswith('calibration_shrink=')),.85)
        r['raw_fair']=.5+(r['fair_prob']-.5)/shrink if r['fair_prob'] is not None and shrink else r['fair_prob']
    events=sorted({(r.get('event_start_utc') or r.get('start_utc') or '',r['event_id']) for r in rows})
    training_events={event for _,event in events[:int(.75*len(events))]}
    train=[r for r in rows if r['event_id'] in training_events]
    ev=[r for r in rows if r['event_id'] not in training_events]
    params={k:dict(v) for k,v in current['params'].items()}
    for kind in params:
        subset=[r for r in train if ('prop' if r['player'] else 'game')==kind and r['raw_fair'] is not None]
        if not subset: continue
        def loss(p): return fit_log_loss(subset,p)
        params[kind]=min((dict(shrink=s,w=w) for s in (.5,.65,.75,.85,.95,1.) for w in (0,.15,.25,.35,.5)),key=loss)
    def evaluate(version): return metrics([dict(r,candidate=predict(r,version)) for r in ev],'candidate')
    # A sparse market type cannot borrow another type's promotion evidence.
    for kind in params:
        subset=[r for r in ev if ('prop' if r['player'] else 'game')==kind]
        if len(subset)<200:
            params[kind]=dict(current['params'][kind]);continue
        old=fit_log_loss(subset,current['params'][kind])
        new=fit_log_loss(subset,params[kind])
        if new is None or new>=old: params[kind]=dict(current['params'][kind])
    # Per-sport/market parameters are fitted only on earlier observations and
    # promoted only on the untouched chronological tail, including market-only w=0.
    market_params=dict(current.get('market_params',{}));market_evidence={}
    for group in sorted({str(r['league'])+':'+r['market'].removeprefix('PROP:') for r in rows}):
        subset=lambda rs:[r for r in rs if str(r['league'])+':'+r['market'].removeprefix('PROP:')==group and r['raw_fair'] is not None and r.get('model_prob') is not None]
        tr,va=subset(train),subset(ev)
        if len(tr)<600 or len(va)<200:continue
        old=market_params.get(group,current['params']['prop' if tr[0]['player'] else 'game'])
        def group_loss(rs,p):return fit_log_loss(rs,p)
        best=min((dict(shrink=s,w=w) for s in (.5,.65,.75,.85,.95,1.) for w in (0,.15,.25,.35,.5,.75,1.)),key=lambda p:group_loss(tr,p))
        candidate_loss=group_loss(va,best);old_loss=group_loss(va,old)
        market_only=group_loss(va,dict(best,w=0))
        accepted=candidate_loss<old_loss and (best['w']==0 or candidate_loss<market_only)
        market_evidence[group]=dict(n_train=len(tr),n_eval=len(va),log_loss=candidate_loss,previous_log_loss=old_loss,market_only_log_loss=market_only,promoted=accepted)
        if accepted:market_params[group]=best
    from models.v2.market.consensus import fit as fit_books
    book_weights=dict(current.get('book_weights',{}));book_evidence={}
    def book_rows(source,group):
        out=[]
        for r in source:
            if str(r['league'])+':'+r['market'].removeprefix('PROP:')!=group:continue
            with a.db() as c:
                payload=c.execute('SELECT book_prices_json FROM pick_log WHERE id=?',(r['id'],)).fetchone()
            books=paired_book_probabilities(a,r,payload[0] if payload else None)
            if books:out.append(dict(books=books,y=int(r['result']=='win'),cluster=r['event_id']))
        return out
    for group in sorted(market_evidence):
        evidence=fit_books(book_rows(train,group),book_rows(ev,group));book_evidence[group]=evidence
        if evidence['promoted']:book_weights[group]=evidence['weights']
    baseline,candidate=evaluate(current),evaluate(dict(params=params,market_params=market_params))
    promote=len(ev)>=200 and candidate['log_loss'] is not None and (candidate['log_loss']<baseline['log_loss'] or (candidate['log_loss']<=baseline['log_loss'] and (market_params!=current.get('market_params',{}) or book_weights!=current.get('book_weights',{}))))
    # Significance gate (added 2026-10-28 after v3 was auto-promoted on a -0.00001 log-loss gain from a
    # 20-minute, single-slate eval window): the candidate must win on a game-clustered bootstrap
    # (95% upper bound of candidate-current < 0) and the eval tail must span >= 2 slate dates.
    gate=promotion_gate(ev,current,dict(params=params,market_params=market_params)) if promote else None
    if promote and not gate['pass']:promote=False
    status='insufficient data, kept '+registry['current'] if len(ev)<200 else 'no out-of-sample improvement, kept '+registry['current']
    if gate and not gate['pass']:status='candidate failed significance gate ('+gate['reason']+'), kept '+registry['current']
    now=datetime.now(timezone.utc).isoformat()
    if offline:
        promote=False
        status='offline replay, no promotion; '+status
    if promote:
        version='v'+str(len(registry['versions'])+1)
        registry['versions'].append(dict(version=version,params=params,market_params=market_params,market_evidence=market_evidence,book_weights=book_weights,book_evidence=book_evidence,fit_window={'start':train[0]['shown_at'],'end':train[-1]['shown_at'],'eval_start':ev[0]['shown_at'],'eval_end':ev[-1]['shown_at']},metrics={'current':baseline,'candidate':candidate},promoted_at=now));registry['current']=version;status='promoted '+version
    summary=dict(at=now,status=status,n=len(rows),eval_n=len(ev),offline=offline,through=through,calibration={key:metrics(rows,key) for key in ('blended_prob','fair_prob','model_prob')},evaluation={'current':baseline,'candidate':candidate},clv=None,groups={},tickets={'n':len(tickets),'realized':sum(t['payout'] for t in tickets),'expected':sum(t['stake']*(1+t['ev']) for t in tickets if t['ev'] is not None)})
    clv=[r['close_fair']-r['fair_prob'] for r in rows if r['close_fair'] is not None and r['fair_prob'] is not None];summary['clv']=sum(clv)/len(clv) if clv else None
    for label,fn in [('market',lambda r:r['market']),('league',lambda r:r['league']),('probability',lambda r:str(int(r['blended_prob']*10)/10) if r['blended_prob'] is not None else 'unknown'),('edge',edge_bucket)]:
        groups={}
        for r in rows: groups.setdefault(fn(r),[]).append(r)
        summary['groups'][label]={k:metrics(v,'blended_prob') for k,v in groups.items()}
    text=f"Learning loop: {status}.\n\n{len(rows)} independent leg-day outcomes; {len(ev)} evaluation legs (200 required). Mean CLV: {summary['clv']}. Ticket payouts: realized ${summary['tickets']['realized']:.2f}, expected ${summary['tickets']['expected']:.2f}.\n"
    for target,data in [(path,json.dumps(registry,indent=2)),(dest/'latest.json',json.dumps(summary,indent=2)),(dest/'latest.md',text)]:
        temp=target.with_suffix(target.suffix+'.tmp');temp.write_text(data);temp.replace(target)
    with (dest/'CHANGELOG.md').open('a') as f: f.write(f'\n- {now}: {status}; {len(rows)} graded legs, {len(ev)} evaluation legs.\n')
    return summary

if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--offline',action='store_true',help='bounded report-only replay; no grading, generation or promotion')
    parser.add_argument('--through',help='last PT event date included')
    parser.add_argument('--output-dir')
    args=parser.parse_args()
    print(run_iteration(output_dir=args.output_dir,offline=args.offline,through=args.through)['status'])
