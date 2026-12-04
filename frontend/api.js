/**
 * User System Pro - Frontend API Contract Layer
 * 零构建 ES Module：统一封装 userApi、taskApi、agentApi 及错误归一化处理
 */

export const API_BASE_URL =
  (typeof window !== "undefined" &&
    (window.__APP_CONFIG__?.apiBaseUrl ||
      localStorage.getItem("usp_api_base_url"))) ||
  "http://127.0.0.1:8000";

export const AGENT_MODE =
  (typeof window !== "undefined" &&
    (window.__APP_CONFIG__?.agentMode ||
      localStorage.getItem("usp_agent_mode"))) ||
  "mock";

const FIELD_LABELS = {
  name: "姓名",
  age: "年龄",
  email: "邮箱",
  phone: "手机号",
  title: "待办标题",
  status: "状态",
  priority: "优先级",
  user_id: "用户 ID",
  task_id: "待办 ID",
};

export class ApiError extends Error {
  constructor(status, message, fieldErrors = {}, raw = null, isNetworkError = false) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.fieldErrors = fieldErrors;
    this.raw = raw;
    this.isNetworkError = isNetworkError;
  }
}

function formatValidationIssue(issue) {
  const loc = Array.isArray(issue?.loc) ? issue.loc : [];
  const fieldKey = loc.length > 0 ? String(loc[loc.length - 1]) : "";
  const label = FIELD_LABELS[fieldKey] || fieldKey;
  const rawMsg = String(issue?.msg || "参数格式不正确");
  const type = String(issue?.type || "");

  let friendly = rawMsg;
  if (type === "missing" || rawMsg.includes("Field required")) {
    friendly = "为必填项";
  } else if (type === "string_too_short") {
    friendly = "不能为空";
  } else if (type === "string_too_long") {
    friendly = "长度不能超过 100 个字符";
  } else if (type === "int_parsing" || rawMsg.includes("valid integer")) {
    friendly = "必须是有效整数";
  } else if (type === "literal_error") {
    friendly = "取值不在允许范围内";
  }

  return {
    fieldKey,
    text: label ? `${label}${friendly}` : friendly,
  };
}

function normalizeErrorResponse(status, body) {
  if (status === 400) {
    const detail =
      typeof body?.detail === "string" && body.detail.trim()
        ? body.detail.trim()
        : "请求参数校验未通过";
    return new ApiError(400, detail, {}, body);
  }

  if (status === 404) {
    const rawDetail = typeof body?.detail === "string" ? body.detail : "";
    let friendly = "目标资源不存在或已被删除";
    if (rawDetail.startsWith("User ")) {
      friendly = "目标用户不存在或已被删除";
    } else if (rawDetail.startsWith("Task ")) {
      friendly = "该待办不存在或已被删除";
    } else if (rawDetail) {
      friendly = rawDetail;
    }
    return new ApiError(404, friendly, {}, body);
  }

  if (status === 422) {
    const details = Array.isArray(body?.detail) ? body.detail : [];
    const fieldErrors = {};
    const messages = [];

    for (const issue of details) {
      const { fieldKey, text } = formatValidationIssue(issue);
      if (fieldKey && !fieldErrors[fieldKey]) {
        fieldErrors[fieldKey] = text;
      }
      messages.push(text);
    }

    const combined =
      messages.length > 0 ? messages.join("；") : "提交的数据格式不符合要求";
    return new ApiError(422, combined, fieldErrors, body);
  }

  if (status >= 500) {
    return new ApiError(
      status,
      "操作失败，请检查邮箱是否重复或稍后重试",
      {},
      body
    );
  }

  const fallbackMsg =
    typeof body?.detail === "string"
      ? body.detail
      : `请求失败（HTTP ${status}）`;
  return new ApiError(status, fallbackMsg, {}, body);
}

async function request(path, options = {}) {
  const { method = "GET", body, signal, headers = {} } = options;
  const fetchOptions = {
    method,
    signal,
    headers: {
      ...headers,
    },
  };

  if (body !== undefined) {
    fetchOptions.headers["Content-Type"] = "application/json";
    fetchOptions.body = JSON.stringify(body);
  }

  let response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, fetchOptions);
  } catch (err) {
    if (err?.name === "AbortError") {
      throw err;
    }
    throw new ApiError(
      0,
      "无法连接后端服务，请确认 FastAPI 已在 8000 端口启动",
      {},
      err,
      true
    );
  }

  if (response.status === 204) {
    return null;
  }

  const contentType = response.headers.get("content-type") || "";
  let parsedBody = null;

  if (contentType.includes("application/json")) {
    try {
      parsedBody = await response.json();
    } catch {
      parsedBody = null;
    }
  } else {
    try {
      const text = await response.text();
      parsedBody = text ? { detail: text } : null;
    } catch {
      parsedBody = null;
    }
  }

  if (!response.ok) {
    throw normalizeErrorResponse(response.status, parsedBody);
  }

  return parsedBody;
}

