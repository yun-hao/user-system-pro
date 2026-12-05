import logging
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from app.exceptions import UnsupportedAgentProviderError
from app.schemas import AgentChatRequest, AgentContext
from app.services import agent_service


def test_deepseek_chat_includes_context(agent_sdks, monkeypatch, caplog):
    caplog.set_level(logging.INFO, logger=agent_service.__name__)
    monkeypatch.setattr(agent_service, "LLM_PROVIDER", "  DeepSeek  ")
    deepseek, gemini = agent_sdks
    create = deepseek.return_value.chat.completions.create
    create.return_value.choices = [SimpleNamespace(message=SimpleNamespace(content="  你好  "))]
    request = AgentChatRequest(prompt="我是谁？", context=AgentContext(userId=7, userName="小明"))

    response = agent_service.AgentService().chat(request)

    assert response.reply == "你好"
    arguments = create.call_args.kwargs
    assert arguments["model"] == "test-deepseek-model"
    system, user = arguments["messages"]
    assert system["role"] == "system"
    assert "7:小明" in system["content"]
    assert user == {"role": "user", "content": "我是谁？"}
    gemini.assert_not_called()
    assert (agent_service.__name__, logging.INFO, "Agent 对话完成，provider=deepseek") in caplog.record_tuples
    for private_value in (request.prompt, request.context.userName, response.reply, "test-deepseek-key"):
        assert private_value not in caplog.text


@pytest.mark.parametrize("content", [None, "  "])
def test_gemini_chat_handles_empty_reply(agent_sdks, monkeypatch, content, caplog):
    monkeypatch.setattr(agent_service, "LLM_PROVIDER", "gemini")
    deepseek, gemini = agent_sdks
    generate = gemini.return_value.models.generate_content
    generate.return_value.text = content

    response = agent_service.AgentService().chat(AgentChatRequest(prompt="你好"))

    assert response.reply == "暂时没有生成回复"
    arguments = generate.call_args.kwargs
    assert arguments["model"] == "test-gemini-model"
    assert arguments["contents"] == "你好"
    assert "当前用户" not in arguments["config"].system_instruction
    deepseek.assert_not_called()
    message = "Agent 收到空回复，使用默认回复，provider=gemini"
    assert (agent_service.__name__, logging.WARNING, message) in caplog.record_tuples


def test_chat_uses_fallback_when_adapter_returns_none(agent_sdks, monkeypatch):
    monkeypatch.setattr(agent_service, "LLM_PROVIDER", "deepseek")
    service = agent_service.AgentService()
    # SDK 适配方法内部已经把空内容转为空串，这里单独覆盖 chat() 收到 None 的分支。
    call_model = Mock(return_value=None)
    monkeypatch.setattr(service, "_call_deepseek", call_model)

    response = service.chat(AgentChatRequest(prompt="你好"))

    call_model.assert_called_once()
    assert response.reply == "暂时没有生成回复"


def test_unsupported_provider_raises_domain_error(agent_sdks, monkeypatch):
    monkeypatch.setattr(agent_service, "LLM_PROVIDER", "unknown")
    service = agent_service.AgentService()

    with pytest.raises(UnsupportedAgentProviderError, match="unknown"):
        service.get_status()
    with pytest.raises(UnsupportedAgentProviderError, match="unknown"):
        service.chat(AgentChatRequest(prompt="你好"))
    for sdk in agent_sdks:
        sdk.assert_not_called()
