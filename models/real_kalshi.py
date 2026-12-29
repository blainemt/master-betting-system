"""Real Kalshi combo bets (real:kalshi): legs logged to pick_log; combo wins only if every leg wins."""
import json, math, os, re
from pathlib import Path
from datetime import datetime, timezone
from edge_log import PICK_COLS
from models.real_voids import CHECK, FLAG, active_legs

ROOT = Path(__file__).resolve().parents[1]
COMBOS = Path(os.environ.get('MB_REAL_KALSHI', ROOT / 'data/real_kalshi_combos.jsonl'))
MODE = 'real:kalshi_combo'
IN_GAME = 'placed_in_game'  # live leg: graded for the combo, excluded from Model % calibration


def superseded_receipts(entries):
    """Match provisional quote receipts to a single confirmed execution, never RFQ alone."""
    superseded = set()
    confirmed = [e for e in entries if e.get('fill_id') and e.get('executed_ts')]
    for entry in entries:
        # A confirmed fill can retain only the event prefix. A correction can
        # append the full ticker from that execution's retained acceptance log.
        replacements = [e for e in entries
                        if e.get('supersedes_receipt') == entry.get('id')
                        and e.get('market_ticker', '').startswith(entry.get('market_ticker', '') + '-')
                        and all(e.get(k) == entry.get(k) for k in
                                ('placed_at', 'stake', 'contracts', 'legs', 'source'))]
        if len(replacements) == 1:
            superseded.add(entry['id'])
        fill = entry.get('fill') or {}
        if entry.get('fill_id') or not fill.get('executed_ts') or not entry.get('legs'):
            continue
        matches = [e for e in confirmed
                   if e.get('id') != entry.get('id')
                   and e.get('rfq_id') == entry.get('rfq_id') and e.get('rfq_id')
                   and e.get('market_ticker') == entry.get('market_ticker')
                   and e.get('quote_id') == fill.get('quote_id') and e.get('quote_id')
                   and e['executed_ts'] == fill['executed_ts']
                   and e.get('legs') == entry['legs']
                   and e.get('contracts') == fill.get('position_fp')
                   and e.get('stake') == fill.get('exposure_dollars')
                   and e.get('fees') == fill.get('fees_paid_dollars')
                   and str(e.get('balance_after')) == str(fill.get('balance_after'))
                   and abs(entry.get('stake', 0) - e['stake']) < .00005]
        if len(matches) == 1:
            superseded.add(entry['id'])
    return superseded


def _leg_row(leg):
    n = int(re.match(r'(\d+)\+', leg['strike']).group(1))
    return dict(player=leg['who'], market=leg['market'], line=n - 0.5, selection='over', league='nba',
                game=leg['game'], model_prob=leg['hit_prob'], price=leg['yes_ask'] / 100)


