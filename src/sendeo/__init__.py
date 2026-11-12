"""SDK Python officiel de l'API Sendeo.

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

from sendeo import types, webhooks
from sendeo._base import NOT_GIVEN, NotGiven
from sendeo._client import DEFAULT_BASE_URL, AsyncSendeo, Sendeo
from sendeo._errors import (
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    AuthenticationError,
    BadRequestError,
    ConflictError,
    InternalServerError,
    NotFoundError,
    PermissionDeniedError,
    RateLimitError,
    SendeoError,
    UnprocessableEntityError,
    WebhookSignatureError,
)
from sendeo._pagination import AsyncPage, AsyncPaginator, SyncPage
from sendeo._version import __version__

__all__ = [
    "DEFAULT_BASE_URL",
    "NOT_GIVEN",
    "APIConnectionError",
    "APIStatusError",
    "APITimeoutError",
    "AsyncPage",
    "AsyncPaginator",
    "AsyncSendeo",
    "AuthenticationError",
    "BadRequestError",
    "ConflictError",
    "InternalServerError",
    "NotFoundError",
    "NotGiven",
    "PermissionDeniedError",
    "RateLimitError",
    "Sendeo",
    "SendeoError",
    "SyncPage",
    "UnprocessableEntityError",
    "WebhookSignatureError",
    "__version__",
    "types",
    "webhooks",
]
