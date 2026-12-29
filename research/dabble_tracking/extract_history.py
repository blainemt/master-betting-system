"""One-shot reconstruction of every Dabble slip delivered to Blaine (Oct 21 - Nov 2, 2026).

Reads the saved slip artifacts (read-only) and writes one manifest per slip to
research/dabble_tracking/slips/<slip_id>.json.  grade_dabble.py grades them.
New slips: write a manifest with the same schema (or use `grade_dabble.py add`).
"""
import json, re, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from common import norm_market, side_of

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = pathlib.Path(__file__).resolve().parent / 'slips'

def md_tables(path, start_marker=None, end_marker=None):
    """Yield (section_title, header, rows) for each markdown table in file."""
    text = (ROOT / path).read_text()
    title, header, rows, out = None, None, [], []
    for line in text.splitlines():
        if line.startswith('#'):
            if header: out.append((title, header, rows)); header, rows = None, []
            title = line.strip('# ').strip()
            continue
        if line.startswith('|'):
            cells = [c.strip() for c in line.strip().strip('|').split('|')]
            if header is None: header = cells; continue
            if set(''.join(cells)) <= set('-:| '): continue
            rows.append(dict(zip(header, cells)))
        else:
            if header: out.append((title, header, rows)); header, rows = None, []
    if header: out.append((title, header, rows))
    return out

PICK_RE = re.compile(r'\b(More|Less)\s+([0-9.]+)\s+(.+?)(\*\*.*)?$', re.I)

def parse_pick(pick, stat=None, line=None):
    pick = re.sub(r'\*\*.*?\*\*', '', pick).strip()
    if stat is not None:  # separate columns
        return side_of(pick), float(line), norm_market(stat)
    m = PICK_RE.search(pick)
    if not m: raise ValueError(pick)
    return side_of(m.group(1)), float(m.group(2)), norm_market(m.group(3))

def leg_from_row(r, league=None):
    player_cell = r.get('Player') or r.get('Player (Team)')
    team = r.get('Team')
    m = re.match(r'(.+?)\s*\(([A-Z]{2,4})\)$', player_cell or '')
    if m: player_cell, team = m.group(1), m.group(2)
    pick = r.get('Pick')
    player = player_cell
    if 'Stat' in r:
        side, line, market = parse_pick(pick, r['Stat'], r['Line'])
    else:
        # some tables put the player inside the pick text ("Jamison Battle Less 1.5 threes")
        if not player_cell or player_cell == pick:
            mm = re.match(r'(.+?)\s+(More|Less)\s', re.sub(r'\*\*.*?\*\*', '', pick))
            player = mm.group(1).strip()
        side, line, market = parse_pick(pick)
    lg = league or (r.get('Sport') or '').lower() or None
    tap = r.get('Tap') or r.get('Alt?') or r.get('Alt') or r.get('Tap price note') or ''
    mp = r.get('Model %') or r.get('Model') or r.get('Market % (no-vig)') or ''
    try: mp = float(mp.strip('%~ ').replace('(guess)', ''))/100
    except ValueError: mp = None
    return {'player': player.strip(), 'team': team, 'league': lg, 'market': market, 'line': line,
            'side': side, 'game': (r.get('Game') or '').strip(), 'model_p': mp, 'tap': tap.strip() or None}

def is_backup(r, idx, n_main):
    k = (r.get('#') or '').lower()
    return 'backup' in k or k.startswith('b') or idx >= n_main

def from_md(path, table_index, slip_id, date, n_main=16, league=None, title=None, note='', placed='delivered'):
    tabs = md_tables(path)
    t, hdr, rows = tabs[table_index]
    legs, backups = [], []
    for i, r in enumerate(rows):
        (backups if is_backup(r, i, n_main) else legs).append(leg_from_row(r, league))
    return {'slip_id': slip_id, 'date': date, 'source': f'{path}#table{table_index}', 'title': title or t,
            'mode': 'hedge', 'size': len(legs), 'legs': legs, 'backups': backups, 'note': note, 'placed_status': placed}

def from_rows(rows, slip_id, date, source, title, note='', placed='delivered', n=None):
    legs = []
    for r in rows[:n] if n else rows:
        legs.append({'player': r['player'], 'team': r.get('team'), 'league': r['league'],
                     'market': norm_market(r['market']), 'line': float(r['line']), 'side': side_of(r['selection']),
                     'game': r.get('game') or '', 'event_id': r.get('event_id') or r.get('event'),
                     'model_p': r.get('model_prob') or r.get('p') or r.get('honest_prob'), 'tap': r.get('mult')})
    return {'slip_id': slip_id, 'date': date, 'source': source, 'title': title, 'mode': 'hedge', 'size': len(legs),
            'legs': legs, 'backups': [], 'note': note, 'placed_status': placed}

