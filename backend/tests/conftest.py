
import pytest
from utils.rate_limiter import limiter
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from fastapi.testclient import TestClient

from main import app
from db import Base, get_db
from models import User, RefreshToken


@pytest.fixture
def test_engine():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool
    )

    # Create only authentication-related tables
    User.__table__.create(bind=engine)
    RefreshToken.__table__.create(bind=engine)

    yield engine

    User.__table__.drop(bind=engine)
    RefreshToken.__table__.drop(bind=engine)
    engine.dispose()


@pytest.fixture
def db_session(test_engine):
    TestingSessionLocal = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=test_engine
    )

    session = TestingSessionLocal()

    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def client(db_session):
    limiter.reset()

    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    test_client = TestClient(
        app,
        headers={
            "Origin": "http://localhost:5173"
        }
    )

    yield test_client

    test_client.close()
    app.dependency_overrides.clear()