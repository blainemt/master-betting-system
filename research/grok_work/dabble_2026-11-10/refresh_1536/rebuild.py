"""Rebuild Nov 10 Dabble 16 from the live public board vs no-vig books. Paper only."""
import json, sqlite3, re, collections, math
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo
from pathlib import Path

PT = ZoneInfo('America/Los_Angeles')
ROOT = Path('/workspace/master-betting')
OUT = Path('/workspace/master-betting/research/grok_work/dabble_2026-11-10/refresh_1536')
now = datetime.now(timezone.utc)
now_pt = now.astimezone(PT)

def n(s):
    return re.sub(r'[^a-z]', '', (s or '').lower().replace('jr.', '').replace(' iii', '').replace(' ii', '').replace('stä', 'sta').replace('ü', 'u'))

board = json.loads((ROOT / 'data/dabble_board/latest.json').read_text())
# also snapshot the board we used
(OUT / 'board_used.json').write_text(json.dumps(board))

# Rosters (fetched 12:55 PT today)
rost = json.loads((ROOT / 'research/grok_work/dabble_2026-11-10/refresh_1250/rosters.json').read_text())
roster = {}  # (lg, n(player)) -> {team, team_name}
for p in rost['players']:
    roster[(p['league'], n(p['player']))] = dict(team=p['team'], team_name=p['team_name'])

# Live ESPN injuries just fetched
inj = {}  # n(player) by league -> list of records
inj_rows = []
for lg in ('nba', 'nhl'):
    data = json.loads((OUT / f'espn_{lg}_injuries.json').read_text())
    for group in data.get('injuries', []):
        team = group.get('displayName') or (group.get('team') or {}).get('displayName', '')
        for i in group.get('injuries', []):
            ath = i.get('athlete') or {}
            pl = ath.get('displayName', '')
            ath_team = ((ath.get('team') or {}).get('displayName') or team)
            ath_abbr = ((ath.get('team') or {}).get('abbreviation') or '')
            rec = dict(league=lg, team=ath_team, team_abbr=ath_abbr, player=pl,
                       status=i.get('status') or 'unknown',
                       detail=(i.get('shortComment') or i.get('longComment') or ''),
                       report_time=i.get('date'))
            inj.setdefault((lg, n(pl)), []).append(rec)
            inj_rows.append(rec)
            # keep roster current if ESPN has a team
            if ath_abbr and pl:
                roster[(lg, n(pl))] = dict(team=ath_abbr, team_name=ath_team)

json.dump(inj_rows, open(OUT / 'injuries_live.json', 'w'), indent=1)

# Hard excludes requested by user + ESPN
NAMED_EXCLUDE = {
    n(x) for x in [
        'Lauri Markkanen', 'Josh Hart', 'Tyler Herro', 'Giannis Antetokounmpo',
        'Tristan da Silva', 'Domantas Sabonis', 'Keegan Murray',
        'Keyonte George',  # also OUT with Markkanen; Utah usage
    ]
}
UTAH_ABBR = {'UTAH', 'UTA'}
BAD_STATUS = {'out', 'questionable', 'doubtful', 'day-to-day', 'day to day', 'gtd', 'injured reserve', 'ir', 'o', 'q', 'd'}

def injury_block(lg, player):
    recs = inj.get((lg, n(player)), [])
    if n(player) in NAMED_EXCLUDE:
        why = 'named exclude'
        if recs:
            why += f" (ESPN {recs[-1]['status']}: {recs[-1]['detail'][:120]})"
        else:
            why += ' (not on current ESPN list, still excluded per standing request)'
        return why
    if recs:
        st = (recs[-1]['status'] or '').lower()
        if st in BAD_STATUS:
            return f"ESPN {recs[-1]['status']}: {recs[-1]['detail'][:120]}"
    ro = roster.get((lg, n(player)))
    if ro and ro['team'] in UTAH_ABBR:
        return 'Utah Jazz excluded (Markkanen and Keyonte George OUT; Utah usage unreliable)'
    return None

