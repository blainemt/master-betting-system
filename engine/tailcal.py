"""TAILCAL (research/engine/PREREG_TAILCAL.md): reliability of the *served* production distributions at real and ladder strikes,
and a per-market beta tail calibrator. `python3 -m engine.tailcal` writes research/engine/TAILCAL.md and data/engine/tail_calibrator.json."""
import json, pickle, sys
from datetime import datetime, timezone
import numpy as np
import pandas as pd
from engine.calibrate import BetaCalibration
from engine.data import ROOT, quotes
from sklearn.isotonic import IsotonicRegression

MARKETS = {'nba': ['player_points', 'player_rebounds', 'player_assists', 'player_threes'],
           'nhl': ['player_shots_on_goal', 'player_points']}
SIDE_BUCKETS = [(.5, .6), (.6, .7), (.7, .8), (.8, .9), (.9, .95), (.95, 1.0001)]
DIST_BUCKETS = [(0, .5), (.5, 1), (1, 2), (2, np.inf)]
OUT = ROOT / 'data/engine/tail_calibrator.json'


def bundle(lg, market):
    here = ROOT / 'models/v2' / lg
    for p in (str(here), str(ROOT / 'models/v2/market')):
        if p not in sys.path: sys.path.insert(0, p)
    return pickle.load(open(here / 'artifacts/v3' / f'{market}.pkl', 'rb'))


def oof(lg, market, family):
    rows = []
    for season, kind in (('A', 'cv'), ('B', 'holdout')):
        z = np.load(ROOT / f'models/v2/{lg}/artifacts/v3/{market}_{kind}.npz', allow_pickle=True)
        rows.append(pd.DataFrame(dict(id=z[family + '_id'], date=z[family + '_date'], mu=z[family + '_mean'],
                                      y=z[family + '_target'], season=season)))
    d = pd.concat(rows, ignore_index=True)
    d = d[np.isfinite(d.mu) & np.isfinite(d.y) & (d.mu > 0)]
    return d.drop_duplicates('id', keep='last').reset_index(drop=True)


def ladder(d, b):
    sd = np.sqrt(np.maximum(d.mu + d.mu ** 2 / b.dist.params(d.mu.to_numpy()), 1e-9))
    top = np.ceil(d.mu + 6 * sd).astype(int)
    rep = np.repeat(np.arange(len(d)), top + 1)
    k = np.concatenate([np.arange(t + 1) for t in top])
    x = d.iloc[rep].reset_index(drop=True)
    x['line'] = k + .5; x['sd'] = sd.to_numpy()[rep]
    return x


def actual(d, b, lg, market):
    q = quotes(lg)
    q = q[q.market == market].groupby(['gid', 'pid', 'line'], as_index=False).agg(p_mkt=('p_over_nv', 'median'), books=('book', 'nunique'))
    q['id'] = q.gid.astype(str) + ':' + q.pid.astype(str)
    x = d.merge(q[['id', 'line', 'p_mkt', 'books']], on='id')
    x['sd'] = np.sqrt(x.mu + x.mu ** 2 / b.dist.params(x.mu.to_numpy()))
    return x


def score(x, b):
    x = x.copy()
    x['p'] = np.clip(b.dist.sf(x.line.to_numpy(), x.mu.to_numpy()), 1e-6, 1 - 1e-6)
    x['over'] = (x.y > x.line).astype(int)
    x['dist'] = (x.line - x.mu).abs() / x.sd
    return x


def table(x, col):
    side = x[col] >= .5; ps = np.where(side, x[col], 1 - x[col]); hit = np.where(side, x.over, 1 - x.over)
    out = []
    for lo, hi in SIDE_BUCKETS:
        ix = (ps >= lo) & (ps < hi)
        out.append(dict(bucket=f'{lo:.2f}-{min(hi, 1):.2f}', n=int(ix.sum()), games=int(x.id[ix].str.split(':').str[0].nunique()),
                        mean_p=float(ps[ix].mean()) if ix.any() else None, hit=float(hit[ix].mean()) if ix.any() else None))
    return out


def by_distance(x, col):
    out = []
    for lo, hi in DIST_BUCKETS:
        z = x[(x.dist >= lo) & (x.dist < hi)]
        side = z[col] >= .5; ps = np.where(side, z[col], 1 - z[col]); hit = np.where(side, z.over, 1 - z.over)
        out.append(dict(bucket=f'{lo}-{hi}', n=len(z), mean_p=float(ps.mean()) if len(z) else None, hit=float(hit.mean()) if len(z) else None))
    return out


def err(rows, names=('0.80-0.90', '0.90-0.95', '0.95-1.00')):
    return {r['bucket']: (None if r['hit'] is None else abs(r['hit'] - r['mean_p'])) for r in rows if r['bucket'] in names}


