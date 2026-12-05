from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.services import agent_service

# 用内存 SQLite 做测试隔离，StaticPool 确保单连接内建的表在请求间可见
SQLALCHEMY_TEST_URL = "sqlite:///:memory:"
engine = create_engine(
    SQLALCHEMY_TEST_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture()
def db_session():
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def client(db_session):
    def override_get_db():
        yield db_session

    # 把正式路由里的 get_db 临时偷梁换柱成测试数据库
    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture
def agent_sdks(monkeypatch):
    deepseek = Mock()
    gemini = Mock()
    monkeypatch.setattr(agent_service, "OpenAI", deepseek)
    monkeypatch.setattr(agent_service.genai, "Client", gemini)
    monkeypatch.setattr(agent_service, "DEEPSEEK_API_KEY", "test-deepseek-key")
    monkeypatch.setattr(agent_service, "GEMINI_API_KEY", "test-gemini-key")
    monkeypatch.setattr(agent_service, "DEEPSEEK_MODEL", "test-deepseek-model")
    monkeypatch.setattr(agent_service, "GEMINI_MODEL", "test-gemini-model")
    return deepseek, gemini
