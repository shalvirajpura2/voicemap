import json
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
FIX = pathlib.Path(__file__).parent / "fixtures"


@pytest.fixture
def fixture():
    return lambda name: json.loads((FIX / name).read_text(encoding="utf-8"))


@pytest.fixture(autouse=True)
def _fresh_rate_limits():
    from app import main
    main._hits.clear()
