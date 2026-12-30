import os, json, sys, time
from pathlib import Path
out = Path(os.environ.get("AGENT37_OUTPUT_DIR", "."))
res = {"python": sys.version, "input_dir": os.environ.get("AGENT37_INPUT_DIR"), "files": []}
try:
    res["files"] = sorted(os.listdir(os.environ.get("AGENT37_INPUT_DIR", ".")))[:20]
except Exception as e:
    res["files"] = str(e)
for m in ["numpy", "pandas", "pyarrow", "lightgbm", "torch", "sklearn"]:
    try:
        mod = __import__(m)
        res[m] = getattr(mod, "__version__", "ok")
    except Exception as e:
        res[m] = "MISSING: " + str(e)[:80]
out.mkdir(parents=True, exist_ok=True)
(out / "probe.json").write_text(json.dumps(res, indent=2))
print(json.dumps(res))
