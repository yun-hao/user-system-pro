# User System Pro — Frontend v1 功能与契约规格书

- **文档状态**：Phase 1（待 Review 定稿）
- **适用后端版本**：`user_system_pro v3.3.0`（FastAPI + SQLAlchemy 2.0 + Alembic）
- **开发模式**：SDD（Spec-Driven Development），本文档为 Phase 2/3 前端实现与联调的唯一契约依据

---

## 1. 技术栈与工程边界

### 1.1 前端技术栈（零构建方案）
- **结构层**：原生语义化 HTML5（`<main>`、`<aside>`、`<nav>`、`<dialog>`、`popover="manual"`、`<form>`）
- **样式层**：Tailwind CSS Play CDN（`https://cdn.tailwindcss.com`）+ 少量自定义 CSS（`frontend/css/tokens.css`，用于设计 Token、`<dialog>` 滚动防穿透、`:user-invalid`、动效与 `prefers-reduced-motion`）
- **逻辑层**：原生浏览器 ES Modules（`<script type="module" src="./js/main.js">`）+ 原生 `fetch` API
- **严格禁止**：
  - 不引入 React / Vue / Angular 等前端框架
  - 不引入 Node.js / npm / Vite / Webpack 等构建工具链
  - 不引入第三方 UI 组件库或状态管理库
- **本地运行方式**：通过 Python 内置静态服务器启动（如 `python -m http.server 5500 --directory frontend`），访问 `http://127.0.0.1:5500`，请求后端 `http://127.0.0.1:8000`（API 基地址通过 `frontend/js/config.js` 集中配置）。

### 1.2 前端模块目录规划（供 Phase 2 拆分参考，Phase 1 不创建代码）
```text
frontend/
├── DESIGN.md              # 视觉与交互设计规范（Phase 1 产出）
├── index.html             # 单页工作台入口
├── css/
│   └── tokens.css         # CSS 变量、原生 dialog/popover/表单校验与动效规则
└── js/
    ├── config.js          # API_BASE_URL、默认配置与开关
    ├── api/
    │   ├── http.js        # 统一 fetch 封装（JSON 解析、204 处理、400/404/422/500 错误归一化）
    │   ├── usersApi.js    # 用户模块 REST API
    │   ├── tasksApi.js    # 待办模块 REST API
    │   └── agentApi.js    # AI Agent 扩展契约与本地 Mock 实现
    ├── state/
    │   └── store.js       # 轻量客户端状态（当前用户列表、选中用户、筛选状态、待办列表、AI 面板开关）
    ├── ui/
    │   ├── toast.js       # 基于 popover="manual" 的轻提示管理器
    │   ├── modal.js       # 基于原生 <dialog> 的表单与二次确认弹窗控制器
    │   ├── userPanel.js   # 左侧用户列表栏渲染与事件
    │   ├── taskBoard.js   # 中央待办看板渲染、筛选与行内快捷操作
    │   └── aiSidebar.js   # 右侧可折叠 AI 侧边栏与 Mock 对话交互
    └── main.js            # 应用初始化与模块装配
```

### 1.3 后端改动边界（严格限定）
- **唯一允许改动的后端文件**：`app/main.py`
- **唯一允许的改动内容**：引入 `fastapi.middleware.cors.CORSMiddleware` 并注册跨域中间件，允许本地前端开发源访问后端 REST 接口：
  - `allow_origins`：默认包含 `["http://127.0.0.1:5500", "http://localhost:5500", "http://127.0.0.1:8080", "http://localhost:8080", "null"]`（或可通过环境变量覆写，便于不同本地静态端口联调）
  - `allow_methods`：`["GET", "POST", "PATCH", "DELETE", "OPTIONS"]`
  - `allow_headers`：`["Content-Type", "Authorization"]`
  - `allow_credentials`：`False`（当前无 Cookie/Session 鉴权，避免通配或 `null` origin 冲突）
- **严禁改动**：`app/models.py`、`app/schemas.py`、`app/services/`、`app/routers/`、`app/exceptions.py`、`app/database.py`、`alembic/` 及既有测试逻辑。

---

## 2. 后端真实接口与错误契约总览

基于当前代码 `app/routers/users.py`、`app/routers/tasks.py`、`app/schemas.py`、`app/exceptions.py`、`app/main.py`、`app/services/` 逐项核对如下：