/**
 * 清洗用户请求体，严格遵循后端 UserCreate / UserUpdate 契约：
 * 可选字段（age / email / phone）未填写时不发送空字符串 ""，避免触发 400
 */
function sanitizeUserPayload(payload, { isUpdate = false } = {}) {
  const clean = {};

  if ("name" in payload) {
    if (!isUpdate || payload.name !== undefined) {
      clean.name = payload.name;
    }
  }

  if (payload.age !== undefined && payload.age !== null && payload.age !== "") {
    clean.age = payload.age;
  }

  if (typeof payload.email === "string" && payload.email.length > 0) {
    clean.email = payload.email;
  }

  if (typeof payload.phone === "string" && payload.phone.length > 0) {
    clean.phone = payload.phone;
  }

  return clean;
}

export const userApi = {
  list({ signal } = {}) {
    return request("/users", { method: "GET", signal });
  },

  get(userId, { signal } = {}) {
    return request(`/users/${encodeURIComponent(userId)}`, {
      method: "GET",
      signal,
    });
  },

  create(payload) {
    const body = sanitizeUserPayload(payload, { isUpdate: false });
    return request("/users", { method: "POST", body });
  },

  update(userId, payload) {
    const body = sanitizeUserPayload(payload, { isUpdate: true });
    return request(`/users/${encodeURIComponent(userId)}`, {
      method: "PATCH",
      body,
    });
  },

  remove(userId) {
    return request(`/users/${encodeURIComponent(userId)}`, {
      method: "DELETE",
    });
  },
};

export const taskApi = {
  listByUser(userId, status = null, { signal } = {}) {
    const params = new URLSearchParams();
    if (status === "todo" || status === "done") {
      params.set("status", status);
    }
    const query = params.toString();
    const suffix = query ? `?${query}` : "";
    return request(`/users/${encodeURIComponent(userId)}/tasks${suffix}`, {
      method: "GET",
      signal,
    });
  },

  get(taskId, { signal } = {}) {
    return request(`/tasks/${encodeURIComponent(taskId)}`, {
      method: "GET",
      signal,
    });
  },

  create(userId, payload) {
    return request(`/users/${encodeURIComponent(userId)}/tasks`, {
      method: "POST",
      body: {
        title: payload.title,
        priority: payload.priority || "medium",
      },
    });
  },

  update(taskId, payload) {
    const body = {};
    if (payload.title !== undefined) body.title = payload.title;
    if (payload.status !== undefined) body.status = payload.status;
    if (payload.priority !== undefined) body.priority = payload.priority;
    return request(`/tasks/${encodeURIComponent(taskId)}`, {
      method: "PATCH",
      body,
    });
  },

  remove(taskId) {
    return request(`/tasks/${encodeURIComponent(taskId)}`, {
      method: "DELETE",
    });
  },
};

/* =========================================================================
 * AI Agent 扩展契约与本地 Mock 实现
 * ========================================================================= */

function sleep(ms, signal) {
  return new Promise((resolve, reject) => {
    if (signal?.aborted) {
      reject(new DOMException("Aborted", "AbortError"));
      return;
    }
    const timer = setTimeout(() => {
      signal?.removeEventListener("abort", onAbort);
      resolve();
    }, ms);
    function onAbort() {
      clearTimeout(timer);
      reject(new DOMException("Aborted", "AbortError"));
    }
    signal?.addEventListener("abort", onAbort, { once: true });
  });
}

