# User System Pro — Frontend v1 开发计划与任务拆解（Phase 2）

- **文档状态**：Phase 2（待确认后进入 Phase 3 按单施工）
- **上游依据**：[spec.md](./spec.md)（功能与契约规格书）、[DESIGN.md](../../frontend/DESIGN.md)（视觉与交互设计规范）
- **工程原则**：零构建（原生 HTML5 + Tailwind CSS CDN + 原生 ES Modules + `fetch`），后端仅允许改动 `app/main.py` 补充 CORS

---

## 1. 前端文件结构规划

保持轻量、职责单一、浏览器原生 ES Modules 直接可运行（无构建步骤）：

```text
frontend/
├── DESIGN.md              # [已完成] 视觉与交互设计规范
├── index.html             # 单页工作台入口（顶栏、三栏语义骨架、原生 <dialog>、popover Toast 区域）
├── styles.css             # 设计 Token（:root）、严格 3 档字号、三栏 Grid、dialog/popover/表单校验与动效规则
├── api.js                 # 基础配置（API_BASE_URL / AGENT_MODE）、统一 fetch 封装与错误归一化、userApi / taskApi / agentApi
├── store.js               # 轻量客户端状态容器（users、selectedUserId、selectedUser、taskFilter、tasks、aiOpen）
├── ui/
│   ├── toast.js           # 原生 popover="manual" 轻提示队列（显式关闭、悬停/聚焦暂停、ariaNotify / aria-live 回退）
│   ├── modal.js           # 原生 <dialog> 弹窗管理（用户增改、待办编辑、级联删除二次确认）+ :user-invalid ARIA 同步
│   ├── userPanel.js       # 左侧用户列表栏（加载骨架、列表渲染、选中切换、增删改触发、移动端抽屉）
│   ├── taskBoard.js       # 中央待办看板（用户资料条、分段状态筛选、IME 安全快速录入、行内完成/优先级切换、编辑删除）
│   └── aiSidebar.js       # 右侧可折叠 AI 侧边栏（展开/收起、上下文条、快捷指令、流式 Mock、中止生成、回调刷新）
└── app.js                 # 应用主入口（装配模块、注入 refreshCurrentUserTasks() 等跨模块回调、执行首屏初始化）
```

> **后端唯一改动文件**：`app/main.py`（仅新增 `CORSMiddleware`）。

---

## 2. 原子化开发任务清单（按依赖顺序）

### 阶段 A：后端跨域准备与基线回归
- [x] **T1.1 配置后端 CORS 中间件**
  - 文件：`app/main.py`
  - 内容：引入 `fastapi.middleware.cors.CORSMiddleware`，配置 `allow_origins`（包含 `http://127.0.0.1:5500`、`http://localhost:5500`、`http://127.0.0.1:8080`、`http://localhost:8080`、`null`）、`allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"]`、`allow_headers=["Content-Type", "Authorization"]`、`allow_credentials=False`。
  - 约束：严禁改动任何路由、Schema、Service、Model 或异常处理器。
- [x] **T1.2 验证后端基线测试回归**
  - 命令：`.\.venv\Scripts\pytest.exe -v`
  - 目标：确认既有 18 个后端用例 100% 通过（`0 failed`）。

---

### 阶段 B：前端 API 契约层与状态层
- [x] **T2.1 实现统一 HTTP 封装与错误归一化（`frontend/api.js`）**
  - 导出配置项：`API_BASE_URL`（默认 `"http://127.0.0.1:8000"`，支持 `localStorage` / 全局覆写便于切换）、`AGENT_MODE`（默认 `"mock"`）。
  - 实现 `ApiError` 类（携带 `status`、`message`、`fieldErrors`、`raw`）与 `request(path, options)`：
    - `204 No Content` 直接返回 `null`，绝不调用 `res.json()`。
    - `400` / `404`：直接提取后端 `{"detail": "..."}` 字符串。
    - `422`：解析 Pydantic `detail` 数组并映射中文字段名（`name`/`age`/`email`/`phone`/`title`/`priority`/`status`）生成可读提示。
    - `500`：安全读取响应文本（避免非 JSON 崩溃），给出“操作失败，请检查邮箱是否重复或稍后重试”等兜底提示。
    - 网络中断 / CORS 异常：抛出统一可识别的网络错误。
    - 透传 `AbortSignal`，供筛选切换与 AI 流式中止使用。
