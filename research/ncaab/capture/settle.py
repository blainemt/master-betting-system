#!/usr/bin/env python3
"""Settle captured Kalshi NCAAB quotes against ESPN finals (read-only inputs, paper only).

Inputs: quotes.jsonl, event_game_map.json (run build_event_map.py first), data/cbb/games.parquet.
Output: research/ncaab/capture/settled_last_pretip.parquet: one row per ticker = last quote observed
before start_utc, with outcome (1/0) from final scores. Rows with unknown team, non-final game,
missing h1 scores or no pre-tip quote are dropped and counted. Outcome rules use strict '>' vs the
strike (strikes are .5 so no pushes). No model and no price is used to decide an outcome.
"""
import json, re, sys, collections
from pathlib import Path
import pandas as pd
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_event_map import name_key, team_from
CAP = ROOT / 'research/ncaab/capture'

def main():
    emap = json.loads((CAP / 'event_game_map.json').read_text())
    g = pd.read_parquet(ROOT / 'data/cbb/games.parquet').set_index('game_id')
    last, drop = {}, collections.Counter()
    for line in open(CAP / 'quotes.jsonl'):
        d = json.loads(line)
        code = d['event_ticker'].split('-', 1)[1]
        gid = (emap.get(code) or {}).get('game_id')
        if not gid: drop['unmapped'] += 1; continue
        start = pd.Timestamp(g.at[gid, 'start_utc'])
        obs = pd.Timestamp(d['observed_at'])
        if obs >= start: drop['post_tip_quote'] += 1; continue
        prev = last.get(d['ticker'])
        if prev is None or obs > pd.Timestamp(prev['observed_at']):
            d['game_id'] = gid; last[d['ticker']] = d
    rows = []
    for t, d in last.items():
        r = g.loc[d['game_id']]
        if not bool(r.final) or pd.isna(r.home_score): drop['not_final'] += 1; continue
        s = d['series']; k = d.get('floor_strike')
        hs, as_ = float(r.home_score), float(r.away_score)
        h1h, h1a = r.home_h1, r.away_h1
        side = None
        team = team_from(s, d.get('title'), d.get('yes_sub_title'))
        if team and not team.lower().startswith('tie'):
            n = name_key(team)
            hk = {name_key(r[f'home_{x}']) for x in ('name','display','abbr')}
            ak = {name_key(r[f'away_{x}']) for x in ('name','display','abbr')}
            if (n in hk) == (n in ak): drop['team_unresolved'] += 1; continue
            side = 1 if n in hk else -1
        need_h1 = s.startswith('KXNCAAMB1H')
        if need_h1 and (pd.isna(h1h) or pd.isna(h1a)): drop['no_h1'] += 1; continue
        if s == 'KXNCAAMBGAME': y = (hs - as_) * side > 0
        elif s == 'KXNCAAMBSPREAD': y = (hs - as_) * side > k
        elif s == 'KXNCAAMBTOTAL': y = hs + as_ > k
        elif s == 'KXNCAAMBTEAMTOTAL': y = (hs if side == 1 else as_) > k
        elif s == 'KXNCAAMB1H': y = (h1h == h1a) if side is None else (h1h - h1a) * side > 0
        elif s == 'KXNCAAMB1HSPREAD': y = (h1h - h1a) * side > k
        elif s == 'KXNCAAMB1HTOTAL': y = h1h + h1a > k
        else: drop['series'] += 1; continue
        rows.append(dict(ticker=t, series=s, game_id=int(d['game_id']), strike=k, side=side,
                         observed_at=d['observed_at'], ya=d.get('ya'), yb=d.get('yb'),
                         na=d.get('no_ask_dollars'), nb=d.get('no_bid_dollars'), outcome=int(bool(y))))
    df = pd.DataFrame(rows)
    df.to_parquet(CAP / 'settled_last_pretip.parquet', index=False)
    print(json.dumps(dict(settled=len(df), games=int(df.game_id.nunique()) if len(df) else 0, **drop)))
    if len(df):
        df['ya'] = pd.to_numeric(df['ya'], errors='coerce')
        ok = df[(df.ya > 0) & (df.ya < 1)]
        print(ok.groupby('series').agg(n=('outcome','size'), hit=('outcome','mean'), mean_ask=('ya','mean')).round(3).to_string())

if __name__ == '__main__':
    main()
