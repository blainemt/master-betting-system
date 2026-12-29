import sys
sys.dont_write_bytecode=True
import json,math,sqlite3,hashlib,argparse,shutil
from pathlib import Path
from datetime import datetime,timezone
from collections import Counter,defaultdict
import numpy as np
from _moreless_audit import ROOT,OUT,PT,ro,dt,day,valid,stat,dump
from models.harness import norm_name
from models.v2 import runtime
from engine import injury_gate,cal_blend
from feeds import dabble_board as dbd
DAY='2026-10-30';MAX_QUOTE_S=21600

def age(at,now):return (now-dt(at)).total_seconds()/60 if at else None

def board_input(fetch=False,label='initial'):
 if fetch:
  try:
   b=dbd.fetch();dump(f'dabble_{label}.json',b);return b
  except Exception as ex:
   dump(f'dabble_{label}_error.json',dict(error=str(ex),at=datetime.now(timezone.utc).isoformat()))
   if label=='refresh_1145':raise
 c=ro('dabble_board');at=c.execute('select max(fetched_at) from board').fetchone()[0];rs=[dict(r) for r in c.execute('select * from board where fetched_at=?',(at,))];c.close()
 for r in rs:r['key']=r.pop('player_key')
 return dict(fetched_at=at,source='read-only data/dabble_board.db fallback',leagues=sorted({r['league'] for r in rs}),errors={},rows=rs)

def american(p):
 if p is None or not isinstance(p,(float,int)) or abs(p)<1:return None
 return 100/(100+p) if p>0 else -p/(100-p)

def exact_book_index(c,events,now):
 pairs=defaultdict(dict);venues=defaultdict(list)
 for eid in events:
  for v in c.execute('select * from quotes where event_id=? order by fetched_at,id',(eid,)):
   r=dict(v)
   if not r.get('player') or not r.get('fetched_at') or dt(r['fetched_at'])>now or dt(r['fetched_at'])>=dt(events[eid]['start_utc']) or not r.get('market','').startswith('PROP:') or r['selection'] not in ('under','over'):continue
   k=(eid,norm_name(r['player']),stat(r['market']))
   if r['book'] in ('PrizePicks','Underdog'):
    venues[k].append(r);continue
   if r['book'] in ('Dabble','Kalshi') or (now-dt(r['fetched_at'])).total_seconds()>MAX_QUOTE_S:continue
   pairs[k+(r['book'],r['line'])][r['selection']]=r
 ix=defaultdict(list)
 for k,ss in pairs.items():
  if len(ss)!=2:continue
  o,u=ss['over'],ss['under'];a,b=american(o['price']),american(u['price'])
  if a is None or b is None or abs((dt(o['fetched_at'])-dt(u['fetched_at'])).total_seconds())>600:continue
  ix[k[:3]+(k[4],)].append(dict(book=k[3],over=a/(a+b),under=b/(a+b),over_quote_id=o['id'],under_quote_id=u['id'],fetched_at=min(o['fetched_at'],u['fetched_at']),age_minutes=max(age(o['fetched_at'],now),age(u['fetched_at'],now))))
 # Only the latest snapshot for each venue/player/stat/line/side; retain actual offered lines, not probabilities.
 vv={}
 for k,rs in venues.items():
  at_by_book={b:max(r['fetched_at'] for r in rs if r['book']==b) for b in {r['book'] for r in rs}}
  vv[k]=[dict(venue=r['book'],line=r['line'],side=r['selection'],fetched_at=r['fetched_at'],age_minutes=age(r['fetched_at'],now),price=r['price']) for r in rs if r['fetched_at']==at_by_book[r['book']]]
 return ix,vv

