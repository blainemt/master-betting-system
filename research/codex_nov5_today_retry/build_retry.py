"""GET-only speculative same-day selection. Never imports placement code.

Writes only this research directory and the explicitly authorized chosen directory.
Market prices rank payout/liquidity; they never inflate an existing model score.
"""
import os
os.environ['OPENBLAS_NUM_THREADS'] = '1'
os.environ['OMP_NUM_THREADS'] = '1'
import sys
sys.dont_write_bytecode = True
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import re
import unicodedata
from urllib.parse import urlencode
import urllib.request
from zoneinfo import ZoneInfo

ROOT = Path('/workspace/master-betting')
BASE = ROOT / 'research/codex_nov5_today_retry'
DEST = ROOT / 'research/live_snipe/nov5/today_retry'
DAY = '2026-11-05'
PT = ZoneInfo('America/Los_Angeles')
BUFFER_MIN = 20
PATHS = dict(nba='basketball/nba', nhl='hockey/nhl',
             cbb='basketball/mens-college-basketball',
             nfl='football/nfl', cfb='football/college-football')
sys.path.insert(0, str(ROOT))

def stamp(): return datetime.now(timezone.utc).isoformat()
def dt(s): return datetime.fromisoformat(s.replace('Z', '+00:00'))
def key(s): return ''.join(c.lower() for c in unicodedata.normalize('NFKD', s) if c.isalnum())
def canonical_team(s): return {'GS':'GSW', 'TB':'TBL', 'NJ':'NJD', 'SJ':'SJS', 'LA':'LAK'}.get(s, s)
def read(p): return json.loads(Path(p).read_text())
def save(p, value):
    assert p.parent in (BASE, DEST)
    with p.open('w') as f:
        json.dump(value, f, indent=2, allow_nan=False)
        f.write('\n')

class Sources:
    def __init__(self):
        self.auth = {}
        exec(Path('/tmp/kq.py').read_text(), self.auth)
        self.receipts = []

    def get(self, path):
        assert path.startswith(('markets?', 'multivariate_event_collections/KXMVECROSSCATEGORY-R'))
        at = stamp()
        code, data = self.auth['req']('GET', path)
        self.receipts.append(dict(method='GET', path=path.split('?')[0], status=code, captured_at=at))
        if code != 200: raise RuntimeError(('GET failed', code, path.split('?')[0]))
        return data, at

    def public(self, url):
        assert url.startswith('https://site.api.espn.com/apis/site/v2/sports/')
        at = stamp()
        with urllib.request.urlopen(url, timeout=30) as response: data = json.load(response)
        self.receipts.append(dict(method='GET', url=url, status=200, captured_at=at))
        return data, at

def schedules(source):
    wanted = {str(g['eid']): g for g in read(BASE / 'today_ok_games.json')}
    def pull(item):
        sport, path = item
        url = f'https://site.api.espn.com/apis/site/v2/sports/{path}/scoreboard?dates=20261105&limit=1000'
        if sport in ('cbb', 'cfb'): url += '&groups=50'
        data, at = source.public(url)
        result = []
        for event in data.get('events', []):
            if str(event['id']) not in wanted: continue
            comp = event['competitions'][0]
            teams = {t['homeAway']: t['team']['abbreviation'] for t in comp['competitors']}
            teams = {k: ('GSW' if v == 'GS' else v) for k, v in teams.items()}
            local = dt(event['date']).astimezone(PT)
            result.append(dict(sport=sport, event_id=str(event['id']), **teams,
                game=teams['away']+' @ '+teams['home'], start_utc=event['date'],
                tip_pt=local.isoformat(), local_start_date=local.date().isoformat(),
                state=event['status']['type']['state'], status_name=event['status']['type']['name'],
                schedule_url=url, schedule_captured_at=at))
        return result
    with ThreadPoolExecutor(max_workers=5) as pool:
        result = [g for rows in pool.map(pull, PATHS.items()) for g in rows]
    now = datetime.now(timezone.utc)
    good = {g['event_id']: g for g in result if g['state'] == 'pre'
            and g['local_start_date'] == DAY and dt(g['start_utc']) >= now+timedelta(minutes=BUFFER_MIN)}
    return good, result

