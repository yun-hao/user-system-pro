/**
 * Right Collapsible AI Assistant Sidebar
 * 成员上下文、模型配置状态与实时对话
 */

import { agentApi } from "../api.js";
import { store } from "../store.js";

const QUICK_PROMPTS = [
  { label: "规划今天", prompt: "帮我拟一份今天的工作计划。" },
  { label: "拆解任务", prompt: "怎样把一个复杂任务拆成可执行的步骤？" },
  { label: "安排优先级", prompt: "我该怎样判断待办的优先级？" },
];

export function initAiSidebar({
  getContext,
  onTasksMutated,
  onUsersMutated,
  onOverlayChange,
}) {
  const workspaceGrid = document.getElementById("workspace-grid");
  const toggleBtn = document.getElementById("btn-toggle-ai");
  const closeBtn = document.getElementById("btn-close-ai");
  const statusEl = document.getElementById("ai-status");
  const contextBar = document.getElementById("ai-context-bar");
  const messagesEl = document.getElementById("ai-messages");
  const quickPromptsEl = document.getElementById("ai-quick-prompts");
  const form = document.getElementById("ai-chat-form");
  const textarea = document.getElementById("ai-input");
  const sendBtn = document.getElementById("btn-ai-send");
  const stopBtn = document.getElementById("btn-ai-stop");
  const configuredTimeout = window.__APP_CONFIG__?.agentTimeoutMs;
  const timeoutMs = Number.isFinite(configuredTimeout) && configuredTimeout > 0
    ? configuredTimeout : 120_000;

  let activeController = null;

  async function loadStatus() {
    try {
      const status = await agentApi.getStatus();
      if (!status?.provider || !status.model || typeof status.configured !== "boolean") {
        throw new Error("后端返回的模型配置状态不完整");
      }
      const { provider, model, configured } = status;
      statusEl.dataset.state = configured ? "ready" : "warning";
      statusEl.textContent = `${configured ? "已就绪" : "未配置 API Key"} · ${provider} · ${model}`;
    } catch (err) {
      statusEl.dataset.state = "error";
      statusEl.textContent = `模型状态获取失败：${err.message || "请稍后刷新页面"}`;
    }
  }

  function isOverlayViewport() {
    return window.innerWidth < 1200;
  }

  function applyOpenState(open) {
    workspaceGrid.dataset.aiOpen = String(open);
    toggleBtn.setAttribute("aria-expanded", String(open));
    onOverlayChange?.(open && isOverlayViewport());
  }

  function setPending(pending) {
    form.setAttribute("aria-busy", String(pending));
    sendBtn.disabled = pending;
    stopBtn.hidden = !pending;
    textarea.disabled = pending;
    for (const container of [quickPromptsEl, messagesEl]) {
      container.querySelectorAll("button").forEach((button) => {
        button.disabled = pending;
      });
    }
  }

  function renderWelcome() {
    messagesEl.innerHTML = "";
    const welcome = document.createElement("div");
    welcome.className = "ai-msg-assistant";
    welcome.textContent =
      "你好，我可以帮你规划工作、拆解任务。你想先聊什么？";
    messagesEl.append(welcome);
  }

  function appendMessage(role, text) {
    const bubble = document.createElement("div");
    bubble.className = role === "user" ? "ai-msg-user" : "ai-msg-assistant";
    bubble.textContent = text;
    messagesEl.append(bubble);
    messagesEl.scrollTop = messagesEl.scrollHeight;
    return bubble;
  }

  function showError(bubble, message, onRetry) {
    bubble.classList.add("ai-msg-error");
    bubble.textContent = message;
    const retryWrap = document.createElement("div");
    retryWrap.className = "mt-2";
    const retryBtn = document.createElement("button");
    retryBtn.type = "button";
    retryBtn.className = "btn btn-secondary";
    retryBtn.textContent = "重试";
    retryBtn.addEventListener("click", onRetry);
    retryWrap.append(retryBtn);
    bubble.append(retryWrap);
  }

  function submitPrompt(rawPrompt) {
    const prompt = String(rawPrompt || "").trim();
    if (!prompt || activeController) return;

    const payload = { prompt, context: getContext(), request_id: crypto.randomUUID() };
    textarea.value = "";
    appendMessage("user", prompt);
    return sendRequest(payload, appendMessage("assistant", ""));
  }

  async function sendRequest(payload, assistantBubble) {
    if (activeController) return;
    const controller = new AbortController();
    activeController = controller;
    const timer = setTimeout(() => {
      controller.abort(new DOMException("等待超时，暂未收到最终结果，可查看工作台后重试", "TimeoutError"));
    }, timeoutMs);
    assistantBubble.classList.remove("ai-msg-error");
    assistantBubble.textContent = "正在等待模型回复…";
    setPending(true);
    messagesEl.scrollTop = messagesEl.scrollHeight;

    let replyText;
    try {
      const result = await agentApi.sendMessage(payload, {
        signal: controller.signal,
        onProgress(message) {
          if (!replyText) assistantBubble.textContent = message;
        },
        onDelta(text) {
          if (!replyText) {
            replyText = document.createTextNode("");
            assistantBubble.replaceChildren(replyText);
          }
          replyText.appendData(text);
          messagesEl.scrollTop = messagesEl.scrollHeight;
        },
      });
      controller.signal.throwIfAborted();
      if (typeof result?.reply !== "string" || !result.reply.trim()) {
        throw new Error("助手返回了空回复，请重试");
      }
      assistantBubble.textContent = result.reply;
      for (const action of result.actions || []) {
        if (action.type === "tasks_mutated") onTasksMutated?.(action);
        if (action.type === "users_mutated") onUsersMutated?.(action);
      }
    } catch (err) {
      const cause = controller.signal.aborted ? controller.signal.reason : err;
      if (cause?.name === "AbortError") {
        assistantBubble.textContent = "已取消等待。";
      } else {
        showError(assistantBubble, cause?.message || "助手调用异常", () => {
          sendRequest(payload, assistantBubble);
        });
      }
    } finally {
      clearTimeout(timer);
      activeController = null;
      setPending(false);
      messagesEl.scrollTop = messagesEl.scrollHeight;
      if (store.getState().aiOpen && document.activeElement === document.body) textarea.focus();
    }
  }

  function renderQuickPrompts() {
    quickPromptsEl.innerHTML = "";
    for (const item of QUICK_PROMPTS) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "btn btn-secondary";
      btn.textContent = item.label;
      btn.addEventListener("click", () => submitPrompt(item.prompt));
      quickPromptsEl.append(btn);
    }
  }

  function renderContext(state) {
    if (!state.selectedUser) {
      contextBar.textContent = "未选择成员，当前为通用对话";
      return;
    }
    contextBar.textContent = `当前成员：${state.selectedUser.name}（#${state.selectedUser.id}）`;
  }

  // Toggle buttons
  toggleBtn.addEventListener("click", () => {
    const next = !store.getState().aiOpen;
    store.setState({ aiOpen: next });
  });

  closeBtn.addEventListener("click", () => {
    store.setState({ aiOpen: false });
  });

  stopBtn.addEventListener("click", () => {
    activeController?.abort();
  });

  // IME-safe Enter to send, Shift+Enter for newline (Modern Web Guidance)
  textarea.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.shiftKey) {
      if (event.isComposing || event.keyCode === 229) {
        return;
      }
      event.preventDefault();
      form.requestSubmit();
    }
  });

  form.addEventListener("submit", (e) => {
    e.preventDefault();
    submitPrompt(textarea.value);
  });

  window.addEventListener("resize", () => {
    onOverlayChange?.(store.getState().aiOpen && isOverlayViewport());
  });

  store.subscribe((state, changed) => {
    if (changed.includes("aiOpen")) {
      applyOpenState(state.aiOpen);
    }
    if (changed.includes("selectedUser")) {
      renderContext(state);
    }
  });

  renderWelcome();
  renderQuickPrompts();
  applyOpenState(store.getState().aiOpen);
  renderContext(store.getState());
  loadStatus();

  return {
    closeOverlayIfSmallViewport() {
      if (isOverlayViewport() && store.getState().aiOpen) {
        store.setState({ aiOpen: false });
      }
    },
  };
}
