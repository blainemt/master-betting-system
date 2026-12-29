"""Bound bootstrap allocations without changing RNG draws or reduction order."""


def bootstrap_means(values, *, reps=2000, seed=4401, batch_size=16):
    """Exactly match values[rng.integers(0,n,(reps,n))].mean(1).

    The engine backtest's original paired() creates two reps-by-games arrays.
    Only batch_size-by-games arrays live here; results remain float64.
    """
    import numpy as np
    values = np.asarray(values)
    if values.ndim != 1 or not len(values) or reps < 0 or batch_size < 1:
        raise ValueError('need nonempty 1D values, nonnegative reps, positive batch_size')
    rng = np.random.default_rng(seed)
    result = np.empty(reps, dtype=np.result_type(values.dtype, np.float64))
    for start in range(0, reps, batch_size):
        stop = min(reps, start+batch_size)
        result[start:stop] = values[rng.integers(0,len(values),(stop-start,len(values)))].mean(1)
    return result