### 2.1 数据模型（TypeScript 风格契约描述）
```ts
interface UserResponse {
  id: number;
  name: string;
  age: number | null;
  email: string | null;
  phone: string | null;
}

interface TaskResponse {
  id: number;
  title: string;
  status: "todo" | "done";
  priority: "low" | "medium" | "high";
  created_at: string; // ISO 8601 datetime string
  user_id: number;
}

interface UserWithTasks extends UserResponse {
  tasks: TaskResponse[];
}
```

### 2.2 后端错误响应结构与前端统一处理规则

| HTTP 状态码 | 后端来源 | 原始响应体格式 | 前端统一解析与反馈行为 |
| :--- | :--- | :--- | :--- |
| `400 Bad Request` | `app/exceptions.py::ValidationError`（如姓名空/空格、年龄负数、邮箱缺 `@`、手机号非 11 位数字、待办标题纯空格 `"   "`） | `{"detail": "<中文错误原因>"}` | 直接提取 `detail` 字符串展示；弹窗内表单提交失败时在弹窗内联错误区高亮展示并保留弹窗，不丢失用户输入；行内操作失败时触发错误 Toast。 |
| `404 Not Found` | `UserNotFoundError` / `TaskNotFoundError` | `{"detail": "User {id} not found"}` 或 `{"detail": "Task {id} not found"}` | 展示可读提示（如“目标用户不存在或已被删除” / “该待办不存在或已被删除”），并自动触发对应列表刷新（用户列表或当前用户待办列表），清除前端过期选中状态。 |
| `422 Unprocessable Entity` | FastAPI / Pydantic Schema 校验失败（如必填项缺失、`age` 非整数、`title` 空字符串或超过 100 字符、`priority`/`status` 超出枚举值） | `{"detail": [{"loc": [...], "msg": "...", "type": "..."}]}` | 将 `detail` 数组解析为逐字段可读中文提示（映射字段名 `name`/`age`/`email`/`phone`/`title`/`priority`/`status`），在对应表单错误区展示并聚焦首个非法字段。 |
| `500 Internal Server Error` | 未捕获服务端异常（例如 `users.email` 唯一索引冲突触发的 `IntegrityError`） | 非标准 JSON 或 `Internal Server Error` | 前端 `http.js` 容错读取文本而不因 `res.json()` 崩溃，提示“操作失败，请检查邮箱是否重复或稍后重试”，保留当前表单输入。 |
| 网络中断 / CORS 失败 | `fetch` 抛出 `TypeError` | 无响应体 | 展示非阻塞错误 Toast（“无法连接后端服务，请确认 API 已在 8000 端口启动”）及主区重试按钮。 |

> **关键实现约束（204 No Content）**：`DELETE /users/{user_id}` 与 `DELETE /tasks/{task_id}` 均返回 `204 No Content` 且响应体为空，`http.js` 遇到 `status === 204` 时必须直接返回 `null`，禁止调用 `response.json()`。

---

## 3. 核心功能与接口映射表

### 3.1 用户管理模块（左侧用户栏 + 用户弹窗）

| 功能点 | 后端接口 | 请求体 / 参数 | 成功状态与正常渲染行为 | 异常与边界处理 |
| :--- | :--- | :--- | :--- | :--- |
| **加载用户列表** | `GET /users` | 无 | `200 OK` 返回 `UserResponse[]`（按 `id` 升序）。渲染左侧用户列表（姓名、ID 辅助标识、邮箱/电话摘要）；若列表非空且当前无选中用户，默认选中第一个用户并加载其待办；若为空，显示引导新建用户的空状态。 | 加载期间展示骨架屏；请求失败展示错误提示与“重试”操作。 |
| **查看用户详情与待办** | `GET /users/{user_id}` | Path: `user_id: int` | `200 OK` 返回 `UserWithTasks`。选中用户后在中央顶部展示用户资料摘要（姓名、年龄、邮箱、电话）与“编辑用户 / 删除用户”入口；同时根据当前状态筛选渲染待办列表。 | `404`：提示用户已不存在，清空选中态并重新拉取 `GET /users`。 |
| **新建用户** | `POST /users` | `UserCreate`: `{ name, age?, email?, phone? }`（未填写的可选字段不传或传 `null`，禁止传空字符串 `""` 给 `email`/`phone`） | `201 Created` 返回 `UserResponse`。关闭 `<dialog>` 弹窗，弹出成功 Toast，刷新用户列表并自动切换选中新创建的用户。 | `400`：弹窗内联展示后端 `detail`（如“邮箱格式不正确”、“电话号码必须是11位的数字”、“age 必须是合法的数字类型...”）；`422`：解析字段错误并聚焦；`500`：提示邮箱可能已存在或服务端异常。 |
| **编辑用户** | `PATCH /users/{user_id}` | Path: `user_id: int`<br>Body (`UserUpdate`): 仅提交用户填写/变更的字段（注意：后端对 `null` 保留原值，对空字符串 `""` 的 `email`/`phone` 会报 `400`；因此未修改或留空的可选字段不发送 `""`） | `200 OK` 返回 `UserResponse`。关闭弹窗，更新左侧用户项与中央顶部资料区，弹出“用户信息已更新” Toast。 | `400` / `422`：弹窗内联报错；`404`：关闭弹窗、提示用户已不存在并刷新用户列表；`500`：提示邮箱重复或保存失败。 |
| **删除用户（含级联删除二次确认）** | `DELETE /users/{user_id}` | Path: `user_id: int` | 点击“删除用户”先打开原生 `<dialog>` 确认弹窗，明确告知：**“删除用户「{name}」将同时永久级联删除其名下全部 {taskCount} 条待办事项，此操作不可撤销”**，默认焦点落在安全按钮“取消”上。确认后请求接口返回 `204 No Content`，关闭确认框，从左侧移除该用户并自动切换至下一个可用用户（若无用户则回到空状态），弹出“用户及其待办已删除” Toast。 | `404`：提示用户已不存在并刷新用户列表；网络错误：保持当前界面并给出错误 Toast。 |

