import sys
print("py", sys.version.split()[0])
try:
    import numpy, pandas
    print("numpy", numpy.__version__, "pandas", pandas.__version__)
except Exception as e:
    print("no numpy/pandas", e)
try:
    import pyarrow
    print("pyarrow", pyarrow.__version__)
except Exception as e:
    print("no pyarrow", e)
try:
    import duckdb
    print("duckdb", duckdb.__version__)
except Exception as e:
    print("no duckdb", e)
