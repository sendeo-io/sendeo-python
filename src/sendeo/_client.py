"""Clients `Sendeo` (synchrone) et `AsyncSendeo` : authentification, nouvel essai, erreurs."""

from __future__ import annotations

import asyncio
import os
import random
import time
import uuid
from collections.abc import Mapping
from types import TracebackType
from typing import Any, Optional, TypeVar, Union

import httpx
from pydantic_core import to_jsonable_python

from sendeo._base import Request, parse, query
from sendeo._errors import (
    APIConnectionError,
    APITimeoutError,
    SendeoError,
    _parse_retry_after,
    make_status_error,
)
from sendeo._version import __version__
from sendeo.resources.campaigns import AsyncCampaigns, Campaigns
from sendeo.resources.contacts import AsyncContacts, Contacts
from sendeo.resources.emails import AsyncEmails, Emails
from sendeo.resources.events import AsyncEvents, Events
from sendeo.resources.lists import AsyncLists, Lists
from sendeo.resources.messages import AsyncMessages, Messages
from sendeo.resources.stats import AsyncStats, Stats
from sendeo.resources.templates import AsyncTemplates, Templates
from sendeo.resources.webhooks import AsyncWebhooks, Webhooks

__all__ = ["DEFAULT_BASE_URL", "AsyncSendeo", "Sendeo"]

DEFAULT_BASE_URL = "https://api.sendeo.io"
DEFAULT_TIMEOUT = 30.0
DEFAULT_MAX_RETRIES = 2
_RETRYABLE_STATUS = frozenset({408, 429, 500, 502, 503, 504})
# Le compteur de débit se remet à zéro chaque minute : au-delà, l'attente n'a pas de sens.
_MAX_RETRY_AFTER = 60.0
_MAX_BACKOFF = 8.0

_T = TypeVar("_T")


class _BaseClient:
    def __init__(
        self,
        *,
        api_key: Optional[str],
        base_url: Optional[str],
        timeout: Union[float, httpx.Timeout],
        max_retries: int,
        default_headers: Optional[Mapping[str, str]],
    ) -> None:
        api_key = api_key or os.environ.get("SENDEO_API_KEY")
        if not api_key:
            raise SendeoError(
                "Clé API manquante : passez `api_key=` ou définissez la variable "
                "d'environnement SENDEO_API_KEY."
            )
        self.api_key = api_key
        base_url = base_url or os.environ.get("SENDEO_BASE_URL") or DEFAULT_BASE_URL
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.max_retries = max_retries
        self._headers = {
            "Authorization": f"Bearer {api_key}",
            "Accept": "application/json",
            "User-Agent": f"sendeo-python/{__version__}",
            **(default_headers or {}),
        }

    def _build(
        self,
        http: Union[httpx.Client, httpx.AsyncClient],
        req: Request[Any],
        idempotency_key: Optional[str],
    ) -> httpx.Request:
        headers = dict(self._headers)
        if idempotency_key is not None:
            headers["Idempotency-Key"] = idempotency_key
        return http.build_request(
            req.method,
            self.base_url + req.path,
            params=query(req.params),
            json=to_jsonable_python(req.json) if req.json is not None else None,
            files=req.files,
            data=req.data,
            headers=headers,
            timeout=self.timeout,
        )

    @staticmethod
    def _idempotency_key(req: Request[Any]) -> Optional[str]:
        """Fixée avant le premier essai : chaque nouvel essai rejoue la même opération."""
        if req.idempotency_key is None and req.idempotent_post:
            return str(uuid.uuid4())
        return req.idempotency_key

    @staticmethod
    def _replayable(req: Request[Any], idempotency_key: Optional[str]) -> bool:
        """Un POST n'est rejoué qu'avec une clé d'idempotence (sinon l'email pourrait partir deux
        fois) ; un fichier envoyé (import) ne l'est jamais, son flux a déjà été lu."""
        if req.files is not None:
            return False
        return req.method != "POST" or idempotency_key is not None

    @staticmethod
    def _retryable(response: httpx.Response) -> bool:
        """Un `429` sans `Retry-After` signale une limite de l'offre (quota, fonction non
        incluse), pas un excès de débit : réessayer n'y changerait rien."""
        if response.status_code == 429:
            return "Retry-After" in response.headers
        return response.status_code in _RETRYABLE_STATUS

    def _retry_delay(self, attempt: int, response: Optional[httpx.Response]) -> float:
        if response is not None:
            retry_after = _parse_retry_after(response.headers.get("Retry-After"))
            if retry_after is not None:
                return min(retry_after, _MAX_RETRY_AFTER)
        backoff: float = min(0.5 * 2**attempt, _MAX_BACKOFF)
        return backoff * (1 - 0.25 * random.random())

    @staticmethod
    def _transport_error(exc: httpx.TransportError, request: httpx.Request) -> APIConnectionError:
        if isinstance(exc, httpx.TimeoutException):
            return APITimeoutError(request=request)
        return APIConnectionError(request=request)