# Book quotes from snapshots.db (recorder refreshed ~same minute as the board)
c = sqlite3.connect(f"file:{ROOT}/data/snapshots.db?mode=ro", uri=True)
since = (now - timedelta(hours=3)).isoformat()
q = collections.defaultdict(dict)  # (lg,player,market,line,source) -> {sel:(price,ts)}
latest_src = {}
for src, lg, mk, pl, sel, line, pr, ts in c.execute(
    "select source,league,market,player,selection,line,price,fetched_at from line_snapshot "
    "where market like 'PROP:%' and source in ('Pinnacle','FanDuel','Bovada','Underdog') "
    "and fetched_at>=? order by fetched_at", (since,)):
    q[(lg, n(pl), mk, float(line) if line is not None else None, src)][sel] = (pr, ts)
    latest_src[src] = ts
quote_freshness = latest_src

def imp(a):
    a = float(a)
    return 100/(a+100) if a > 0 else -a/(100-a)

W = {'Pinnacle': 2.0, 'FanDuel': 1.0, 'Bovada': 1.0, 'Underdog': 0.5}
SHARP = {'Pinnacle', 'FanDuel', 'Bovada'}

# Game start buffer so he can actually place the slip
MIN_LEAD = timedelta(minutes=15)
PREF_START = datetime(2026, 11, 10, 16, 30, tzinfo=PT)  # 4:30 PM PT

cands = []
skipped = collections.Counter()
for r in board['rows']:
    st = datetime.fromisoformat(r['start_utc'].replace('Z', '+00:00'))
    st_pt = st.astimezone(PT)
    if r['league'] not in ('nba', 'nhl'):
        skipped['league'] += 1
        continue
    if st_pt.date() != now_pt.date():
        skipped['not_today'] += 1
        continue
    if st < now + MIN_LEAD:
        skipped['too_soon'] += 1
        continue
    # skip goalie markets (starters unconfirmed)
    if r['stat'] in ('saves', 'goals_against', 'goalie_saves'):
        skipped['goalie'] += 1
        continue
    block = injury_block(r['league'], r['player'])
    if block:
        skipped['injury'] += 1
        continue
    ro = roster.get((r['league'], n(r['player'])))
    if not ro:
        skipped['no_roster'] += 1
        continue
    # team must be in this game
    game = r['game']
    tname = ro['team_name']
    # accept if team name or common short name appears in game string
    tokens = [tname, ro['team']]
    # common shorts
    shorts = {
        'NY': 'Knicks', 'NYK': 'Knicks', 'SA': 'Spurs', 'GS': 'Warriors', 'NO': 'Pelicans',
        'UTAH': 'Jazz', 'UTA': 'Jazz', 'WSH': 'Capitals', 'WAS': 'Capitals',
        'LA': 'Kings', 'LAK': 'Kings', 'NJ': 'Devils', 'NJD': 'Devils',
        'TB': 'Lightning', 'TBL': 'Lightning', 'SJ': 'Sharks', 'SJS': 'Sharks',
        'CBJ': 'Blue Jackets', 'MTL': 'Canadiens', 'MON': 'Canadiens',
    }
    if ro['team'] in shorts:
        tokens.append(shorts[ro['team']])
    if not any(tok and tok.lower() in game.lower() for tok in tokens if len(str(tok)) > 1):
        # last-ditch: last word of team name
        last = tname.split()[-1]
        if last.lower() not in game.lower() and last.lower() not in ('jazz',):
            skipped['team_not_in_game'] += 1
            continue
    mk = 'PROP:player_' + r['stat']
    books = {}
    raw_odds = {}
    for src in W:
        d = q.get((r['league'], n(r['player']), mk, float(r['line']), src))
        if not d:
            continue
        if 'over' in d and 'under' in d and abs(
            (datetime.fromisoformat(d['over'][1]) - datetime.fromisoformat(d['under'][1])).total_seconds()
        ) < 600:
            po, pu = imp(d['over'][0]), imp(d['under'][0])
            books[src] = po / (po + pu)
            raw_odds[src] = dict(over=d['over'][0], under=d['under'][0], ts=d['over'][1])
    sharp = [s for s in books if s in SHARP]
    if len(books) < 2 or not sharp:
        skipped['no_two_sided_books'] += 1
        continue
    # sharp books within 5pp on over prob
    sharp_vals = [books[s] for s in sharp]
    if max(sharp_vals) - min(sharp_vals) > 0.05:
        skipped['sharp_disagreement'] += 1
        continue
    # Underdog disagreement >10pp vs sharp mean
    if 'Underdog' in books:
        sharp_mean = sum(sharp_vals) / len(sharp_vals)
        if abs(books['Underdog'] - sharp_mean) > 0.10:
            skipped['underdog_disagree'] += 1
            continue
    fo = sum(W[s] * books[s] for s in books) / sum(W[s] for s in books)
    # Pinnacle-only reference when present
    pin = books.get('Pinnacle')
    for side, fp, ok, dec in (
        ('more', fo, r['over'], r['over_price']),
        ('less', 1 - fo, r['under'], r['under_price']),
    ):
        if not ok or not dec:
            continue
        cands.append(dict(
            league=r['league'], game=r['game'], start_utc=r['start_utc'],
            start_pt=st_pt.strftime('%-I:%M %p PT'), start_ts=st_pt.isoformat(),
            player=r['player'], stat=r['stat'], line=r['line'], side=side,
            dabble_decimal=dec, fair_p=round(fp, 4),
            pinnacle_fair=None if pin is None else round(pin if side == 'more' else 1 - pin, 4),
            ev_vs_dabble_decimal=round(fp * dec - 1, 4),
            books={k: round(v if side == 'more' else 1 - v, 4) for k, v in books.items()},
            raw_odds=raw_odds,
            team=ro['team'], team_name=ro['team_name'],
            later=st_pt >= PREF_START,
            market_id=r['market_id'],
            selection_id=r['over_selection_id' if side == 'more' else 'under_selection_id'],
            fixture_id=r['fixture_id'],
        ))

