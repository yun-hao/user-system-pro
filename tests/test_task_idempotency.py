from unittest.mock import DEFAULT, Mock

import pytest
from pymysql.err import IntegrityError as PyMySQLIntegrityError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import TaskCreateRequestModel, TaskModel, UserModel
from app.services.task_service import TaskService


@pytest.fixture
def winning_task(db_session, monkeypatch):
    db_session.add(UserModel(id=7, name="小明", email="member@example.com"))
    db_session.commit()
    task = TaskService(db_session).create_task("写周报", 7, request_id="req-01")
    # 模拟另一个调用首次查询时尚未看到回执。插入、唯一键冲突及回滚后的重查都走 SQLite。
    stale_read = Mock(wraps=db_session.scalar, side_effect=[None, DEFAULT])
    monkeypatch.setattr(db_session, "scalar", stale_read)
    return task


def test_sqlite_request_key_conflict_reuses_committed_task(db_session, winning_task):
    replay = TaskService(db_session).create_task(" 写周报 ", 7, request_id="req-01")

    assert replay.id == winning_task.id
    assert db_session.scalars(select(TaskModel.id)).all() == [winning_task.id]
    assert db_session.scalars(select(TaskCreateRequestModel.task_id)).all() == [winning_task.id]


def test_sqlite_other_unique_constraint_is_not_replayed(db_session, winning_task):
    db_session.add(UserModel(id=8, name="小林", email="member@example.com"))

    with pytest.raises(IntegrityError) as caught:
        TaskService(db_session).create_task("写周报", 7, request_id="req-01")

    assert str(caught.value.orig) == "UNIQUE constraint failed: users.email"
    assert db_session.scalars(select(TaskModel.id)).all() == [winning_task.id]


@pytest.mark.parametrize(
    ("code", "message", "receipt_exists", "should_replay"),
    [
        (1062, "Duplicate entry '7-req-01' for key 'uq_task_create_user_request'", True, True),
        (1062, "Duplicate entry '7-req-01' for key 'task_create_requests.uq_task_create_user_request'", True, True),
        (1062, "Duplicate entry 'uq_task_create_user_request' for key 'users.email'", True, False),
        (1452, "Cannot add or update a child row", True, False),
        (1062, "Duplicate entry '7-req-01' for key 'uq_task_create_user_request'", False, False),
    ],
    ids=["index", "qualified-index", "index-name-in-value", "foreign-key", "missing-receipt"],
)
def test_mysql_only_replays_a_committed_request(code, message, receipt_exists, should_replay):
    db = Mock(spec=Session)
    existing_task = TaskModel(id=23, user_id=7, title="写周报", priority="medium")
    receipt = TaskCreateRequestModel(request_id="req-01", user_id=7, task_id=23, title="写周报", priority="medium")
    db.get.side_effect = [UserModel(id=7, name="小明"), existing_task]
    db.scalar.side_effect = [None, receipt if receipt_exists else None]
    error = IntegrityError("INSERT", {}, PyMySQLIntegrityError(code, message))
    db.commit.side_effect = error

    service = TaskService(db)
    if should_replay:
        assert service.create_task("写周报", 7, request_id="req-01") is existing_task
    else:
        with pytest.raises(IntegrityError) as caught:
            service.create_task("写周报", 7, request_id="req-01")
        assert caught.value is error
    db.rollback.assert_called_once_with()
