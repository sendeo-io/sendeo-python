"""Chaque opération de l'API : méthode du SDK → requête envoyée, et lecture de la réponse
documentée (exemple de l'OpenAPI) par les modèles générés."""

from __future__ import annotations

import inspect
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Optional, Union
from urllib.parse import parse_qs, urlsplit

import pytest
import respx
from pydantic import BaseModel

from sendeo import NOT_GIVEN, AsyncPage, AsyncSendeo, Sendeo, SyncPage
from tests.conftest import BASE_URL, example, operations

CID = "0b7a5b00-0000-4000-8000-000000000001"
RID = "0b7a5b00-0000-4000-8000-000000000002"


@dataclass
class Case:
    call: Callable[[Any], Any]
    path: str
    json: Any = None
    query: dict[str, str] = field(default_factory=dict)
    idempotent: bool = False


CASES: dict[str, Case] = {
    "send": Case(
        lambda c: c.emails.send(
            from_="Boutique <commandes@boutique.fr>",
            to=["a@example.com", {"email": "b@example.com", "name": "B"}],
            template_id=CID,
            variables={"numero": 4521},
            tags=["commande"],
            attachments=[{"filename": "f.txt", "content": b"bonjour"}],
        ),
        "/v1/send",
        json={
            "from": "Boutique <commandes@boutique.fr>",
            "to": ["a@example.com", {"email": "b@example.com", "name": "B"}],
            "template_id": CID,
            "variables": {"numero": 4521},
            "tags": ["commande"],
            "attachments": [{"filename": "f.txt", "content": "Ym9uam91cg=="}],
        },
        idempotent=True,
    ),
    "validate": Case(
        lambda c: c.validate(["a@example.com"]),
        "/v1/validate",
        json={"emails": ["a@example.com"]},
        idempotent=True,
    ),
    "list_messages": Case(
        lambda c: c.messages.list(status="bounced", limit=10, search="a@"),
        "/v1/messages",
        query={"status": "bounced", "limit": "10", "search": "a@"},
    ),
    "get_message": Case(lambda c: c.messages.get(CID), f"/v1/messages/{CID}"),
    "list_contacts": Case(
        lambda c: c.contacts.list(list_id=CID, status="subscribed", cursor="MjU="),
        "/v1/contacts",
        query={"list_id": CID, "status": "subscribed", "cursor": "MjU="},
    ),
    "create_contact": Case(
        lambda c: c.contacts.create(
            "a@example.com", first_name="Ana", list_ids=[CID], attributes={"ville": "Lyon"}
        ),
        "/v1/contacts",
        json={
            "email": "a@example.com",
            "first_name": "Ana",
            "list_ids": [CID],
            "attributes": {"ville": "Lyon"},
        },
        idempotent=True,
    ),
    "import_contacts": Case(
        lambda c: c.contacts.import_csv(b"email\na@example.com\n", list_id=CID),
        "/v1/contacts/import",
    ),
    "get_import": Case(lambda c: c.contacts.get_import(CID), f"/v1/contacts/imports/{CID}"),
    # `+` et `@` encodés : l'adresse désigne bien ce contact.
    "get_contact": Case(
        lambda c: c.contacts.get("a+b@example.com"), "/v1/contacts/a%2Bb%40example.com"
    ),
    "update_contact": Case(
        lambda c: c.contacts.update("a@example.com", first_name="Ana", list_ids=[]),
        "/v1/contacts/a%40example.com",
        json={"first_name": "Ana", "list_ids": []},
    ),
    "delete_contact": Case(
        lambda c: c.contacts.delete("a@example.com"), "/v1/contacts/a%40example.com"
    ),
    "list_lists": Case(lambda c: c.lists.list(), "/v1/lists"),
    "create_list": Case(
        lambda c: c.lists.create("Clients"), "/v1/lists", json={"name": "Clients"}, idempotent=True
    ),
    "update_list": Case(
        lambda c: c.lists.update(CID, description=""), f"/v1/lists/{CID}", json={"description": ""}
    ),
    "delete_list": Case(lambda c: c.lists.delete(CID), f"/v1/lists/{CID}"),
    "list_templates": Case(lambda c: c.templates.list(), "/v1/templates"),
    "create_template": Case(
        lambda c: c.templates.create("Bienvenue", html="<p>Bonjour</p>", subject="Salut"),
        "/v1/templates",
        json={"name": "Bienvenue", "html": "<p>Bonjour</p>", "subject": "Salut"},
        idempotent=True,
    ),
    "get_template": Case(lambda c: c.templates.get(CID), f"/v1/templates/{CID}"),
    "update_template": Case(
        lambda c: c.templates.update(CID, html="<p>v2</p>", base_revision=3),
        f"/v1/templates/{CID}",
        json={"html": "<p>v2</p>", "base_revision": 3},
    ),
    "list_campaigns": Case(
        lambda c: c.campaigns.list(status="draft"), "/v1/campaigns", query={"status": "draft"}
    ),
    "create_campaign": Case(
        lambda c: c.campaigns.create("Soldes", list_ids=[CID], tracking_enabled=False),
        "/v1/campaigns",
        json={"name": "Soldes", "list_ids": [CID], "tracking_enabled": False},
        idempotent=True,
    ),
    "get_campaign": Case(lambda c: c.campaigns.get(CID), f"/v1/campaigns/{CID}"),
    "update_campaign": Case(
        lambda c: c.campaigns.update(CID, subject="Soldes !", reply_to=None),
        f"/v1/campaigns/{CID}",
        json={"subject": "Soldes !", "reply_to": None},
    ),
    "send_campaign": Case(
        lambda c: c.campaigns.send(
            CID, scheduled_at=datetime(2026, 12, 1, 9, 0, tzinfo=timezone.utc)
        ),
        f"/v1/campaigns/{CID}/send",
        json={"scheduled_at": "2026-12-01T09:00:00Z"},
    ),
    "send_campaign_in_one_call": Case(
        lambda c: c.campaigns.create_and_send(
            "Soldes",
            from_="Boutique <news@boutique.fr>",
            subject="Soldes !",
            html="<p>-20 %</p><a href='{{ unsubscribe_url }}'>Désinscription</a>",
            recipients=[{"email": "a@example.com", "custom_id": "u-1"}],
            custom_id="campagne-42",
            idempotency_key="campagne-42",
        ),
        "/v1/campaigns/send",
        json={
            "name": "Soldes",
            "from": "Boutique <news@boutique.fr>",
            "subject": "Soldes !",
            "html": "<p>-20 %</p><a href='{{ unsubscribe_url }}'>Désinscription</a>",
            "recipients": [{"email": "a@example.com", "custom_id": "u-1"}],
            "custom_id": "campagne-42",
        },
        idempotent=True,
    ),
    "list_campaign_recipients": Case(
        lambda c: c.campaigns.recipients.list(
            CID,
            status="opened",
            updated_since=datetime(2026, 12, 1, 9, 0, tzinfo=timezone.utc),
            limit=1000,
        ),
        f"/v1/campaigns/{CID}/recipients",
        query={"status": "opened", "updated_since": "2026-12-01T09:00:00Z", "limit": "1000"},
    ),
    "get_campaign_recipient": Case(
        lambda c: c.campaigns.recipients.get(CID, RID),
        f"/v1/campaigns/{CID}/recipients/{RID}",
    ),
    "get_stats": Case(
        lambda c: c.stats.get(period="7d", kind="transactional"),
        "/v1/stats",
        query={"period": "7d", "kind": "transactional"},
    ),
    "track_event": Case(
        lambda c: c.events.track("a@example.com", "commande", data={"total": 42}),
        "/v1/events",
        json={"email": "a@example.com", "event": "commande", "data": {"total": 42}},
        idempotent=True,
    ),
    "list_webhooks": Case(lambda c: c.webhooks.list(), "/v1/webhooks"),
    "create_webhook": Case(
        lambda c: c.webhooks.create("https://exemple.fr/hook", ["message.delivered"]),
        "/v1/webhooks",
        json={"url": "https://exemple.fr/hook", "events": ["message.delivered"]},
        idempotent=True,
    ),
    "update_webhook": Case(
        lambda c: c.webhooks.update(CID, enabled=True, url=NOT_GIVEN),
        f"/v1/webhooks/{CID}",
        json={"enabled": True},
    ),
    "delete_webhook": Case(lambda c: c.webhooks.delete(CID), f"/v1/webhooks/{CID}"),
}


