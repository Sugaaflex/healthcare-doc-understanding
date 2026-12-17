import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


@pytest.fixture(scope="session")
def b3():
    from hdu.pipeline import Pipeline
    if not (ROOT / "models/crf.pkl").exists():
        pytest.skip("trained model missing; run scripts/train.py")
    return Pipeline.from_models("B3")


@pytest.fixture(scope="session")
def gold_docs():
    from hdu.synth import load_gold
    return load_gold(ROOT / "data/synthetic/gold.jsonl")