> **后端语义说明（编辑用户可选字段）**：当前后端 `UserService.update_user` 中 `if email is not None: ... else: email = target_user.email`，无法通过 `PATCH` 将已有 `email`/`phone`/`age` 置回 `null`，且传入 `""` 会触发 `400`。前端编辑表单在说明文案与提交逻辑上须严格遵守此契约：仅提交非空变更值，不发送空字符串。

---

### 3.2 待办看板模块（中央主工作区）

| 功能点 | 后端接口 | 请求体 / 参数 | 成功状态与正常渲染行为 | 异常与边界处理 |
| :--- | :--- | :--- | :--- | :--- |
| **加载 / 按状态筛选待办列表** | `GET /users/{user_id}/tasks` | Path: `user_id: int`<br>Query: `status`（全部时不传；待办传 `todo`；已完成传 `done`） | `200 OK` 返回 `TaskResponse[]`（按 `id` 升序）。渲染待办列表（勾选状态、标题、优先级标识、格式化创建时间、编辑/删除操作），更新顶部当前筛选结果计数。空结果时区分“该用户尚无待办”与“当前筛选条件下无匹配待办”。 | `404`：提示所属用户不存在并刷新用户列表；`422`：仅由前端限定枚举值 `all / todo / done` 避免触发。切换筛选时使用 `AbortController` 取消过期并发请求防止竞态乱序。 |
| **新增待办** | `POST /users/{user_id}/tasks` | Path: `user_id: int`<br>Body (`TaskCreate`): `{ title, priority }`（`priority` 默认 `"medium"`，可选 `"low" \| "medium" \| "high"`） | `201 Created` 返回 `TaskResponse`。支持看板顶部快速录入条（输入框 + 优先级选择器 + 提交按钮，且回车提交严格做 IME 中文输入法保护）。创建成功后清空输入框、弹出轻提示，并刷新当前用户待办列表（若当前处于 `status=done` 筛选，新增的是 `todo`，可提示已创建至“待办”或保持当前筛选并提示）。 | 前端允许提交以验证或做轻度必填校验；若标题为空触发 `422` 或纯空格 `"   "` 触发 `400`（`待办标题不能为空格`），在输入区下方内联展示错误提示；`404`：提示所属用户不存在并刷新用户列表。 |
| **查看单条待办详情（编辑回显校验）** | `GET /tasks/{task_id}` | Path: `task_id: int` | `200 OK` 返回 `TaskResponse`。打开编辑待办弹窗时可用内存数据回显或调用该接口获取最新状态，确保编辑前数据一致。 | `404`：提示待办已被删除，关闭弹窗并刷新当前用户待办列表。 |
| **编辑待办（标题 / 状态 / 优先级）** | `PATCH /tasks/{task_id}` | Path: `task_id: int`<br>Body (`TaskUpdate`): `{ title?, status?, priority? }` | `200 OK` 返回更新后的 `TaskResponse`。弹窗编辑保存后关闭弹窗并更新列表项（若状态变更导致不再匹配当前 `status` 筛选条件，从当前过滤视图平滑移出并刷新统计）。 | `400`（如标题改为空格 `"   "`）：弹窗内联显示 `待办标题不能为空格`；`422`（标题超 100 字或空串）：解析字段错误；`404`：关闭弹窗、提示待办已不存在并刷新列表。 |
| **快捷切换完成状态** | `PATCH /tasks/{task_id}` | Path: `task_id: int`<br>Body: `{ status: "done" \| "todo" }` | 点击任务行复选框直接切换状态；期间禁用该行复选框防重复点击，成功后更新勾选样式与删除线，若当前在 `todo` 或 `done` 单状态筛选视图下，同步更新列表与计数。 | `404`：提示待办已不存在并刷新列表；其他失败：回滚复选框 UI 状态并展示错误 Toast。 |
| **快捷切换优先级** | `PATCH /tasks/{task_id}` | Path: `task_id: int`<br>Body: `{ priority: "low" \| "medium" \| "high" }` | 通过任务行优先级控件或编辑弹窗切换，返回 `200 OK` 后即时更新对应优先级语义色与文字标签。 | `404` / `422` / 网络错误：回滚显示并展示错误 Toast。 |
| **删除待办** | `DELETE /tasks/{task_id}` | Path: `task_id: int` | 返回 `204 No Content`。从列表移除该待办并刷新统计，弹出“待办已删除” Toast。 | `404`：提示待办已不存在并刷新列表；网络错误：保持条目并提示重试。 |