def test_chaque_operation_a_sa_methode() -> None:
    assert set(CASES) == set(operations())


def _mock(operation_id: str) -> respx.Route:
    method, _, op = operations()[operation_id]
    case = CASES[operation_id]
    status = int(next(code for code in op["responses"] if code.startswith("2")))
    body = example(operation_id)
    response = {"json": body} if body is not None else {}
    return respx.route(method=method, url=f"{BASE_URL}{case.path}").respond(status, **response)


def _check(operation_id: str, route: respx.Route, result: Any) -> None:
    case = CASES[operation_id]
    request = route.calls.last.request
    query = parse_qs(urlsplit(str(request.url)).query)
    assert {k: v[0] for k, v in query.items()} == case.query
    assert ("Idempotency-Key" in request.headers) is case.idempotent
    if case.json is not None:
        assert json.loads(request.content) == case.json
    elif request.method in ("GET", "DELETE"):
        assert request.content == b""
    if example(operation_id) is None:
        assert result is None
    elif isinstance(result, (SyncPage, AsyncPage)):
        assert all(isinstance(item, BaseModel) for item in result.items)
    elif isinstance(result, list):
        assert result and all(isinstance(item, BaseModel) for item in result)
    else:
        assert isinstance(result, BaseModel)


@pytest.mark.parametrize("operation_id", sorted(CASES))
@respx.mock
def test_sync(client: Sendeo, operation_id: str) -> None:
    route = _mock(operation_id)
    result = CASES[operation_id].call(client)
    _check(operation_id, route, result)


