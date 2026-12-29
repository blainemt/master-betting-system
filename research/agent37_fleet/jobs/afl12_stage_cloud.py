import os,sys
from pathlib import Path
i=Path(os.environ['AGENT37_INPUT_DIR'])
os.environ['AFL12_ROOT']=str(i/'afl12_hist_raw')
os.environ['AFL12_OUT']=os.environ['AGENT37_OUTPUT_DIR']
sys.path.insert(0,str(i))
import afl12_build_inputs as b
b.historical()
