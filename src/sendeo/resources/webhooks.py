"""Webhooks : `/v1/webhooks`. La vérification des signatures est dans `sendeo.webhooks`."""

from __future__ import annotations

from collections.abc import Sequence
from typing import List, Optional, Union
from uuid import UUID

from sendeo._base import NOT_GIVEN, NotGivenOr, Request, body
from sendeo.resources._resource import AsyncResource, SyncResource, path_param
from sendeo.types import WebhookCreated, WebhookEventType, WebhookOut


def _list() -> Request[List[WebhookOut]]:
    return Request("GET", "/v1/webhooks", cast=List[WebhookOut])


def _create(
    url: str, events: Sequence[WebhookEventType], idempotency_key: Optional[str]
) -> Request[WebhookCreated]:
    return Request(
        "POST",
        "/v1/webhooks",
        cast=WebhookCreated,
        json={"url": url, "events": list(events)},
        idempotent_post=True,
        idempotency_key=idempotency_key,
    )


def _update(
    webhook_id: Union[str, UUID],
    url: NotGivenOr[str],
    events: NotGivenOr[Sequence[WebhookEventType]],
    enabled: NotGivenOr[bool],
) -> Request[WebhookOut]:
    if isinstance(events, Sequence):
        events = list(events)
    return Request(
        "PATCH",
        f"/v1/webhooks/{path_param(webhook_id)}",
        cast=WebhookOut,
        json=body(url=url, events=events, enabled=enabled),
    )


def _delete(webhook_id: Union[str, UUID]) -> Request[None]:
    return Request("DELETE", f"/v1/webhooks/{path_param(webhook_id)}", cast=type(None))


class Webhooks(SyncResource):
    def list(self) -> List[WebhookOut]:
        """Tous les webhooks de l'organisation."""
        return self._client.request(_list())

    def create(
        self,
        url: str,
        events: Sequence[WebhookEventType],
        *,
        idempotency_key: Optional[str] = None,
    ) -> WebhookCreated:
        """Crée un webhook. Son `secret` (`whsec_…`), qui sert à vérifier les signatures, n'est
        renvoyé qu'ici : conservez-le."""
        return self._client.request(_create(url, events, idempotency_key))

    def update(
        self,
        webhook_id: Union[str, UUID],
        *,
        url: NotGivenOr[str] = NOT_GIVEN,
        events: NotGivenOr[Sequence[WebhookEventType]] = NOT_GIVEN,
        enabled: NotGivenOr[bool] = NOT_GIVEN,
    ) -> WebhookOut:
        """Change l'URL, les événements, ou réactive un webhook désactivé après des échecs."""
        return self._client.request(_update(webhook_id, url, events, enabled))

    def delete(self, webhook_id: Union[str, UUID]) -> None:
        """Supprime un webhook."""
        self._client.request(_delete(webhook_id))


class AsyncWebhooks(AsyncResource):
    async def list(self) -> List[WebhookOut]:
        """Voir `Webhooks.list`."""
        return await self._client.request(_list())

    async def create(
        self,
        url: str,
        events: Sequence[WebhookEventType],
        *,
        idempotency_key: Optional[str] = None,
    ) -> WebhookCreated:
        """Voir `Webhooks.create`."""
        return await self._client.request(_create(url, events, idempotency_key))

    async def update(
        self,
        webhook_id: Union[str, UUID],
        *,
        url: NotGivenOr[str] = NOT_GIVEN,
        events: NotGivenOr[Sequence[WebhookEventType]] = NOT_GIVEN,
        enabled: NotGivenOr[bool] = NOT_GIVEN,
    ) -> WebhookOut:
        """Voir `Webhooks.update`."""
        return await self._client.request(_update(webhook_id, url, events, enabled))

    async def delete(self, webhook_id: Union[str, UUID]) -> None:
        """Voir `Webhooks.delete`."""
        await self._client.request(_delete(webhook_id))
