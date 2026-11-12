"""Classes de base des ressources : une ressource ne fait que décrire ses requêtes."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any
from urllib.parse import quote

if TYPE_CHECKING:
    from sendeo._client import AsyncSendeo, Sendeo


def path_param(value: Any) -> str:
    """Segment d'URL encodé : un email avec `+` ou `/` désigne bien le bon contact."""
    return quote(str(value), safe="")


class SyncResource:
    def __init__(self, client: Sendeo) -> None:
        self._client = client


class AsyncResource:
    def __init__(self, client: AsyncSendeo) -> None:
        self._client = client
