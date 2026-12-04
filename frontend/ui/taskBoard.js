/**
 * Center Task Board Panel
 * 用户资料栏 + IME 安全快速录入 + 一体化分段状态筛选 + 发丝线待办行 + 空态与骨架屏
 */

import { store } from "../store.js";

function formatDateTime(isoString) {
  if (!isoString) return "";
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) return String(isoString);
  const pad = (n) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${pad(
    date.getHours()
  )}:${pad(date.getMinutes())}`;
}

function renderNoUserState(container, onCreateUser) {
  container.innerHTML = "";
  const box = document.createElement("div");
  box.className = "py-20 px-4 flex flex-col items-center text-center gap-3 max-w-md mx-auto";

  const icon = document.createElement("div");
  icon.className = "w-12 h-12 rounded-full bg-[#EDF1F5] text-[#0F5C6E] flex items-center justify-center";
  icon.innerHTML = `<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="4" width="18" height="16" rx="2"/><path d="M8 9h8M8 13h5"/></svg>`;

  const heading = document.createElement("h2");
  heading.className = "type-heading m-0";
  heading.textContent = "选择一位成员以管理待办";

  const desc = document.createElement("p");
  desc.className = "type-body text-[#52525B] m-0";
  desc.textContent = "在左侧列表点击成员，或先创建一位新用户开始记录任务。";

  const btn = document.createElement("button");
  btn.type = "button";
  btn.className = "btn btn-primary mt-2";
  btn.textContent = "新建用户";
  btn.addEventListener("click", onCreateUser);

  box.append(icon, heading, desc, btn);
  container.append(box);
}

function renderTaskSkeleton(listContainer) {
  listContainer.innerHTML = "";
  const wrap = document.createElement("div");
  wrap.setAttribute("aria-busy", "true");
  wrap.setAttribute("aria-label", "正在加载待办列表");

  for (let i = 0; i < 4; i++) {
    const row = document.createElement("div");
    row.className = "flex items-center justify-between gap-4 py-3.5 px-3 border-b border-[#E2E8F0]";
    row.innerHTML = `
      <div class="flex items-center gap-3 flex-1 min-w-0">
        <div class="skeleton w-5 h-5 rounded"></div>
        <div class="skeleton h-4 w-56 max-w-full"></div>
      </div>
      <div class="flex items-center gap-3 shrink-0">
        <div class="skeleton h-6 w-16 rounded-full"></div>
        <div class="skeleton h-4 w-24 hidden sm:block"></div>
      </div>
    `;
    wrap.append(row);
  }
  listContainer.append(wrap);
}

export function initTaskBoard({
  onCreateUser,
  onEditUser,
  onDeleteUser,
  onFilterChange,
  onQuickAddTask,
  onToggleTaskStatus,
  onChangeTaskPriority,
  onEditTask,
  onDeleteTask,
  onRetryTasks,
}) {
  const container = document.getElementById("task-board-inner");
  let quickAddErrorMsg = "";
  let quickAddDraftTitle = "";
  let quickAddPriority = "medium";

  function render(state) {
    const user = state.selectedUser;

    if (!user) {
      if (state.loadingUsers) {
        container.innerHTML = `
          <div class="flex flex-col gap-5">
            <div class="skeleton h-7 w-40"></div>
            <div class="skeleton h-12 w-full"></div>
            <div class="skeleton h-10 w-64"></div>
          </div>
        `;
        return;
      }
      renderNoUserState(container, onCreateUser);
      return;
    }

    container.innerHTML = "";

    /* 1. 顶部用户资料摘要区 */
    const header = document.createElement("section");
    header.className = "pb-5 border-b border-[#E2E8F0] flex flex-col sm:flex-row sm:items-start sm:justify-between gap-4";

    const profileLeft = document.createElement("div");
    profileLeft.className = "min-w-0";

    const titleRow = document.createElement("div");
    titleRow.className = "flex items-baseline gap-2.5 flex-wrap";

    const nameH2 = document.createElement("h2");
    nameH2.className = "type-heading m-0 break-words";
    nameH2.textContent = user.name;

    const idBadge = document.createElement("span");
    idBadge.className = "type-sm text-[#71717A] tabular-nums";
    idBadge.textContent = `ID #${user.id}`;

    titleRow.append(nameH2, idBadge);

    const metaRow = document.createElement("div");
    metaRow.className = "mt-1.5 flex flex-wrap items-center gap-x-4 gap-y-1 type-sm text-[#52525B] tabular-nums";
    const metaItems = [];
    if (user.age !== null && user.age !== undefined) metaItems.push(`年龄 ${user.age}`);
    if (user.email) metaItems.push(user.email);
    if (user.phone) metaItems.push(user.phone);
    if (metaItems.length === 0) metaItems.push("未补充年龄与联系方式");

    metaItems.forEach((text) => {
      const span = document.createElement("span");
      span.textContent = text;
      metaRow.append(span);
    });

    profileLeft.append(titleRow, metaRow);

    const profileActions = document.createElement("div");
    profileActions.className = "flex items-center gap-2 shrink-0";

    const editUserBtn = document.createElement("button");
    editUserBtn.type = "button";
    editUserBtn.className = "btn btn-secondary";
    editUserBtn.textContent = "编辑用户";
    editUserBtn.addEventListener("click", () => onEditUser(user));

    const deleteUserBtn = document.createElement("button");
    deleteUserBtn.type = "button";
    deleteUserBtn.className = "btn btn-danger-ghost";
    deleteUserBtn.textContent = "删除用户";
    deleteUserBtn.addEventListener("click", () => onDeleteUser(user));

    profileActions.append(editUserBtn, deleteUserBtn);
    header.append(profileLeft, profileActions);

    /* 2. 快速新增待办录入条（IME 安全回车） */
    const quickAddSection = document.createElement("section");
    quickAddSection.className = "py-5 border-b border-[#E2E8F0]";

    const quickForm = document.createElement("form");
    quickForm.id = "quick-add-task-form";
    quickForm.className = "flex flex-col sm:flex-row items-stretch sm:items-center gap-2.5";
    quickForm.noValidate = true;

    const inputLabel = document.createElement("label");
    inputLabel.htmlFor = "quick-task-title";
    inputLabel.className = "visually-hidden";
    inputLabel.textContent = "新增待办标题";

    const titleInput = document.createElement("input");
    titleInput.id = "quick-task-title";
    titleInput.type = "text";
    titleInput.name = "title";
    titleInput.className = "field-input flex-1";
    titleInput.maxLength = 100;
    titleInput.placeholder = `为「${user.name}」添加一条新待办，按 Enter 快速保存...`;
    titleInput.value = quickAddDraftTitle;
    if (quickAddErrorMsg) {
      titleInput.dataset.serverInvalid = "true";
      titleInput.setAttribute("aria-invalid", "true");
      titleInput.setAttribute("aria-describedby", "quick-add-error");
    }

    const priorityLabel = document.createElement("label");
    priorityLabel.htmlFor = "quick-task-priority";
    priorityLabel.className = "visually-hidden";
    priorityLabel.textContent = "待办优先级";

    const prioritySelect = document.createElement("select");
    prioritySelect.id = "quick-task-priority";
    prioritySelect.name = "priority";
    prioritySelect.className = "field-select sm:w-32";
    prioritySelect.innerHTML = `
      <option value="high">高优先级</option>
      <option value="medium">中优先级</option>
      <option value="low">低优先级</option>
    `;
    prioritySelect.value = quickAddPriority;

    const addBtn = document.createElement("button");
    addBtn.type = "submit";
    addBtn.className = "btn btn-primary shrink-0";
    addBtn.textContent = "添加待办";

    // IME-safe Enter submit (Modern Web Guidance)
    titleInput.addEventListener("keydown", (event) => {
      if (event.key === "Enter") {
        event.preventDefault();
        if (event.isComposing || event.keyCode === 229) {
          return;
        }
        quickForm.requestSubmit();
      }
    });

    titleInput.addEventListener("input", () => {
      quickAddDraftTitle = titleInput.value;
      if (quickAddErrorMsg) {
        quickAddErrorMsg = "";
        delete titleInput.dataset.serverInvalid;
        titleInput.setAttribute("aria-invalid", "false");
        titleInput.removeAttribute("aria-describedby");
        const errEl = document.getElementById("quick-add-error");
        if (errEl) errEl.hidden = true;
      }
    });

    prioritySelect.addEventListener("change", () => {
      quickAddPriority = prioritySelect.value;
    });

    quickForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      addBtn.disabled = true;
      quickAddErrorMsg = "";
      try {
        await onQuickAddTask({
          title: titleInput.value,
          priority: prioritySelect.value,
        });
        quickAddDraftTitle = "";
        titleInput.value = "";
        titleInput.focus();
      } catch (err) {
        quickAddErrorMsg = err?.message || "添加待办失败";
        render(store.getState());
        document.getElementById("quick-task-title")?.focus();
      } finally {
        addBtn.disabled = false;
      }
    });

    quickForm.append(inputLabel, titleInput, priorityLabel, prioritySelect, addBtn);
    quickAddSection.append(quickForm);

    const quickErrBox = document.createElement("div");
    quickErrBox.id = "quick-add-error";
    quickErrBox.className = "form-banner-error mt-2.5";
    quickErrBox.setAttribute("role", "alert");
    quickErrBox.hidden = !quickAddErrorMsg;
    quickErrBox.innerHTML = `<svg width="16" height="16" class="shrink-0 mt-0.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 8v5M12 16.5h.01"/></svg>`;
    const quickErrText = document.createElement("span");
    quickErrText.textContent = quickAddErrorMsg;
    quickErrBox.append(quickErrText);
    quickAddSection.append(quickErrBox);

    /* 3. 待办筛选工具条（一体化分段控件） */
    const toolbar = document.createElement("section");
    toolbar.className = "pt-5 pb-3 flex flex-wrap items-center justify-between gap-3";

    const listTitleWrap = document.createElement("div");
    listTitleWrap.className = "flex items-baseline gap-2";

    const listHeading = document.createElement("h3");
    listHeading.className = "type-body font-semibold m-0";
    listHeading.textContent = "待办事项";

    const taskCount = document.createElement("span");
    taskCount.className = "type-sm text-[#71717A] tabular-nums";
    taskCount.textContent = `${state.tasks.length} 条`;

    listTitleWrap.append(listHeading, taskCount);

    const fieldset = document.createElement("fieldset");
    fieldset.className = "segmented-control";
    const legend = document.createElement("legend");
    legend.className = "visually-hidden";
    legend.textContent = "按完成状态筛选待办";
    fieldset.append(legend);

    const filterOptions = [
      { value: "all", label: "全部" },
      { value: "todo", label: "待办" },
      { value: "done", label: "已完成" },
    ];

    for (const opt of filterOptions) {
      const wrap = document.createElement("div");
      wrap.className = "segmented-option";

      const radio = document.createElement("input");
      radio.type = "radio";
      radio.name = "task-status-filter";
      radio.id = `filter-${opt.value}`;
      radio.value = opt.value;
      radio.checked = state.taskFilter === opt.value;
      radio.addEventListener("change", () => {
        if (radio.checked) {
          onFilterChange(opt.value);
        }
      });

      const label = document.createElement("label");
      label.htmlFor = radio.id;
      label.textContent = opt.label;

      wrap.append(radio, label);
      fieldset.append(wrap);
    }

    toolbar.append(listTitleWrap, fieldset);

    /* 4. 待办列表容器 */
    const listSection = document.createElement("section");
    listSection.setAttribute("aria-label", "待办列表");

    if (state.loadingTasks) {
      renderTaskSkeleton(listSection);
    } else if (state.tasksError) {
      const errWrap = document.createElement("div");
      errWrap.className = "py-10 flex flex-col items-center text-center gap-3";
      const errP = document.createElement("p");
      errP.className = "type-sm text-[#C22E2E] m-0";
      errP.textContent = state.tasksError;
      const retryBtn = document.createElement("button");
      retryBtn.type = "button";
      retryBtn.className = "btn btn-secondary";
      retryBtn.textContent = "重试加载";
      retryBtn.addEventListener("click", onRetryTasks);
      errWrap.append(errP, retryBtn);
      listSection.append(errWrap);
    } else if (state.tasks.length === 0) {
      const emptyWrap = document.createElement("div");
      emptyWrap.className = "py-14 px-4 flex flex-col items-center text-center gap-2.5 border-t border-[#E2E8F0]";

      const emptyIcon = document.createElement("div");
      emptyIcon.className = "w-11 h-11 rounded-full bg-[#F5F7F9] text-[#71717A] flex items-center justify-center";
      emptyIcon.innerHTML = `<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9 11l3 3L22 4"/><path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"/></svg>`;

      const emptyTitle = document.createElement("p");
      emptyTitle.className = "type-body font-medium m-0";
      emptyTitle.textContent =
        state.taskFilter === "all"
          ? "当前成员暂无待办事项"
          : "当前筛选条件下没有匹配待办";

      const emptyDesc = document.createElement("p");
      emptyDesc.className = "type-sm text-[#71717A] m-0";
      emptyDesc.textContent =
        state.taskFilter === "all"
          ? "可以在上方快速录入条添加第一项任务。"
          : "切换到“全部”查看该成员的所有待办记录。";

      emptyWrap.append(emptyIcon, emptyTitle, emptyDesc);

      if (state.taskFilter !== "all") {
        const resetBtn = document.createElement("button");
        resetBtn.type = "button";
        resetBtn.className = "btn btn-secondary mt-1";
        resetBtn.textContent = "查看全部待办";
        resetBtn.addEventListener("click", () => onFilterChange("all"));
        emptyWrap.append(resetBtn);
      }

      listSection.append(emptyWrap);
    } else {
      const ul = document.createElement("ul");
      ul.className = "list-none m-0 p-0 border-t border-[#E2E8F0]";

      for (const task of state.tasks) {
        const li = document.createElement("li");
        li.className = "task-row";
        li.dataset.status = task.status;

        // 1. 完成状态复选框
        const cbLabel = document.createElement("label");
        cbLabel.className = "task-checkbox-wrap";

        const checkbox = document.createElement("input");
        checkbox.type = "checkbox";
        checkbox.className = "task-checkbox";
        checkbox.checked = task.status === "done";
        checkbox.setAttribute(
          "aria-label",
          task.status === "done"
            ? `将「${task.title}」标记为未完成`
            : `将「${task.title}」标记为已完成`
        );

        checkbox.addEventListener("change", async () => {
          const nextStatus = checkbox.checked ? "done" : "todo";
          checkbox.disabled = true;
          try {
            await onToggleTaskStatus(task, nextStatus);
          } catch {
            checkbox.checked = task.status === "done";
          } finally {
            checkbox.disabled = false;
          }
        });

        cbLabel.append(checkbox);

        // 2. 待办标题
        const titleSpan = document.createElement("span");
        titleSpan.className = "task-title";
        titleSpan.textContent = task.title;

        // 3. 优先级快捷切换
        const prioSelect = document.createElement("select");
        prioSelect.className = "priority-select";
        prioSelect.dataset.priority = task.priority;
        prioSelect.setAttribute("aria-label", `修改「${task.title}」优先级`);
        prioSelect.innerHTML = `
          <option value="high">高</option>
          <option value="medium">中</option>
          <option value="low">低</option>
        `;
        prioSelect.value = task.priority;
        prioSelect.addEventListener("change", async () => {
          const prevPriority = task.priority;
          const nextPriority = prioSelect.value;
          prioSelect.dataset.priority = nextPriority;
          prioSelect.disabled = true;
          try {
            await onChangeTaskPriority(task, nextPriority);
          } catch {
            prioSelect.value = prevPriority;
            prioSelect.dataset.priority = prevPriority;
          } finally {
            prioSelect.disabled = false;
          }
        });

        // 4. 创建时间
        const timeEl = document.createElement("time");
        timeEl.className = "task-meta-date type-sm text-[#71717A] tabular-nums whitespace-nowrap";
        timeEl.dateTime = task.created_at;
        timeEl.textContent = formatDateTime(task.created_at);

        // 5. 编辑与删除操作
        const actions = document.createElement("div");
        actions.className = "task-actions";

        const editBtn = document.createElement("button");
        editBtn.type = "button";
        editBtn.className = "btn btn-ghost btn-icon";
        editBtn.setAttribute("aria-label", `编辑待办「${task.title}」`);
        editBtn.innerHTML = `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 20h9"/><path d="M16.5 3.5a2.12 2.12 0 0 1 3 3L7 19l-4 1 1-4Z"/></svg>`;
        editBtn.addEventListener("click", () => onEditTask(task));

        const delBtn = document.createElement("button");
        delBtn.type = "button";
        delBtn.className = "btn btn-danger-ghost btn-icon";
        delBtn.setAttribute("aria-label", `删除待办「${task.title}」`);
        delBtn.innerHTML = `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 6h18"/><path d="M8 6V4h8v2"/><path d="M19 6l-1 14H6L5 6"/></svg>`;
        delBtn.addEventListener("click", async () => {
          delBtn.disabled = true;
          try {
            await onDeleteTask(task);
          } finally {
            delBtn.disabled = false;
          }
        });

        actions.append(editBtn, delBtn);
        li.append(cbLabel, titleSpan, prioSelect, timeEl, actions);
        ul.append(li);
      }

      listSection.append(ul);
    }

    container.append(header, quickAddSection, toolbar, listSection);
  }

  store.subscribe((state, changed) => {
    if (changed.includes("selectedUserId")) {
      quickAddErrorMsg = "";
      quickAddDraftTitle = "";
    }
    if (
      changed.some((k) =>
        [
          "selectedUser",
          "selectedUserId",
          "tasks",
          "taskFilter",
          "loadingUsers",
          "loadingTasks",
          "tasksError",
        ].includes(k)
      )
    ) {
      render(state);
    }
  });

  render(store.getState());
}