---

## 4. AI Agent 扩展契约（预留位设计）

为后续接入真实大模型 / Tool-Calling Agent 预留清晰的解耦边界，Phase 1/2 阶段前端通过 `frontend/js/api/agentApi.js` 提供统一契约与本地 Mock 实现，不依赖后端新增接口。

### 4.1 右侧可折叠 AI 侧边栏交互状态
- **展开 / 折叠状态**：
  - 桌面端（`>= 1200px`）：默认可折叠（或记住上次 `localStorage` 状态），点击顶栏“AI 助手”切换按钮展开/收起右侧 `340px` 面板，按钮同步维护 `aria-expanded` 与 `aria-controls`。
  - 平板/移动端（`< 1200px`）：点击“AI 助手”以右侧滑出抽屉覆盖展示，支持点击关闭按钮、遮罩或 `Esc` 关闭。
- **内部子状态**：
  1. `idle`（空闲待输入）：展示欢迎引导与 2–3 个针对当前选中用户的快捷指令模板（如“总结当前用户待办”、“帮我拆解一个高优先级任务”）。
  2. `no-user`（未选中用户）：提示先在左侧选择一名用户以绑定上下文（`userId`）。
  3. `streaming` / `loading`（回复中）：展示流式打字输出与“停止生成”按钮（通过 `AbortController` 中断）。
  4. `error`（异常）：对话气泡内联错误提示 + “重试”按钮。
- **输入体验**：多行 `<textarea>` 支持 `Enter` 发送、`Shift+Enter` 换行，强制采用 **IME 安全检查**（`event.isComposing || event.keyCode === 229`），避免中文输入法回车选词误发送。

### 4.2 `agentApi` 方法签名契约（`frontend/js/api/agentApi.js`）
```ts
export interface AgentContext {
  userId: number | null;
  userName?: string;
  currentFilter?: "all" | "todo" | "done";
}

export interface AgentAction {
  type: "tasks_mutated" | "users_mutated" | "none";
  summary?: string;
}

export interface AgentChatResponse {
  reply: string;
  actions: AgentAction[];
  mode: "mock" | "live";
}

export interface AgentStreamCallbacks {
  onChunk: (textDelta: string) => void;
  onAction?: (action: AgentAction) => void;
  onDone?: (fullResponse: AgentChatResponse) => void;
  onError?: (error: Error) => void;
}

// 1. 普通请求-响应模式（预留 POST /agent/chat）
export async function sendMessage(
  prompt: string,
  context: AgentContext,
  options?: { signal?: AbortSignal }
): Promise<AgentChatResponse>;

// 2. SSE 流式输出模式（预留 POST /agent/chat/stream, text/event-stream）
export async function streamMessage(
  prompt: string,
  context: AgentContext,
  callbacks: AgentStreamCallbacks,
  options?: { signal?: AbortSignal }
): Promise<void>;
```

### 4.3 本地 Mock 行为规范（v1 默认开启 `AGENT_MODE = "mock"`）
- 当 `config.js` 中 `AGENT_MODE === "mock"`（默认）时：
  - `streamMessage` 在前端以 30–50ms/片段模拟流式文本输出，支持 `AbortSignal` 随时中断。
  - 根据用户输入关键词与当前 `context`（`userId`、`userName`）返回有意义的模拟回复（例如明确标注当前处于本地演示模式，展示将会调用的真实后端接口规划）。
  - 支持演示级数据联动触发：当 Mock 回复包含 `actions: [{ type: "tasks_mutated" }]`（例如模拟“通过助手创建示例待办”或真实调用 `tasksApi.createTask` 后），按 4.4 回调刷新主工作区。
