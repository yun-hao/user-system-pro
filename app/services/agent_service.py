import logging

from google import genai
from google.genai import types
from openai import OpenAI

from app.config import GEMINI_MODEL, GEMINI_API_KEY, LLM_PROVIDER, DEEPSEEK_API_KEY, DEEPSEEK_BASE_URL, DEEPSEEK_MODEL
from app.exceptions import MissingAgentApiKeyError, UnsupportedAgentProviderError
from app.schemas.agent import AgentChatRequest, AgentChatResponse, AgentStatusResponse

logger = logging.getLogger(__name__)


class AgentService:
    def __init__(self):
        self.provider = (LLM_PROVIDER or "").strip().lower()

    def chat(self, request: AgentChatRequest) -> AgentChatResponse:
        system_prompt = "你是 User System Pro 工作台的AI助手,请用简洁的中文回答用户的问题"
        user_info = request.context
        if user_info and user_info.userName:
            user_id = user_info.userId
            user_name = user_info.userName
            system_prompt += f" 当前用户是{user_id}:{user_name}"

        if self.provider == "deepseek":
            api_key = DEEPSEEK_API_KEY
            call_model = self._call_deepseek
        elif self.provider == "gemini":
            api_key = GEMINI_API_KEY
            call_model = self._call_gemini
        else:
            logger.warning("Agent 对话失败，模型提供商不受支持")
            raise UnsupportedAgentProviderError(f"不支持的模型提供商: {self.provider}")

        if not (api_key or "").strip():
            logger.warning("Agent 对话失败，未配置 API Key，provider=%s", self.provider)
            raise MissingAgentApiKeyError

        try:
            reply = call_model(system_prompt, request.prompt)
        except Exception as exc:
            logger.error(
                "Agent 模型调用失败，provider=%s，error_type=%s", self.provider, type(exc).__name__
            )
            raise

        reply = (reply or "").strip()
        if not reply:
            logger.warning("Agent 收到空回复，使用默认回复，provider=%s", self.provider)
            return AgentChatResponse(reply="暂时没有生成回复")

        logger.info("Agent 对话完成，provider=%s", self.provider)
        return AgentChatResponse(reply=reply)

    def _call_deepseek(self, system_prompt: str, prompt: str) -> str:
        client = OpenAI(api_key=DEEPSEEK_API_KEY, base_url=DEEPSEEK_BASE_URL)
        response = client.chat.completions.create(
            model=DEEPSEEK_MODEL,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt},
            ],
        )
        return response.choices[0].message.content or ""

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
        status = AgentStatusResponse(provider=provider, model=model, configured=configured)
        logger.info("Agent 状态查询成功，provider=%s，configured=%s", provider, configured)
        return status
