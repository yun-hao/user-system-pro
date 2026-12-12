import json
from copy import deepcopy
from types import SimpleNamespace

import pytest
from sqlalchemy import select

from app.models import TaskCreateRequestModel, TaskModel, UserModel
from app.schemas.agent import GetUserTasksArgs, UpdateTaskStatusArgs
from app.schemas.task import TaskCreate
from app.services import agent_service


def test_chat_pairs_each_tool_result_with_its_call(client, db_session, agent_sdks, monkeypatch):
    monkeypatch.setattr(agent_service, "LLM_PROVIDER", "deepseek")
    db_session.add(UserModel(id=7, name="小明", tasks=[TaskModel(title="写周报")]))
    db_session.commit()

    prompt = "查一下用户 7 和 9999 的未完成待办。"
    reply = "用户 7 有一条未完成待办：写周报。找不到用户 9999。"
    calls = [
        SimpleNamespace(
            id=call_id,
            function=SimpleNamespace(
                name="get_user_tasks",
                arguments=json.dumps({"user_id": user_id, "status": "todo"}),
            ),
        )
        for call_id, user_id in [("call_a", 7), ("call_b", 9999)]
    ]
    messages = iter([
        SimpleNamespace(content=None, tool_calls=calls),
        SimpleNamespace(content=reply),
    ])
    requests = []

    def complete(**kwargs):
        # Service 会继续向原来的 messages 列表追加消息，按请求时刻保存内容。
        requests.append(deepcopy(kwargs))
        return SimpleNamespace(choices=[SimpleNamespace(message=next(messages))])

    deepseek, _ = agent_sdks
    deepseek.return_value.chat.completions.create.side_effect = complete
    response = client.post("/agent/chat", json={"prompt": prompt})

    assert response.status_code == 200
    body = response.json()
    assert body["reply"] == reply
    assert body["actions"] == [
        {"type": "tool_call", "summary": "7的任务(共1)"},
        {"type": "tool_call", "summary": "9999的任务失败:User 9999 not found"},
    ]

    first, second = requests
    assert [m["role"] for m in first["messages"]] == ["system", "user"]
    system_prompt = first["messages"][0]["content"]
    assert all(term in system_prompt for term in ("查询", "更新", "待办"))
    assert "引导用户在工作台操作" in system_prompt
    functions = {tool["function"]["name"]: tool["function"] for tool in first["tools"]}
    assert functions["get_user_tasks"]["parameters"] == GetUserTasksArgs.model_json_schema()
    assert functions["update_task_status"]["parameters"] == UpdateTaskStatusArgs.model_json_schema()
    assert functions["create_task"]["parameters"] == TaskCreate.model_json_schema()
    assert second["messages"][:2] == first["messages"]
    assistant, *results = second["messages"][2:]
    assert assistant["role"] == "assistant"
    for recorded, call in zip(assistant["tool_calls"], calls, strict=True):
        assert recorded["id"] == call.id
        assert recorded["function"]["name"] == call.function.name
        assert json.loads(recorded["function"]["arguments"]) == json.loads(call.function.arguments)
    assert [m["role"] for m in results] == ["tool", "tool"]
    by_call = {m["tool_call_id"]: json.loads(m["content"]) for m in results}
    assert by_call["call_a"]["ok"] is True
    assert [task["title"] for task in by_call["call_a"]["tasks"]] == ["写周报"]
    assert by_call["call_b"] == {"ok": False, "error": "User 9999 not found"}


