"""Événements personnalisés : `POST /v1/events` (déclencheurs de scénarios, segments)."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Optional

from sendeo._base import Request
from sendeo.resources._resource import AsyncResource, SyncResource
from sendeo.types import EventOut


def _track(
    email: str,
    event: str,
    data: Optional[Mapping[str, Any]],
    create_contact: Optional[bool],
    idempotency_key: Optional[str],
) -> Request[EventOut]:
    fields = {"email": email, "event": event, "data": data, "create_contact": create_contact}
    return Request(
        "POST",
        "/v1/events",
        cast=EventOut,
        json={k: v for k, v in fields.items() if v is not None},
        idempotent_post=True,
        idempotency_key=idempotency_key,
    )


class Events(SyncResource):
    def track(
        self,
        email: str,
        event: str,
        *,
        data: Optional[Mapping[str, Any]] = None,
        create_contact: Optional[bool] = None,
        idempotency_key: Optional[str] = None,
    ) -> EventOut:
        """Enregistre un événement pour un contact (ex. `commande_validee`) ; il peut démarrer un
        scénario. Avec `create_contact=True`, le contact est créé s'il n'existe pas."""
        return self._client.request(_track(email, event, data, create_contact, idempotency_key))


class AsyncEvents(AsyncResource):
    async def track(
        self,
        email: str,
        event: str,
        *,
        data: Optional[Mapping[str, Any]] = None,
        create_contact: Optional[bool] = None,
        idempotency_key: Optional[str] = None,
    ) -> EventOut:
        """Voir `Events.track`."""
        return await self._client.request(
            _track(email, event, data, create_contact, idempotency_key)
        )
