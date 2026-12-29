"""Read-only point-in-time cache access. Missing timestamps are unavailable."""
from pathlib import Path
import argparse
import pandas as pd

CACHE = Path(__file__).resolve().parents[1] / 'data/projection_cache'
# Explicit historical features only: current-game outcomes and grading columns
# in these caches must never become model inputs.
FEATURES = ('rest prior_depth prior_strength prior_rotation_absences strength_differential '
            'missed_previous player_rest back_to_back opp_ewm3 opp_ewm5 opp_ewm10 '
            'starter_ewm5 snap_pct_ewm5 offense_snaps_ewm5 target_share_ewm5 '
            'air_yards_share_ewm5 wopr_ewm5 pass_rate_ewm5 route_proxy_ewm5 '
            'pp_toi_ewm5 pp_points_ewm5 pp_unit_ewm5 shifts_ewm5 opp_last5 '
            'role_change rate_raw rate_num rate_den rate_eb o_last5 o_ewma3 '
            'o_ewma5 o_ewma10 o_ridge o_xgb r_ewma r_ridge r_xgb').split()


def _start(d):
    return pd.to_datetime(d['game_start'] if 'game_start' in d else d['date'], utc=True, errors='coerce')


def _status(d):
    start = _start(d)
    known = start.notna()
    late = pd.Series(False, index=d.index)
    for col in ['asof'] + (['team_asof'] if 'team_asof' in d else []):
        stamp = pd.to_datetime(d[col], utc=True, errors='coerce') if col in d else pd.Series(pd.NaT, index=d.index, dtype='datetime64[ns, UTC]')
        known &= stamp.notna()
        late |= stamp.ge(start)
    return known & ~late, late


def audit_frame(d, strict=True):
    valid, late = _status(d)
    report = dict(rows=len(d), violations=int(late.sum()), available_rows=int(valid.sum()),
                  unavailable_rows=int((~valid & ~late).sum()),
                  coverage=float(valid.mean()) if len(d) else 0.,
                  features=[c for c in FEATURES if c in d],
                  date_range=[str(d['date'].min()), str(d['date'].max())] if len(d) else [])
    if strict:
        assert report['violations'] == 0, f'feature leakage: {report}'
    return report


class FeatureStore:
    def __init__(self, sport, stat, cache_dir=CACHE):
        self.frames = {kind: pd.read_pickle(Path(cache_dir) / f'{sport}_{stat}_{kind}.pkl')
                       for kind in ('predictions', 'scored')
                       if (Path(cache_dir) / f'{sport}_{stat}_{kind}.pkl').exists()}
        if not self.frames:
            raise FileNotFoundError(f'no cache for {sport}/{stat}')
        self.registry = {}

    def asof(self, date, kind='predictions'):
        """Eligible games through date; returns identities + declared features only.

        Never exposes outcomes, current-game box stats, or grading probabilities.
        Registered functions receive only this safe frame.
        """
        raw = self.frames[kind]
        valid, _ = _status(raw)
        valid &= _start(raw).le(pd.to_datetime(date, utc=True))
        cols = [c for c in ['gid', 'pid', 'date', 'game_start', 'team', 'opp', 'home',
                            'asof', 'team_asof'] + FEATURES if c in raw]
        d = raw.loc[valid, cols].copy()
        for name, (func, available_at) in self.registry.items():
            stamp = pd.to_datetime(raw.loc[valid, available_at], utc=True, errors='coerce')
            if (stamp.isna() | stamp.ge(_start(raw.loc[valid]))).any():
                raise ValueError(f'{name}: unavailable at game start')
            d[name] = func(d.copy())
        return d

    def register_feature(self, name, func, available_at):
        """Declare the cache column holding each feature's availability timestamp."""
        if not isinstance(available_at, str) or not available_at or not callable(func):
            raise ValueError('callable and availability timestamp column required')
        if name in FEATURES or name in self.registry or any(name in d for d in self.frames.values()):
            raise ValueError('feature name already exists')
        for d in self.frames.values():
            if available_at not in d:
                raise ValueError(f'missing availability column: {available_at}')
            stamp = pd.to_datetime(d[available_at], utc=True, errors='coerce')
            if (stamp.isna() | _start(d).isna() | stamp.ge(_start(d))).any():
                raise ValueError(f'{name}: unavailable at game start')
        self.registry[name] = (func, available_at)

    def audit(self):
        return {kind: audit_frame(d) for kind, d in self.frames.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--audit', action='store_true', required=True)
    parser.parse_args()
    violations = 0
    for path in sorted(CACHE.glob('*.pkl')):
        if path.name.endswith(('_predictions.pkl', '_scored.pkl')):
            r = audit_frame(pd.read_pickle(path), strict=False)
            violations += r['violations']
            print(f"{path.name}: rows={r['rows']} violations={r['violations']} "
                  f"coverage={r['coverage']:.4f} unavailable={r['unavailable_rows']} "
                  f"dates={'..'.join(r['date_range'])}")

    if violations:
        print(f'FAIL: {violations} raw-cache timestamp violations; asof() excludes these rows.')
        raise SystemExit(1)


if __name__ == '__main__':
    main()
