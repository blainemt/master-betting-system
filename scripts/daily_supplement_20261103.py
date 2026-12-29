"""Complete Nov 1/2 miss cohorts and near-miss diagnostics from immutable evidence."""
import json
import os
import re
import sqlite3
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ['SCHEDULER'] = '0'
OUT = ROOT / 'data/iteration'
PT = ZoneInfo('America/Los_Angeles')


def day(stamp):
    return datetime.fromisoformat(stamp.replace('Z', '+00:00')).astimezone(PT).date().isoformat()


def rates(rows):
    groups = defaultdict(list)
    for r in rows:
        if r.get('result') in ('win', 'loss'):
            groups[(r['league'], r['market'], r.get('selection'))].append(r)
    out = []
    for (league, market, side), rs in sorted(groups.items()):
        model = [r for r in rs if r.get('model_prob') is not None]
        n = len(rs)
        losses = sum(r['result'] == 'loss' for r in rs)
        out.append(dict(league=league, market=market, selection=side, n=n, losses=losses,
                        bust_rate=losses/n, model_n=len(model),
                        model_expected_bust_rate=sum(1-r['model_prob'] for r in model)/len(model) if model else None,
                        matched_model_actual_bust_rate=sum(r['result']=='loss' for r in model)/len(model) if model else None))
    return out


