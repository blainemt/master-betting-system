"""Manual capper observations; no scraping or quote fetching."""
import math
from datetime import datetime, timezone

def init(c):
 c.execute('''CREATE TABLE IF NOT EXISTS capper_picks(id INTEGER PRIMARY KEY,created_at TEXT,capper TEXT,source_url TEXT,league TEXT,event_id TEXT,player TEXT,market TEXT,selection TEXT,line REAL,price REAL,stake_units REAL,posted_at TEXT,result TEXT,graded_at TEXT,notes TEXT,prob REAL,close_prob REAL)''')

def resolve_event(a,league,player,market,posted):
 from datetime import timedelta
 end=(posted+timedelta(hours=48)).isoformat()
 with a.db() as c:
  events=c.execute('SELECT * FROM events WHERE league=? AND start_utc>? AND start_utc<=?',(league,posted.isoformat(),end)).fetchall()
  matches=[]
  for e in events:
   if market in ('ML','SPREAD','TOTAL'):
    if a.norm_name(player) in {a.norm_name(e[k] or '') for k in ('home','away','home_abbr','away_abbr')}:matches.append(e['event_id'])
   else:
    names=c.execute('SELECT player FROM forecasts WHERE event_id=? UNION SELECT player FROM quotes WHERE event_id=?',(e['event_id'],e['event_id'])).fetchall()
    if any(a.norm_name(r[0] or '')==a.norm_name(player) for r in names):matches.append(e['event_id'])
  return matches[0] if len(matches)==1 else None

def link(a,form):
 ident=int(form['id'][0]);event=form['event_id'][0]
 with a.db() as c:
  r=c.execute("SELECT * FROM capper_picks WHERE id=? AND result='pending'",(ident,)).fetchone();e=c.execute('SELECT * FROM events WHERE event_id=?',(event,)).fetchone()
  if not r or not e or r['league']!=e['league'] or datetime.fromisoformat(r['posted_at'])>=datetime.fromisoformat(e['start_utc']):raise ValueError('Choose a matching event after the posted time')
  c.execute("UPDATE capper_picks SET event_id=? WHERE id=? AND result='pending'",(event,ident))
 return 'Linked pick to event'


def save(a,form):
 get=lambda k,default='':form.get(k,[default])[0]
 lines=get('bulk').splitlines() if get('bulk').strip() else [' | '.join(get(k) for k in ['capper','league','player','market','selection','line','price','posted_at'])]
 pending=[]
 for i,line in enumerate(lines,1):
  if not line.strip():continue
  fields=[x.strip() for x in line.split('|')]
  if len(fields)!=8:raise ValueError(f'Line {i}: expected eight pipe-separated fields')
  capper,lg,player,market,side,threshold,price,posted=fields;lg=lg.lower();side=side.lower()
  if not capper or not player or lg not in ('nba','nhl','nfl'):raise ValueError(f'Line {i}: capper, player/team and NBA/NHL/NFL required')
  aliases={'ml':'ML','spread':'SPREAD','total':'TOTAL'}
  market=aliases.get(market.lower(),market)
  if market not in ('ML','SPREAD','TOTAL'):
   market=a.app_picks.ALIASES.get(market.lower(),market.removeprefix('PROP:'))
   if market not in set(a.app_picks.ALIASES.values()):raise ValueError('Unsupported market')
   market='PROP:'+market
  if side not in (('home','away') if market in ('ML','SPREAD') else ('over','under')):raise ValueError('Choose home/away for sides or over/under for totals/props')
  at=datetime.fromisoformat(posted.replace('Z','+00:00'))
  if at.tzinfo is None:raise ValueError('Posted time must include timezone')
  at=at.astimezone(timezone.utc)
  if at>datetime.now(timezone.utc):raise ValueError('Posted time is in the future')
  number=lambda v:float(v) if v else None
  threshold=number(threshold);price=number(price);stake=float(get('stake_units','1') or 1);prob=number(get('prob'))
  if any(v is not None and not math.isfinite(v) for v in (threshold,price,stake,prob)) or stake<=0 or (price is not None and abs(price)<100) or (prob is not None and not 0<prob<1):raise ValueError('Invalid line, American price, stake or probability')
  if market!='ML' and threshold is None:raise ValueError('Line required')
  if market=='ML':threshold=None
  event=get('event_id') or resolve_event(a,lg,player,market,at)
  with a.db() as c:
   if event:
    e=c.execute('SELECT * FROM events WHERE event_id=? AND league=?',(event,lg)).fetchone()
    if not e or at>=datetime.fromisoformat(e['start_utc']):raise ValueError('Event must match league and pick must precede start')
  pending.append((datetime.now(timezone.utc).isoformat(),capper,get('source_url'),lg,event,player,market,side,threshold,price,stake,at.isoformat(),'pending',get('notes'),prob))
 with a.db() as c:
  c.executemany('INSERT INTO capper_picks(created_at,capper,source_url,league,event_id,player,market,selection,line,price,stake_units,posted_at,result,notes,prob) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',pending)
 return f'Saved {len(pending)} picks. Missing event IDs remain pending for review.'