def run():
    results = {}; live = {}
    for lg, markets in MARKETS.items():
        sel = json.loads((ROOT / f'models/v2/{lg}/results.json').read_text())['markets']
        for market in markets:
            b = bundle(lg, market); family = b.family
            d = oof(lg, market, family)
            lad = score(ladder(d, b), b); act = score(actual(d, b, lg, market), b)
            A = lad[lad.season == 'A']
            cal = BetaCalibration().fit(A.p.to_numpy(), A.over.to_numpy())
            iso = IsotonicRegression(out_of_bounds='clip', y_min=1e-4, y_max=1 - 1e-4).fit(A.p.to_numpy(), A.over.to_numpy())
            res = dict(family=family, served_chosen=sel.get(market, {}).get('chosen'), rows=len(d),
                       seasons={s: [str(d[d.season == s].date.min()), str(d[d.season == s].date.max())] for s in 'AB'},
                       beta_coef=cal.coef_.tolist(), sets={})
            Aa = act[act.season == 'A']
            bs = BetaCalibration().fit(Aa.p.to_numpy(), Aa.over.to_numpy()) if len(Aa) else None
            mb = MarketBlend().fit(Aa.p.to_numpy(), Aa.p_mkt.to_numpy(), Aa.over.to_numpy()) if len(Aa) else None
            res['book_strike_coef'] = None if bs is None else bs.coef_.tolist()
            res['market_blend_coef'] = None if mb is None else mb.coef_.tolist()
            for name, x in (('ladder', lad), ('actual', act)):
                B = x[x.season == 'B'].copy()
                if B.empty: res['sets'][name] = None; continue
                B['p_beta'] = cal.predict(B.p.to_numpy()); B['p_iso'] = iso.predict(B.p.to_numpy())
                raw, beta, isot = table(B, 'p'), table(B, 'p_beta'), table(B, 'p_iso')
                extra = {}
                if name == 'actual' and bs is not None:
                    B['p_bs'] = bs.predict(B.p.to_numpy()); B['p_mb'] = mb.predict(B.p.to_numpy(), B.p_mkt.to_numpy())
                    extra = dict(book_strike=table(B, 'p_bs'), market_blend=table(B, 'p_mb'), market=table(B, 'p_mkt'),
                                 tail_err_book_strike=err(table(B, 'p_bs')), tail_err_market_blend=err(table(B, 'p_mb')),
                                 logloss=dict(raw=ll(B.over, B.p), market=ll(B.over, B.p_mkt), book_strike=ll(B.over, B.p_bs), market_blend=ll(B.over, B.p_mb)))
                res['sets'][name] = dict(n=len(B), raw=raw, beta=beta, isotonic=isot, **extra,
                                         distance_raw=by_distance(B, 'p'), distance_beta=by_distance(B, 'p_beta'),
                                         tail_err_raw=err(raw), tail_err_beta=err(beta))
            e_raw = res['sets']['ladder']['tail_err_raw']; e_cal = res['sets']['ladder']['tail_err_beta']
            ok = all(e_cal.get(k) is None or e_raw.get(k) is None or e_cal[k] < e_raw[k] for k in e_raw)
            res['accepted'] = bool(ok)
            sa = res['sets'].get('actual') or {}
            def better(k):  # Addendum B: season-B log loss on actual strikes below raw
                lls = sa.get('logloss') or {}
                return k in lls and lls[k] < lls['raw']
            res['accepted_book_strike'] = better('book_strike'); res['accepted_market_blend'] = better('market_blend')
            entry = {}
            if res['accepted_book_strike']:
                entry['book_strike'] = dict(method='beta', coef=BetaCalibration().fit(act.p.to_numpy(), act.over.to_numpy()).coef_.tolist(), n=len(act))
            if res['accepted_market_blend']:
                entry['market_blend'] = dict(method='logit_blend', coef=MarketBlend().fit(act.p.to_numpy(), act.p_mkt.to_numpy(), act.over.to_numpy()).coef_.tolist(), n=len(act))
            if ok:
                full = BetaCalibration().fit(lad.p.to_numpy(), lad.over.to_numpy())
                entry['ladder'] = dict(method='beta', coef=full.coef_.tolist(), family=family, fit_seasons=res['seasons'],
                                              n=len(lad), validated_on='season B ladder (fit A only)')
            if entry: live[f'{lg}|{market}'] = dict(family=family, fit_seasons=res['seasons'], **entry)
            results[f'{lg}|{market}'] = res
            print(lg, market, family, 'ladder', ok, 'book_strike', res['accepted_book_strike'], 'market_blend', res['accepted_market_blend'], sa.get('logloss'), flush=True)
    payload = dict(version='tailcal_v1', generated=datetime.now(timezone.utc).isoformat(), prereg='research/engine/PREREG_TAILCAL.md',
                   note='P(over) -> expit(a*ln p - b*ln(1-p) + c); apply to raw served P(over), keep raw.', markets=live)
    OUT.write_text(json.dumps(payload, indent=1))
    (ROOT / 'data/engine/tailcal_results.json').write_text(json.dumps(results, indent=1))
    write_md(results)
    return results


