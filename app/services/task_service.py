import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.exceptions import ValidationError, UserNotFoundError, TaskNotFoundError
from app.models import TaskModel, UserModel

logger = logging.getLogger(__name__)


class TaskService:
    def __init__(self, db: Session):
        self.db = db

    def create_task(self, title: str, user_id: int,priority: str = "medium"):
        if self.db.get(UserModel, user_id) is None:
            logger.warning("User not found")
            raise UserNotFoundError(user_id)
        cleaned_title = self._validate_title(title)
        task = TaskModel(title=cleaned_title, priority=priority, user_id=user_id)
        self.db.add(task)
        self.db.commit()
        self.db.refresh(task)
        logger.info("用户 %s 新增待办成功, task_id=%s", user_id, task.id)
        return task

    def list_task_by_user(self, user_id: int, status: str | None = None):
        user = self.db.get(UserModel, user_id)
        if not user:
            logger.warning("User not found")
            raise UserNotFoundError(user_id)
        stmt = select(TaskModel).where(TaskModel.user_id == user.id).order_by(TaskModel.id)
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

    def update_task(self,
                    task_id: int,
                    title: str | None = None,
                    status: str | None = None,
                    priority: str | None = None):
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
            raise ValidationError('待办标题不能为空格')
        return cleaned