json.dump(dict(built_at=now.isoformat(), board_fetched_at=board['fetched_at'],
               quote_freshness=quote_freshness, n_cands=len(cands), skipped=dict(skipped),
               cands=cands), open(OUT / 'cands.json', 'w'))
print('cands', len(cands), collections.Counter(x['league'] for x in cands), 'skipped', dict(skipped))
print('quote freshness', quote_freshness)
print('later-game cands', sum(1 for x in cands if x['later']), 'early', sum(1 for x in cands if not x['later']))

def select(pool, need=16, min_decimal=1.6):
    pool = [x for x in pool if x['dabble_decimal'] >= min_decimal]
    # rank by hit chance, then later start as tiebreak, then slightly later preference
    pool = sorted(pool, key=lambda x: (-x['fair_p'], -int(x['later']), x['start_utc'], -x['dabble_decimal']))
    picked, backups = [], []
    per_game = collections.Counter()
    team_side = set()
    players = set()
    for x in pool:
        key_player = n(x['player'])
        ts = (x['team'], x['side'])
        if key_player in players:
            continue
        if per_game[x['game']] >= 2:
            if len(backups) < 8:
                backups.append(x)
            continue
        if ts in team_side:
            if len(backups) < 8:
                backups.append(x)
            continue
        if len(picked) < need:
            picked.append(x)
            per_game[x['game']] += 1
            team_side.add(ts)
            players.add(key_player)
        elif len(backups) < 8:
            backups.append(x)
    return picked, backups, pool