class Sendeo(_BaseClient):
    """Client synchrone de l'API Sendeo.

    ```python
    from sendeo import Sendeo

    client = Sendeo()  # clé lue dans SENDEO_API_KEY
    client.send(
        from_="Boutique <commandes@boutique.fr>",
        to=["client@example.com"],
        subject="Bienvenue !",
        html="<p>Merci pour votre inscription.</p>",
    )
    ```
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        *,
        base_url: Optional[str] = None,
        timeout: Union[float, httpx.Timeout] = DEFAULT_TIMEOUT,
        max_retries: int = DEFAULT_MAX_RETRIES,
        default_headers: Optional[Mapping[str, str]] = None,
        http_client: Optional[httpx.Client] = None,
    ) -> None:
        super().__init__(
            api_key=api_key,
            base_url=base_url,
            timeout=timeout,
            max_retries=max_retries,
            default_headers=default_headers,
        )
        self._owns_http = http_client is None
        self._http = http_client or httpx.Client()
        self.emails = Emails(self)
        self.messages = Messages(self)
        self.contacts = Contacts(self)
        self.lists = Lists(self)
        self.templates = Templates(self)
        self.campaigns = Campaigns(self)
        self.stats = Stats(self)
        self.events = Events(self)
        self.webhooks = Webhooks(self)
        # Raccourcis des deux appels les plus courants.
        self.send = self.emails.send
        self.validate = self.emails.validate

    def request(self, req: Request[_T]) -> _T:
        key = self._idempotency_key(req)
        attempt = 0
        while True:
            request = self._build(self._http, req, key)
            retry = attempt < self.max_retries and self._replayable(req, key)
            try:
                response = self._http.send(request)
            except httpx.TransportError as exc:
                if not retry:
                    raise self._transport_error(exc, request) from exc
                time.sleep(self._retry_delay(attempt, None))
                attempt += 1
                continue
            if response.is_success:
                return parse(req.cast, response)
            if retry and self._retryable(response):
                response.close()
                time.sleep(self._retry_delay(attempt, response))
                attempt += 1
                continue
            raise make_status_error(response)

    def close(self) -> None:
        if self._owns_http:
            self._http.close()

    def __enter__(self) -> Sendeo:
        return self

    def __exit__(
        self,
        exc_type: Optional[type[BaseException]],
        exc: Optional[BaseException],
        tb: Optional[TracebackType],
    ) -> None:
        self.close()


class AsyncSendeo(_BaseClient):
    """Client asynchrone de l'API Sendeo : mêmes méthodes que `Sendeo`, à attendre (`await`)."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        *,
        base_url: Optional[str] = None,
        timeout: Union[float, httpx.Timeout] = DEFAULT_TIMEOUT,
        max_retries: int = DEFAULT_MAX_RETRIES,
        default_headers: Optional[Mapping[str, str]] = None,
        http_client: Optional[httpx.AsyncClient] = None,
    ) -> None:
        super().__init__(
            api_key=api_key,
            base_url=base_url,
            timeout=timeout,
            max_retries=max_retries,
            default_headers=default_headers,
        )
        self._owns_http = http_client is None
        self._http = http_client or httpx.AsyncClient()
        self.emails = AsyncEmails(self)
        self.messages = AsyncMessages(self)
        self.contacts = AsyncContacts(self)
        self.lists = AsyncLists(self)
        self.templates = AsyncTemplates(self)
        self.campaigns = AsyncCampaigns(self)
        self.stats = AsyncStats(self)
        self.events = AsyncEvents(self)
        self.webhooks = AsyncWebhooks(self)
        self.send = self.emails.send
        self.validate = self.emails.validate

    async def request(self, req: Request[_T]) -> _T:
        key = self._idempotency_key(req)
        attempt = 0
        while True:
            request = self._build(self._http, req, key)
            retry = attempt < self.max_retries and self._replayable(req, key)
            try:
                response = await self._http.send(request)
            except httpx.TransportError as exc:
                if not retry:
                    raise self._transport_error(exc, request) from exc
                await asyncio.sleep(self._retry_delay(attempt, None))
                attempt += 1
                continue
            if response.is_success:
                return parse(req.cast, response)
            if retry and self._retryable(response):
                await response.aclose()
                await asyncio.sleep(self._retry_delay(attempt, response))
                attempt += 1
                continue
            raise make_status_error(response)

    async def close(self) -> None:
        if self._owns_http:
            await self._http.aclose()

    async def __aenter__(self) -> AsyncSendeo:
        return self

    async def __aexit__(
        self,
        exc_type: Optional[type[BaseException]],
        exc: Optional[BaseException],
        tb: Optional[TracebackType],
    ) -> None:
        await self.close()