- [x] **T2.2 封装 `userApi` 与 `taskApi`（`frontend/api.js`）**
  - `userApi`：
    - `list()` → `GET /users`
    - `get(userId)` → `GET /users/{userId}`
    - `create(payload)` → `POST /users`（自动清洗可选字段：未填时不传 `""`，避免误触发 `400`）
    - `update(userId, payload)` → `PATCH /users/{userId}`（仅提交非空变更字段，严格遵守后端 `UserService.update_user` 契约）
    - `remove(userId)` → `DELETE /users/{userId}`（处理 `204`）
  - `taskApi`：
    - `listByUser(userId, status, { signal })` → `GET /users/{userId}/tasks`（仅当 `status` 为 `"todo"` 或 `"done"` 时拼接查询参数）
    - `get(taskId)` → `GET /tasks/{taskId}`
    - `create(userId, payload)` → `POST /users/{userId}/tasks`
    - `update(taskId, payload)` → `PATCH /tasks/{taskId}`
    - `remove(taskId)` → `DELETE /tasks/{taskId}`（处理 `204`）
- [x] **T2.3 封装 `agentApi` 预留契约与本地 Mock（`frontend/api.js`）**
  - 按 `spec.md §4.2` 导出 `sendMessage(prompt, context, { signal })` 与 `streamMessage(prompt, context, callbacks, { signal })`。
  - 默认 `AGENT_MODE === "mock"`：
    - 以 30–50ms 节拍流式输出贴合当前绑定用户上下文的模拟回复，完整支持 `AbortSignal` 随时中止。
    - 支持至少一条可演示的数据联动指令（例如当用户输入包含“创建示例待办”或点击对应快捷指令时，通过真实 `taskApi.create` 写入一条待办并回调 `onAction({ type: "tasks_mutated" })`，验证前后端与 UI 闭环）。
  - 预留 `AGENT_MODE === "live"` 分支（`POST /agent/chat` 与 SSE `POST /agent/chat/stream` 解析骨架），保证未来接入真实 Agent 时 UI 层零改动。
- [x] **T2.4 实现轻量状态管理（`frontend/store.js`）**
  - 管理：`users`、`selectedUserId`、`selectedUser`、`tasks`、`taskFilter`（`"all" | "todo" | "done"`）、`loadingUsers`、`loadingTasks`、`aiOpen`（从 `localStorage` 读取/持久化桌面端折叠偏好）。
  - 提供清晰的状态读写与订阅通知方法，确保多面板数据同步不产生脏状态。

---

### 阶段 C：设计令牌、三栏响应式骨架与基础原生交互组件
- [x] **T3.1 编写设计令牌与原生平台样式（`frontend/styles.css`）**
  - 定义 `DESIGN.md` 全部 `:root` 颜色 Token（Mineral Canvas `#F5F7F9`、Pure Paper `#FFFFFF`、Charcoal Ink `#18181B`、Deep Slate Teal `#0F5C6E` 及语义状态色，严禁纯黑与紫蓝霓虹）。
  - 锁定字族 `'Plus Jakarta Sans', 'Noto Sans SC', system-ui, -apple-system, sans-serif`，数字类统一 `font-variant-numeric: tabular-nums`，正文严格 3 档字号（`18px / 15px / 13px`），无 `< 13px` 文本。
  - 实现三档响应式 CSS Grid（`>=1200px` 三栏 `280px minmax(0, 1fr) var(--ai-col)`、`768–1199px` 两栏 + AI 抽屉、`<768px` 单栏 + 双抽屉），视口采用 `min-h-[100dvh]` / `h-[100dvh]`（禁用 `h-screen`）。
  - 编写原生 `<dialog>` 规范样式：`dialog[open]` 作用域显隐、`dialog:modal { overscroll-behavior: contain }`、`dialog::backdrop { overflow: hidden; overscroll-behavior: contain }` 与冷灰柔和阴影。
  - 编写 `:user-invalid` / `.user-invalid-fallback` 表单错误样式、`popover="manual"` Toast 顶层过渡（`transition-behavior: allow-discrete` 独立声明）、骨架屏 shimmer 动画、显式属性 `transition`（禁止 `transition: all`）及 `@media (prefers-reduced-motion: reduce)` 降级。
