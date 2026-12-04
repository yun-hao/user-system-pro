/**
 * User System Pro - Application Bootstrap & Cross-Module Orchestration
 */

import { taskApi, userApi } from "./api.js";
import { store } from "./store.js";
import { initAiSidebar } from "./ui/aiSidebar.js";
import {
  initAccessibleValidation,
  initDialogCloseButtons,
  initDialogLightDismissFallback,
  openCascadeDeleteModal,
  openTaskModal,
  openUserModal,
} from "./ui/modal.js";
import { initTaskBoard } from "./ui/taskBoard.js";
import { showToast } from "./ui/toast.js";
import { initUserPanel } from "./ui/userPanel.js";

let activeTasksController = null;
let usersOverlayOpen = false;
let aiOverlayOpen = false;

function syncDrawerBackdrop() {
  const backdrop = document.getElementById("drawer-backdrop");
  if (!backdrop) return;
  const visible = usersOverlayOpen || aiOverlayOpen;
  backdrop.dataset.visible = String(visible);
}

/**
 * 刷新当前选中用户的待办列表（携带当前 status 筛选），带 AbortController 防竞态
 */
export async function refreshCurrentUserTasks() {
  const { selectedUserId, taskFilter } = store.getState();
  if (!selectedUserId) {
    store.setState({ tasks: [], loadingTasks: false, tasksError: null });
    return;
  }

  activeTasksController?.abort();
  activeTasksController = new AbortController();
  const signal = activeTasksController.signal;

  store.setState({ loadingTasks: true, tasksError: null });

  try {
    const statusParam = taskFilter === "all" ? null : taskFilter;
    const tasks = await taskApi.listByUser(selectedUserId, statusParam, { signal });
    store.setState({ tasks, loadingTasks: false, tasksError: null });
  } catch (err) {
    if (err?.name === "AbortError") return;

    if (err?.status === 404) {
      showToast(err.message, { variant: "error" });
      await refreshUsersAndCurrentTasks();
      return;
    }

    store.setState({
      loadingTasks: false,
      tasksError: err?.message || "加载待办失败",
    });
    showToast(err?.message || "加载待办失败", { variant: "error" });
  }
}

/**
 * 选中指定用户：拉取用户详情并刷新待办列表
 */
async function selectUser(userId) {
  const existing = store.getState().users.find((u) => u.id === userId) || null;
  store.setState({
    selectedUserId: userId,
    selectedUser: existing,
    tasksError: null,
  });

  try {
    const detail = await userApi.get(userId);
    // 确认期间未切换其他用户
    if (store.getState().selectedUserId !== userId) return;
    store.setState({
      selectedUser: {
        id: detail.id,
        name: detail.name,
        age: detail.age,
        email: detail.email,
        phone: detail.phone,
      },
    });
    await refreshCurrentUserTasks();
  } catch (err) {
    if (err?.status === 404) {
      showToast(err.message, { variant: "error" });
      await refreshUsersAndCurrentTasks();
      return;
    }
    showToast(err?.message || "获取用户详情失败", { variant: "error" });
  }
}

/**
 * 刷新左侧用户列表，并自动维持或选择目标用户
 */
export async function refreshUsersAndCurrentTasks({ preferredUserId = null } = {}) {
  store.setState({ loadingUsers: true, usersError: null });

  try {
    const users = await userApi.list();
    const currentId = preferredUserId ?? store.getState().selectedUserId;
    const matched = users.find((u) => u.id === currentId) || users[0] || null;

    store.setState({
      users,
      loadingUsers: false,
      usersError: null,
      selectedUserId: matched ? matched.id : null,
      selectedUser: matched,
    });

    if (matched) {
      await refreshCurrentUserTasks();
    } else {
      store.setState({ tasks: [], loadingTasks: false, tasksError: null });
    }
  } catch (err) {
    store.setState({
      loadingUsers: false,
      usersError: err?.message || "加载用户列表失败",
    });
    showToast(err?.message || "加载用户列表失败", { variant: "error" });
  }
}

/* =========================================================================
 * 业务交互动作编排
 * ========================================================================= */

function handleCreateUser() {
  openUserModal({
    mode: "create",
    onSubmit: async (payload) => {
      const created = await userApi.create(payload);
      await refreshUsersAndCurrentTasks({ preferredUserId: created.id });
      showToast(`已创建用户「${created.name}」`, { variant: "success" });
    },
  });
}

function handleEditUser(user) {
  openUserModal({
    mode: "edit",
    user,
    onSubmit: async (payload) => {
      try {
        const updated = await userApi.update(user.id, payload);
        const nextUsers = store
          .getState()
          .users.map((u) => (u.id === updated.id ? updated : u));
        store.setState({
          users: nextUsers,
          selectedUser: updated,
        });
        showToast("用户信息已更新", { variant: "success" });
      } catch (err) {
        if (err?.status === 404) {
          showToast(err.message, { variant: "error" });
          await refreshUsersAndCurrentTasks();
          return;
        }
        throw err;
      }
    },
  });
}

async function handleDeleteUser(user) {
  let taskCount = store.getState().tasks.length;
  try {
    // 通过 GET /users/{id} 获取该用户全量待办数，确保级联删除提示准确
    const detail = await userApi.get(user.id);
    taskCount = Array.isArray(detail.tasks) ? detail.tasks.length : 0;
  } catch (err) {
    if (err?.status === 404) {
      showToast(err.message, { variant: "error" });
      await refreshUsersAndCurrentTasks();
      return;
    }
  }

  const confirmed = await openCascadeDeleteModal({ user, taskCount });
  if (!confirmed) return;

  try {
    await userApi.remove(user.id);
    showToast(`用户「${user.name}」及其待办已删除`, { variant: "success" });
    await refreshUsersAndCurrentTasks({ preferredUserId: null });
  } catch (err) {
    if (err?.status === 404) {
      showToast(err.message, { variant: "error" });
      await refreshUsersAndCurrentTasks();
      return;
    }
    showToast(err?.message || "删除用户失败", { variant: "error" });
  }
}

