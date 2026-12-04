# Design System: User System Pro Workspace (v1)

- **文档状态**：Phase 1（待 Review 定稿）
- **遵循规范**：综合 `design-md`、`taste-design`、`gemini-frontend-design` 与 `modern-web-guidance` 现代 Web 平台最佳实践
- **适用范围**：`frontend/` 三栏式用户与待办管理工作台（含右侧可折叠 AI 助手栏）

---

## 1. Visual Theme & Atmosphere

User System Pro 是一款以高效数据管理与日常待办协作为核心的生产力工作台，整体气质定位为 **“冷调建筑石材工作室（Cool Architectural Studio）”**：克制、明晰、去装饰化、开屏即用。

- **开屏策略**：严格跳过任何营销型 Hero Banner，首屏 `y = 0` 直接进入真实的三栏交互工作台，让用户列表、待办条目与操作控件立刻处于视口核心。
- **密度与节奏**：采用 **日常应用均衡密度（Balanced Utility, 5–6/10）**——信息清晰紧凑但不压抑，依靠留白、`1px` 发丝分割线与细微表面色差建立层级，而非堆叠边框卡片。
- **材质与色彩基调**：刻意避开泛滥的“暖米色 + 陶土色”模板与“暗黑紫蓝霓虹 AI 风格”，选用冷静通透的**矿石浅灰画布**配**纯纸白主工作区**，辅以单一克制的**深岩青（Deep Slate Teal）**作为视觉锚点，使高频操作聚焦且长时间使用不疲劳。

---

## 2. Color Palette & Roles

全站锁定同一套冷中性色系（Zinc/Slate 体系），严禁混用冷暖灰，严禁使用纯黑（`#000000`），且主强调色唯一（饱和度 `< 80%`），所有正文与辅助文字均满足 WCAG AA（`>= 4.5:1`）对比度要求。

### 2.1 中性底色与文字
| 描述性名称 | 精确色值 | CSS Token | 功能角色 |
| :--- | :--- | :--- | :--- |
| **Mineral Canvas（矿石浅灰）** | `#F5F7F9` | `--color-canvas` | 应用底层画布、左侧用户栏与右侧 AI 栏背景 |
| **Pure Paper（纯纸白）** | `#FFFFFF` | `--color-surface` | 中央待办主区背景、`<dialog>` 弹窗面板、输入框底色、Toast 卡片底色 |
| **Subtle Slate Wash（淡岩灰）** | `#EDF1F5` | `--color-surface-muted` | 列表项悬停底色、分段筛选器底槽、骨架屏底色、AI 助手消息气泡底色 |
| **Charcoal Ink（炭墨深灰）** | `#18181B` | `--color-ink` | 主标题、选中用户名、待办正文、按钮反色深字（替代纯黑 `#000000`） |
| **Slate Secondary（板岩中灰）** | `#52525B` | `--color-ink-secondary` | 用户联系方式（邮箱/手机/年龄）、次级说明、表单标签（对比度 > 7:1） |
| **Muted Pewter（静谧铅灰）** | `#71717A` | `--color-ink-muted` | 占位符、创建时间、已完成待办标题、辅助元信息（白底对比度 >= 4.5:1） |
| **Hairline Border（发丝边框灰）** | `#E2E8F0` | `--color-border` | 三栏间 `1px` 结构分割线、待办条目底部分隔线、输入框默认描边 |
| **Strong Divider（强调描边灰）** | `#CBD5E1` | `--color-border-strong` | 次级按钮边框、输入框悬停态描边 |

### 2.2 唯一主强调色（Single Brand Accent）
| 描述性名称 | 精确色值 | CSS Token | 功能角色 |
| :--- | :--- | :--- | :--- |
| **Deep Slate Teal（深岩青）** | `#0F5C6E` | `--color-accent` | 主操作按钮（新建用户、添加待办、发送消息）、选中用户左侧指示条、复选框勾选色、`:focus-visible` 焦点环（白字对比度 > 7.5:1） |
| **Deep Slate Teal Hover（深海青）** | `#0B4755` | `--color-accent-hover` | 主操作按钮悬停与按压态 |
| **Mist Teal Tint（薄雾青）** | `#EAF4F6` | `--color-accent-soft` | 左侧当前选中用户项底色、AI 用户提问消息底色 |

