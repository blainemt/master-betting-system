"""Research-only, price-free NBA winner extension; no inputs are loaded implicitly.

The caller supplies verified team-game and injury records. No live system calls,
data fetching, predictions, or scoring happen at import time.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

STATUSES = ("out", "doubtful", "questionable", "probable", "available")
BASE_FEATURES = (
    "elo_difference", "adjusted_form_difference", "home_rest", "away_rest",
    "home_b2b", "away_b2b", "home_travel_miles", "away_travel_miles", "neutral",
)


def _utc(series: pd.Series) -> pd.Series:
    # Reject naive timestamps; interpreting local time as UTC leaks information.
    def parse(value):
        x = pd.Timestamp(value)
        if pd.isna(x) or x.tzinfo is None:
            raise ValueError("timestamps must be present and timezone-aware")
        return x.tz_convert("UTC")
    return series.map(parse)


def injury_features(games: pd.DataFrame, reports: pd.DataFrame,
                    entries: pd.DataFrame) -> pd.DataFrame:
    """Select latest fully received report for each game and team before decision.

    Reports are identified per (game_id, team, report_id), with published_at,
    received_at and complete. Entries contain report_id, verified stable player_id
    and one of STATUSES. A complete report may have zero entries. Missing or
    incomplete reports produce NaN counts plus a coverage flag, never zero counts.
    Each supplied entry must be identity-verified by the caller. The report ID must
    be globally unique. Returns one row per input game in the same order.
    """
    g = games.copy(); r = reports.copy(); e = entries.copy()
    if g.game_id.isna().any() or g.game_id.duplicated().any():
        raise ValueError("game IDs must be present and unique")
    if r.report_id.isna().any() or r.report_id.duplicated().any():
        raise ValueError("report IDs must be globally unique")
    if g[['home_team', 'away_team']].isna().any().any() or (g.home_team == g.away_team).any():
        raise ValueError("game teams must be present and distinct")
    for col in ('decision_at', 'start_at'):
        g[col] = _utc(g[col])
    if (g.decision_at >= g.start_at).any():
        raise ValueError("decision must be strictly before scheduled start")
    for col in ('published_at', 'received_at'):
        r[col] = _utc(r[col])
    if not r.complete.isin([True, False]).all():
        raise ValueError("report completeness must be explicitly boolean")
    if e[['report_id', 'player_id', 'status']].isna().any().any():
        raise ValueError("entries require report, verified player and status")
    if not e.report_id.isin(r.report_id).all():
        raise ValueError("entry references unknown report")
    if e.duplicated(['report_id', 'player_id']).any():
        raise ValueError("ambiguous player status within a report")
    if not e.status.isin(STATUSES).all():
        raise ValueError("unknown injury status")
    output = []
    for game in g.itertuples(index=False):
        row = {'game_id': game.game_id}
        for side, team in [('home', game.home_team), ('away', game.away_team)]:
            # Later incomplete reports do not authorize treating an older report
            # as current: choose latest report first, then assess completeness.
            eligible = r[(r.game_id == game.game_id) & (r.team == team)
                         & (r.published_at <= game.decision_at)
                         & (r.received_at <= game.decision_at)]
            if eligible.empty:
                chosen = None
            else:
                latest = eligible.published_at.max()
                candidates = eligible[eligible.published_at == latest]
                if len(candidates) != 1:
                    raise ValueError("ambiguous latest report")
                chosen = candidates.iloc[0]
            covered = chosen is not None and bool(chosen['complete'])
            row[f'{side}_injury_covered'] = int(covered)
            for status in STATUSES:
                row[f'{side}_{status}'] = (int(((e.report_id == chosen.report_id)
                                                & (e.status == status)).sum())
                                             if covered else np.nan)
        output.append(row)
    return pd.DataFrame(output)


def walk_forward(games: pd.DataFrame, *, min_train: int = 500) -> pd.DataFrame:
    """Date-batched fits using only completed earlier-date games.

    Caller supplies BASE_FEATURES and injury_features, game_date (local slate
    date), decision_at, start_at, final_at, and home_win. It must establish all
    base features were actually available by decision_at and exclude sealed or
    closed samples. No feature uses prices. This routine deliberately does not
    read outcomes from disk or calculate performance.
    """
    d = games.copy()
    if d.game_id.isna().any() or d.game_id.duplicated().any():
        raise ValueError("game IDs must be unique")
    if min_train < 2:
        raise ValueError("min_train must be at least two")
    for col in ('decision_at', 'start_at', 'final_at'):
        d[col] = _utc(d[col])
    if (d.decision_at >= d.start_at).any() or (d.final_at < d.start_at).any():
        raise ValueError("invalid decision, start, or final time")
    if not d.home_win.isin([0, 1]).all():
        raise ValueError("home_win must be a final binary result")
    dates = pd.to_datetime(d.game_date, errors='raise').dt.date
    if dates.isna().any():
        raise ValueError("game dates required")
    features = list(BASE_FEATURES) + [f'{side}_{name}' for side in ('home', 'away')
                                     for name in ('injury_covered', *STATUSES)]
    if np.isinf(d[features].to_numpy(dtype=float)).any():
        raise ValueError("infinite features")
    rows = []
    for date in sorted(dates.unique()):
        test = dates == date
        # One date-wide cutoff ensures every prediction sees an identical set of
        # completed prior games, even when a prior game ended after midnight.
        cutoff = d.loc[test, 'decision_at'].min()
        train = (dates < date) & (d.final_at < cutoff)
        if train.sum() < min_train or d.loc[train, 'home_win'].nunique() != 2:
            continue
        model = make_pipeline(SimpleImputer(strategy='constant', fill_value=0, add_indicator=True),
                              StandardScaler(), LogisticRegression(C=1, max_iter=1000))
        model.fit(d.loc[train, features], d.loc[train, 'home_win'])
        p = model.predict_proba(d.loc[test, features])[:, 1]
        rows.extend({'game_id': gid, 'home_win_probability': float(prob),
                     'training_games': int(train.sum())}
                    for gid, prob in zip(d.loc[test, 'game_id'], p))
    return pd.DataFrame(rows, columns=['game_id', 'home_win_probability', 'training_games'])
