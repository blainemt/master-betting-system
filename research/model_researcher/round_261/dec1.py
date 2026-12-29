#!/usr/bin/env python3
"""Separate Dec 1 filled-ticket cohort, public GETs only; no portfolio API."""
import collections,datetime,hashlib,json,math,re,sys,urllib.request,urllib.error
from pathlib import Path
from zoneinfo import ZoneInfo
from concurrent.futures import ThreadPoolExecutor
ROOT=Path('/workspace/master-betting'); O=ROOT/'research/model_researcher/round_261'; sys.path.insert(0,str(ROOT/'models/v2/nba'))
from data import effective_status
sys.path.insert(0,str(O)); import analyze as base
ledger=ROOT/'data/real_kalshi_combos.jsonl'; ip=ROOT/'data/raw/nba_v2/injuries/2026-12-01.json'; sp=ROOT/'data/raw/nba_v2/scoreboard/2026-12-01.json'
ins={str(t['id']):t['injuries'] for t in json.loads(ip.read_text())['injuries']}; scoreboard=json.loads(sp.read_text()); normab={'NY':'NYK','GS':'GSW','UTAH':'UTA','WSH':'WAS','SA':'SAS','NO':'NOP'}
lookup={}
for e in scoreboard['events']:
 comp=e['competitions'][0]['competitors']; away=next(c for c in comp if c['homeAway']=='away'); home=next(c for c in comp if c['homeAway']=='home'); a=normab.get(away['team']['abbreviation'],away['team']['abbreviation']); h=normab.get(home['team']['abbreviation'],home['team']['abbreviation']);lookup['26DEC01'+a+h]=e
offline='--offline' in sys.argv
candidates=[]; tickets=set(); counts=collections.Counter()
snapshot=json.loads((O/'dec1_candidates.json').read_text()) if offline else None
for line in ([] if offline else ledger.read_text().splitlines()):
 r=json.loads(line); ts=r.get('placed_at') or r.get('fill_time_utc') or r.get('ts_pt')
 try: date=datetime.datetime.fromisoformat(ts.replace('Z','+00:00')).astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat()
 except (ValueError,AttributeError):continue
 if date!='2026-12-01':continue
 ticket=r.get('market_ticker') or r.get('ticker') or r.get('mve'); ls=r.get('legs'); f=r.get('legs_file') or r.get('receipt')
 if ls is None and f and (ROOT/f).is_file():
  data=json.loads((ROOT/f).read_text());ls=data if isinstance(data,list) else data.get('legs')
 if not (ticket and r.get('order_id') and isinstance(r.get('contracts'),(int,float)) and r['contracts']>0 and isinstance(ls,list)):continue
 if ticket in tickets:continue
 tickets.add(ticket); dupe=collections.Counter((x.get('ticker'),x.get('side')) for x in ls if isinstance(x,dict))
 for l in ls:
  t=l.get('ticker','');parts=t.split('-')
  if len(parts)<4 or parts[0] not in ('KXNBAREB','KXNBAAST','KXNBAPTS','KXNBA3PT') or not parts[1].startswith('26DEC01'):continue
  if l.get('side') not in ('yes','no') or dupe[(t,l.get('side'))]>1 or not all(isinstance(l.get(k),(int,float)) and 0<=l[k]<=1 for k in ('model_p','live_ask')):counts['invalid_side_p_ask_or_duplicate']+=1;continue
  candidates.append({'ticker':t,'side':l['side'],'p':l['model_p'],'ask':l['live_ask'],'game':parts[1],'game_date':'2026-12-01','ticket':ticket,'player_name':l.get('leg')})
if offline:
 candidates=snapshot['candidates'];counts=collections.Counter(snapshot['counts']);ledger_hash=snapshot['ledger_sha256']
else:
 counts['candidate_occurrences']=len(candidates);counts['tickets_with_inline_or_referenced_legs']=len(tickets);ledger_hash=base.sha(ledger)
 (O/'dec1_candidates.json').write_text(json.dumps({'ledger_sha256':ledger_hash,'counts':dict(counts),'candidates':candidates},indent=2,sort_keys=True)+'\n')
def get(url):
 req=urllib.request.Request(url,headers={'User-Agent':'model-continuous-paper-research/261'});
 try:
  with urllib.request.urlopen(req,timeout=15) as f:return json.load(f)
 except (urllib.error.URLError,TimeoutError,ValueError) as e:return {'_fetch_error':str(e)}