### 2.3 语义状态色（仅用于真实数据与交互状态，禁止做装饰标签）
| 描述性名称 | 精确色值 | 浅底色 | 功能角色 |
| :--- | :--- | :--- | :--- |
| **Signal Crimson（信号深红）** | `#C22E2E` | `#FDF2F2` | 高优先级（`high`）语义点/文字、级联删除确认按钮、`:user-invalid` 与 `400/422` 表单错误提示 |
| **Amber Ochre（琥珀赭黄）** | `#B45309` | `#FEF7EC` | 中优先级（`medium`）语义点/文字 |
| **Forest Sage（森林鼠尾草绿）** | `#1F7A53` | `#EDF7F2` | 低优先级（`low`）语义点/文字、操作成功 Toast 指示条 |

---

## 3. Typography Rules

严格遵守“最多 2 族字体 + 正文严格 3 档字号”的排版纪律，兼顾中英文混排清晰度与数据对齐精度。

### 3.1 字体栈（禁止 `Inter`，工作台禁止衬线体，不引入第 3 族等宽字体）
- **UI 与标题无衬线族**：`'Plus Jakarta Sans', 'Noto Sans SC', system-ui, -apple-system, sans-serif`
  - 通过 `<link rel="preconnect" href="https://fonts.googleapis.com">` 异步加载拉丁主字形 `Plus Jakarta Sans`（字重 `400 / 500 / 600 / 700`），中文回退至 `Noto Sans SC` / 系统高清黑体。
- **数字对齐规则**：所有用户 ID、年龄、11 位手机号、待办计数与时间戳均在正文无衬线字体上启用 `font-variant-numeric: tabular-nums`，保证列对齐而不增加第 3 族等宽字体。

### 3.2 严格字号层级（正文 3 档 + 顶栏品牌字标豁免）
- **顶栏品牌字标（豁免层级）**：`1.1875rem`（`19px`），字重 `700`，字距 `-0.025em`，炭墨深灰（`#18181B`），确保品牌标题视觉权重明显强于顶栏操作控件。
- **档位 1 — `--text-heading`（区块标题 / 选中用户名 / `<dialog>` 标题）**：`1.125rem`（`18px`），字重 `600`，行高 `1.35`，字距 `-0.02em`。
- **档位 2 — `--text-body`（正文字号：用户名、待办标题、表单输入、按钮文字、AI 对话正文）**：`0.9375rem`（`15px`），字重 `400`（列表标题与按钮用 `500`），行高 `1.55`，段落最大行宽 `<= 65ch`。
- **档位 3 — `--text-sm`（辅助信息：邮箱/手机、创建时间、筛选标签、错误说明）**：`0.8125rem`（`13px`），字重 `400` / `500`，行高 `1.45`。
- **硬性下限**：页面任何可见文字不得小于 `13px`（`0.8125rem`）；标签一律采用自然中文或句首大写英文，严禁使用拉宽字距的 `ALL CAPS` 眉标（eyebrow）。

---

## 4. Spacing, Shape & Elevation

### 4.1 间距节奏（`4px` 基准网格）
- **微间距**：`4px` / `8px`（标签与输入框间距 `6px–8px`，图标与文字间距 `6px`，任务行内操作按钮间距 `8px`）。
- **组件内边距**：面板统一 `20px–24px` 呼吸内边距；待办单行上下 `12px`、左右 `16px`，保持舒适点击区。
- **分组方式**：采用留白与 `1px solid #E2E8F0` 发丝分割线组织列表与区块，**严禁在卡片内再嵌套带边框的卡片**。

### 4.2 几何圆角（物理语义 + 精确值）
- **微圆角（Subtly Rounded, `8px` / `0.5rem`）**：按钮、输入框、下拉选择器、分段筛选激活滑块。
- **柔和圆角（Gently Rounded, `10px` / `0.625rem`）**：左侧选中用户高亮块、快速新增待办录入条、AI 消息气泡。
- **平滑圆角（Smoothly Rounded, `14px` / `0.875rem`）**：原生 `<dialog>` 弹窗容器、Toast 通知卡片。
- **完全圆形 / 胶囊形（Circular / Pill, `9999px`）**：优先级语义圆点（`8px × 8px`）、复选框圆角或状态提示微点。

### 4.3 层次与阴影（冷静克制，禁止纯黑重阴影与外发光）
- **主工作台三栏**：完全扁平，仅通过背景色差（`#F5F7F9` vs `#FFFFFF`）与 `1px solid #E2E8F0` 边界区分，零投影。
- **浮层容器（`<dialog>` / `popover="manual"` Toast / 移动端抽屉）**：轻柔冷色漫反射阴影：
  ```css
  box-shadow: 0 12px 32px -8px rgba(15, 23, 42, 0.14), 0 2px 6px rgba(15, 23, 42, 0.06);
  ```
