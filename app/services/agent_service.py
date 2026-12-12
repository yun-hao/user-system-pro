import hashlib
import json
import logging

from google import genai
from google.genai import types
from httpx2 import TimeoutException
from openai import APITimeoutError, AsyncOpenAI, OpenAI
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.config import (
    DEEPSEEK_API_KEY,
    DEEPSEEK_BASE_URL,
    DEEPSEEK_MODEL,
    GEMINI_API_KEY,
    GEMINI_MODEL,
    LLM_PROVIDER,
)
from app.exceptions import MissingAgentApiKeyError, UnsupportedAgentProviderError
from app.schemas.agent import (
    AgentAction,
    AgentChatRequest,
    AgentChatResponse,
    AgentStatusResponse,
)
from app.services.agent_tools import DEEPSEEK_TOOLS, execute_tool

logger = logging.getLogger(__name__)


class AgentService:
    def __init__(self, db: Session | None = None):
        self.provider = (LLM_PROVIDER or "").strip().lower()
        self.db = db

    def _prepare_chat(self, request: AgentChatRequest) -> tuple[str, int | None]:
        system_prompt = (
            "你是 User System Pro 工作台的AI助手,请用简洁的中文回答用户的问题"
        )
        user_info = request.context
        selected_user_id = user_info.userId if user_info else None
        if user_info and user_info.userName:
            system_prompt += f" 当前用户是{selected_user_id}:{user_info.userName}"

        if self.provider == "deepseek" and self.db is not None:
            system_prompt += "。你可以正常对话，也可以调用工具查询创建待办或更新所选用户的待办状态。请根据工具返回的结果回答请求。"
        else:
            system_prompt += "。你可以提供对话帮助。需要查看工作台数据时，请用户提供相关内容，再据此回答。"
            system_prompt += (
                "如需创建待办或更新待办状态，请引导用户在工作台操作。"  # 新增这一行
            )

        system_prompt += "如需删除待办，请引导用户在工作台操作。"
        if self.provider == "deepseek":
            api_key = DEEPSEEK_API_KEY
        elif self.provider == "gemini":
            api_key = GEMINI_API_KEY
        else:
            logger.warning("Agent 对话失败，模型提供商不受支持")
            raise UnsupportedAgentProviderError(f"不支持的模型提供商: {self.provider}")

        if not (api_key or "").strip():
            logger.warning("Agent 对话失败，未配置 API Key，provider=%s", self.provider)
            raise MissingAgentApiKeyError
        return system_prompt, selected_user_id

    def _deepseek_request_kwargs(self, system_prompt: str, prompt: str) -> dict:
        kwargs = {
            "model": DEEPSEEK_MODEL,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt},
            ],
        }
        if self.db is not None:
            kwargs["tools"] = DEEPSEEK_TOOLS
            kwargs["tool_choice"] = "auto"
        return kwargs

    async def stream_chat(self, request: AgentChatRequest):
        if self.provider == "gemini":
            response = await run_in_threadpool(self.chat, request)
            yield "done", response.model_dump(mode="json")
            return

        system_prompt, selected_user_id = self._prepare_chat(request)
        request_kwargs = self._deepseek_request_kwargs(system_prompt, request.prompt)
        try:
            async for event in self._stream_deepseek_events(
                request_kwargs,
                selected_user_id=selected_user_id,
                request_id=request.request_id,
            ):
                yield event
        except (APITimeoutError, TimeoutException) as exc:
            logger.error("Agent 流式模型调用超时，provider=%s", self.provider)
            raise TimeoutError("上游大模型服务调用超时") from exc
        except Exception as exc:
            logger.error("Agent 流式调用失败，error_type=%s", type(exc).__name__)
            raise

    def chat(self, request: AgentChatRequest) -> AgentChatResponse:
        system_prompt, selected_user_id = self._prepare_chat(request)
        try:
            if self.provider == "deepseek":
                result = self._call_deepseek(
                    system_prompt,
                    request.prompt,
                    selected_user_id=selected_user_id,
                    request_id=request.request_id,
                )
            else:
                result = self._call_gemini(system_prompt, request.prompt)
        except (APITimeoutError, TimeoutException) as exc:
            logger.error(
                "Agent 模型调用超时，provider=%s，error_type=%s",
                self.provider,
                type(exc).__name__,
            )
            raise TimeoutError("上游大模型服务调用超时") from exc
        except Exception as exc:
            logger.error(
                "Agent 模型调用失败，provider=%s，error_type=%s",
                self.provider,
                type(exc).__name__,
            )
            raise

        if isinstance(result, tuple):
            reply, actions = result
        else:
            reply = result
            actions = [AgentAction(type="none")]

        reply = (reply or "").strip()
        if not reply:
            logger.warning("Agent 收到空回复，使用默认回复，provider=%s", self.provider)
            return AgentChatResponse(reply="暂时没有生成回复", actions=actions)

        logger.info("Agent 对话完成，provider=%s", self.provider)
        return AgentChatResponse(reply=reply, actions=actions)

    async def _stream_deepseek_round(self, request_kwargs: dict):
        async with AsyncOpenAI(
            api_key=DEEPSEEK_API_KEY, base_url=DEEPSEEK_BASE_URL
        ) as client:
            stream = await client.chat.completions.create(
                **request_kwargs,
                stream=True,
            )
            async for chunk in stream:
                if chunk.choices:
                    yield chunk.choices[0]

    async def _stream_deepseek_events(
        self,
        request_kwargs: dict,
        selected_user_id: int | None = None,
        request_id: str | None = None,
    ):

        actions = []
        create_index = 0
        for _ in range(4):
            parts = []
            tools_executed = False
            calls_by_index = {}
            async for choice in self._stream_deepseek_round(request_kwargs):
                text = choice.delta.content
                if text:
                    parts.append(text)
                    yield "delta", {"text": text}
                for tc in choice.delta.tool_calls or []:
                    call = calls_by_index.setdefault(
                        tc.index, {"id": "", "name": "", "arguments": ""}
                    )
                    if tc.function and tc.function.arguments:
                        call["arguments"] += tc.function.arguments
                    if tc.id:
                        call["id"] = tc.id
                    if tc.function and tc.function.name:
                        call["name"] += tc.function.name
                if choice.finish_reason == "stop":
                    response = AgentChatResponse(
                        reply="".join(parts).strip() or "暂时没有生成回复",
                        actions=actions or [AgentAction(type="none")],
                    )
                    yield "done", response.model_dump(mode="json")
                    return
                if choice.finish_reason == "tool_calls":
                    tool_calls = []
                    for index in sorted(calls_by_index):
                        call = calls_by_index[index]
                        if not call["id"] or not call["name"]:
                            raise RuntimeError("模型返回的工具调用缺少 ID 或函数名")
                        tool_calls.append(
                            {
                                "id": call["id"],
                                "type": "function",
                                "function": {
                                    "name": call["name"],
                                    "arguments": call["arguments"],
                                },
                            }
                        )
                    request_kwargs["messages"].append(
                        {
                            "role": "assistant",
                            "content": "".join(parts),
                            "tool_calls": tool_calls,
                        }
                    )

                    for tc in tool_calls:
                        write_key = None

                        if (
                            tc["function"]["name"] == "create_task"
                            and request_id is not None
                        ):
                            create_index += 1
                            write_key = hashlib.sha256(
                                f"{request_id}:create_task:{create_index}".encode()
                            ).hexdigest()
                        result, action = await run_in_threadpool(
                            execute_tool,
                            self.db,
                            tc["function"]["name"],
                            tc["function"]["arguments"],
                            selected_user_id=selected_user_id,
                            request_id=write_key,
                        )
                        actions.append(action)
                        request_kwargs["messages"].append(
                            {
                                "role": "tool",
                                "tool_call_id": tc["id"],
                                "content": json.dumps(result, ensure_ascii=False),
                            }
                        )
                        tools_executed = True
            if not tools_executed:
                raise RuntimeError("模型流未正常结束")

        response = AgentChatResponse(
            reply="已达到本次工具调用上限，请查看工作台确认处理进度", actions=actions
        )
        yield "done", response.model_dump(mode="json")

    def _call_deepseek(
        self,
        system_prompt: str,
        prompt: str,
        selected_user_id: int | None = None,
        request_id: str | None = None,
    ) -> tuple[str, list[AgentAction]]:
        client = OpenAI(api_key=DEEPSEEK_API_KEY, base_url=DEEPSEEK_BASE_URL)
        request_kwargs = self._deepseek_request_kwargs(system_prompt, prompt)
        messages = request_kwargs["messages"]

        actions: list[AgentAction] = []
        create_index = 0
        for _ in range(4):  # 最多循环4轮，避免无限循环
            # 1. 第一轮调用：问模型要不要查工具
            response = client.chat.completions.create(**request_kwargs)
            message = response.choices[0].message
            tool_calls = getattr(message, "tool_calls", None)

            # 2. 没触发工具：普通聊天直接返回
            if not tool_calls:
                reply = (message.content or "").strip()
                return reply, actions or [AgentAction(type="none")]

            # 3. 触发了工具：记下模型的点单指令
            messages.append(
                {
                    "role": "assistant",
                    "content": message.content or "",
                    "tool_calls": [
                        {
                            "id": tc.id,
                            "type": "function",
                            "function": {
                                "name": tc.function.name,
                                "arguments": tc.function.arguments,
                            },
                        }
                        for tc in tool_calls
                    ],
                }
            )

            # 4. 本地查库并把回执塞回聊天记录
            for tc in tool_calls:
                write_key = None

                if tc.function.name == "create_task" and request_id is not None:
                    create_index += 1
                    write_key = hashlib.sha256(
                        f"{request_id}:create_task:{create_index}".encode()
                    ).hexdigest()
                result, action = execute_tool(
                    self.db,
                    tc.function.name,
                    tc.function.arguments,
                    selected_user_id=selected_user_id,
                    request_id=write_key,
                )
                actions.append(action)
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "content": json.dumps(result, ensure_ascii=False),
                    }
                )

        return "已达到本次工具调用上限，请查看工作台确认处理进度", actions

    def _call_gemini(self, system_prompt: str, prompt: str) -> str:
        client = genai.Client(api_key=GEMINI_API_KEY)
        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=system_prompt,
            ),
        )
        return response.text or ""

    def get_status(self) -> AgentStatusResponse:
        provider = self.provider
        if provider == "deepseek":
            model = DEEPSEEK_MODEL
            configured = bool((DEEPSEEK_API_KEY or "").strip())
        elif provider == "gemini":
            model = GEMINI_MODEL
            configured = bool((GEMINI_API_KEY or "").strip())
        else:
            logger.warning("Agent 状态查询失败，模型提供商不受支持")
            raise UnsupportedAgentProviderError(f"不支持的模型提供商: {self.provider}")
        status = AgentStatusResponse(
            provider=provider, model=model, configured=configured
        )
        logger.info(
            "Agent 状态查询成功，provider=%s，configured=%s", provider, configured
        )
        return status