- [x] **T3.2 搭建语义化单页骨架（`frontend/index.html`）**
  - 引入 `<link rel="preconnect">` 加载 `Plus Jakarta Sans` 与 `Noto Sans SC`、Tailwind CSS Play CDN、`styles.css` 与 `<script type="module" src="./app.js">`。
  - 搭建 `56px` 单行顶栏（移动端用户抽屉按钮、品牌字标 `User System Pro`、AI 助手展开/收起按钮含 `aria-expanded` / `aria-controls`），开屏 `y = 0` 直接进入工作台（无营销 Hero）。
  - 搭建三栏语义容器：`<aside id="user-panel">`、`<main id="task-board">`、`<aside id="ai-sidebar">`（含移动端/平板抽屉遮罩）。
  - 预置原生弹窗与通知节点：
    - `<dialog id="user-dialog">`（新建/编辑用户表单）
    - `<dialog id="task-dialog">`（编辑待办表单）
    - `<dialog id="confirm-delete-dialog">`（级联删除二次确认框）
    - `<div id="toast-region" role="region" aria-label="系统通知">` 与隐藏 `<div id="sr-announcer" aria-live="polite" class="visually-hidden">`
  - 全页图标均使用风格一致的 `1.5px` 单色内联 SVG，严禁任何 Emoji。
- [x] **T3.3 实现全局 Toast 轻提示系统（`frontend/ui/toast.js`）**
  - 基于 `popover="manual"` 动态创建并堆叠通知卡片（无原生 `popover` 支持时降级固定定位），支持 `success` / `error` / `info` 三种语义样式。
  - 提供显式键盘可聚焦关闭按钮（`popovertargetaction="hide"`），鼠标悬停或焦点位于通知内时暂停自动消失计时。
  - 通过 `ariaNotify()`（或 `#sr-announcer` 回退）向屏幕阅读器播报纯文本；当模态 `<dialog>` 打开时不在背景弹出干扰 Toast。
- [x] **T3.4 实现原生 `<dialog>` 弹窗控制器与无障碍表单校验（`frontend/ui/modal.js`）**
  - 统一使用 `dialog.showModal()` 打开；在 `close` 事件中读取并立即清空 `dialog.returnValue = ""`。
  - 支持 `closedby="any"` 渐进增强，并为不支持该属性的浏览器补充 `pointerdown` + `pointerup` 矩形边界点外关闭回退（不误伤文字拖选）。
  - 实现 `:user-invalid` → `aria-invalid` / `aria-describedby` 动态同步工具（遵循 Modern Web Guidance），并提供表单级服务端 `400 / 422 / 500` 内联错误渲染与首错字段聚焦能力。
  - 封装三个语义化调用方法：`openUserModal({ mode, user, onSubmit })`、`openTaskModal({ task, onSubmit })`、`openCascadeDeleteModal({ user, taskCount })`。

---

### 阶段 D：核心业务面板实现
- [x] **T4.1 实现左侧用户管理面板（`frontend/ui/userPanel.js`）**
  - 加载时渲染与真实行高一致的用户列表骨架屏；列表为空时渲染引导新建的空状态。
  - 渲染用户列表（姓名、ID `tabular-nums`、邮箱/手机摘要），当前选中用户使用薄雾青底（`#EAF4F6`）+ 左侧深岩青指示条。
  - 接入“新建用户”按钮 → 打开 `openUserModal({ mode: "create" })` → `userApi.create` → 刷新列表、选中新用户并弹出成功 Toast。
  - 接入“编辑用户”与“删除用户”交互：
    - 编辑：回显用户资料，仅提交非空变更字段，`400/422/500` 在弹窗内联展示并保留输入。
    - 删除：弹出级联删除确认 `<dialog>`，明确告知将永久级联删除该用户及其名下 `{taskCount}` 条待办，默认 `autofocus` 落在“取消”按钮；确认后调用 `userApi.remove`（204），移除用户并自动切换下一位可用用户（或进入空态）。
  - 移动端（`< 768px`）支持左侧抽屉开关，选中用户后自动收起抽屉。
- [x] **T4.2 实现中央待办看板（`frontend/ui/taskBoard.js`）**
  - 顶部渲染当前选中用户资料区（姓名、年龄、邮箱、手机号 + 编辑用户 / 删除用户按钮）；无选中用户时展示引导态。
  - 实现快速新增待办条：标题输入框 + 优先级 `<select>`（`low / medium / high`，默认 `medium`）+ 主提交按钮；回车提交严格做 **IME 安全检查**（`event.isComposing || event.keyCode === 229`），纯空格 `"   "` 触发后端 `400` 时在输入条下方内联提示 `待办标题不能为空格`。
  - 实现一体化分段筛选控件（`全部` / `待办` / `已完成`），切换时用 `AbortController` 取消前序在途请求后调用 `taskApi.listByUser(userId, status)`，避免竞态覆盖。
  - 渲染发丝线分隔的待办行（无嵌套卡片）：
    - 复选框一键切换 `todo` / `done`（请求期间防连点，失败回滚并提示 Toast；单状态筛选下同步移出并更新计数）。
    - 优先级语义点 + 行内快捷切换（高 `#C22E2E` / 中 `#B45309` / 低 `#1F7A53`），失败回滚。
    - `tabular-nums` 格式化创建时间、编辑按钮（打开 `openTaskModal` 修改标题/状态/优先级）、删除按钮（`DELETE /tasks/{id}` 返回 `204` 后移除并刷新计数）。
  - 完善骨架屏加载态、区分“该用户暂无待办”与“当前筛选下无匹配待办”的空状态，以及 `404` 自动刷新自愈。
