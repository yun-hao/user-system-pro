/**
 * Global Toast Notification Manager
 * 遵循 Modern Web Guidance：使用 popover="manual"、显式关闭按钮、悬停/聚焦暂停计时、ariaNotify / aria-live 回退
 */

const supportsPopover =
  typeof HTMLElement !== "undefined" &&
  Object.hasOwn(HTMLElement.prototype, "popover");

const activeToasts = [];
let toastIdSeq = 0;

function announceToScreenReader(message) {
  if (typeof document.ariaNotify === "function") {
    try {
      document.ariaNotify(message);
      return;
    } catch {
      // fallback to live region
    }
  }
  const announcer = document.getElementById("sr-announcer");
  if (!announcer) return;
  announcer.textContent = "";
  requestAnimationFrame(() => {
    announcer.textContent = message;
  });
}

function hasOpenModalDialog() {
  return Boolean(document.querySelector("dialog:modal"));
}

function reflowToastStack() {
  let offsetTop = 16;
  for (const item of activeToasts) {
    if (supportsPopover) {
      item.el.style.setProperty("--toast-top", `${offsetTop}px`);
    }
    const height = item.el.offsetHeight || 52;
    offsetTop += height + 10;
  }
}

function dismissToast(entry) {
  const idx = activeToasts.indexOf(entry);
  if (idx === -1) return;

  clearTimeout(entry.timer);
  activeToasts.splice(idx, 1);

  const wasFocused = entry.el.contains(document.activeElement);

  if (supportsPopover && entry.el.matches(":popover-open")) {
    try {
      entry.el.hidePopover();
    } catch {
      // ignore
    }
  } else {
    entry.el.classList.remove("toast-fallback-open");
  }

  setTimeout(() => {
    entry.el.remove();
    reflowToastStack();
  }, 220);

  reflowToastStack();

  if (wasFocused) {
    const next = activeToasts[idx] || activeToasts[idx - 1];
    if (next) {
      next.closeBtn.focus();
    }
  }
}

export function showToast(message, { variant = "info", duration } = {}) {
  if (!message) return;

  // Modern Web Guidance：模态框打开期间不在背景触发 Toast，避免被 inert 遮挡遗漏
  if (hasOpenModalDialog() && variant !== "error") {
    return;
  }

  const region = document.getElementById("toast-region");
  if (!region) return;

  const id = `usp-toast-${++toastIdSeq}`;
  const el = document.createElement("div");
  el.id = id;
  el.className = "toast-item";
  el.dataset.variant = variant;

  if (supportsPopover) {
    el.setAttribute("popover", "manual");
  }

  const textSpan = document.createElement("span");
  textSpan.className = "leading-5 break-words flex-1";
  textSpan.textContent = message;

  const closeBtn = document.createElement("button");
  closeBtn.type = "button";
  closeBtn.className = "btn btn-ghost btn-icon shrink-0 -mr-1.5 -my-1.5";
  closeBtn.setAttribute("aria-label", "关闭通知");
  if (supportsPopover) {
    closeBtn.setAttribute("popovertarget", id);
    closeBtn.setAttribute("popovertargetaction", "hide");
  }
  closeBtn.innerHTML = `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M18 6 6 18M6 6l12 12"/></svg>`;

  el.append(textSpan, closeBtn);
  region.append(el);

  const timeoutMs = duration ?? (variant === "error" ? 5000 : 3500);
  const entry = {
    el,
    closeBtn,
    timer: null,
    remaining: timeoutMs,
    startedAt: Date.now(),
  };

  function startTimer() {
    clearTimeout(entry.timer);
    entry.startedAt = Date.now();
    entry.timer = setTimeout(() => {
      if (el.contains(document.activeElement)) {
        return;
      }
      dismissToast(entry);
    }, entry.remaining);
  }

  function pauseTimer() {
    clearTimeout(entry.timer);
    const elapsed = Date.now() - entry.startedAt;
    entry.remaining = Math.max(800, entry.remaining - elapsed);
  }

  closeBtn.addEventListener("click", () => dismissToast(entry));
  el.addEventListener("mouseenter", pauseTimer);
  el.addEventListener("mouseleave", startTimer);
  el.addEventListener("focusin", pauseTimer);
  el.addEventListener("focusout", () => {
    if (!el.contains(document.activeElement)) {
      startTimer();
    }
  });

  activeToasts.push(entry);

  if (supportsPopover) {
    try {
      el.showPopover();
    } catch {
      el.classList.add("toast-fallback-open");
    }
  } else {
    requestAnimationFrame(() => el.classList.add("toast-fallback-open"));
  }

  reflowToastStack();
  startTimer();
  announceToScreenReader(message);
}