def prior_toi(players):
 cache=OUT/'prior_toi.json'
 if cache.exists():return json.loads(cache.read_text())
 hist=defaultdict(dict);names_path=ROOT/'data/raw/nhl_names.json';names=json.loads(names_path.read_text()) if names_path.exists() else {}
 for p in (ROOT/'data/raw/nhl_box').glob('*.json'):
  try:
   b=json.loads(p.read_text());start=b.get('startTimeUTC')
   if not start or day(start)>=DAY or b.get('gameState') not in ('OFF','FINAL'):continue
   for side in ('awayTeam','homeTeam'):
    for grp in ('forwards','defense','goalies'):
     for a in b.get('playerByGameStats',{}).get(side,{}).get(grp,[]):
      pid=str(a['playerId']);name=norm_name(names.get(pid,''))
      if name not in players or not a.get('toi'):continue
      m,s=map(float,a['toi'].split(':'));v=m+s/60
      if v>0:hist[name][str(b['id'])]=dict(date=day(start),toi=v)
  except (ValueError,TypeError,KeyError):continue
 # ESPN cached boxes supplement native cache (same-date native wins dedup below).
 for dirname in ['nhl_espn','w29_boxes','w38_boxes','g_final_20261029']:
  for p in (ROOT/'data/raw'/dirname).glob('*.json'):
   try:
    b=json.loads(p.read_text());comp=b['header']['competitions'][0];date=day(comp['date'])
    if date>=DAY or not comp['status']['type'].get('completed'):continue
    for team in b.get('boxscore',{}).get('players',[]):
     for cat in team.get('statistics',[]):
      if 'TOI' not in cat.get('labels',[]):continue
      for a in cat.get('athletes',[]):
       name=norm_name(a['athlete']['displayName'])
       if name not in players or a.get('didNotPlay'):continue
       v=dict(zip(cat.get('labels',[]),a.get('stats',[]))).get('TOI')
       if not v:continue
       m,s=map(float,v.split(':'));tm=m+s/60
       if tm>0 and not any(x['date']==date for x in hist[name].values()):hist[name][b['header']['id']]=dict(date=date,toi=tm)
   except (ValueError,TypeError,KeyError):continue
 out={}
 for name,rs in hist.items():
  z=sorted(rs.values(),key=lambda r:r['date'])[-10:];out[name]=dict(mean=float(np.mean([r['toi'] for r in z])),n=len(z),max_date=z[-1]['date'],source='prior played-game last <=10 TOI mean; descriptive proxy, not model expected TOI')
 dump('prior_toi.json',out);return out

