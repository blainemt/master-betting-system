#!/usr/bin/env python3
"""Pure identity checks for previously captured nested-market objects.

No file or network access. This is an additional pre-grading check, not a
substitute for preregistered matching, provenance, depth or settlement gates.
Call only with objects whose release/inspection is already authorized.
"""
import re
from collections import Counter


def norm(value):
    return re.sub(r'[^a-z0-9]', '', str(value).casefold())


def inspect_winners(event, expected_event_ticker):
    """Return (ticker -> normalized team, sorted failure codes). Fail closed."""
    issues = set()
    if not isinstance(event, dict):
        return {}, ['event_not_object']
    if event.get('event_ticker') != expected_event_ticker:
        issues.add('event_ticker_mismatch')
    markets = event.get('markets')
    if not isinstance(markets, list):
        return {}, sorted(issues | {'markets_not_list'})
    tickers = []
    names = []
    for m in markets:
        if not isinstance(m, dict):
            issues.add('market_not_object')
            continue
        if m.get('status') not in ('active', 'open'):
            continue
        ticker, name = m.get('ticker'), norm(m.get('yes_sub_title', ''))
        if not isinstance(ticker, str) or not ticker.startswith(expected_event_ticker + '-'):
            issues.add('ticker_prefix_mismatch')
            continue
        if m.get('event_ticker') != expected_event_ticker:
            issues.add('market_event_ticker_missing_or_mismatch')
        if not name:
            issues.add('empty_team')
        tickers.append(ticker)
        names.append(name)
    if len(tickers) != 2:
        issues.add('active_winner_count_not_two')
    if any(n > 1 for n in Counter(tickers).values()):
        issues.add('duplicate_ticker')
    if any(n > 1 for n in Counter(names).values()):
        issues.add('duplicate_team_name')
    if issues:
        return {}, sorted(issues)
    return dict(zip(tickers, names)), []


def inspect_selected(event, expected_event_ticker, chosen_ticker, chosen_team):
    """Check chosen ticker resolves uniquely to the asserted normalized team."""
    identities, issues = inspect_winners(event, expected_event_ticker)
    if issues:
        return issues
    if chosen_ticker not in identities:
        return ['chosen_ticker_missing']
    if identities[chosen_ticker] != norm(chosen_team):
        return ['chosen_team_ticker_mismatch']
    return []