- **模态遮罩（`dialog::backdrop`）**：柔和冷灰半透明遮罩 `rgba(15, 23, 42, 0.42)` + 轻度毛玻璃 `backdrop-filter: blur(2px)`。

---

## 5. Component Stylings & Native Web Platform Patterns

所有核心交互组件均遵循 **Modern Web Guidance** 原生 Web 平台最佳实践，拒绝手写过时的 `div` 弹窗、无焦点管理的伪遮罩或不可访问的错误提示。

### 5.1 按钮体系（Buttons）
- **主按钮（Primary）**：深岩青填充（`#0F5C6E`）+ 白字，微圆角（`8px`），无外发光；悬停切换 `#0B4755`，按压 `transform: translateY(1px)`。每个功能区最多只保留 **1 个** 主按钮。
- **次按钮（Secondary）**：纯白底 + `1px solid #CBD5E1` 描边 + 炭墨深灰字，悬停底色 `#F5F7F9`。
- **危险按钮（Destructive）**：仅用于删除确认弹窗的最终确认项，信号深红填充（`#C22E2E`）+ 白字；行内触发“删除”按钮使用幽灵态文字/图标，悬停变红。
- **触控与焦点**：所有按钮及图标按钮最小可点击区域在移动端 `>= 44px × 44px`，桌面端行内高度 `>= 36px`；统一提供高对比度 `:focus-visible` 外轮廓（`2px solid #0F5C6E; outline-offset: 2px`）。

### 5.2 状态筛选分段控件（Segmented Filter Control）
- 位于待办主区工具条，用于切换 `全部` / `待办` / `已完成`（对应 `status` 无参 / `todo` / `done`）。
- 视觉表现为一体化淡岩灰轨道（`#EDF1F5`，内边距 `4px`，圆角 `10px`），选中项为纯纸白滑块（`#FFFFFF` + 轻微轮廓阴影 + 深岩青或炭墨深灰加粗字），底层使用原生 `<fieldset>` + `radio` 或 `role="tablist"` 键盘可切换结构——**不使用一排分离的边框按钮**。

### 5.3 待办行与优先级指示（Task Rows）
- 列表置于纯纸白主区，条目之间以 `1px solid #E2E8F0` 底线分隔，悬停底色 `#F9FAFB`。
- 单行从左到右：
  1. 原生语义复选框（`accent-color: #0F5C6E` 或自定义无障碍复选框，点击区域扩大至 `44px`）
  2. 待办标题（`--text-body`；`status === "done"` 时文字切换为 `#71717A` 并加删除线）
  3. 优先级交互控件（精简语义圆点 + 文字：`高 / 中 / 低`，支持直接切换或弹窗修改，颜色严格对应 2.3 语义色）
  4. 创建时间（`--text-sm` + `tabular-nums`，格式化为 `YYYY-MM-DD HH:mm`）
  5. 编辑 / 删除图标按钮（桌面端悬停或行内聚焦清晰显现，触摸设备常驻可见）

### 5.4 表单输入与 `:user-invalid` 校验（Forms & Validation）
- **布局**：标签（`<label for="...">`）永远位于输入框正上方（禁用浮动标签），必填项标记 `<span aria-hidden="true">*</span>` 并在表单首部说明一次。
- **原生交互后校验**：利用现代 CSS `:user-invalid`（带 `.user-invalid-fallback` 兼容回退），页面刚打开或弹窗初显时不误报红；仅当用户编辑失焦或点击提交后，才高亮边框为 `#C22E2E`、底色 `#FDF2F2`，并在输入框下方展示带内联 SVG 警示图标的文字错误信息（严禁仅靠颜色表达错误）。
- **无障碍同步**：通过轻量脚本监听 `blur` / `input` / `change` / `invalid` / `reset`，将 `:user-invalid` 状态同步至 `aria-invalid="true" | "false"`，且仅在出错时才把错误消息 ID 加入 `aria-describedby`；服务端 `400 / 422` 错误同样写入对应错误容器并聚焦首个非法字段。
- **提交按钮原则**：保持提交按钮可点击（仅在真实网络请求中进入 loading 禁用态），以便用户点击提交时触发原生校验并聚焦首个缺失字段。
- **中文输入法安全回车（IME-Safe Enter）**：待办快速录入条与 AI 侧边栏 `<textarea>` 监听 `Enter` 提交时，**必须**检查 `if (event.isComposing || event.keyCode === 229) return;`，彻底杜绝中文拼音回车确认选词时误发送请求。

