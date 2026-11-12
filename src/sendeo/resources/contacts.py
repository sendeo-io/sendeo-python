"""Contacts : `/v1/contacts`, import CSV et suivi de l'import."""

from __future__ import annotations

import os
from collections.abc import Mapping, Sequence
from typing import IO, Any, Optional, Union
from uuid import UUID

from sendeo._base import NOT_GIVEN, NotGivenOr, Request, body
from sendeo._pagination import AsyncPage, AsyncPaginator, PageData, SyncPage
from sendeo.resources._resource import AsyncResource, SyncResource, path_param
from sendeo.types import ContactOut, ContactStatus, ImportJobOut, OpenTrackingConsent

AttributeValue = Union[str, int, float, bool, None]
FileInput = Union[str, "os.PathLike[str]", bytes, IO[bytes]]


def _list(
    search: Optional[str],
    status: Optional[ContactStatus],
    list_id: Union[str, UUID, None],
    limit: Optional[int],
    cursor: Optional[str],
) -> Request[PageData[ContactOut]]:
    params = {
        "search": search,
        "status": status,
        "list_id": list_id,
        "limit": limit,
        "cursor": cursor,
    }
    return Request("GET", "/v1/contacts", cast=PageData[ContactOut], params=params)


def _create(
    email: str,
    first_name: Optional[str],
    last_name: Optional[str],
    list_ids: Optional[Sequence[Union[str, UUID]]],
    attributes: Optional[Mapping[str, AttributeValue]],
    open_tracking_consent: Optional[OpenTrackingConsent],
    idempotency_key: Optional[str],
) -> Request[ContactOut]:
    fields = {
        "email": email,
        "first_name": first_name,
        "last_name": last_name,
        "list_ids": list(list_ids) if list_ids is not None else None,
        "attributes": attributes,
        "open_tracking_consent": open_tracking_consent,
    }
    return Request(
        "POST",
        "/v1/contacts",
        cast=ContactOut,
        json={k: v for k, v in fields.items() if v is not None},
        idempotent_post=True,
        idempotency_key=idempotency_key,
    )


def _get(email: str) -> Request[ContactOut]:
    return Request("GET", f"/v1/contacts/{path_param(email)}", cast=ContactOut)


def _update(email: str, fields: dict[str, Any]) -> Request[ContactOut]:
    if isinstance(fields.get("list_ids"), Sequence):
        fields["list_ids"] = list(fields["list_ids"])
    path = f"/v1/contacts/{path_param(email)}"
    return Request("PATCH", path, cast=ContactOut, json=body(**fields))


def _delete(email: str) -> Request[None]:
    return Request("DELETE", f"/v1/contacts/{path_param(email)}", cast=type(None))


def _import(
    file: FileInput,
    filename: Optional[str],
    list_id: Union[str, UUID, None],
    update_existing: Optional[bool],
) -> tuple[Request[ImportJobOut], Optional[IO[bytes]]]:
    """Le fichier ouvert ici (chemin donné) est rendu pour être fermé après l'envoi."""
    opened: Optional[IO[bytes]] = None
    content: Union[bytes, IO[bytes]]
    if isinstance(file, (str, os.PathLike)):
        opened = open(file, "rb")  # noqa: SIM115
        content = opened
        filename = filename or os.path.basename(os.fspath(file))
    else:
        content = file
        filename = filename or os.path.basename(str(getattr(file, "name", ""))) or "contacts.csv"
    data: dict[str, Any] = {}
    if list_id is not None:
        data["list_id"] = str(list_id)
    if update_existing is not None:
        data["update_existing"] = "true" if update_existing else "false"
    request = Request(
        "POST",
        "/v1/contacts/import",
        cast=ImportJobOut,
        files={"file": (filename, content, "text/csv")},
        data=data,
    )
    return request, opened


def _get_import(import_id: Union[str, UUID]) -> Request[ImportJobOut]:
    return Request("GET", f"/v1/contacts/imports/{path_param(import_id)}", cast=ImportJobOut)


