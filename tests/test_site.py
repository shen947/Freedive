"""The landing page's command box must match the real engine."""

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_site_data_is_current():
    spec = importlib.util.spec_from_file_location("build_data", ROOT / "scripts/site/build_data.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    current = (ROOT / "docs" / "data.js").read_text(encoding="utf-8")
    assert mod.render() == current, "Phrases changed: run python scripts/site/build_data.py"
