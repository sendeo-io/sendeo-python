"""`POST /v1/send` et `POST /v1/validate`."""

from __future__ import annotations

import base64
from collections.abc import Mapping, Sequence
from typing import Any, Optional, Union
from uuid import UUID

from sendeo._base import Request
from sendeo.resources._resource import AsyncResource, SyncResource
from sendeo.types import AttachmentIn, RecipientIn, SendResponse, ValidateResponse

Recipient = Union[str, RecipientIn, Mapping[str, Any]]
Attachment = Union[AttachmentIn, Mapping[str, Any]]


def _attachment(value: Attachment) -> Any:
    """`content` peut être donné en octets : il est encodé en base64 comme l'attend l'API."""
    if isinstance(value, Mapping) and isinstance(value.get("content"), (bytes, bytearray)):
        return {**value, "content": base64.b64encode(value["content"]).decode("ascii")}
    return value


def _send(
    *,
    from_: str,
    to: Sequence[Recipient],
    subject: Optional[str],
    html: Optional[str],
    text: Optional[str],
    template_id: Union[str, UUID, None],
    variables: Optional[Mapping[str, Any]],
    reply_to: Optional[str],
    tags: Optional[Sequence[str]],
    attachments: Optional[Sequence[Attachment]],
    tracking: Optional[bool],
    idempotency_key: Optional[str],
) -> Request[SendResponse]:
    fields: dict[str, Any] = {
        "from": from_,
        "to": list(to),
        "subject": subject,
        "html": html,
        "text": text,
        "template_id": template_id,
        "variables": variables,
        "reply_to": reply_to,
        "tags": list(tags) if tags is not None else None,
        "attachments": [_attachment(a) for a in attachments] if attachments is not None else None,
        "tracking": tracking,
    }
    return Request(
        "POST",
        "/v1/send",
        cast=SendResponse,
        json={k: v for k, v in fields.items() if v is not None},
        idempotent_post=True,
        idempotency_key=idempotency_key,
    )


def _validate(emails: Sequence[str], idempotency_key: Optional[str]) -> Request[ValidateResponse]:
    return Request(
        "POST",
        "/v1/validate",
        cast=ValidateResponse,
        json={"emails": list(emails)},
        idempotent_post=True,
        idempotency_key=idempotency_key,
    )


class Emails(SyncResource):
    def send(
        self,
        *,
        from_: str,
        to: Sequence[Recipient],
        subject: Optional[str] = None,
        html: Optional[str] = None,
        text: Optional[str] = None,
        template_id: Union[str, UUID, None] = None,
        variables: Optional[Mapping[str, Any]] = None,
        reply_to: Optional[str] = None,
        tags: Optional[Sequence[str]] = None,
        attachments: Optional[Sequence[Attachment]] = None,
        tracking: Optional[bool] = None,
        idempotency_key: Optional[str] = None,
    ) -> SendResponse:
        """Envoie un email transactionnel à 1 à 50 destinataires (un message chacun).

        Contenu : `template_id`, ou `html` / `text` avec `subject`. `to` accepte des adresses ou
        des destinataires `{"email", "name", "variables"}`. Une clé d'idempotence est générée si
        `idempotency_key` n'est pas donnée, pour qu'un nouvel essai n'envoie pas deux fois.
        """
        return self._client.request(
            _send(
                from_=from_,
                to=to,
                subject=subject,
                html=html,
                text=text,
                template_id=template_id,
                variables=variables,
                reply_to=reply_to,
                tags=tags,
                attachments=attachments,
                tracking=tracking,
                idempotency_key=idempotency_key,
            )
        )

    def validate(
        self, emails: Sequence[str], *, idempotency_key: Optional[str] = None
    ) -> ValidateResponse:
        """Vérifie des adresses (syntaxe, domaine, adresses jetables, liste de blocage)."""
        return self._client.request(_validate(emails, idempotency_key))


class AsyncEmails(AsyncResource):
    async def send(
        self,
        *,
        from_: str,
        to: Sequence[Recipient],
        subject: Optional[str] = None,
        html: Optional[str] = None,
        text: Optional[str] = None,
        template_id: Union[str, UUID, None] = None,
        variables: Optional[Mapping[str, Any]] = None,
        reply_to: Optional[str] = None,
        tags: Optional[Sequence[str]] = None,
        attachments: Optional[Sequence[Attachment]] = None,
        tracking: Optional[bool] = None,
        idempotency_key: Optional[str] = None,
    ) -> SendResponse:
        """Voir `Emails.send`."""
        return await self._client.request(
            _send(
                from_=from_,
                to=to,
                subject=subject,
                html=html,
                text=text,
                template_id=template_id,
                variables=variables,
                reply_to=reply_to,
                tags=tags,
                attachments=attachments,
                tracking=tracking,
                idempotency_key=idempotency_key,
            )
        )

    async def validate(
        self, emails: Sequence[str], *, idempotency_key: Optional[str] = None
    ) -> ValidateResponse:
        """Voir `Emails.validate`."""
        return await self._client.request(_validate(emails, idempotency_key))
