"""Presentation analytics and cached closing-line evidence."""
import json
from pathlib import Path
import math
import random
from statistics import NormalDist
from datetime import datetime
from zoneinfo import ZoneInfo
from html import escape
from collections import defaultdict
from joint_dependence import factor_exposure, game_key


EVIDENCE_PATH = Path(__file__).parent / 'data/iteration/odds_hist_report.json'
PAPER_STATUS = 'paper / unproven vs closing lines'
_evidence_cache = {}


def evidence_revision():
    paths = (Path(EVIDENCE_PATH), Path(EVIDENCE_PATH).with_suffix('.md'))
    return tuple((str(p), p.stat().st_mtime_ns, p.stat().st_size) if p.exists() else (str(p), None) for p in paths)


def closing_evidence():
    revision = evidence_revision()
    if revision in _evidence_cache:
        return _evidence_cache[revision]
    try:
        report = json.loads(Path(EVIDENCE_PATH).read_text())
    except (OSError, ValueError):
        report = None
    # The markdown games column counts raw prop_lines events, absent from JSON.
    games = {}
    try:
        for line in Path(EVIDENCE_PATH).with_suffix('.md').read_text().splitlines():
            cells = [c.strip() for c in line.split('|')]
            if len(cells) > 4 and cells[1] in ('nba', 'nfl', 'nhl'):
                games[(cells[1], cells[2])] = int(cells[3])
    except (OSError, ValueError):
        pass
    rows = []
    for sport, data in (report or {}).get('sports', {}).items():
        for market, m in data.get('markets', {}).items():
            paper = m.get('post_selection_temporal', {}).get('paper', {})
            be = paper.get('break_even')
            ci = paper.get('wilson95')
            test = next((t for t in data.get('tests', []) if t.get('market') == market and t.get('name') == 'production family vs closing market'), None)
            rows.append(dict(sport=sport, market=market, games=games.get((sport, market), m.get('market', {}).get('games')), market_brier=m.get('market', {}).get('brier'), model_brier=m.get('model', {}).get('brier'), paper_roi=paper.get('roi'), paper_roi_ci95_approx=[v/be-1 for v in ci] if ci and be else None, edge5_roi=m.get('post_selection_temporal', {}).get('edge5', {}).get('roi'), fdr_pass=test.get('bh_pass_05', False) if test else None))
    fdr = (report or {}).get('fdr', {})
    passed, total = len(fdr.get('winners', [])), fdr.get('tests', 0)
    banner = (f'Models do not beat closing lines in any tested sport-market ({passed} of {total} FDR tests passed). Current picks are {PAPER_STATUS}.' if report else f'Evidence status unknown: no closing-line report found. Current picks are {PAPER_STATUS}.')
    result = dict(available=report is not None, status=PAPER_STATUS, banner=banner, fdr_passed=passed, fdr_tests=total, markets=rows, caveat=(report or {}).get('caveat', ''), untestable={sport: data.get('untestable', []) for sport, data in (report or {}).get('sports', {}).items()})
    _evidence_cache.clear()
    _evidence_cache[revision] = result
    return result


def leg_evidence(leg):
    market = (leg.get('market') or '').removeprefix('PROP:')
    row = next((r for r in closing_evidence()['markets'] if r['sport'] == str(leg.get('league', '')).lower() and r['market'] == market), None)
    text = PAPER_STATUS
    if row is None:
        return text + ' · not tested vs closing lines'
    model, market = row['model_brier'], row['market_brier']
    if model is not None and market is not None and model > market:
        text += f' · edge not demonstrated (model Brier {model:.4f} vs market {market:.4f})'
    return text


