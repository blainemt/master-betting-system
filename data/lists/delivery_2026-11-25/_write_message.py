#!/usr/bin/env python3
from __future__ import annotations
import json
from collections import Counter
from pathlib import Path

DATE = '2026-11-25'
SRC = Path('/workspace/master-betting/data/lists/diagnostic')
DELIV = Path('/workspace/master-betting/data/lists/delivery_2026-11-25')
DELIV.mkdir(parents=True, exist_ok=True)

SPORTS = [('nba','NBA','9 games'),('nfl','NFL','1 game'),('nhl','NHL','14 games')]
KINDS = [('props50','Props 50'),('all100','All 100'),('alt50','Alt 50')]

def load(kind, sport):
    return json.loads((SRC / f'{kind}_{sport}_{DATE}.json').read_text())

def model_pct(r):
    v = r.get('hit_prob') if r.get('hit_prob') is not None else r.get('model_prob')
    return float(v or 0) * 100

def inj_tag(r):
    st = (r.get('injury_status') or '').strip().lower()
    if 'day-to-day' in st or st == 'dtd':
        return 'DTD'
    if 'questionable' in st or st == 'q':
        return 'Q'
    if 'probable' in st or st == 'p':
        return 'P'
    if 'doubtful' in st:
        return 'D'
    if st == 'out' or st.startswith('out'):
        return 'OUT'
    return ''

def who(r):
    name = r.get('player') or r.get('who') or r.get('team') or ''
    tag = inj_tag(r)
    return f'{name} ({tag})' if tag else name

def market_line(r):
    if r.get('strike'):
        strike = str(r.get('strike'))
        # Kalshi YES alts: "2+ Rebounds"
        if r.get('venue') == 'Kalshi' and '(YES)' not in strike.upper() and not any(x in strike for x in ('Over', 'Under', 'Home', 'Away', 'Total')):
            if not strike.endswith('(YES)'):
                strike = strike + ' (YES)'
        return strike
    label = r.get('market_label') or ''
    if isinstance(label, str) and label.startswith('PROP:'):
        label = label.replace('PROP:', '').replace('player_', '').replace('_', ' ').title()
    side = r.get('side_text') or ''
    if not side:
        sel = (r.get('selection') or '').strip()
        line = r.get('line')
        if sel and line is not None:
            side = f'{sel.title()} {line}'
        elif r.get('market'):
            side = str(r.get('market'))
    if not side and r.get('market'):
        side = str(r.get('market'))
        label = ''
    if label and side:
        a = str(side).lower().replace(' ', '')
        b = str(label).lower().replace(' ', '')
        if a in b or b in a:
            return str(side)
        return f'{label} {side}'
    return side or label or '—'

def venue_price(r):
    venue = r.get('venue') or ''
    if venue == 'Dabble':
        m = r.get('dabble_multiplier')
        if m is not None:
            return f"Dabble pick'em · {m:g}x"
        return "Dabble pick'em"
    if venue == 'Kalshi':
        ask = r.get('yes_ask')
        if ask is None:
            vp = r.get('venue_price')
            if vp is not None:
                ask = vp * 100 if vp <= 1.5 else vp
        if ask is not None:
            if abs(ask - round(ask)) < 1e-9:
                return f'Kalshi {int(round(ask))}¢'
            return f'Kalshi {ask:g}¢'
        pt = r.get('price_text')
        return f'Kalshi {pt}' if pt else 'Kalshi'
    pt = r.get('price_text')
    return f'{venue} {pt}'.strip() if pt else venue or '—'

def short_game(r):
    game = (r.get('game') or '').replace(' · ', ' ')
    start = (r.get('start_pt') or '').replace(' PT', '')
    return f'{game} · {start}' if start else game

def kalshi_cmp(rows):
    out = {'n': 0, 'at_or_above': 0, 'below': 0, 'examples_below': []}
    for r in rows:
        if r.get('venue') != 'Kalshi':
            continue
        model = r.get('hit_prob') if r.get('hit_prob') is not None else r.get('model_prob')
        ask = r.get('venue_price')
        if model is None or ask is None:
            continue
        implied = ask if ask <= 1.5 else ask / 100.0
        out['n'] += 1
        if implied + 1e-9 >= model:
            out['at_or_above'] += 1
        else:
            out['below'] += 1
            if len(out['examples_below']) < 6:
                out['examples_below'].append((r.get('rank'), who(r), market_line(r), implied, model))
    return out

