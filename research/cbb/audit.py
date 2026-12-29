"""Offline integrity audit of receipts, as-of counts, original bets and captures."""
from bisect import bisect_left
import gzip
import hashlib
import json
import re

import numpy as np
import pandas as pd

from score_kalshi import team_direction
from storage import DATA, HERE, ROOT, now, save_json


def main():
    raw_receipts = closing_batches = 0
    for path in (DATA/'raw').glob('*/*.receipt.json'):
        receipt = json.loads(path.read_text())
        body = gzip.decompress((path.parent/receipt['body']).read_bytes())
        assert hashlib.sha256(body).hexdigest() == receipt['sha256'], path
        raw_receipts += 1
    for path in (DATA/'closing_raw').rglob('*.receipt.json'):
        receipt = json.loads(path.read_text())
        body = gzip.decompress(path.with_name(path.name.replace('.receipt.json','.jsonl.gz')).read_bytes())
        assert hashlib.sha256(body).hexdigest() == receipt['sha256'], path
        assert [json.loads(x)['game_id'] for x in body.splitlines()] == receipt['games']
        closing_batches += 1
    games = pd.read_parquet(DATA/'games.parquet')
    features = pd.read_parquet(DATA/'features.parquet')
    assert games.game_id.is_unique and features.game_id.is_unique
    assert games.loc[~games.final, ['home_score','away_score','home_h1','away_h1']].isna().all().all()
    valid = games[games.final & games.box_valid]
    appearances = pd.concat([valid[['season','game_day','home_id']].rename(columns={'home_id':'team_id'}),
                             valid[['season','game_day','away_id']].rename(columns={'away_id':'team_id'})])
    timeline = {(int(s),int(t)): sorted(f.game_day) for (s,t),f in appearances.groupby(['season','team_id'])}
    for r in features.itertuples(index=False):
        for side in ['home','away']:
            prior = timeline.get((int(r.season),int(getattr(r,side+'_id'))), [])
            assert getattr(r,side+'_games') == bisect_left(prior,r.game_day), (r.game_id,side,'asof count mismatch')
    metric = json.loads((HERE/'metrics.json').read_text())
    for holdout, cal in metric['calibrators'].items():
        assert max(cal['training_seasons']) < int(holdout)
    grades = json.loads((HERE/'nov3_grades.json').read_text())
    for path, expected in grades['source_file_sha256'].items():
        assert hashlib.sha256((ROOT/path).read_bytes()).hexdigest() == expected
    market_map = {}
    for path in sorted((DATA/'kalshi').glob('*.json')):
        for m in json.loads(path.read_text())['response'].get('markets',[]):
            market_map[m['ticker']] = m
    matched = 0
    for record in pd.DataFrame(grades['rows']).drop_duplicates(['ticker','side']).to_dict('records'):
        if record['status'] != 'graded':
            continue
        game = features[features.game_id == record['game_id']].iloc[0]
        assert game.final
        m, kind = market_map[record['ticker']], record['kind']
        subtitle = m['yes_sub_title']
        margin, h1 = game.home_score-game.away_score, game.home_h1-game.away_h1
        if kind == 'moneyline':
            yes = team_direction(re.sub(r' wins$', '', subtitle),game)*margin > 0
        elif kind == 'first_half_winner':
            if subtitle.lower().startswith('tie'):
                yes = h1 == 0
            else:
                yes = team_direction(re.sub(r' wins the 1st half$', '',subtitle),game)*h1 > 0
        elif kind == 'spread':
            team = re.match(r'^(.*?) wins by',subtitle)[1]
            yes = team_direction(team,game)*margin > float(m['floor_strike'])
        else:
            yes = game.home_score+game.away_score > float(m['floor_strike'])
        assert bool(record['outcome']) == (bool(yes) if record['side']=='yes' else not bool(yes)), record['ticker']
        matched += 1
    path = sorted(HERE.glob('scores_*.json'))[-1]
    scores = json.loads(path.read_text())
    assert not scores['errors']
    assert scores['predictions_sha256'] == hashlib.sha256((DATA/'current_predictions.parquet').read_bytes()).hexdigest()
    for field, source in [('calibration_sha256',DATA/'production_calibration.json'),
                          ('model_code_sha256',HERE/'model.py'),
                          ('scorer_code_sha256',HERE/'score_kalshi.py'),
                          ('validation_gates_sha256',HERE/'validation_gates.json')]:
        assert scores[field] == hashlib.sha256(source.read_bytes()).hexdigest(), field
    grouped = {}
    for r in scores['rows']:
        assert 0 < r['model_p'] < 1
        assert r['prospective_capture'] == (pd.Timestamp(scores['captured_at']) < pd.Timestamp(r['start_utc']))
        if r['ask'] is not None:
            assert abs(r['edge']-(r['model_p']-r['ask'])) < 1e-12
        grouped.setdefault(r['ticker'],[]).append(r['model_p'])
    assert all(len(p)==2 and abs(sum(p)-1)<1e-12 for p in grouped.values())
    result = dict(audited_at=now(), raw_receipts_sha256_passed=raw_receipts,
        closing_batches_sha256_passed=closing_batches, unique_feature_games=len(features),
        strictly_earlier_day_count_checks=2*len(features),
        protected_real_bet_files_unchanged=len(grades['source_file_sha256']),
        unique_settled_contracts_espn_kalshi_agree=matched,
        prospective_side_forecasts=len(scores['rows']), forecast_capture=path.name,
        paired_yes_no_sum_to_one=len(grouped), all_checks_passed=True)
    save_json(HERE/'audit.json',result)
    print(json.dumps(result,indent=2))


if __name__ == '__main__':
    main()
