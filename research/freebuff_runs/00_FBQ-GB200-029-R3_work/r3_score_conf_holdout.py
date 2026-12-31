#!/usr/bin/env python3
"""GB200-029 R3 - score frozen rules ONCE on confirmation weeks 13-16 and official holdout.

Reads results/r3_frozen_rules.json (written before this script ever runs) and the
read-only panels. No rule selection or tuning happens here.
"""
import json, math, os
import numpy as np
import pandas as pd
from scipy.stats import binom, norm

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'results')
import sys
sys.path.insert(0, HERE)
from r3_scan_discovery import evaluate, apply_spec, scope_mask  # noqa: E402

COND_REQUIRED = {
    'margin>=': 'margin', 'margin<=': 'margin', 'margin==': 'margin', 'margin_in': 'margin',
    'pclock<=': 'period_clock', 'pclock>=': 'period_clock', 'reg<=': 'reg_clock',
    'remhalf<=': 'rem_half', 'lead_age>=': 'lead_age', 'since_opp>=': 'since_opp',
    'tie_age>=': 'secs_since_tie', 'lead_changes<=': 'lead_changes',
    'never_trained': 'never_trained', 'leader_ball': 'leader_has_ball',
    'leader_home': 'leader_is_home', 'leader_away': 'leader_is_home',
    'fav': 'leader_is_fav', 'dog': 'leader_is_dog', 'covers_fav': 'covers_fav',
    'mlprob>=': 'leader_ml_prob', 'spread>=': 'spread_abs', 'div': 'div_game',
    'rest_adv': 'rest_adv', 'rest_ge3': 'rest_ge3', 'dome': 'dome',
    'totline<=': 'total_line', 'totline>=': 'total_line', 'over_total': 'over_total',
    'leader_opp_terr': 'leader_opp_terr', 'leader_redzone': 'leader_redzone',
    'leader_first': 'leader_first', 'leader_3rd_long': 'leader_3rd_long',
    'opp_fourth': 'opp_fourth', 'opp_long': 'opp_long', 'opp_backed': 'opp_backed',
    'opp_redzone': 'opp_redzone', 'opp_first': 'opp_first',
    'since_leader>=': 'since_leader', 'last_score_td': 'last_score_td',
    'last_score_fg': 'last_score_fg', 'last_score_by_leader': 'last_score_by_leader',
    'q4_opp_scoreless': 'q4_opp_scoreless', 'led_at_half': 'led_at_half',
    'cushion_ok': 'cushion_ok', 'cushion_strict': 'cushion_strict',
    'epa8>=': 'leader_epa8', 'epa12>=': 'leader_epa12',
}


def observable(spec, cols):
    need = set()
    for c in spec['conds']:
        col = COND_REQUIRED.get(c[0])
        if col is None:
            return False
        need.add(col)
    return need.issubset(cols)


def conv_spec(spec):
    return dict(family=spec['family'], scope=spec['scope'],
                conds=tuple(tuple(c) for c in spec['conds']),
                subject=spec.get('subject', 'leader'), rule=spec['rule'])


def wilson(h, n, z=1.96):
    if n == 0:
        return (None, None)
    ph = h / n
    d = 1 + z * z / n
    c = ph + z * z / (2 * n)
    r = z * math.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n))
    return (round((c - r) / d, 4), round((c + r) / d, 4))


def cp_lb(h, n, alpha=0.05):
    from scipy.stats import beta
    return float(beta.ppf(alpha, h, n - h + 1)) if h > 0 else 0.0