def normalized_leg(c, leg):
    """Resolve modern captured contracts using ticker date and exact team pair."""
    ticker = leg.get('kalshi_ticker') or leg.get('ticker') or ''
    if not isinstance(ticker, str) or leg.get('side', 'yes') not in ('yes', 'no'):
        return None
    if leg.get('kalshi_ticker') and leg.get('ticker') and leg['kalshi_ticker'] != leg['ticker']:
        return None
    match = re.match(r'KX(NBA|NHL|NFL)(3PT|AST|REB|PTS|GOAL|SPREAD|TOTAL|GAME|RECYDS|REC|RSHYDS|PASSYDS|TD)-([0-9]{2}[A-Z]{3}[0-9]{2})([A-Z]+)-', ticker)
    if not match:
        return None
    league, stat, date, teams = match.groups()
    try:
        day = datetime.strptime(date, '%y%b%d').date()
    except ValueError:
        return None
    if stat not in ('SPREAD', 'TOTAL', 'GAME'):
        # The ticker fixes the rung; an optional display strike can only agree.
        strike = re.fullmatch(r'[A-Z0-9]+-([0-9]+)', ticker[match.end():])
        if not strike:
            return None
        threshold = int(strike.group(1))
        explicit = leg.get('strike')
        if isinstance(explicit, str):
            strike = re.fullmatch(r'([0-9]+)\+(?:[ \t]+[^\r\n]+)?', explicit)
            if not strike or int(strike.group(1)) != threshold:
                return None
        elif explicit is not None and (isinstance(explicit, bool)
                or not isinstance(explicit, (int, float)) or not math.isfinite(explicit)
                or explicit != threshold):
            return None
    from zoneinfo import ZoneInfo
    aliases = {'SA':'SAS','UTAH':'UTA','WSH':'WAS','GS':'GSW','NO':'NOP','NY':'NYK'} if league == 'NBA' else {'WSH':'WAS','JAX':'JAC'} if league == 'NFL' else {'WSH':'WAS'}
    code = lambda value: aliases.get(value, value)
    events = [dict(e) for e in c.execute('SELECT * FROM events WHERE league=?', (league.lower(),))
              if datetime.fromisoformat(e['start_utc']).astimezone(ZoneInfo('America/Los_Angeles')).date() == day
              and teams in (code(e['away_abbr'] or '') + code(e['home_abbr'] or ''), (e['away_abbr'] or '') + (e['home_abbr'] or ''))]
    if len(events) != 1:
        return None
    event = events[0]
    ask = leg.get('yes_ask', leg.get('ask_at_build',leg.get('ask',leg.get('ask_now'))))
    if ask is not None and ask > 1:
        ask /= 100
    if stat=='GAME':
        team=ticker.rsplit('-',1)[-1]
        if team not in (code(event['away_abbr']),code(event['home_abbr'])):return None
        home=team==code(event['home_abbr']);yes=leg.get('side','yes')=='yes'
        return dict(event_id=event['event_id'],league=league.lower(),player=None,market='ML',
                    selection='home' if home==yes else 'away',line=None,model_prob=None,venue_price=ask,
                    venue_implied=ask,start_utc=event['start_utc'],ticker=ticker)
    if stat in ('SPREAD','TOTAL'):
        suffix=ticker.rsplit('-',1)[-1]
        threshold=re.search(r'(\d+)$',suffix)
        if not threshold:return None
        line=int(threshold.group(1))-.5
        yes=leg.get('side','yes')=='yes'
        selection='over' if yes else 'under'
        if stat=='SPREAD':
            team=suffix[:threshold.start()]
            if team not in (code(event['away_abbr']),code(event['home_abbr']),event['away_abbr'],event['home_abbr']):return None
            home=team in (code(event['home_abbr']),event['home_abbr'])
            selection='home' if home==yes else 'away';line=-line if yes else line
        return dict(event_id=event['event_id'],league=league.lower(),player=None,market=stat,selection=selection,line=line,
                    model_prob=None,venue_price=ask,venue_implied=ask,start_utc=event['start_utc'],ticker=ticker)
    # side='no' on a "k+" prop contract = under k-0.5 (e.g. NHL anytime-goal NO = goals under 0.5)
    return dict(event_id=event['event_id'], league=league.lower(), player=leg.get('who') or leg.get('player'),
                market='PROP:player_' + {'3PT':'threes','AST':'assists','REB':'rebounds','PTS':'points','GOAL':'goals',
                                         'REC':'receptions','RECYDS':'reception_yds','RSHYDS':'rush_yds','PASSYDS':'pass_yds','TD':'touchdowns'}[stat],
                selection='over' if leg.get('side','yes')=='yes' else 'under', line=threshold-.5, model_prob=leg.get('hit_prob',leg.get('model',leg.get('p_raw'))),
                venue_price=ask, venue_implied=ask, start_utc=event['start_utc'], ticker=ticker)


