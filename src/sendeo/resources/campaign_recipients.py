"""État des destinataires d'une campagne : `GET /v1/campaigns/{campaign_id}/recipients`."""

from __future__ import annotations

from datetime import datetime
from typing import Optional, Union
from uuid import UUID

from sendeo._base import Request
from sendeo._pagination import AsyncPage, AsyncPaginator, PageData, SyncPage
from sendeo.resources._resource import AsyncResource, SyncResource, path_param
from sendeo.types import CampaignRecipientDetailOut, CampaignRecipientOut, RecipientStatus


def _list(
    campaign_id: Union[str, UUID],
    status: Optional[RecipientStatus],
    custom_id: Optional[str],
    search: Optional[str],
    updated_since: Optional[datetime],
    limit: Optional[int],
    cursor: Optional[str],
) -> Request[PageData[CampaignRecipientOut]]:
    params = {
        "status": status,
        "custom_id": custom_id,
        "search": search,
        "updated_since": updated_since,
        "limit": limit,
        "cursor": cursor,
    }
    return Request(
        "GET",
        f"/v1/campaigns/{path_param(campaign_id)}/recipients",
        cast=PageData[CampaignRecipientOut],
        params=params,
    )


def _get(
    campaign_id: Union[str, UUID], recipient_id: Union[str, UUID]
) -> Request[CampaignRecipientDetailOut]:
    return Request(
        "GET",
        f"/v1/campaigns/{path_param(campaign_id)}/recipients/{path_param(recipient_id)}",
        cast=CampaignRecipientDetailOut,
    )


class CampaignRecipients(SyncResource):
    def list(
        self,
        campaign_id: Union[str, UUID],
        *,
        status: Optional[RecipientStatus] = None,
        custom_id: Optional[str] = None,
        search: Optional[str] = None,
        updated_since: Optional[datetime] = None,
        limit: Optional[int] = None,
        cursor: Optional[str] = None,
    ) -> SyncPage[CampaignRecipientOut]:
        """État de chaque destinataire (`limit` ≤ 1 000). Itérer le résultat parcourt toutes les
        pages.

        Pour une synchronisation, passez `updated_since` (date avec fuseau horaire) : le plus
        grand `updated_at` déjà lu, **moins une minute** ; seuls les destinataires changés depuis
        reviennent, du plus ancien changement au plus récent. Un destinataire relu en double est
        identique : enregistrez-les par leur `id`."""

        def fetch(next_cursor: Optional[str]) -> SyncPage[CampaignRecipientOut]:
            request = _list(
                campaign_id, status, custom_id, search, updated_since, limit, next_cursor
            )
            return SyncPage(self._client.request(request), fetch)

        return fetch(cursor)

    def get(
        self, campaign_id: Union[str, UUID], recipient_id: Union[str, UUID]
    ) -> CampaignRecipientDetailOut:
        """Un destinataire et la chronologie de ses événements."""
        return self._client.request(_get(campaign_id, recipient_id))


class AsyncCampaignRecipients(AsyncResource):
    def list(
        self,
        campaign_id: Union[str, UUID],
        *,
        status: Optional[RecipientStatus] = None,
        custom_id: Optional[str] = None,
        search: Optional[str] = None,
        updated_since: Optional[datetime] = None,
        limit: Optional[int] = None,
        cursor: Optional[str] = None,
    ) -> AsyncPaginator[CampaignRecipientOut]:
        """Voir `CampaignRecipients.list` ; `await` donne la première page, `async for` tous les
        destinataires."""

        async def fetch(next_cursor: Optional[str]) -> AsyncPage[CampaignRecipientOut]:
            request = _list(
                campaign_id, status, custom_id, search, updated_since, limit, next_cursor
            )
            return AsyncPage(await self._client.request(request), fetch)

        return AsyncPaginator(lambda: fetch(cursor))

    async def get(
        self, campaign_id: Union[str, UUID], recipient_id: Union[str, UUID]
    ) -> CampaignRecipientDetailOut:
        """Voir `CampaignRecipients.get`."""
        return await self._client.request(_get(campaign_id, recipient_id))