- 当后续切换 `AGENT_MODE = "live"` 时，仅需在 `agentApi.js` 内部切换为真实 `fetch` / `ReadableStream` SSE 解析，**UI 组件层 `aiSidebar.js` 零改动**。

### 4.4 数据变更后的回调联动机制
- `aiSidebar.js` 初始化时接收由 `main.js` 注入的回调函数集合：
  ```js
  initAiSidebar({
    getContext: () => ({
      userId: store.selectedUserId,
      userName: store.selectedUser?.name,
      currentFilter: store.taskStatusFilter,
    }),
    onTasksMutated: () => refreshCurrentUserTasks(),
    onUsersMutated: () => refreshUsersAndCurrentTasks(),
  });
  ```
- 每当 `agentApi` 返回或推送的 `action.type === "tasks_mutated"` 时，自动调用 `refreshCurrentUserTasks()` 重新请求当前选中用户的 `GET /users/{user_id}/tasks`（携带当前 `status` 筛选条件），保证待办看板与 AI 操作结果实时一致；若 `action.type === "users_mutated"`，则同步刷新用户列表与当前待办。

---

## 5. 验收标准（Acceptance Criteria）

Phase 2/3 开发完成后，须逐条满足以下全部验收项：

### 5.1 架构与后端回归验收
- [ ] 前端完全基于原生 HTML5 + Tailwind CSS CDN + 原生 ES Modules + `fetch`，仓库中无 `package.json`、`node_modules` 或构建产物。
- [ ] 后端仅修改 `app/main.py` 补充 `CORSMiddleware`，未修改业务模型、Schema、Service、Router 或异常处理器。
- [ ] 在项目根目录执行 `pytest -v`，全部既有后端自动化测试 **100% 通过（0 failed）**。

### 5.2 用户管理功能验收
- [ ] 页面打开后自动请求 `GET /users` 渲染左侧用户列表，并默认加载首位用户的详情与待办。
- [ ] 可通过原生 `<dialog>` 新建用户（仅填必填项 `name` 或填全量 `name/age/email/phone`），成功后列表立即出现新用户并选中。
- [ ] 可编辑用户资料并保存，左侧列表与主区顶部信息同步更新。
- [ ] 提交非法姓名（空/纯空格）、负数年龄、非法邮箱、非 11 位手机号时，准确拦截并展示后端返回的 `400` / `422` 错误详情，不白屏、不丢失输入。
- [ ] 点击删除用户时弹出原生 `<dialog>` 二次确认框，明确提示级联删除所属待办，默认聚焦“取消”；确认后调用 `DELETE /users/{id}`（204）成功移除用户，且原待办不再可查。

### 5.3 待办看板功能验收
- [ ] 切换左侧不同用户时，中央待办列表正确切换为对应用户的待办事项。
- [ ] 状态筛选控件（全部 / 待办 / 已完成）正确触发 `GET /users/{id}/tasks`（无参 / `?status=todo` / `?status=done`）并展示对应结果。
- [ ] 支持快速新增待办（含优先级选择），中文输入法回车选词不会误提交，纯空格标题 `"   "` 返回 `400` 并给出内联提示。
- [ ] 支持行内一键勾选切换 `todo` / `done`、快捷或弹窗修改标题与优先级、以及删除待办（204）。
- [ ] 当目标用户或待办在服务端已不存在（`404`）时，前端友好提示并自动刷新同步状态。

### 5.4 AI 侧边栏与响应式/无障碍验收
- [ ] 右侧 AI 侧边栏可流畅展开与折叠，不挤压破坏主工作区；移动端（`390×844`）无横向滚动条，交互目标点击区 `>= 44px`。
- [ ] AI 侧边栏在本地 Mock 模式下可完成流式对话演示、支持中止生成，并验证触发 `refreshCurrentUserTasks()` 回调刷新看板。
- [ ] 所有弹窗使用原生 `<dialog>` + `showModal()`，支持 `Esc` 关闭且背景不滚动穿透；Toast 使用 `popover="manual"` 并提供显式关闭按钮与屏幕阅读器播报回退。
- [ ] 浏览器控制台无未捕获 JS 异常或 CORS 报错。
