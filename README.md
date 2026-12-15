# Sendeo pour Python

Client Python officiel de l'[API Sendeo](https://api.sendeo.io/v1/docs) : emails transactionnels,
contacts, listes, templates, campagnes, statistiques et webhooks.

- Clients synchrone (`Sendeo`) et asynchrone (`AsyncSendeo`), réponses typées (Pydantic)
- Nouvel essai automatique sur `429`, `5xx` et erreurs réseau, sans risque de double envoi
- Pagination automatique des listes
- Vérification des signatures de webhooks

Python 3.9 ou plus récent.

```bash
pip install sendeo
# ou, dans un projet géré par uv
uv add sendeo
```

## Démarrage

Créez une clé API dans *Développeurs › Clés API* et gardez-la dans une variable d'environnement :

```bash
export SENDEO_API_KEY="sk_…"
```

```python
from sendeo import Sendeo

client = Sendeo()  # lit SENDEO_API_KEY ; ou Sendeo(api_key="sk_…")

result = client.send(
    from_="Boutique <commandes@boutique.fr>",
    to=["client@example.com"],
    subject="Votre commande n° {{ var.numero }}",
    html="<p>Merci pour votre commande !</p>",
    variables={"numero": 4521},
)
print(result.messages[0].id, result.messages[0].status)
```

`from` étant un mot réservé en Python, l'expéditeur s'écrit `from_`.

### Avec un template

```python
client.send(
    from_="Boutique <commandes@boutique.fr>",
    to=[{"email": "jeanne@example.com", "name": "Jeanne", "variables": {"numero": 4521}}],
    template_id="0b0e7d3c-6c43-4bd4-9a35-2f8a5f3e1c11",
    attachments=[{"filename": "facture.pdf", "content": open("facture.pdf", "rb").read()}],
)
```

Le contenu d'une pièce jointe peut être donné en octets : le SDK l'encode en base64.

## Ressources

| Ressource | Méthodes |
|---|---|
| `client.send(...)`, `client.validate(emails)` | envoi transactionnel, validation d'adresses |
| `client.messages` | `list`, `get` |
| `client.contacts` | `list`, `create`, `get`, `update`, `delete`, `import_csv`, `get_import` |
| `client.lists` | `list`, `create`, `update`, `delete` |
| `client.templates` | `list`, `create`, `get`, `update` |
| `client.campaigns` | `list`, `create`, `get`, `update`, `send`, `create_and_send` |
| `client.campaigns.recipients` | `list`, `get` |
| `client.stats` | `get` |
| `client.events` | `track` |
| `client.webhooks` | `list`, `create`, `update`, `delete` |

Les contacts sont désignés par leur adresse email, les autres ressources par leur identifiant.

```python
liste = client.lists.create("Clients")
client.contacts.create("jeanne@example.com", first_name="Jeanne", attributes={"ville": "Lyon"})
client.contacts.update("jeanne@example.com", list_ids=[liste.id])
client.events.track("jeanne@example.com", "commande_validee", data={"total": 89.9})

job = client.contacts.import_csv("clients.csv", list_id=liste.id)
print(client.contacts.get_import(job.id).status)
```

Dans un `update`, seuls les arguments donnés sont envoyés ; `None` efface une valeur facultative
(par exemple `reply_to=None` sur une campagne).

## Campagne en un appel

Depuis votre application, `create_and_send` crée ou met à jour les contacts, une liste à leur nom
et la campagne, puis la lance : tout est créé, ou rien. La réponse associe chaque destinataire à
son `recipient_id`, ou à la raison de son refus, par son email et votre `custom_id`, jamais par
une position.

```python
result = client.campaigns.create_and_send(
    "Soldes d'hiver",
    from_="Boutique <news@boutique.fr>",
    subject="-20 % sur tout le site",
    html=html,  # doit contenir {{ unsubscribe_url }}
    recipients=[
        {"email": "jeanne@example.com", "first_name": "Jeanne", "custom_id": "client-81"},
        {"email": "paul@example.com", "custom_id": "client-82"},
    ],
    custom_id="soldes-2027",
    idempotency_key="soldes-2027",
)
for recipient in result.recipients:
    print(recipient.custom_id, recipient.result, recipient.recipient_id or recipient.reason)
```

`idempotency_key` est obligatoire : rejoué avec la même clé pendant 24 h (après un plantage de votre
application, par exemple), l'appel renvoie la première réponse sans rien envoyer de plus.

L'état de chaque destinataire (envoyé, ouvert, cliqué, bounce, désinscrit…) se relit en masse, jusqu'à
1 000 par page. Pour une synchronisation, ne demandez que les changements depuis la dernière lecture,
moins une minute :