def grade(a):
 n=0
 with a.db() as c:
  for r in c.execute("SELECT * FROM capper_picks WHERE result='pending' AND event_id IS NOT NULL").fetchall():
   e=c.execute('SELECT * FROM events WHERE event_id=?',(r['event_id'],)).fetchone()
   result=a.grade(dict(r,manual_result=None),e)
   if result:
    close=None
    quotes=c.execute("SELECT * FROM quotes WHERE event_id=? AND market=? AND COALESCE(player,'')=? AND pregame=1 AND fetched_at<? ORDER BY fetched_at,id",(r['event_id'],r['market'],r['player'] if r['market'].startswith('PROP:') else '',e['start_utc'])).fetchall()
    books={}
    for q in quotes:
     expected=-(r['line'] or 0) if r['market']=='SPREAD' and q['selection']!=r['selection'] else r['line']
     if q['line']!=expected:continue
     books.setdefault(q['book'],{})[q['selection']]=q
    ps=[]
    other=a.OPP[r['selection']]
    for sides in books.values():
     if r['selection'] not in sides or other not in sides:continue
     left,right=sides[r['selection']],sides[other]
     if left['fetched_at']!=right['fetched_at']:continue
     vals=[100/(q['price']+100) if q['price']>0 else -q['price']/(-q['price']+100) for q in [left,right] if q['price']]
     if len(vals)==2:ps.append(vals[0]/sum(vals))
    if ps:close=sum(ps)/len(ps)
    c.execute('UPDATE capper_picks SET result=?,graded_at=?,close_prob=? WHERE id=?',(result,datetime.now(timezone.utc).isoformat(),close,r['id']));n+=1
 return n

def scoreboard(rows):
 groups={}
 for r in rows:groups.setdefault(r['capper'],[]).append(r)
 out=[]
 for name,rs in sorted(groups.items()):
  settled=[r for r in rs if r['result'] in ('win','loss')];priced=[r for r in rs if r['result'] in ('win','loss','push') and r['price'] is not None];risk=sum(r['stake_units'] for r in priced)
  decimal=lambda r:1+(r['price']/100 if r['price']>0 else 100/-r['price'])
  profit=sum(r['stake_units']*((decimal(r)-1) if r['result']=='win' else -1 if r['result']=='loss' else 0) for r in priced)
  clv=[decimal(r)*r['close_prob']-1 for r in priced if r['close_prob'] is not None]
  ll=[-math.log(r['prob'] if r['result']=='win' else 1-r['prob']) for r in settled if r['prob'] is not None]
  out.append(dict(capper=name,n=len(settled),pending=sum(r['result']=='pending' for r in rs),hit_rate=sum(r['result']=='win' for r in settled)/len(settled) if settled else None,roi=profit/risk if risk else None,clv=sum(clv)/len(clv) if clv else None,logloss=sum(ll)/len(ll) if ll else None))
 return out

def view(a,flash=''):
 with a.db() as c:rows=[dict(r) for r in c.execute('SELECT * FROM capper_picks ORDER BY id DESC')]
 import edge_log
 edge_log.surface(a,[dict(r,p=r.get('prob'),p_model=r.get('prob'),ranking_source='capper:'+r['capper'],flags=['capper:'+r['capper']]) for r in rows if r.get('capper') not in ('sam','sasser') or 'live first-seen capture' not in (r.get('notes') or '')],'cappers')
 body=flash+'<h1>Capper tracker</h1><p>Manual picks. Missing event IDs remain pending. ROI uses priced settled stakes, including pushes. CLV uses captured same-line paired pregame quotes. Probability is for the selected side.</p><details><summary>Add picks manually</summary><form method="post" action="/cappers">'
 for k in ['capper','source_url','league','event_id','player','market','selection','line','price','posted_at','stake_units','prob','notes']:body+=f'<label>{k}<input name="{k}" value="{1 if k=="stake_units" else ""}"></label>'
 body+='<label>Bulk paste: capper | league | player or team | market | over/under/home/away | line | price | posted time<textarea name="bulk" rows="8"></textarea></label><button>Save picks</button></form></details><h2>Scoreboard</h2><table><tr><th>Capper</th><th>n</th><th>Pending</th><th>Hit rate</th><th>ROI</th><th>Avg CLV</th><th>Log loss</th></tr>'
 for r in scoreboard(rows):body+='<tr>'+''.join('<td>'+a.E((f'{r[k]:.1%}' if k in ('hit_rate','roi','clv') else str(r[k])) if r[k] is not None else 'unavailable')+'</td>' for k in ['capper','n','pending','hit_rate','roi','clv','logloss'])+'</tr>'
 body+='</table><h2>Picks</h2><table><tr><th>Capper</th><th>Player/team</th><th>Market</th><th>Selection</th><th>Result</th></tr>'
 for r in rows:
  body+='<tr>'+''.join('<td>'+a.E(str(r[k]))+'</td>' for k in ['capper','player','market','selection','result'])+'</tr>'
  if r['result']=='pending' and not r['event_id']:body+=f'<tr><td colspan=5><form method=post action=/cappers/link><input type=hidden name=id value={r["id"]}><label>Event ID for pick {r["id"]}<input name=event_id required></label><button>Link event</button></form></td></tr>'
 from outside_models.collector import view as outside_view
 manual=body[body.index('<details>'):body.index('<h2>Scoreboard')];body=body.replace(manual,'');body=body.replace('<h2>Picks',manual+'<h2>Picks');body=body.replace('<table>','<div class=tw><table class="tbl sortable">').replace('</table>','</table></div>')
 return a.page('Capper tracker',body+'</table></div>'+outside_view(a),'cappers')