def render_evidence():
    e = closing_evidence()
    out = '<div class="evidence-banner" role="status"><strong>Evidence status</strong>: ' + escape(e['banner']) + '</div>'
    out += '<details class="card evidence-panel"><summary>Evidence status</summary>'
    rows = []
    for r in e['markets']:
        mb, ours = r['market_brier'], r['model_brier']
        better = 'unknown' if mb is None or ours is None else ('market better' if mb < ours else 'our model better' if ours < mb else 'tied')
        ci = r['paper_roi_ci95_approx']
        rows.append([r['sport'], r['market'], r['games'], f'{mb:.4f}' if mb is not None else 'n/a', (f'{ours:.4f}' if ours is not None else 'n/a') + ' · ' + better, pct(r['paper_roi']) + (' (95% CI approx ' + pct(ci[0]) + ' to ' + pct(ci[1]) + ')' if ci else ' (95% CI unavailable)'), pct(r['edge5_roi']), 'yes' if r['fdr_pass'] else 'no' if r['fdr_pass'] is not None else 'not tested'])
    out += table(['Sport', 'Market', 'Games', 'Market Brier', 'Our Brier (lower is better)', 'OOS paper ROI', 'OOS edge >=5pp ROI (unproven)', 'Production family vs closing market FDR pass'], rows)
    out += '<p>' + escape(e['caveat']) + '</p><p>ROI confidence intervals use Wilson hit-rate bounds / break-even − 1; approximate and optimistic with correlated bets.</p><ul>'
    out += ''.join('<li>' + escape(sport + ': ' + str(clue)) + '</li>' for sport, clues in e['untestable'].items() for clue in clues)
    return out + '</ul></details>'


def pt(value):
    if not value:
        return 'missing'
    try:
        stamp = datetime.fromisoformat(value.replace('Z', '+00:00'))
        if stamp.tzinfo is None:
            return 'missing timezone'
        return stamp.astimezone(ZoneInfo('America/Los_Angeles')).strftime('%Y-%m-%d %I:%M %p PT')
    except (ValueError, TypeError):
        return 'missing'


def probability(leg):
    if leg.get('degenerate') or leg.get('model_degenerate'):
        return None
    if leg.get('p_model') is None and leg.get('p_market') is None:
        return None
    p = leg.get('p')
    return p if isinstance(p, (float, int)) and math.isfinite(p) and 0 <= p <= 1 else None


def identity(l):
    return tuple(l.get(k) for k in ('event_id', 'player', 'market', 'selection', 'line'))


def evaluate(leg, stake=5):
    l = {k:v for k,v in leg.items() if k != 'book_prices'}
    p = probability(l)
    decimal = l.get('offered_decimal')
    be = l.get('break_even')
    if l.get('venue', l.get('book')) == 'Dabble':
        # Equal-probability independent payout-equivalent contribution, not a single wager.
        decimal = 1 / be if be and l.get('dabble_standard') else None
    elif decimal is None:
        price = l.get('price_american')
        decimal = l.get('decimal') or (1 + (price / 100 if price > 0 else 100 / -price) if price else None)
    ev = p * decimal - 1 if p is not None and decimal else None
    l['evidence_status'] = leg_evidence(l)
    l.update(market_only=l.get('p_model') is None, probability=p, ev_per_dollar=ev, ev_stake=ev * stake if ev is not None else None,
             payout_contribution=decimal, quote_time_pt=pt(l.get('fetched_at')))
    good,bad,failure=reasons(l)
    l.update(reasons_for=good,reasons_against=bad,failure_risk=failure)
    return l


def rankings(legs, stake=5, top=10, include_market_only=False):
    rows = [evaluate(l, stake) for l in legs]
    eligible = [l for l in rows if l['probability'] is not None and not l.get('excluded_reason') and l.get('playable') and not l.get('started') and (include_market_only or l.get('p_model') is not None)]
    likely = sorted(eligible, key=lambda l: l['probability'], reverse=True)[:top]
    value = sorted([l for l in eligible if l['ev_per_dollar'] is not None and l.get('playable') and not l.get('started')],
                   key=lambda l: l['ev_per_dollar'], reverse=True)[:top]
    both = {identity(l) for l in likely} & {identity(l) for l in value}
    for l in rows:
        l['in_both'] = identity(l) in both
    return dict(evidence=closing_evidence(), most_likely=likely, best_value=value, unsupported=[l for l in rows if l['probability'] is None])


