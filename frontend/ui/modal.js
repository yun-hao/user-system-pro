/**
 * Native <dialog> Modal Controller & Accessible :user-invalid Sync
 * 遵循 Modern Web Guidance：showModal()、returnValue 清理、closedby 回退、aria-invalid 同步
 */

function linkError(el, shown) {
  const errorId = el.dataset.error;
  if (!errorId) return;
  const ids = (el.getAttribute("aria-describedby") || "")
    .split(/\s+/)
    .filter((id) => id && id !== errorId);
  if (shown) ids.push(errorId);
  if (ids.length) {
    el.setAttribute("aria-describedby", ids.join(" "));
  } else {
    el.removeAttribute("aria-describedby");
  }
}

function setFieldServerError(el, message) {
  const errorEl = el.dataset.error ? document.getElementById(el.dataset.error) : null;
  if (message) {
    el.dataset.serverInvalid = "true";
    el.setAttribute("aria-invalid", "true");
    linkError(el, true);
    const textEl = errorEl?.querySelector("[data-error-text]");
    if (textEl) textEl.textContent = message;
  } else {
    delete el.dataset.serverInvalid;
  }
}

function clearFormErrors(form, bannerEl) {
  if (bannerEl) {
    bannerEl.hidden = true;
  }
  for (const field of form.querySelectorAll("input, select, textarea")) {
    delete field.dataset.serverInvalid;
    field.classList.remove("user-invalid-fallback");
    field.setAttribute("aria-invalid", "false");
    linkError(field, false);
  }
}

/**
 * 同步 :user-invalid 与 aria-invalid / aria-describedby（含无 :user-invalid 浏览器回退）
 */
export function initAccessibleValidation(root = document) {
  const supportsUserInvalid = CSS.supports("selector(:user-invalid)");
  const dirty = new WeakSet();

  const syncAria = (el) => {
    if (!el?.matches?.("input, select, textarea")) return;
    if (el.dataset.serverInvalid === "true") return;

    let isInvalid = false;
    if (supportsUserInvalid) {
      isInvalid = el.matches(":user-invalid");
    } else if (dirty.has(el)) {
      isInvalid = !el.validity.valid;
      el.classList.toggle("user-invalid-fallback", isInvalid);
    }

    el.setAttribute("aria-invalid", isInvalid ? "true" : "false");
    linkError(el, isInvalid);
  };

  root.querySelectorAll("input, select, textarea").forEach((el) => {
    el.setAttribute("aria-invalid", "false");
  });

  root.addEventListener(
    "blur",
    (e) => {
      if (e.target?.matches?.("input, select, textarea")) {
        dirty.add(e.target);
        syncAria(e.target);
      }
    },
    true
  );

  root.addEventListener("input", (e) => {
    const target = e.target;
    if (!target?.matches?.("input, select, textarea")) return;
    if (target.dataset.serverInvalid === "true") {
      delete target.dataset.serverInvalid;
    }
    syncAria(target);
  });

  root.addEventListener(
    "invalid",
    (e) => {
      dirty.add(e.target);
      syncAria(e.target);
    },
    true
  );

  root.addEventListener(
    "reset",
    (e) => {
      setTimeout(() => {
        for (const el of e.target.elements || []) {
          dirty.delete(el);
          delete el.dataset.serverInvalid;
          el.classList.remove("user-invalid-fallback");
          if (el.matches?.("input, select, textarea")) {
            el.setAttribute("aria-invalid", "false");
            linkError(el, false);
          }
        }
      });
    },
    true
  );
}

/**
 * 为不支持 closedby="any" 的浏览器补充安全的点外关闭（pointerdown + pointerup）
 */
export function initDialogLightDismissFallback() {
  if ("closedBy" in HTMLDialogElement.prototype) return;

  const isOutside = (e, dialog) => {
    const r = dialog.getBoundingClientRect();
    return (
      e.clientX < r.left ||
      e.clientX > r.right ||
      e.clientY < r.top ||
      e.clientY > r.bottom
    );
  };

  for (const dialog of document.querySelectorAll('dialog[closedby="any"]')) {
    let pressedOutside = false;
    dialog.addEventListener("pointerdown", (e) => {
      pressedOutside = isOutside(e, dialog);
    });
    dialog.addEventListener("pointerup", (e) => {
      if (pressedOutside && isOutside(e, dialog)) {
        dialog.close("cancel");
      }
      pressedOutside = false;
    });
  }
}

/**
 * 绑定所有 dialog 内的关闭按钮
 */
export function initDialogCloseButtons() {
  document.querySelectorAll("[data-dialog-close]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const dialog = btn.closest("dialog");
      if (dialog?.open) {
        dialog.close("cancel");
      }
    });
  });
}

function showServerErrorsOnForm(form, bannerEl, bannerTextEl, err) {
  const fieldErrors = err?.fieldErrors || {};
  let firstInvalid = null;

  for (const [fieldName, msg] of Object.entries(fieldErrors)) {
    const input = form.elements.namedItem(fieldName);
    if (input instanceof HTMLElement) {
      setFieldServerError(input, msg);
      if (!firstInvalid) firstInvalid = input;
    }
  }

  if (bannerEl && bannerTextEl) {
    bannerTextEl.textContent = err?.message || "操作失败，请检查输入";
    bannerEl.hidden = false;
  }

  if (firstInvalid) {
    firstInvalid.focus();
  }
}