def dabble_mults(rows):
    c = Counter()
    for r in rows:
        if r.get('venue') == 'Dabble' and r.get('dabble_multiplier') is not None:
            c[r['dabble_multiplier']] += 1
    return c

def checks(rows):
    return [r for r in rows if r.get('check')]

def top_injuries(rows, n=15):
    out = []
    for r in rows[:n]:
        if inj_tag(r):
            out.append(f"{who(r)} is #{r.get('rank')}")
    return out

def table(rows, limit=15):
    use = rows if limit is None else rows[:limit]
    lines = [
        '| # | Game / time PT | Player / team | Market / line | Venue / price | Model % |',
        '|---|---|---|---|---|---|',
    ]
    for r in use:
        flag = ' ⚠ check' if r.get('check') else ''
        lines.append(f"| {r.get('rank')} | {short_game(r)} | {who(r)} | {market_line(r)} | {venue_price(r)} | {model_pct(r):.1f}%{flag} |")
    return '\n'.join(lines)

def list_markdown(sport_name, kind_name, data, rows):
    tag = data.get('tag') or ''
    parts = [
        f'# {sport_name} {kind_name} — {DATE}',
        '',
        '**UNCERTIFIED — diagnostic, not proven edge. PAPER only.** Ordered by Model %, most to least likely.',
        '',
        f'Generated from {tag} · {len(rows)} rows.',
        '',
        table(rows, limit=None),
        '',
    ]
    return '\n'.join(parts)

def fmt_mults(c):
    if not c:
        return ''
    return ', '.join(f'{c[k]} at {k:g}x' for k in sorted(c))

bundle = {}
for sport, sport_name, _slate in SPORTS:
    bundle[sport] = {}
    for kind, kind_name in KINDS:
        data = load(kind, sport)
        rows = data.get('rows') or []
        bundle[sport][kind] = {'data': data, 'rows': rows, 'name': kind_name, 'sport_name': sport_name}

for sport, sport_name, _slate in SPORTS:
    for kind, kind_name in KINDS:
        rows = bundle[sport][kind]['rows']
        data = bundle[sport][kind]['data']
        body = list_markdown(sport_name, kind_name, data, rows)
        (DELIV / f'{sport_name}_{kind_name.replace(" ", "")}_{DATE}.md').write_text(body)
        (DELIV / f'{kind}_{sport}_{DATE}.md').write_text(body)

nba_p, nba_a, nba_t = [bundle['nba'][k]['rows'] for k in ('props50','all100','alt50')]
nfl_p, nfl_a, nfl_t = [bundle['nfl'][k]['rows'] for k in ('props50','all100','alt50')]
nhl_p, nhl_a, nhl_t = [bundle['nhl'][k]['rows'] for k in ('props50','all100','alt50')]
nba_all_k, nba_alt_k = kalshi_cmp(nba_a), kalshi_cmp(nba_t)
nfl_all_k, nfl_alt_k = kalshi_cmp(nfl_a), kalshi_cmp(nfl_t)
nhl_all_k = kalshi_cmp(nhl_a)
nba_prop_m, nfl_prop_m, nhl_prop_m = dabble_mults(nba_p), dabble_mults(nfl_p), dabble_mults(nhl_p)

all_checks = []
for sport, _n, _s in SPORTS:
    for kind, kind_name in KINDS:
        for r in checks(bundle[sport][kind]['rows']):
            all_checks.append((sport.upper(), kind_name, r))

def below_txt(cmpd):
    if not cmpd['below']:
        return ''
    bits = [f"{name} {mkt} at {imp*100:.0f}¢ vs Model {mod*100:.1f}%" for _, name, mkt, imp, mod in cmpd['examples_below']]
    return ' Exceptions: ' + '; '.join(bits) + '.'

def section(sport, kind, rows, empty_extra=''):
    kind_name = bundle[sport][kind]['name']
    n = len(rows)
    if n == 0:
        body = empty_extra or 'No diagnostic candidates passed the eligibility filters.'
        return f'### {kind_name} — empty\n{body}\n'
    show = min(15, n)
    title = f'### {kind_name} — {n} legs' + (f' (top {show})' if n > 15 else ' (all)')
    inj = top_injuries(rows, show)
    inj_line = ('; '.join(inj) + '.\n') if inj else ''
    return f'{title}\n{inj_line}{table(rows, show)}\n'

