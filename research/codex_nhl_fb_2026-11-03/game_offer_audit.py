"""Pair independent game forecasts with recorded pregame prices and finals."""
from collections import Counter,defaultdict
from datetime import datetime,timezone
from pathlib import Path
import json
import pickle
import re
import sqlite3
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from common import HERE,ROOT,CACHE,utc,dump,write_rows,summarize,stats
from distributions import masses
from games import load_games,panel,team_key


def audit():
    frames={};models={}
    for sport in ['nhl','nfl','cfb']:
        frame,_=panel(load_games(sport),sport)
        frames[sport]={(r['date'],r['home'],r['away']):r for r in frame}
        with (CACHE/f'{sport}_game_models.pkl').open('rb') as f:models[sport]=pickle.load(f)
    ec=sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro',uri=True);ec.row_factory=sqlite3.Row
    events={r['event_id']:dict(r) for r in ec.execute("select * from events where league in ('nhl','nfl')")};ec.close()
    c=sqlite3.connect(f'file:{ROOT}/data/snapshots.db?mode=ro',uri=True);c.row_factory=sqlite3.Row
    earliest={};excluded=Counter();now=datetime.now(timezone.utc)
    for rr in c.execute("select * from kalshi_ladder_snapshot where league in ('nhl','nfl') and market in ('TOTAL','SPREAD') order by fetched_at,id"):
        q=dict(rr)
        if not q.get('start_utc') or utc(q['fetched_at'])>=utc(q['start_utc']):
            excluded['not pregame snapshot rows']+=1;continue
        if utc(q['start_utc'])>now:continue
        earliest.setdefault(q['ticker'],q)
    c.close();outputs=[]
    for q in earliest.values():
        e=events.get(q['event_id']);sport=q['league']
        if not e:excluded['missing official event']+=1;continue
        day=utc(e['start_utc']).astimezone(__import__('zoneinfo').ZoneInfo('America/New_York')).date().isoformat()
        r=frames[sport].get((day,team_key(sport,e['home_abbr']),team_key(sport,e['away_abbr'])))
        if r is None:excluded['no matching final/game features']+=1;continue
        market=q['market'];art=models[sport].get((market,2026))
        if not art or art['distribution']['calibration_cutoff']>=day:excluded['no prior artifact']+=1;continue
        if market=='SPREAD':
            token=re.match('[A-Z]+',q['ticker'].rsplit('-',1)[1])
            selected=team_key(sport,token.group()) if token else None
            if selected not in [r['home'],r['away']]:excluded['ambiguous spread team']+=1;continue
            line=float(q['floor_strike']);home=selected==r['home']
            if not home:line=-line
        else:line=float(q['floor_strike']);home=True
        mu=float(art['model'].predict([r['x']])[0]);over,under,_=masses(mu,line,art['distribution'])
        pyes=float(over if home else under);actual=r[art['target']]
        yes=int(actual>line if home else actual<line)
        if actual==line:excluded['integer binary boundary needs venue-specific settlement']+=1;continue
        for side,field in [('Yes','yes_ask'),('No','no_ask')]:
            ask=q.get(field)
            if ask is None or not 0<ask<1:excluded['missing executable ask side']+=1;continue
            from common import kalshi_cost
            cost=kalshi_cost(ask);p=pyes if side=='Yes' else 1-pyes;y=yes if side=='Yes' else 1-yes
            outputs.append(dict(sport=sport,market=market,side=side,fold=2026,date=day,gid=r['gid'],ticker=q['ticker'],
                                venue='Kalshi',captured_at=q['fetched_at'],start_utc=q['start_utc'],line=line,
                                p=p,y=y,ask=ask,cost=cost,net_per_contract=y-cost,
                                actual=actual,training_cutoff=art['distribution']['training_cutoff'],
                                calibration_cutoff=art['distribution']['calibration_cutoff']))
    # Read the separate game-lines/finals capture, retaining only actual
    # contemporaneous retrievals (not historical close fields fetched later).
    c=sqlite3.connect(f'file:{ROOT}/data/game_lines.db?mode=ro',uri=True);c.row_factory=sqlite3.Row
    unique={}
    for rr in c.execute("select * from game_lines where sport in ('NHL','NFL') and closing_status='observed_pregame' order by fetched_at"):
        q=dict(rr);notes=json.loads(q.get('notes') or '{}')
        if not notes.get('start_utc') or utc(q['fetched_at'])>=utc(notes['start_utc']):continue
        key=(q['sport'],q['event_key'],q['market'],q['line'],q['book_or_source'])
        unique.setdefault(key,q)
    c.close();book_rows=[]
    for q in unique.values():
        sport=q['sport'].lower();r=frames[sport].get((q['game_date'],team_key(sport,q['home']),team_key(sport,q['away'])))
        market={'moneyline':'MONEYLINE','spread':'SPREAD','total':'TOTAL'}.get(q['market'])
        art=models[sport].get((market,2026))
        if r is None or art is None:continue
        line=0. if market=='MONEYLINE' else -q['line'] if market=='SPREAD' else q['line']
        mu=float(art['model'].predict([r['x']])[0]);over,under,push=masses(mu,line,art['distribution']);actual=r[art['target']]
        if actual==line:continue
        fields=[('More','over_price'),('Less','under_price')] if market=='TOTAL' else [('More','home_price'),('Less','away_price')]
        for side,field in fields:
            price=q.get(field)
            if not price:continue
            cost=abs(price)/(abs(price)+100) if price<0 else 100/(price+100)
            prob=float(over if side=='More' else 1-over if market=='MONEYLINE' else under)
            if market!='MONEYLINE':prob/=max(1-float(push),1e-12)
            y=int(actual>line if side=='More' else actual<line)
            book_rows.append(dict(sport=sport,market=market,side=side,fold=2026,date=q['game_date'],gid=r['gid'],line=line,
                                  venue=q['book_or_source'],p=prob,y=y,cost=cost,price=price,
                                  captured_at=q['fetched_at'],net_return=y/cost-1))
    metrics=[]
    for key in sorted({(r['sport'],r['market'],r['side']) for r in outputs}):
        sub=[r for r in outputs if (r['sport'],r['market'],r['side'])==key]
        s=stats(sub);cost_stats=stats([dict(r,p=r['cost']) for r in sub])
        sel=[r for r in sub if .75<=r['p']<=.95 and r['p']>r['cost']]
        metrics.append(dict(sport=key[0],market=key[1],side=key[2],**s,mean_cost=cost_stats['mean_p'],
                            net_per_contract=cost_stats['hit']-cost_stats['mean_p'],net_95=cost_stats.get('gap_95'),
                            model_75_95_positive_edge=stats(sel),positive_edge_mean_net=sum(r['net_per_contract'] for r in sel)/len(sel) if sel else None))
    write_rows(HERE/'kalshi_game_replay.jsonl.gz',outputs)
    write_rows(HERE/'book_game_replay.jsonl.gz',book_rows)
    dump(HERE/'game_offer_metrics.json',dict(exclusions=dict(excluded),kalshi=metrics,
         captured_book=summarize(book_rows),historical_closes_excluded=True,
         limitations=['Hypothetical taker paper return per contract; not fills or combo pricing.',
                      'No independent selection-strategy priced-edge certificate; CFB has no recorded pregame ask/final join here.']))
    print('game offers',len(outputs),'Kalshi sides',len(book_rows),'book sides',dict(excluded),flush=True)


if __name__=='__main__':audit()
