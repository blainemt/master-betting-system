"""Load p1_postmortem.py silently and expose its tables/functions (v4, T, FAM, cf, ...)."""
import io, contextlib
_src = open("/workspace/master-betting/research/claude_architect/reports/CLA-464_scripts/p1_postmortem.py").read()
_g = {"__name__": "p1_loaded"}
with contextlib.redirect_stdout(io.StringIO()):
    exec(compile(_src, "p1_postmortem.py", "exec"), _g)
globals().update({k: v for k, v in _g.items() if not k.startswith("__")})
