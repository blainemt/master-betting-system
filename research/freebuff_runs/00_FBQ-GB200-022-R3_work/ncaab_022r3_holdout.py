"""GB200-022-R3 single frozen holdout scoring pass (NCAAB only). Research only."""
import hashlib
import json
import sys
from pathlib import Path
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import ncaab_022r3_defs as D  # noqa: E402
from ncaab_022r3_discovery import boot_p, matched_contrast, bh_q  # noqa: E402

OUT = D.OUT
SEED = 20261230


def stats(df, mask, price_col='ask'):
    m = np.asarray(mask, bool)
    n = int(m.sum())
    if n == 0:
        return dict(hold_n=0, hold_hit=np.nan, hold_price=np.nan, hold_edge=np.nan,
                    hold_p_game=np.nan, hold_p_date=np.nan)
    hit = df['hit'].values.astype(float)
    price = df[price_col].values.astype(float)
    x = hit - price
    hm, pm = hit[m].mean(), price[m].mean()
    cg = df['cluster_game'].astype(str).values
    cd = df['cluster_date'].astype(str).values
    rng = np.random.default_rng(SEED)
    pg = boot_p(x[m], cg[m], rng)
    rng = np.random.default_rng(SEED + 1)
    pd_ = boot_p(x[m], cd[m], rng) if len(np.unique(cd[m])) >= 3 else np.nan
    return dict(hold_n=n, hold_hit=float(hm), hold_price=float(pm), hold_edge=float(hm - pm),
                hold_p_game=pg, hold_p_date=pd_)