@pytest.mark.parametrize("operation_id", sorted(CASES))
@respx.mock
async def test_async(async_client: AsyncSendeo, operation_id: str) -> None:
    route = _mock(operation_id)
    result: Union[Any, Optional[Any]] = CASES[operation_id].call(async_client)
    if inspect.isawaitable(result):
        result = await result
    _check(operation_id, route, result)


@respx.mock
def test_import_multipart(client: Sendeo, tmp_path: Any) -> None:
    route = _mock("import_contacts")
    csv = tmp_path / "clients.csv"
    csv.write_bytes(b"email\na@example.com\n")
    client.contacts.import_csv(csv, update_existing=False)
    request = route.calls.last.request
    assert request.headers["Content-Type"].startswith("multipart/form-data")
    content = request.content
    assert b'filename="clients.csv"' in content
    assert b"a@example.com" in content
    assert b'name="update_existing"\r\n\r\nfalse' in content


@respx.mock
def test_campagne_envoyee_sans_corps(client: Sendeo) -> None:
    route = respx.post(f"{BASE_URL}/v1/campaigns/{CID}/send").respond(
        200, json=example("send_campaign")
    )
    client.campaigns.send(CID)
    assert route.calls.last.request.content == b""


def test_modeles_tolerants() -> None:
    """Un champ ou une valeur d'énumération ajouté par l'API ne casse pas un ancien SDK."""
    from sendeo.types import ContactOut

    data = dict(example("get_contact"), status="archived", nouveau_champ=1)
    contact = ContactOut.model_validate(data)
    assert contact.status == "archived"
    assert contact.model_extra == {"nouveau_champ": 1}
