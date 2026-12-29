"""Snapshot Dabble's live board (public no-login API) and optionally check a frozen list against it.

    python3 scripts/dabble_board.py                       # snapshot -> data/dabble_board/latest.json + data/dabble_board.db
    python3 scripts/dabble_board.py --check data/lists/best20_2026-10-29.json [--cached]
"""
import argparse, json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from feeds import dabble_board as db


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--check', nargs='*', default=[])
    ap.add_argument('--cached', action='store_true', help='reuse latest.json if < 10 min old')
    ap.add_argument('--leagues', default='nba,nhl,nfl')
    a = ap.parse_args()
    board = db.latest() if a.cached else None
    if board is None:
        board = db.fetch(tuple(a.leagues.split(','))); db.save(board)
    from collections import Counter
    print(json.dumps(dict(fetched_at=board['fetched_at'], rows=len(board['rows']), errors=board['errors'],
                          by_league=Counter(r['league'] for r in board['rows']))))
    ix = db.index(board)
    for f in a.check:
        rows = json.loads(Path(f).read_text())['rows']
        print(f'\n== {f}')
        for r in rows:
            st, why = db.check(r, board, ix)
            mark = '' if st == 'on' else '  <-- ' + st.upper()
            print(f"{r.get('rank','?'):>2} {r['player']:<26} {'Less' if r['selection']=='under' else 'More'} {r['line']:g} {str(r['market']).removeprefix('PROP:player_'):<16} {st:<9} {why}{mark}")


if __name__ == '__main__':
    main()