@pytest.mark.parametrize(
    ("context", "initial_status", "ok", "action_type"),
    [
        ({"userId": 7}, "todo", True, "tasks_mutated"),
        ({"userId": 7}, "done", True, "tool_call"),
        ({"userId": 8}, "todo", False, "tool_call"),
        (None, "todo", False, "tool_call"),
        ({"userName": "小明"}, "todo", False, "tool_call"),
    ],
    ids=["owner-id-only", "already-done", "other-member", "no-context", "name-only"],
)
def test_chat_updates_selected_members_task(
    client, db_session, agent_sdks, monkeypatch, context, initial_status, ok, action_type
):
    monkeypatch.setattr(agent_service, "LLM_PROVIDER", "deepseek")
    task = TaskModel(id=23, title="写周报", status=initial_status)
    db_session.add_all([UserModel(id=7, name="小明", tasks=[task]), UserModel(id=8, name="小林")])
    db_session.commit()

    call = SimpleNamespace(
        id="call_update",
        function=SimpleNamespace(name="update_task_status", arguments='{"task_id":23,"status":"done"}'),
    )
    messages = [
        SimpleNamespace(content=None, tool_calls=[call]),
        SimpleNamespace(content="已收到工具结果"),
    ]
    deepseek, _ = agent_sdks
    create = deepseek.return_value.chat.completions.create
    create.side_effect = [SimpleNamespace(choices=[SimpleNamespace(message=m)]) for m in messages]

    response = client.post("/agent/chat", json={"prompt": "把任务 23 标记为完成", "context": context})

    assert response.status_code == 200
    assert [a["type"] for a in response.json()["actions"]] == [action_type]
    assert create.call_count == 2
    receipt = create.call_args.kwargs["messages"][-1]
    assert receipt["tool_call_id"] == call.id
    result = json.loads(receipt["content"])
    assert result["ok"] is ok
    if ok:
        assert result["changed"] is (initial_status != "done")
        assert "error" not in result
    else:
        assert result["error"]
    db_session.refresh(task)
    assert task.status == ("done" if ok else initial_status)


def test_chat_rejects_boolean_member_id(client, agent_sdks):
    response = client.post("/agent/chat", json={"prompt": "你好", "context": {"userId": True}})

    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body", "context", "userId"]
    for sdk in agent_sdks:
        sdk.assert_not_called()


@pytest.mark.parametrize(
    ("member_id", "arguments", "created"),
    [
        (7, {"title": "写周报"}, True),
        (7, {"title": "写周报", "priority": "urgent"}, False),
        (None, {"title": "写周报"}, False),
        (999, {"title": "写周报"}, False),
        (7, {"title": "   "}, False),
    ],
    ids=["created", "invalid-priority", "no-member", "unknown-member", "blank-title"],
)
def test_chat_create_task_action_matches_write(
    client, db_session, agent_sdks, monkeypatch, member_id, arguments, created
):
    monkeypatch.setattr(agent_service, "LLM_PROVIDER", "deepseek")
    db_session.add(UserModel(id=7, name="小明"))
    db_session.commit()

    call = SimpleNamespace(
        id="call_create",
        function=SimpleNamespace(name="create_task", arguments=json.dumps(arguments, ensure_ascii=False)),
    )
    messages = [SimpleNamespace(content=None, tool_calls=[call]), SimpleNamespace(content="已收到回执")]
    deepseek, _ = agent_sdks
    create = deepseek.return_value.chat.completions.create
    create.side_effect = [SimpleNamespace(choices=[SimpleNamespace(message=m)]) for m in messages]
    context = {"userId": member_id} if member_id is not None else None

    response = client.post("/agent/chat", json={"prompt": "帮我建个待办", "context": context})

    assert response.status_code == 200
    assert create.call_count == 2
    receipt = create.call_args.kwargs["messages"][-1]
    assert receipt["tool_call_id"] == call.id
    result = json.loads(receipt["content"])
    assert result["ok"] is created
    [action] = response.json()["actions"]
    tasks = db_session.scalars(select(TaskModel)).all()
    if created:
        assert action == {"type": "tasks_mutated", "summary": result["message"]}
        [task] = tasks
        assert task.id == result["task_id"]
        assert (task.user_id, task.title, task.priority) == (7, "写周报", "medium")
    else:
        assert result["error"]
        assert action["type"] == "tool_call"
        assert tasks == []


