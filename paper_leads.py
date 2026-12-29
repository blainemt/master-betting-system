"""Recorder-only paper selection; settlement belongs to models.pick_tracking. No network operations."""
import hashlib
import json
import math
import os
import sqlite3
import statistics
from pathlib import Path
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parent
START = '2026-10-21'
ANGLES = ('nhl_sog_early', 'nfl_resid', 'nhl_sog_b2b_under')
FROZEN_HASH = 'de5c0faa7155ca989e2b5c4906509bd0280aa923ed5995c6c7ed28766aed259f'

def data_dir():
    return Path(os.environ.get('MB_DATA_DIR', ROOT / 'data'))

def stamp(s):
    return datetime.fromisoformat(s.replace('Z', '+00:00')).timestamp()

def decimal(p):
    return 1 + (p / 100 if p > 0 else 100 / -p)

def novig(a, b):
    x,y=1/decimal(a),1/decimal(b)
    lo,hi=.00001,100.
    for _ in range(60):
        k=(lo+hi)/2
        if x**k+y**k>1: lo=k
        else: hi=k
    k=(lo+hi)/2
    return x**k/(x**k+y**k)

def snapshot(leg, cutoff, earliest=False):
    """Latest coherent pair per book; pairs never cross capture timestamps."""
    path=Path(os.environ.get('MB_SNAPSHOT_DB',data_dir()/'snapshots.db'))
    if not path.exists(): return []
    with sqlite3.connect(f'file:{path}?mode=ro',uri=True) as c:
        c.row_factory=sqlite3.Row
        rows=c.execute('SELECT * FROM line_snapshot WHERE league=? AND event_id=? AND market=? AND ifnull(player,\'\')=? ORDER BY fetched_at,id', (leg['league'],leg['event_id'],leg['market'],leg.get('player') or '')).fetchall()
    groups={}
    for r in rows:
        if stamp(r['fetched_at'])>stamp(cutoff) or r['source'] in ('Dabble','PrizePicks','Underdog','DK Pick6','Kalshi'): continue
        line=r['line']
        if leg['market']=='SPREAD' and r['selection']=='away' and line is not None: line=-line
        key=(r['source'],r['fetched_at'],line)
        groups.setdefault(key,{})[r['selection']]=r['price']
    paired=[]
    for (book,at,line),sides in groups.items():
        labels=('over','under') if 'over' in sides else ('home','away')
        if not all(sides.get(s) for s in labels): continue
        if leg['market']=='SPREAD' and leg.get('selection')=='away' and line is not None: line=-line
        paired.append(dict(book=book,line=line,over_price=sides[labels[0]],under_price=sides[labels[1]],price_sides=list(labels),source=book,captured_at=at))
    if earliest and paired:
        first=min(stamp(q['captured_at']) for q in paired)
        paired=[q for q in paired if stamp(q['captured_at'])==first]
    latest={}
    for q in paired:
        if q['book'] not in latest or stamp(q['captured_at'])>stamp(latest[q['book']]['captured_at']): latest[q['book']]=q
    return list(latest.values())

def info(quotes, line, side):
    qs=[q for q in quotes if q['line']==line]
    ps=[novig(q['over_price'],q['under_price']) for q in qs]
    best=max(qs,key=lambda q:decimal(q[side+'_price'])) if qs else None
    return dict(consensus_no_vig=(statistics.mean(ps) if side=='over' else 1-statistics.mean(ps)) if ps else None,best_price=best[side+'_price'] if best else None,best_book=best['book'] if best else None)

