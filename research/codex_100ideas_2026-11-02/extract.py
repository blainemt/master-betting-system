"""Strict contemporaneous real-line extraction, from read-only SQLite."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from lab import *
from collections import Counter
from bisect import bisect_right
import sqlite3
from zoneinfo import ZoneInfo
from models.harness import norm_name

PT = ZoneInfo('America/Los_Angeles')
SPORTS = {'nba', 'nhl', 'nfl', 'cfb', 'ncaaf'}
BAD_SOURCES = {'paper_leads', 'paper:pinnacle_vs_dabble'}


def matching_quote(r, quotes, issued, start, reference=False):
    found = []
    for q in quotes:
        if (not reference and q.get('book') != r['venue']) or q.get('selection') != r['selection']:
            continue
        if reference and q.get('book') in (None, 'Dabble', 'Kalshi'):
            continue
        if q.get('event_id') and str(q['event_id']) != str(r['event_id']):
            continue
        if q.get('market') and q['market'] != r['market']:
            continue
        if q.get('player') and norm_name(q['player']) != norm_name(r.get('player') or ''):
            continue
        if q.get('line') != r['line']:
            continue
        captured = stamp(q.get('captured_at') or q.get('fetched_at'))
        if captured is None or captured > issued or captured >= start:
            continue
        if not reference and r['venue'] == 'Kalshi' and not q.get('ticker'):
            continue
        found.append((captured, q))
    return max(found, key=lambda x: x[0]) if found else (None, None)


def run():
    c = sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro', uri=True)
    c.row_factory = sqlite3.Row
    # Snapshot a bounded table in a read transaction. Never SELECT raw API tokens.
    c.execute('BEGIN')
    events = {r['event_id']: dict(r) for r in c.execute('select * from events')}
    cols = """p.id,p.league,p.event_id,p.player,p.market,p.selection,p.line,p.venue,
    p.venue_price,p.venue_implied,p.book_prices_json,p.n_books,p.fair_prob,p.model_prob,
    p.market_nv,p.dabble_line,p.flags,p.result,p.actual,p.graded_at,p.shown_at,p.start_utc,
    p.model_version,p.ranking_source,p.entry_snapshot_json,p.projected_stat,
    p.projection_margin_sd,p.close_fair,p.close_at,p.prob_clv,p.line_clv,p.cal_p"""
    raw = [dict(r) for r in c.execute(f"select {cols} from pick_log p order by p.shown_at,p.id")]
    c.close()
    board_index = {}
    b = sqlite3.connect(f'file:{ROOT}/data/dabble_board.db?mode=ro', uri=True)
    b.row_factory = sqlite3.Row
    for x in b.execute('select * from board order by fetched_at'):
        t, st = stamp(x['fetched_at']), stamp(x['start_utc'])
        if not t or not st or t >= st:
            continue
        for side in ('over', 'under'):
            if x[side]:
                key = (x['league'], st.isoformat(), norm_name(x['player']), 'player_'+x['stat'], x['line'], side)
                board_index.setdefault(key, []).append(t)
    b.close()
    for times in board_index.values():
        times.sort()
    # Persist only bounded raw rows in this task's directory for reproducibility.
    write_rows('pick_extract.jsonl.gz', (r for r in raw if r.get('model_prob') is not None
               and r.get('market', '').startswith('PROP:') and r.get('league') in SPORTS))
    save('event_extract.json', events)
    inventory, excluded, selected, seen = Counter(), Counter(), [], set()
    for r in raw:
        lg = str(r.get('league') or '').lower()
        if lg not in SPORTS:
            excluded['outside_four_requested_sports'] += 1
            continue
        lg = 'cfb' if lg == 'ncaaf' else lg
        inventory[lg+':'+str(r['venue'])] += 1
        if r['result'] not in ('win', 'loss'):
            excluded['ungraded_void_push'] += 1
            continue
        if not r['market'].startswith('PROP:') or r['selection'] not in ('over', 'under'):
            excluded['not_supported_prop_contract'] += 1
            continue
        if r['market'].removeprefix('PROP:') == 'targets6':
            excluded['synthetic_targets6_not_executable'] += 1
            continue
        if not number(r['model_prob']) or not 0 < r['model_prob'] < 1:
            excluded['no_frozen_local_model_probability'] += 1
            continue
        if r['ranking_source'] in BAD_SOURCES or str(r['venue']).startswith('capper:'):
            excluded['market_copy_or_capper'] += 1
            continue
        try:
            meta = json.loads(r['entry_snapshot_json'] or '{}')
            quotes = json.loads(r['book_prices_json'] or '[]')
            flags = json.loads(r['flags'] or '[]')
        except (ValueError, TypeError):
            excluded['invalid_capture_metadata'] += 1
            continue
        if not isinstance(meta, dict) or not isinstance(quotes, list):
            excluded['invalid_capture_metadata'] += 1
            continue
        if meta.get('prob_source', 'model') != 'model':
            excluded['explicit_non_model_source'] += 1
            continue
        issued = stamp(r['shown_at'])
        start = stamp(r['start_utc'] or events.get(r['event_id'], {}).get('start_utc'))
        graded = stamp(r['graded_at'])
        if not issued or not start or issued >= start or not graded or graded < start:
            excluded['time_not_certified'] += 1
            continue
        day = start.astimezone(PT).date().isoformat()
        if day >= '2026-11-02':
            excluded['incident_or_future_day'] += 1
            continue
        if not number(r['line']) or not number(r['actual']):
            excluded['missing_line_or_actual'] += 1
            continue
        # Every line is the captured standardized boundary, not the N+ label.
        # Reject integer Kalshi boundaries: settlement push semantics need an
        # exact rule receipt; do not infer them from player boxscores.
        if r['venue'] == 'Kalshi' and float(r['line']).is_integer():
            excluded['integer_kalshi_rule_unverified'] += 1
            continue
        if r['actual'] == r['line']:
            excluded['actual_push'] += 1
            continue
        y = int(r['actual'] > r['line']) if r['selection'] == 'over' else int(r['actual'] < r['line'])
        if y != int(r['result'] == 'win'):
            excluded['actual_disagrees_with_recorded_grade'] += 1
            continue
        qt, q = matching_quote(r, quotes, issued, start)
        times = board_index.get((lg, start.isoformat(), norm_name(r['player']),
            r['market'].removeprefix('PROP:'), r['line'], r['selection']), []) if r['venue'] == 'Dabble' else []
        board_idx = bisect_right(times, issued)-1
        board = board_idx >= 0
        verified = q is not None or board
        board_time = times[board_idx] if board else None
        if q is None and not board:
            qt, q = matching_quote(r, quotes, issued, start, reference=True)
        if q is None and not board:
            excluded['no_exact_real_line_receipt'] += 1
            continue
        key = (lg, str(r['event_id']), norm_name(r['player']), r['market'],
               r['selection'], r['line'], r['venue'])
        if key in seen:
            excluded['duplicate_contract'] += 1
            continue
        seen.add(key)
        p = r['model_prob']
        market = r['market_nv']
        # fair_prob explicitly saved as a contemporaneous no-vig book estimate.
        if not number(market) or not 0 < market < 1:
            market = r['fair_prob'] if number(r['fair_prob']) and 0 < r['fair_prob'] < 1 else None
        cost = None
        if q and verified:
            cost = q.get('ask') if r['venue'] == 'Kalshi' else american(q.get('price'))
            if not number(cost) or not 0 < cost < 1:
                cost = None
        selected.append(dict(id=r['id'], sport=lg, event=str(r['event_id']),
            player=r['player'], player_key=norm_name(r['player']), market=r['market'].removeprefix('PROP:'),
            side=r['selection'], line=r['line'], venue=r['venue'], p=p, y=y, actual=r['actual'],
            issued=issued.isoformat(), start=start.isoformat(), graded=graded.isoformat(), day=day,
            model_version=r['model_version'], source=r['ranking_source'], market_p=market,
            cost=cost, ticker=q.get('ticker') if q else None,
            quote_age_minutes=(issued-qt).total_seconds()/60 if qt else None,
            line_evidence='exact_venue_quote' if q and verified else 'historical_dabble_board' if board else 'exact_reference_book',
            line_venue=r['venue'] if verified else q['book'], venue_verified=verified,
            board_receipt_at=board_time.isoformat() if board_time else None,
            n_books=r['n_books'] or 0, flags=flags, history_n=meta.get('history_n'),
            rookie=meta.get('rookie'), mean=r['projected_stat'], sd=r['projection_margin_sd'],
            close_fair=r['close_fair'], close_at=r['close_at'], prob_clv=r['prob_clv'],
            line_clv=r['line_clv'], cal_p=r['cal_p']))
    write_rows('contracts.jsonl.gz', selected)
    counts = Counter((r['sport'], r['market']) for r in selected)
    summary = dict(raw_rows=len(raw), eligible=len(selected), inventory=dict(inventory),
        exclusions=dict(excluded), by_sport_market={':'.join(k):v for k,v in sorted(counts.items())},
        dates=sorted({r['day'] for r in selected}), games=len({(r['sport'], r['event']) for r in selected}),
        by_evidence=dict(Counter(r['line_evidence'] for r in selected)),
        by_issue_day=dict(Counter(r['issued'][:10] for r in selected)),
        note='Every retained line has an actual timestamped exact-strike quote or prior Dabble board. Reference-book evidence validates the LINE only; venue_verified=False rows cannot establish Dabble/Kalshi executability, payouts or ROI.')
    save('coverage.json', summary)
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    run()
