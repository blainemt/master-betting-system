#!/usr/bin/env python3
"""Exp 256b: Exp 256 rescored with leg sides lower-cased. Bug found 1:12 PM PT Dec 9 (Exp 259): 259 leg instances on 9 tickets carry side 'YES'/'NO' in placement files;
Exp 256 legs_table and exp258_noLG_loader compared result ('yes'/'no') to the raw side, so every upper-case leg graded as a miss. exp256_spread_filter.py is NOT edited:
this runner wraps its load() to lower-case sides and redirects outputs to exp256b_sidecase/. PAPER, read-only."""
import os, sys
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.dont_write_bytecode = True
import exp256_spread_filter as S6
_load = S6.load
def load():
    T, obs, res, scal = _load()
    for t in T.values():
        for l in t['legs']: l['side'] = (l['side'] or 'yes').lower()
    return T, obs, res, scal
S6.load = load; S6.H = os.path.join(H, 'exp256b_sidecase')
if __name__ == '__main__': S6.score()
