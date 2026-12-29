"""Daily audit from immutable picks and cached boxes; no new forecasts or orders."""
import argparse,sys,json,sqlite3
from pathlib import Path
from collections import Counter
from datetime import date,datetime,timedelta
from zoneinfo import ZoneInfo
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scripts import fit_cal_blend as fc
from models.harness import norm_name
def parse_date(value):
    try:
        parsed=date.fromisoformat(value)
        if parsed.isoformat()!=value:raise ValueError
        return value
    except ValueError:
        raise argparse.ArgumentTypeError('expected YYYY-MM-DD')

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--date',type=parse_date,default=(datetime.now(ZoneInfo('America/Los_Angeles')).date()-timedelta(days=1)).isoformat())
    DATE=parser.parse_args().date
    audit_dirs=sorted((ROOT/'research/loop_runs').glob(f'postmortem_wave*_{DATE}'))
    sources=['pick_log','list_snapshots',f'data/lists/best20_{DATE}.json',f'data/lists/unders_{DATE}.json','data/raw/grading']
    c=sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro',uri=True);c.row_factory=sqlite3.Row
    prior=fc.fit([r for r in fc.load() if r['slate']<DATE])
    from scripts.postmortem_boxlib import games,nba_expected
    # Bound the SQL cohort before materializing; archived book payloads alone
    # exceed the per-job memory budget and are not used in this audit.
    pt=ZoneInfo('America/Los_Angeles')
    start=datetime.combine(date.fromisoformat(DATE),datetime.min.time(),pt)
    end=start+timedelta(days=1)
    from datetime import timezone
    cols=[r[1] for r in c.execute('PRAGMA table_info(pick_log)') if r[1]!='book_prices_json']
    select=','.join('p."'+k+'"' for k in cols)
    allrows=[dict(r) for r in c.execute(f'SELECT {select},e.start_utc est,e.completed FROM pick_log p JOIN events e USING(event_id) WHERE e.start_utc>=? AND e.start_utc<?',
             (start.astimezone(timezone.utc).isoformat(),end.astimezone(timezone.utc).isoformat()))]
    byid={r['id']:r for r in allrows};groups={}
    seen=set();conf=[]
    for r in allrows:
        if r.get('model_prob') is None or r['model_prob']<.8 or r['shown_at']>=r['est']:continue
        key=(r['event_id'],r['player'],r['market'],r['selection'],r['line'],r['venue'])
        if key in seen:continue
        seen.add(key);conf.append(r)
    groups['confident_pregame_80plus']=conf
    import daily_top50,app
    events=[r for r in c.execute('SELECT * FROM events')
            if datetime.fromisoformat(r['start_utc']).astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat()==DATE]
    for event in events:
        event_id=str(event['event_id'])
        for audit_dir in audit_dirs:
            fp=audit_dir/'box'/f'{event_id}.json'
            try:
                app._box[event_id]=json.loads(fp.read_text())
                source=str(fp.parent.relative_to(ROOT))
                if source not in sources:sources.append(source)
                break
            except (OSError,ValueError):
                continue
        # The normal grading loader reads its cache and fetches only ESPN box scores.
        stat=next((stat for stat,leagues in app.BOX.items() if event['league'] in leagues),None)
        if stat:app.box_stat(event,'__postmortem_cache_load__',stat)
    target_eids={str(e['event_id']) for e in events}
    raw_boxes={str(e['event_id']):app._box[str(e['event_id'])] for e in events if str(e['event_id']) in app._box}
    # 2026-11-15: app._box can miss a finished game (Nov 14 CLE@DAL 401909981), which mislabelled every miss in it
    # as 'missing participation'. Fall back to the cached ESPN summaries saved by the Dabble grader (read-only).
    for e in events:
        eid=str(e['event_id'])
        if eid in raw_boxes:continue
        for fp in sorted(ROOT.glob(f"data/iteration/dabble_*/evidence/{e['league']}_{eid}.json"),reverse=True):
            try:
                d=json.loads(fp.read_text())
                if d.get('boxscore') and d.get('header'):raw_boxes[eid]=d;sources.append(str(fp.relative_to(ROOT)));break
            except Exception:continue
    boxes=games(raw_boxes)
    list_conf=[];seen_lists=set()
    for snap in c.execute("SELECT * FROM list_snapshots WHERE version=1 AND list_date=?",(DATE,)).fetchall():
        grades=daily_top50.grades(c,snap['id'])
        for idx,r in enumerate(json.loads(snap['rows_json'])):
            p=r.get('model_prob',r.get('hit_prob'))
            if r.get('prob_source')!='model' or p is None or p<.8:continue
            key=tuple(r.get(k) for k in ('event_id','player','market','selection','line','venue'))
            if key in seen_lists:continue
            seen_lists.add(key)
            event=c.execute('SELECT * FROM events WHERE event_id=?',(r['event_id'],)).fetchone()
            actual=None
            if event and str(r['event_id']) in app._box and r['market'].startswith('PROP:'):
                actual=app.box_stat(event,r.get('player'),r['market'][5:])
            list_conf.append(dict(r,model_prob=p,result=grades.get(idx),actual=actual))
    groups['confident_frozen_v1_80plus']=list_conf
    # Best 20 (list:best20 v1, scripts/best20.py): every row, any probability, so its misses are always post-mortemed.
    best=[]
    for snap in c.execute("SELECT * FROM list_snapshots WHERE tag='list:best20' AND version=1 AND list_date=?",(DATE,)).fetchall():
        grades=daily_top50.grades(c,snap['id'])
        for idx,r in enumerate(json.loads(snap['rows_json'])):
            best.append(dict(r,result=grades.get(idx),market_nv=r.get('market_nv')))
    groups['best20']=best
    unders=ROOT/f'data/lists/unders_{DATE}.json'
    board=json.loads(unders.read_text())['rows'] if unders.exists() else []
    groups['less_board']=[(r | byid.get(r.get('id'),{}) | {'model_prob':r.get('model_prob',r.get('hit_prob'))}) for r in board]
    # This placed slip's evidence is preserved in the prior source audit, not re-created as a wager.
    if DATE=='2026-10-28':
        for audit_dir in audit_dirs:
            fp=audit_dir/'postmortem_rows.json'
            if fp.exists():
                old=json.loads(fp.read_text())
                groups['dabble_oct28_slip']=[byid.get(r['id'],r) for r in old['dabble_slip']]
                sources.append(str(fp.relative_to(ROOT)))
                break
    for r in allrows:
        if str(r.get('ticket_key','')).endswith(':normalized'):
            groups.setdefault(r['ticket_key'],[]).append(r)
    def enrich(r):
        p=r.get('model_prob');m=r.get('market_nv') if r.get('market_nv') is not None else r.get('market_prob',r.get('fair_prob'))
        # Kalshi ask is recorded separately; it is not a sportsbook no-vig probability.
        cal=fc.apply(prior,dict(p=p,m=m,side=r.get('selection'),league=r['league'])) if p is not None else None
        g=boxes.get(str(r['event_id']));box=(g or {}).get('players',{}).get(norm_name(r.get('player') or ''))
        exp=nba_expected(r['player'],target_eids,DATE) if r['league']=='nba' and r.get('player') else None
        mins=(box or {}).get('min') or (box or {}).get('toi');expected=exp and exp['emin']
        result=r.get('result');actual=r.get('actual')
        cause=None;why=None
        if result=='loss':
            cause='noise';why='A single miss does not establish systematic error; no stronger cached evidence.'
            if box is None or box.get('dnp'):
                cause='injury/lineup';why='Missing participation evidence; requires source review, not an inferred injury.'
            elif expected and mins is not None and ((r.get('selection')=='under' and mins>=1.15*expected) or (r.get('selection')=='over' and mins<=.85*expected)):
                # Teammate absences (box DNP with an injury reason) turn a minutes spike into a lineup cause.
                outs=[n for n,q in (g or {}).get('players',{}).items() if q.get('team')==box.get('team') and q.get('dnp_reason') and 'COACH' not in q['dnp_reason'].upper()]
                if r.get('selection')=='under' and outs:
                    cause='injury/lineup';why=f'Observed {mins:.1f} minutes versus prior-only mean {expected:.1f}; teammates out: {", ".join(outs[:5])}.'
                else:
                    cause='minutes/TOI';why=f'Observed {mins:.1f} minutes versus prior-only mean {expected:.1f}.'
            elif p is not None and m is not None and p-m>=.15:
                cause='market qualification' if r['league']=='nhl' and r.get('selection')=='under' else 'model bias'
                why=f'Model exceeds captured books by {100*(p-m):.1f} points; association, not a causal diagnosis.'
            elif m is not None and r.get('close_fair') is not None and m-r['close_fair']>=.05:
                cause='stale line';why='Captured entry/close deterioration >=5 points; close may use different shrink, provisional.'
        return dict(id=r.get('id'),event_id=r['event_id'],league=r['league'],player=r.get('player'),market=r['market'],selection=r.get('selection'),line=r.get('line'),model_prob=p,calibrated_prob=cal,book_prob=m,venue_ask=r.get('venue_price'),result=result,actual=actual,minutes=mins,expected_minutes=expected,root_cause=cause,evidence=why)
    out={k:[enrich(r) for r in rs] for k,rs in groups.items()}
    totals={k:dict(n=len(rs),results=dict(Counter(r['result'] for r in rs)),miss_causes=dict(Counter(r['root_cause'] for r in rs if r['result']=='loss'))) for k,rs in out.items()}
    doc=dict(date=DATE,calibration=f'Counterfactual walk-forward fit using only slates before {DATE}; not the original displayed calibrated probability. Missing Model/book inputs stay null.',sources=sources,summary=totals,groups=out)
    dest=ROOT/'data/iteration';dest.mkdir(parents=True,exist_ok=True);(dest/f'postmortem_{DATE}.json').write_text(json.dumps(doc,indent=2))
    pc=lambda p:'—' if p is None else f'{p:.1%}'
    slip_note='Cached prior audit supplies the 16-leg Dabble slip; payout remains unverified.' if 'dabble_oct28_slip' in groups else ''
    lines=[f'# Miss post-mortem — {DATE} PT','',doc['calibration'],'',f'Cohorts overlap. Root causes are evidence-based hypotheses. Kalshi asks are separate from sportsbook probabilities; absent models are not reconstructed. {slip_note}'.rstrip(),'', 'Systematic fixes: reject Kalshi records in Dabble importer; normalize newer Kalshi schemas by ticker/date/team pair; retain original malformed rows and mark their ticket settlement superseded; exclude market-blended probabilities from model-only reliability. Prior NBA history/market qualification fixes were already implemented; no distribution change justified by these misses.']
    for k,rs in out.items():
        lines += ['',f'## {k}', '',json.dumps(totals[k]),'','| Player / market / side / line | Model | Calibrated | Book | Ask | Actual | Cause | Evidence |','|---|---:|---:|---:|---:|---:|---|---|']
        for r in rs:
            if r['result']!='loss':continue
            lines.append(f"| {r['player']} / {r['market']} / {r['selection']} {r['line']} | {pc(r['model_prob'])} | {pc(r['calibrated_prob'])} | {pc(r['book_prob'])} | {r['venue_ask']} | {r['actual']} | {r['root_cause']} | {r['evidence']} |")
    (dest/f'postmortem_{DATE}.md').write_text('\n'.join(lines)+'\n');print(json.dumps(totals,indent=1))
if __name__=='__main__':main()