def build(b,label):
 now=datetime.now(timezone.utc);c=ro('master');events={str(r['event_id']):dict(r) for r in c.execute("select * from events where league in ('nba','nhl','nfl')") if r['start_utc'] and day(r['start_utc'])==DAY and dt(r['start_utc'])>now and not r['completed']}
 predictions={};pred_paths={}
 for lg in ['nba','nhl','nfl']:
  p=ROOT/f'data/predictions/{lg}_{DAY}.json'
  if p.exists():
   raw=p.read_bytes();d=json.loads(raw);predictions[lg]=d;pred_paths[lg]=dict(path=str(p.relative_to(ROOT)),sha256=hashlib.sha256(raw).hexdigest(),generated=d.get('generated'),model_version=d.get('model_version'));(OUT/f'prediction_{label}_{lg}.json').write_bytes(raw)
 # Freeze source files once for this offline build; runtime reads only these research copies.
 runtime_dir=OUT/f'runtime_{label}';runtime_dir.mkdir(exist_ok=True)
 for lg,d in predictions.items():(runtime_dir/f'{lg}_{DAY}.json').write_text(json.dumps(d)+'\n')
 runtime.PRED=str(runtime_dir)
 cal_bytes=Path(cal_blend.PARAMS).read_bytes();cal_path=OUT/f'calibration_{label}.json';cal_path.write_bytes(cal_bytes)
 injury=injury_gate.load(now);bookix,venues=exact_book_index(c,events,now)
 saved={}
 for eid in events:
  for v in c.execute("select * from pick_log where event_id=? and venue='Dabble' and shown_at<start_utc order by shown_at,id",(eid,)):
   v=dict(v)
   if dt(v['shown_at'])<=now and valid(v.get('model_prob')):saved[(eid,norm_name(v['player'] or ''),stat(v['market']),v['selection'],v['line'])]=v
 c.close();toi=prior_toi(set(predictions.get('nhl',{}).get('players',{})))
 history=json.loads((OUT/'results.json').read_text())['panels']['Dabble'];reasons=Counter();allrows=[];gated=[];identity=[]
 for br in b['rows']:
  lg=br['league']
  if not br.get('start_utc') or day(br['start_utc'])!=DAY or dt(br['start_utc'])<=now:reasons['not_today_pregame']+=1;continue
  name=norm_name(br['player']);pl=predictions.get(lg,{}).get('players',{}).get(name);mk='player_'+br['stat'];m=(pl or {}).get('markets',{}).get(mk)
  if not pl or not m:reasons[f'{lg}:missing_saved_distribution']+=1;continue
  # Match explicit Dabble teams and exact advertised start to ESPN, with player prediction event as NBA cross-check.
  matches=[e for e in events.values() if e['league']==lg and abs((dt(e['start_utc'])-dt(br['start_utc'])).total_seconds())<=120 and (br['game']==e['away']+' @ '+e['home'] or (e['away'] in br['game'] and e['home'] in br['game']))]
  if len(matches)!=1:
   matches=[e for e in events.values() if e['league']==lg and str(pl.get('event_id'))==e['event_id'] and abs((dt(e['start_utc'])-dt(br['start_utc'])).total_seconds())<=120]
  if len(matches)!=1:reasons[f'{lg}:unmatched_event']+=1;identity.append(dict(board=br,prediction_event=pl.get('event_id')));continue
  e=matches[0];eid=e['event_id'];line=br['line']
  if lg=='nba' and str(pl.get('event_id'))!=eid:reasons['nba:prediction_event_mismatch']+=1;continue
  if dt(predictions[lg]['generated'])>now:reasons['future_prediction_generation']+=1;continue
  if m.get('features_asof') and str(m['features_asof'])[:10]>=DAY:reasons['features_not_strict_prior_date']+=1;continue
  mass=runtime.probabilities(lg,DAY,br['player'],mk,line)
  if not mass or mass.get('saturated') or mass.get('rejected'):reasons[f'{lg}:no_probabilities']+=1;continue
  refs=bookix.get((eid,name,br['stat'],line),[]);nv_over=float(np.median([q['over'] for q in refs])) if refs else None
  for side in ['over','under']:
   if not br.get(side):continue
   p=mass[side];push=mass['push'];r=dict(league=lg,event_id=eid,player=br['player'],market='PROP:'+mk,stat=br['stat'],side=side,selection=side,line=line,start_utc=e['start_utc'],board_start_utc=br['start_utc'],game=e['away_abbr']+'@'+e['home_abbr'],game_label=br['game'],start_pt=dt(e['start_utc']).astimezone(PT).strftime('%-I:%M %p PT'),model=p,model_source='saved daily served PMF/quantiles evaluated at current exact Dabble strike',model_generated=predictions[lg]['generated'],model_family=m.get('family'),features_asof=m.get('features_asof'),training_cutoff=m.get('training_cutoff'),push=push,board_fetched_at=b['fetched_at'],board_age_minutes=age(b['fetched_at'],now),dabble_side_price=br.get(side+'_price'),expected_minutes=pl.get('projected_minutes_adjusted',pl.get('projected_minutes')),expected_toi=pl.get('projected_toi',pl.get('expected_toi')),prior_toi=toi.get(name),model_mean=m.get('mean'),predictive_sd=m.get('predictive_sd'),history_n=pl.get('history_n'),uncertainty_validated=m.get('uncertainty_validated'),injury_status=None if str(pl.get('injury_status','')).lower() in ('not listed','none','') else pl.get('injury_status'),raw_prediction_injury_status=pl.get('injury_status'),book_exact_refs=refs,book_no_vig=(nv_over if side=='over' else 1-nv_over) if nv_over is not None else None,book_method='median exact-line paired sportsbook no-vig' if refs else 'unavailable',book_age_minutes=max((q['age_minutes'] for q in refs),default=None),other_venue_lines=venues.get((eid,name,br['stat']),[]),flags=[])
   sv=saved.get((eid,name,br['stat'],side,line));mirror=False
   if not sv and not float(line).is_integer():sv=saved.get((eid,name,br['stat'],'under' if side=='over' else 'over',line));mirror=bool(sv)
   r['saved_capture']=None
   if sv:
    cp=(json.loads(sv.get('entry_snapshot_json') or '{}').get('capture_probabilities') or {});sp=1-sv['model_prob'] if mirror else sv['model_prob'];snv=sv.get('market_nv');snv=1-snv if mirror and valid(snv) else snv
    r['saved_capture']=dict(id=sv['id'],shown_at=sv['shown_at'],age_minutes=age(sv['shown_at'],now),model=sp,model_difference=p-sp,market_nv=snv,market_method=cp.get('market_method'),complementary_side=mirror)
    if abs(p-sp)>.005:r['flags'].append('daily PMF differs from latest captured Model by >0.5pp')
    if r['book_no_vig'] is None and valid(snv) and age(sv['shown_at'],now)<=360:
     r['book_no_vig']=snv;r['book_method']='saved market_nv: '+str(cp.get('market_method') or 'exactness unknown');r['book_age_minutes']=age(sv['shown_at'],now);r['flags'].append('book NV interpolated/uncertified at exact strike')
   nv=r['book_no_vig'];r['gap']=p-nv if nv is not None else None
   r['calibrated']=cal_blend.cal_prob(p,nv,side,lg,path=str(cal_path));r['calibration_method']='current engine.cal_blend; prospective display, no new promotion'
   if p==r['calibrated'] and nv is not None:r['calibrated']=(p+nv)/2;r['calibration_method']='Best20 existing avg(model,book) fallback'
   r=injury.annotate(r);r['injury_status_display']=r.get('injury_status') or 'not listed in fresh league sweep' if r.get('injury_feed_fresh') else str(r.get('injury_status') or 'unknown; feed stale')
   if lg=='nhl' and br['stat']=='shots_on_goal' and side=='under' and line==2.5:r['flags'].append('PRIORITY WARNING: NHL SOG 2.5 Less overrated type')
   if r['model']<.5 and r['calibrated']>=.5:r['flags'].append('book-led calibrated call: raw Model favors opposite side')
   if r['gap'] is not None and r['gap']>=.15:r['flags'].append('BIG GAP >=15pp: historical model overconfidence')
   if r['board_age_minutes']>10:r['flags'].append('Dabble capture >10min old: current availability needs refresh')
   if r['book_age_minutes'] is not None and r['book_age_minutes']>30:r['flags'].append('book quotes >30min old')
   if nv is None:r['flags'].append('book no-vig missing; gap unavailable')
   if p>=.85:r['flags'].append('raw 85%+ is not a validated 85% hit claim')
   cell=history['85plus_market' if p>=.85 else 'sport_side_market'].get(' | '.join([lg,side,br['stat']]))
   if cell and cell['assessment'] in ('overrated','inconsistent_with_85'):r['flags'].append('Task A: '+cell['assessment'])
   r['history_type_evidence']=cell
   if br.get(side+'_price')!=2.:r['flags'].append('Dabble side multiplier varies; entry payout must be checked')
   if float(line).is_integer():r['flags'].append('integer line: push probability retained; excluded from ranked binary watchlist')
   if lg=='nhl' and r['expected_toi'] is None:r['flags'].append('model expected TOI unavailable; prior TOI is a proxy only')
   allrows.append(r)
   if not r.get('injury_soft_ok') or injury_gate.tagged(r.get('injury_status')):
    reasons[f'{lg}:injury_gate_excluded_side_rows']+=1;gated.append(r);continue
   if push>0 or float(line).is_integer():reasons[f'{lg}:integer_unranked_side_rows']+=1;continue
   r['rankable']=True
 # Dedup multiple parsed market representations of the same offered contract.
 unique={}
 for r in allrows:unique.setdefault((r['league'],r['event_id'],norm_name(r['player']),r['stat'],r['side'],r['line']),r)
 allrows=list(unique.values());eligible=[r for r in allrows if r.get('rankable')];selected=[];selection_counts={}
 for lg in ['nba','nhl','nfl']:
  for side in ['over','under']:
   z=sorted([r for r in eligible if r['league']==lg and r['side']==side],key=lambda r:(r['calibrated'],r['model']),reverse=True);selection_counts[lg+'|'+side]=dict(eligible=len(z),raw85=sum(r['model']>=.85 for r in z),cal85=sum(r['calibrated']>=.85 for r in z))
   # Up to 12 per direction; max2/player and max4/game, at least top observed types.
   picked=[];pc=Counter();gc=Counter()
   for r in z:
    if pc[r['player']]>=2 or gc[r['event_id']]>=4:continue
    picked.append(r);pc[r['player']]+=1;gc[r['event_id']]+=1
    if len(picked)==12:break
   for i,r in enumerate(picked):r=dict(r,side_rank=i+1);selected.append(r)
 # Coverage supplement: preserve high-raw claims and best available target markets.
 selected_keys={(r['league'],r['event_id'],r['player'],r['stat'],r['side'],r['line']) for r in selected}
 supplements=[]
 for lg in ['nba','nhl','nfl']:
  for side in ['over','under']:
   z=[r for r in eligible if r['league']==lg and r['side']==side]
   if z:supplements.append((max(z,key=lambda r:r['model']),'highest raw Model for sport/side'))
   for mk in (['points','rebounds','assists','threes'] if lg=='nba' else ['shots_on_goal','points'] if lg=='nhl' else []):
    v=[r for r in z if r['stat']==mk]
    if v:supplements.append((max(v,key=lambda r:(r['calibrated'],r['model'])),'best calibrated target market'))
 supplements += [(r,'all eligible raw Model >=85%') for r in eligible if r['model']>=.85]
 for r,why in supplements:
  k=(r['league'],r['event_id'],r['player'],r['stat'],r['side'],r['line'])
  if k in selected_keys:continue
  selected_keys.add(k);selected.append(dict(r,side_rank=100+len(selected),selection_reason=why,flags=list(r['flags'])+['coverage supplement: '+why]))
 # Saved injury evidence is the sole gate; records retained for excluded players make this auditable.
 payload=dict(date=DAY,generated_at=now.isoformat(),generated_pt=now.astimezone(PT).isoformat(),label=label,board=dict(fetched_at=b['fetched_at'],source=b['source'],errors=b.get('errors'),age_minutes=age(b['fetched_at'],now),total_rows=len(b['rows']),today_rows=sum(day(r['start_utc'])==DAY for r in b['rows'] if r.get('start_utc'))),events=list(events.values()),predictions=pred_paths,calibration_params_sha256=hashlib.sha256(cal_bytes).hexdigest(),injury_feed_times={lg:at.isoformat() for lg,at in injury.fetched.items()},selection_counts=selection_counts,reasons=dict(reasons),selected=selected,eligible_count=len(eligible),all_current_model_contracts=len(allrows),injury_excluded_count=len(gated),other_venue_note='PrizePicks last repository capture 2026-10-21 (not current); Underdog exact player/game line captures attached with ages',nfl_today_events=sum(e['league']=='nfl' for e in events.values()),rank_policy='top calibrated per sport/side, max12/direction, max4/game/direction, max2/player/direction; plus explicitly labeled all raw85, best target market and highest raw side coverage supplements; alternatives, not joint entries')
 dump('preview.json',payload);dump(f'preview_{label}.json',payload);dump(f'preview_contracts_{label}.json',allrows);dump(f'preview_injury_excluded_{label}.json',gated);dump(f'preview_unmatched_{label}.json',identity)
 render(payload);return payload