def reasons(l):
    good, bad = [], []
    pm, pn = probability(l), l.get('p_market')
    if pn is not None:
        (good if pn >= .5 else bad).append(f'No-vig market probability {pn:.1%}')
    if pm is not None:
        (good if pm >= .5 else bad).append(f'Model % {pm:.1%}')
    else:
        bad.append('Model % missing')
    gap = l.get('projection_margin')
    if gap is not None:
        aligned = gap * (-1 if l.get('selection') == 'under' else 1)
        (good if aligned > 0 else bad).append(f'Projection minus line {gap:+.2f}')
    if pm is not None and pn is not None and abs(pm - pn) > .1:
        bad.insert(0, f'Model and market differ by {abs(pm-pn):.1%}')
    n = l.get('sample_size')
    if n is None:
        bad.append('History sample size missing')
    elif n < 20:
        bad.insert(0, f'Low history sample: {n} observations')
    else:
        good.append(f'History sample: {n} observations')
    status = str(l.get('injury_status') or '').strip()
    if status.lower() in ('not listed', 'active', 'available', 'healthy', 'none', ''):
        if l.get('injury_checked'):
            good.append('Not on injury report')
        else:
            bad.append('Injury status missing')
    elif status.lower() in ('questionable', 'doubtful', 'out', 'probable', 'gtd', 'day-to-day', 'day to day', 'injured', 'game time decision'):
        bad.insert(0, 'Recorded injury status: ' + status)
    else:
        bad.append('Unrecognized injury status: ' + status)
    for key in ('angles', 'signals', 'movement', 'consensus', 'minutes_trend'):
        value = l.get(key)
        if value not in (None, '', [], {}):
            good.append(key.replace('_', ' ').title() + ': ' + str(value))
    if l.get('agree_books') is not None:
        good.append(f"Consensus: {l['agree_books']} of {l.get('n_books', 0)} reference books support selected side")
    if l.get('unstable_role'):
        bad.insert(0, 'Pipeline flags unstable role')
    if l.get('n_books') is not None:
        (good if l['n_books'] >= 2 else bad).append(f"Paired reference books: {l['n_books']}")
    for flag in l.get('flags', []):
        (good if str(flag) == 'soft line' else bad).append(str(flag))
    if str(l.get('league', '')).lower() == 'nba' and l.get('player'):
        try:
            from models.nba_situ.live import notes
            sel = str(l.get('selection', '')).lower()
            for text, favours in notes(l['player']):
                label = 'Context (not a proven edge): ' + text
                (good if favours is None or favours == sel else bad).append(label)
        except Exception:
            pass
    if not good:
        good.append('Supporting directional evidence missing')
    if not bad:
        bad.append('Additional risk evidence missing')
    return good, bad, bad[0]


def alternatives(main, rows, stake=5):
    m = evaluate(main, stake)
    out = []
    seen = set()
    for row in rows:
        if row.get('line') == main.get('line') or row.get('line') in seen:
            continue
        seen.add(row.get('line'))
        l = evaluate(row, stake)
        l['single_better'] = l['ev_per_dollar'] is not None and m['ev_per_dollar'] is not None and l['ev_per_dollar'] > m['ev_per_dollar']
        l['ticket_better'] = bool(l['single_better'] or (l['probability'] is not None and m['probability'] is not None and l['probability'] > m['probability'] and l['ev_per_dollar'] is not None and l['ev_per_dollar'] >= 0))
        out.append(l)
    return out


