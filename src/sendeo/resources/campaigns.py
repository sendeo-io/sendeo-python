"""Campagnes : `/v1/campaigns`, leur envoi et l'état de leurs destinataires."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import TYPE_CHECKING, Any, Optional, Union
from uuid import UUID

from sendeo._base import NOT_GIVEN, NotGivenOr, Request, body
from sendeo._pagination import AsyncPage, AsyncPaginator, PageData, SyncPage
from sendeo.resources._resource import AsyncResource, SyncResource, path_param
from sendeo.resources.campaign_recipients import AsyncCampaignRecipients, CampaignRecipients
from sendeo.types import (
    AbTestIn,
    CampaignOut,
    CampaignRecipientIn,
    CampaignSendResponse,
    CampaignStatus,
)

if TYPE_CHECKING:
    from sendeo._client import AsyncSendeo, Sendeo

Ids = Sequence[Union[str, UUID]]
AbTest = Union[AbTestIn, Mapping[str, Any]]
CampaignRecipient = Union[CampaignRecipientIn, Mapping[str, Any]]


def _ids(value: Any) -> Any:
    return [str(v) for v in value] if isinstance(value, Sequence) else value


def _list(
    search: Optional[str],
    status: Optional[CampaignStatus],
    limit: Optional[int],
    cursor: Optional[str],
) -> Request[PageData[CampaignOut]]:
    params = {"search": search, "status": status, "limit": limit, "cursor": cursor}
    return Request("GET", "/v1/campaigns", cast=PageData[CampaignOut], params=params)


def _create(fields: dict[str, Any], idempotency_key: Optional[str]) -> Request[CampaignOut]:
    for key in ("list_ids", "segment_ids"):
        fields[key] = _ids(fields[key])
    return Request(
        "POST",
        "/v1/campaigns",
        cast=CampaignOut,
        json={k: v for k, v in fields.items() if v is not None},
        idempotent_post=True,
        idempotency_key=idempotency_key,
    )


def _get(campaign_id: Union[str, UUID]) -> Request[CampaignOut]:
    return Request("GET", f"/v1/campaigns/{path_param(campaign_id)}", cast=CampaignOut)


def _update(campaign_id: Union[str, UUID], fields: dict[str, Any]) -> Request[CampaignOut]:
    for key in ("list_ids", "segment_ids"):
        fields[key] = _ids(fields[key])
    return Request(
        "PATCH", f"/v1/campaigns/{path_param(campaign_id)}", cast=CampaignOut, json=body(**fields)
    )


def _send(
    campaign_id: Union[str, UUID],
    scheduled_at: Optional[datetime],
    send_time_optimization: Optional[bool],
) -> Request[CampaignOut]:
    schedule = {"scheduled_at": scheduled_at, "send_time_optimization": send_time_optimization}
    payload = {k: v for k, v in schedule.items() if v is not None}
    return Request(
        "POST",
        f"/v1/campaigns/{path_param(campaign_id)}/send",
        cast=CampaignOut,
        json=payload or None,
    )


def _create_and_send(fields: dict[str, Any], idempotency_key: str) -> Request[CampaignSendResponse]:
    fields["recipients"] = list(fields["recipients"])
    return Request(
        "POST",
        "/v1/campaigns/send",
        cast=CampaignSendResponse,
        json={k: v for k, v in fields.items() if v is not None},
        idempotent_post=True,
        idempotency_key=idempotency_key,
    )


class Campaigns(SyncResource):
    def __init__(self, client: Sendeo) -> None:
        super().__init__(client)
        self.recipients = CampaignRecipients(client)

    def list(
        self,
        *,
        search: Optional[str] = None,
        status: Optional[CampaignStatus] = None,
        limit: Optional[int] = None,
        cursor: Optional[str] = None,
    ) -> SyncPage[CampaignOut]:
        """Campagnes, de la plus récente à la plus ancienne. Itérer le résultat parcourt toutes
        les pages."""

        def fetch(next_cursor: Optional[str]) -> SyncPage[CampaignOut]:
            data = self._client.request(_list(search, status, limit, next_cursor))
            return SyncPage(data, fetch)

        return fetch(cursor)

    def create(
        self,
        name: str,
        *,
        subject: Optional[str] = None,
        preheader: Optional[str] = None,
        from_name: Optional[str] = None,
        from_email: Optional[str] = None,
        reply_to: Optional[str] = None,
        template_id: Union[str, UUID, None] = None,
        list_ids: Optional[Ids] = None,
        segment_ids: Optional[Ids] = None,
        tracking_enabled: Optional[bool] = None,
        ab_test: Optional[AbTest] = None,
        idempotency_key: Optional[str] = None,
    ) -> CampaignOut:
        """Crée une campagne en brouillon ; elle part avec `send`."""
        fields = {
            "name": name,
            "subject": subject,
            "preheader": preheader,
            "from_name": from_name,
            "from_email": from_email,
            "reply_to": reply_to,
            "template_id": template_id,
            "list_ids": list_ids,
            "segment_ids": segment_ids,
            "tracking_enabled": tracking_enabled,
            "ab_test": ab_test,
        }
        return self._client.request(_create(fields, idempotency_key))

    def get(self, campaign_id: Union[str, UUID]) -> CampaignOut:
        """Une campagne et ses statistiques."""
        return self._client.request(_get(campaign_id))

    def update(
        self,
        campaign_id: Union[str, UUID],
        *,
        name: NotGivenOr[str] = NOT_GIVEN,
        subject: NotGivenOr[str] = NOT_GIVEN,
        preheader: NotGivenOr[str] = NOT_GIVEN,
        from_name: NotGivenOr[str] = NOT_GIVEN,
        from_email: NotGivenOr[str] = NOT_GIVEN,
        reply_to: NotGivenOr[Optional[str]] = NOT_GIVEN,
        template_id: NotGivenOr[Union[str, UUID, None]] = NOT_GIVEN,
        list_ids: NotGivenOr[Ids] = NOT_GIVEN,
        segment_ids: NotGivenOr[Ids] = NOT_GIVEN,
        tracking_enabled: NotGivenOr[bool] = NOT_GIVEN,
        ab_test: NotGivenOr[Optional[AbTest]] = NOT_GIVEN,
    ) -> CampaignOut:
        """Modifie un brouillon ; seuls les champs donnés changent (`None` efface la valeur)."""
        fields = {
            "name": name,
            "subject": subject,
            "preheader": preheader,
            "from_name": from_name,
            "from_email": from_email,
            "reply_to": reply_to,
            "template_id": template_id,
            "list_ids": list_ids,
            "segment_ids": segment_ids,
            "tracking_enabled": tracking_enabled,
            "ab_test": ab_test,
        }
        return self._client.request(_update(campaign_id, fields))

    def send(
        self,
        campaign_id: Union[str, UUID],
        *,
        scheduled_at: Optional[datetime] = None,
        send_time_optimization: Optional[bool] = None,
    ) -> CampaignOut:
        """Envoie la campagne maintenant, ou à `scheduled_at` (date avec fuseau horaire).

        Jamais rejouée automatiquement en cas d'erreur réseau : vérifiez son statut avec `get`."""
        return self._client.request(_send(campaign_id, scheduled_at, send_time_optimization))

    def create_and_send(
        self,
        name: str,
        *,
        from_: str,
        subject: str,
        recipients: Sequence[CampaignRecipient],
        idempotency_key: str,
        html: Optional[str] = None,
        template_id: Union[str, UUID, None] = None,
        preheader: Optional[str] = None,
        reply_to: Optional[str] = None,
        tracking: Optional[bool] = None,
        custom_id: Optional[str] = None,
    ) -> CampaignSendResponse:
        """Crée ou met à jour les contacts, une liste à leur nom et la campagne, puis la lance, en
        un seul appel : tout est créé, ou rien. De 1 à 10 000 destinataires.

        `idempotency_key` est obligatoire et vous appartient (ex. `"campagne-42"`) : rejoué avec la
        même clé pendant 24 h, l'appel renvoie la première réponse sans rien envoyer de plus.
        La réponse donne, dans l'ordre de `recipients`, le `recipient_id` de chaque destinataire
        accepté ou la raison de son refus ; suivez ensuite leur état avec `recipients.list`."""
        fields = {
            "name": name,
            "from": from_,
            "subject": subject,
            "recipients": recipients,
            "html": html,
            "template_id": template_id,
            "preheader": preheader,
            "reply_to": reply_to,
            "tracking": tracking,
            "custom_id": custom_id,
        }
        return self._client.request(_create_and_send(fields, idempotency_key))


