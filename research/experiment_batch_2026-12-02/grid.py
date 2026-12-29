"""Cell-grid protocol (E2, E3): pick top-3 train cells with mean r>0 (n_train>=200, >=25 train games), score on CHECK."""
from common import *
def run(S, cellcols, seed, label, sample_id, rnd_id, min_n=200, min_games=25, topk=3):
    S = S.copy(); S['cell'] = S[cellcols].astype(str).agg('|'.join, axis=1)
    tab = []
    for c, T in S.groupby('cell'):
        tr, ck, ba = T[T.win == 'train'], T[T.win == 'check'], T[T.win == 'barred']
        rec = dict(cell=c, train_n=len(tr), train_games=tr.game.nunique(), train_mean_r=rnd(tr.r.mean()) if len(tr) else None,
                   check_n=len(ck), check_mean_r=rnd(ck.r.mean()) if len(ck) else None, barred_n=len(ba), barred_mean_r=rnd(ba.r.mean()) if len(ba) else None)
        tab.append(rec)
    tab = pd.DataFrame(tab)
    elig = tab[(tab.train_n >= min_n) & (tab.train_games >= min_games)].sort_values('train_mean_r', ascending=False)
    picked = elig[elig.train_mean_r > 0].head(topk)
    res = dict(label=label, cells_total=len(tab), cells_eligible=len(elig), picked=[])
    ps = []; boots = []
    for c in picked.cell:
        T = S[S.cell == c]; b = boot(T[T.win == 'check'], seed=seed); bb = boot(T[T.win == 'barred'], seed=seed); boots.append((c, b, bb)); ps.append(b['p'] if b else 1.0)
    hp = holm(ps) if ps else []
    for (c, b, bb), h in zip(boots, hp):
        rec = dict(cell=c, train=picked[picked.cell == c].iloc[0].to_dict(), check=({k: rnd(v) if isinstance(v, float) else v for k, v in b.items()} if b else None), holm_p_check=rnd(h),
                   barred=({k: rnd(v) if isinstance(v, float) else v for k, v in bb.items()} if bb else None))
        rec['verdict'] = ('CANDIDATE (TOO SHORT, paper only)' if b and b['lo'] > 0 and h < .05 else 'DEAD (check CI includes/below 0 or not Holm-significant)')
        res['picked'].append(rec)
        if b: ledger(sample_id, rnd_id, f'check_mean_r_{c}', b['mean'], b['lo'], b['hi'], b['n'])
    if not len(picked): res['note'] = 'no eligible cell had train mean r > 0'
    # control: pooled all eligible cells, train vs check
    for w in ('train', 'check', 'barred'):
        T = S[S.cell.isin(elig.cell) & (S.win == w)]; b = boot(T, seed=seed)
        res[f'pooled_eligible_cells|{w}'] = {k: rnd(v) if isinstance(v, float) else v for k, v in b.items()} if b else None
    res['table'] = tab.sort_values('train_mean_r', ascending=False).to_dict('records')
    return res
