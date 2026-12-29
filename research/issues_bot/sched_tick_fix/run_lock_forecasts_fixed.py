"""Run app.lock_forecasts() (and optionally grade_forecasts) in a separate process with the Row->dict fix applied
in-memory (monkeypatch of models.nba_event_forecasts.lock_set). No tracked source is edited. Usage: [lock] [grade]"""
import sys, os
sys.path.insert(0, os.getcwd())
import app
import models.nba_event_forecasts as nef
_orig = nef.lock_set
nef.lock_set = lambda event, *a, **k: _orig(dict(event), *a, **k)
for step in (sys.argv[1:] or ['lock']):
    if step == 'lock': print('LOCKED', app.lock_forecasts(), flush=True)
    if step == 'data': print('DATA', app.update_data(), flush=True)
    if step == 'grade': print('GRADED', app.grade_forecasts(), flush=True)
