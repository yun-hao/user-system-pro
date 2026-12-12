import json

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.database import get_db
from app.exceptions import MissingAgentApiKeyError, UnsupportedAgentProviderError
from app.schemas import AgentChatRequest, AgentChatResponse, AgentStatusResponse
from app.services.agent_service import AgentService

router = APIRouter(prefix="/agent", tags=["Agent"])


def encode_event(event: str, payload: dict) -> str:
    data = json.dumps(payload, ensure_ascii=False)
    return f"event: {event}\ndata: {data}\n\n"


async def chat_events(request: AgentChatRequest, db: Session):
    yield encode_event("progress", {"message": "已收到请求，正在处理"})
    try:
        async for event, payload in AgentService(db=db).stream_chat(request):
            yield encode_event(event, payload)
    except MissingAgentApiKeyError:
        yield encode_event("error", {"message": "当前模型提供商未配置 API Key"})
    except TimeoutError:
        yield encode_event("error", {"message": "上游大模型服务调用超时"})
    except UnsupportedAgentProviderError as exc:
        yield encode_event("error", {"message": str(exc)})
    except StarletteHTTPException as exc:
        yield encode_event("error", {"message": exc.detail, "status": exc.status_code})
    except Exception:
        yield encode_event("error", {"message": "上游大模型服务调用失败"})


@router.post("/chat/stream")
def stream_chat(request: AgentChatRequest, db: Session = Depends(get_db)):
    return StreamingResponse(
        chat_events(request, db),
        media_type="text/event-stream",
    )


@router.post("/chat", response_model=AgentChatResponse)
def chat_with_agent(request: AgentChatRequest, db: Session = Depends(get_db)):
    try:
        return AgentService(db=db).chat(request)
    except StarletteHTTPException:
        raise
    except MissingAgentApiKeyError as exc:
        raise HTTPException(
            status_code=503, detail="当前模型提供商未配置 API Key"
        ) from exc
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
