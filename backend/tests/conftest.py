from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

import app.models  # noqa: F401
from app.core.database import Base, get_db
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models.user import User
from app.services.seed_service import seed_default_buckets


@pytest.fixture
def test_user(db_session: Session) -> User:
    return db_session.query(User).first()  # type: ignore[return-value]


@pytest.fixture
def db_session(tmp_path) -> Generator[Session, None, None]:
    db_file = tmp_path / "test_ledger.db"
    engine = create_engine(
        f"sqlite:///{db_file}",
        future=True,
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=engine)
    session_factory = sessionmaker(bind=engine, class_=Session, expire_on_commit=False)
    with session_factory() as session:
        user = User(
            email="piyush@example.com",
            full_name="Piyush Mahale",
            password_hash=hash_password("secret123"),
        )
        session.add(user)
        session.commit()
        session.refresh(user)
        seed_default_buckets(session, user.id, include_sample_goal=True)
        yield session
    engine.dispose()


@pytest.fixture
def client(db_session: Session, test_user: User) -> Generator[TestClient, None, None]:
    def _override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    token = create_access_token(test_user.id, test_user.email)
    with TestClient(app) as tc:
        tc.headers.update({"Authorization": f"Bearer {token}"})
        yield tc
    app.dependency_overrides.clear()
