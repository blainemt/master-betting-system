import os, runpy
from pathlib import Path
I=Path(os.environ["AGENT37_INPUT_DIR"])
runpy.run_path(str(I/"exp_personal_matchup.py"),run_name="__main__")