def pct(v):return '—' if v is None else f'{v*100:.1f}%'
def num(v):return '—' if v is None else f'{v:.1f}'
def render(p):
 lines=[f'# More/Less preview — {DAY}', '', f"Captured **{dt(p['generated_at']).astimezone(PT):%-I:%M %p PT}**. Research watchlist, pregame only. Dabble board captured {dt(p['board']['fetched_at']).astimezone(PT):%-I:%M:%S %p PT}, age {p['board']['age_minutes']:.1f}min. No entries placed or live changes. Both directions are evaluated at actual offered lines. Rankings use current `engine.cal_blend`; raw Model 85%+ is not an established 85% hit rate.", '', 'Strict `engine.injury_gate` soft gate: fresh successful whole-league sweep, no tagged/blocked status, no Out/Doubtful/Questionable. Unlisted means absent from the latest explicit injury records with a fresh league sweep; it does not certify a starting role. Opposite-side rows and alternative strikes are alternatives, not legs to combine.', '', '**Book NV** is median paired exact-strike sportsbook no-vig where available; stored/interpolated NV is explicitly marked †. Gap = raw selected-side Model minus the displayed NV. Quote age refers to the book pair or saved interpolated capture; line age refers to this Dabble capture. Dabble multiplier is not a sportsbook no-vig probability.', '', f"Coverage: {p['all_current_model_contracts']} current offered model side-contracts, {p['eligible_count']} pass strict injury and half-line gates, {p['injury_excluded_count']} side rows excluded by injuries. See JSON for every offered candidate and exclusion. Model distributions generated "+', '.join(f"{lg.upper()} {v['generated']}" for lg,v in p['predictions'].items())+'.', '', 'PrizePicks: no current slate capture (last repo quote Oct21); no current PP line is asserted. Underdog captures are listed with ages where available; probabilities below apply only to the displayed Dabble line. NHL expected TOI is unavailable in the saved model: L≤10 TOI below is historical context, not expected TOI. NBA minutes are saved model projections, not confirmed rotation minutes.', '', '| Sport / side | Eligible | Raw Model ≥85% | Calibrated ≥85% |','|---|---:|---:|---:|']
 for k,s in p['selection_counts'].items():lines.append(f"| {k} | {s['eligible']} | {s['raw85']} | {s['cal85']} |")
 for lg in ['nba','nhl','nfl']:
  lines+=['',f'## {lg.upper()}','']
  if lg=='nhl' and all(r['model']<.5 for r in p['selected'] if r['league']=='nhl' and r['side']=='over'):lines+=['All current injury-cleared NHL More raw Model probabilities are below 50% at this capture. More rows are book-led calibrated alternatives and the Model favors Less; there is no model-supported NHL More recommendation.', '']
  rs=[r for r in p['selected'] if r['league']==lg]
  if not rs:
   lines.append('No games on this PT slate.' if lg=='nfl' and p['nfl_today_events']==0 else 'No current offered saved-model contracts pass the strict gate.');continue
  for game in sorted({r['game'] for r in rs},key=lambda g:min(r['start_utc'] for r in rs if r['game']==g)):
   z=sorted([r for r in rs if r['game']==game],key=lambda r:(r['side'],r['side_rank']));lines+=['',f"### {game} · {z[0]['start_pt']}",'','| Player | Pick | Model | Calibrated | Book NV | Gap pp | Exp min / TOI | Injury | Book age / line age min | Other lines | Flags |','|---|---|---:|---:|---:|---:|---|---|---|---|---|']
   for r in z:
    exp=num(r['expected_minutes'])+' min' if lg=='nba' else ('exp TOI —; L≤10 '+num((r.get('prior_toi') or {}).get('mean'))+f" (n={(r.get('prior_toi') or {}).get('n',0)})")
    others=[]
    for venue in ['Underdog','PrizePicks']:
     vv=[v for v in r['other_venue_lines'] if v['venue']==venue and v['side']==r['side']]
     for v in vv:others.append(f"{venue} {v['line']:g} ({v['age_minutes']:.0f}m)")
    nv=pct(r['book_no_vig'])+(' †' if r['book_method'].startswith('saved') else '')
    flags=[f for f in r['flags'] if not f.startswith('lab:') and f!='model expected TOI unavailable; prior TOI is a proxy only']
    lines.append(f"| {r['player']} | {'More' if r['side']=='over' else 'Less'} {r['line']:g} {r['stat']} | {pct(r['model'])} | {pct(r['calibrated'])} | {nv} | {num(r['gap']*100 if r['gap'] is not None else None)} | {exp} | {r['injury_status_display']} | {num(r['book_age_minutes'])} / {num(r['board_age_minutes'])} | {'; '.join(others) or '—'} | {'; '.join(flags)} |")
 lines+=['','## Limits and refresh','', 'Model % comes directly from the daily distribution used by `models.v2.runtime` at the offered strike. Calibration is prospective use of current saved parameters; it has no new validation from today’s unplayed slate. Both sides need not have complementary calibrated values because current per-side calibrators differ. Integer contracts and their push masses remain in JSON but are omitted from ranked binary rows. Missing exact quotes and minutes/TOI are not imputed. Quoted lines may change after capture. All selections are alternatives; no joint hit/EV or payout claim is made.','', 'Refresh command (writes only this research folder): `PYTHONDONTWRITEBYTECODE=1 python3 research/loop_runs/moreless_2026-10-30/preview_build.py --fetch --label refresh_1145`. Do not run past 12:15 PM PT.']
 (OUT/'PREVIEW.md').write_text('\n'.join(lines)+'\n')
if __name__=='__main__':
 a=argparse.ArgumentParser();a.add_argument('--fetch',action='store_true');a.add_argument('--label',default='initial');a.add_argument('--board');args=a.parse_args()
 if datetime.now(PT).date().isoformat()!=DAY or datetime.now(PT).strftime('%H:%M')>='12:15':raise SystemExit('Outside authorized slate/time window')
 b=json.loads(Path(args.board).read_text()) if args.board else board_input(args.fetch,args.label);p=build(b,args.label);print(json.dumps({k:p[k] for k in ['generated_pt','board','selection_counts','reasons','eligible_count','all_current_model_contracts','injury_excluded_count','nfl_today_events']}),flush=True)
