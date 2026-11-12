"""Statistiques d'envoi : `GET /v1/stats`."""

from __future__ import annotations

from typing import Optional

from typing_extensions import Literal

from sendeo._base import Request
from sendeo.resources._resource import AsyncResource, SyncResource
from sendeo.types import MessageKind, StatsOut

Period = Literal["7d", "30d", "90d"]


def _get(period: Optional[Period], kind: Optional[MessageKind]) -> Request[StatsOut]:
    return Request("GET", "/v1/stats", cast=StatsOut, params={"period": period, "kind": kind})


class Stats(SyncResource):
    def get(
        self, *, period: Optional[Period] = None, kind: Optional[MessageKind] = None
    ) -> StatsOut:
        """Envois, remises, ouvertures, clics et bounces sur la période (30 jours par défaut),
        tous messages ou d'un seul type (`campaign`, `transactional`, `automation`)."""
        return self._client.request(_get(period, kind))


class AsyncStats(AsyncResource):
    async def get(
        self, *, period: Optional[Period] = None, kind: Optional[MessageKind] = None
    ) -> StatsOut:
        """Voir `Stats.get`."""
        return await self._client.request(_get(period, kind))
