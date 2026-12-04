/**
 * Left User Management Panel (List, Selection, Skeleton, Empty State, Mobile Drawer)
 */

import { store } from "../store.js";

function renderUserSkeleton(container) {
  container.innerHTML = "";
  const wrap = document.createElement("div");
  wrap.className = "flex flex-col gap-2 pt-1";
  wrap.setAttribute("aria-busy", "true");
  wrap.setAttribute("aria-label", "正在加载用户列表");

  for (let i = 0; i < 4; i++) {
    const row = document.createElement("div");
    row.className = "px-4 py-3 flex flex-col gap-2";
    row.innerHTML = `
      <div class="skeleton h-4 w-28"></div>
      <div class="skeleton h-3.5 w-44"></div>
    `;
    wrap.append(row);
  }
  container.append(wrap);
}

function renderUsersError(container, message, onRetry) {
  container.innerHTML = "";
  const box = document.createElement("div");
  box.className = "px-4 py-8 flex flex-col items-center text-center gap-3";

  const icon = document.createElement("div");
  icon.className = "w-10 h-10 rounded-full bg-[#FDF2F2] text-[#C22E2E] flex items-center justify-center";
  icon.innerHTML = `<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 8v5M12 16.5h.01"/></svg>`;

  const msg = document.createElement("p");
  msg.className = "type-sm text-[#52525B] m-0";
  msg.textContent = message;

  const retryBtn = document.createElement("button");
  retryBtn.type = "button";
  retryBtn.className = "btn btn-secondary";
  retryBtn.textContent = "重新加载";
  retryBtn.addEventListener("click", onRetry);

  box.append(icon, msg, retryBtn);
  container.append(box);
}

function renderUsersEmpty(container, onCreateUser) {
  container.innerHTML = "";
  const box = document.createElement("div");
  box.className = "px-4 py-10 flex flex-col items-center text-center gap-3";

  const icon = document.createElement("div");
  icon.className = "w-11 h-11 rounded-full bg-[#EDF1F5] text-[#52525B] flex items-center justify-center";
  icon.innerHTML = `<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M19 8v6M22 11h-6"/></svg>`;

  const title = document.createElement("p");
  title.className = "type-body font-medium m-0";
  title.textContent = "还没有成员记录";

  const desc = document.createElement("p");
  desc.className = "type-sm text-[#71717A] m-0";
  desc.textContent = "先新建一位用户，再管理其名下待办事项。";

  const btn = document.createElement("button");
  btn.type = "button";
  btn.className = "btn btn-primary mt-1";
  btn.textContent = "新建第一位用户";
  btn.addEventListener("click", onCreateUser);

  box.append(icon, title, desc, btn);
  container.append(box);
}

export function initUserPanel({ onSelectUser, onCreateUser, onRetryUsers, onMobileDrawerChange }) {
  const listContainer = document.getElementById("user-list-container");
  const countEl = document.getElementById("user-count");
  const newUserBtn = document.getElementById("btn-new-user");
  const mobileOpenBtn = document.getElementById("btn-mobile-users");
  const mobileCloseBtn = document.getElementById("btn-close-mobile-users");
  const panelEl = document.getElementById("user-panel");

  let mobileDrawerOpen = false;

  function setMobileDrawerOpen(open) {
    mobileDrawerOpen = Boolean(open);
    panelEl.dataset.mobileOpen = String(mobileDrawerOpen);
    mobileOpenBtn?.setAttribute("aria-expanded", String(mobileDrawerOpen));
    onMobileDrawerChange?.(mobileDrawerOpen);
  }

  newUserBtn.addEventListener("click", () => {
    setMobileDrawerOpen(false);
    onCreateUser();
  });

  mobileOpenBtn?.addEventListener("click", () => {
    setMobileDrawerOpen(!mobileDrawerOpen);
  });

  mobileCloseBtn?.addEventListener("click", () => {
    setMobileDrawerOpen(false);
  });

  function render(state) {
    countEl.textContent = String(state.users.length);

    if (state.loadingUsers && state.users.length === 0) {
      renderUserSkeleton(listContainer);
      return;
    }

    if (state.usersError && state.users.length === 0) {
      renderUsersError(listContainer, state.usersError, onRetryUsers);
      return;
    }

    if (state.users.length === 0) {
      renderUsersEmpty(listContainer, onCreateUser);
      return;
    }

    listContainer.innerHTML = "";
    const list = document.createElement("ul");
    list.className = "list-none m-0 p-0 flex flex-col gap-1";

    for (const user of state.users) {
      const li = document.createElement("li");
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "user-item";
      if (user.id === state.selectedUserId) {
        btn.setAttribute("aria-current", "true");
      }

      const topRow = document.createElement("div");
      topRow.className = "w-full flex items-baseline justify-between gap-2";

      const nameSpan = document.createElement("span");
      nameSpan.className = "type-body font-medium truncate";
      nameSpan.textContent = user.name;

      const idSpan = document.createElement("span");
      idSpan.className = "type-sm text-[#71717A] tabular-nums shrink-0";
      idSpan.textContent = `#${user.id}`;

      topRow.append(nameSpan, idSpan);

      const metaSpan = document.createElement("span");
      metaSpan.className = "type-sm text-[#71717A] truncate w-full tabular-nums";
      const summaryParts = [];
      if (user.email) summaryParts.push(user.email);
      else if (user.phone) summaryParts.push(user.phone);
      else if (user.age !== null && user.age !== undefined) summaryParts.push(`${user.age} 岁`);
      else summaryParts.push("未填写联系方式");
      metaSpan.textContent = summaryParts.join(" · ");

      btn.append(topRow, metaSpan);
      btn.addEventListener("click", () => {
        setMobileDrawerOpen(false);
        onSelectUser(user.id);
      });

      li.append(btn);
      list.append(li);
    }

    listContainer.append(list);
  }

  store.subscribe((state, changed) => {
    if (
      changed.some((k) =>
        ["users", "selectedUserId", "loadingUsers", "usersError"].includes(k)
      )
    ) {
      render(state);
    }
  });

  render(store.getState());

  return {
    closeMobileDrawer: () => setMobileDrawerOpen(false),
    isMobileDrawerOpen: () => mobileDrawerOpen,
  };
}
