from httpx import AsyncClient, Response, Timeout

from config.settings import settings


class HttpClient:
    """
    Shared httpx client for calls to Keycloak and to ClickHouse.
    """

    def __init__(self) -> None:
        self._client: AsyncClient | None = None

    async def start(self) -> None:
        self._client = AsyncClient(
            timeout=Timeout(settings.UPSTREAM_TIMEOUT_SECONDS),
            follow_redirects=False,
        )

    async def stop(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    async def request(
        self,
        method: str,
        url: str,
        *,
        params: dict[str, str] | None = None,
        headers: dict[str, str] | None = None,
        content: str | None = None,
    ) -> Response:
        if self._client is None:
            message = "http client is not started"
            raise RuntimeError(message)
        return await self._client.request(
            method,
            url,
            params=params,
            headers=headers,
            content=content,
        )


client = HttpClient()
