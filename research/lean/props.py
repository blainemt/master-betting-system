"""Opt-in streaming adapter for the concurrent props_round_1 research model.

Uses the same State.project/update arithmetic and complete per-date update gate.
The owning stream's run.py/core.py are deliberately not edited here.
"""
import math


def feature_days(panel, colleges=(), drafts=None, *, states=None):
    """Yield one feature DataFrame per date; never build the full record list.

    Pass an empty states dict to retain the fitted historical states. Consume
    the iterator completely before using them. This bounds OUTPUT memory only:
    State retains exact historical observations needed for its pooled priors.
    """
    import pandas as pd
    from models.props_round_1.core import State
    from models.props_round_1.data import STATS
    if states is None:
        states = {}
    states.update({s: State(s, list(colleges), drafts or {}) for s in STATS})
    for day, batch in panel.groupby('date', sort=True):
        records = batch.to_dict('records')
        out = []
        for r in records:
            p = states[r['sport']].project(r['pid'], r['team'], day, opponent=r.get('opponent'))
            assert p['features_asof'] < day
            f = {k: p[k] for k in ('sport','pid','team','date','features_asof','base_o','sd_o',
                'current_n','prior_n','total_n','position','verified_rookie','new_to_archive','prior_source',
                'three_pct','three_pct_var','college_asof','stale_history_days')}
            f.update(p['flags'])
            f.update(gid=r['gid'],name=r['name'],team_abbr=r['team_abbr'],
                     target_o=r['opportunity'],final_margin=r.get('final_margin'))
            for stat in STATS[r['sport']]:
                f['target_'+stat] = r[stat]
                f['rate_'+stat] = p['rates'][stat]
                f['line_'+stat] = math.floor(p['prior_mean'][stat])+.5
            out.append(f)
        for s, state in states.items():
            state.update([r for r in records if r['sport'] == s])
        yield pd.DataFrame(out)


def feature_schema():
    """Stable nullable schema across NBA/NHL and dates with no college profiles."""
    import pyarrow as pa
    text = ('sport','pid','team','date','features_asof','position','prior_source',
            'college_asof','gid','name','team_abbr')
    integer = ('current_n','prior_n','total_n','stale_history_days','b2b','bench',
               'volatile','sparse','role_change','returning','team_change')
    boolean = ('verified_rookie','new_to_archive')
    floating = ['base_o','sd_o','three_pct','three_pct_var','blowout_starter','target_o','final_margin']
    for stat in ('points','rebounds','assists','threes','pra','sog'):
        floating.extend((f'target_{stat}',f'rate_{stat}',f'line_{stat}'))
    return pa.schema([(n,pa.string()) for n in text] + [(n,pa.int64()) for n in integer]
        + [(n,pa.bool_()) for n in boolean] + [(n,pa.float64()) for n in floating])


def build_feature_parquet(panel, target, colleges=(), drafts=None, *, states=None):
    from .frames import write_parquet_batches
    return write_parquet_batches(feature_days(panel,colleges,drafts,states=states),
                                 target, schema=feature_schema())
