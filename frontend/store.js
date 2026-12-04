/**
 * User System Pro - Lightweight Client State Store
 */

const AI_OPEN_STORAGE_KEY = "usp_ai_sidebar_open";

function readInitialAiOpen() {
  try {
    const saved = localStorage.getItem(AI_OPEN_STORAGE_KEY);
    if (saved === "true") return true;
    if (saved === "false") return false;
  } catch {
    // 隐私模式等场景忽略 storage 读写异常
  }
  return typeof window !== "undefined" ? window.innerWidth >= 1200 : false;
}

const state = {
  users: [],
  selectedUserId: null,
  selectedUser: null,
  tasks: [],
  taskFilter: "all", // "all" | "todo" | "done"
  loadingUsers: false,
  loadingTasks: false,
  usersError: null,
  tasksError: null,
  aiOpen: readInitialAiOpen(),
};

const listeners = new Set();

function notify(changedKeys) {
  for (const listener of listeners) {
    listener(state, changedKeys);
  }
}

export const store = {
  getState() {
    return state;
  },

  subscribe(listener) {
    listeners.add(listener);
    return () => listeners.delete(listener);
  },

  setState(patch) {
    const changed = [];
    for (const [key, value] of Object.entries(patch)) {
      if (state[key] !== value) {
        state[key] = value;
        changed.push(key);
      }
    }
    if (changed.includes("aiOpen")) {
      try {
        localStorage.setItem(AI_OPEN_STORAGE_KEY, String(state.aiOpen));
      } catch {
        // ignore
      }
    }
    if (changed.length > 0) {
      notify(changed);
    }
  },
};