- [x] **T4.3 实现右侧可折叠 AI 助手侧边栏（`frontend/ui/aiSidebar.js`）**
  - 实现桌面端列宽折叠/展开（持久化 `localStorage`）及平板/移动端右侧抽屉覆盖模式（带遮罩、显式关闭按钮与 `Esc` 关闭），同步顶栏切换按钮的 `aria-expanded`。
  - 顶部显示当前绑定用户上下文（如 `上下文：张三 · 3 条待办`）与克制的“本地演示模式”说明；未选中用户时展示引导提示。
  - 提供 2–3 个针对当前用户的快捷指令按钮（包含 1 个可验证数据联动闭环的“为当前用户创建一条演示待办”快捷指令）。
  - 接入 `agentApi.streamMessage` 实现流式对话气泡渲染、生成中切换“停止”按钮（`AbortController` 中断）以及异常气泡内联重试。
  - 输入区 `<textarea>` 实现 `Enter` 发送 / `Shift+Enter` 换行，并强制加 `event.isComposing || event.keyCode === 229` 中文输入法保护。
  - 接通回调钩子：当 `agentApi` 产出 `action.type === "tasks_mutated"` 时调用 `onTasksMutated()`（即 `refreshCurrentUserTasks()`），产出 `users_mutated` 时调用 `onUsersMutated()`。
- [x] **T4.4 装配主应用入口（`frontend/app.js`）**
  - 初始化 `toast`、`modal`、`userPanel`、`taskBoard`、`aiSidebar` 并绑定统一刷新编排函数 `refreshUsers()`、`refreshCurrentUserTasks()`、`refreshUsersAndCurrentTasks()`。
  - 统一处理全局 `404` 过期态回收（用户不存在时刷新用户列表；待办不存在时刷新当前待办列表）。
  - 启动首屏加载 `GET /users`，自动选中首位用户并拉取其待办列表。

---

### 阶段 E：联调验收与收尾（暂不执行 `git commit`）
- [x] **T5.1 后端自动化测试全绿回归**
  - 执行 `.\.venv\Scripts\pytest.exe -v`，确认全部后端用例 **0 failed**（`18 passed`）。
- [x] **T5.2 提供并验证本地双端启动命令**
  - 后端：`.\.venv\Scripts\uvicorn.exe app.main:app --reload --host 127.0.0.1 --port 8000`
  - 前端：`.\.venv\Scripts\python.exe -m http.server 5500 --directory frontend`（访问 `http://127.0.0.1:5500`）
- [ ] **T5.3 功能与接口契约逐项验收（待你在浏览器端到端人工验收）**
  - [ ] 用户列表加载、新建（全量/仅必填）、编辑（不传 `""` 给可选字段）、`400/422` 内联报错、级联删除二次确认（`204`）与自动切换均正常。
  - [ ] 待办列表加载、`全部 / 待办 / 已完成` 状态筛选、快速新增（中文 IME 安全 + `"   "` 触发 `400`）、勾选完成状态、优先级切换、弹窗编辑、删除（`204`）均正常。
  - [ ] 右侧 AI 侧边栏展开/折叠、流式 Mock 对话与中断、触发 `refreshCurrentUserTasks()` 回调刷新看板均正常。
  - [ ] 浏览器控制台无 CORS 报错、无未捕获 JS 异常。
- [ ] **T5.4 视觉与 Modern Web Guidance 规范巡检**
  - [ ] 桌面端（`1440×900`）与移动端（`390×844`）检查：无横向滚动条、无文字重叠裁切、移动端触控区 `>= 44px`、三栏与抽屉切换流畅。
  - [x] 静态反模式零命中：无 Emoji、无 `Inter`、无 `#000000`、无紫蓝霓虹发光、无嵌套卡片、无 `transition-all`、无 `h-screen`、无假指标卡片。
- [x] **T5.5 收尾暂停等待确认**
  - 汇报验收结果与本地启动方式，**暂不执行 `git commit`**，等待用户人工验收确认后再提交。