def changes(lines, injuries, events):
    """Latest two distinct capture times per source contract / player; event scoped."""
    ids = {(e['league'], str(e['event_id'])) for e in events}
    teams = {(e['league'], str(e.get(k))) for e in events for k in ('home', 'away', 'home_abbr', 'away_abbr') if e.get(k)}
    result = {'lines': [], 'injuries': []}
    names = {str(e['event_id']): f"{e.get('away') or e.get('away_abbr') or '?'} @ {e.get('home') or e.get('home_abbr') or '?'}" for e in events}
    for rows, kind, keys in ((lines, 'lines', ('source', 'league', 'event_id', 'market', 'player', 'selection')),
                             (injuries, 'injuries', ('source', 'league', 'player', 'team'))):
        groups = defaultdict(list)
        for r in rows:
            if kind == 'lines' and (r['league'], str(r['event_id'])) not in ids:
                continue
            if kind == 'injuries' and (r['league'], str(r.get('team'))) not in teams:
                continue
            groups[tuple(r.get(k) for k in keys)].append(r)
        for group in groups.values():
            ordered = sorted(group, key=lambda r: (r['fetched_at'], r.get('id', 0)), reverse=True)
            latest = ordered[0]
            fields = ('line', 'price') if kind == 'lines' else ('status',)
            old = next((r for r in ordered[1:] if any(r.get(k) != latest.get(k) for k in fields)), None)
            if old and any(old.get(k) != latest.get(k) for k in fields):
                result[kind].append(dict(latest, old={k: old.get(k) for k in fields}, time_pt=pt(latest['fetched_at']), matchup=names.get(str(latest.get('event_id')), '')))
    result['count'] = sum(len(result[k]) for k in ('lines', 'injuries'))
    return result


def dependencies(legs):
    groups = defaultdict(list)
    for l in legs:
        game = l.get('event_id')
        if game_key(l) is None:
            continue
        game = game_key(l)
        groups[('Same game', game)].append(l)
        if l.get('team'):
            groups[('Same team', game, l['team'])].append(l)
        if l.get('selection') in ('over', 'under'):
            groups[('Shared game-script direction', game, l['selection'])].append(l)
        if l.get('team') and l.get('player'):
            groups[('Teammates sharing stat opportunities', game, l['team'], l['market'])].append(l)
    return [(key, rows) for key, rows in groups.items() if len(rows) > 1]


def sensitivity(legs, sims=4000):
    ps = [probability(l) for l in legs]
    if not ps or any(p is None for p in ps):
        return None
    normal = NormalDist()
    cuts = [normal.inv_cdf(max(1e-9, min(1-1e-9, p))) for p in ps]
    keys = [game_key(l) or ('unknown', i) for i, l in enumerate(legs)]
    games = tuple(dict.fromkeys(keys))
    result = {'independence': math.prod(ps)}
    game_indices = [games.index(key) for key in keys]
    for rho in (.1, .2, .25, .5):
        shared_scale, leg_scale = math.sqrt(rho), math.sqrt(1-rho)
        rng = random.Random(731)
        hits = 0
        for _ in range(sims):
            shared = [rng.gauss(0, 1) for game in games]
            draws = [shared_scale*shared[index] + leg_scale*rng.gauss(0, 1) for index in game_indices]
            hits += all(p == 1 or (p > 0 and draw < cut) for p, draw, cut in zip(ps, draws, cuts))
        result[str(rho)] = hits/sims
    return result


