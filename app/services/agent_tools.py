import json

from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.exceptions import TaskNotFoundError, UserNotFoundError
from app.exceptions import ValidationError as TaskValidationError
from app.schemas.agent import AgentAction, GetUserTasksArgs, UpdateTaskStatusArgs
from app.schemas.task import TaskCreate, TaskResponse
from app.services.task_service import TaskService

DEEPSEEK_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_user_tasks",
            "description": "查询指定用户的待办任务列表。当用户询问某人或自己的任务、待办事项或完成情况时调用。",
            "parameters": GetUserTasksArgs.model_json_schema(),
        },
    },
    {
        "type": "function",
        "function": {
            "name": "update_task_status",
            "description": "更新指定任务的状态。当用户想要标记任务为已完成或未完成时调用。",
            "parameters": UpdateTaskStatusArgs.model_json_schema(),
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_task",
            "description": "创建工作台当前选中的成员的待办任务。当用户想要添加新的待办任务时调用。",
            "parameters": TaskCreate.model_json_schema(),
        },
    },
]


def run_get_user_tasks(db: Session, user_id: int, status: str | None = None):
    try:
        params = GetUserTasksArgs.model_validate({"user_id": user_id, "status": status})
    except ValidationError as exc:
        if exc.errors()[0]["loc"] == ("user_id",):
            return {"ok": False, "error": "user_id 必须是正整数"}
        return {"ok": False, "error": "status 只能是 todo 或 done"}

    service = TaskService(db)
    try:
        tasks_orm = service.list_task_by_user(
            user_id=params.user_id, status=params.status
        )
    except UserNotFoundError as e:
        return {"ok": False, "error": str(e)}
    task_items = [
        TaskResponse.model_validate(task).model_dump(mode="json") for task in tasks_orm
    ]

    return {
        "ok": True,
        "user_id": params.user_id,
        "status": params.status,
        "count": len(task_items),
        "tasks": task_items,
    }


def run_update_task_status(
    db: Session, task_id: int, new_status: str, *, selected_user_id: int | None = None
):
    service = TaskService(db)
    if selected_user_id is None:
        return {"ok": False, "error": "请先在工作台选择成员，再更新待办状态"}
    try:
        task = service.get_task(task_id)
    except TaskNotFoundError as e:
        return {"ok": False, "error": str(e)}
    if task.user_id != selected_user_id:
        return {
            "ok": False,
            "error": f"任务 {task_id} 不属于当前选择的成员 {selected_user_id}",
        }

    if task.status == new_status:
        return {
            "ok": True,
            "changed": False,
            "message": f"任务 {task_id} 状态已是 {new_status}",
        }

    updated = service.update_task(task_id=task_id, status=new_status)
    return {
        "ok": True,
        "changed": True,
        "task_id": updated.id,
        "status": updated.status,
        "message": f"任务 {task_id} 状态已更新为 {new_status}",
    }


def run_create_task(
    db: Session,
    title: str,
    priority: str,
    *,
    selected_user_id: int | None = None,
    request_id: str | None = None,
):
    if selected_user_id is None:
        return {"ok": False, "error": "请先在工作台选择成员，再创建待办任务"}
    service = TaskService(db)
    try:
        task = service.create_task(
            title=title,
            priority=priority,
            user_id=selected_user_id,
            request_id=request_id,
        )
        return {
            "ok": True,
            "task_id": task.id,
            "title": task.title,
            "status": task.status,
            "priority": task.priority,
            "user_id": task.user_id,
            "message": f"已为成员 {selected_user_id} 创建任务 {task.id}: {task.title}",
        }
    except (UserNotFoundError, TaskValidationError) as e:
        return {"ok": False, "error": str(e)}


def execute_tool(
    db: Session,
    name: str,
    raw_arguments: str | None,
    *,
    selected_user_id: int | None = None,
    request_id: str | None = None,
) -> tuple[dict, AgentAction]:
    try:
        args = json.loads(raw_arguments or "{}")
        if not isinstance(args, dict):
            raise TypeError("工具参数必须是JSON对象")
    except (json.JSONDecodeError, TypeError) as e:
        return (
            {"ok": False, "error": str(e)},
            AgentAction(type="tool_call", summary="解析失败"),
        )
    if name == "get_user_tasks":
        user_id = args.get("user_id")
        status = args.get("status")
        result = run_get_user_tasks(db, user_id, status)
        if result["ok"]:
            return (
                result,
                AgentAction(
                    type="tool_call", summary=f"{user_id}的任务(共{result['count']})"
                ),
            )
        else:
            return (
                result,
                AgentAction(
                    type="tool_call", summary=f"{user_id}的任务失败:{result['error']}"
                ),
            )
    elif name == "update_task_status":
        try:
            params = UpdateTaskStatusArgs.model_validate(args)
        except ValidationError as e:
            return (
                {"ok": False, "error": str(e)},
                AgentAction(type="tool_call", summary="参数验证失败"),
            )
        result = run_update_task_status(
            db, params.task_id, params.status, selected_user_id=selected_user_id
        )
        if result["ok"] and result["changed"]:
            return (
                result,
                AgentAction(
                    type="tasks_mutated",
                    summary=f"任务{params.task_id}状态更新为{params.status}",
                ),
            )
        elif result["ok"] and not result["changed"]:
            return (
                result,
                AgentAction(
                    type="tool_call",
                    summary=result.get("message"),
                ),
            )
        else:
            return (
                result,
                AgentAction(
                    type="tool_call",
                    summary=f"任务{params.task_id}状态更新失败:{result['error']}",
                ),
            )
    elif name == "create_task":
        try:
            params = TaskCreate.model_validate(args)
        except ValidationError as e:
            return (
                {"ok": False, "error": str(e)},
                AgentAction(type="tool_call", summary="参数验证失败"),
            )
        result = run_create_task(
            db,
            params.title,
            params.priority,
            selected_user_id=selected_user_id,
            request_id=request_id,
        )
        if result["ok"]:
            return (
                result,
                AgentAction(type="tasks_mutated", summary=result["message"]),
            )
        else:
            return (result, AgentAction(type="tool_call", summary=result["error"]))

    else:
        return (
            {"ok": False, "error": f"未知工具: {name}"},
            AgentAction(type="tool_call", summary=f"未知工具：{name}"),
        )