async function handleQuickAddTask(payload) {
  const userId = store.getState().selectedUserId;
  if (!userId) return;

  try {
    await taskApi.create(userId, payload);
    const { taskFilter } = store.getState();
    await refreshCurrentUserTasks();
    if (taskFilter === "done") {
      showToast("已添加新待办，可在“全部”或“待办”视图查看", { variant: "success" });
    } else {
      showToast("待办已添加", { variant: "success" });
    }
  } catch (err) {
    if (err?.status === 404) {
      showToast(err.message, { variant: "error" });
      await refreshUsersAndCurrentTasks();
      return;
    }
    throw err;
  }
}

async function handleToggleTaskStatus(task, nextStatus) {
  try {
    await taskApi.update(task.id, { status: nextStatus });
    await refreshCurrentUserTasks();
    showToast(nextStatus === "done" ? "已标记为完成" : "已恢复为待办", {
      variant: "success",
    });
  } catch (err) {
    if (err?.status === 404) {
      showToast(err.message, { variant: "error" });
      await refreshCurrentUserTasks();
      return;
    }
    showToast(err?.message || "更新状态失败", { variant: "error" });
    throw err;
  }
}

async function handleChangeTaskPriority(task, nextPriority) {
  try {
    await taskApi.update(task.id, { priority: nextPriority });
    await refreshCurrentUserTasks();
    showToast("优先级已更新", { variant: "success" });
  } catch (err) {
    if (err?.status === 404) {
      showToast(err.message, { variant: "error" });
      await refreshCurrentUserTasks();
      return;
    }
    showToast(err?.message || "修改优先级失败", { variant: "error" });
    throw err;
  }
}

async function handleEditTask(task) {
  let latestTask = task;
  try {
    latestTask = await taskApi.get(task.id);
  } catch (err) {
    if (err?.status === 404) {
      showToast(err.message, { variant: "error" });
      await refreshCurrentUserTasks();
      return;
    }
  }

  openTaskModal({
    task: latestTask,
    onSubmit: async (payload) => {
      try {
        await taskApi.update(latestTask.id, payload);
        await refreshCurrentUserTasks();
        showToast("待办已更新", { variant: "success" });
      } catch (err) {
        if (err?.status === 404) {
          showToast(err.message, { variant: "error" });
          await refreshCurrentUserTasks();
          return;
        }
        throw err;
      }
    },
  });
}

async function handleDeleteTask(task) {
  try {
    await taskApi.remove(task.id);
    await refreshCurrentUserTasks();
    showToast("待办已删除", { variant: "success" });
  } catch (err) {
    if (err?.status === 404) {
      showToast(err.message, { variant: "error" });
      await refreshCurrentUserTasks();
      return;
    }
    showToast(err?.message || "删除待办失败", { variant: "error" });
  }
}

/* =========================================================================
 * 启动初始化
 * ========================================================================= */

function bootstrap() {
  initAccessibleValidation(document);
  initDialogLightDismissFallback();
  initDialogCloseButtons();

  const userPanel = initUserPanel({
    onSelectUser: (userId) => selectUser(userId),
    onCreateUser: handleCreateUser,
    onRetryUsers: () => refreshUsersAndCurrentTasks(),
    onMobileDrawerChange: (open) => {
      usersOverlayOpen = open;
      syncDrawerBackdrop();
    },
  });

  initTaskBoard({
    onCreateUser: handleCreateUser,
    onEditUser: handleEditUser,
    onDeleteUser: handleDeleteUser,
    onFilterChange: (nextFilter) => {
      store.setState({ taskFilter: nextFilter });
      refreshCurrentUserTasks();
    },
    onQuickAddTask: handleQuickAddTask,
    onToggleTaskStatus: handleToggleTaskStatus,
    onChangeTaskPriority: handleChangeTaskPriority,
    onEditTask: handleEditTask,
    onDeleteTask: handleDeleteTask,
    onRetryTasks: () => refreshCurrentUserTasks(),
  });

  const aiSidebar = initAiSidebar({
    getContext: () => {
      const s = store.getState();
      return {
        userId: s.selectedUserId,
        userName: s.selectedUser?.name,
        currentFilter: s.taskFilter,
      };
    },
    onTasksMutated: async (action) => {
      await refreshCurrentUserTasks();
      if (action?.summary) {
        showToast(action.summary, { variant: "success" });
      }
    },
    onUsersMutated: async () => {
      await refreshUsersAndCurrentTasks();
    },
    onOverlayChange: (open) => {
      aiOverlayOpen = open;
      syncDrawerBackdrop();
    },
  });

  // 遮罩点击与 Esc 关闭移动端/平板浮层抽屉
  const backdrop = document.getElementById("drawer-backdrop");
  backdrop?.addEventListener("click", () => {
    userPanel.closeMobileDrawer();
    aiSidebar.closeOverlayIfSmallViewport();
  });

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && !document.querySelector("dialog:modal")) {
      if (userPanel.isMobileDrawerOpen()) {
        userPanel.closeMobileDrawer();
      }
      aiSidebar.closeOverlayIfSmallViewport();
    }
  });

  // 首次加载用户列表与默认选中用户的待办
  refreshUsersAndCurrentTasks();
}

bootstrap();