def ll(y, p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6); y = np.asarray(y)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log1p(-p)))


class MarketBlend:
    """y_over ~ a*logit(p_model) + b*logit(p_market) + c (logistic, unpenalized)."""
    @staticmethod
    def _x(p, m):
        from scipy.special import logit
        p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6); m = np.clip(np.asarray(m, float), 1e-6, 1 - 1e-6)
        return np.column_stack([logit(p), logit(m), np.ones(len(p))])
    def fit(self, p, m, y):
        from scipy.optimize import minimize
        from scipy.special import expit
        x = self._x(p, m); y = np.asarray(y)
        f = minimize(lambda t: np.mean(np.logaddexp(0, x @ t) - y * (x @ t)), [0., 1., 0.], jac=lambda t: x.T @ (expit(x @ t) - y) / len(y), method='L-BFGS-B')
        self.coef_ = f.x; return self
    def predict(self, p, m):
        from scipy.special import expit
        return expit(self._x(p, m) @ self.coef_)


def fmt(v, pct=True):
    return '—' if v is None else (f'{100 * v:.1f}%' if pct else str(v))


def write_md(results):
    L = ['# TAILCAL — are the served model\'s 80/90/95% legs real?', '',
         'Prereg: research/engine/PREREG_TAILCAL.md. Season A = 2024-25 (calibrator fit), season B = 2025-26 (out of sample). '
         'Served production distribution applied to out-of-fold means. Ladder = every half-point strike (alt/Kalshi/Dabble tails); '
         'actual = strikes books really hung (data/odds_hist.db). Hit = how often the more-likely side won. '
         'Rows within one player-game are dependent (ladder rows especially); N is not independent bets.', '']
    for key, r in results.items():
        L += [f'## {key} ({r["family"]}) — ladder calibrator {"accepted" if r["accepted"] else "not needed (ladder already calibrated)"}; exposed at book strikes: {", ".join(k for k in ("book_strike", "market_blend") if r.get("accepted_" + k)) or "none"}', '']
        for name in ('ladder', 'actual'):
            s = r['sets'].get(name)
            if not s: continue
            L += [f'**{name} strikes, season B (N={s["n"]})**', '', '| Side bucket | N | Raw p | Raw hit | Beta p | Beta hit | Isotonic p | Iso hit |', '|---|---:|---:|---:|---:|---:|---:|---:|']
            for a, b, c in zip(s['raw'], s['beta'], s['isotonic']):
                L.append(f'| {a["bucket"]} | {a["n"]} | {fmt(a["mean_p"])} | {fmt(a["hit"])} | {fmt(b["mean_p"])} | {fmt(b["hit"])} | {fmt(c["mean_p"])} | {fmt(c["hit"])} |')
            L += ['', '| Strike distance (sd) | N | Raw p | Hit | Beta p | Hit |', '|---|---:|---:|---:|---:|---:|']
            for a, b in zip(s['distance_raw'], s['distance_beta']):
                L.append(f'| {a["bucket"]} | {a["n"]} | {fmt(a["mean_p"])} | {fmt(a["hit"])} | {fmt(b["mean_p"])} | {fmt(b["hit"])} |')
            if s.get('book_strike'):
                L += ['', '| Side bucket | Book-strike cal p | hit | Market-blend p | hit | Market no-vig p | hit |', '|---|---:|---:|---:|---:|---:|---:|']
                for a, b, c in zip(s['book_strike'], s['market_blend'], s['market']):
                    L.append(f'| {a["bucket"]} | {fmt(a["mean_p"])} ({a["n"]}) | {fmt(a["hit"])} | {fmt(b["mean_p"])} ({b["n"]}) | {fmt(b["hit"])} | {fmt(c["mean_p"])} ({c["n"]}) | {fmt(c["hit"])} |')
                L += ['', 'Log loss (season B actual strikes): ' + ', '.join(f'{k} {v:.4f}' for k, v in s['logloss'].items())]
            L.append('')
        L += [f'Accepted: ladder={r["accepted"]}, book_strike={r.get("accepted_book_strike")}, market_blend={r.get("accepted_market_blend")}; '
              f'market_blend coef (logit model, logit market, const) = {r.get("market_blend_coef")}', '']
    (ROOT / 'research/engine/TAILCAL.md').write_text('\n'.join(L))


if __name__ == '__main__':
    run()
