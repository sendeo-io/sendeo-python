"""Journal des messages : `GET /v1/messages`, `GET /v1/messages/{message_id}`."""

from __future__ import annotations

from typing import Optional, Union
from uuid import UUID

from sendeo._base import Request
from sendeo._pagination import AsyncPage, AsyncPaginator, PageData, SyncPage
from sendeo.resources._resource import AsyncResource, SyncResource, path_param
from sendeo.types import MessageDetailOut, MessageOut, RecipientStatus


def _list(
    search: Optional[str],
    status: Optional[RecipientStatus],
    limit: Optional[int],
    cursor: Optional[str],
) -> Request[PageData[MessageOut]]:
    params = {"search": search, "status": status, "limit": limit, "cursor": cursor}
    return Request("GET", "/v1/messages", cast=PageData[MessageOut], params=params)


def _get(message_id: Union[str, UUID]) -> Request[MessageDetailOut]:
    return Request("GET", f"/v1/messages/{path_param(message_id)}", cast=MessageDetailOut)


class Messages(SyncResource):
    def list(
        self,
        *,
        search: Optional[str] = None,
        status: Optional[RecipientStatus] = None,
        limit: Optional[int] = None,
        cursor: Optional[str] = None,
    ) -> SyncPage[MessageOut]:
        """Messages des 30 derniers jours, du plus récent au plus ancien (`limit` ≤ 100).

        Itérer le résultat parcourt toutes les pages."""

        def fetch(next_cursor: Optional[str]) -> SyncPage[MessageOut]:
            data = self._client.request(_list(search, status, limit, next_cursor))
            return SyncPage(data, fetch)

        return fetch(cursor)

    def get(self, message_id: Union[str, UUID]) -> MessageDetailOut:
        """Un message et ses événements (envoi, remise, ouvertures, clics…)."""
        return self._client.request(_get(message_id))


class AsyncMessages(AsyncResource):
    def list(
        self,
        *,
        search: Optional[str] = None,
        status: Optional[RecipientStatus] = None,
        limit: Optional[int] = None,
        cursor: Optional[str] = None,
    ) -> AsyncPaginator[MessageOut]:
        """Voir `Messages.list` ; `await` donne la première page, `async for` tous les messages."""

        async def fetch(next_cursor: Optional[str]) -> AsyncPage[MessageOut]:
            data = await self._client.request(_list(search, status, limit, next_cursor))
            return AsyncPage(data, fetch)

        return AsyncPaginator(lambda: fetch(cursor))

    async def get(self, message_id: Union[str, UUID]) -> MessageDetailOut:
        """Voir `Messages.get`."""
        return await self._client.request(_get(message_id))
