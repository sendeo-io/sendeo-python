"""Exceptions levées par le SDK : une classe par code HTTP, toutes dérivées de `SendeoError`."""

from __future__ import annotations

from typing import Any, Optional

import httpx

__all__ = [
    "APIConnectionError",
    "APIStatusError",
    "APITimeoutError",
    "AuthenticationError",
    "BadRequestError",
    "ConflictError",
    "InternalServerError",
    "NotFoundError",
    "PermissionDeniedError",
    "RateLimitError",
    "SendeoError",
    "UnprocessableEntityError",
    "WebhookSignatureError",
]


class SendeoError(Exception):
    """Classe de base de toutes les erreurs du SDK."""


class APIConnectionError(SendeoError):
    """L'API n'a pas pu être jointe (réseau, DNS, TLS…)."""

    def __init__(
        self,
        message: str = "Connexion à l'API Sendeo impossible.",
        *,
        request: Optional[httpx.Request] = None,
    ) -> None:
        super().__init__(message)
        self.request = request


class APITimeoutError(APIConnectionError):
    """L'API n'a pas répondu dans le délai (`timeout`)."""

    def __init__(self, *, request: Optional[httpx.Request] = None) -> None:
        super().__init__("L'API Sendeo n'a pas répondu à temps.", request=request)


class APIStatusError(SendeoError):
    """L'API a répondu par un code 4xx ou 5xx.

    `detail` est le champ `detail` de la réponse : un message lisible, ou pour une erreur de format
    (`422`) la liste des champs en cause.
    """

    status_code: int

    def __init__(self, message: str, *, response: httpx.Response, detail: Any) -> None:
        super().__init__(message)
        self.message = message
        self.response = response
        self.status_code = response.status_code
        self.detail = detail

    @property
    def headers(self) -> httpx.Headers:
        return self.response.headers


class BadRequestError(APIStatusError):
    status_code = 400


class AuthenticationError(APIStatusError):
    status_code = 401


class PermissionDeniedError(APIStatusError):
    status_code = 403


class NotFoundError(APIStatusError):
    status_code = 404


class ConflictError(APIStatusError):
    status_code = 409


class UnprocessableEntityError(APIStatusError):
    status_code = 422


class RateLimitError(APIStatusError):
    status_code = 429

    @property
    def retry_after(self) -> Optional[float]:
        """Secondes à attendre avant de réessayer (en-tête `Retry-After`)."""
        return _parse_retry_after(self.response.headers.get("Retry-After"))


class InternalServerError(APIStatusError):
    """Erreur 5xx : réessayer plus tard, avec la même clé d'idempotence."""


class WebhookSignatureError(SendeoError):
    """La signature d'une livraison de webhook est absente, invalide ou trop ancienne."""


_BY_STATUS: dict[int, type[APIStatusError]] = {
    400: BadRequestError,
    401: AuthenticationError,
    403: PermissionDeniedError,
    404: NotFoundError,
    409: ConflictError,
    422: UnprocessableEntityError,
    429: RateLimitError,
}


def _parse_retry_after(value: Optional[str]) -> Optional[float]:
    if value is None:
        return None
    try:
        seconds = float(value)
    except ValueError:
        return None
    return seconds if seconds >= 0 else None


def _message(detail: Any, response: httpx.Response) -> str:
    if isinstance(detail, str) and detail:
        return detail
    if isinstance(detail, list) and detail:
        parts = []
        for error in detail:
            if isinstance(error, dict):
                loc = ".".join(str(p) for p in error.get("loc", []) if p != "body")
                msg = str(error.get("msg", ""))
                parts.append(f"{loc}: {msg}" if loc else msg)
            else:
                parts.append(str(error))
        return "; ".join(parts)
    return f"Erreur HTTP {response.status_code}"


def make_status_error(response: httpx.Response) -> APIStatusError:
    """Exception correspondant à une réponse en erreur (déjà lue)."""
    try:
        body = response.json()
    except ValueError:
        body = None
    detail = body.get("detail") if isinstance(body, dict) else (body or response.text or None)
    cls = _BY_STATUS.get(response.status_code)
    if cls is None:
        cls = InternalServerError if response.status_code >= 500 else APIStatusError
    return cls(_message(detail, response), response=response, detail=detail)
