"""Vérification des livraisons de webhooks (en-tête `Sendeo-Signature: t=…,v1=…`).

```python
from sendeo.webhooks import construct_event

event = construct_event(request.body, request.headers["Sendeo-Signature"], secret)
if event.type == "message.delivered":
    ...
```
"""

from __future__ import annotations

import hashlib
import hmac
import time
from datetime import datetime
from typing import Any, Optional, Union

from pydantic import BaseModel, ConfigDict, ValidationError

from sendeo._errors import WebhookSignatureError

__all__ = [
    "SIGNATURE_HEADER",
    "TOLERANCE_SECONDS",
    "WebhookEvent",
    "construct_event",
    "verify_signature",
]

SIGNATURE_HEADER = "Sendeo-Signature"
# Une livraison plus ancienne est refusée : protège contre le rejeu d'une requête interceptée.
TOLERANCE_SECONDS = 300


class WebhookEvent(BaseModel):
    """Corps d'une livraison. `id` est stable d'un renvoi à l'autre : servez-vous-en pour ignorer
    les doublons."""

    model_config = ConfigDict(extra="allow")

    id: str
    type: str
    created_at: datetime
    data: dict[str, Any]


def _digest(secret: str, timestamp: str, payload: bytes) -> str:
    signed = timestamp.encode() + b"." + payload
    return hmac.new(secret.encode(), signed, hashlib.sha256).hexdigest()


def _as_bytes(payload: Union[bytes, bytearray, str]) -> bytes:
    return payload.encode("utf-8") if isinstance(payload, str) else bytes(payload)


def verify_signature(
    payload: Union[bytes, bytearray, str],
    header: Optional[str],
    secret: str,
    *,
    tolerance: int = TOLERANCE_SECONDS,
    now: Optional[float] = None,
) -> None:
    """Lève `WebhookSignatureError` si la signature est absente, invalide ou trop ancienne.

    `payload` est le corps **brut** de la requête, tel que reçu, avant tout décodage JSON."""
    if not header:
        raise WebhookSignatureError(f"En-tête {SIGNATURE_HEADER} absent.")
    parts = dict(part.strip().split("=", 1) for part in header.split(",") if "=" in part)
    timestamp, signature = parts.get("t", ""), parts.get("v1", "")
    if not timestamp.isdigit() or not signature:
        raise WebhookSignatureError(f"En-tête {SIGNATURE_HEADER} mal formé.")
    current = time.time() if now is None else now
    if tolerance > 0 and abs(current - int(timestamp)) > tolerance:
        raise WebhookSignatureError("Livraison trop ancienne (horodatage hors tolérance).")
    if not hmac.compare_digest(_digest(secret, timestamp, _as_bytes(payload)), signature):
        raise WebhookSignatureError("Signature invalide.")


def construct_event(
    payload: Union[bytes, bytearray, str],
    header: Optional[str],
    secret: str,
    *,
    tolerance: int = TOLERANCE_SECONDS,
    now: Optional[float] = None,
) -> WebhookEvent:
    """Vérifie la signature puis renvoie l'événement décodé."""
    verify_signature(payload, header, secret, tolerance=tolerance, now=now)
    try:
        return WebhookEvent.model_validate_json(_as_bytes(payload))
    except ValidationError as exc:
        raise WebhookSignatureError("Corps de la livraison illisible.") from exc
