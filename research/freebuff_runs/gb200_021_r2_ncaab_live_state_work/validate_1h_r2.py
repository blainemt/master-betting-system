#!/usr/bin/env python3
"""GB200-021-R2: validate derived halftime outcome (y_1h) against settled
KXNCAAMB1HSPREAD outcomes (read-only derivative parquet)."""
import json, os, re, unicodedata
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = '/workspace/master-betting'
s = pd.read_parquet(f'{HERE}/panel/live_states_panel_r2.parquet')
s = s[s['y'] >= 0]
# rebuild derived halftime winner and signed home margin from P1 rows
htw = {}
for e, g in s[s['period'] == 1].groupby('event_id'):
    g = g[(g['y_1h'] >= 0)]
    if len(g) == 0:
        continue
    r = g.iloc[0]
    lead = r['lead_side']
    if not lead:
        continue
    fml = int(r['fml_1h'])
    if fml == 0:
        continue
    ht_margin_home = fml if lead == 'home' else -fml
    win = 'home' if ht_margin_home > 0 else 'away'
    htw[e] = (win, ht_margin_home, int(r['home_score']), int(r['away_score']),
              r['home_abbr'], r['away_abbr'])

d = pd.read_parquet(f'{ROOT}/research/ncaab/capture/settled_last_pretip.parquet')
sp = d[d['series'] == 'KXNCAAMB1HSPREAD'].copy()
sp = sp[sp['outcome'].notna()]
sp['gid'] = sp['game_id'].astype(str)
sp['team'] = sp['ticker'].str.rsplit('-', n=1).str[-1].str.replace(r'\d+$', '', regex=True)
sp['team_n'] = sp['team'].str.lower().str.strip()

agree = 0
disagree = 0
unknown = 0
margins_in_bracket = 0
margins_bracket_total = 0
disagree_examples = []
for gid, g in sp.groupby('gid'):
    if gid not in htw:
        unknown += 1
        continue
    win, ht_margin_home, hs1, as1, hab, wab = htw[gid]
    hab_n = (hab or '').lower()
    wab_n = (wab or '').lower()
    # find a row with outcome=1 at strike>=1.5 -> that team won 1H by > strike
    pos = g[(g['outcome'] == 1) & (g['strike'] >= 1.5)]
    if len(pos) == 0:
        unknown += 1
        continue
    teams_pos = set(pos['team_n'].unique())
    if len(teams_pos) > 1:
        unknown += 1
        continue
    tpos = list(teams_pos)[0]
    true_side = None
    if tpos == hab_n or (tpos and tpos in hab_n) or (hab_n and hab_n.startswith(tpos)):
        true_side = 'home'
    elif tpos == wab_n or (tpos and tpos in wab_n) or (wab_n and wab_n.startswith(tpos)):
        true_side = 'away'
    if true_side is None:
        unknown += 1
        continue
    if true_side == win:
        agree += 1
    else:
        disagree += 1
        if len(disagree_examples) < 10:
            disagree_examples.append(dict(game_id=gid, derived=win, true=true_side,
                                          ht_margin_home=int(ht_margin_home),
                                          home_abbr=hab, away_abbr=wab, tpos=tpos,
                                          strikes=sorted(g['strike'].tolist())))
    # margin bracket for true winner team (if same team rows)
    tm = g[g['team_n'] == tpos]
    wins = tm.loc[tm['outcome'] == 1, 'strike']
    losses = tm.loc[tm['outcome'] == 0, 'strike']
    if len(wins) and len(losses):
        lo = float(wins.max()); hi = float(losses.min())
        margins_bracket_total += 1
        # derived signed margin of true winner side
        dm = int(ht_margin_home) if true_side == 'home' else -int(ht_margin_home)
        if lo < dm <= hi:
            margins_in_bracket += 1
out = dict(settled_games=int(sp['gid'].nunique()), agree=int(agree), disagree=int(disagree),
           unknown=int(unknown), agreement=round(agree / max(1, agree + disagree), 5),
           margin_bracket_games=int(margins_bracket_total),
           margin_in_bracket=int(margins_in_bracket),
           margin_bracket_share=round(margins_in_bracket / max(1, margins_bracket_total), 5),
           disagree_examples=disagree_examples)
json.dump(out, open(f'{HERE}/results/validate_1h_r2.json', 'w'), indent=1)
print(json.dumps({k: v for k, v in out.items() if k != 'disagree_examples'}, indent=1))
for x in disagree_examples[:5]:
    print(x)
