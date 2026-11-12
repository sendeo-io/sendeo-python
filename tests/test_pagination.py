from __future__ import annotations

from typing import Any

import httpx
import respx

from sendeo import AsyncSendeo, Sendeo
from tests.conftest import BASE_URL, example

CONTACT = example("get_contact")


def _page(emails: list[str], cursor: Any, total: int = 5) -> dict[str, Any]:
    return {
        "items": [dict(CONTACT, email=email) for email in emails],
        "total": total,
        "next_cursor": cursor,
    }


def _pages() -> list[httpx.Response]:
    return [
        httpx.Response(200, json=_page(["a@x.fr", "b@x.fr"], "Mg==")),
        httpx.Response(200, json=_page(["c@x.fr", "d@x.fr"], "NA==")),
        httpx.Response(200, json=_page(["e@x.fr"], None)),
    ]


@respx.mock
def test_parcours_de_toutes_les_pages(client: Sendeo) -> None:
    route = respx.get(f"{BASE_URL}/v1/contacts").mock(side_effect=_pages())
    page = client.contacts.list(limit=2, status="subscribed")
    assert [c.email for c in page.items] == ["a@x.fr", "b@x.fr"]
    assert page.total == 5
    assert page.has_next_page()
    assert [c.email for c in page] == ["a@x.fr", "b@x.fr", "c@x.fr", "d@x.fr", "e@x.fr"]
    cursors = [call.request.url.params.get("cursor") for call in route.calls]
    assert cursors == [None, "Mg==", "NA=="]
    # Les filtres sont conservés d'une page à l'autre.
    assert all(call.request.url.params["status"] == "subscribed" for call in route.calls)
    assert all(call.request.url.params["limit"] == "2" for call in route.calls)


@respx.mock
def test_page_par_page(client: Sendeo) -> None:
    respx.get(f"{BASE_URL}/v1/contacts").mock(side_effect=_pages())
    page = client.contacts.list(limit=2)
    sizes = [len(p.items) for p in page.iter_pages()]
    assert sizes == [2, 2, 1]


@respx.mock
def test_derniere_page(client: Sendeo) -> None:
    respx.get(f"{BASE_URL}/v1/contacts").respond(json=_page(["a@x.fr"], None, total=1))
    page = client.contacts.list()
    assert not page.has_next_page()
    assert page.get_next_page() is None
    assert len(list(page)) == 1


@respx.mock
async def test_async_for_direct(async_client: AsyncSendeo) -> None:
    respx.get(f"{BASE_URL}/v1/contacts").mock(side_effect=_pages())
    emails = [c.email async for c in async_client.contacts.list(limit=2)]
    assert emails == ["a@x.fr", "b@x.fr", "c@x.fr", "d@x.fr", "e@x.fr"]


@respx.mock
async def test_async_await_puis_pages(async_client: AsyncSendeo) -> None:
    respx.get(f"{BASE_URL}/v1/contacts").mock(side_effect=_pages())
    page = await async_client.contacts.list(limit=2)
    assert page.total == 5
    second = await page.get_next_page()
    assert second is not None
    assert [c.email for c in second.items] == ["c@x.fr", "d@x.fr"]


@respx.mock
async def test_async_page_par_page(async_client: AsyncSendeo) -> None:
    respx.get(f"{BASE_URL}/v1/contacts").mock(side_effect=_pages())
    page = await async_client.contacts.list(limit=2)
    sizes = [len(p.items) async for p in page.iter_pages()]
    assert sizes == [2, 2, 1]
