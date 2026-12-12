import json
from unittest.mock import Mock

import pytest

from app.models import TaskModel, UserModel
from app.services import agent_tools


@pytest.fixture
def todo(db_session):
    task = TaskModel(id=23, title="写周报", status="todo")
    db_session.add(UserModel(id=7, name="小明", tasks=[task]))
    db_session.commit()
    return task


def test_update_through_dispatch_persists_and_requests_refresh(db_session, todo):
    args = json.dumps({"task_id": todo.id, "status": "done"})
    result, action = agent_tools.execute_tool(
        db_session, "update_task_status", args, selected_user_id=7
    )

    assert result["ok"] is True
    assert result["changed"] is True
    assert action.type == "tasks_mutated"
    db_session.refresh(todo)
    assert todo.status == "done"


def test_update_missing_task_returns_tool_error(db_session):
    result = agent_tools.run_update_task_status(
        db=db_session, task_id=9999, new_status="done", selected_user_id=7
    )

    assert result["ok"] is False
    assert "9999" in result["error"]


def test_update_rejects_another_members_task(db_session, todo):
    result = agent_tools.run_update_task_status(
        db=db_session, task_id=todo.id, new_status="done", selected_user_id=8
    )

    assert result["ok"] is False
    db_session.refresh(todo)
    assert todo.status == "todo"


def test_dispatch_handles_successful_no_change(db_session, monkeypatch):
    unchanged = {"ok": True, "changed": False, "message": "任务已经是目标状态"}
    monkeypatch.setattr(agent_tools, "run_update_task_status", Mock(return_value=unchanged))
    result, action = agent_tools.execute_tool(
        db_session, "update_task_status", '{"task_id": 23, "status": "done"}',
        selected_user_id=7,
    )

    assert result == unchanged
    assert action.type == "tool_call"