async function buildMockReplyAndActions(prompt, context) {
  const userName = context?.userName || "当前成员";
  const userId = context?.userId;
  const trimmed = String(prompt || "").trim();

  if (!userId) {
    return {
      reply:
        "当前尚未绑定目标成员。请先在左侧选择或新建一名用户，我就能基于该成员的待办上下文协助整理或演示操作。",
      actions: [{ type: "none" }],
      mode: "mock",
    };
  }

  // 支持本地演示级真实数据联动：验证 Agent 修改数据后自动触发 refreshCurrentUserTasks()
  const wantsDemoCreate =
    /创建.*(示例|演示|测试)?待办|添加.*待办|新建.*待办|拆解/.test(trimmed);

  if (wantsDemoCreate) {
    const demoTitle = trimmed.includes("拆解")
      ? "梳理核心接口联调清单与回归验证"
      : "跟进本周高优先级交付项";
    const created = await taskApi.create(userId, {
      title: demoTitle,
      priority: "high",
    });
    return {
      reply: [
        `[本地演示模式] 已通过 POST /users/${userId}/tasks 为「${userName}」新增高优先级待办：`,
        `「${created.title}」（ID #${created.id}）。`,
        "正在同步刷新中央待办看板，请留意列表更新。",
      ].join("\n"),
      actions: [
        {
          type: "tasks_mutated",
          summary: `已新增待办「${created.title}」`,
        },
      ],
      mode: "mock",
    };
  }

  if (/总结|汇总|概况|统计/.test(trimmed)) {
    const allTasks = await taskApi.listByUser(userId);
    const total = allTasks.length;
    const doneCount = allTasks.filter((t) => t.status === "done").length;
    const todoTasks = allTasks.filter((t) => t.status === "todo");
    const highTodo = todoTasks.filter((t) => t.priority === "high");

    if (total === 0) {
      return {
        reply: `[本地演示模式] 成员「${userName}」目前还没有任何待办事项。你可以让我“创建示例待办”，或直接在中间看板顶部录入。`,
        actions: [{ type: "none" }],
        mode: "mock",
      };
    }

    const lines = [
      `[本地演示模式] 「${userName}」当前共有 ${total} 条待办（待完成 ${todoTasks.length} 条，已完成 ${doneCount} 条）。`,
    ];
    if (highTodo.length > 0) {
      lines.push(
        `建议优先处理的高优先级待办：${highTodo.map((t) => `「${t.title}」`).join("、")}。`
      );
    } else if (todoTasks.length > 0) {
      lines.push(
        `下一项未完成任务：「${todoTasks[0].title}」（优先级：${todoTasks[0].priority}）。`
      );
    } else {
      lines.push("当前所有待办均已完成。");
    }

    return {
      reply: lines.join("\n"),
      actions: [{ type: "none" }],
      mode: "mock",
    };
  }

  return {
    reply: [
      `[本地演示模式] 已收到针对「${userName}」的指令：「${trimmed}」。`,
      "当前后端尚未接入真实大模型接口，前端已预留 agentApi.sendMessage 与 agentApi.streamMessage（SSE）标准契约。",
      "你可以尝试发送“总结当前用户待办”或“帮我创建示例待办”来体验数据读取与看板联动刷新。",
    ].join("\n"),
    actions: [{ type: "none" }],
    mode: "mock",
  };
}

export const agentApi = {
  async sendMessage(prompt, context, { signal } = {}) {
    if (AGENT_MODE === "mock") {
      await sleep(220, signal);
      return buildMockReplyAndActions(prompt, context);
    }

    return request("/agent/chat", {
      method: "POST",
      body: { prompt, context },
      signal,
    });
  },

  async streamMessage(prompt, context, callbacks = {}, { signal } = {}) {
    const { onChunk, onAction, onDone, onError } = callbacks;

    if (AGENT_MODE === "mock") {
      try {
        const result = await buildMockReplyAndActions(prompt, context);
        const chars = Array.from(result.reply);
        const chunkSize = 3;

        for (let i = 0; i < chars.length; i += chunkSize) {
          await sleep(32, signal);
          const delta = chars.slice(i, i + chunkSize).join("");
          onChunk?.(delta);
        }

        for (const action of result.actions) {
          if (action.type !== "none") {
            onAction?.(action);
          }
        }
        onDone?.(result);
      } catch (err) {
        if (err?.name === "AbortError") {
          throw err;
        }
        onError?.(err);
      }
      return;
    }

    // 预留真实 SSE 流式接口（POST /agent/chat/stream）
    try {
      const response = await fetch(`${API_BASE_URL}/agent/chat/stream`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Accept: "text/event-stream",
        },
        body: JSON.stringify({ prompt, context }),
        signal,
      });

      if (!response.ok || !response.body) {
        throw normalizeErrorResponse(response.status, null);
      }

      const reader = response.body.getReader();
      const decoder = new TextDecoder("utf-8");
      let buffer = "";
      let fullReply = "";
      const actions = [];

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });

        const events = buffer.split("\n\n");
        buffer = events.pop() || "";

        for (const rawEvent of events) {
          const dataLines = rawEvent
            .split("\n")
            .filter((line) => line.startsWith("data:"))
            .map((line) => line.slice(5).trim());
          if (dataLines.length === 0) continue;

          const dataStr = dataLines.join("\n");
          if (dataStr === "[DONE]") continue;

          try {
            const payload = JSON.parse(dataStr);
            if (payload.delta) {
              fullReply += payload.delta;
              onChunk?.(payload.delta);
            }
            if (payload.action) {
              actions.push(payload.action);
              onAction?.(payload.action);
            }
          } catch {
            fullReply += dataStr;
            onChunk?.(dataStr);
          }
        }
      }

      onDone?.({ reply: fullReply, actions, mode: "live" });
    } catch (err) {
      if (err?.name === "AbortError") {
        throw err;
      }
      onError?.(err);
    }
  },
};
