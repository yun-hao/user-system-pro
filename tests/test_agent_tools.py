from datetime import datetime
from unittest.mock import Mock

import pytest

from app.models import TaskModel, UserModel
from app.services import agent_tools
from app.services.agent_tools import run_get_user_tasks
from app.services.task_service import TaskService


@pytest.fixture
def list_tasks(monkeypatch):
    query = Mock(return_value=[])
    monkeypatch.setattr(TaskService, "list_task_by_user", query)
    return query


def test_get_user_tasks_queries_once_for_valid_id(db_session, list_tasks):
    list_tasks.return_value = [
        TaskModel(
            id=1,
            user_id=7,
            title="写周报",
            status="todo",
            priority="medium",
            created_at=datetime(2026, 12, 9, 9, 0),
        )
    ]

    result = run_get_user_tasks(db_session, user_id=7, status="todo")

    assert result["ok"] is True
    assert result["count"] == 1
    assert [task["title"] for task in result["tasks"]] == ["写周报"]
    list_tasks.assert_called_once_with(user_id=7, status="todo")


@pytest.mark.parametrize("user_id", [True, 0, -1], ids=["boolean", "zero", "negative"])
def test_get_user_tasks_rejects_invalid_id_before_query(db_session, list_tasks, user_id):
    result = run_get_user_tasks(db_session, user_id=user_id, status="todo")

    assert result["ok"] is False
    assert "user_id" in result["error"]
    list_tasks.assert_not_called()


def test_get_user_tasks_returns_empty_when_all_tasks_are_done(db_session):
    user = UserModel(id=7, name="小明")
    user.tasks.append(TaskModel(title="写周报", status="done"))
    db_session.add(user)
    db_session.commit()

    result = run_get_user_tasks(db_session, user_id=7, status="todo")

    assert result == {
        "ok": True,
        "user_id": 7,
        "status": "todo",
        "count": 0,
        "tasks": [],
    }


def test_get_user_tasks_returns_error_for_missing_user(db_session):
    result = run_get_user_tasks(db_session, user_id=9999, status="todo")

    assert result == {"ok": False, "error": "User 9999 not found"}


@pytest.mark.parametrize(
    "tasks",
    [
        [("写周报", "done")],
        [("写周报", "done"), ("整理笔记", "todo")],
    ],
    ids=["done-only", "mixed-statuses"],
)
def test_get_user_tasks_without_status_returns_all_tasks_for_user(db_session, tasks):
    user = UserModel(id=7, name="小明")
    user.tasks = [TaskModel(title=title, status=status) for title, status in tasks]
    other_user = UserModel(id=8, name="小林", tasks=[TaskModel(title="订会议室")])
    db_session.add_all([user, other_user])
    db_session.commit()

    result = run_get_user_tasks(db_session, user_id=7)

    assert result["ok"] is True
    assert result["status"] is None
    assert result["count"] == len(tasks)
    assert {(task["title"], task["status"]) for task in result["tasks"]} == set(tasks)


def test_get_user_tasks_rejects_unknown_status_before_query(db_session, list_tasks):
    result = run_get_user_tasks(db_session, user_id=7, status="doing")

    assert result == {"ok": False, "error": "status 只能是 todo 或 done"}
    list_tasks.assert_not_called()


@pytest.mark.parametrize(
    ("raw_arguments", "error_fragment"),
    [
        pytest.param('{"user_id": 7', "line 1 column", id="invalid-json"),
        pytest.param('[7, "todo"]', "工具参数必须是JSON对象", id="json-array"),
    ],
)
def test_execute_tool_rejects_invalid_arguments_before_dispatch(
    db_session, monkeypatch, raw_arguments, error_fragment
):
    run_tasks = Mock()
    monkeypatch.setattr(agent_tools, "run_get_user_tasks", run_tasks)

    result, action = agent_tools.execute_tool(db_session, "get_user_tasks", raw_arguments)

    assert result["ok"] is False
    assert error_fragment in result["error"]
    assert action.type == "tool_call"
    assert action.summary == "解析失败"
    run_tasks.assert_not_called()


@pytest.mark.parametrize(
    ("name", "raw_arguments", "expected_tool_calls", "expected_error"),
    [
        ("unknown_tool", '{"user_id": 7}', 0, "未知工具: unknown_tool"),
        ("get_user_tasks", '{"user_id": "7"}', 1, "user_id 必须是正整数"),
    ],
    ids=["unknown-tool", "string-id"],
)
def test_execute_tool_dispatch_and_id_validation(
    db_session, list_tasks, monkeypatch,
    name, raw_arguments, expected_tool_calls, expected_error,
):
    run_tasks = Mock(wraps=agent_tools.run_get_user_tasks)
    monkeypatch.setattr(agent_tools, "run_get_user_tasks", run_tasks)

    result, _ = agent_tools.execute_tool(db_session, name, raw_arguments)

    assert result == {"ok": False, "error": expected_error}
    assert run_tasks.call_count == expected_tool_calls
    list_tasks.assert_not_called()
