"""Pre-outcome inventory. Reads only quote metadata, never settlement fields."""
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent / 'inventory_confirm.json'


def summary(frame, date, event, timing):
    return {
        'rows': int(len(frame)),
        'games': int(frame[event].nunique()),
        'days': int(frame[date].nunique()),
        'date_min': str(frame[date].min()),
        'date_max': str(frame[date].max()),
        'ask_min': float(frame.ask.min()),
        'ask_max': float(frame.ask.max()),
        'timing_min': float(frame[timing].min()),
        'timing_nonpositive': int((frame[timing] <= 0).sum()),
        'timing_missing': int(frame[timing].isna().sum()),
    }


def main():
    k = pd.read_parquet(ROOT / 'research/mass_search/data/k_legs.parquet',
                        columns=['day', 'league', 'family', 'game', 'ask', 'tts_h', 'quote_age_min'])
    r = pd.read_parquet(ROOT / 'research/grok_work/alt_ladder_2026-11-23/rungs_scored.parquet',
                        columns=['date', 'league', 'family', 'market', 'event_id', 'ask', 'mins_before'])
    data = {'method': 'Metadata columns only; no y, result, or game scores read.', 'pools': {}}
    data['k_full'] = summary(k, 'day', 'game', 'tts_h')
    data['k_full']['quote_age_missing'] = int(k.quote_age_min.isna().sum())
    data['k_full']['quote_age_min'] = float(k.quote_age_min.min())
    data['k_excluded_2026_11_28_30'] = summary(k[k.day.isin(['2026-11-28', '2026-11-29', '2026-11-30'])], 'day', 'game', 'tts_h')
    k = k[(k.day <= '2026-11-27') & (k.tts_h > 0)]
    data['k_eligible'] = summary(k, 'day', 'game', 'tts_h')
    for league, pool in [('nba', 'P1'), ('nhl', 'P2'), ('nfl', 'P3')]:
        part = k[(k.league == league) & k.family.str.startswith('player_')]
        data['pools'][pool] = summary(part, 'day', 'game', 'tts_h')
    data['pools']['P6-k'] = summary(k[(k.league == 'nfl') & k.family.isin(['SPREAD', 'TOTAL'])], 'day', 'game', 'tts_h')
    r = r[(r.family == 'game') & (r.date <= '2026-11-27') & (r.mins_before > 0)]
    data['r_game'] = summary(r, 'date', 'event_id', 'mins_before')
    for league, pool in [('nba', 'P4'), ('nhl', 'P5'), ('nfl', 'P6-r')]:
        part = r[r.league == league]
        data['pools'][pool] = summary(part, 'date', 'event_id', 'mins_before')
        data['pools'][pool]['primary_spread_total'] = summary(part[part.market.isin(['SPREAD', 'TOTAL'])], 'date', 'event_id', 'mins_before')
    OUT.write_text(json.dumps(data, indent=2) + '\n')


if __name__ == '__main__':
    main()
