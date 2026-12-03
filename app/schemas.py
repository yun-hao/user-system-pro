from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, ConfigDict, EmailStr


#用户入参模型
class UserCreate(BaseModel):
    name: str
    age: int |None = None
    email: str |None = None
    phone: str |None = None

#出参模型
class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    age: int | None = None
    email: str | None = None
    phone: str | None = None

#updata入参模型
class UserUpdate(BaseModel):
    name: str | None = None
    age: int | None = None
    email: str | None = None
    phone: str | None = None

#task入参模型
class TaskCreate(BaseModel):
    title: str = Field(...,min_length=1,max_length=100)
    priority: Literal["low", "medium", "high"] = "medium"

#task出参模型
class TaskResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id:int
    title: str
    status: str
    priority : str
    created_at: datetime
    user_id: int

#taskupdata 入参模型
class TaskUpdate(BaseModel):
    title: str | None = Field(None, min_length=1, max_length=100)
    status: Literal["todo", "done"] | None = None
    priority: Literal["low", "medium", "high"] | None = None


# 全量出参模型
class UserWithTasks(UserResponse):
    tasks: list[TaskResponse] =[]