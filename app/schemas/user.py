from pydantic import BaseModel, ConfigDict, Field

from app.schemas.task import TaskResponse


class UserCreate(BaseModel):
    name: str
    age: int | None = None
    email: str | None = None
    phone: str | None = None


# 出参模型
class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    age: int | None = None
    email: str | None = None
    phone: str | None = None


# updata入参模型
class UserUpdate(BaseModel):
    name: str | None = None
    age: int | None = None
    email: str | None = None
    phone: str | None = None


# 全量出参模型
class UserWithTasks(UserResponse):
    tasks: list[TaskResponse] = Field(default_factory=list)
