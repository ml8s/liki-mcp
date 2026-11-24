from contextlib import asynccontextmanager

from gateway.gateway import create_app
from httpx2 import ASGITransport, AsyncClient


def test_readyz_pings_only_counsel(monkeypatch):
    seen = []

    class FakeSession:
        async def ping(self):
            seen.append("counsel")

    @asynccontextmanager
    async def fake_upstream_session(config, **kwargs):
        seen.append(config.name)
        yield FakeSession()

    monkeypatch.setattr("gateway.http_routes.upstream_session", fake_upstream_session)

    async def run():
        app = create_app()
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            return await client.get("/readyz")

    response = asyncio_run(run())
    assert response.status_code == 200
    assert response.json() == {"status": "ready"}
    assert seen == ["counsel", "counsel"]


def asyncio_run(awaitable):
    import asyncio

    return asyncio.run(awaitable)
