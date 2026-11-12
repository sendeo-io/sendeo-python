"""Briques communes aux clients et aux ressources : description d'une requête, valeur omise."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from functools import cache
from typing import Any, Generic, Optional, TypeVar, Union

import httpx
from pydantic import TypeAdapter
from pydantic_core import to_jsonable_python
from typing_extensions import Literal

_T = TypeVar("_T")


class NotGiven:
    """Argument non fourni : le champ n'est pas envoyé (différent de `None`, envoyé à `null`)."""

    _instance: Optional[NotGiven] = None

    def __new__(cls) -> NotGiven:
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __bool__(self) -> Literal[False]:
        return False

    def __repr__(self) -> str:
        return "NOT_GIVEN"


NOT_GIVEN = NotGiven()
# Pour annoter un argument de modification : `name: NotGivenOr[str] = NOT_GIVEN`.
NotGivenOr = Union[_T, NotGiven]


def body(**fields: Any) -> dict[str, Any]:
    """Corps JSON sans les champs non fournis."""
    return {k: v for k, v in fields.items() if not isinstance(v, NotGiven)}


@dataclass
class Request(Generic[_T]):
    """Requête décrite par une ressource, exécutée par le client synchrone ou asynchrone ; `cast`
    est le type de la réponse (`type(None)` pour une réponse vide)."""

    method: str
    path: str
    cast: type[_T]
    params: Optional[Mapping[str, Any]] = None
    json: Any = None
    files: Any = None
    data: Optional[Mapping[str, Any]] = None
    # Route qui accepte `Idempotency-Key` : une clé est générée si l'appelant n'en donne pas.
    idempotent_post: bool = False
    idempotency_key: Optional[str] = None


@cache
def _adapter(cast: Any) -> TypeAdapter[Any]:
    return TypeAdapter(cast)


def parse(cast: type[_T], response: httpx.Response) -> _T:
    if cast is type(None) or response.status_code == 204 or not response.content:
        return None  # type: ignore[return-value]
    # Un adaptateur par type de réponse, construit une seule fois (sa création est coûteuse).
    key: Any = cast
    adapter: TypeAdapter[_T] = _adapter(key)
    return adapter.validate_python(response.json())


def query(params: Optional[Mapping[str, Any]]) -> Optional[dict[str, Any]]:
    """Paramètres d'URL sans les valeurs absentes, convertis en texte (UUID, booléens…)."""
    if params is None:
        return None
    out: dict[str, Any] = {}
    for key, value in params.items():
        if value is None or isinstance(value, NotGiven):
            continue
        value = to_jsonable_python(value)
        out[key] = ("true" if value else "false") if isinstance(value, bool) else value
    return out