### 5.5 原生 `<dialog>` 模态弹窗（新增/编辑用户、编辑待办、级联删除确认）
- **原生能力优先**：统一使用 `<dialog>` + `dialog.showModal()`，**禁止**手写 `role="dialog"`、`aria-modal`、焦点陷阱或手动 `Esc` 关闭逻辑。
- **防背景滚动穿透**：必须声明以下成对规则，禁止通过给 `body` 加 `overflow: hidden` 导致页面抖动：
  ```css
  dialog:modal { overscroll-behavior: contain; }
  dialog::backdrop { overflow: hidden; overscroll-behavior: contain; }
  ```
- **显隐作用域**：严禁无条件给 `dialog` 设置 `display: flex/grid`，必须限定在 `dialog[open]` 选择器内。
- **安全初始焦点与返回值清理**：
  - 表单弹窗将 `autofocus` 置于第一个输入框。
  - **级联删除用户确认弹窗**将 `autofocus` 放在安全按钮 **“取消”** 上，明确展示受影响的用户名与待办数量，主确认按钮采用信号深红（`#C22E2E`）。
  - 每次 `close` 事件读取 `dialog.returnValue` 后立即重置为 `''`，防止旧值泄漏。
  - 渐进增强使用 `closedby="any"`，并在不支持该属性的浏览器中以 `pointerdown` + `pointerup` 矩形边界判断实现点外关闭（避免框选文字拖到外部误关弹窗）。

### 5.6 原生 `popover="manual"` 轻提示（Toast Notifications）
- **定位与层级**：固定于页面右上角（移动端顶部居中，留安全边距），容器使用 `<div id="toast-region" role="region" aria-label="系统通知">` 集中管理堆叠。
- **原生属性**：每条通知使用 `popover="manual"`（不因点击页面其他区域误关，支持多条共存），进入顶层（Top Layer）不受 `z-index` 干扰；仅在 `!("popover" in HTMLElement.prototype)` 时降级为固定定位普通元素。
- **可访问性与交互**：
  - 提供显式键盘可聚焦的“关闭”按钮（`popovertargetaction="hide"`），出现时不抢占当前焦点。
  - 自动消失计时（常规成功 3.5s，错误 5s）在鼠标悬停或焦点位于通知内时自动暂停。
  - 使用 `ariaNotify()`（若支持）或页面常驻 `<div aria-live="polite" class="visually-hidden">` 播报通知纯文本；模态 `<dialog>` 打开期间不在背景弹出 Toast，表单错误一律展示在弹窗内联错误区。
  - 顶层入场/退场过渡动画将 `transition-behavior: allow-discrete;` 单独声明在 `transition` 之后。

### 5.7 骨架屏加载态与空状态（Skeletons & Empty States）
- **加载态**：使用与真实用户行/待办行尺寸严格匹配的柔和骨架块（`#EDF1F5` 柔和闪烁动画），**不使用通用旋转圆圈 Spinner** 充当整页加载器。
- **空状态**：居中留白构图，配极简线框单色内联 SVG 图标（深岩青 / 铅灰描边）+ 明确引导文案 + 单一行动按钮：
  - 无用户时：“还没有成员记录” + “新建第一位用户”按钮。
  - 用户无待办时：“当前成员暂无待办事项” + 聚焦顶部快速录入框提示。
  - 筛选无匹配时：“当前筛选条件下没有匹配待办” + “查看全部待办”轻量操作。

### 5.8 右侧可折叠 AI 侧边栏（AI Sidebar）
- 顶部栏显示标题“AI 助手”、当前绑定用户上下文（如“上下文：张三 · 3 条待办”）及折叠关闭按钮；Mock 模式下以简洁静谧文字提示“本地演示模式（已预留 Agent 接口）”，不使用花哨发光徽章。
- 消息流区：用户消息靠右采用薄雾青底（`#EAF4F6`）+ 炭墨字；助手消息靠左采用纯纸白/淡岩灰底 + 左侧 `2px` 深岩青细线，纯文本清晰排版。
- 底部输入区：圆角 `10px` 边框容器包裹自适应 `<textarea>`（IME 安全回车提交 + `Shift+Enter` 换行）与深岩青发送按钮；流式输出中发送按钮切换为“停止”按钮。

---

## 6. Three-Column Responsive Layout Principles

采用 CSS Grid 驱动的三栏响应式架构（禁用 `calc()` 百分比黑魔法），容器使用 `min-h-[100dvh]` / 桌面端 `h-[100dvh]`（严禁 `h-screen`，避免移动端地址栏跳动）。

