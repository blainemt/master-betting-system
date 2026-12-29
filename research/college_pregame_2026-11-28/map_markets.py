#!/usr/bin/env python3
"""Conservative rule-text/abbreviation + date joins; unresolved rows stay out."""
import datetime as dt,json,re
from collections import defaultdict
from pathlib import Path
import pandas as pd
from zoneinfo import ZoneInfo
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[1]

def key(x):
 x=str(x).lower().replace('saint ','st ').replace('state','st')
 return re.sub('[^a-z0-9]','',x)

def name_set(g,side):
 return {key(g.get(side+'_'+n,'')) for n in ('name','display','abbr','short')} - {''}

def games():
 c=pd.read_parquet(ROOT/'data/cbb/games.parquet');out=[]
 for r in c.to_dict('records'):
  out.append({'sport':'cbb','game_id':str(r['game_id']),'start':pd.Timestamp(r['start_utc']).isoformat(),**{f'{s}_{k}':r.get(f'{s}_{k}') for s in ['home','away'] for k in ['name','display','abbr']}})
 for sport in ['cbb','cfb']:
  for f in HERE.glob('scoreboard_'+sport+'_*.json'):
   for e in json.loads(f.read_text()).get('events',[]):
    try:
     o={'sport':sport,'game_id':str(e['id']),'start':pd.Timestamp(e['date']).isoformat()}
     for p in e['competitions'][0]['competitors']:
      side=p['homeAway'];t=p['team'];o.update({side+'_name':t.get('location',''),side+'_display':t.get('displayName',''),side+'_short':t.get('shortDisplayName',''),side+'_abbr':t.get('abbreviation','')})
     out.append(o)
    except (KeyError,TypeError,ValueError):continue
 return list({(x['sport'],x['game_id']):x for x in out}.values())

def main():
 index=defaultdict(list)
 for g in games():
  if not g.get('start'):continue
  stamp=pd.Timestamp(g['start']);
  if pd.isna(stamp):continue
  if stamp.tz is None:stamp=stamp.tz_localize('UTC')
  for day in {stamp.date(),stamp.tz_convert('America/New_York').date(),stamp.tz_convert('America/Los_Angeles').date()}:
   index[(g['sport'],day)].append(g)
 events={}
 for path in sorted(HERE.glob('markets_KX*.jsonl')):
  tier='historical' if '_historical.' in path.name else 'live'
  for line in path.open():
   x=json.loads(line); et=x['event_ticker'];events.setdefault((tier,et),x)
 mapped=[]
 for (tier,et),m in events.items():
  series=et.split('-')[0];sport='cbb' if 'AMB' in series else 'cfb';token=et.split('-')[1]
  try:day=dt.datetime.strptime(token[:7],'%y%b%d').date()
  except ValueError:continue
  cand=index.get((sport,day),[]);rule=m.get('rules_primary','');typ='men.s college basketball' if sport=='cbb' else 'college football'
  match=re.search(r'(?:in the | wins the )(.+?) (?:at|vs) (.+?) '+typ+r' game',rule,re.I)
  names=(key(match[1]),key(match[2])) if match else None
  matches=[]
  for g in cand:
   h=name_set(g,'home');a=name_set(g,'away');abbr=key(str(g.get('away_abbr',''))+str(g.get('home_abbr','')))
   if names and ((names[0] in h and names[1] in a) or (names[0] in a and names[1] in h)):matches.append((g,'exact_team_names'))
   elif abbr and key(token[7:])==abbr:matches.append((g,'exact_ticker_abbreviations'))
  uniq={g['game_id']:(g,method) for g,method in matches}
  row={'series':series,'event_ticker':et,'tier':tier,'market_rule':rule,'match_count':len(uniq),'status':'unmatched' if not uniq else 'ambiguous' if len(uniq)>1 else 'matched'}
  if len(uniq)==1:
   g,method=next(iter(uniq.values()));row.update({'game_id':g['game_id'],'start_utc':g['start'],'home':g.get('home_name'),'away':g.get('away_name'),'match_method':method})
  mapped.append(row)
 frame=pd.DataFrame(mapped);frame.to_parquet(HERE/'event_map.parquet',index=False)
 print(frame.groupby(['series','tier','status']).size().to_string())
if __name__=='__main__':main()