# Prefer later games first
later_pool = [x for x in cands if x['later']]
picked, backups, ranked_later = select(later_pool, 16, 1.6)
source = 'later_only_4:30plus'
if len(picked) < 16:
    # fill remainder from early games, still 1.6 floor
    early_pool = [x for x in cands if not x['later']]
    extra, extra_b, _ = select(early_pool, 16 - len(picked), 1.6)
    # re-apply global caps when merging
    # simpler: select from later-first concatenated pool
    mixed = later_pool + early_pool
    # custom sort: later first among comparable (within 3pp) already handled by filling later first
    picked, backups, _ = select(mixed, 16, 1.6)
    # But select() ranks by fair_p globally, which would pull in 4:00 high-p legs.
    # Do a two-stage fill instead.
    picked, backups, _ = select(later_pool, 16, 1.6)
    used_players = {n(x['player']) for x in picked}
    used_games = collections.Counter(x['game'] for x in picked)
    used_ts = {(x['team'], x['side']) for x in picked}
    early_sorted = sorted([x for x in early_pool if x['dabble_decimal'] >= 1.6],
                          key=lambda x: (-x['fair_p'], x['start_utc']))
    for x in early_sorted:
        if len(picked) >= 16:
            if len(backups) < 8:
                backups.append(x)
            continue
        if n(x['player']) in used_players: continue
        if used_games[x['game']] >= 2: continue
        if (x['team'], x['side']) in used_ts: continue
        picked.append(x)
        used_players.add(n(x['player']))
        used_games[x['game']] += 1
        used_ts.add((x['team'], x['side']))
    source = f'later_plus_early_fill ({len([x for x in picked if x["later"]])} later, {len([x for x in picked if not x["later"]])} early)'

if len(picked) < 16:
    # relax decimal floor to 1.50 as clearly marked fillers
    need = 16 - len(picked)
    used_players = {n(x['player']) for x in picked}
    used_games = collections.Counter(x['game'] for x in picked)
    used_ts = {(x['team'], x['side']) for x in picked}
    fillers = []
    rest = sorted([x for x in later_pool + [c for c in cands if not c['later']]
                   if 1.50 <= x['dabble_decimal'] < 1.6],
                  key=lambda x: (-int(x['later']), -x['fair_p']))
    for x in rest:
        if len(fillers) >= need: break
        if n(x['player']) in used_players: continue
        if used_games[x['game']] >= 2: continue
        if (x['team'], x['side']) in used_ts: continue
        x = dict(x)
        x['filler'] = True
        x['filler_reason'] = f"public board decimal {x['dabble_decimal']} is under the 1.6 floor used this morning"
        fillers.append(x)
        used_players.add(n(x['player']))
        used_games[x['game']] += 1
        used_ts.add((x['team'], x['side']))
    picked.extend(fillers)
    source += f'; {len(fillers)} decimal-floor fillers'

# Top 3 backups from remaining later-first high fair_p not picked
picked_keys = {(n(x['player']), x['stat'], x['line'], x['side']) for x in picked}
used_players = {n(x['player']) for x in picked}
used_games = collections.Counter(x['game'] for x in picked)
used_ts = {(x['team'], x['side']) for x in picked}
backup_final = []
for x in sorted(cands, key=lambda x: (-int(x['later']), -x['fair_p'])):
    if (n(x['player']), x['stat'], x['line'], x['side']) in picked_keys:
        continue
    if x['dabble_decimal'] < 1.6:
        continue
    if n(x['player']) in used_players:
        continue
    # backups may share a game if a primary falls off, but prefer legal swaps
    backup_final.append(x)
    if len(backup_final) >= 3:
        break

picked = sorted(picked, key=lambda x: (x['start_utc'], x['game'], -x['fair_p']))
print('SELECTED', len(picked), 'source', source)
for x in picked:
    flag = ' FILLER' if x.get('filler') else ''
    print(f"  {x['start_pt']:12} {x['league']} {x['player']:22} {x['side']:4} {x['line']} {x['stat']:18} fair={x['fair_p']:.1%} dec={x['dabble_decimal']} {x['team']}{flag}")
print('BACKUPS')
for x in backup_final:
    print(f"  {x['start_pt']:12} {x['player']:22} {x['side']:4} {x['line']} {x['stat']:18} fair={x['fair_p']:.1%} dec={x['dabble_decimal']} {x['team']}")

json.dump(dict(
    selected=picked, backups=backup_final, source=source,
    n_selected=len(picked), n_cands=len(cands),
    built_at=now.isoformat(), board_fetched_at=board['fetched_at'],
    quote_freshness=quote_freshness,
), open(OUT / 'selection.json', 'w'), indent=1)