```python
from datetime import timedelta

for recipient in client.campaigns.recipients.list(
    result.campaign_id, updated_since=last_sync - timedelta(minutes=1), limit=1000
):
    save(recipient.custom_id, recipient.status, recipient.updated_at)

detail = client.campaigns.recipients.get(result.campaign_id, recipient_id)  # avec sa chronologie
```

## Pagination

`messages.list`, `contacts.list`, `campaigns.list` et `campaigns.recipients.list` renvoient une page. Itérer dessus parcourt tous
les éléments, en demandant les pages suivantes au fil de l'eau :

```python
for contact in client.contacts.list(status="subscribed", limit=100):
    print(contact.email)

page = client.contacts.list(limit=100)
print(page.total, len(page.items), page.next_cursor)
next_page = page.get_next_page()  # None sur la dernière page
```

## Asynchrone

```python
import asyncio

from sendeo import AsyncSendeo


async def main() -> None:
    async with AsyncSendeo() as client:
        await client.send(from_="…", to=["client@example.com"], subject="…", html="…")
        async for contact in client.contacts.list():
            print(contact.email)


asyncio.run(main())
```

## Erreurs

Chaque erreur de l'API lève une exception dérivée de `sendeo.APIStatusError`, avec `status_code`,
`detail` (le message renvoyé par l'API, ou la liste des champs en cause pour une `422`) et `response`.

| Code | Exception |
|---|---|
| 400 | `BadRequestError` |
| 401 | `AuthenticationError` |
| 403 | `PermissionDeniedError` |
| 404 | `NotFoundError` |
| 409 | `ConflictError` |
| 422 | `UnprocessableEntityError` |
| 429 | `RateLimitError` (`retry_after`) |
| 5xx | `InternalServerError` |
| réseau | `APIConnectionError`, `APITimeoutError` |

```python
import sendeo

try:
    client.contacts.create("jeanne@example.com")
except sendeo.ConflictError:
    pass  # le contact existe déjà
except sendeo.APIStatusError as error:
    print(error.status_code, error.detail)
```

Toutes héritent de `sendeo.SendeoError`. Les messages de l'API sont en français ; pour l'anglais,
passez `default_headers={"Accept-Language": "en"}`.

## Nouvel essai et idempotence

Une requête est réessayée deux fois au plus (`max_retries=2`) sur `408`, `429`, `5xx` ou une erreur
réseau, en respectant `Retry-After`. Un `429` sans cet en-tête (fonction ou quota hors de votre offre)
n'est pas réessayé. Un `POST` n'est réessayé qu'avec une clé d'idempotence : le SDK
en génère une pour chaque envoi ou création, si bien qu'un nouvel essai ne peut pas envoyer deux fois
le même email. Donnez la vôtre pour rendre l'opération sûre d'un appel à l'autre (24 h) :

```python
client.send(..., idempotency_key=f"commande-{commande.id}")
```

Le lancement d'une campagne existante (`campaigns.send`) et l'import CSV ne sont jamais réessayés.
`campaigns.create_and_send` l'est, avec la clé que vous donnez.

```python
client = Sendeo(timeout=10, max_retries=5)
```

## Webhooks

Vérifiez chaque livraison sur le corps **brut** de la requête, avec le secret `whsec_…` reçu à la
création du webhook :

```python
from sendeo import WebhookSignatureError
from sendeo.webhooks import construct_event


@app.post("/webhooks/sendeo")
async def sendeo_webhook(request: Request) -> Response:
    try:
        event = construct_event(
            await request.body(), request.headers.get("Sendeo-Signature"), WEBHOOK_SECRET
        )
    except WebhookSignatureError:
        return Response(status_code=400)
    if event.type == "message.bounced":
        ...
    return Response(status_code=200)
```

Une livraison de plus de 5 minutes est refusée. Un même événement peut arriver deux fois :
`event.id` permet d'ignorer les doublons.

## Configuration

| Argument | Défaut |
|---|---|
| `api_key` | variable `SENDEO_API_KEY` |
| `base_url` | variable `SENDEO_BASE_URL`, sinon `https://api.sendeo.io` |
| `timeout` | 30 s (nombre ou `httpx.Timeout`) |
| `max_retries` | 2 |
| `default_headers` | — |
| `http_client` | un `httpx.Client` / `httpx.AsyncClient` à vous (proxy, transport…) |

## Développement

Les modèles de `src/sendeo/types/_generated.py` sont générés depuis `openapi.json`, copie du schéma
de l'API :

```bash
uv sync
uv run python scripts/generate.py --url https://api.sendeo.io/v1/openapi.json  # mise à jour
uv run ruff check . && uv run ruff format --check . && uv run mypy src && uv run pytest
```

Publication : changer la version dans `pyproject.toml`, `src/sendeo/_version.py` et `CHANGELOG.md`,
puis pousser un tag `vX.Y.Z`.

## Licence

MIT