def main():
    import app
    import daily_top50
    from models import real_kalshi
    from scripts import fit_cal_blend as fc
    from scripts.model_reliability import model_source
    from scripts.postmortem_boxlib import nba_expected, games
    from models.harness import norm_name
    c = sqlite3.connect('file:' + str(ROOT/'data/master.db') + '?mode=ro', uri=True, timeout=120)
    c.row_factory = sqlite3.Row
    history = fc.load()
    tickets = [dict(t) for t in c.execute("SELECT * FROM ticket_log WHERE mode IN ('real:kalshi_combo','real:hedge')")]
    duplicate_ids = real_kalshi.superseded_receipts([json.loads(t['rules_json']) for t in tickets])
    all_real = []
    for date in ('2026-11-01', '2026-11-02'):
        doc = json.loads((OUT/f'postmortem_{date}.json').read_text())
        prior = fc.fit([r for r in history if r['slate'] < date])
        events = {str(e['event_id']): dict(e) for e in c.execute('SELECT * FROM events') if day(e['start_utc']) == date}
        for e in events.values():
            stat = next((stat for stat, leagues in app.BOX.items() if e['league'] in leagues), None)
            if stat: app.box_stat(e, '__postmortem_cache_load__', stat)
        boxes = games({eid: app._box[eid] for eid in events if eid in app._box})

        def enrich(raw, source=None, live=False):
            r = dict(raw)
            source = source or {}
            # Raw model and saved adjustment are separately retained. Live p/q
            # are never admitted to the pregame calibrator/reliability sample.
            p = next((source[k] for k in ('p_raw','model','hit_prob') if source.get(k) is not None), r.get('model_prob'))
            if not model_source(r): p=None
            if not source and (r.get('prob_source') not in (None,'model') or r.get('calibration')=='market_blend' and r.get('model_prob') is None):p=None
            if live and source.get('p') is not None: p = source['p']
            m = r.get('market_nv')
            if m is None and r.get('id'):
                stored = c.execute('SELECT market_nv FROM pick_log WHERE id=?', (r['id'],)).fetchone()
                if stored: m = stored[0]
            if m is None and r.get('shown_at'):
                stored = c.execute('SELECT market_nv FROM pick_log WHERE event_id=? AND player IS ? AND market=? AND selection=? AND line IS ? AND shown_at<=? AND market_nv IS NOT NULL ORDER BY shown_at DESC LIMIT 1',
                                   (r['event_id'],r.get('player'),r['market'],r.get('selection'),r.get('line'),r['shown_at'])).fetchone()
                if stored: m = stored[0]
            result = r.get('result')
            ticker=source.get('ticker',source.get('kalshi_ticker'))
            official=real_kalshi.cached_settlement(dict(market_ticker=ticker)) if ticker else {}
            event = c.execute('SELECT * FROM events WHERE event_id=?', (r['event_id'],)).fetchone()
            actual = r.get('actual')
            if event and event['completed']:
                if result is None: result = app.grade(dict(r,manual_result=None),event)
                if actual is None and r['market'].startswith('PROP:'):
                    actual = app.box_stat(event,r.get('player'),r['market'][5:])
                if actual is None and r['market']=='TOTAL': actual=event['home_score']+event['away_score']
                if actual is None and r['market'] in ('ML','SPREAD'): actual=event['home_score']-event['away_score']
            box = boxes.get(str(r['event_id']), {}).get('players', {}).get(norm_name(r.get('player') or ''))
            observed = (box or {}).get('min', (box or {}).get('toi'))
            expected = nba_expected(r['player'], set(events), date) if r.get('player') and r['league']=='nba' else None
            emin = expected and expected['emin']
            cause = None
            evidence = None
            if result == 'loss':
                cause='noise'; evidence='One outcome does not prove a systematic cause.'
                if box and box.get('dnp'):
                    cause='injury/lineup'; evidence='Cached box explicitly marks DNP; injury itself is not inferred.'
                elif emin and observed is not None and ((r.get('selection')=='over' and observed<.85*emin) or (r.get('selection')=='under' and observed>1.15*emin)):
                    cause='minutes/TOI'; evidence=f'Observed {observed:.1f} versus strictly earlier-slate mean {emin:.1f}; association only.'
                elif p is not None and m is not None and p-m>=.15:
                    cause='market qualification'; evidence=f'Model exceeds captured same-contract books by {100*(p-m):.1f}pp; no one-night adjustment.'
                elif live:
                    cause='model bias'; evidence='Live-state prediction missed; blowout/pace or minutes hypothesis requires forward validation.'
                elif m is not None and r.get('close_fair') is not None and m-r['close_fair']>=.05:
                    cause='stale line'; evidence='Stored selected-side entry/close deterioration >=5pp; source timing requires review.'
                if actual is not None and r.get('line') is not None and r.get('selection') in ('over','under') and ((actual>r['line'])==(r['selection']=='over')):
                    cause='market qualification';evidence='Official ticker outcome differs from the numeric box/normalized-line comparison; inspect the retained venue contract title/rule, never override settlement.'
            calibrated = source.get('q') if live else fc.apply(prior,dict(p=p,m=m,side=r.get('selection'),league=r['league'])) if p is not None else None
            return dict(id=r.get('id'),event_id=r['event_id'],league=r['league'],player=r.get('player'),
                        game=(event['away']+' @ '+event['home']) if event else source.get('game'),team=source.get('team',(box or {}).get('team')),
                        market=r['market'],selection=r.get('selection'),line=r.get('line'),
                        ticker=ticker, model_prob=p, official_result=official.get('result'),
                        venue_title=official.get('title'),venue_subtitle=official.get('subtitle'),venue_floor_strike=official.get('floor_strike'),
                        calibrated_prob=calibrated, saved_calibrated=source.get('p_cal',source.get('q')),
                        book_prob=m, saved_book_nb=source.get('book_nb'),
                        venue_ask=r.get('venue_price',source.get('ask_now',source.get('price'))),
                        result=result,actual=actual,minutes=observed,expected_minutes=emin,
                        root_cause=cause,evidence=evidence, live=live)

        groups = {}
        for name, rs in doc['groups'].items():
            if name.endswith(':normalized'): continue  # explicit real-ticket cohorts below
            groups[name] = [enrich(c.execute('SELECT * FROM pick_log WHERE id=?',(r['id'],)).fetchone() or r) if r.get('id') else enrich(r) for r in rs]
        less = []; seen = set()
        for snap in c.execute("SELECT * FROM list_snapshots WHERE list_date=? AND tag LIKE 'list:unders%' ORDER BY id",(date,)):
            grades=daily_top50.grades(c,snap['id'])
            for i, r in enumerate(json.loads(snap['rows_json'])):
                key=tuple(r.get(k) for k in ('event_id','player','market','selection','line'))
                if key in seen: continue
                seen.add(key)
                less.append(enrich(dict(r,model_prob=r.get('model_prob',r.get('hit_prob')),result=grades.get(i))))
        groups['all_frozen_less_contracts']=less
        proposals=[]
        proposal=ROOT/f'data/lists/dabble_props16_{date}.md'
        if proposal.exists():
            proposal_rows=[]
            for line in proposal.read_text().splitlines():
                cells=[x.strip() for x in line.split('|')[1:-1]]
                if len(cells)!=7 or not cells[0].isdigit():continue
                player=re.sub(r' \([^)]+\)$','',cells[1]);league=cells[2].lower()
                match=re.fullmatch(r'(Less|More) ([0-9.]+) (.+)',cells[5])
                event=next((e for e in events.values() if e['league']==league and cells[3]==e['away']+' @ '+e['home']),None)
                if not event or not match:continue
                side,strike,label=match.groups()
                market={'3PM':'player_threes','Points':'player_points','Rebounds':'player_rebounds','Assists':'player_assists',
                        'Receptions':'player_receptions','Rush Yds':'player_rush_yds','Rec Yds':'player_reception_yds','SOG':'player_shots_on_goal'}.get(label)
                if not market:continue
                selection='under' if side=='Less' else 'over'
                stored=c.execute('SELECT * FROM pick_log WHERE event_id=? AND player=? AND market=? AND selection=? AND line=? AND shown_at<? ORDER BY shown_at,id LIMIT 1',
                                 (event['event_id'],player,'PROP:'+market,selection,float(strike),event['start_utc'])).fetchone()
                raw=dict(stored) if stored else dict(event_id=event['event_id'],league=league,player=player,market='PROP:'+market,selection=selection,line=float(strike),venue='Dabble')
                row=enrich(raw);row['displayed_conservative_probability']=float(cells[6].rstrip('%'))/100
                row['proposal_source']=str(proposal.relative_to(ROOT));row['placement_verified']=False
                proposal_rows.append(row)
            groups['unverified_dabble_props16_proposal']=proposal_rows
            proposals.append(dict(source=str(proposal.relative_to(ROOT)),parsed=len(proposal_rows),placement_verified=False))
        for proposal in (ROOT/f'data/lists/dabble_td16_{date}.md',ROOT/f'data/lists/td_slip_{date}.md'):
            if proposal.exists():proposals.append(dict(source=str(proposal.relative_to(ROOT)),placement_verified=False,
                model_probability=None,note='Source explicitly says market-implied TD probabilities; no independent TD model. No inferred missing TD statistics or payout.'))
        selected=[]; instances={'pregame':[],'live':[]}
        for ticket in tickets:
            entry=json.loads(ticket['rules_json'])
            if entry.get('id') in duplicate_ids or ticket.get('result')=='invalid_import_superseded':continue
            placed=day(entry.get('placed_at',ticket['shown_at']))
            carryover=placed=='2026-10-31' and entry.get('mult') in (588.2,370.4,500.0)
            if placed!=date and not carryover:continue
            ids=json.loads(ticket['legs_ids_json'] or '[]')
            raw_legs=entry.get('legs')
            if not raw_legs and entry.get('legs_file'): raw_legs=json.loads((ROOT/entry['legs_file']).read_text())
            if isinstance(raw_legs,dict):raw_legs=raw_legs.get('legs',[])
            raw_legs=raw_legs or [{} for _ in ids]
            live=any('placed_in_game' in json.loads(c.execute('SELECT flags FROM pick_log WHERE id=?',(i,)).fetchone()[0] or '[]') for i in ids)
            rows=[enrich(c.execute('SELECT * FROM pick_log WHERE id=?',(i,)).fetchone(),leg,live) for i,leg in zip(ids,raw_legs)]
            name=('carryover_' if carryover else 'live_' if live else 'pregame_')+'real_ticket:'+str(ticket['id'])
            groups[name]=rows
            if not carryover:instances['live' if live else 'pregame'].extend(rows)
            official=real_kalshi.cached_settlement(entry) if ticket['mode']=='real:kalshi_combo' else {}
            info=dict(ticket_id=ticket['id'],tag=entry.get('execution_tag',Path(entry.get('source','')).stem),
                      market_ticker=entry.get('market_ticker'),receipt=entry.get('source'),placed_date=placed,
                      live=live,carryover=carryover,n=len(rows),stake=ticket['stake'],fees=entry.get('fees'),payout=ticket['payout'],
                      result=ticket['result'],official_result=official.get('result'),
                      counts=dict(Counter(r['result'] for r in rows)),
                      busted_legs=[r for r in rows if r['result']=='loss'])
            selected.append(info)
            if not carryover:all_real.append(info)
        doc.update(groups=groups,tickets=selected,saved_proposals=proposals,
                   receipt_note='Confirmed retained receipts only. No Nov 1/2 Dabble submission receipt exists in real_entries.jsonl; saved Dabble lists/slips are unverified proposals. Actual historical Dabble payout inputs remain unavailable.',
                   calibration=f'Counterfactual calibrator trained only before {date}; Model is archived raw probability. Book is explicit captured market_nv only; saved book_nb is derived and separate. Live p/q are separate, excluded from pregame calibration.',
                   systematic_fixes='No distribution/selector change promoted. Earlier-slate forensics cutoff repaired; R14 and revised-player-prior candidates fail OOS/price gates. Repeated-leg rates are descriptive, not independent trials.')
        doc['leg_type_bust_rates']={}
        for phase, rows in instances.items():
            unique={}
            for r in rows:unique.setdefault((r['ticker'],r['selection']),r)
            model=[r for r in rows if r['model_prob'] is not None and r['result'] in ('win','loss')]
            doc['leg_type_bust_rates'][phase]=dict(ticket_instances=rates(rows),unique_contracts=rates(list(unique.values())),
                total_instances=len(rows),results=dict(Counter(r['result'] for r in rows)),unique_n=len(unique),
                mean_raw_model=sum(r['model_prob'] for r in model)/len(model) if model else None,
                raw_model_n=len(model),hit_on_model_rows=sum(r['result']=='win' for r in model)/len(model) if model else None)
        if date=='2026-11-02':
            doc['receipt_discrepancies']=['Retained pregame fills total 242 legs, 227 won; coaching note says 249/238. A and C share Brandon Miller 2+ REB as their bust; B missed Dennis Schroder 2+ AST.',
                'Live retained fills total 66 legs, 57 won; coaching note says 55 won. Exact ticker settlements and retained receipt legs govern this report.']
        doc['summary']={k:dict(n=len(rs),results=dict(Counter(r['result'] for r in rs)),miss_causes=dict(Counter(r['root_cause'] for r in rs if r['result']=='loss'))) for k,rs in groups.items()}
        (OUT/f'postmortem_{date}.json').write_text(json.dumps(doc,indent=2)+'\n')
        pc=lambda p:'—' if p is None else f'{p:.1%}'
        lines=[f'# Miss post-mortem — {date} PT','',doc['calibration'],'',doc['receipt_note'],'',doc['systematic_fixes'],'',
               '## Kalshi receipt and near-miss forensics','','| Ticket | Live | Legs | W / L / other | Official | Stake | Return |','|---|---|---:|---|---|---:|---:|']
        for t in selected:
            counts=t['counts'];lines.append(f"| {t['tag']} | {t['live']} | {t['n']} | {counts.get('win',0)} / {counts.get('loss',0)} / {t['n']-counts.get('win',0)-counts.get('loss',0)} | {t['official_result'] or 'pending'} | ${t['stake']:.4f} | {t['payout']} |")
        for phase,data in doc['leg_type_bust_rates'].items():
            lines+=['',f'## {phase} leg-type bust rates','',f"Ticket instances: {data['total_instances']}, {data['results']}; distinct contracts: {data['unique_n']}. Repeated exposures are dependent.",'','| Sport / market / side | N | Busts | Actual bust % | Model expected bust % |','|---|---:|---:|---:|---:|']
            for r in data['ticket_instances']:lines.append(f"| {r['league']} / {r['market']} / {r['selection']} | {r['n']} | {r['losses']} | {pc(r['bust_rate'])} | {pc(r['model_expected_bust_rate'])} |")
        for k,rs in groups.items():
            lines+=['',f'## {k}','',json.dumps(doc['summary'][k]),'','| Player / market / side / line | Model | Calibrated | Book | Actual | Cause | Evidence |','|---|---:|---:|---:|---:|---|---|']
            for r in rs:
                if r['result']=='loss':lines.append(f"| {r['player'] or r.get('game') or 'Game'} / {r['market']} / {r['selection']} {r['line']} | {pc(r['model_prob'])} | {pc(r['calibrated_prob'])} | {pc(r['book_prob'])} | {r['actual']} | {r['root_cause']} | {r['evidence']} |")
        if doc.get('receipt_discrepancies'):lines+=['','## Receipt reconciliation','']+['- '+x for x in doc['receipt_discrepancies']]
        (OUT/f'postmortem_{date}.md').write_text('\n'.join(lines)+'\n')
        print(date, 'confident',doc['summary'].get('confident_pregame_80plus'), 'less',doc['summary']['all_frozen_less_contracts'],
              'tickets',[(t['tag'],t['counts'],t['official_result']) for t in selected],flush=True)
    (OUT/'real_combo_forensics_2026-11-03.json').write_text(json.dumps(all_real,indent=2)+'\n')


if __name__=='__main__':main()
