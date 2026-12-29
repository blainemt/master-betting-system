"""Review current real-line labs and paper gates without refitting synthetic tests."""
import json
import sqlite3
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'data/iteration'


def main():
    edge=json.loads((ROOT/'research/edge_lab/results_r14.json').read_text())
    score=json.loads((OUT/'pick_scorecard.json').read_text())
    clues=json.loads((OUT/'signal_refits_2026-11-12.json').read_text())
    c=sqlite3.connect(f'file:{ROOT}/data/odds_hist.db?mode=ro',uri=True)
    tables=[r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")]
    real={}
    for table in tables:
        cols={r[1] for r in c.execute(f'PRAGMA table_info("{table}")')}
        if 'sport_key' in cols:
            real[table]=[dict(sport=r[0],n=r[1]) for r in c.execute(f'SELECT sport_key,count(*) FROM "{table}" GROUP BY sport_key')]
        else:
            real[table]=dict(n=c.execute(f'SELECT count(*) FROM "{table}"').fetchone()[0])
    paper={k:v.get('paper_review',{}) for k,v in score['groups']['angle'].items() if k.startswith('paper:')}
    doc=dict(date='2026-11-12',r14=dict(go=edge.get('go'),fdr_discoveries=edge.get('fdr_discoveries'),
        survivors=edge.get('survivors'),promoted=edge.get('promoted'),flags=edge.get('flags')),
        forward=json.loads((ROOT/'research/edge_lab/r7_forward/grade_status.json').read_text()),
        snapshot_clues=dict(eligible=clues['eligible'],evaluated=clues['evaluated'],
            diagnostic_bh_survivors=sum(r['diagnostic_bh_survivor'] for r in clues['results']),
            all_confirmation_metrics_better=sum(r['all_confirmation_metrics_better'] for r in clues['results']),promoted=False),
        paper_reviews=paper,real_lines=real,new_edge=False,synthetic_lines_used_for_promotion=False,
        note='Fresh earlier-slate snapshot refits and current paper-ledger gates. R14 is retained real-line evidence; its research hypotheses are not retried on the same holdout. No synthetic result used for promotion. Forward monitor has too few independent games for certification.')
    (OUT/'angles_review_2026-11-12.json').write_text(json.dumps(doc,indent=2)+'\n')
    print(json.dumps(doc,indent=2))


if __name__=='__main__':main()
