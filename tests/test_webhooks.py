"""Vecteur produit par le backend (`app/services/webhooks/signing.py`, `signature_header`)."""

from __future__ import annotations

import pytest

from sendeo import WebhookSignatureError
from sendeo.webhooks import construct_event, verify_signature

SECRET = "whsec_test_secret"
TIMESTAMP = 1791470000
BODY = (
    b'{"id":"2f9d8c7b-6a5e-4d3c-9b2a-1f0e9d8c7b6a","type":"message.delivered",'
    b'"created_at":"2026-10-08T14:32:08Z","data":{"message_id":'
    b'"6f1c2e4a-3b7d-4c8e-9a10-2b3c4d5e6f70","email":"client@example.com"}}'
)
HEADER = f"t={TIMESTAMP},v1=5a214175b89dcbb512837dff928d7c88c9db1f74a1bdff240ea517149ad325d4"


def test_signature_valide() -> None:
    verify_signature(BODY, HEADER, SECRET, now=TIMESTAMP + 10)
    verify_signature(BODY.decode(), HEADER, SECRET, now=TIMESTAMP)


def test_construct_event() -> None:
    event = construct_event(BODY, HEADER, SECRET, now=TIMESTAMP)
    assert event.id == "2f9d8c7b-6a5e-4d3c-9b2a-1f0e9d8c7b6a"
    assert event.type == "message.delivered"
    assert event.data["email"] == "client@example.com"
    assert event.created_at.year == 2026


@pytest.mark.parametrize(
    ("body", "header", "secret", "now", "message"),
    [
        (BODY + b" ", HEADER, SECRET, TIMESTAMP, "invalide"),
        (BODY, HEADER, "whsec_autre", TIMESTAMP, "invalide"),
        (BODY, HEADER, SECRET, TIMESTAMP + 301, "ancienne"),
        (BODY, HEADER, SECRET, TIMESTAMP - 301, "ancienne"),
        (BODY, None, SECRET, TIMESTAMP, "absent"),
        (BODY, "", SECRET, TIMESTAMP, "absent"),
        (BODY, "v1=abc", SECRET, TIMESTAMP, "mal formé"),
        (BODY, f"t=abc,v1={HEADER[-64:]}", SECRET, TIMESTAMP, "mal formé"),
        (BODY, f"t={TIMESTAMP}", SECRET, TIMESTAMP, "mal formé"),
    ],
)
def test_signature_refusee(body: bytes, header: str, secret: str, now: int, message: str) -> None:
    with pytest.raises(WebhookSignatureError, match=message):
        verify_signature(body, header, secret, now=now)


def test_tolerance_desactivee() -> None:
    verify_signature(BODY, HEADER, SECRET, tolerance=0, now=TIMESTAMP + 10_000)


def test_corps_illisible() -> None:
    import hashlib
    import hmac

    body = b"pas du json"
    digest = hmac.new(SECRET.encode(), f"{TIMESTAMP}.".encode() + body, hashlib.sha256).hexdigest()
    with pytest.raises(WebhookSignatureError, match="illisible"):
        construct_event(body, f"t={TIMESTAMP},v1={digest}", SECRET, now=TIMESTAMP)
