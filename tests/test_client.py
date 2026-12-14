from __future__ import annotations

import json

import httpx
import pytest
import respx

import sendeo
from sendeo import AsyncSendeo, Sendeo
from tests.conftest import API_KEY, BASE_URL, example

SEND = {"from_": "Boutique <commandes@boutique.fr>", "to": ["a@example.com"], "subject": "S"}


def test_cle_lue_dans_l_environnement(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SENDEO_API_KEY", "sk_env")
    monkeypatch.setenv("SENDEO_BASE_URL", "https://local.test/")
    client = Sendeo()
    assert client.api_key == "sk_env"
    assert client.base_url == "https://local.test"


def test_cle_manquante(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SENDEO_API_KEY", raising=False)
    with pytest.raises(sendeo.SendeoError, match="SENDEO_API_KEY"):
        Sendeo()
    with pytest.raises(sendeo.SendeoError):
        AsyncSendeo()


@respx.mock
def test_en_tetes(client: Sendeo) -> None:
    route = respx.get(f"{BASE_URL}/v1/stats").respond(json=example("get_stats"))
    client.stats.get()
    headers = route.calls.last.request.headers
    assert headers["Authorization"] == f"Bearer {API_KEY}"
    assert headers["User-Agent"] == f"sendeo-python/{sendeo.__version__}"
    assert headers["Accept"] == "application/json"
    assert "Idempotency-Key" not in headers


@respx.mock
def test_en_tetes_supplementaires() -> None:
    route = respx.get(f"{BASE_URL}/v1/stats").respond(json=example("get_stats"))
    client = Sendeo(api_key=API_KEY, base_url=BASE_URL, default_headers={"Accept-Language": "en"})
    client.stats.get()
    assert route.calls.last.request.headers["Accept-Language"] == "en"


@pytest.mark.parametrize(
    ("status", "error"),
    [
        (400, sendeo.BadRequestError),
        (401, sendeo.AuthenticationError),
        (403, sendeo.PermissionDeniedError),
        (404, sendeo.NotFoundError),
        (409, sendeo.ConflictError),
        (422, sendeo.UnprocessableEntityError),
        (429, sendeo.RateLimitError),
        (418, sendeo.APIStatusError),
        (500, sendeo.InternalServerError),
        (503, sendeo.InternalServerError),
    ],
)
@respx.mock
def test_erreurs(status: int, error: type[sendeo.APIStatusError]) -> None:
    respx.get(f"{BASE_URL}/v1/contacts/a%40example.com").respond(
        status, json={"detail": "Message lisible."}
    )
    client = Sendeo(api_key=API_KEY, base_url=BASE_URL, max_retries=0)
    with pytest.raises(error) as info:
        client.contacts.get("a@example.com")
    assert type(info.value) is error
    assert info.value.status_code == status
    assert info.value.detail == "Message lisible."
    assert str(info.value) == "Message lisible."


@respx.mock
def test_erreur_de_format(client: Sendeo) -> None:
    detail = [
        {"type": "missing", "loc": ["body", "to"], "msg": "Champ obligatoire"},
        {"type": "value_error", "loc": ["body", "to", 0, "email"], "msg": "Adresse invalide"},
    ]
    respx.post(f"{BASE_URL}/v1/send").respond(422, json={"detail": detail})
    with pytest.raises(sendeo.UnprocessableEntityError) as info:
        client.send(**SEND)
    assert info.value.detail == detail
    assert str(info.value) == "to: Champ obligatoire; to.0.email: Adresse invalide"


@respx.mock
def test_erreur_sans_json(client: Sendeo) -> None:
    respx.get(f"{BASE_URL}/v1/stats").respond(502, text="Bad Gateway")
    with pytest.raises(sendeo.InternalServerError) as info:
        client.stats.get()
    assert info.value.detail == "Bad Gateway"


@respx.mock
def test_nouvel_essai_apres_429(client: Sendeo) -> None:
    route = respx.get(f"{BASE_URL}/v1/stats").mock(
        side_effect=[
            httpx.Response(429, headers={"Retry-After": "1"}, json={"detail": "Trop"}),
            httpx.Response(200, json=example("get_stats")),
        ]
    )
    client.stats.get()
    assert route.call_count == 2


@respx.mock
def test_429_de_l_offre_non_rejoue(client: Sendeo) -> None:
    """Sans `Retry-After`, un 429 vient d'une limite de l'offre : réessayer est inutile."""
    route = respx.post(f"{BASE_URL}/v1/validate").respond(
        429, json={"detail": "Disponible à partir de l'offre Essentiel."}
    )
    with pytest.raises(sendeo.RateLimitError) as info:
        client.validate(["a@example.com"])
    assert route.call_count == 1
    assert info.value.retry_after is None


@respx.mock
def test_abandon_apres_max_retries(client: Sendeo) -> None:
    route = respx.get(f"{BASE_URL}/v1/stats").respond(503, json={"detail": "Indisponible"})
    with pytest.raises(sendeo.InternalServerError):
        client.stats.get()
    assert route.call_count == 3  # premier essai + 2 nouveaux essais


@respx.mock
def test_pas_de_nouvel_essai_sur_4xx(client: Sendeo) -> None:
    route = respx.get(f"{BASE_URL}/v1/stats").respond(400, json={"detail": "Non"})
    with pytest.raises(sendeo.BadRequestError):
        client.stats.get()
    assert route.call_count == 1


@respx.mock
def test_erreur_reseau_rejouee(client: Sendeo) -> None:
    route = respx.get(f"{BASE_URL}/v1/stats").mock(
        side_effect=[httpx.ConnectError("coupé"), httpx.Response(200, json=example("get_stats"))]
    )
    client.stats.get()
    assert route.call_count == 2


@respx.mock
def test_erreur_reseau_definitive(client: Sendeo) -> None:
    respx.get(f"{BASE_URL}/v1/stats").mock(side_effect=httpx.ConnectError("coupé"))
    with pytest.raises(sendeo.APIConnectionError):
        client.stats.get()
    respx.get(f"{BASE_URL}/v1/messages").mock(side_effect=httpx.ReadTimeout("lent"))
    with pytest.raises(sendeo.APITimeoutError):
        client.messages.list()


@respx.mock
def test_cle_d_idempotence_generee_et_conservee(client: Sendeo) -> None:
    route = respx.post(f"{BASE_URL}/v1/send").mock(
        side_effect=[
            httpx.Response(500, json={"detail": "Erreur"}),
            httpx.Response(202, json=example("send")),
        ]
    )
    client.send(**SEND)
    first, second = (call.request.headers["Idempotency-Key"] for call in route.calls)
    assert first == second
    assert len(first) == 36


@respx.mock
def test_cle_d_idempotence_fournie(client: Sendeo) -> None:
    route = respx.post(f"{BASE_URL}/v1/send").respond(202, json=example("send"))
    client.send(**SEND, idempotency_key="commande-4521")
    assert route.calls.last.request.headers["Idempotency-Key"] == "commande-4521"


@respx.mock
def test_campagne_en_un_appel_rejouee_avec_la_cle_fournie(client: Sendeo) -> None:
    """La clé de l'appelant, et non une clé générée, est rejouée : la relancer plus tard avec la
    même clé ne renvoie rien en double."""
    route = respx.post(f"{BASE_URL}/v1/campaigns/send").mock(
        side_effect=[
            httpx.Response(503, json={"detail": "Erreur"}),
            httpx.Response(202, json=example("send_campaign_in_one_call")),
        ]
    )
    result = client.campaigns.create_and_send(
        "Soldes",
        from_="news@boutique.fr",
        subject="Soldes !",
        html="{{ unsubscribe_url }}",
        recipients=[sendeo.types.CampaignRecipientIn(email="a@example.com", custom_id="u-1")],
        idempotency_key="campagne-42",
    )
    keys = [call.request.headers["Idempotency-Key"] for call in route.calls]
    assert keys == ["campagne-42", "campagne-42"]
    assert result.recipients[0].recipient_id is not None


@respx.mock
def test_post_sans_idempotence_jamais_rejoue(client: Sendeo) -> None:
    """Lancer une campagne deux fois l'enverrait deux fois : pas de nouvel essai."""
    route = respx.post(f"{BASE_URL}/v1/campaigns/c1/send").respond(503, json={"detail": "x"})
    with pytest.raises(sendeo.InternalServerError):
        client.campaigns.send("c1")
    assert route.call_count == 1
    assert "Idempotency-Key" not in route.calls.last.request.headers


@respx.mock
def test_import_jamais_rejoue(client: Sendeo) -> None:
    route = respx.post(f"{BASE_URL}/v1/contacts/import").mock(side_effect=httpx.ConnectError("x"))
    with pytest.raises(sendeo.APIConnectionError):
        client.contacts.import_csv(b"email\na@example.com\n")
    assert route.call_count == 1


def test_delai_avant_nouvel_essai() -> None:
    client = Sendeo(api_key=API_KEY)
    limited = httpx.Response(429, headers={"Retry-After": "7"})
    assert client._retry_delay(0, limited) == 7
    assert client._retry_delay(0, httpx.Response(429, headers={"Retry-After": "3600"})) == 60
    assert 0.375 <= client._retry_delay(0, None) <= 0.5
    assert 6 <= client._retry_delay(10, httpx.Response(503)) <= 8


@respx.mock
def test_rate_limit_retry_after() -> None:
    respx.get(f"{BASE_URL}/v1/stats").respond(
        429, headers={"Retry-After": "12"}, json={"detail": "Trop de requêtes."}
    )
    client = Sendeo(api_key=API_KEY, base_url=BASE_URL, max_retries=0)
    with pytest.raises(sendeo.RateLimitError) as info:
        client.stats.get()
    assert info.value.retry_after == 12


@respx.mock
def test_client_http_fourni() -> None:
    http = httpx.Client(headers={"X-Proxy": "1"})
    route = respx.get(f"{BASE_URL}/v1/stats").respond(json=example("get_stats"))
    with Sendeo(api_key=API_KEY, base_url=BASE_URL, http_client=http) as client:
        client.stats.get()
    assert route.calls.last.request.headers["X-Proxy"] == "1"
    assert not http.is_closed  # le client fourni n'est pas fermé par le SDK
    http.close()


@respx.mock
async def test_async_nouvel_essai_et_erreur(async_client: AsyncSendeo) -> None:
    route = respx.post(f"{BASE_URL}/v1/send").mock(
        side_effect=[
            httpx.Response(429, headers={"Retry-After": "1"}, json={"detail": "Trop"}),
            httpx.Response(202, json=example("send")),
        ]
    )
    result = await async_client.send(**SEND)
    assert route.call_count == 2
    assert result.messages[0].email
    body = json.loads(route.calls.last.request.content)
    assert body["from"] == SEND["from_"]

    respx.get(f"{BASE_URL}/v1/contacts/x").respond(404, json={"detail": "Introuvable"})
    with pytest.raises(sendeo.NotFoundError):
        await async_client.contacts.get("x")
