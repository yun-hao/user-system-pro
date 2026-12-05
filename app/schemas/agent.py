from pydantic import BaseModel, Field


class AgentContext(BaseModel):
    userId: int | None = None
    userName: str | None = None


class AgentChatRequest(BaseModel):
    prompt: str = Field(..., min_length=1)
    context: AgentContext | None = None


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