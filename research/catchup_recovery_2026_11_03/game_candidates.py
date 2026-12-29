"""Evaluate saved exact Nov4 game lines with the new joint score model.

Research output only: no fresh quotes, market creation, RFQ or order calls.
Missing observed team totals are reported, never synthesized from spread/total.
"""
from collections import defaultdict
from datetime import datetime
import json
from pathlib import Path
import sqlite3
import sys

ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from models.sport_priors.data import load
from models.sport_priors.team_scores import panel,means,score_samples,masses,calibrated_masses
from research.catchup_recovery_2026_11_03.game_models import nba_games

HERE=Path(__file__).resolve().parent


def main():
    artifacts=json.loads((HERE/'game_model_artifacts_v2.json').read_text())
    c=sqlite3.connect((ROOT/'data/game_lines.db').resolve().as_uri()+'?mode=ro',uri=True);c.row_factory=sqlite3.Row
    rows=[dict(r) for r in c.execute("select l.*,e.source_event_id from game_lines l join game_events e using(event_key) where l.game_date='2026-11-04' and l.sport in ('NBA','NHL','NFL') and l.closing_status='observed_pregame' order by fetched_at desc")]
    chosen={}
    for r in rows:chosen.setdefault((r['event_key'],r['market']),(r))
    candidates=[]
    for sport in ['nba','nhl','nfl','cfb']:
        relevant=[r for r in chosen.values() if r['sport'].lower()==sport]
        if not relevant:continue
        history=nba_games() if sport=='nba' else load(sport)[1]
        history=[r for r in history if r['date']<'2026-11-04' and r.get('home_score') is not None and r.get('away_score') is not None]
        events={}
        # Official native NHL histories use LAK/NJD, ESPN captures LA/NJ.
        aliases={'LA':'LAK','NJ':'NJD','SJ':'SJS','TB':'TBL','UTAH':'UTA'} if sport=='nhl' else {}
        for r in relevant:
            home,away=r['home'],r['away']
            if sport=='nba':
                # Saved NBA capture names map through the exact ESPN event.
                with sqlite3.connect((ROOT/'data/master.db').resolve().as_uri()+'?mode=ro',uri=True) as db:
                    e=db.execute('select home_abbr,away_abbr from events where event_id=?',(r['source_event_id'],)).fetchone()
                if not e:continue
                home,away=e
            home,away=aliases.get(home,home),aliases.get(away,away)
            events[r['event_key']]=dict(gid=r['event_key'],date='2026-11-04',season=2026,home=home,away=away,home_score=None,away_score=None)
        target={r['gid']:r for r in panel(history+list(events.values()),sport) if r['date']=='2026-11-04'}
        for r in relevant:
            row=target.get(r['event_key'])
            if row is None:continue
            artifact=artifacts[sport];sim=score_samples(means(row,artifact),artifact)
            market={'moneyline':'ML','spread':'SPREAD','total':'TOTAL'}[r['market']]
            raw=masses(sim,market,r['line'] or 0.,selection='over' if market=='TOTAL' else 'home')
            p=calibrated_masses(raw,artifact['calibrators'][market])
            notes=json.loads(r['notes']);start=notes.get('start_utc')
            for side in (['over','under'] if market=='TOTAL' else ['home','away']):
                reverse=side in ('under','away');win=p['loss'] if reverse else p['win'];loss=p['win'] if reverse else p['loss']
                price=r[side+'_price']
                be=(100/(price+100) if price>0 else -price/(100-price)) if price else None
                candidates.append(dict(league=sport,event_id=r['source_event_id'],game=f"{row['away']} @ {row['home']}",
                   market=market,selection=side,line=(-r['line'] if side=='away' and market=='SPREAD' else r['line']),
                   model_prob=win,loss_prob=loss,push_prob=p['push'],conditional_model_prob=win/(win+loss),
                   model_version=artifact['version'],features_asof=row['features_asof'],start_utc=start,
                   quote_captured_at=r['fetched_at'],book=r['book_or_source'],american_price=price,break_even=be,
                   calibrated_on='2024 season fixed strikes; not validated at this quoted strike',calibration_status='research_only',
                   combo_eligible=False,ticker=None,exclusion='research-only model; stale saved book quote; no exact current Kalshi contract/quote'))
    result=dict(date='2026-11-04',candidates=candidates,observed_team_total_quotes=0,
       team_total_support='Model supports both teams at exact observed lines; none captured in this DB snapshot. No synthetic lines emitted.',
       note='Book candidates cannot be inserted into Kalshi combos until an exact contract and calibrated selected-market support exist.')
    with (HERE/'nov4_game_line_candidates.json').open('x') as f:json.dump(result,f,indent=2,allow_nan=False);f.write('\n')
    print('game line candidates',len(candidates),'sports',sorted({r['league'] for r in candidates}))


if __name__=='__main__':main()