def ticket_analysis(tickets, pool, stake):
    exposure = defaultdict(lambda: {'count': 0, 'dollars': 0, 'leg': None})
    out = []
    for name, legs in tickets:
        used = {identity(l) for l in legs}
        weak = sorted(legs, key=lambda l: probability(l) if probability(l) is not None else -1)[:3]
        replacements = []
        for w in weak:
            choices = [l for l in pool if identity(l) not in used and probability(l) is not None and l.get('playable') and not l.get('excluded_reason') and not l.get('started')]
            choices.sort(key=lambda l: (l.get('event_id') != w.get('event_id'), probability(l)), reverse=True)
            replacements.append((w, choices[:2]))
        clusters = dependencies(legs)
        largest = max(clusters, key=lambda x: len(x[1]), default=None)
        script = max((x for x in clusters if x[0][0]=='Shared game-script direction'),key=lambda x:len(x[1]),default=None)
        if script and largest and len(script[1])==len(largest[1]):
            direction='Lower realized stats' if script[0][-1]=='over' else 'Higher realized stats'
            failure=direction+' across game '+str(script[1][0].get('game_label', 'selected game'))+' could defeat '+str(len(script[1]))+' '+script[0][-1]+' conditions (shared script assumption): '+'; '.join(condition(l) for l in script[1])
        else:
            failure = ('An adverse outcome in shared game '+str(largest[1][0].get('game_label', 'selected game'))+' could defeat these conditions: ' + '; '.join(condition(l) for l in largest[1])) if largest else 'No shared cluster observed; any listed leg condition failing defeats an all-hit ticket.'
        out.append(dict(name=name, legs=legs, weakest=weak, replacements=replacements, dependencies=clusters,
                        sensitivity=sensitivity(legs), failure=failure))
        for l in {identity(l): l for l in legs}.values():
            x = exposure[identity(l)]
            x.update(count=x['count']+1, dollars=x['dollars']+stake, leg=l)
    return out, [x for x in exposure.values() if x['count'] > 1]


def market_name(market):
    labels = {'ML': 'Moneyline', 'SPREAD': 'Spread', 'TOTAL': 'Total'}
    raw = (market or '').removeprefix('PROP:')
    return labels.get(raw, raw.replace('player_', '').replace('batter_', '').replace('pitcher_', 'P ').replace('_', ' ').title().replace('Points Assists', 'Points + Assists').replace('Points Rebounds Assists', 'Points + Rebounds + Assists').replace('Points Rebounds', 'Points + Rebounds').replace('Rebounds Assists', 'Rebounds + Assists'))


def dependency_text(key, rows):
    game = rows[0].get('game_label') or 'selected game'
    if key[0] == 'Same game': return f'Same game: {game} ({len(rows)} legs)'
    if key[0] == 'Same team': return f'Teammates on {key[2]} in {game}'
    if key[0] == 'Shared game-script direction': return f'Shared {key[-1]} direction in {game}'
    return f'Teammates on {key[2]} sharing {market_name(key[-1])}'


def condition(l):
    return leg_evidence(l) + " · " + f"{l.get('player') or l.get('team') or l.get('game_label', l.get('event_id'))}: {market_name(l.get('market'))} {l.get('selection')} {l.get('line') if l.get('line') is not None else ''}"


def pct(v):
    return 'unsupported' if v is None else (f'{v*100:.3g}%' if 0 < v < .001 else f'{v:.1%}')


def money(v):
    return 'missing' if v is None else f'${v:.2f}'


def table(heads, rows):
    def cell(v): return escape(str(v))
    return '<div class=tw><table class="tbl sortable"><tr>'+''.join('<th>'+cell(x)+'</th>' for x in heads)+'</tr>'+''.join('<tr>'+''.join('<td>'+cell(x)+'</td>' for x in row)+'</tr>' for row in rows)+'</table></div>'


import re as _re
_EVID = _re.compile(r'paper / unproven vs closing lines(?: · (?:not tested vs closing lines|edge not demonstrated \([^)]*\)))? · ')


def strip_evidence(text):
    """Presentation only: drop the repeated per-leg evidence prefix (shown once per card instead)."""
    return _EVID.sub('', str(text))


def evidence_note(legs):
    notes = sorted({leg_evidence(l).removeprefix(PAPER_STATUS).lstrip(' ·') for l in legs} - {''})
    return '<p class=evidence-note><span class="badge paper">PAPER</span> ' + escape(PAPER_STATUS) + ('' if not notes else ' · ' + escape('; '.join(notes))) + '</p>'


