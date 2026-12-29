"""Create compact audit tables/figure from saved forecasts, without refitting."""
import os
os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
import hashlib
import itertools
import json
import math
from pathlib import Path
import platform
import sys

import joblib
import numpy as np
import pandas as pd
import scipy
import sklearn

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from evaluate import wilson_lower


def write(name, value):
    (ROOT/name).write_text(json.dumps(value, indent=2, allow_nan=False)+'\n')


def main():
    test = pd.read_csv(ROOT/'test_predictions.csv.gz')
    scores = []
    for family, frame in test.groupby('family'):
        for scope, group in [('all_fixed_rungs', frame),
                              ('old_80_97_same_contracts', frame[(frame.old_p >= .8) & (frame.old_p < .97)])]:
            for column in ('old_p', 'raw_p', 'p'):
                if group.empty:
                    continue
                game = group.assign(error=(group[column]-group.hit)**2).groupby('game').agg(
                    brier=('error','mean'), p=(column,'mean'), hit=('hit','mean'))
                scores.append(dict(family=family, scope=scope, forecast=column, rows=len(group), games=len(game),
                                   brier=float(game.brier.mean()), mean_p=float(game.p.mean()),
                                   hit_rate=float(game.hit.mean())))
    pd.DataFrame(scores).to_csv(ROOT/'model_comparison.csv', index=False)
    safe = pd.read_csv(ROOT/'test_safe_legs.csv')
    safe_table = []
    for family in sorted(test.family.unique()):
        frame = safe[safe.family == family]
        n, hits = len(frame), int(frame.hit.sum())
        safe_table.append(dict(family=family, games=n, hits=hits, hit_rate=hits/n if n else None,
                               mean_p=float(frame.p.mean()) if n else None,
                               wilson_lower95=wilson_lower(hits,n),
                               status='no_live_quote_certification'))
    write('safe_rules_test.json', safe_table)
    pairs = []
    for first, second in itertools.combinations(sorted(safe.family.unique()), 2):
        a = safe[safe.family == first][['game','hit','p']]
        b = safe[safe.family == second][['game','hit','p']]
        pair = a.merge(b, on='game', suffixes=('_a','_b'))
        if len(pair) < 20:
            continue
        corr = pair[['hit_a','hit_b']].corr().iloc[0,1]
        pairs.append(dict(first=first, second=second, games=len(pair),
                          actual_joint=float((pair.hit_a*pair.hit_b).mean()),
                          independence_joint=float((pair.p_a*pair.p_b).mean()),
                          hit_correlation=float(corr) if math.isfinite(corr) else None,
                          limitation='descriptive same-game first-qualifier pairs; not simultaneous market/RFQ proof'))
    write('same_game_dependence.json', pairs)
    # This state threshold was inspected after the sealed test's primary metrics.
    # Report it as exploratory, never retrofit it into evidence_policy.json.
    exploratory = []
    for partition, frame in [('calibration', pd.read_csv(ROOT/'calibration_predictions.csv.gz')), ('test', test)]:
        selection = frame[(frame.family == 'win') & (frame.remaining <= 4) &
                          (frame.margin*frame.side >= 15)]
        if partition == 'calibration':
            selection = selection[selection.slate_date >= '2026-02-08']
        selection = selection.sort_values('elapsed', kind='stable').drop_duplicates('game')
        n, hits = len(selection), int(selection.hit.sum())
        exploratory.append(dict(rule='leader_by_15_with_at_most_4_minutes', partition=partition,
                                 games=n, hits=hits, hit_rate=hits/n if n else None,
                                 wilson_lower95=wilson_lower(hits,n),
                                 status='exploratory_after_primary_test_not_certified',
                                 executable_quote_evidence=False))
    write('exploratory_state_rule.json', exploratory)
    pricing = []
    for games in (3,4,8,12,15):
        for ask in (.85,.90):
            pricing.append(dict(games=games, ask_per_leg=ask, posted=ask**(-games),
                                net_at_maker_22pct=.22*ask**(-games)/1.07,
                                net_at_maker_70pct=.70*ask**(-games)/1.07,
                                net_at_maker_90pct=.90*ask**(-games)/1.07,
                                p_joint_92pct_independence=.92**games,
                                p_joint_unknown_dependence_lower=max(0.,1-games*.08)))
    pd.DataFrame(pricing).to_csv(ROOT/'pricing_scenarios.csv', index=False)
    try:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        table = pd.read_csv(ROOT/'test_reliability.csv')
        fig, axes = plt.subplots(2,4,figsize=(14,7), sharex=True,sharey=True)
        for ax, family in zip(axes.ravel(), sorted(test.family.unique())):
            group = table[(table.family == family) & (table.forecast == 'p') & (table.games >= 20) & (table.mean_p >= .8)].sort_values('mean_p')
            ax.plot([.75,1],[.75,1],color='#8a8a8a',linestyle='--',linewidth=1)
            ax.errorbar(group.mean_p, group.hit_rate,
                        yerr=[group.hit_rate-group.lower95, group.upper95-group.hit_rate],
                        fmt='o-', color='#136b69', capsize=2, linewidth=1.4)
            ax.set(title=family,xlim=(.75,1.005),ylim=(.65,1.01),xlabel='Model probability',ylabel='Observed hit rate')
            ax.grid(alpha=.15)
        axes.ravel()[-1].axis('off')
        fig.suptitle('Held-out March–April 2026: reliability by independent game blocks\nOnly bins with at least 20 games shown; intervals are descriptive bootstrap intervals')
        fig.tight_layout()
        fig.savefig(ROOT/'reliability.png',dpi=160)
        plt.close(fig)
    except ImportError:
        pass
    files = ['states.jsonl.gz','model.joblib','history_manifest.json','replay_quality.json',
             'summary.json','evidence_policy.json','capture_audit.json','captured_legs.json',
             'nov2_settlements.json','nov2_comparison.csv','calibration_reliability.csv',
             'test_reliability.csv','calibration_safe_legs.csv','test_safe_legs.csv',
             'minutes_summary.json','model_comparison.csv','safe_rules_test.json',
             'same_game_dependence.json','exploratory_state_rule.json','pricing_scenarios.csv']
    write('artifact_manifest.json', dict(python=platform.python_version(), numpy=np.__version__,
          scipy=scipy.__version__, sklearn=sklearn.__version__, joblib=joblib.__version__,
          files={name:dict(bytes=(ROOT/name).stat().st_size,
                           sha256=hashlib.sha256((ROOT/name).read_bytes()).hexdigest()) for name in files},
          predictions='Full prediction CSVs and raw PBP retained locally; regenerate with evaluate.py/fetch_history.py.',
          accepted=False, order_ready=False))
    print('Saved comparison, safe-rule intervals, dependence, pricing, and artifact manifest.')


if __name__ == '__main__':
    main()
