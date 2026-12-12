import asyncio
import hashlib
import json
from copy import deepcopy
from unittest.mock import Mock, patch

from openai.types.chat.chat_completion_chunk import Choice

from app.routers.agent import AgentService, chat_events
from app.schemas.agent import AgentAction, AgentChatRequest, AgentChatResponse
from app.services import agent_service


def decode_event(frame):
    event, data = frame.splitlines()
    assert event.startswith("event: ") and data.startswith("data: ")
    return event.removeprefix("event: "), json.loads(data.removeprefix("data: "))


def test_progress_precedes_chat_and_done_preserves_actions(db_session):
    request = AgentChatRequest(prompt="把待办标为完成")
    result = AgentChatResponse(reply="已完成", actions=[AgentAction(type="tasks_mutated")])

    async def service_events():
        yield "done", result.model_dump(mode="json")

    async def check(chat):
        events = chat_events(request, db_session)
        progress = await anext(events)
        chat.assert_not_called()
        assert progress.startswith("event: progress\ndata: ")
        assert progress.endswith("\n\n")
        assert json.loads(progress.split("\ndata: ", 1)[1])["message"]

        done = await anext(events)
        chat.assert_called_once()
        assert chat.call_args.args[1] == request
        assert done.startswith("event: done\ndata: ")
        assert done.endswith("\n\n")
        assert json.loads(done.split("\ndata: ", 1)[1]) == result.model_dump(mode="json")
        assert await anext(events, None) is None

    with patch.object(AgentService, "stream_chat", autospec=True, return_value=service_events()) as chat:
        asyncio.run(check(chat))


def test_stream_relays_tool_result_and_text(client, db_session, agent_sdks, monkeypatch):
    monkeypatch.setattr(agent_service, "LLM_PROVIDER", "deepseek")
    requests = []
    arguments = '{"title":"周报"}'

    async def model_round(self, kwargs):
        requests.append(deepcopy(kwargs))
        if len(requests) == 1:
            yield Choice(index=0, finish_reason="tool_calls", delta={"tool_calls": [{
                "index": 0, "id": "call_1",
                "function": {"name": "create_task", "arguments": arguments},
            }]})
        else:
            yield Choice(index=0, delta={"content": "已"})
            yield Choice(index=0, delta={"content": "创建"}, finish_reason="stop")

    action = AgentAction(type="tasks_mutated", summary="已创建周报")
    execute = Mock(return_value=({"ok": True}, action))
    monkeypatch.setattr(AgentService, "_stream_deepseek_round", model_round)
    monkeypatch.setattr(agent_service, "execute_tool", execute)
    prompt = "为我创建周报"
    response = client.post("/agent/chat/stream", json={
        "prompt": prompt, "context": {"userId": 7, "userName": "小明"}, "request_id": "stream-1",
    })

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    events = [decode_event(frame) for frame in response.text.strip().split("\n\n")]
    assert [event for event, _ in events] == ["progress", "delta", "delta", "done"]
    assert [data["text"] for _, data in events[1:3]] == ["已", "创建"]
    assert events[-1][1] == AgentChatResponse(reply="已创建", actions=[action]).model_dump(mode="json")
    first, second = requests
    assert first["model"] == "test-deepseek-model"
    assert first["tool_choice"] == "auto" and first["tools"] == agent_service.DEEPSEEK_TOOLS
    system, user = first["messages"]
    assert system["role"] == "system" and "7:小明" in system["content"]
    assert user == {"role": "user", "content": prompt}
    assert second["messages"][:2] == first["messages"]
    assistant, tool = second["messages"][2:]
    assert assistant["role"] == "assistant" and assistant["tool_calls"][0]["id"] == "call_1"
    assert tool["role"] == "tool" and tool["tool_call_id"] == "call_1"
    assert json.loads(tool["content"]) == {"ok": True}
    execute.assert_called_once_with(
        db_session, "create_task", arguments, selected_user_id=7,
        request_id=hashlib.sha256(b"stream-1:create_task:1").hexdigest(),
    )


def test_stream_reports_timeout_after_partial_text(client, agent_sdks, monkeypatch):
    monkeypatch.setattr(agent_service, "LLM_PROVIDER", "deepseek")

    async def model_round(self, kwargs):
        yield Choice(index=0, delta={"content": "稍候"})
        raise TimeoutError

    monkeypatch.setattr(AgentService, "_stream_deepseek_round", model_round)
    response = client.post("/agent/chat/stream", json={"prompt": "你好"})
    events = [decode_event(frame) for frame in response.text.strip().split("\n\n")]
    assert [name for name, _ in events] == ["progress", "delta", "error"]
    assert "超时" in events[-1][1]["message"]


def test_gemini_stream_returns_complete_reply(client, agent_sdks, monkeypatch):
    monkeypatch.setattr(agent_service, "LLM_PROVIDER", "gemini")
    _, gemini = agent_sdks
    generate = gemini.return_value.models.generate_content
    generate.return_value.text = "你好"

    response = client.post("/agent/chat/stream", json={"prompt": "打个招呼"})

    events = [decode_event(frame) for frame in response.text.strip().split("\n\n")]
    assert [name for name, _ in events] == ["progress", "done"]
    assert events[-1][1] == AgentChatResponse(reply="你好").model_dump(mode="json")
    generate.assert_called_once()
