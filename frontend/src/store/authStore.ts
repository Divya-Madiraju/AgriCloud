import { create } from "zustand";
import type { TokenPair, User } from "../types/agricloud";

export type AuthRedirectReason = "logout" | "expired" | null;

interface AuthState {
  user: User | null;
  tokens: TokenPair | null;
  darkMode: boolean;
  redirectToLogin: boolean;
  redirectReason: AuthRedirectReason;
  setAuth: (user: User, tokens: TokenPair) => void;
  updateTokens: (tokens: TokenPair) => void;
  logout: (reason?: AuthRedirectReason) => void;
  clearRedirect: () => void;
  toggleDarkMode: () => void;
}

const STORAGE_KEY = "agricloud_auth_v1";

function loadInitial(): { user: User | null; tokens: TokenPair | null } {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return { user: null, tokens: null };
    return JSON.parse(raw);
  } catch {
    return { user: null, tokens: null };
  }
}

const init = loadInitial();

export const useAuthStore = create<AuthState>((set, get) => ({
  user: init.user,
  tokens: init.tokens,
  darkMode: false,
  redirectToLogin: false,
  redirectReason: null,
  setAuth: (user, tokens) => {
    localStorage.setItem(STORAGE_KEY, JSON.stringify({ user, tokens }));
    set({ user, tokens, redirectToLogin: false, redirectReason: null });
  },
  updateTokens: (tokens) => {
    const user = get().user;
    if (user) {
      localStorage.setItem(STORAGE_KEY, JSON.stringify({ user, tokens }));
    }
    set({ tokens });
  },
  logout: (reason = null) => {
    localStorage.removeItem(STORAGE_KEY);
    set({
      user: null,
      tokens: null,
      redirectToLogin: reason !== null,
      redirectReason: reason,
    });
  },
  clearRedirect: () => set({ redirectToLogin: false, redirectReason: null }),
  toggleDarkMode: () =>
    set((state) => {
      const next = !state.darkMode;
      if (typeof document !== "undefined") {
        document.documentElement.classList.toggle("dark", next);
      }
      return { darkMode: next };
    }),
}));
