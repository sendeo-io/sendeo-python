"""Templates : `/v1/templates`."""

from __future__ import annotations

from typing import List, Optional, Union
from uuid import UUID

from sendeo._base import NOT_GIVEN, NotGivenOr, Request, body
from sendeo.resources._resource import AsyncResource, SyncResource, path_param
from sendeo.types import TemplateEditor, TemplateOut, TemplateSaved


def _list() -> Request[List[TemplateOut]]:
    return Request("GET", "/v1/templates", cast=List[TemplateOut])


def _create(
    name: str,
    html: Optional[str],
    subject: Optional[str],
    preheader: Optional[str],
    editor: Optional[TemplateEditor],
    category_id: Union[str, UUID, None],
    idempotency_key: Optional[str],
) -> Request[TemplateSaved]:
    fields = {
        "name": name,
        "html": html,
        "subject": subject,
        "preheader": preheader,
        "editor": editor,
        "category_id": category_id,
    }
    return Request(
        "POST",
        "/v1/templates",
        cast=TemplateSaved,
        json={k: v for k, v in fields.items() if v is not None},
        idempotent_post=True,
        idempotency_key=idempotency_key,
    )


def _get(template_id: Union[str, UUID]) -> Request[TemplateOut]:
    return Request("GET", f"/v1/templates/{path_param(template_id)}", cast=TemplateOut)


def _update(
    template_id: Union[str, UUID],
    name: NotGivenOr[str],
    subject: NotGivenOr[str],
    preheader: NotGivenOr[str],
    html: NotGivenOr[str],
    base_revision: NotGivenOr[int],
) -> Request[TemplateSaved]:
    return Request(
        "PATCH",
        f"/v1/templates/{path_param(template_id)}",
        cast=TemplateSaved,
        json=body(
            name=name, subject=subject, preheader=preheader, html=html, base_revision=base_revision
        ),
    )


class Templates(SyncResource):
    def list(self) -> List[TemplateOut]:
        """Tous les templates de l'organisation."""
        return self._client.request(_list())

    def create(
        self,
        name: str,
        *,
        html: Optional[str] = None,
        subject: Optional[str] = None,
        preheader: Optional[str] = None,
        editor: Optional[TemplateEditor] = None,
        category_id: Union[str, UUID, None] = None,
        idempotency_key: Optional[str] = None,
    ) -> TemplateSaved:
        """Crée un template HTML (ouvert dans l'éditeur de code de Sendeo)."""
        return self._client.request(
            _create(name, html, subject, preheader, editor, category_id, idempotency_key)
        )

    def get(self, template_id: Union[str, UUID]) -> TemplateOut:
        """Un template et son HTML."""
        return self._client.request(_get(template_id))

    def update(
        self,
        template_id: Union[str, UUID],
        *,
        name: NotGivenOr[str] = NOT_GIVEN,
        subject: NotGivenOr[str] = NOT_GIVEN,
        preheader: NotGivenOr[str] = NOT_GIVEN,
        html: NotGivenOr[str] = NOT_GIVEN,
        base_revision: NotGivenOr[int] = NOT_GIVEN,
    ) -> TemplateSaved:
        """Modifie un template. Avec `base_revision`, la modification est refusée
        (`ConflictError`) si le template a changé depuis cette révision."""
        return self._client.request(
            _update(template_id, name, subject, preheader, html, base_revision)
        )


class AsyncTemplates(AsyncResource):
    async def list(self) -> List[TemplateOut]:
        """Voir `Templates.list`."""
        return await self._client.request(_list())

    async def create(
        self,
        name: str,
        *,
        html: Optional[str] = None,
        subject: Optional[str] = None,
        preheader: Optional[str] = None,
        editor: Optional[TemplateEditor] = None,
        category_id: Union[str, UUID, None] = None,
        idempotency_key: Optional[str] = None,
    ) -> TemplateSaved:
        """Voir `Templates.create`."""
        return await self._client.request(
            _create(name, html, subject, preheader, editor, category_id, idempotency_key)
        )

    async def get(self, template_id: Union[str, UUID]) -> TemplateOut:
        """Voir `Templates.get`."""
        return await self._client.request(_get(template_id))

    async def update(
        self,
        template_id: Union[str, UUID],
        *,
        name: NotGivenOr[str] = NOT_GIVEN,
        subject: NotGivenOr[str] = NOT_GIVEN,
        preheader: NotGivenOr[str] = NOT_GIVEN,
        html: NotGivenOr[str] = NOT_GIVEN,
        base_revision: NotGivenOr[int] = NOT_GIVEN,
    ) -> TemplateSaved:
        """Voir `Templates.update`."""
        return await self._client.request(
            _update(template_id, name, subject, preheader, html, base_revision)
        )
