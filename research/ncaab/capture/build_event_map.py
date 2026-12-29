#!/usr/bin/env python3
"""Map captured Kalshi NCAAB event tickers -> ESPN game_id (read-only inputs).

Inputs: research/ncaab/capture/quotes.jsonl (our paper capture), data/cbb/games.parquet (read only).
Output: research/ncaab/capture/event_game_map.json  {event_code: {game_id, method, ...}}
event_code = ticker token after the series, e.g. 26DEC01OREUCLA (shared by all 7 series).
Matching: team names from GAME-series yes_sub_title (both sides), else from spread/team-total titles;
names normalised with research/cbb/score_kalshi.name_key; candidates = games on the ticker date
(or +-1 day for timezone slack); must be exactly one match, else unmapped with reason. No price is read.
"""
import json, re, sys, collections, unicodedata
from datetime import datetime, timedelta
from pathlib import Path
import pandas as pd
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'research' / 'cbb'))
from score_kalshi import name_key as _nk  # pure function
# Kalshi-name aliases verified against data/cbb/games.parquet on 2026-12-01
ALIAS = {'universityatalbany': 'ualbany', 'championchristiancollege': 'championchristian',
         'seattle': 'seattleu', 'miamifl': 'miami', 'tennesseemartin': 'utmartin', 'southernuniversity': 'southern'}
def name_key(v):
    # Fold accents/modifier letters so ESPN 'San José State' / 'Hawaiʻi' match Kalshi ASCII names.
    # (research/cbb/score_kalshi.name_key drops non-ASCII chars, which turned 'José' into 'jos'.)
    t = unicodedata.normalize('NFKD', str(v))
    t = ''.join(ch for ch in t if not unicodedata.combining(ch)).replace('\u02bb', '').replace('\u02bc', '')
    k = _nk(t); return ALIAS.get(k, k)

Q = ROOT / 'research/ncaab/capture/quotes.jsonl'
OUT = ROOT / 'research/ncaab/capture/event_game_map.json'

def team_from(series, title, sub):
    if series == 'KXNCAAMBGAME':
        return re.sub(r' wins$', '', title or '') or sub
    if series == 'KXNCAAMBSPREAD':
        m = re.match(r'^(.*?) wins by over', title or '');  return m and m[1]
    if series == 'KXNCAAMB1HSPREAD':
        m = re.match(r'^(.*?) wins the 1st half by over', title or ''); return m and m[1]
    if series == 'KXNCAAMBTEAMTOTAL':
        m = re.match(r'^(.*?) over [\d.]+ points scored', title or ''); return m and m[1]
    if series == 'KXNCAAMB1H':
        m = re.match(r'^(.*?) wins the 1st half', title or ''); return m and m[1]
    return None

def main():
    teams = collections.defaultdict(set)
    codes = set()
    with open(Q) as f:
        for line in f:
            d = json.loads(line)
            code = d['event_ticker'].split('-', 1)[1]
            codes.add(code)
            t = team_from(d['series'], d.get('title'), d.get('yes_sub_title'))
            if t and not t.lower().startswith('tie'):
                teams[code].add(t.strip())
    g = pd.read_parquet(ROOT / 'data/cbb/games.parquet')
    g['game_day'] = g['game_day'].astype(str)
    keyset = lambda r, s: {name_key(r[f'{s}_{x}']) for x in ('name', 'display', 'abbr') if pd.notna(r[f'{s}_{x}'])}
    out, reasons = {}, collections.Counter()
    for code in sorted(codes):
        try:
            day = datetime.strptime(code[:7], '%y%b%d')
        except ValueError:
            reasons['bad_date'] += 1; continue
        names = {name_key(t) for t in teams.get(code, ())}
        if len(names) < 2:
            reasons['fewer_than_2_team_names'] += 1
            out[code] = dict(game_id=None, reason='fewer_than_2_team_names', names=sorted(teams.get(code, ())))
            continue
        hit = None
        for delta in (0, -1, 1):
            dd = (day + timedelta(days=delta)).strftime('%Y-%m-%d')
            cand = g[g.game_day == dd]
            m = [r for _, r in cand.iterrows()
                 if sum(1 for n in names if n in keyset(r, 'home') or n in keyset(r, 'away')) >= 2
                 and any(n in keyset(r, 'home') for n in names) and any(n in keyset(r, 'away') for n in names)]
            if len(m) == 1:
                r = m[0]; hit = dict(game_id=int(r.game_id), game_day=dd, day_offset=delta,
                                     home=r.home_name, away=r.away_name, start_utc=str(r.start_utc), method='names'); break
            if len(m) > 1:
                hit = dict(game_id=None, reason=f'ambiguous_{len(m)}'); break
        if hit is None:
            hit = dict(game_id=None, reason='no_schedule_match', names=sorted(teams[code]))
        out[code] = hit
        reasons['mapped' if hit.get('game_id') else hit['reason']] += 1
    OUT.write_text(json.dumps(out, indent=1, sort_keys=True))
    print(json.dumps(dict(codes=len(codes), **reasons)))
    for c, v in out.items():
        if not v.get('game_id'): print('UNMAPPED', c, v)

if __name__ == '__main__':
    main()
