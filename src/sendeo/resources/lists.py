"""Listes de contacts : `/v1/lists`."""

from __future__ import annotations

from typing import List, Optional, Union
from uuid import UUID

from sendeo._base import NOT_GIVEN, NotGivenOr, Request, body
from sendeo.resources._resource import AsyncResource, SyncResource, path_param
from sendeo.types import ContactListOut


def _list() -> Request[List[ContactListOut]]:
    return Request("GET", "/v1/lists", cast=List[ContactListOut])


def _create(
    name: str, description: Optional[str], idempotency_key: Optional[str]
) -> Request[ContactListOut]:
    fields = {"name": name, "description": description}
    return Request(
        "POST",
        "/v1/lists",
        cast=ContactListOut,
        json={k: v for k, v in fields.items() if v is not None},
        idempotent_post=True,
        idempotency_key=idempotency_key,
    )


def _update(
    list_id: Union[str, UUID], name: NotGivenOr[str], description: NotGivenOr[str]
) -> Request[ContactListOut]:
    return Request(
        "PATCH",
        f"/v1/lists/{path_param(list_id)}",
        cast=ContactListOut,
        json=body(name=name, description=description),
    )


def _delete(list_id: Union[str, UUID]) -> Request[None]:
    return Request("DELETE", f"/v1/lists/{path_param(list_id)}", cast=type(None))


class Lists(SyncResource):
    def list(self) -> List[ContactListOut]:
        """Toutes les listes de l'organisation, avec leur nombre de contacts."""
        return self._client.request(_list())

    def create(
        self,
        name: str,
        *,
        description: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> ContactListOut:
        """Crée une liste."""
        return self._client.request(_create(name, description, idempotency_key))

    def update(
        self,
        list_id: Union[str, UUID],
        *,
        name: NotGivenOr[str] = NOT_GIVEN,
        description: NotGivenOr[str] = NOT_GIVEN,
    ) -> ContactListOut:
        """Renomme une liste ou change sa description."""
        return self._client.request(_update(list_id, name, description))

    def delete(self, list_id: Union[str, UUID]) -> None:
        """Supprime une liste (ses contacts sont conservés)."""
        self._client.request(_delete(list_id))


class AsyncLists(AsyncResource):
    async def list(self) -> List[ContactListOut]:
        """Voir `Lists.list`."""
        return await self._client.request(_list())

    async def create(
        self,
        name: str,
        *,
        description: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> ContactListOut:
        """Voir `Lists.create`."""
        return await self._client.request(_create(name, description, idempotency_key))

    async def update(
        self,
        list_id: Union[str, UUID],
        *,
        name: NotGivenOr[str] = NOT_GIVEN,
        description: NotGivenOr[str] = NOT_GIVEN,
    ) -> ContactListOut:
        """Voir `Lists.update`."""
        return await self._client.request(_update(list_id, name, description))

    async def delete(self, list_id: Union[str, UUID]) -> None:
        """Voir `Lists.delete`."""
        await self._client.request(_delete(list_id))
