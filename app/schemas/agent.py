from typing import Literal

from pydantic import BaseModel, Field


class AgentContext(BaseModel):
    userId: int | None = Field(
        default=None,
        strict= True,
        gt =0
    )
    userName: str | None = None


class GetUserTasksArgs(BaseModel):
    user_id: int = Field(
        strict=True,
        gt=0,
        description="目标用户的数字 ID。如果用户问“我的任务”，使用系统提示中当前用户的 ID。",
    )
    status: Literal["todo", "done"] | None = Field(
        default=None,
        description="可选，按任务状态过滤：todo 表示未完成，done 表示已完成。不传则查询全部。",
    )


class AgentChatRequest(BaseModel):
    prompt: str = Field(..., min_length=1)
    context: AgentContext | None = None
    request_id: str | None = Field(
        default=None,
        min_length=1,
        max_length=64,
        description="客户端生成的请求 ID，重试同一条消息时复用。",

    )


class AgentAction(BaseModel):
    type: str = "none"
    summary: str | None = None


class AgentChatResponse(BaseModel):
    reply: str
    actions: list[AgentAction] = Field(default_factory=lambda: [AgentAction(type="none")])
    mode: str = "live"

class AgentStatusResponse(BaseModel):
    provider : str
    model: str
    configured: bool



class UpdateTaskStatusArgs(BaseModel):
    task_id : int = Field(strict= True,gt =0, description="任务的数字 ID")
    status : Literal["todo","done"] = Field(..., description="要将任务改成的目标状态，todo 表示未完成，done 表示已完成")