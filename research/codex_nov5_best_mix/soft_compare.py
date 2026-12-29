"""Small, named soft-rung receipt supplementing the exhaustive cohort counts."""
import sys
sys.dont_write_bytecode=True
import json
import math
from urllib.parse import urlencode
from sources import ROOT,BASE,PROP,Sources,save
sys.path.insert(0,str(ROOT))
from research.codex_nov4_kalshi.score import key,calibrate

def main():
    tickers=[
      'KXNBAPTS-26NOV05ORLPHX-PHXDBOOKER15-15',
      'KXNBAREB-26NOV05MIAGSW-MIABADEBAYO13-4',
      'KXNBAAST-26NOV05ORLPHX-PHXDBOOKER15-2',
      'KXNBA3PT-26NOV05ORLPHX-ORLDBANE3-1',
      'KXNBA3PT-26NOV05MIAGSW-GSWDGREEN23-1',
      'KXNFLPASSYDS-26NOV09BUFMIN-BUFJALLEN17-150',
      'KXNFLRECYDS-26NOV05JACBAL-BALZFLOWERS4-15',
      'KXNFLRSHYDS-26NOV08NYJKC-NYJBALLEN0-25',
      'KXNFLREC-26NOV08NYGPHI-NYGILIKELY9-2']
    source=Sources();d,at=source.get('/trade-api/v2/markets?'+urlencode(dict(tickers=','.join(tickers),limit=1000)))
    cal=json.loads((ROOT/'data/iteration/cal_blend_v1.json').read_text());out=[]
    near={r['ticker']:r for r in json.loads((BASE/'near_miss_summary.json').read_text())}
    for m in d['markets']:
        sport='nba' if m['ticker'].startswith('KXNBA') else 'nfl';day='2026-11-'+m['event_ticker'].split('-')[1][5:7]
        pred=BASE/f'forecast_nfl_{day}.json' if sport=='nfl' and day!='2026-11-05' else ROOT/f'data/predictions/{sport}_{day}.json'
        players=json.loads(pred.read_text())['players'];name=m['title'].split(':')[0].strip()
        pl=next(p for p in players.values() if key(p['display'])==key(name));mk=PROP[m['ticker'].split('-')[0]];mod=pl['markets'][mk];line=m['floor_strike']
        if mod.get('pmf'):raw=max(0.,min(1.,1-sum(mod['pmf'][:math.floor(line)+1])))
        else:
            q=mod['quantiles'];raw=max(.5/(len(q)+1),min(1-.5/(len(q)+1),1-(sum(v<=line for v in q)+.5)/(len(q)+1)))
        p=calibrate(raw,cal['platt']['over|'+sport]);ask=float(m['yes_ask_dollars']);reasons=[]
        if ask>p:reasons.append('ask_above_model_p')
        if p<.60:reasons.append('below_existing_kalshi_60pct_floor')
        if mod.get('unconfirmed'):reasons.append('model_family_unconfirmed')
        if m['ticker'] in near:reasons=sorted(set(reasons+near[m['ticker']]['rejection_reasons']))
        out.append(dict(ticker=m['ticker'],sport=sport,player=name,team=pl['team'],leg=m['title'],model_p=p,raw_p=raw,
            yes_ask=ask,edge=p-ask,captured_at=at,reasons=reasons,role_note='Other role/injury gates are retained in exhaustive cohort counts'))
    save(BASE/'soft_prop_comparison.json',out)
    print('Named soft prop comparisons',len(out))

if __name__=='__main__':main()
