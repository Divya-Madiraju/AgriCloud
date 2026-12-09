import React, { useEffect, useState } from "react";
import { z } from "zod";
import { apiFetch } from "../api/client";
import { useAuthStore } from "../store/authStore";
import type { TokenPair, User, UserRole } from "../types/agricloud";

const registerSchema = z.object({
  email: z.string().email("Valid email required"),
  password: z.string().min(8, "Password must be at least 8 characters"),
  full_name: z.string().min(2, "Full name required"),
  tenant_name: z.string().min(2, "Organization name required"),
  role_name: z.enum(["farmer", "agronomist", "supplier", "business", "analyst"]),
  region: z.string().min(2),
});

interface AuthPanelProps {
  onBack?: () => void;
  initialMode?: "login" | "register";
}

export const AuthPanel: React.FC<AuthPanelProps> = ({ onBack, initialMode = "register" }) => {
  const setAuth = useAuthStore((s) => s.setAuth);
  const redirectReason = useAuthStore((s) => s.redirectReason);
  const [mode, setMode] = useState<"login" | "register">(initialMode);

  useEffect(() => {
    setMode(initialMode);
  }, [initialMode]);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [tenantName, setTenantName] = useState("GreenValley Cooperative");
  const [roleName, setRoleName] = useState<UserRole>("farmer");
  const [region, setRegion] = useState("South Asia");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      if (mode === "register") {
        const parsed = registerSchema.parse({
          email,
          password,
          full_name: fullName,
          tenant_name: tenantName,
          role_name: roleName,
          region,
        });
        const res = await apiFetch<{ user: User; tokens: TokenPair }>("/auth/register", {
          method: "POST",
          body: JSON.stringify(parsed),
        });
        setAuth(res.user, res.tokens);
      } else {
        const res = await apiFetch<{ user: User; tokens: TokenPair }>("/auth/login", {
          method: "POST",
          body: JSON.stringify({ email, password }),
        });
        setAuth(res.user, res.tokens);
      }
    } catch (err) {
      if (err instanceof z.ZodError) {
        setError(err.errors[0]?.message || "Validation error");
      } else if (err instanceof Error) {
        setError(err.message);
      } else {
        setError("Authentication failed");
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-slate-100 dark:bg-slate-950 p-4">
      <div className="w-full max-w-md bg-white dark:bg-slate-900 rounded-2xl shadow-xl border border-slate-200 dark:border-slate-800 p-8">
        <div className="flex items-center justify-between mb-6">
          <h2 className="text-2xl font-bold text-slate-900 dark:text-white">
            {mode === "register" ? "Create AgriCloud Workspace" : "Sign In to AgriCloud"}
          </h2>
          {onBack && (
            <button onClick={onBack} className="text-xs text-slate-500 hover:text-emerald-600">
              Back
            </button>
          )}
        </div>

        <div className="flex gap-2 mb-6 bg-slate-100 dark:bg-slate-800 p-1 rounded-lg">
          <button
            type="button"
            onClick={() => setMode("register")}
            className={`flex-1 py-2 text-sm font-medium rounded-md transition ${
              mode === "register" ? "bg-white dark:bg-slate-700 shadow text-emerald-700 dark:text-emerald-300" : "text-slate-600 dark:text-slate-400"
            }`}
          >
            Register
          </button>
          <button
            type="button"
            onClick={() => setMode("login")}
            className={`flex-1 py-2 text-sm font-medium rounded-md transition ${
              mode === "login" ? "bg-white dark:bg-slate-700 shadow text-emerald-700 dark:text-emerald-300" : "text-slate-600 dark:text-slate-400"
            }`}
          >
            Sign In
          </button>
        </div>

        {redirectReason === "expired" && !error && (
          <div role="status" className="mb-4 p-3 rounded-lg bg-amber-50 dark:bg-amber-950/60 border border-amber-200 dark:border-amber-800 text-amber-800 dark:text-amber-300 text-sm">
            Your session expired. Please sign in again.
          </div>
        )}

        {error && (
          <div role="alert" className="mb-4 p-3 rounded-lg bg-red-50 dark:bg-red-950/60 border border-red-200 dark:border-red-800 text-red-700 dark:text-red-300 text-sm">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          {mode === "register" && (
            <>
              <div>
                <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">Full Name</label>
                <input
                  required
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  placeholder="Aarav Patel"
                  className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">Organization / Tenant</label>
                <input
                  required
                  value={tenantName}
                  onChange={(e) => setTenantName(e.target.value)}
                  className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm"
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">Role</label>
                  <select
                    value={roleName}
                    onChange={(e) => setRoleName(e.target.value as UserRole)}
                    className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm"
                  >
                    <option value="farmer">Farmer</option>
                    <option value="agronomist">Agronomist</option>
                    <option value="supplier">Supplier</option>
                    <option value="business">Business</option>
                    <option value="analyst">Data Analyst</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">Region</label>
                  <input
                    value={region}
                    onChange={(e) => setRegion(e.target.value)}
                    className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm"
                  />
                </div>
              </div>
            </>
          )}

          <div>
            <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">Email</label>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="farmer@agricloud.io"
              className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">Password</label>
            <input
              type="password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Min 8 characters"
              className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm"
            />
          </div>

          <button
            type="submit"
            disabled={loading}
            className="w-full py-2.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 disabled:opacity-60 text-white font-semibold text-sm transition"
          >
            {loading ? "Processing..." : mode === "register" ? "Create Account & Enter Cloud" : "Sign In"}
          </button>
        </form>
      </div>
    </div>
  );
};
