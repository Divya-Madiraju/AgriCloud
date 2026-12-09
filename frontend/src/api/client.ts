import { useAuthStore } from "../store/authStore";
import type { TokenPair } from "../types/agricloud";

const API_BASE = "/api/v1";

const AUTH_NO_REFRESH_PREFIXES = ["/auth/login", "/auth/register", "/auth/refresh", "/auth/logout"];

let inflightRefresh: Promise<TokenPair | null> | null = null;

async function refreshAccessTokenSingleFlight(): Promise<TokenPair | null> {
  if (inflightRefresh) {
    return inflightRefresh;
  }

  inflightRefresh = (async () => {
    const refreshToken = useAuthStore.getState().tokens?.refresh_token;
    if (!refreshToken) {
      return null;
    }
    try {
      const res = await fetch(`${API_BASE}/auth/refresh`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refresh_token: refreshToken }),
      });
      if (!res.ok) {
        return null;
      }
      const nextTokens = (await res.json()) as TokenPair;
      if (!nextTokens?.access_token) {
        return null;
      }
      useAuthStore.getState().updateTokens(nextTokens);
      return nextTokens;
    } catch {
      return null;
    } finally {
      inflightRefresh = null;
    }
  })();

  return inflightRefresh;
}

export async function logoutSession(): Promise<void> {
  const tokens = useAuthStore.getState().tokens;
  try {
    if (tokens?.access_token && tokens?.refresh_token) {
      await fetch(`${API_BASE}/auth/logout`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${tokens.access_token}`,
        },
        body: JSON.stringify({ refresh_token: tokens.refresh_token }),
      });
    }
  } catch {
    // Always clear client session even if server logout network call fails
  } finally {
    useAuthStore.getState().logout("logout");
  }
}

export async function apiFetch<T>(path: string, options: RequestInit = {}, hasRetried = false): Promise<T> {
  const token = useAuthStore.getState().tokens?.access_token;
  const headers = new Headers(options.headers || {});
  if (!(options.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  const canRefresh = !hasRetried && !AUTH_NO_REFRESH_PREFIXES.some((prefix) => path.startsWith(prefix));
  if (res.status === 401 && canRefresh && useAuthStore.getState().tokens?.refresh_token) {
    const refreshed = await refreshAccessTokenSingleFlight();
    if (refreshed?.access_token) {
      return apiFetch<T>(path, options, true);
    }
    useAuthStore.getState().logout("expired");
    throw new Error("Session expired. Please sign in again.");
  }

  if (res.status === 401 && hasRetried) {
    useAuthStore.getState().logout("expired");
  }

  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const errBody = await res.json();
      detail = errBody.detail || detail;
    } catch {
      // keep status text
    }
    throw new Error(detail);
  }
  return (await res.json()) as T;
}