def render_rankings(data, alt_map, stake):
    from engine import blowout
    out = '<div class=picks-rankings>'
    for key, title in (('most_likely', 'Most likely to hit'), ('best_value', 'Best value at offered price')):
        out += '<article class=card><h2>'+title+'</h2>'
        out += '<div class=tw><table class="tbl sortable"><thead><tr>'+''.join('<th>'+h+'</th>' for h in ('#','Leg','Sport','Book','Line','Price','Model %','Market','EV/$1','Conf','Badges','Blowout risk'))+'</tr></thead><tbody>'
        templates = ''
        for index,l in enumerate(data[key],1):
            good, bad, failure = reasons(l)
            drawer_id = 'pick-'+key+'-'+str(index)
            badges = 'PAPER'+(' · In both' if l['in_both'] else '')+(' · market only' if l.get('market_only') else '')
            cells = [index, (l.get('player') or l.get('team') or '')+' — '+market_name(l.get('market'))+' '+str(l.get('selection','')).title(), l.get('league','missing'), l.get('venue',l.get('book')),l.get('line') if l.get('line') is not None or l.get('market')!='ML' else '—',(('+' if l.get('price_american')>0 else '')+f"{l['price_american']:g}") if isinstance(l.get('price_american'),(int,float)) else None,pct(l['probability']),pct(l.get('p_market')),money(l['ev_per_dollar']),l.get('confidence','missing'),badges,blowout.label(l)]
            out += '<tr tabindex="0" role="button" aria-label="Open pick details" data-drawer="'+drawer_id+'">'+''.join('<td>'+escape(str(v if v is not None else 'missing'))+'</td>' for v in cells)+'</tr>'
            detail = '<template id="'+drawer_id+'"><h2>'+escape(strip_evidence(condition(l)))+'</h2>'+evidence_note([l])
            row_html = ''
            row_html += '<details open><summary>'+escape(condition(l))+' · '+pct(l['probability'])+(' <span class=badge>market only</span>' if l.get('market_only') else '')+(' <span class=badge>In both</span>' if l['in_both'] else '')+'</summary>'
            row_html += table(['Book/platform', 'Quote time', 'Projection', 'Margin vs line', 'Model %', 'American price', 'Paper EV per $1', f'Paper EV at {money(stake)}', 'Confidence'], [[l.get('venue',l.get('book')), l['quote_time_pt'], l.get('projected_stat') if l.get('projected_stat') is not None else 'missing', l.get('projection_margin') if l.get('projection_margin') is not None else 'missing', pct(l['probability']), l.get('price_american') if l.get('price_american') is not None else 'missing', money(l['ev_per_dollar']), money(l['ev_stake']), l.get('confidence','missing')]])
            if l.get('venue',l.get('book')) == 'Dabble':
                row_html += '<p>Dabble EV is an independent equal-probability payout-equivalent per-leg contribution; actual entry EV depends on every leg and payout tier. This threshold uses the standard uncapped payout table.</p>'
            row_html += '<h4>Reasons for:</h4><ul class=pros>'+''.join('<li>'+escape(x)+'</li>' for x in good)+'</ul><h4>Reasons against:</h4><ul class=cons>'+''.join('<li>'+escape(x)+'</li>' for x in bad)+'</ul><h4>What could make it fail:</h4><ul class=fail><li>'+escape(failure)+'</li></ul>'
            alts = alternatives(l, alt_map.get(identity(l), []), stake)
            row_html += '<h4>Alternate lines</h4>'
            row_html += table(['Line','Price','Model %','Paper EV per $1','SINGLE better','TICKET better'], [[a['line'],a.get('price_american'),pct(a['probability']) + ' · ' + a['evidence_status'],money(a['ev_per_dollar']),a['single_better'],a['ticket_better']] for a in alts]) if alts else '<p>no alt lines from feeds</p>'
            row_html += '<h4>Price history</h4><p>'+escape(str(l.get('movement') or ('Opening: missing → Current: missing'+(' → Closing: missing' if l.get('closed') else ''))))+'</p></details>'
            templates += detail+row_html+'</template>'
        out += '</tbody></table></div>'+templates
        if not data[key]: out += '<p>No supported candidates for these filters.</p>'
        out += '</article>'
    out += '</div>'
    if data['unsupported']:
        out += '<details><summary>Unsupported probabilities (first 50)</summary>'
        for l in data['unsupported'][:50]:
            good,bad,failure=reasons(l)
            out += '<details><summary>'+escape(condition(l))+' · unsupported</summary>'+table(['Book/platform','Quote time PT','Projection','Margin vs line','Price','Model %','Paper EV per $1','Paper EV at '+money(stake),'Confidence'],[[l.get('venue',l.get('book')),l['quote_time_pt'],l.get('projected_stat','missing'),l.get('projection_margin','missing'),l.get('price_american','missing'),'unsupported','unsupported','unsupported',l.get('confidence','missing')]])+'<p>Reasons for: '+escape('; '.join(good))+'</p><p>Reasons against: '+escape('; '.join(bad))+'</p><p>What could make it fail: '+escape(failure)+'</p></details>'
        out += '</details>'
    return out