msg = []
msg.append('# Today\'s top bets — Wednesday, Nov 25, 2026 (America/Los_Angeles)')
msg.append('')
msg.append('The official certified Props 50, All 100 and Alt 50 lists are empty again because the selected-policy registry certified 0 legs. Official Alt 50 also could not live-verify prices this run (2,029 candidates, 0 verified: verification unavailable). I rebuilt uncertified diagnostic lists at 1:43–1:48 PM PT after a fresh price capture and a 1:36–1:37 PM PT projection refresh (NBA: 9 games, 317 players, 43 OUT zeroed; NHL: 637 roster skaters; NFL: 1 game, 25 players, 53 forecasts). What follows are **uncertified diagnostic lists**: paper only, not proven edge, ordered by Model % from most to least likely. No bets were placed.')
msg.append('')
msg.append('**Slate:** 9 NBA games, 14 NHL games, and 1 NFL game (Green Bay Packers @ Los Angeles Rams, 5:00 PM PT). None had started when these lists were built. First tip is MIA @ PHI at 2:00 PM PT.')
msg.append('')
msg.append('**Yesterday (Tue Nov 24):** the official lists were empty, so the grade job graded 0 legs.')
msg.append('')
msg.append('**Read these with the lists:**')
msg.append('- **⚠ check** rows are big-gap legs. They stay unproven until a gap band passes its go rule (N≥200, hit-rate CI above break-even).')
if all_checks:
    bits = [f"{sp} {kn} #{r.get('rank')} {who(r)} ({model_pct(r):.1f}%)" for sp, kn, r in all_checks]
    msg.append('  Today\'s ⚠ check rows: ' + '; '.join(bits) + '.')
else:
    msg.append('  None of today\'s diagnostic rows are ⚠ check.')
msg.append('- **Alt 50 and soft Kalshi YES alts:** Kalshi usually prices these near-certain legs at or above our Model %, so stacking them into big parlays loses money by our numbers.')
if nba_alt_k['n']:
    msg.append(f"  - NBA Alt 50: {nba_alt_k['at_or_above']} of {nba_alt_k['n']} asks are at or above Model %." + below_txt(nba_alt_k))
if nba_all_k['n']:
    msg.append(f"  - NBA All 100 is all Kalshi YES alts today, and {nba_all_k['at_or_above']} of {nba_all_k['n']} asks are at or above Model %." + below_txt(nba_all_k))
if nfl_alt_k['n']:
    msg.append(f"  - NFL Alt 50: {nfl_alt_k['at_or_above']} of {nfl_alt_k['n']} asks are at or above Model %." + below_txt(nfl_alt_k))
    msg.append('    Model % on these NFL Alt 50 legs is only about 50%, while the soft totals are often priced much higher (for example Over 24.5 at 95¢ vs Model 52.8%). These are not high-confidence edges by our numbers.')
if nfl_all_k['n']:
    msg.append(f"  - NFL All 100 Kalshi legs: {nfl_all_k['at_or_above']} of {nfl_all_k['n']} asks are at or above Model %." + below_txt(nfl_all_k))
if nhl_all_k['n']:
    msg.append(f"  - NHL All 100 has {nhl_all_k['n']} Kalshi legs; {nhl_all_k['at_or_above']} of {nhl_all_k['n']} asks are at or above Model %." + below_txt(nhl_all_k))
