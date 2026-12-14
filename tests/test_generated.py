"""Les modèles générés suivent `openapi.json` (sinon : `uv run python scripts/generate.py`)."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


@pytest.mark.skipif(sys.version_info < (3, 10), reason="le générateur demande Python 3.10")
def test_modeles_a_jour() -> None:
    # Absent des tests de compatibilité de la CI (paquet seul) ; le job `checks` le vérifie.
    pytest.importorskip("datamodel_code_generator")
    loader = importlib.util.spec_from_file_location("generate", ROOT / "scripts" / "generate.py")
    assert loader is not None and loader.loader is not None
    generate = importlib.util.module_from_spec(loader)
    loader.loader.exec_module(generate)
    spec = json.loads((ROOT / "openapi.json").read_text(encoding="utf-8"))
    generated = ROOT / "src" / "sendeo" / "types" / "_generated.py"
    assert generated.read_text(encoding="utf-8") == generate.generate(spec)