/**
 * 打开新建 / 编辑用户弹窗
 */
export function openUserModal({ mode = "create", user = null, onSubmit }) {
  const dialog = document.getElementById("user-dialog");
  const titleEl = document.getElementById("user-dialog-title");
  const form = document.getElementById("user-form");
  const submitBtn = document.getElementById("user-form-submit");
  const bannerEl = document.getElementById("user-form-error");
  const bannerTextEl = document.getElementById("user-form-error-text");

  form.reset();
  clearFormErrors(form, bannerEl);

  const isEdit = mode === "edit" && user;
  titleEl.textContent = isEdit ? `编辑用户 · #${user.id}` : "新建用户";
  submitBtn.textContent = isEdit ? "保存修改" : "创建用户";

  const nameInput = form.elements.namedItem("name");
  const ageInput = form.elements.namedItem("age");
  const emailInput = form.elements.namedItem("email");
  const phoneInput = form.elements.namedItem("phone");

  if (isEdit) {
    nameInput.value = user.name ?? "";
    ageInput.value = user.age ?? "";
    emailInput.value = user.email ?? "";
    phoneInput.value = user.phone ?? "";
  }

  const handleSubmit = async (e) => {
    e.preventDefault();
    clearFormErrors(form, bannerEl);

    const rawAge = ageInput.value.trim();
    const payload = {
      name: nameInput.value,
      age: rawAge === "" ? undefined : Number(rawAge),
      email: emailInput.value.trim() || undefined,
      phone: phoneInput.value.trim() || undefined,
    };

    // 编辑模式下，若可选字段与原值一致则不重复提交
    if (isEdit) {
      if (payload.age === user.age) delete payload.age;
      if (payload.email === user.email) delete payload.email;
      if (payload.phone === user.phone) delete payload.phone;
    }

    submitBtn.disabled = true;
    try {
      await onSubmit(payload);
      dialog.close("saved");
    } catch (err) {
      showServerErrorsOnForm(form, bannerEl, bannerTextEl, err);
    } finally {
      submitBtn.disabled = false;
    }
  };

  const cleanup = () => {
    form.removeEventListener("submit", handleSubmit);
    dialog.returnValue = "";
  };

  form.addEventListener("submit", handleSubmit);
  dialog.addEventListener("close", cleanup, { once: true });
  dialog.showModal();
  nameInput.focus();
}

/**
 * 打开编辑待办弹窗
 */
export function openTaskModal({ task, onSubmit }) {
  const dialog = document.getElementById("task-dialog");
  const titleEl = document.getElementById("task-dialog-title");
  const form = document.getElementById("task-form");
  const submitBtn = document.getElementById("task-form-submit");
  const bannerEl = document.getElementById("task-form-error");
  const bannerTextEl = document.getElementById("task-form-error-text");

  form.reset();
  clearFormErrors(form, bannerEl);

  titleEl.textContent = `编辑待办 · #${task.id}`;
  const titleInput = form.elements.namedItem("title");
  const statusSelect = form.elements.namedItem("status");
  const prioritySelect = form.elements.namedItem("priority");

  titleInput.value = task.title ?? "";
  statusSelect.value = task.status ?? "todo";
  prioritySelect.value = task.priority ?? "medium";

  const handleSubmit = async (e) => {
    e.preventDefault();
    clearFormErrors(form, bannerEl);

    const payload = {
      title: titleInput.value,
      status: statusSelect.value,
      priority: prioritySelect.value,
    };

    submitBtn.disabled = true;
    try {
      await onSubmit(payload);
      dialog.close("saved");
    } catch (err) {
      showServerErrorsOnForm(form, bannerEl, bannerTextEl, err);
    } finally {
      submitBtn.disabled = false;
    }
  };

  const cleanup = () => {
    form.removeEventListener("submit", handleSubmit);
    dialog.returnValue = "";
  };

  form.addEventListener("submit", handleSubmit);
  dialog.addEventListener("close", cleanup, { once: true });
  dialog.showModal();
  titleInput.focus();
}

/**
 * 打开用户级联删除二次确认弹窗（安全焦点默认在“取消”）
 */
export function openCascadeDeleteModal({ user, taskCount }) {
  const dialog = document.getElementById("confirm-delete-dialog");
  const titleEl = document.getElementById("confirm-delete-title");
  const descEl = document.getElementById("confirm-delete-desc");

  titleEl.textContent = `删除用户「${user.name}」？`;
  descEl.textContent = `删除用户「${user.name}」（ID #${user.id}）将同时永久级联删除其名下全部 ${taskCount} 条待办事项，此操作不可撤销。`;

  return new Promise((resolve) => {
    dialog.addEventListener(
      "close",
      () => {
        const confirmed = dialog.returnValue === "confirm";
        dialog.returnValue = "";
        resolve(confirmed);
      },
      { once: true }
    );
    dialog.showModal();
  });
}