def back_to_back(event, player, now):
    path=Path(os.environ.get('MB_SNAPSHOT_DB',data_dir()/'snapshots.db'))
    if not path.exists():return False
    from datetime import timedelta
    from zoneinfo import ZoneInfo
    with sqlite3.connect(f'file:{path}?mode=ro',uri=True) as c:
        c.row_factory=sqlite3.Row
        identities=c.execute("SELECT DISTINCT team FROM lineup_snapshot WHERE league='nhl' AND event_id=? AND player=? AND fetched_at<=?",(event['event_id'],player,now)).fetchall()
        teams={r['team'] for r in identities if r['team']}
        if len(teams)!=1:return False
        team=teams.pop()
        schedules=[dict(r) for r in c.execute("SELECT * FROM event_snapshot WHERE league='nhl' AND fetched_at<=?",(now,))]
    current=[r for r in schedules if r['event_id']==event['event_id'] and team in (r['home_abbr'],r['away_abbr'],r['home'],r['away'])]
    if not current:return False
    day=datetime.fromtimestamp(stamp(event['start_utc']),ZoneInfo('America/New_York')).date()
    return any(r['event_id']!=event['event_id'] and team in (r['home_abbr'],r['away_abbr'],r['home'],r['away']) and datetime.fromtimestamp(stamp(r['start_utc']),ZoneInfo('America/New_York')).date()==day-timedelta(days=1) for r in schedules)


def generate(a,now=None):
    """One entry per athlete/market/angle, first observation only; no backfill."""
    import edge_log
    now=now or datetime.now(timezone.utc).isoformat()
    if now[:10]<START:return []
    artifact_path=data_dir()/'paper_leads/nfl_resid_v1.json'
    if not artifact_path.exists(): artifact_path=ROOT/'research/nfl_resid_v1.json'
    artifact=json.loads(artifact_path.read_text()) if artifact_path.exists() else None
    if artifact:
        unsigned={k:v for k,v in artifact.items() if k!='sha256'}
        if artifact['sha256']!=FROZEN_HASH or hashlib.sha256(json.dumps(unsigned,sort_keys=True).encode()).hexdigest()!=artifact['sha256']:raise ValueError('Frozen model hash mismatch')
    path=Path(os.environ.get('MB_SNAPSHOT_DB',data_dir()/'snapshots.db'))
    if not path.exists():return []
    with sqlite3.connect(f'file:{path}?mode=ro',uri=True) as c:
        candidates=c.execute("SELECT DISTINCT league,event_id,player,market FROM line_snapshot WHERE (league='nhl' AND market='PROP:player_shots_on_goal') OR (league='nfl' AND market IN ('PROP:player_receptions','PROP:player_reception_yds'))").fetchall()
    generated=[]
    for league,eid,player,market in candidates:
      for angle in (('nhl_sog_early','nhl_sog_b2b_under') if league=='nhl' else ('nfl_resid',)):
        tag='paper:'+angle
        with a.db() as c:
            event=c.execute('SELECT * FROM events WHERE event_id=?',(eid,)).fetchone()
            # Historical recorder rows cannot generate a prospective entry. Avoid
            # scanning the whole immutable ledger for each expired candidate.
            if not event or stamp(event['start_utc'])<=stamp(now) or stamp(event['start_utc'])<stamp(START+'T00:00:00Z'):continue
            previous=[dict(r) for r in c.execute('SELECT * FROM pick_log WHERE flags LIKE ?',('%'+tag+'%',)) if tag in json.loads(r['flags'] or '[]')]
        if any(r['event_id']==eid and r['player']==player and r['market']==market for r in previous):continue
        if any(any(f.startswith('paper:stop:') for f in json.loads(r['flags'] or '[]')) for r in previous):continue
        if sum(r['result'] in ('win','loss','push') for r in previous)>=200:continue
        if angle=='nhl_sog_b2b_under' and (not event or not back_to_back(dict(event),player,now)):continue
        if not event or stamp(event['start_utc'])<=stamp(now) or stamp(event['start_utc'])<stamp(START+'T00:00:00Z'):continue
        if league=='nfl' and (not artifact or event['start_utc'][:10]<START):continue
        leg=dict(league=league,event_id=eid,player=player,market=market)
        qs=snapshot(leg,now,earliest=angle=='nhl_sog_early')
        if not qs:continue
        # Opening entries must be observed prospectively, within 15 minutes of capture.
        if angle=='nhl_sog_early' and (stamp(now)-min(stamp(q['captured_at']) for q in qs)>900 or min(q['captured_at'][:10] for q in qs)<START):continue
        line=sorted({q['line'] for q in qs},key=lambda x:(-sum(q['line']==x for q in qs),x))[0]
        p=info(qs,line,'over')['consensus_no_vig'];model=p
        if league=='nfl':
            beta=artifact['markets'][market.removeprefix('PROP:')]['intercept']
            model=1/(1+math.exp(-(math.log(p/(1-p))+beta)))
            if abs(model-p)<.0005:continue
        side='under' if angle=='nhl_sog_b2b_under' else 'over' if model>=p else 'under'
        # NHL fixed over hypothesis; no selection based on subsequent movement.
        details=info(qs,line,side)
        leg.update(selection=side,line=line,angle=angle,paper_only=True,model_version=artifact['sha256'] if league=='nfl' else angle+'-v1',venue=details['best_book'],venue_price=details['best_price'],venue_implied=1/decimal(details['best_price']),book_prices=[dict(book=q['book'],line=q['line'],selection=quote_side,price=q[quote_side+'_price'],captured_at=q['captured_at']) for q in qs for quote_side in ('over','under')],flags=['paper only',tag,'frozen_model='+ (artifact['sha256'] if league=='nfl' else angle+'-v1')],ranking_source='paper_leads',start_utc=event['start_utc'],p=model if side=='over' else 1-model,p_model=model if side=='over' else 1-model,p_market=p if side=='over' else 1-p,fair_prob=p if side=='over' else 1-p,n_books=len(qs),confidence='paper')
        leg['leg_key']=':'.join(str(leg[k]) for k in ('angle','league','event_id','player','market','selection','line'))
        edge_log.log_legs(a,[leg]);generated.append(leg)
    return generated


