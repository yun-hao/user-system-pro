from fastapi import APIRouter, HTTPException
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.exceptions import MissingAgentApiKeyError, UnsupportedAgentProviderError
from app.schemas import AgentChatRequest, AgentChatResponse, AgentStatusResponse
from app.services.agent_service import AgentService

router = APIRouter(prefix="/agent", tags=["Agent"])


@router.post("/chat", response_model=AgentChatResponse)
def chat_with_agent(request: AgentChatRequest):
    try:
        return AgentService().chat(request)
    except StarletteHTTPException:
        raise
    except MissingAgentApiKeyError as exc:
        raise HTTPException(status_code=503, detail="当前模型提供商未配置 API Key") from exc
    except UnsupportedAgentProviderError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail="上游大模型服务调用失败") from exc


@router.get("/status", response_model=AgentStatusResponse)
def agent_status():
    try:
        service = AgentService()
        status = service.get_status()
        return status
    except UnsupportedAgentProviderError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
