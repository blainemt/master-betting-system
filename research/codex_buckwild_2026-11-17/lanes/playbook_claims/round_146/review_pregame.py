#!/usr/bin/env python3
"""Outcome-blind audit of saved R137 pregame metadata; no network access."""
import base64, collections, datetime as dt, gzip, hashlib, json, re
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE.parent / 'round_137'
CAPTURE = SRC / 'capture_2026-12-01.json.gz'
COHORT = SRC / 'frozen_cohort_2026-12-01.json'
sha = lambda data: hashlib.sha256(data).hexdigest()
parse = lambda x: dt.datetime.fromisoformat(x.replace('Z', '+00:00'))
norm = lambda s: re.sub(r'[^a-z0-9]', '', s.lower())
cohort_bytes = COHORT.read_bytes()
cohort = json.loads(cohort_bytes)
capture_bytes = CAPTURE.read_bytes()
assert sha(capture_bytes) == cohort['source_sha256']
source = json.loads(gzip.decompress(capture_bytes))
assert cohort.get('outcomes_accessed') is False and source.get('outcomes_accessed') is False
cutoff = parse('2026-12-01T08:00:00Z')
assert all(parse(r['end_utc']) < cutoff for r in source['receipts'])
markets, games = collections.defaultdict(list), collections.defaultdict(list)
hashes_checked = 0
for receipt in source['receipts']:
    raw64 = receipt.get('raw_base64')
    if raw64 is None:
        continue
    body_bytes = base64.b64decode(raw64, validate=True)
    assert sha(body_bytes) == receipt['sha256']
    hashes_checked += 1
    if 'scoreboard?' in receipt['url']:
        body = json.loads(body_bytes)
        for event in body.get('events', []):
            games[str(event.get('id'))].append(event)
    elif '/events?' in receipt['url']:
        body = json.loads(body_bytes)
        for event in body.get('events', []):
            for market in event.get('markets', []):
                markets[market.get('ticker')].append((event, market))

counts = collections.Counter()
issues = []
for row in cohort['rows']:
    ticker = row['ticker']; family = row['series'].removeprefix('KXNCAAMB')
    counts['total'] += 1; counts[family + '_n'] += 1
    hit = markets[ticker]; g = games[row['game_id']]
    if len(hit) != 1 or len(g) != 1:
        issues.append({'ticker': ticker, 'issue': 'nonunique_or_missing_archive_match'})
        continue
    event, m = hit[0]; game = g[0]
    failures = []
    if event.get('event_ticker') != row['event'] or m.get('event_ticker') != row['event'] or event.get('series_ticker') != row['series']:
        failures.append('event_or_series_mismatch')
    if parse(game['date']) != parse(row['start_utc']) or game.get('status', {}).get('type', {}).get('state') != 'pre':
        failures.append('schedule_timestamp_or_state_mismatch')
    title = event.get('title','')
    suffix = 'Spread' if family == 'SPREAD' else 'Point Total'
    mt = re.fullmatch(r'(.+?) vs (.+?): ' + re.escape(suffix), title)
    try:
        competitors = game['competitions'][0]['competitors']
        aliases = [{norm(c['team'].get(k,'')) for k in ('location','shortDisplayName','displayName')} - {''} for c in competitors]
    except (KeyError, IndexError, TypeError):
        aliases=[]
    if not mt or len(aliases)!=2:
        failures.append('event_title_or_schedule_unparseable')
    else:
        a,b = map(norm,mt.groups())
        if not ((a in aliases[0] and b in aliases[1]) or (a in aliases[1] and b in aliases[0])):
            failures.append('team_alias_mismatch')
    if m.get('yes_sub_title') != row['subtitle']:
        failures.append('subtitle_mismatch')
    p = m.get('rules_primary') or ''; s = m.get('rules_secondary') or ''
    strike = m.get('floor_strike')
    if not p or not s or strike is None or str(strike) not in p:
        failures.append('missing_rules_or_strike_in_primary')
    if mt:
        event_names = mt.group(1) + ' vs ' + mt.group(2)
        if event_names not in p or 'Dec 1, 2026' not in p:
            failures.append('primary_event_or_date_mismatch')
        sub = row['subtitle']
        if family == 'SPREAD':
            prop = re.fullmatch(r'(.+) wins by over (-?\d+(?:\.\d+)?) points', sub)
            if not prop or prop.group(1) not in mt.groups() or (prop.group(1)+' wins by more than '+prop.group(2)+' points') not in p:
                failures.append('spread_proposition_mismatch')
        elif family == 'TOTAL':
            prop = re.fullmatch(r'Over (-?\d+(?:\.\d+)?) points', sub)
            if not prop or ('over '+prop.group(1)+' total points') not in p:
                failures.append('total_proposition_mismatch')
    if failures:
        issues.append({'ticker': ticker, 'issues': failures})
    else:
        counts['all_metadata_checks_pass'] += 1
    # Lexical flags are evidence of text, not a legal interpretation of terms.
    text = (p+' '+s).lower()
    for label, pattern in {
        'explicit_overtime_word':r'\bovertime\b|\bover time\b',
        'explicit_full_game_phrase':r'\bfull[- ]game\b|\bentire game\b',
        'official_final_result_phrase':r'\bofficial final result\b',
        'postponement_word':r'\bpostponed\b|\bpostponement\b',
        'cancellation_word':r'\bcancelled\b|\bcanceled\b|\bcancellation\b',
        'fair_price_phrase':r'\bfair price\b',
    }.items():
        if re.search(pattern, text):
            counts[family+'_'+label] += 1
    if parse(row['book_end_utc']) >= parse(row['start_utc']):
        issues.append({'ticker':ticker,'issue':'book_not_pregame'})

out = {'cohort_sha256':sha(cohort_bytes), 'capture_sha256':sha(capture_bytes),
       'receipts_hashed':hashes_checked,'receipt_count':len(source['receipts']),
       'counts':dict(counts), 'issues':issues,
       'notes':['Pregame archived metadata only. No network and no outcomes.',
                'String agreement and lexical checks are not independent authentication of event identity, rules, fill or official settlement.',
                'Absence of exact wording is not proof of an opposite contractual rule.']}
(HERE/'review_results.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n')
print(json.dumps(out,indent=2,sort_keys=True))
