"""v3 entry point; keep v2 train_eval.py and artifacts reproducible."""
import os,sys
from pathlib import Path
sys.dont_write_bytecode=True
os.environ.setdefault('OPENBLAS_NUM_THREADS','2')
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'market'))
from v3_runner import main
if __name__=='__main__':main(Path(__file__).parent.name,Path(__file__).parent)
