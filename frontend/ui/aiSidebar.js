/**
 * Right Collapsible AI Assistant Sidebar
 * 折叠/展开 + 绑定上下文 + 快捷指令 + 流式 Mock 对话 + IME 安全提交 + refreshCurrentUserTasks() 联动
 */

import { AGENT_MODE, agentApi } from "../api.js";
import { store } from "../store.js";

const QUICK_PROMPTS = [
  { label: "总结当前用户待办", prompt: "总结当前用户待办" },
  { label: "创建示例待办", prompt: "帮我为当前用户创建示例待办" },
  { label: "拆解高优任务", prompt: "帮我拆解一个高优先级任务" },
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
  const modeLabel = document.getElementById("ai-mode-label");
  const contextBar = document.getElementById("ai-context-bar");
  const messagesEl = document.getElementById("ai-messages");
  const quickPromptsEl = document.getElementById("ai-quick-prompts");
  const form = document.getElementById("ai-chat-form");
  const textarea = document.getElementById("ai-input");
  const sendBtn = document.getElementById("btn-ai-send");
  const stopBtn = document.getElementById("btn-ai-stop");

  let activeController = null;
  let isStreaming = false;
  let lastPrompt = "";

  modeLabel.textContent =
    AGENT_MODE === "mock"
      ? "本地演示模式（已预留 Agent 接口）"
      : "实时 Agent 模式";

  function isOverlayViewport() {
    return window.innerWidth < 1200;
  }

  function applyOpenState(open) {
    workspaceGrid.dataset.aiOpen = String(open);
    toggleBtn.setAttribute("aria-expanded", String(open));
    onOverlayChange?.(open && isOverlayViewport());
  }

  function setStreaming(streaming) {
    isStreaming = streaming;
    sendBtn.hidden = streaming;
    stopBtn.hidden = !streaming;
    textarea.disabled = streaming;
    quickPromptsEl.querySelectorAll("button").forEach((b) => {
      b.disabled = streaming;
    });
  }

  function renderWelcome() {
    messagesEl.innerHTML = "";
    const welcome = document.createElement("div");
    welcome.className = "ai-msg-assistant";
    welcome.textContent =
      "你好，我是工作台 AI 助手。你可以让我总结当前成员的待办概况，或点击下方“创建示例待办”验证操作后自动刷新看板。";
    messagesEl.append(welcome);
  }

  function appendMessage(role, text, { isError = false, onRetry = null } = {}) {
    const bubble = document.createElement("div");
    bubble.className =
      role === "user"
        ? "ai-msg-user"
        : isError
          ? "ai-msg-assistant ai-msg-error"
          : "ai-msg-assistant";
    bubble.textContent = text;

    if (isError && onRetry) {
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

    messagesEl.append(bubble);
    messagesEl.scrollTop = messagesEl.scrollHeight;
    return bubble;
  }

  async function submitPrompt(rawPrompt) {
    const prompt = String(rawPrompt || "").trim();
    if (!prompt || isStreaming) return;

    lastPrompt = prompt;
    textarea.value = "";
    appendMessage("user", prompt);

    const assistantBubble = appendMessage("assistant", "");
    activeController = new AbortController();
    setStreaming(true);

    const context = getContext();

    try {
      await agentApi.streamMessage(
        prompt,
        context,
        {
          onChunk(delta) {
            assistantBubble.textContent += delta;
            messagesEl.scrollTop = messagesEl.scrollHeight;
          },
          onAction(action) {
            if (action?.type === "tasks_mutated") {
              onTasksMutated?.(action);
            } else if (action?.type === "users_mutated") {
              onUsersMutated?.(action);
            }
          },
          onError(err) {
            assistantBubble.remove();
            appendMessage("assistant", err?.message || "助手响应失败，请稍后重试", {
              isError: true,
              onRetry: () => submitPrompt(lastPrompt),
            });
          },
        },
        { signal: activeController.signal }
      );
    } catch (err) {
      if (err?.name === "AbortError") {
        if (!assistantBubble.textContent) {
          assistantBubble.textContent = "已停止生成。";
        } else {
          assistantBubble.textContent += "\n（已停止生成）";
        }
      } else {
        assistantBubble.remove();
        appendMessage("assistant", err?.message || "助手调用异常", {
          isError: true,
          onRetry: () => submitPrompt(lastPrompt),
        });
      }
    } finally {
      activeController = null;
      setStreaming(false);
      textarea.focus();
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
      contextBar.textContent = "尚未绑定成员上下文 · 请先在左侧选择用户";
      return;
    }
    const filterLabelMap = {
      all: "全部",
      todo: "待办",
      done: "已完成",
    };
    const filterLabel = filterLabelMap[state.taskFilter] || "全部";
    contextBar.textContent = `上下文：${state.selectedUser.name}（#${state.selectedUser.id}） · ${filterLabel}视图 ${state.tasks.length} 条`;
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
      event.preventDefault();
      if (event.isComposing || event.keyCode === 229) {
        return;
      }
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
    if (
      changed.some((k) => ["selectedUser", "tasks", "taskFilter"].includes(k))
    ) {
      renderContext(state);
    }
  });

  renderWelcome();
  renderQuickPrompts();
  applyOpenState(store.getState().aiOpen);
  renderContext(store.getState());

  return {
    closeOverlayIfSmallViewport() {
      if (isOverlayViewport() && store.getState().aiOpen) {
        store.setState({ aiOpen: false });
      }
    },
  };
}