def load_modern(a, path):
    with a.db() as c:
        for entry in map(json.loads, Path(path).read_text().splitlines()):
            if entry.get('venue','Kalshi') != 'Kalshi':
                continue
            entry=dict(entry)
            entry.setdefault('id',entry.get('ticker',entry.get('market')))
            entry.setdefault('market_ticker',entry.get('ticker',entry.get('market')))
            entry.setdefault('placed_at',entry.get('fill_ts_utc',entry.get('executed_ts',entry.get('placed_pt'))))
            entry.setdefault('stake',entry.get('total_cost'))
            if not entry.get('id') or not entry.get('placed_at') or entry.get('stake') is None:continue
            legs = entry.get('legs')
            if not legs and entry.get('legs_file'):
                legs = json.loads((ROOT / entry['legs_file']).read_text())
            if isinstance(legs, dict):
                legs=legs.get('legs')
            if not isinstance(legs, list) or not legs or all(' @ ' in str(l.get('game','')) and l.get('start_utc') and isinstance(l.get('strike'),str) and 'who' in l and 'market' in l for l in legs):
                continue  # legacy importer owns these
            key = entry.get('tag','real:kalshi') + ':' + entry['id'] + ':normalized'
            if c.execute('SELECT 1 FROM pick_log WHERE ticket_key=?',(key,)).fetchone():
                continue
            rows = [normalized_leg(c, l) for l in legs]
            if any(r is None or (r['market'].startswith('PROP:') and not r['player']) for r in rows):
                continue  # unresolved identity stays explicit in source audit
            shown = datetime.fromisoformat(entry['placed_at']).astimezone(timezone.utc).isoformat()
            ids, keys = [], []
            for i, row in enumerate(rows):
                flags = ['real:kalshi', 'kalshi_ticker='+row.pop('ticker')]
                if shown >= row['start_utc']:
                    flags.append(IN_GAME)
                leg_key = key + ':' + str(i)
                row.update(shown_at=shown, page=entry.get('source'), ticket_key=key, leg_key=leg_key,
                           venue='Kalshi', pick_id=leg_key, ranking_source=entry.get('source'), flags=json.dumps(flags))
                cur = c.execute('INSERT INTO pick_log('+','.join(PICK_COLS)+') VALUES('+','.join('?' for _ in PICK_COLS)+')',
                                [row.get(k) for k in PICK_COLS])
                ids.append(cur.lastrowid); keys.append(leg_key)
            source = dict(entry, max_payout=entry.get('max_payout',entry.get('potential',entry.get('contracts'))))
            c.execute('INSERT INTO ticket_log(shown_at,venue,mode,size,legs_keys_json,stake,legs_ids_json,rules_json) VALUES(?,?,?,?,?,?,?,?)',
                      (shown,'Kalshi',MODE,len(rows),json.dumps(keys),entry['stake'],json.dumps(ids),json.dumps(source)))


def load(a, path=COMBOS):
    if not Path(path).exists():
        return
    load_modern(a, path)
    with a.db() as c:
        for entry in map(json.loads, Path(path).read_text().splitlines()):
            # Later in-game entries use other schemas (game lines, no id/legs_file); skip them
            # individually instead of rolling back every combo in the file.
            if not all(k in entry for k in ('tag', 'id', 'legs_file')):
                continue
            key = entry['tag'] + ':' + entry['id']
            if c.execute('SELECT 1 FROM pick_log WHERE ticket_key=?', (key,)).fetchone():
                continue
            legs = json.loads((ROOT / entry['legs_file']).read_text())
            if not isinstance(legs, list) or not all(isinstance(l, dict) and isinstance(l.get('strike'), str) and ' @ ' in str(l.get('game', '')) for l in legs):
                continue
            shown = datetime.fromisoformat(entry['placed_at']).astimezone(timezone.utc).isoformat()
            ids, keys = [], []
            for i, leg in enumerate(legs):
                away, home = leg['game'].split(' @ ')
                try:
                    ev = c.execute('SELECT event_id FROM events WHERE home=? AND away=? AND substr(start_utc,1,10)=?',
                                   (home, away, leg['start_utc'][:10])).fetchone()
                except Exception:
                    ev = None
                leg_key = key + ':' + str(i)
                row = dict(_leg_row(leg), event_id=ev[0] if ev else None, shown_at=shown, page=entry['source'],
                           ticket_key=key, leg_key=leg_key, venue='Kalshi', pick_id=leg_key, ranking_source=entry['source'],
                           flags=json.dumps([entry['tag'], 'kalshi_ticker=' + leg['kalshi_ticker']] + ([IN_GAME] if leg.get('placed_in_game') else [])))
                cur = c.execute('INSERT INTO pick_log(' + ','.join(PICK_COLS) + ') VALUES(' + ','.join('?' for _ in PICK_COLS) + ')',
                                [row.get(k) for k in PICK_COLS])
                ids.append(cur.lastrowid); keys.append(leg_key)
            c.execute('INSERT INTO ticket_log(shown_at,venue,mode,size,legs_keys_json,stake,legs_ids_json,rules_json) VALUES(?,?,?,?,?,?,?,?)',
                      (shown, 'Kalshi', MODE, len(legs), json.dumps(keys), entry['stake'], json.dumps(ids), json.dumps(entry)))