class Contacts(SyncResource):
    def list(
        self,
        *,
        search: Optional[str] = None,
        status: Optional[ContactStatus] = None,
        list_id: Union[str, UUID, None] = None,
        limit: Optional[int] = None,
        cursor: Optional[str] = None,
    ) -> SyncPage[ContactOut]:
        """Contacts, du plus récent au plus ancien (`limit` ≤ 100). Itérer le résultat parcourt
        toutes les pages."""

        def fetch(next_cursor: Optional[str]) -> SyncPage[ContactOut]:
            data = self._client.request(_list(search, status, list_id, limit, next_cursor))
            return SyncPage(data, fetch)

        return fetch(cursor)

    def create(
        self,
        email: str,
        *,
        first_name: Optional[str] = None,
        last_name: Optional[str] = None,
        list_ids: Optional[Sequence[Union[str, UUID]]] = None,
        attributes: Optional[Mapping[str, AttributeValue]] = None,
        open_tracking_consent: Optional[OpenTrackingConsent] = None,
        idempotency_key: Optional[str] = None,
    ) -> ContactOut:
        """Crée un contact (`ConflictError` s'il existe déjà)."""
        return self._client.request(
            _create(
                email,
                first_name,
                last_name,
                list_ids,
                attributes,
                open_tracking_consent,
                idempotency_key,
            )
        )

    def get(self, email: str) -> ContactOut:
        """Un contact, désigné par son adresse."""
        return self._client.request(_get(email))

    def update(
        self,
        email: str,
        *,
        new_email: NotGivenOr[str] = NOT_GIVEN,
        first_name: NotGivenOr[str] = NOT_GIVEN,
        last_name: NotGivenOr[str] = NOT_GIVEN,
        list_ids: NotGivenOr[Sequence[Union[str, UUID]]] = NOT_GIVEN,
        attributes: NotGivenOr[Mapping[str, AttributeValue]] = NOT_GIVEN,
        open_tracking_consent: NotGivenOr[OpenTrackingConsent] = NOT_GIVEN,
    ) -> ContactOut:
        """Modifie les champs donnés ; `list_ids` remplace toutes les listes du contact."""
        fields = {
            "email": new_email,
            "first_name": first_name,
            "last_name": last_name,
            "list_ids": list_ids,
            "attributes": attributes,
            "open_tracking_consent": open_tracking_consent,
        }
        return self._client.request(_update(email, fields))

    def delete(self, email: str) -> None:
        """Supprime définitivement un contact."""
        self._client.request(_delete(email))

    def import_csv(
        self,
        file: FileInput,
        *,
        filename: Optional[str] = None,
        list_id: Union[str, UUID, None] = None,
        update_existing: Optional[bool] = None,
    ) -> ImportJobOut:
        """Importe un fichier CSV (chemin, octets ou fichier ouvert en binaire, 50 Mo au plus).

        Les colonnes sont reconnues par leur en-tête : `email` (obligatoire), `prenom`, `nom` ou
        la clé d'un champ personnalisé. L'import se poursuit en arrière-plan : suivez-le avec
        `get_import`."""
        request, opened = _import(file, filename, list_id, update_existing)
        try:
            return self._client.request(request)
        finally:
            if opened is not None:
                opened.close()

    def get_import(self, import_id: Union[str, UUID]) -> ImportJobOut:
        """Avancement d'un import (lignes traitées, erreurs)."""
        return self._client.request(_get_import(import_id))


class AsyncContacts(AsyncResource):
    def list(
        self,
        *,
        search: Optional[str] = None,
        status: Optional[ContactStatus] = None,
        list_id: Union[str, UUID, None] = None,
        limit: Optional[int] = None,
        cursor: Optional[str] = None,
    ) -> AsyncPaginator[ContactOut]:
        """Voir `Contacts.list` ; `await` donne la première page, `async for` tous les contacts."""

        async def fetch(next_cursor: Optional[str]) -> AsyncPage[ContactOut]:
            data = await self._client.request(_list(search, status, list_id, limit, next_cursor))
            return AsyncPage(data, fetch)

        return AsyncPaginator(lambda: fetch(cursor))

    async def create(
        self,
        email: str,
        *,
        first_name: Optional[str] = None,
        last_name: Optional[str] = None,
        list_ids: Optional[Sequence[Union[str, UUID]]] = None,
        attributes: Optional[Mapping[str, AttributeValue]] = None,
        open_tracking_consent: Optional[OpenTrackingConsent] = None,
        idempotency_key: Optional[str] = None,
    ) -> ContactOut:
        """Voir `Contacts.create`."""
        return await self._client.request(
            _create(
                email,
                first_name,
                last_name,
                list_ids,
                attributes,
                open_tracking_consent,
                idempotency_key,
            )
        )

    async def get(self, email: str) -> ContactOut:
        """Voir `Contacts.get`."""
        return await self._client.request(_get(email))

    async def update(
        self,
        email: str,
        *,
        new_email: NotGivenOr[str] = NOT_GIVEN,
        first_name: NotGivenOr[str] = NOT_GIVEN,
        last_name: NotGivenOr[str] = NOT_GIVEN,
        list_ids: NotGivenOr[Sequence[Union[str, UUID]]] = NOT_GIVEN,
        attributes: NotGivenOr[Mapping[str, AttributeValue]] = NOT_GIVEN,
        open_tracking_consent: NotGivenOr[OpenTrackingConsent] = NOT_GIVEN,
    ) -> ContactOut:
        """Voir `Contacts.update`."""
        fields = {
            "email": new_email,
            "first_name": first_name,
            "last_name": last_name,
            "list_ids": list_ids,
            "attributes": attributes,
            "open_tracking_consent": open_tracking_consent,
        }
        return await self._client.request(_update(email, fields))

    async def delete(self, email: str) -> None:
        """Voir `Contacts.delete`."""
        await self._client.request(_delete(email))

    async def import_csv(
        self,
        file: FileInput,
        *,
        filename: Optional[str] = None,
        list_id: Union[str, UUID, None] = None,
        update_existing: Optional[bool] = None,
    ) -> ImportJobOut:
        """Voir `Contacts.import_csv` (la lecture du fichier reste synchrone)."""
        request, opened = _import(file, filename, list_id, update_existing)
        try:
            return await self._client.request(request)
        finally:
            if opened is not None:
                opened.close()

    async def get_import(self, import_id: Union[str, UUID]) -> ImportJobOut:
        """Voir `Contacts.get_import`."""
        return await self._client.request(_get_import(import_id))