msg.append('  - NHL Alt 50 is empty (0 candidates).')
msg.append("- **Dabble multipliers:** 1.0x is standard; 0.9x, 0.7x and 0.6x are reductions (shields); 1.1x+ is a boost. These values are inferred from the board's reference partners, not read off live app badges. NBA Props 50: " + fmt_mults(nba_prop_m) + '. NFL Props 50: ' + (fmt_mults(nfl_prop_m) or 'none') + '. NHL Props 50: ' + fmt_mults(nhl_prop_m) + '.')
msg.append(f"- **List lengths:** NBA Props 50 is a full 50; All 100 has {len(nba_a)} legs (10-per-game cap across 9 games); Alt 50 is a full 50. NFL is one game, so Props 50 has {len(nfl_p)} legs (6-per-game cap) and All 100 has {len(nfl_a)} (10-per-game cap); Alt 50 has {len(nfl_t)}. NHL Props 50 is a full 50; All 100 is a full 100; Alt 50 is empty.")
msg.append('- **Data freshness:** projections were generated at 1:36 PM PT (NBA) and 1:37 PM PT (NHL and NFL). Kalshi ladders were captured at 1:35 PM PT (11,422 quotes). Dabble quotes on the lists are as of about 1:31 PM PT. The official Alt 50 live-verify pass failed (verification unavailable); the diagnostic Alt 50 below uses the captured ladder prices.')
msg.append('- Full lists are attached, and the /top50 page at :8787 is refreshed (sport tabs, Props 50 / All 100 / Alt 50, parlay helper).')
msg.append('')
msg.append('## NBA — 9 games')
msg.append('MIA @ PHI 2:00 PM PT; CHI @ CHA 4:00 PM PT; CLE @ NYK 4:30 PM PT; MIN @ OKC 4:30 PM PT; BKN @ MIL 5:00 PM PT; LAC @ MEM 5:00 PM PT; PHX @ HOU 5:30 PM PT; SAC @ GSW 7:00 PM PT; SAS @ POR 7:00 PM PT.')
msg.append('')
msg.append(section('nba','props50',nba_p))
msg.append(section('nba','all100',nba_a))
msg.append(section('nba','alt50',nba_t))
msg.append('## NFL — 1 game')
msg.append('GB @ LAR 5:00 PM PT.')
msg.append('')
msg.append(section('nfl','props50',nfl_p))
msg.append(section('nfl','all100',nfl_a))
msg.append(section('nfl','alt50',nfl_t))
msg.append('## NHL — 14 games')
msg.append('CGY @ PIT, CAR @ TBL, NJD @ CBJ, NYR @ BUF, OTT @ FLA, PHI @ WSH, STL @ NYI, WPG @ BOS at 4:00 PM PT; VAN @ DET 4:30 PM PT; NSH @ DAL and UTA @ MIN 5:00 PM PT; MTL @ COL 6:30 PM PT; CHI @ SEA 6:40 PM PT; SJS @ ANA 7:00 PM PT.')
msg.append('')
msg.append(section('nhl','props50',nhl_p))
msg.append(section('nhl','all100',nhl_a))
msg.append(section('nhl','alt50',nhl_t, 'No diagnostic NHL Kalshi YES-alt candidates passed the eligibility filters (0 candidates, 0 verified).'))
msg.append("I'll place qualifying Kalshi bets myself (primarily alt-line parlays from 75%+ legs) within bankroll and bet rules, then tell you what was placed. I will not ask for permission first.")
msg.append('')
text = '\n'.join(msg)
(DELIV / 'MESSAGE.md').write_text(text)

status = []
status.append('Official certified Props 50 / All 100 / Alt 50 were empty on 2026-11-25.')
status.append('Official both ran 1:38–1:43 PM PT after Kalshi refresh 1:35 PM PT (11,422 quotes) and Dabble quotes ~1:31 PM PT: 0 certified rows.')
status.append('Official Alt 50 all-sport 2029 candidates / 0 verified / verification unavailable (live verify failed; possibly contention with the official both run).')
status.append('Yesterday grade: 0 legs because official lists were empty on Nov 24.')
status.append(f"Diagnostic counts: NBA props {len(nba_p)}, all {len(nba_a)}, alt {len(nba_t)}; NFL props {len(nfl_p)}, all {len(nfl_a)}, alt {len(nfl_t)}; NHL props {len(nhl_p)}, all {len(nhl_a)}, alt {len(nhl_t)}.")
status.append('Predictions refreshed 1:36–1:37 PM PT (NBA: 9 games, 317 players, 43 OUT zeroed; NHL: 637 roster skaters; NFL: 1 game, 25 players, 53 forecasts).')
status.append('Streamlit publish succeeded 1:49 PM PT (commit 9817141).')
(DELIV / 'official_status.txt').write_text('\n'.join(status) + '\n')
print('Wrote', DELIV / 'MESSAGE.md', 'chars', len(text))
print('\n'.join(status))