"""Timestamp and exposure boundaries for the paper-only W31 replay."""
import importlib.util
from pathlib import Path
from datetime import datetime

spec = importlib.util.spec_from_file_location('w31_injury', Path(__file__).resolve().parents[1] / 'research/loop_runs/wave29plus_2026-10-29/w31_injury.py')
w31 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(w31)

def test_archive_publication_after_decision_is_unavailable():
    row = dict(day='2025-01-15', team='A', name='star', status='Out', detail='', available='2025-01-15T17:30:00-05:00', source='archive')
    status = w31.Status([row], [])
    assert status.at('2025-01-15', 'A', datetime.fromisoformat('2025-01-15T17:00:00-05:00'))[1] is False
    assert status.at('2025-01-15', 'A', datetime.fromisoformat('2025-01-15T18:00:00-05:00'))[0]['star']['status'] == 'Out'

def test_snapshot_ingestion_and_stale_day_are_respected():
    row = dict(team='A', name='star', status='Out', detail='', available='2026-10-22T23:00:00+00:00', source='snapshot')
    status = w31.Status([], [row])
    assert not status.at('2026-10-22', 'A', datetime.fromisoformat('2026-10-22T22:59:00+00:00'))[1]
    assert status.at('2026-10-22', 'A', datetime.fromisoformat('2026-10-22T23:01:00+00:00'))[1]
    assert not status.at('2026-10-23', 'A', datetime.fromisoformat('2026-10-23T23:01:00+00:00'))[1]

def test_missing_or_questionable_teammate_is_never_inferred_out():
    own=dict(pid='1',position='G')
    rot=[dict(pid='2',name='star',position='G',starter=True),dict(pid='1',name='own',position='G',starter=True)]
    assert w31.exposure(own,rot,{}) == [0,0]
    assert w31.exposure(own,rot,{'star':dict(status='Questionable',detail='')}) == [0,0]
    assert w31.exposure(own,rot,{'star':dict(status='Out',detail='G League - assignment')}) == [0,0]
    assert w31.exposure(own,rot,{'star':dict(status='Out',detail='ankle')}) == [1,1]

def test_return_clears_both_absence_features_and_own_out_is_excluded():
    own=dict(pid='1',position='G')
    rot=[dict(pid='2',name='star',position='G',starter=True),dict(pid='1',name='own',position='G',starter=True)]
    assert w31.exposure(own,rot,{'star':dict(status='Available',detail=''), 'own':dict(status='Out',detail='')}) == [0,0]

def test_return_warning_requires_explicit_return_and_prior_exposure():
    own=dict(pid='1',position='G')
    rot=[dict(pid='2',name='star',position='G',starter=True)]
    assert not w31.return_risk(own,rot,{},[[1,1]],{'star'})
    assert not w31.return_risk(own,rot,{'star':dict(status='Available')},[[0,0]],{'star'})
    assert w31.return_risk(own,rot,{'star':dict(status='Available')},[[1,1]],{'star'}) == ['role may shrink on teammate return: star']


def test_another_teammates_return_does_not_implicate_an_always_active_star():
    own=dict(pid='1',position='G')
    rot=[dict(pid='2',name='star',position='G',starter=True)]
    assert not w31.return_risk(own,rot,{'star':dict(status='Available')},[[1,1]],{'different teammate'})