def injuries(source):
    def pull(sport):
        url = f'https://site.api.espn.com/apis/site/v2/sports/{PATHS[sport]}/injuries?limit=1000'
        data, at = source.public(url)
        out = {}
        for team in data.get('injuries', []):
            for row in team.get('injuries', []):
                name = row.get('athlete', {}).get('displayName', '')
                if row.get('date') and dt(row['date']) > datetime.now(timezone.utc): continue
                previous = out.get(key(name))
                if previous is None or (row.get('date') or '') > (previous.get('date') or ''):
                    out[key(name)] = dict(status=row.get('status'), date=row.get('date'),
                        shortComment=row.get('shortComment'), captured_at=at, url=url)
        return sport, dict(players=out, captured_at=at, url=url)
    with ThreadPoolExecutor(max_workers=2) as pool: return dict(pool.map(pull, ('nba', 'nhl')))

def main():
    if any((DEST / f'chosen_T{t}.json').exists() for t in (100, 250, 500)) and '--refresh-selection' not in sys.argv:
        raise RuntimeError('Use --refresh-selection explicitly to replace these research snapshots')
    source = Sources()
    games, schedule_rows = schedules(source)
    health = injuries(source)
    collection, collection_at = source.get('multivariate_event_collections/KXMVECROSSCATEGORY-R')
    collection = collection.get('multivariate_contract', collection)
    associated = {e['ticker']: e for e in collection['associated_events']}
    seed = read(BASE / 'soft_markets.json')
    live = {}
    def quote_batch(batch):
        data, at = source.get('markets?'+urlencode(dict(tickers=','.join(r['ticker'] for r in batch), limit=1000)))
        return [(m['ticker'], (m, at)) for m in data.get('markets', [])]
    with ThreadPoolExecutor(max_workers=4) as pool:
        for rows in pool.map(quote_batch, [seed[i:i+70] for i in range(0, len(seed), 70)]): live.update(rows)
    # These actual collection aliases are verified against the model's exact fixture.
    college_fixtures = {'COOKTTU': '401921133', 'CPARIZ': '401909739'}
    college_markets = []
    for event, meta in associated.items():
        if not event.startswith(('KXNCAAMBGAME-', 'KXNCAAMBSPREAD-', 'KXNCAAMBTOTAL-', 'KXNCAAMBTEAMTOTAL-')): continue
        token = event.split('-')[1]
        if not token.startswith('26NOV05') or college_fixtures.get(token[7:]) not in games: continue
        data, at = source.get('markets?'+urlencode(dict(event_ticker=event, limit=1000)))
        assert not data.get('cursor'), 'Unexpected college pagination'
        for m in data.get('markets', []):
            assert m['event_ticker'] == event
            m.update(captured_at=at, event_size_max=meta.get('size_max'))
            college_markets.append(m)
            live[m['ticker']] = (m, at)
    old_path = ROOT / 'research/live_snipe/nov5/spec_alts/cands.json'
    model_rows = {r['ticker']: r for r in read(old_path)}
    model_rows.update({r['ticker']: r for r in read(ROOT / 'research/live_snipe/nov5/today_only/cands_eligible.json')})
    if college_markets:
        spec = importlib.util.spec_from_file_location('retry_existing_college', ROOT / 'research/codex_nov5_today_only/run.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        college_rows, college_counts = module.score_college(college_markets, {('cbb', eid): g for eid, g in games.items() if g['sport']=='cbb'})
        model_rows.update({r['ticker']: r for r in college_rows})
    else: college_counts = {}
    # Recompute exact player scores from current production inputs, without quotes.
    from research.codex_nov4_kalshi.score import calibrate
    prediction_paths = {s: ROOT/f'data/predictions/{s}_{DAY}.json' for s in ('nba', 'nhl')}
    predictions = {s: read(p) for s,p in prediction_paths.items()}
    players = {s: {key(p['display']): p for p in d['players'].values()} for s,d in predictions.items()}
    cal_path = ROOT / 'data/iteration/cal_blend_v1.json'
    calibration = read(cal_path)
    candidates = []
    exclusions = Counter()
    now = datetime.now(timezone.utc)
    for ticker, (market, at) in live.items():
        original = model_rows.get(ticker)
        if original is None: exclusions['no_existing_model_row'] += 1; continue
        g = games.get(str(original['event_id']))
        if not g: exclusions['not_verified_same_day_seed_fixture'] += 1; continue
        if market['event_ticker'] != original['event'] or market.get('floor_strike') != original['line']:
            exclusions['contract_changed'] += 1; continue
        if original['event'] not in associated: exclusions['not_in_combo_collection'] += 1; continue
        ask = float(market.get('yes_ask_dollars') or 0)
        bid = float(market.get('yes_bid_dollars') or 0)
        size = float(market.get('yes_ask_size_fp') or 0)
        if market['status'] != 'active' or not 0 < ask < 1 or size <= 0:
            exclusions['not_active_or_no_usable_ask'] += 1; continue
        if dt(g['start_utc']) < now+timedelta(minutes=BUFFER_MIN): exclusions['buffer'] += 1; continue
        r = dict(original)
        r.update({k:g[k] for k in ('game','start_utc','tip_pt','local_start_date','schedule_url','schedule_captured_at')})
        r.update(price=ask, ask_now=ask, yes_bid=bid, ask_size=size, status=market['status'],
            captured_at=at, pregame_state=g['state'], event_size_max=associated[r['event']].get('size_max'),
            probability_status='SPECULATIVE_MODEL_ESTIMATE_NOT_CERTIFIED', certified=False,
            prior_research_rejection_reasons=original.get('rejection_reasons', []), rejection_reasons=[], eligible=True)
        if r['kind'] == 'PROP':
            pl = players[r['sport']].get(key(r['player']))
            if not pl or canonical_team(pl['team']) != r['team'] or r['market'] not in pl['markets']:
                exclusions['current_player_model_mismatch'] += 1; continue
            if r['sport']=='nba' and str(pl.get('event_id')) != g['event_id']:
                exclusions['current_player_game_mismatch'] += 1; continue
            model = pl['markets'][r['market']]
            pmf, q = model.get('pmf'), model.get('quantiles')
            if pmf:
                assert abs(sum(pmf)-1) < .003
                raw = max(0., min(1., 1-sum(pmf[:math.floor(r['line'])+1])))
            elif q: raw = max(.5/(len(q)+1), min(1-.5/(len(q)+1), 1-(sum(v<=r['line'] for v in q)+.5)/(len(q)+1)))
            else: exclusions['no_current_exact_model_distribution'] += 1; continue
            r.update(raw_p=raw, p=calibrate(raw, calibration['platt']['over|'+r['sport']]),
                model_generated=predictions[r['sport']]['generated'], features_asof=model.get('features_asof'),
                probability_source='Existing '+r['sport']+' production exact YES distribution + existing model-only Platt; no price input',
                calibration_fitted_at=calibration['fitted_at'])
            news = health[r['sport']]['players'].get(key(r['player']), {})
            status = news.get('status') or 'Not listed'
            r.update(injury_status=status, injury_comment=news.get('shortComment'),
                injury_captured_at=health[r['sport']]['captured_at'], injury_source=health[r['sport']]['url'])
            if status.lower() not in ('not listed', 'active', 'probable'):
                exclusions['current_injury_unresolved'] += 1; continue
            if r['sport']=='nba' and (pl.get('projected_minutes_adjusted') or 0) < 25:
                exclusions['prefer_established_minutes'] += 1; continue
        r['model_p'] = r['p']
        r['edge'] = r['p']-ask
        r['p_speculative_market'] = (bid+ask)/2 if 0 < bid <= ask else ask
        r['p_speculative_market_source'] = 'kalshi_bid_ask_mid' if 0 < bid <= ask else 'kalshi_ask_no_bid'
        r['relaxed_heuristics'] = [name for name, applies in (
            ('ask_above_model_p', ask>r['p']), ('model_p_below_0.60', r['p']<.60)) if applies]
        r['same_game_dependence'] = 'Allowed speculative stack; no calibrated joint probability or quote-retention assumption'
        candidates.append(r)
    # Choose one genuinely soft rung per player/stat, team total, or game family.
    groups = defaultdict(list)
    for r in candidates:
        if r['kind']=='GAME' and r['market']=='SPREAD':
            exclusions['prefer_soft_yes_props_and_totals_over_winning_margin'] += 1; continue
        if not .72 <= r['price'] <= .94:
            exclusions['outside_preferred_soft_ask_band'] += 1; continue
        ident = (r['sport'],r['event_id'],r['market'],r['player'] if r['kind']=='PROP' or r['market']=='TEAM_TOTAL' else '')
        groups[ident].append(r)
    soft = []
    for rows in groups.values():
        # Lowest strike within the preferred band; no redundant nested rungs.
        rows.sort(key=lambda r: (float(r['line'] or 0), -r['ask_size'], r['ticker']))
        soft.append(rows[0])
    # One shared ranking by payout usefulness and displayed liquidity, without quotas.
    for r in soft:
        depth = min(1., math.log1p(r['ask_size'])/math.log(501))
        spread = max(0., r['price']-r['yes_bid'])
        r['ranking_score'] = -math.log(r['price'])*(0.75+0.25*depth)/(1+5*spread)
    soft.sort(key=lambda r: (-r['ranking_score'],r['ticker']))
    selected = []
    counts = Counter()
    summaries = []
    for target, floor in ((100,150), (250,375), (500,750)):
        while 1/math.prod(r['price'] for r in selected) < floor and soft:
            r = soft.pop(0)
            cap = r['event_size_max']
            if cap and counts[r['event']] >= cap: continue
            selected.append(r); counts[r['event']] += 1
        posted = 1/math.prod(r['price'] for r in selected)
        if posted < floor:
            save(DEST/f'chosen_T{target}.blocked.json', dict(status='BLOCKED',target=target,
                suggested_MIN_MULT=target, desired_posted_floor=floor, attained_posted_multiplier=posted,
                reason='Current same-day pregame soft market pool exhausted; no future games substituted'))
            summaries.append(dict(target=target,status='BLOCKED',posted_multiplier=posted)); continue
        legs = sorted(selected, key=lambda r:(r['start_utc'],r['game'],r['ticker']))
        for r in legs: assert dt(r['start_utc']) >= datetime.now(timezone.utc)+timedelta(minutes=BUFFER_MIN)
        save(DEST/f'chosen_T{target}.json',dict(prod_ask=math.prod(r['price'] for r in legs),legs=legs))
        summaries.append(dict(target=target,status='READY_SPECULATIVE',suggested_MIN_MULT=target,
            posted_multiplier=posted,legs=len(legs),props=sum(r['kind']=='PROP' for r in legs),
            game_lines=sum(r['kind']=='GAME' for r in legs),
            physical_games=dict(Counter(r['game'] for r in legs)),
            ask_above_model_p=sum(r['price']>r['p'] for r in legs),
            model_p_below_060=sum(r['p']<.60 for r in legs),minimum_model_p=min(r['p'] for r in legs),
            max_stake_all_in_dollars=1.50,minimum_payout_at_full_budget_dollars=1.50*target,
            expires_utc=min(dt(r['start_utc'])-timedelta(minutes=BUFFER_MIN) for r in legs).isoformat()))
        print(f'READY T{target}: {posted:.2f}x posted, {len(legs)} legs ({summaries[-1]["props"]} props, {summaries[-1]["game_lines"]} game)',flush=True)
    paths = [old_path, ROOT/'research/live_snipe/nov5/today_only/cands_eligible.json',cal_path,
             *prediction_paths.values(), ROOT/'research/catchup_recovery_2026_11_03/game_model_artifacts_v2.json',
             ROOT/'research/codex_nov5_best_mix/college_model_forecasts.json',
             ROOT/'research/codex_nov5_best_mix/cbb_rebuild_panel_receipt.json']
    save(BASE/'model_hashes.json',{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths})
    save(BASE/'schedule_verified.json',schedule_rows)
    save(BASE/'get_receipts.json',source.receipts)
    save(BASE/'collection_rules.json',dict(captured_at=collection_at,size_min=collection.get('size_min'),
        size_max=collection.get('size_max'),is_single_market_per_event=collection.get('is_single_market_per_event'),
        associated_events=[associated[e] for e in sorted({r['event'] for r in selected})]))
    save(BASE/'selection_summary.json',dict(built_at=stamp(),buffer_minutes=BUFFER_MIN,
        candidates=len(candidates),soft_groups=len(groups),exclusions=dict(exclusions),tickets=summaries,
        ranking='Descending -log(ask), adjusted for displayed ask depth and bid-ask spread; lowest preferred soft rung per player/stat or game family',
        probability='All selected p fields retain existing models; no certified or independence-based joint hit chance claimed',
        execution='NO bets/RFQs. Each future fill must meet MIN_MULT using payout / (cost + fees), and cost + fees <= $1.50.'))

if __name__ == '__main__': main()