def official_payout(entry, market):
    """Use exact finalized venue settlement, including fractional combo resolutions."""
    from decimal import Decimal, InvalidOperation
    if market.get('ticker') != entry.get('market_ticker') or market.get('status') not in ('settled', 'finalized'):
        return None
    result = market.get('result')
    if result == 'no':
        return 0.0
    if result not in ('yes', 'scalar'):
        return None
    try:
        value = Decimal(str(market.get('settlement_value_dollars', '1' if result == 'yes' else 'NaN')))
        quantity = Decimal(str(entry.get('contracts')))
        if not value.is_finite() or not quantity.is_finite() or not 0 <= value <= 1 or quantity <= 0:
            return None
        return float(value * quantity)
    except (InvalidOperation, TypeError, ValueError):
        return None


def cached_settlement(entry):
    import sqlite3
    path = Path(os.environ.get('MB_SNAPSHOT_DB', ROOT / 'data/snapshots.db'))
    try:
        with sqlite3.connect('file:' + str(path) + '?mode=ro', uri=True, timeout=30) as c:
            row = c.execute('SELECT body FROM kalshi_alt_cache WHERE key=?',
                            ('settlement:' + entry['market_ticker'],)).fetchone()
        return json.loads(row[0]) if row else {}
    except (sqlite3.Error, OSError, ValueError):
        return {}


def report(a, output_dir=None):
    out = []
    with a.db() as c:
        tickets = c.execute('SELECT * FROM ticket_log WHERE mode=?', (MODE,)).fetchall()
        duplicate_ids = superseded_receipts([json.loads(t['rules_json']) for t in tickets])
        for t in tickets:
            entry = json.loads(t['rules_json'])
            if entry['id'] in duplicate_ids:
                c.execute("UPDATE ticket_log SET result='invalid_import_superseded',payout=NULL WHERE id=?", (t['id'],))
                continue
            key = entry.get('tag','real:kalshi') + ':' + entry['id']
            old_legs = json.loads(t['legs_keys_json'] or '[]')
            if old_legs and ':normalized:' not in old_legs[0] and c.execute('SELECT 1 FROM pick_log WHERE ticket_key=?',(key+':normalized',)).fetchone():
                c.execute("UPDATE ticket_log SET result='invalid_import_superseded',payout=NULL WHERE id=?",(t['id'],))
                continue
            legs = [dict(c.execute('SELECT * FROM pick_log WHERE id=?', (i,)).fetchone()) for i in json.loads(t['legs_ids_json'])]
            res = [l['result'] for l in legs]
            status = 'lost' if any(r in ('loss',) for r in res) else 'won' if all(r == 'win' for r in res) else FLAG if any(r in ('void', 'push', CHECK) for r in res) else 'pending'
            entry.update(status='pending', leg_status=status, payout=None,
                         legs=[dict(player=l['player'], market=l['market'], line=l['line'], model_prob=l['model_prob'],
                                    result=l['result'], actual=l['actual']) for l in legs])
            official = cached_settlement(entry)
            payout = official_payout(entry, official)
            if payout is not None:
                entry.update(status='settled_scalar' if official['result'] == 'scalar' else 'won' if official['result'] == 'yes' else 'lost',
                             payout=payout, settlement_source='Kalshi finalized exact-ticker public market',
                             settlement_value_dollars=official.get('settlement_value_dollars'))
                c.execute('UPDATE ticket_log SET result=?,payout=? WHERE id=?',
                          ('profit' if payout > t['stake'] else 'return' if payout else 'loss', payout, t['id']))
            else:
                # A box-score loss, DNP or all-hit stack is not a venue settlement.
                # In particular scalar combo resolutions can pay despite an inactive leg.
                c.execute('UPDATE ticket_log SET result=NULL,payout=NULL WHERE id=?', (t['id'],))
            out.append(entry)
    dest = Path(output_dir or Path(os.environ.get('MB_DATA_DIR', COMBOS.parent)) / 'iteration')
    dest.mkdir(parents=True, exist_ok=True)
    (dest / 'real_kalshi.json').write_text(json.dumps(out, indent=2) + '\n')
    for e in out:
        w = sum(l['result'] == 'win' for l in e['legs'])
        print(f"Real Kalshi combo {e['market_ticker']}: {e['status'].upper()} ({w}/{len(active_legs(e['legs']))} active legs won), payout {e['payout']}")
        for l in e['legs']:
            print(f"  {l['player'] or 'Game'} {l['line']} {l['market']}: {l['result'] or 'pending'} (actual {l['actual']})")
    return out
