"""Listes paginées par curseur : itérer une page parcourt tous les éléments, page après page."""

from __future__ import annotations

from collections.abc import AsyncIterator, Awaitable, Generator, Iterator
from typing import Any, Callable, Generic, Optional, TypeVar

from pydantic import BaseModel

_T = TypeVar("_T")

__all__ = ["AsyncPage", "AsyncPaginator", "PageData", "SyncPage"]


class PageData(BaseModel, Generic[_T]):
    """Corps d'une réponse paginée."""

    items: list[_T]
    total: int
    next_cursor: Optional[str] = None


class SyncPage(Generic[_T]):
    """Une page de résultats. `items` ne contient que cette page ; `for x in page` les parcourt
    toutes en demandant les pages suivantes au fil de l'eau."""

    def __init__(self, data: PageData[_T], fetch: Callable[[str], SyncPage[_T]]) -> None:
        self.items: list[_T] = data.items
        self.total: int = data.total
        self.next_cursor: Optional[str] = data.next_cursor
        self._fetch = fetch

    def has_next_page(self) -> bool:
        return self.next_cursor is not None

    def get_next_page(self) -> Optional[SyncPage[_T]]:
        return self._fetch(self.next_cursor) if self.next_cursor is not None else None

    def iter_pages(self) -> Iterator[SyncPage[_T]]:
        page: Optional[SyncPage[_T]] = self
        while page is not None:
            yield page
            page = page.get_next_page()

    def __iter__(self) -> Iterator[_T]:
        for page in self.iter_pages():
            yield from page.items

    def __repr__(self) -> str:
        return (
            f"SyncPage(items={len(self.items)}, total={self.total}, "
            f"next_cursor={self.next_cursor!r})"
        )


class AsyncPage(Generic[_T]):
    """Équivalent asynchrone de `SyncPage` : `async for x in page` parcourt toutes les pages."""

    def __init__(
        self, data: PageData[_T], fetch: Callable[[str], Awaitable[AsyncPage[_T]]]
    ) -> None:
        self.items: list[_T] = data.items
        self.total: int = data.total
        self.next_cursor: Optional[str] = data.next_cursor
        self._fetch = fetch

    def has_next_page(self) -> bool:
        return self.next_cursor is not None

    async def get_next_page(self) -> Optional[AsyncPage[_T]]:
        return await self._fetch(self.next_cursor) if self.next_cursor is not None else None

    async def iter_pages(self) -> AsyncIterator[AsyncPage[_T]]:
        page: Optional[AsyncPage[_T]] = self
        while page is not None:
            yield page
            page = await page.get_next_page()

    async def __aiter__(self) -> AsyncIterator[_T]:
        async for page in self.iter_pages():
            for item in page.items:
                yield item

    def __repr__(self) -> str:
        return (
            f"AsyncPage(items={len(self.items)}, total={self.total}, "
            f"next_cursor={self.next_cursor!r})"
        )


class AsyncPaginator(Generic[_T]):
    """Résultat de `list()` en asynchrone : `await` donne la première page, `async for` parcourt
    directement tous les éléments."""

    def __init__(self, first: Callable[[], Awaitable[AsyncPage[_T]]]) -> None:
        self._first = first

    def __await__(self) -> Generator[Any, None, AsyncPage[_T]]:
        return self._first().__await__()

    async def __aiter__(self) -> AsyncIterator[_T]:
        page = await self._first()
        async for item in page:
            yield item
