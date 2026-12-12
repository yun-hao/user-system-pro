from typing import Literal

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import TaskCreate, TaskResponse, TaskUpdate
from app.services.task_service import TaskService

router = APIRouter(tags=["Tasks"])


def get_task_service(db: Session = Depends(get_db)):
    return TaskService(db)


@router.post("/users/{user_id}/tasks", response_model=TaskResponse, status_code=201)
def create_task(
    user_id: int, task: TaskCreate, service: TaskService = Depends(get_task_service)
):
    task = service.create_task(
        user_id=user_id, title=task.title, priority=task.priority
    )
    return task


@router.get("/users/{user_id}/tasks", response_model=list[TaskResponse])
def get_tasks_by_user(
    user_id: int,
    status: Literal["todo", "done"] | None = None,
    service: TaskService = Depends(get_task_service),
):
    return service.list_task_by_user(user_id=user_id, status=status)


@router.get("/tasks/{task_id}", response_model=TaskResponse)
def get_task(task_id: int, service: TaskService = Depends(get_task_service)):
    return service.get_task(task_id=task_id)


@router.patch("/tasks/{task_id}", response_model=TaskResponse)
def update_task(
    task_id: int, task: TaskUpdate, service: TaskService = Depends(get_task_service)
):
    task = service.update_task(
        task_id=task_id, title=task.title, priority=task.priority, status=task.status
    )
    return task


@router.delete("/tasks/{task_id}", status_code=204)
def delete_task(task_id: int, service: TaskService = Depends(get_task_service)):
    service.delete_task(task_id=task_id)