def main():
    panel = pd.read_parquet(f'{HERE}/panel_pbp_r3.parquet')
    panel['game_id'] = panel['game_id'].astype(str)
    conf = panel[panel['fold'] == 3].copy().reset_index(drop=True)
    ed = pd.read_parquet(f'{HERE}/panel_espn_disc_r3.parquet')
    eh = pd.read_parquet(f'{HERE}/panel_espn_holdout_r3.parquet')
    ed['game_id'] = ed['game_id'].astype(str)
    eh['game_id'] = eh['game_id'].astype(str)
    print('confirmation games', conf.game_id.nunique(), 'states', len(conf),
          'dates', conf.et_date.nunique())
    print('cross-source games', ed.game_id.nunique(), 'states', len(ed),
          'dates', ed.et_date.nunique())
    print('holdout games', eh.game_id.nunique(), 'states', len(eh),
          'dates', eh.et_date.nunique())
    cols_e = set(ed.columns) & set(eh.columns)
    frozen = json.load(open(f'{OUT}/r3_frozen_rules.json'))

    out = []
    for item in frozen:
        spec = conv_spec(item['spec'])
        kind = item['spec']['kind']
        disc = item['discovery']
        # confirmation (scored once)
        c = evaluate(spec, conf, folds=None)
        if c is not None:
            c['wilson'] = wilson(c['hits'], c['n'])
            c['cp_lb'] = round(cp_lb(c['hits'], c['n']), 4)
        # cross-source & holdout (only if observable)
        obs = observable(spec, cols_e)
        if obs:
            cs = evaluate(spec, ed, folds=None)
            if cs is not None:
                cs['wilson'] = wilson(cs['hits'], cs['n'])
                cs['cp_lb'] = round(cp_lb(cs['hits'], cs['n']), 4)
            ho = evaluate(spec, eh, folds=None)
            if ho is not None:
                ho['wilson'] = wilson(ho['hits'], ho['n'])
                ho['cp_lb'] = round(cp_lb(ho['hits'], ho['n']), 4)
            else:
                ho = {'n': 0, 'hit': None, 'games': 0, 'game_hit': None,
                      'note': 'no matching holdout states'}
        else:
            cs = {'na': 'feature not observable in ESPN snapshot panel'}
            ho = {'na': 'feature not observable in this panel'}
        # verdict
        if kind == 'negctrl':
            verdict = 'INCONCLUSIVE'
            reason = 'negative control (diagnostic, never confirmable)'
        else:
            state_bar, game_bar, ho_bar = ((0.97, 0.95, 0.90) if kind == 'near97'
                                           else (0.80, 0.75, 0.70))
            if c is None or c['games'] == 0:
                verdict, reason = 'INCONCLUSIVE', 'no confirmation states'
            elif c['games'] < 15:
                verdict, reason = 'INCONCLUSIVE', f"confirmation games {c['games']} < 15"
            elif c['hit'] < state_bar or c['game_hit'] < game_bar:
                verdict = 'NOT CONFIRMED'
                reason = (f"confirmation fold failed: hit {c['hit']:.4f} (bar {state_bar}), "
                          f"game_hit {c['game_hit']:.4f} (bar {game_bar})")
            elif isinstance(ho, dict) and ho.get('n', 0) > 0 and ho.get('hit') is not None \
                    and ho['hit'] < ho_bar:
                verdict = 'NOT CONFIRMED'
                reason = f"official holdout hit {ho['hit']:.4f} < {ho_bar}"
            elif not obs:
                verdict = 'CONFIRMED'
                reason = ('BH pass + confirmation fold replicates; official holdout cannot '
                          'test this rule (feature not observable in ESPN snapshot panel), so '
                          'no holdout contradiction; single-game holdout cannot confirm alone')
            else:
                verdict = 'CONFIRMED'
                reason = ('BH pass + confirmation fold replicates; official holdout (1 game) '
                          'does not contradict')
        row = dict(rule=spec['rule'], family=spec['family'], kind=kind,
                   discovery=disc, confirmation=c, cross_source=cs, holdout=ho,
                   observable_in_espn=bool(obs), verdict=verdict, verdict_reason=reason,
                   spec=item['spec'])
        out.append(row)
    with open(f'{OUT}/r3_frozen_scored.json', 'w') as f:
        json.dump(out, f, indent=1, default=str)

    from collections import Counter
    cnt = Counter(r['verdict'] for r in out if r['kind'] != 'negctrl')
    print('non-negctrl verdicts:', dict(cnt))
    for r in out:
        if r['kind'] == 'negctrl':
            continue
        c = r['confirmation'] or {}
        ho = r['holdout']
        ho_s = (f"n={ho.get('n')} hit={ho.get('hit')}" if 'na' not in ho
                else 'na (unobservable)')
        cs = r['cross_source']
        cs_s = (f"n={cs.get('n')} hit={cs.get('hit')} g={cs.get('games')}" if 'na' not in cs
                else 'na')
        print(f"{r['verdict']:14s} {r['rule']:60s} | conf n={c.get('n')} hit={c.get('hit')} "
              f"g={c.get('games')} gh={c.get('game_hit')} | hold {ho_s} | cross {cs_s}")
    # compact summary
    summary = dict(
        confirmation=dict(games=int(conf.game_id.nunique()), states=int(len(conf)),
                          dates=int(conf.et_date.nunique())),
        cross_source=dict(games=int(ed.game_id.nunique()), states=int(len(ed)),
                          dates=int(ed.et_date.nunique())),
        holdout=dict(games=int(eh.game_id.nunique()), states=int(len(eh)),
                     dates=int(eh.et_date.nunique())),
        verdicts=dict(cnt),
        n_frozen=len(out),
    )
    with open(f'{OUT}/r3_scored_summary.json', 'w') as f:
        json.dump(summary, f, indent=1, default=str)


if __name__ == '__main__':
    main()