received={}; teaminfo={};
for g in sorted({x['game'] for x in candidates}):
 e=lookup.get(g)
 if not e:counts['game_not_in_scoreboard']+=1;continue
 eid=e['id']; rp=O/'receipts'/f'{eid}.json'; obj=json.loads(rp.read_text()) if offline and rp.exists() else ({} if offline else get('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event='+eid))
 if 'header' not in obj:counts['game_fetch_failure']+=1;continue
 obj={k:obj[k] for k in ('header','boxscore') if k in obj}
 if not offline:rp.write_text(json.dumps(obj,separators=(',',':'))+'\n')
 if obj['header']['competitions'][0]['status']['type']['name']!='STATUS_FINAL':counts['game_not_final']+=1;continue
 scheduleids={str(c['team']['id']) for c in e['competitions'][0]['competitors']}; actualids={str(c['team']['id']) for c in obj['header']['competitions'][0]['competitors']};assert scheduleids==actualids and len(actualids)==2
 teams={}
 for tb in obj['boxscore']['players']:
  tid=str(tb['team']['id']);assert tid in actualids; ab=normab.get(tb['team']['abbreviation'],tb['team']['abbreviation']); st=tb['statistics'][0]; mi=st['labels'].index('MIN'); plist=st['athletes'];byid={a['athlete']['id']:a for a in plist};byn=collections.defaultdict(list)
  for p in plist:byn[base.norm(p['athlete']['displayName'])].append(p['athlete']['id'])
  false=[];unresolved=[];details=[]
  if tid not in ins:unresolved.append('team absent from injury snapshot')
  for i in ins.get(tid,[]):
   if i.get('status')!='Out':continue
   aid=base.injury_id(i['athlete']); p=byid.get(aid); val=p['stats'][mi] if p and len(p.get('stats',[]))>mi else None
   try:positive=bool(val and (float(str(val).split(':')[0])>0 or (':' in str(val) and int(str(val).split(':')[1])>0)))
   except ValueError:positive=False
   if not p or (not positive and not p.get('didNotPlay')):unresolved.append(i['athlete']['displayName'])
   if positive:false.append(aid)
   details.append({'name':i['athlete']['displayName'],'id':aid,'minutes':val,'did_not_play':p.get('didNotPlay') if p else None,'effective_status':effective_status(i),'false_out':positive})
  status='false_out' if false else 'unknown' if unresolved else 'control';teams[ab]={'status':status,'false_ids':false,'names':dict(byn)};teaminfo[g+'-'+ab]={'event_id':eid,'status':status,'unresolved':unresolved,'outs':details}
 received[g]=teams
# Get public settlements only for candidate final games. Save exact status/result, not account data.
tickers=sorted({x['ticker'] for x in candidates if x['game'] in received})
def market(t):
 d=get('https://api.elections.kalshi.com/trade-api/v2/markets/'+t);m=d.get('market',d);return t,{k:m.get(k) for k in ('ticker','status','result','market_type','expiration_value','settlement_ts','_fetch_error')}
if offline: markets=json.loads((O/'markets_dec1.json').read_text())
else:
 with ThreadPoolExecutor(max_workers=2) as pool: markets=dict(pool.map(market,tickers))
 (O/'markets_dec1.json').write_text(json.dumps(markets,indent=2,sort_keys=True)+'\n')
rows=[]
for x in candidates:
 if x['game'] not in received:counts['game_not_final_or_unmatched']+=1;continue
 m=markets.get(x['ticker'],{});
 if m.get('ticker')!=x['ticker'] or m.get('status') not in ('finalized','settled') or m.get('result') not in ('yes','no') or m.get('market_type') not in (None,'binary') or str(m.get('expiration_value','')).lower() in ('cancelled','canceled'):counts['market_not_terminal_binary']+=1;continue
 token=x['ticker'].split('-')[2]; matches=[]
 for ab,t in received[x['game']].items():
  name_parts=[z for z in (x['player_name'] or '').split() if base.norm(z) not in ('JR','SR','II','III','IV')]
  name_prefix=base.norm(name_parts[0][0]+''.join(name_parts[1:])) if len(name_parts)>1 else ''
  if token.startswith(ab) and name_prefix and base.norm(token[len(ab):]).startswith(name_prefix):
   for aid in t['names'].get(base.norm(x['player_name'] or ''),[]):matches.append((ab,aid,t))
 if len(matches)!=1:counts['player_unmatched_or_ambiguous']+=1;continue
 ab,aid,t=matches[0]
 if t['status']=='unknown':counts['unresolved_out_participation_control']+=1;continue
 if aid in t['false_ids']:counts['false_out_player_himself']+=1;continue
 rows.append(x|{'team':ab,'player_id':aid,'group':t['status'],'hit':int(x['side']==m['result']),'settlement_source':'markets_dec1.json','ask_field':'live_ask'})
by=collections.defaultdict(list)
for x in rows:by[x['ticker'],x['side']].append(x)
unique=[];conflicts=0
for xs in by.values():
 if len({(x['p'],x['ask'],x['hit'],x['group']) for x in xs})>1:conflicts+=1;continue
 unique.append(xs[0])
(O/'dec1_rows.jsonl').write_text(''.join(json.dumps(x,sort_keys=True)+'\n' for x in rows))
output={'ledger_sha256':ledger_hash,'injuries_sha256':base.sha(ip),'scoreboard_sha256':base.sha(sp),'counts':dict(counts),'team_classification':teaminfo,'occurrences':base.tab(rows),'unique':base.tab(unique),'unique_conflicts_excluded':conflicts,'market_receipt_count':len(markets)}
(O/'dec1_results.json').write_text(json.dumps(output,indent=2,sort_keys=True)+'\n');print(json.dumps(output,indent=2))