def test_chat_retry_after_timeout_reuses_both_created_tasks(client, db_session, agent_sdks, monkeypatch):
    monkeypatch.setattr(agent_service, "LLM_PROVIDER", "deepseek")
    db_session.add(UserModel(id=7, name="小明"))
    db_session.commit()
    deepseek, _ = agent_sdks
    create = deepseek.return_value.chat.completions.create
    plan = [
        ("get_user_tasks", {"user_id": 7}),
        ("create_task", {"title": "写周报"}),
        ("create_task", {"title": "买牛奶"}),
    ]
    payload = {"prompt": "查待办，再建写周报和买牛奶", "context": {"userId": 7}, "request_id": "req-01"}
    attempts = []
    for attempt in (1, 2):
        calls = [
            SimpleNamespace(
                id=f"call_{attempt}_{index}",
                function=SimpleNamespace(name=name, arguments=json.dumps(args, ensure_ascii=False)),
            )
            for index, (name, args) in enumerate(plan)
        ]
        first_message = SimpleNamespace(content=None, tool_calls=calls)
        final_reply = SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content="已处理"))])
        create.side_effect = [
            SimpleNamespace(choices=[SimpleNamespace(message=first_message)]),
            TimeoutError() if attempt == 1 else final_reply,
        ]

        response = client.post("/agent/chat", json=payload)

        assert response.status_code == (502 if attempt == 1 else 200)
        receipts = [m for m in create.call_args.kwargs["messages"] if m["role"] == "tool"]
        assert [m["tool_call_id"] for m in receipts] == [call.id for call in calls]
        results = [json.loads(m["content"]) for m in receipts]
        assert all(result["ok"] for result in results)
        ids = [result["task_id"] for result in results[1:]]
        assert len(set(ids)) == 2
        assert db_session.execute(select(TaskModel.id, TaskModel.title).order_by(TaskModel.id)).all() == [
            (ids[0], "写周报"), (ids[1], "买牛奶"),
        ]
        records = db_session.scalars(select(TaskCreateRequestModel)).all()
        assert len(records) == 2
        assert {record.task_id for record in records} == set(ids)
        assert len({record.request_id for record in records}) == 2
        attempts.append(ids)

    assert attempts[0] == attempts[1]


def tool_call_response(call_id, name, **arguments):
    function = SimpleNamespace(name=name, arguments=json.dumps(arguments))
    call = SimpleNamespace(id=call_id, function=function)
    message = SimpleNamespace(content=None, tool_calls=[call])
    return SimpleNamespace(choices=[SimpleNamespace(message=message)])


def test_chat_uses_lookup_result_to_update_task(client, db_session, agent_sdks, monkeypatch):
    monkeypatch.setattr(agent_service, "LLM_PROVIDER", "deepseek")
    task = TaskModel(id=23, title="写周报", status="todo")
    db_session.add(UserModel(id=7, name="小明", tasks=[task]))
    db_session.commit()

    def complete(*, messages, **kwargs):
        latest = messages[-1]
        if latest["role"] == "user":
            return tool_call_response("lookup", "get_user_tasks", user_id=7, status="todo")
        result = json.loads(latest["content"])
        if latest["tool_call_id"] == "lookup":
            task_id = result["tasks"][0]["id"]
            return tool_call_response("update", "update_task_status", task_id=task_id, status="done")
        message = SimpleNamespace(content=result["message"], tool_calls=[])
        return SimpleNamespace(choices=[SimpleNamespace(message=message)])

    deepseek, _ = agent_sdks
    create = deepseek.return_value.chat.completions.create
    create.side_effect = complete
    response = client.post("/agent/chat", json={
        "prompt": "把我的第一条未完成待办标为完成", "context": {"userId": 7},
    })

    assert response.status_code == 200
    assert create.call_count == 3
    assert "update_task_status" in {t["function"]["name"] for t in create.call_args_list[1].kwargs["tools"]}
    receipts = [m for m in create.call_args.kwargs["messages"] if m["role"] == "tool"]
    assert [m["tool_call_id"] for m in receipts] == ["lookup", "update"]
    update = json.loads(receipts[-1]["content"])
    assert (update["ok"], update["changed"], update["task_id"]) == (True, True, 23)
    body = response.json()
    assert body["reply"] == update["message"]
    assert [a["type"] for a in body["actions"]] == ["tool_call", "tasks_mutated"]
    db_session.refresh(task)
    assert task.status == "done"


def test_chat_preserves_completed_updates_at_round_limit(client, db_session, agent_sdks, monkeypatch):
    monkeypatch.setattr(agent_service, "LLM_PROVIDER", "deepseek")
    tasks = [TaskModel(id=n, title=f"待办 {n}", status="todo") for n in range(21, 25)]
    db_session.add(UserModel(id=7, name="小明", tasks=tasks))
    db_session.commit()
    deepseek, _ = agent_sdks
    create = deepseek.return_value.chat.completions.create
    create.side_effect = [
        tool_call_response(f"update_{task.id}", "update_task_status", task_id=task.id, status="done")
        for task in tasks
    ]

    response = client.post("/agent/chat", json={
        "prompt": "把我的四条待办标记完成", "context": {"userId": 7},
    })

    assert response.status_code == 200
    assert create.call_count == 4
    assert "上限" in response.json()["reply"]
    assert [a["type"] for a in response.json()["actions"]] == ["tasks_mutated"] * 4
    assert db_session.scalars(select(TaskModel.status).order_by(TaskModel.id)).all() == ["done"] * 4
