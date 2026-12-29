"""Run scheduler tick sub-steps one at a time in a separate process, printing the traceback of the one that raises."""
import sys, os, traceback, time
sys.path.insert(0, os.getcwd())
import app
steps = sys.argv[1:] or ['paper_leads', 'capture_close', 'lock_forecasts', 'grade_forecasts', 'grade_tickets', 'cappers_grade']
def run(name):
    A = sys.modules['app']
    if name == 'freeze_early':
        import pregame_freeze; return pregame_freeze.freeze_early_season_spreads(A)
    if name == 'paper_leads':
        from paper_leads import generate; return generate(A)
    if name == 'capture_close':
        import edge_log; return edge_log.capture_close(A)
    if name == 'lock_forecasts': return app.lock_forecasts()
    if name == 'grade_forecasts': return app.grade_forecasts()
    if name == 'grade_tickets': return app.grade_tickets()
    if name == 'cappers_grade':
        import cappers; return cappers.grade(A)
    if name == 'update_data': return app.update_data()
for s in steps:
    t = time.time()
    try:
        r = run(s); print('OK', s, round(time.time()-t, 1), 's', str(r)[:200], flush=True)
    except BaseException:
        print('FAIL', s, round(time.time()-t, 1), 's', flush=True); traceback.print_exc(file=sys.stdout); sys.stdout.flush()