def render_changes(data):
    out = '<article class="card changes"><h2>What changed since last update</h2>'
    if data.get('missing') and not data.get('count'):
        return out+'<p>Snapshots missing or empty.</p></article>'
    out += f"<p>{data['count']} changes: {len(data['lines'])} line/price moves; {len(data['injuries'])} injury status changes.</p>"
    def who(r):
        return ' · '.join(str(x) for x in (r.get('matchup') or r.get('team'), r.get('player')) if x not in (None, '', 'None'))
    def state(d):
        if 'status' in d: return str(d.get('status'))
        line, price = d.get('line'), d.get('price')
        price = '' if price is None else (f'+{price:g}' if price > 0 else f'{price:g}')
        return ' @ '.join(x for x in (('' if line is None else f'{line:g}'), price) if x) or '—'
    out += table(['Source','Game / player','Market / selection','Old → new','Captured PT'], [(r['source'],who(r),(market_name(r.get('market','')) if r.get('market') else 'Injury status')+(' '+str(r.get('selection')) if r.get('selection') else ''),state(r['old'])+' → '+state({k:r.get(k) for k in r['old']}),r['time_pt']) for r in sorted(data['lines']+data['injuries'], key=lambda r:r['fetched_at'], reverse=True)[:40]])
    return out+'<p>Injury status changes: none recorded.</p></article>' if not data['injuries'] else out+'</article>'


