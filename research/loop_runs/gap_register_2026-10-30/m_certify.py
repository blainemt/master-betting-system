"""Independent serving-route checks and explicit historical certification limits."""
import sys,json,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT))
from models.v2 import runtime
from models import registry
from models.v2.nfl.serving_receipts import verify
import top_lists
OUT=Path(__file__).parent

def main():
 import pandas as pd
 schedule=pd.read_csv(ROOT/'data/raw/nfl_games.csv').set_index('game_id')
 day='2026-11-01';payload=runtime._load('nfl',day);rows=[]
 if payload:
  for p in payload.get('players',{}).values():
   for market,dist in p.get('markets',{}).items():
    if market=='targets6':continue
    context=payload.get('context_sources',{}).get(p['event_id'],{})
    start=context.get('kickoff_utc')
    if not start:continue
    line=3.5 if market=='player_receptions' else 49.5 if market!='player_pass_yds' else 224.5
    if dist.get('pmf'):
     expected=max(0,min(1,1-sum(dist['pmf'][:int(line)+1])))
    else:
     q=dist.get('quantiles',[])
     if not q:continue
     expected=max(.5/(len(q)+1),min(1-.5/(len(q)+1),1-(sum(x<=line for x in q)+.5)/(len(q)+1)))
    game=schedule.loc[p['event_id']]
    event=dict(league='nfl',start_utc=start,event_id=p['event_id'],home_abbr=game.home_team,away_abbr=game.away_team)
    r=dict(event,player=p['display'],market='PROP:'+market,selection='over',line=line)
    got=registry.prop_prob(event,market,line,p['display']);mp=top_lists.model_prob(r,day)
    receipt=dist.get('serving_receipt',{})
    rows.append(dict(player=p['display'],market=market,line=line,expected=expected,registry=got,top_lists=mp and mp['prob'],receipt_valid=bool(receipt) and verify(receipt),gate_reason=(mp or {}).get('skip') or (mp or {}).get('unranked'),passed=got is not None and abs(got-expected)<1e-12 and mp is not None and ((mp.get('prob') is not None and abs(mp['prob']-expected)<1e-12) or bool(mp.get('skip')))))
 historical={}
 for path in sorted((ROOT/'data/raw/nfl_v4').glob('replay_player_*.pkl.gz')):
  import pandas as pd
  d=pd.read_pickle(path);historical[path.name]={}
  for year in [2025,2026]:
   z=d[d.season==year];real=z[z.kind=='real'];historical[path.name][str(year)]=dict(rows=len(z),games=int(z.game_id.nunique()),dates=int(z.date.nunique()),real_rows=len(real),real_games=int(real.game_id.nunique()),two_sided_rows=int(real.market_p.notna().sum()) if 'market_p' in real else 0,issued_numeric_receipt_rows=0,certified=False)
 report=dict(current_serving_route=dict(date=day,generated=payload and payload.get('generated'),n=len(rows),list_values=sum(r['top_lists'] is not None for r in rows),injury_abstentions=sum(bool(r['gate_reason']) for r in rows),all_match=bool(rows) and all(r['passed'] for r in rows),all_numeric_receipts=bool(rows) and all(r['receipt_valid'] for r in rows),rows=rows),historical=historical,historical_certified=False,promotion=False,blockers=['Original 2025+2026 replay has no issued numeric feature/model/signal receipts. Current source roof differs from archived pregame unknown roof.','All 574 Oct25 archived distributions reproduce under archived roof + original base recipe; historical recipe reproduction is not certification of current signal-adjusted incumbent.','No 2026 jointly scoreable two-sided posted-line cohort in I replay.','Top20 More and Less clustered noninferiority intervals include deterioration for all three anchored markets.'])
 (OUT/'M_NFL_CERTIFICATION.json').write_text(json.dumps(report,indent=2)+'\n');print(report['current_serving_route']['n'],report['current_serving_route']['all_match'],report['current_serving_route']['all_numeric_receipts'])
if __name__=='__main__':main()
