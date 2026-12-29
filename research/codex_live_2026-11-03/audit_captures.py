"""Audit exact saved Nov 2 tickets/asks without ever executing their scripts."""
import os
os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
from collections import Counter
import gzip
import hashlib
import json
import math
from pathlib import Path
import re
import sys
import unicodedata

import joblib
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parents[1]
sys.path.insert(0, str(REPO))
from research.live_snipe.state_model import FIX, STATS, combo, game_key, labels, replay


def normalize(value):
    return re.sub('[^a-z]', '', unicodedata.normalize('NFKD', value).encode('ascii', 'ignore').decode().lower())


def audit():
    model = joblib.load(ROOT/'model.joblib')
    manifest = json.loads((ROOT/'history_manifest.json').read_text())
    games = {}
    for source in manifest['games']:
        if source['date'] < '2026-10':
            continue
        with gzip.open(ROOT/source['path'], 'rt') as stream:
            data = json.load(stream)
        comp = data['header']['competitions'][0]
        home = next(FIX.get(t['team']['abbreviation'], t['team']['abbreviation']) for t in comp['competitors'] if t['homeAway'] == 'home')
        away = next(FIX.get(t['team']['abbreviation'], t['team']['abbreviation']) for t in comp['competitors'] if t['homeAway'] == 'away')
        games['26NOV02'+away+home] = data
    priors = {}
    with gzip.open(ROOT/'states.jsonl.gz', 'rt') as stream:
        for line in stream:
            state = json.loads(line)
            if state['split'] != 'nov2_forensic':
                continue
            for aid, p in state['players'].items():
                key = state['event'], aid
                if key not in priors:
                    original_rate = (np.array(p['rates'])*(p['minutes']+16)-np.array([p[s] for s in STATS]))/16
                    priors[key] = dict(rates=original_rate.tolist(), minutes=p['prior_minutes'], games=p['prior_games'])
    settlements = json.loads((ROOT/'nov2_settlements.json').read_text())
    market = {m['ticker']: m for m in settlements['response']['markets']}
    original, results, provenance, tickets = [], [], [], []
    placed = json.loads((REPO/'research/live_snipe/nov2/k3/placed.json').read_text())
    for tag in ('LIVE1', 'LIVE2B', 'LIVE3A', 'LIVE4M'):
        path = REPO/'research/live_snipe/nov2/k3'/('legs_'+tag+'_attempt1.json')
        raw = path.read_bytes()
        provenance.append(dict(path=str(path.relative_to(REPO)), sha256=hashlib.sha256(raw).hexdigest()))
        legs = json.loads(raw)['legs']
        for leg in legs:
            original.append(dict(tag=tag, **leg))
            key = game_key(leg)
            data = games[key]
            event = str(data['header']['id'])
            prior = {aid: value for (e, aid), value in priors.items() if e == event}
            m = market[leg['ticker']]
            family = {'KXNBAGAME': 'win', 'KXNBATOTAL': 'total', 'KXNBASPREAD': 'spread',
                      'KXNBAPTS': 'pts', 'KXNBAREB': 'reb', 'KXNBAAST': 'ast', 'KXNBA3PT': 'tpm'}[leg['ticker'].split('-')[0]]
            result = dict(tag=tag, ticker=leg['ticker'], game=key, player=leg['player'], leg=leg['leg'],
                          family=family, old_raw_p=leg['p'], old_selected_p=leg.get('q', leg['p']),
                          ask=leg.get('ask_now', leg['price']), hit=int(m['result'] == 'yes'),
                          settlement=m['result'], new_p=None, replay_quality='no_exact_quote_timestamp')
            if family in ('win', 'total', 'spread'):
                state = replay(data, [48-leg['rem']], prior)[0]
                future = model.game_draws([state])[0]
                h, a = state['scores'][state['home']], state['scores'][state['away']]
                fh, fa = h+future[:, 0], a+future[:, 1]
                if family == 'win':
                    sign = 1 if state['teams'][state['home']] == leg['team'] else -1
                    delta = sign*(fh-fa)
                    probability = float((delta > 0).mean()+.5*(delta == 0).mean())
                elif family == 'total':
                    probability = float((fh+fa >= int(leg['ticker'].split('-')[-1])).mean())
                else:
                    probability = None  # spread calibration was not claimed
                if probability is not None:
                    result['new_p'] = float(model.calibrate(family, probability)[0])
                result.update(replay_quality='clock_recorded_state_reconstructed_not_synchronized_quote',
                              margin=state['margin'], remaining=state['remaining'])
            else:
                # Archived 'rem' is projected PLAYER minutes, not game time.
                # Reverse the old formula only as a labeled diagnostic; never
                # pass this inferred clock to the freshness/admission gate.
                matches = []
                for blow in (1., .35):
                    estimate = 48/(1+leg['rem']/(max(leg['min'], .01)*.9*blow))
                    if not 0 < estimate < 48:
                        continue
                    state = replay(data, [estimate], prior)[0]
                    player = next((p for p in state['players'].values() if normalize(p['name']) == normalize(leg['player'])), None)
                    if player is None:
                        continue
                    expected_blow = .35 if (state['period'] >= 4 and abs(state['margin']) >= 15) or (state['period'] >= 3 and abs(state['margin']) >= 22) else 1.
                    if expected_blow != blow:
                        continue
                    distance = abs(player[family]-leg['cur'])+abs(player['minutes']-leg['min'])
                    matches.append((distance, state, player))
                if matches:
                    distance, state, player = min(matches, key=lambda item: item[0])
                    result.update(replay_quality='inferred_clock_diagnostic_only', state_match_error=distance,
                                  remaining=state['remaining'], margin=state['margin'], on_floor=player['on_floor'],
                                  fouls=player['fouls'], starter=player['starter'])
                    if distance <= 1.1:
                        p = dict(player)
                        # Preserve observed box count/minutes exactly as archived.
                        p[family], p['minutes'] = leg['cur'], leg['min']
                        p['share'] = leg['min']/state['elapsed']
                        rate_prior = prior.get(p['aid'], {}).get('rates')
                        if rate_prior:
                            p['rates'] = ((np.array([p[s] for s in STATS])+16*np.array(rate_prior))/(p['minutes']+16)).tolist()
                        raw_probability = model.prop_probabilities([p], [family], [leg['need']])[0]
                        result.update(new_p=float(model.calibrate(family, raw_probability)[0]),
                                      predicted_remaining_minutes=float(model.minute_draws([p])[0].mean()))
            result['new_admissible'] = False
            result['admission_note'] = 'Archive has no independently timestamped quote; no family certified'
            results.append(result)
        rows = [r for r in results if r['tag'] == tag]
        ask_product = math.prod(r['ask'] for r in rows)
        ticket = placed[tag]
        multiplier = ticket['mult']
        tickets.append(dict(tag=tag, legs=len(rows), wins=sum(r['hit'] for r in rows),
                            old_selected_mean=float(np.mean([r['old_selected_p'] for r in rows])),
                            ask_mean=float(np.mean([r['ask'] for r in rows])),
                            posted_multiplier=1/ask_product, maker_multiplier=multiplier,
                            maker_fraction_of_posted=multiplier*ask_product,
                            games=len({r['game'] for r in rows}),
                            max_same_game=max(Counter(r['game'] for r in rows).values())))
    frame = pd.DataFrame(results)
    frame.to_csv(ROOT/'nov2_comparison.csv', index=False)
    unique = frame.drop_duplicates('ticker')
    summary = dict(reported_baseline=dict(wins=55, appearances=66, model_average=.913),
                   verified=dict(wins=int(frame.hit.sum()), appearances=len(frame),
                                 hit_rate=float(frame.hit.mean()), model_average=float(frame.old_selected_p.mean()),
                                 raw_model_average=float(frame.old_raw_p.mean()), ask_average=float(frame.ask.mean()),
                                 unique_tickers=len(unique), unique_wins=int(unique.hit.sum()),
                                 recalculated=len(frame.dropna(subset=['new_p']))),
                   tickets=tickets,
                   limitations=['Only game lines archive game clock; props require a diagnostic inferred clock.',
                                'Archived asks have no independent quote timestamp and are not executable prices.',
                                'Nov 2 is one slate and repeated legs; not OOS calibration evidence.',
                                'Player priors come from earlier 2025-26 games; 2026-27 role changes remain a risk.'],
                   source_hashes=provenance,
                   combo_at_250x=combo([]))
    (ROOT/'captured_legs.json').write_text(json.dumps(original, indent=2)+'\n')
    (ROOT/'capture_audit.json').write_text(json.dumps(summary, indent=2)+'\n')
    print(json.dumps(summary['verified'], indent=2))
    print(frame[frame.hit == 0][['tag','player','leg','old_selected_p','ask','new_p','replay_quality']].to_string(index=False))


if __name__ == '__main__':
    audit()
