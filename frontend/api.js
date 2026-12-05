/**
 * User System Pro - Frontend API Contract Layer
 * 零构建 ES Module：统一封装 userApi、taskApi、agentApi 及错误归一化处理
 */

export const API_BASE_URL =
  (typeof window !== "undefined" &&
    (window.__APP_CONFIG__?.apiBaseUrl ||
      localStorage.getItem("usp_api_base_url"))) ||
  "http://127.0.0.1:8000";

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

function normalizeErrorResponse(status, body, path) {
  if (path.startsWith("/agent/") && status >= 500) {
    const detail = typeof body?.detail === "string" ? body.detail.trim() : "";
    const fallback = status === 503
      ? "助手服务暂不可用，请检查模型配置"
      : "助手服务请求失败，请稍后重试";
    return new ApiError(status, detail || fallback, {}, body);
  }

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
      "无法连接后端服务，请检查网络和 FastAPI 服务后重试",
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

  signal?.throwIfAborted();
  if (!response.ok) {
    const errorBody = path.startsWith("/agent/") && contentType.includes("text/html") ? null : parsedBody;
    throw normalizeErrorResponse(response.status, errorBody, path);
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

export const agentApi = {
  getStatus() {
    return request("/agent/status");
  },

  sendMessage(prompt, context, { signal } = {}) {
    return request("/agent/chat", {
      method: "POST",
      body: { prompt, context },
      signal,
    });
  },
};
