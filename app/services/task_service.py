import logging
import sqlite3

from pymysql.constants import ER
from pymysql.err import IntegrityError as MySQLIntegrityError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.exceptions import TaskNotFoundError, UserNotFoundError, ValidationError
from app.models import TaskCreateRequestModel, TaskModel, UserModel

logger = logging.getLogger(__name__)


def _is_request_key_conflict(exc: IntegrityError) -> bool:
    original = exc.orig
    if isinstance(original, sqlite3.IntegrityError):
        return (
            getattr(original, "sqlite_errorcode", None) == sqlite3.SQLITE_CONSTRAINT_UNIQUE
            and str(original) == (
                "UNIQUE constraint failed: task_create_requests.user_id, "
                "task_create_requests.request_id"
            )
        )

    if not isinstance(original, MySQLIntegrityError) or len(original.args) != 2:
        return False

    code, message = original.args
    reported_key = str(message).rpartition(" for key ")[2]
    return code == ER.DUP_ENTRY and reported_key in (
        "'uq_task_create_user_request'",
        "'task_create_requests.uq_task_create_user_request'",
    )


class TaskService:
    def __init__(self, db: Session):
        self.db = db

    def create_task(
        self,
        title: str,
        user_id: int,
        priority: str = "medium",
        *,
        request_id: str | None = None,
    ):
        if self.db.get(UserModel, user_id) is None:
            logger.warning("User not found")
            raise UserNotFoundError(user_id)
        cleaned_title = self._validate_title(title)
        request_query = None
        if request_id is not None:
            request_query = select(TaskCreateRequestModel).where(
                TaskCreateRequestModel.user_id == user_id,
                TaskCreateRequestModel.request_id == request_id,
            )
            record = self.db.scalar(request_query)
            if record is not None:
                logger.warning(
                    "Duplicate request_id for user %s: %s", user_id, request_id
                )
                return self._resolve_create_request(record, cleaned_title, priority)

        task = TaskModel(title=cleaned_title, priority=priority, user_id=user_id)
        try:
            self.db.add(task)
            if request_id is not None:
                self.db.flush()
                req = TaskCreateRequestModel(
                    request_id=request_id,
                    user_id=user_id,
                    task_id=task.id,
                    title=cleaned_title,
                    priority=priority,
                )
                self.db.add(req)
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            if request_query is None or not _is_request_key_conflict(exc):
                logger.error("Error creating task: %s", exc)
                raise
            record = self.db.scalar(request_query)
            if record is None:
                logger.error("IntegrityError but no record found for user %s and request_id %s", user_id, request_id)
                raise
            logger.warning("Duplicate request_id for user %s: %s", user_id, request_id)
            return self._resolve_create_request(record, cleaned_title, priority)
        except Exception as e:
            self.db.rollback()
            logger.error("Error creating task: %s", e)
            raise

        self.db.refresh(task)
        logger.info("用户 %s 新增待办成功, task_id=%s", user_id, task.id)
        return task

    def list_task_by_user(self, user_id: int, status: str | None = None):
        user = self.db.get(UserModel, user_id)
        if not user:
            logger.warning("User not found")
            raise UserNotFoundError(user_id)
        stmt = (
            select(TaskModel).where(TaskModel.user_id == user.id).order_by(TaskModel.id)
        )
        if status is not None:
            stmt = stmt.where(TaskModel.status == status)
        return self.db.scalars(stmt).all()

    def get_task(self, task_id: int):
        task = self.db.get(TaskModel, task_id)
        if task is None:
            logger.warning("Task not found")
            raise TaskNotFoundError(task_id)
        return task

    def delete_task(self, task_id: int):
        task = self.get_task(task_id)
        self.db.delete(task)
        self.db.commit()
        logger.info("待办 %s 删除成功", task_id)

    def update_task(
        self,
        task_id: int,
        title: str | None = None,
        status: str | None = None,
        priority: str | None = None,
    ):
        task = self.get_task(task_id)
        if title is not None:
            task.title = self._validate_title(title)
        if status is not None:
            task.status = status
        if priority is not None:
            task.priority = priority
        self.db.commit()
        self.db.refresh(task)
        logger.info("待办 %s 修改成功", task_id)
        return task

    @staticmethod
    def _validate_title(title: str):
        cleaned = title.strip()
        if not cleaned:
            logger.warning("title cannot be empty")
            raise ValidationError("待办标题不能为空格")
        return cleaned

    def _resolve_create_request(
        self, record: TaskCreateRequestModel, cleaned_title: str, priority: str
    ) -> TaskModel:
        if record.title != cleaned_title or record.priority != priority:
            logger.warning("请求 ID 已用于不同内容，拒绝复用.")
            raise ValidationError("请求 ID 已用于不同内容，拒绝复用 ")
        elif record.task_id is None:
            logger.warning("原待办已被删除，拒绝重建.")
            raise ValidationError("原待办已被删除，拒绝重建.")
        return self.get_task(record.task_id)