def main():
    OUT.mkdir(exist_ok=True)
    slips = []
    # Oct 21: Blaine's three real Dabble entries (recorded in data/real_entries.jsonl)
    for i, l in enumerate(open(ROOT / 'data/real_entries.jsonl')):
        e = json.loads(l)
        if e.get('tag') != 'real:dabble': continue
        s = from_rows(e['legs'], f'2026-10-21_entry{len(slips)+1}', '2026-10-21', 'data/real_entries.jsonl',
                      f"Real Dabble entry {e['multiplier']}x hedge ${e['stake']}", placed='placed_recorded',
                      note='pre-window (before Oct 25); some legs flagged moved_line, so the line Blaine got may differ')
        s.update(stake=e['stake'], multiplier=e['multiplier'], potential=e['potential'], placed_at=e['placed_at'])
        slips.append(s)
    # Oct 28: Blaine-reported 16-pick hedge ($1.50 -> $3000)
    d = json.load(open(ROOT / 'research/loop_runs/unders_less_wave24_2026-10-28/DABBLE_LESS_SLIP_SCORE.json'))
    s = from_rows(d['legs'], '2026-10-28_less16', '2026-10-28', 'research/loop_runs/unders_less_wave24_2026-10-28/DABBLE_LESS_SLIP_SCORE.json',
                  'Blaine-reported 16-pick Hedge (15 Less, 1 More)', placed='placed_reported')
    s.update(stake=1.5, potential=3000); slips.append(s)
    # Oct 29: slip 1 (= first 14 of Best20 v1, as played per postmortem) and slip 2 (top20 v2)
    b1 = json.load(open(ROOT / 'data/lists/best20_2026-10-29.json'))['rows']
    slips.append(from_rows(b1, '2026-10-29_slip1', '2026-10-29', 'data/lists/best20_2026-10-29.json', 'Oct 29 slip 1 (Best20 v1)',
                           n=14, note='postmortem (research/postmortems/final_2026-10-29.md) says played slip 1 = first 14 rows of Best20 v1'))
    b2 = json.load(open(ROOT / 'data/lists/dabble_top20_v2_2026-10-29.json'))['rows']
    s = from_rows(b2, '2026-10-29_slip2', '2026-10-29', 'data/lists/dabble_top20_v2_2026-10-29.json', 'Oct 29 slip 2 (20 ranked candidates; submitted subset unknown)',
                  note='Postmortem grades all 20 as played, but Dabble maximum is 16. No exact submitted subset survives; do not invent one. Board-check text predates the final JSON revision.')
    for r in s['legs']:
        if r['player'] == 'Dejounte Murray':
            # Exact-name injury group in the final event summary establishes
            # his team, but Day-To-Day does NOT prove he was a DNP.
            r['team'] = 'NO'
    s.update(reconstruction='submitted_subset_unknown_20_candidates', cohort='ambiguous_delivery'); slips.append(s)
    o30 = 'research/live_snipe/oct30/'
    slips.append(from_md(o30 + 'SLIPS_2026-10-30_final.md', 3, '2026-10-30_slip1', '2026-10-30'))
    slips.append(from_md(o30 + 'SLIPS_2026-10-30_final.md', 4, '2026-10-30_slip2', '2026-10-30'))
    slips.append(from_md(o30 + 'DABBLE_SLIP3_2026-10-30.md', 0, '2026-10-30_slip3', '2026-10-30', league='nba'))
    slips.append(from_md(o30 + 'DABBLE_7K_2026-10-30.md', 0, '2026-10-30_7k', '2026-10-30', league='nba'))
    slips.append(from_md(o30 + 'DABBLE_3K_2026-10-30.md', 0, '2026-10-30_3k15', '2026-10-30', n_main=15, league='nba'))
    slips.append(from_md(o30 + 'DABBLE_3K16_2026-10-30.md', 0, '2026-10-30_3k16', '2026-10-30', league='nba'))
    k = from_md(o30 + 'DABBLE_KAHUNA_2026-10-30.md', 0, '2026-10-30_kahuna', '2026-10-30', league='nba', placed='placed_confirmed_in_chat_notes')
    k['note'] = "DABBLE_LAST2 notes 'Blaine's placed Kahuna'"; slips.append(k)
    slips.append(from_md(o30 + 'DABBLE_KAHUNA_2026-10-30.md', 1, '2026-10-30_kahuna_variant', '2026-10-30', league='nba',
                         note='variant offered alongside Kahuna; unclear whether also placed'))
    slips.append(from_md(o30 + 'DABBLE_LAST2_2026-10-30.md', 0, '2026-10-30_last2', '2026-10-30', league='nba'))
    # Preserve both delivered morning drafts. They differ from the final slips;
    # their status is archival revision, not an extra asserted placement.
    for idx, (title, _, rows) in enumerate(md_tables(o30 + 'SLIPS_2026-10-30.md')):
        if title.startswith('Dabble 1') or title.startswith('Dabble 2'):
            num = 1 if title.startswith('Dabble 1') else 2
            s = from_md(o30 + 'SLIPS_2026-10-30.md', idx, f'2026-10-30_slip{num}_morning', '2026-10-30')
            s.update(cohort='archived_revision', reconstruction='exact_draft_top16', note='Delivered morning version; replaced by the 2:14 PM final. Graded separately without asserting an additional placement.')
            slips.append(s)
    # Oct 31
    o31 = json.load(open(ROOT / 'research/live_snipe/oct31/dabble16/slip.json'))
    for r in o31['legs']: r['selection'] = r['side']; r['market'] = r['stat']
    slips.append(from_rows(o31['legs'], '2026-10-31_d16', '2026-10-31', 'research/live_snipe/oct31/dabble16/slip.json',
                           'Oct 31 16-pick Hedge (shielded Less)', note='file verdict said skip / lottery-ticket stake'))
    # Nov 1
    slips.append(from_md('data/lists/dabble_props16_2026-11-01.md', 0, '2026-11-01_props16', '2026-11-01'))
    slips.append(from_md('data/lists/dabble_td16_2026-11-01.md', 0, '2026-11-01_td_safe', '2026-11-01', league='nfl'))
    slips.append(from_md('data/lists/dabble_td16_2026-11-01.md', 1, '2026-11-01_td_scorer', '2026-11-01', league='nfl'))
    # Nov 2
    t = json.load(open(ROOT / 'research/codex_review_2026-11-02/today_slips.json'))
    slips.append(from_rows(t['dabble_selected'], '2026-11-02_d16', '2026-11-02', 'research/codex_review_2026-11-02/today_slips.json#dabble_selected',
                           'Nov 2 16-pick Hedge (codex review build)', note='built 2:33 PM PT; final chat version not saved separately, assumed identical'))
    # The 1Q document delivers 18 individual picks, but specifies no ticket
    # grouping. Keep every pick, and never pretend that they formed one entry.
    q = json.load(open(ROOT / 'data/nba_1q/grades_2026-10-30.json'))
    qlegs = [dict(player=r['player'], team=None, league='nba', market=r['stat'],
                  line=r['line'], side=side_of(r['side']), period='1q', game='',
                  model_p=None, tap=None) for r in q['rows']]
    slips.append(dict(slip_id='2026-10-30_1q_candidates', date='2026-10-30',
                      source=o30+'DABBLE_1Q_2026-10-30.md', title='18 ad-hoc 1Q picks (ticket groupings unavailable)',
                      mode='unknown', size=len(qlegs), legs=qlegs, backups=[],
                      cohort='ungrouped_candidates', reconstruction='ticket_groupings_unknown',
                      note='Terrence Shannon explicitly skipped; no ticket is inferred from the two points/rebounds tables or preliminary late picks.',
                      placed_status='delivered_individual_picks'))
    original_path = 'data/lists/dabble_top20_2026-10-29.md'
    original_rows = md_tables(original_path)[0][2]
    original_legs = []
    for r in original_rows:
        side, line = r['Pick'].split()
        original_legs.append(dict(player=r['Player'], team=None, league=r['Sport'].lower(),
                                  market=norm_market(r['Stat']), line=float(line), side=side_of(side),
                                  game=r['Game · start'].split()[0], model_p=float(r['Model %'])/100, tap=None))
    slips.append(dict(slip_id='2026-10-29_initial_top20', date='2026-10-29', source=original_path,
                      title='Oct 29 original top20 candidate list', mode='unknown', size=20,
                      legs=original_legs, backups=[], cohort='ungrouped_candidates',
                      reconstruction='ranked_pool_not_ticket', placed_status='delivered_ranked_pool',
                      note='20 candidates, not a valid 20-pick Dabble ticket; distinct from played Best20 v1 first14.'))
    for s in slips:
        if s['date'] < '2026-10-25':
            s['cohort'] = 'pre_window'
        if s['slip_id'] == '2026-11-01_td_safe':
            s['note'] = 'Legacy Less-TD version was delivered before the current More-only TD rule; retained for honest history.'
        if s['slip_id'] == '2026-10-30_kahuna_variant':
            s['cohort'] = 'offered_variant'
        if s['slip_id'] == '2026-11-02_d16':
            s['backups'] = [dict(player=r['player'], team=r['team'], league=r['league'],
                                market=norm_market(r['market']), line=r['line'], side=side_of(r['selection']),
                                event_id=r['event_id'], game=r['game'], model_p=r['p'], tap=None)
                            for r in t['dabble_backups']]
        s['placed_status'] = s.get('placed_status', 'delivered')
        if s['placed_status'] == 'delivered':
            s['placed_status'] = 'placed_per_user_every_delivery'
    for s in slips:
        (OUT / f"{s['slip_id']}.json").write_text(json.dumps(s, indent=1))
        print(s['slip_id'], s['size'], len(s['backups']))

if __name__ == '__main__':
    main()
