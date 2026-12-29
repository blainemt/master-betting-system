"""Outcome-blind probability adapter for the existing NCAAB forward plan.

This is preparation only, not a scorer or a proof of custody. The caller must
independently verify forecasts, quotes, settlement mapping, all cohort gates,
seals, overlap exclusions and registration before accessing any outcomes.
"""
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BUILD = ROOT / 'codex_manager' / 'builds' / '2026-12-03_ncaab'
ADAPTER = ROOT / 'codex_buckwild_2026-11-17' / 'round_1485' / 'contract_probability.py'
DIGESTS = {
    'PREREG_NOTE.md': 'd61501fe306af27794ff924c5d7371ad38ce13e2e833a20b021f60d9f07df9d2',
    'ratings_engine.py': '1e0ab8c9d9f053223ececd9aa051f10f83c4baa8e1fd6c4ce10fa2a17302e6fa',
    'calibration.json': '9dbf9f88622313675dba2cab92a897291efeba7bf5185bd59d690f6db892729f',
    'history_pre_2026-11-26.parquet': 'e3bfb128edff43d4c1aa1862b1346cc1c2544b3816496d2f515b843bf1575c66',
    'predict.py': 'f0b177040fc0b6d943acfe4d6485c373d3002c975bf6e2028ac24f592e8630c3',
    'predict_initial.py': 'e16bd958866752ed0e89d14542c976d16732b6bb54782a0f94e524b0ed49b31b',
}
ADAPTER_SHA256 = 'ed416d1b280965ca13caf1f715b6cb75f97b3ac0a7685daa2d46565654a96f7e'


def _checked_bytes(path, expected):
    source = path.read_bytes()
    if sha256(source).hexdigest() != expected:
        raise ValueError('digest mismatch: ' + str(path))
    return source


def make_predictor():
    """Check frozen assets and return a two-argument YES probability function.

    Verification checks current assets, not their use in issuing any particular
    forecast. The adapter and engine execute the bytes whose hashes were checked.
    Input mappings and genuine quote provenance still require independent proof.
    """
    for name, digest in DIGESTS.items():
        _checked_bytes(BUILD / name, digest)
    source = _checked_bytes(ADAPTER, ADAPTER_SHA256)
    spec = spec_from_file_location('_r1486_probability_adapter', ADAPTER)
    module = module_from_spec(spec)
    exec(compile(source, str(ADAPTER), 'exec'), module.__dict__)
    engine = module.load_engine()

    def predict(forecast, quote):
        return module.yes_probability(forecast, quote, engine)
    return predict