def render(a, limit=100, angle='', status=''):
    from html import escape
    with a.db() as c:
        rows=[dict(r) for r in c.execute("SELECT * FROM pick_log WHERE flags LIKE '%paper:%' OR ranking_source='paper_leads' ORDER BY id DESC")]
        has_settlements=c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='pick_settlement'").fetchone()
        settlements={r[0]:json.loads(r[1]) for r in c.execute('SELECT pick_id,payload FROM pick_settlement')} if has_settlements else {}
    angles=sorted({tag for r in rows for tag in json.loads(r.get('flags') or '[]') if isinstance(tag,str) and tag.startswith('paper:')})
    for r in rows: r.update(settlements.get(r['id'],{}))
    rows=[r for r in rows if (not angle or angle in json.loads(r.get('flags') or '[]')) and (status not in ('settled','pending') or (r.get('result') in ('win','loss','push','void')) == (status=='settled'))][:limit]
    body='<section class="card"><h3>Paper leads — PAPER ONLY</h3><p>INFO ONLY: consensus no-vig probability and best recorded price/book. No real-money eligibility.</p>'
    body+='<form method=get action=/picks><input type=hidden name=tickets value=1><label>Paper angle <select name=paper_angle><option value="">All paper tags</option>'+''.join('<option value="'+escape(tag,quote=True)+'"'+(' selected' if tag==angle else '')+'>'+escape(tag)+'</option>' for tag in angles)+'</select></label><label>Result <select name=paper_status>'+''.join('<option value="'+key+'"'+(' selected' if key==status else '')+'>'+label+'</option>' for key,label in [('', 'All results'),('pending','Pending'),('settled','Settled')])+'</select></label><button>Filter paper entries</button></form>'
    body+='<p>Grading path: models.pick_tracking.update(a) records outcomes and captured pregame CLV in pick_settlement. Review the frozen pick scorecard after the scheduled grading run. Missing outcomes remain pending or unresolved; CLV uses captured quotes, not an official close.</p>'
    from picks_view import table
    if not rows:
        body += '<p>No recorded paper leads: prospective angle filters require captured pregame quotes. Check recorder and scheduler health in Models, then wait for eligible games.</p>'
    body+=table(['Angle tag','Player','Selection','Line','Consensus no-vig','Best price (book)','Result','Probability CLV','Line CLV','Grading status'],[(r['flags'],r['player'],r['selection'],r['line'],f"{r['market_nv']:.1%}" if r['market_nv'] is not None else '—',f"{r['venue_price']} ({r['venue']})" if r.get('venue_price') is not None else '—',r.get('result') or 'pending',f"{r['prob_clv']:+.1%}" if r.get('prob_clv') is not None else '—',f"{r['line_clv']:+g}" if r.get('line_clv') is not None else '—',r.get('grading_status') or '—') for r in rows])
    return body+'</section>'