def main():
    sha_saved = (OUT / 'frozen_rules.sha256').read_text().strip()
    txt = (OUT / 'frozen_rules.json').read_text()
    sha_now = hashlib.sha256(txt.encode()).hexdigest()
    assert sha_saved == sha_now, 'frozen rules hash mismatch'
    print('frozen hash verified:', sha_now)

    led = pd.read_csv(OUT / 'discovery_filters_ledger.csv')
    cled = pd.read_csv(OUT / 'discovery_contrasts_ledger.csv')

    u2h = D.load_u2(holdout=True)
    assert u2h['date_s'].min() >= '2026-12-28'
    u3h = D.load_u3(holdout=True)
    assert u3h['date_s'].min() >= '2026-12-28'
    u2h_m = D.u2_masks(u2h)
    u3h_m = D.u3_masks(u3h)
    px_h = D.u3_proxy_masks(u3h)
    # ensure no leakage: discovery frames had max date < 2026-12-28; holdout min >= 2026-12-28

    hrows = []
    for _, r in led.iterrows():
        v = r.to_dict()
        univ = v['universe']
        hk = v.get('hold_key')
        if isinstance(hk, float) and np.isnan(hk):
            hk = None
        if hk == '' or hk is None:
            hk = None
        st = None
        src = 'none'
        if univ == 'U2' and hk in u2h_m:
            st = stats(u2h, u2h_m[hk])
            src = 'U2_holdout'
        elif univ == 'U3' and hk in u3h_m:
            st = stats(u3h, u3h_m[hk])
            src = 'U3_holdout'
        elif univ == 'U1' and hk in px_h:
            st = stats(u3h, px_h[hk])
            src = 'U3_holdout_proxy'
        if st is None:
            st = dict(hold_n=np.nan, hold_hit=np.nan, hold_price=np.nan, hold_edge=np.nan,
                      hold_p_game=np.nan, hold_p_date=np.nan)
            src = 'none'
        st['hold_src'] = src
        st['hold_key_used'] = hk if hk is not None else ''
        hrows.append(st)

    hdf = pd.DataFrame(hrows)
    led = pd.concat([led.reset_index(drop=True), hdf], axis=1)

    verdicts = []
    for _, r in led.iterrows():
        if r['n'] < 20:
            verdicts.append('INCONCLUSIVE')
            continue
        if not bool(r['disc_qualified']):
            verdicts.append('NOT CONFIRMED')
            continue
        if r['universe'] == 'FS':
            verdicts.append('NOT CONFIRMED')
            continue
        if r['hold_src'] == 'none' or not np.isfinite(r['hold_n']) or r['hold_n'] < 20:
            verdicts.append('INCONCLUSIVE')
            continue
        if np.sign(r['hold_edge']) == np.sign(r['edge']):
            verdicts.append('CONFIRMED (AVOID)' if r['edge'] < 0 else 'CONFIRMED (KEEP)')
        else:
            verdicts.append('NOT CONFIRMED')
    led['verdict'] = verdicts

    # holdout contrast C5: U3 matched within-game spread side NO favorite minus underdog
    st5 = matched_contrast(u3h, u3h['kind'].eq('SPREAD') & u3h['side_u'].eq('NO') & u3h['is_fav'],
                           u3h['kind'].eq('SPREAD') & u3h['side_u'].eq('NO') & u3h['is_underdog'], ['gid'])
    hcl = pd.DataFrame([dict(
        contrast_id='C5', universe='U3',
        contrast='U3 holdout matched within-game spread side NO favorite minus underdog edge vs ASK',
        novelty='NEW: U3 multi-date holdout scoring of the favorite/underdog spread side-NO contrast.',
        **st5)])
    cled = pd.concat([cled, hcl], ignore_index=True, sort=False)

    # descriptive holdout pools (not tests): U2 band, U3 band, U1 proxy availability
    desc = {
        'U2_holdout_n': int(len(u2h)),
        'U2_holdout_dates': sorted(u2h['date_s'].unique().tolist()),
        'U3_holdout_n': int(len(u3h)),
        'U3_holdout_dates': sorted(u3h['date_s'].unique().tolist()),
        'proxy_counts': {k: int(np.asarray(v).sum()) for k, v in px_h.items()},
    }

    led.to_csv(OUT / 'final_ledger.csv', index=False)
    cled.to_csv(OUT / 'final_contrasts_ledger.csv', index=False)

    q = led[led['disc_qualified']]
    summary = {
        'n_filters': int(len(led)),
        'n_contrasts': int(len(cled)),
        'verdict_counts': led['verdict'].value_counts().to_dict(),
        'qualified_scored': [
            dict(variant_id=r['variant_id'], universe=r['universe'], rule=r['rule'],
                 disc_n=int(r['n']), disc_hit=float(r['hit']), disc_price=float(r['price']),
                 disc_edge=float(r['edge']), hold_src=r['hold_src'],
                 hold_n=(None if not np.isfinite(r['hold_n']) else int(r['hold_n'])),
                 hold_hit=(None if not np.isfinite(r['hold_hit']) else float(r['hold_hit'])),
                 hold_price=(None if not np.isfinite(r['hold_price']) else float(r['hold_price'])),
                 hold_edge=(None if not np.isfinite(r['hold_edge']) else float(r['hold_edge'])),
                 hold_p_cons=(None if not np.isfinite(r.get('hold_p_game', np.nan)) and not np.isfinite(r.get('hold_p_date', np.nan))
                              else float(np.nanmax([r.get('hold_p_game', np.nan), r.get('hold_p_date', np.nan)]))),
                 verdict=r['verdict'])
            for _, r in q.iterrows()
        ],
        'holdout_contrasts': hcl.to_dict('records'),
        'holdout_desc': desc,
    }
    (OUT / 'holdout_summary.json').write_text(json.dumps(summary, indent=1, default=str))

    print('=== HOLDOUT SUMMARY ===')
    print(json.dumps({k: v for k, v in summary.items() if k != 'holdout_contrasts'}, indent=1, default=str))
    print('\n=== QUALIFIED ROWS ===')
    cols = ['variant_id', 'universe', 'rule', 'n', 'hit', 'price', 'edge', 'hold_src',
            'hold_n', 'hold_hit', 'hold_price', 'hold_edge', 'verdict']
    print(q[cols].to_string(index=False))
    print('\n=== HOLDOUT CONTRASTS ===')
    print(hcl[['contrast_id', 'contrast', 'games', 'diff', 'p_game', 'p_date', 'a_mean', 'b_mean']].to_string(index=False))
    print('\n=== VERDICT COUNTS ===')
    print(led['verdict'].value_counts().to_string())


if __name__ == '__main__':
    main()
