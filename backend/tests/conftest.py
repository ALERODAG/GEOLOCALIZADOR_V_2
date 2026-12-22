from types import SimpleNamespace

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import event
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.api.deps import (
    geocoding_provider,
    get_conjunto_catalogo,
    get_ia_conjuntos_service,
    get_ia_geocoding_service,
    routing_provider,
)
from app.database.base import Base
from app.database.connection import get_session
from app.main import app
from app.services.location_service import location_service
from tests.fakes import FakeGeocodingProvider, FakeRoutingProvider


@pytest_asyncio.fixture
async def test_engine():
    engine = create_async_engine(
        "sqlite+aiosqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine.sync_engine, "connect")
    def _configure_sqlite(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys = ON")
        cursor.close()

    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)

    yield engine
    await engine.dispose()


@pytest_asyncio.fixture
async def session_factory(test_engine):
    return async_sessionmaker(
        bind=test_engine,
        expire_on_commit=False,
        autoflush=False,
    )


@pytest_asyncio.fixture(autouse=True)
async def fake_providers():
    geocoder = FakeGeocodingProvider()
    router = FakeRoutingProvider()
    app.dependency_overrides[geocoding_provider] = lambda: geocoder
    app.dependency_overrides[routing_provider] = lambda: router
    app.dependency_overrides[get_conjunto_catalogo] = lambda: None
    app.dependency_overrides[get_ia_conjuntos_service] = lambda: None
    app.dependency_overrides[get_ia_geocoding_service] = lambda: None
    location_service._locations.clear()

    yield SimpleNamespace(geocoder=geocoder, router=router)

    app.dependency_overrides.pop(geocoding_provider, None)
    app.dependency_overrides.pop(routing_provider, None)
    app.dependency_overrides.pop(get_conjunto_catalogo, None)
    app.dependency_overrides.pop(get_ia_conjuntos_service, None)
    app.dependency_overrides.pop(get_ia_geocoding_service, None)
    location_service._locations.clear()


@pytest_asyncio.fixture
async def client(session_factory, fake_providers):
    async def override_get_session():
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_session] = override_get_session

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as test_client:
        yield test_client

    app.dependency_overrides.pop(get_session, None)


@pytest_asyncio.fixture
async def session(session_factory):
    async with session_factory() as db_session:
        yield db_session