class AsyncCampaigns(AsyncResource):
    def __init__(self, client: AsyncSendeo) -> None:
        super().__init__(client)
        self.recipients = AsyncCampaignRecipients(client)

    def list(
        self,
        *,
        search: Optional[str] = None,
        status: Optional[CampaignStatus] = None,
        limit: Optional[int] = None,
        cursor: Optional[str] = None,
    ) -> AsyncPaginator[CampaignOut]:
        """Voir `Campaigns.list` ; `await` donne la première page, `async for` toutes les
        campagnes."""

        async def fetch(next_cursor: Optional[str]) -> AsyncPage[CampaignOut]:
            data = await self._client.request(_list(search, status, limit, next_cursor))
            return AsyncPage(data, fetch)

        return AsyncPaginator(lambda: fetch(cursor))

    async def create(
        self,
        name: str,
        *,
        subject: Optional[str] = None,
        preheader: Optional[str] = None,
        from_name: Optional[str] = None,
        from_email: Optional[str] = None,
        reply_to: Optional[str] = None,
        template_id: Union[str, UUID, None] = None,
        list_ids: Optional[Ids] = None,
        segment_ids: Optional[Ids] = None,
        tracking_enabled: Optional[bool] = None,
        ab_test: Optional[AbTest] = None,
        idempotency_key: Optional[str] = None,
    ) -> CampaignOut:
        """Voir `Campaigns.create`."""
        fields = {
            "name": name,
            "subject": subject,
            "preheader": preheader,
            "from_name": from_name,
            "from_email": from_email,
            "reply_to": reply_to,
            "template_id": template_id,
            "list_ids": list_ids,
            "segment_ids": segment_ids,
            "tracking_enabled": tracking_enabled,
            "ab_test": ab_test,
        }
        return await self._client.request(_create(fields, idempotency_key))

    async def get(self, campaign_id: Union[str, UUID]) -> CampaignOut:
        """Voir `Campaigns.get`."""
        return await self._client.request(_get(campaign_id))

    async def update(
        self,
        campaign_id: Union[str, UUID],
        *,
        name: NotGivenOr[str] = NOT_GIVEN,
        subject: NotGivenOr[str] = NOT_GIVEN,
        preheader: NotGivenOr[str] = NOT_GIVEN,
        from_name: NotGivenOr[str] = NOT_GIVEN,
        from_email: NotGivenOr[str] = NOT_GIVEN,
        reply_to: NotGivenOr[Optional[str]] = NOT_GIVEN,
        template_id: NotGivenOr[Union[str, UUID, None]] = NOT_GIVEN,
        list_ids: NotGivenOr[Ids] = NOT_GIVEN,
        segment_ids: NotGivenOr[Ids] = NOT_GIVEN,
        tracking_enabled: NotGivenOr[bool] = NOT_GIVEN,
        ab_test: NotGivenOr[Optional[AbTest]] = NOT_GIVEN,
    ) -> CampaignOut:
        """Voir `Campaigns.update`."""
        fields = {
            "name": name,
            "subject": subject,
            "preheader": preheader,
            "from_name": from_name,
            "from_email": from_email,
            "reply_to": reply_to,
            "template_id": template_id,
            "list_ids": list_ids,
            "segment_ids": segment_ids,
            "tracking_enabled": tracking_enabled,
            "ab_test": ab_test,
        }
        return await self._client.request(_update(campaign_id, fields))

    async def send(
        self,
        campaign_id: Union[str, UUID],
        *,
        scheduled_at: Optional[datetime] = None,
        send_time_optimization: Optional[bool] = None,
    ) -> CampaignOut:
        """Voir `Campaigns.send`."""
        return await self._client.request(_send(campaign_id, scheduled_at, send_time_optimization))

    async def create_and_send(
        self,
        name: str,
        *,
        from_: str,
        subject: str,
        recipients: Sequence[CampaignRecipient],
        idempotency_key: str,
        html: Optional[str] = None,
        template_id: Union[str, UUID, None] = None,
        preheader: Optional[str] = None,
        reply_to: Optional[str] = None,
        tracking: Optional[bool] = None,
        custom_id: Optional[str] = None,
    ) -> CampaignSendResponse:
        """Voir `Campaigns.create_and_send`."""
        fields = {
            "name": name,
            "from": from_,
            "subject": subject,
            "recipients": recipients,
            "html": html,
            "template_id": template_id,
            "preheader": preheader,
            "reply_to": reply_to,
            "tracking": tracking,
            "custom_id": custom_id,
        }
        return await self._client.request(_create_and_send(fields, idempotency_key))
