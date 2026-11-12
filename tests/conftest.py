from __future__ import annotations

import json
from collections.abc import AsyncIterator, Iterator
from pathlib import Path
from typing import Any

import pytest

from sendeo import AsyncSendeo, Sendeo

BASE_URL = "https://api.test"
API_KEY = "sk_test_123"
SPEC = json.loads((Path(__file__).parent.parent / "openapi.json").read_text(encoding="utf-8"))


def operations() -> dict[str, tuple[str, str, dict[str, Any]]]:
    """`operationId` → (méthode, chemin, opération) de l'OpenAPI figé."""
    out = {}
    for path, methods in SPEC["paths"].items():
        for method, op in methods.items():
            out[op["operationId"]] = (method.upper(), path, op)
    return out


# Réponses sans exemple dans l'OpenAPI : celui d'une opération qui renvoie le même modèle.
_SAME_MODEL = {"update_template": "create_template", "update_campaign": "get_campaign"}


def example(operation_id: str) -> Any:
    """Exemple de réponse documenté de l'opération (`None` pour une réponse vide)."""
    _, _, op = operations()[_SAME_MODEL.get(operation_id, operation_id)]
    for code, response in op["responses"].items():
        if code.startswith("2"):
            return response.get("content", {}).get("application/json", {}).get("example")
    raise AssertionError(operation_id)


@pytest.fixture
def no_retry_delay(monkeypatch: pytest.MonkeyPatch) -> None:
    from sendeo._client import _BaseClient

    monkeypatch.setattr(_BaseClient, "_retry_delay", lambda self, attempt, response: 0)


@pytest.fixture
def client(no_retry_delay: None) -> Iterator[Sendeo]:
    with Sendeo(api_key=API_KEY, base_url=BASE_URL) as c:
        yield c


@pytest.fixture
async def async_client(no_retry_delay: None) -> AsyncIterator[AsyncSendeo]:
    async with AsyncSendeo(api_key=API_KEY, base_url=BASE_URL) as c:
        yield c
