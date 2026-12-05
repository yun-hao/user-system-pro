import logging
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.services import agent_service


@pytest.mark.parametrize("provider", ["deepseek", "gemini"])
@pytest.mark.parametrize(
    ("key", "configured"),
    [("test-status-key", True), (None, False), ("", False), (" \t", False)],
    ids=["configured", "none", "empty", "whitespace"],
)
def test_status_reports_active_provider(client, agent_sdks, monkeypatch, provider, key, configured, caplog):
    caplog.set_level(logging.INFO, logger=agent_service.__name__)
    monkeypatch.setattr(agent_service, "LLM_PROVIDER", provider)
    monkeypatch.setattr(agent_service, f"{provider.upper()}_API_KEY", key)

    response = client.get("/agent/status")

    assert response.status_code == 200
    assert response.json() == {
        "provider": provider,
        "model": f"test-{provider}-model",
        "configured": configured,
    }
    for sdk in agent_sdks:
        sdk.assert_not_called()
    message = f"Agent 状态查询成功，provider={provider}，configured={configured}"
    assert (agent_service.__name__, logging.INFO, message) in caplog.record_tuples
    assert "test-status-key" not in caplog.text
    assert "test-deepseek-key" not in caplog.text
    assert "test-gemini-key" not in caplog.text


@pytest.mark.parametrize("provider", ["deepseek", "gemini"])
def test_chat_success(client, agent_sdks, monkeypatch, provider):
    monkeypatch.setattr(agent_service, "LLM_PROVIDER", provider)
    deepseek, gemini = agent_sdks
    create = deepseek.return_value.chat.completions.create
    create.return_value.choices = [SimpleNamespace(message=SimpleNamespace(content="deepseek 回复"))]
    gemini.return_value.models.generate_content.return_value.text = "gemini 回复"

    response = client.post("/agent/chat", json={"prompt": "打个招呼"})

    assert response.status_code == 200
    assert response.json() == {
        "reply": f"{provider} 回复",
        "actions": [{"type": "none", "summary": None}],
        "mode": "live",
    }


@pytest.mark.parametrize("payload", [{}, {"prompt": ""}], ids=["missing-prompt", "empty-prompt"])
def test_chat_rejects_invalid_prompt(client, agent_sdks, payload):
    response = client.post("/agent/chat", json=payload)

    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body", "prompt"]
    for sdk in agent_sdks:
        sdk.assert_not_called()


@pytest.mark.parametrize("provider", ["deepseek", "gemini"])
@pytest.mark.parametrize("key", [None, "", " \t"], ids=["none", "empty", "whitespace"])
def test_chat_missing_key_returns_503(client, agent_sdks, monkeypatch, provider, key, caplog):
    monkeypatch.setattr(agent_service, "LLM_PROVIDER", provider)
    monkeypatch.setattr(agent_service, f"{provider.upper()}_API_KEY", key)

    response = client.post("/agent/chat", json={"prompt": "你好"})

    assert response.status_code == 503
    assert response.json() == {"detail": "当前模型提供商未配置 API Key"}
    message = f"Agent 对话失败，未配置 API Key，provider={provider}"
    assert (agent_service.__name__, logging.WARNING, message) in caplog.record_tuples
    for sdk in agent_sdks:
        sdk.assert_not_called()


@pytest.mark.parametrize("provider", [None, "", " \t", "unknown"], ids=["none", "empty", "whitespace", "unknown"])
def test_unsupported_provider_returns_400(client, agent_sdks, monkeypatch, provider, caplog):
    monkeypatch.setattr(agent_service, "LLM_PROVIDER", provider)

    for response in (client.get("/agent/status"), client.post("/agent/chat", json={"prompt": "你好"})):
        assert response.status_code == 400
        assert "不支持的模型提供商" in response.json()["detail"]
    for operation in ("状态查询", "对话"):
        message = f"Agent {operation}失败，模型提供商不受支持"
        assert (agent_service.__name__, logging.WARNING, message) in caplog.record_tuples
    for sdk in agent_sdks:
        sdk.assert_not_called()


@pytest.mark.parametrize("provider", ["deepseek", "gemini"])
@pytest.mark.parametrize("error_type", [TimeoutError, ValueError])
def test_chat_upstream_failure_returns_502(client, agent_sdks, monkeypatch, provider, error_type, caplog):
    monkeypatch.setattr(agent_service, "LLM_PROVIDER", provider)
    deepseek, gemini = agent_sdks
    private_detail = "test-only upstream detail"
    deepseek.return_value.chat.completions.create.side_effect = error_type(private_detail)
    gemini.return_value.models.generate_content.side_effect = error_type(private_detail)

    response = client.post("/agent/chat", json={"prompt": "你好"})

    assert response.status_code == 502
    assert response.json() == {"detail": "上游大模型服务调用失败"}
    message = f"Agent 模型调用失败，provider={provider}，error_type={error_type.__name__}"
    assert (agent_service.__name__, logging.ERROR, message) in caplog.record_tuples
    assert private_detail not in caplog.text


@pytest.mark.parametrize("error_type", [HTTPException, StarletteHTTPException], ids=["fastapi", "starlette"])
def test_chat_preserves_http_exception(client, agent_sdks, monkeypatch, error_type):
    monkeypatch.setattr(agent_service, "LLM_PROVIDER", "gemini")
    _, gemini = agent_sdks
    gemini.return_value.models.generate_content.side_effect = error_type(
        status_code=429, detail="请稍后再试", headers={"Retry-After": "5"}
    )

    response = client.post("/agent/chat", json={"prompt": "你好"})

    assert response.status_code == 429
    assert response.json() == {"detail": "请稍后再试"}
    assert response.headers["Retry-After"] == "5"