def render_tickets(tickets, pool, stake, max_game_legs=3):
    tickets = list(tickets)
    reports, exposure = ticket_analysis(tickets, pool, stake)
    out = '<h2>Ticket dependencies and failure scenarios</h2>'
    for r in reports:
        out += '<article class=card><h3>'+escape(r['name'])+'</h3>'
        if not r['legs']:
            out += '<p>Insufficient eligible legs; no padded build.</p></article>'
            continue
        ev = r['legs'][0].get('ticket_ev')
        below = sum(bool(l.get('below_edge_threshold')) for l in r['legs'])
        out += '<div class=kpis>'+''.join('<div class=kpi><div class=kl>'+label+'</div><div class=kv>'+escape(v)+'</div></div>' for label,v in [('Legs',str(len(r['legs']))),('P(all) independent',pct(math.prod(probability(l) for l in r['legs'])) if all(probability(l) is not None for l in r['legs']) else 'unsupported'),('Paper EV at stake',money(ev * stake) if ev is not None else 'unavailable'),('Below threshold',str(below))])+'</div>'
        out += evidence_note(r['legs'])+f'<p>Includes {below} legs below the edge threshold.</p>'
        out += '<h4>Legs</h4>'+table(['Leg','Sport','Book','Model %','Below edge threshold'],[(strip_evidence(condition(l)),str(l.get('league','')).upper(),l.get('venue',l.get('book')),pct(probability(l)),'yes' if l.get('below_edge_threshold') else 'no') for l in sorted(r['legs'],key=lambda l:probability(l) if probability(l) is not None else -1,reverse=True)])
        out += '<p>Paper EV at platform payout (independence): '+(money(ev * stake) if ev is not None else 'unavailable')+'</p>'
        out += '<p>Weakest legs: '+escape('; '.join(strip_evidence(condition(l))+' '+pct(probability(l)) for l in r['weakest']))+'</p>'
        out += '<h4>Shared risk</h4><div class=filter-chips>'+(''.join('<span class=chip>'+escape(dependency_text(key,rows))+'</span>' for key,rows in r['dependencies']) or 'none observed')+'</div>'
        out += '<p>What must happen to win (all-hit):</p><ul>'+''.join('<li>'+escape(strip_evidence(condition(l)))+(' — below edge threshold' if l.get('below_edge_threshold') else '')+'</li>' for l in r['legs'])+'</ul><p class=failure-callout>Plausible failure scenario: '+escape(strip_evidence(r['failure']))+'</p>'
        out += '<p>Replacement candidates (individual suggestions; recheck ticket constraints):</p>'+table(['Weak leg','Unused alternatives, different game preferred'],[(strip_evidence(condition(w)),'; '.join(strip_evidence(condition(l)) for l in choices) or 'none eligible') for w,choices in r['replacements']])
        s = r['sensitivity']
        out += '<p>Dependence ASSUMPTION — UNVALIDATED, not validated for this ticket. No validated correlation structure is available for these exact legs; baseline assumes independence. Gaussian copula, same-game clusters, 4,000 draws: '+('unsupported' if s is None else f"independence {pct(s['independence'])}; assumed rho 0.10 {pct(s['0.1'])}; assumed rho 0.25 {pct(s['0.25'])}; illustrative rho 0.20 {pct(s['0.2'])}; illustrative rho 0.50 {pct(s['0.5'])}; scenario range {pct(min(s.values()))}–{pct(max(s.values()))}")+'. Rho is latent same-game correlation, not measured outcome correlation. This scenario range is not a confidence interval. Historical correlation estimates do not validate this ticket.</p></article>'
    out += '<h3>Cross-ticket repeated exposure</h3><p>Repeated legs concentrate risk across builds. Total stake exposure sums displayed stakes containing each leg; these tickets are not independent.</p>'+('' if exposure else '<p>No repeated legs across the displayed builds.</p>')+table(['Leg','Built tickets','Total stake exposure'],[(strip_evidence(condition(x['leg'])),x['count'],money(x['dollars'])) for x in exposure])
    factors = factor_exposure(tickets, stake, max_game_legs)
    out += '<h3>Paper factor concentration</h3><p>Player, game and assumed script overlap across displayed paper tickets. Stake counts each ticket once per factor; factors overlap, so do not sum rows. Script direction is a risk hypothesis, not measured dependence. Unknown games are omitted.</p>'
    out += table(['Factor','Player / game / script','Leg occurrences','Built tickets','Paper stake exposed','Share of displayed stake','Concentration'], [
        (x['kind'], x['label'], x['legs'], ', '.join(x['tickets'].values()), money(x['dollars']), pct(x['share']),
         'WARNING: '+str(x['legs'])+' leg occurrences share one game (limit '+str(max_game_legs)+'); max '+str(x['max_in_ticket'])+' in one ticket' if x['warning'] else '—') for x in factors])
    out += '<p>Paper-only analysis; no orders.</p>'
    return out


def independent_joint(legs):
    dist = [1.]
    for l in legs:
        p = l['p']
        nxt = [0.] * (len(dist)+1)
        for k,v in enumerate(dist):
            nxt[k] += v*p
            nxt[k+1] += v*(1-p)
        dist = nxt
    return dict(p_joint=dist[0],p_independent=dist[0],miss_count_dist=dist,se=0.,flags=['independence assumption, not validated; load tickets=1 for simulations'])
