"""Run models/v2/<lg>/predict_daily.py --date D standalone, redirecting its prediction output to
<orig>_<D>_rerun.json (never overwrites an existing file). Usage: run_predict_rerun.py <nhl|nba> <date>"""
import sys, runpy, pathlib, os
lg, day = sys.argv[1], sys.argv[2]
root = pathlib.Path(__file__).resolve().parents[3]
os.chdir(root)
orig = pathlib.Path.write_text
def wt(self, data, *a, **k):
    s = str(self)
    if f'/data/predictions/' in s and s.endswith('.json') and '_rerun' not in s:
        new = self.with_name(self.stem + f'_{day}_rerun.json') if f'{day}' not in self.stem else self.with_name(self.stem + '_rerun.json')
        if new.exists(): raise SystemExit(f'refuse overwrite {new}')
        print('REDIRECT', self, '->', new); return orig(new, data, *a, **k)
    return orig(self, data, *a, **k)
pathlib.Path.write_text = wt
sys.path.insert(0, str(root/'models'/'v2'/lg)); sys.path.insert(0, str(root))
sys.argv = ['predict_daily.py', '--date', day]
runpy.run_path(str(root/'models'/'v2'/lg/'predict_daily.py'), run_name='__main__')