### 6.1 顶栏（Header Bar）
- 单行紧凑高度 `56px`，背景 `#FFFFFF`，底部 `1px solid #E2E8F0` 分割线。
- 左侧：移动端用户抽屉触发按钮（`< 768px` 显示）+ 品牌字标 `User System Pro`。
- 右侧：AI 助手侧边栏展开/收起切换按钮（带 `aria-expanded` 与 `aria-controls`）。

### 6.2 三档断点响应策略
| 视口断点 | 网格结构 | 左侧用户栏 | 中央待办主区 | 右侧 AI 侧边栏 |
| :--- | :--- | :--- | :--- | :--- |
| **桌面端 (`>= 1200px`)** | 3 栏 Grid：`280px minmax(0, 1fr) 340px`（AI 折叠时右列为 `0px` 并 `hidden`） | 常驻 `280px` 独立滚动，顶部含搜索/新建用户按钮 | `1fr` 独立滚动，内部内容最大宽度 `840px` 居中，保证行宽舒适 | 可折叠常驻侧栏 `340px`，独立滚动，切换平滑无跳动 |
| **平板端 (`768px – 1199px`)** | 2 栏 Grid：`260px minmax(0, 1fr)` | 常驻 `260px` 独立滚动 | `1fr` 独立滚动 | 右侧浮层抽屉覆盖展开（宽 `min(360px, 85dvw)`），带遮罩与 `Esc` 关闭 |
| **移动端 (`< 768px`)** | 单栏 Grid：`1fr`（严格零横向溢出） | 通过顶栏按钮唤起左侧滑出抽屉（宽 `min(300px, 84dvw)`），选中用户后自动收起抽屉 | 全宽展示当前用户摘要、快速录入条、分段筛选器与待办列表 | 通过顶栏按钮唤起右侧滑出抽屉（宽 `min(340px, 90dvw)`） |

---

## 7. Motion & Performance Rules

- **动效曲线与时长**：所有交互过渡保持干脆利落（`160ms – 220ms`，缓动函数 `cubic-bezier(0.22, 1, 0.36, 1)`），严禁使用 `ease-in` 或拖泥带水的长动画。
- **属性白名单**：CSS `transition` 必须显式列出属性（如 `transition: background-color 180ms ease-out, border-color 180ms ease-out, transform 180ms cubic-bezier(0.22, 1, 0.36, 1), opacity 180ms ease-out`），**严禁使用 `transition: all` 或 Tailwind `transition-all`**。
- **硬件加速**：位移动画与淡入淡出仅驱动 `transform` 与 `opacity`，不动画化 `width` / `height` / `top` / `left`。
- **列表滚动**：用户列表、待办列表与 AI 对话区一律保持原生即时滚动，不劫持滚轮。
- **无障碍减动效**：全局响应 `@media (prefers-reduced-motion: reduce)`，将过渡与骨架闪烁降至最小或瞬时切换。

---

## 8. Anti-Patterns (Explicitly Banned)

以下模式在本项目中**严格禁止**，Phase 2/3 代码审查与视觉走查中如发现须立即移除：

1. **禁止使用任何 Emoji** 作为 UI 图标、按钮装饰或状态提示（统一使用风格一致的 `1.5px` 描边单色内联 SVG 图标）。
2. **禁止使用 `Inter` 字体**，禁止在工作台中引入衬线字体，禁止引入第 3 族等宽字体（数字对齐统一使用 `tabular-nums`）。
3. **禁止使用纯黑（`#000000`）** 作为背景或文字色；**禁止 AI 紫/蓝霓虹渐变与按钮外发光阴影**。
4. **禁止堆叠嵌套卡片**（卡片内套卡片）；**禁止使用 3 列均分营销卡片行或首屏 Hero Banner**。
5. **禁止伪造统计指标与假遥测卡片**（如编造“99.98% 在线率”、“平均响应 12ms”或无真实后端支撑的 KPI 面板）；仅展示真实接口返回的计数。
6. **禁止装饰性眉标、胶囊标签与无意义编号**（如标题上方加 `WORKSPACE // V3`、`ALL CAPS` 眉标、假 `LIVE` 绿点或 `01 / 02` 装饰序号）。
7. **禁止使用 `div` 模拟弹窗**、手动锁死 `body { overflow: hidden }` 或省略 `<dialog>` 的 `overscroll-behavior: contain`。
8. **禁止使用 `transition: all` / `transition-all`** 与 `h-screen`（须用 `100dvh`）。
9. **禁止在中文输入框回车事件中遗漏 `isComposing` 保护**。
10. **禁止使用空泛 AI 营销文案**（如“赋能”、“无缝体验”、“重塑工作流”），所有界面文字保持直接、克制、清晰的功能表达。
