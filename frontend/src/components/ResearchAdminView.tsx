import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { FlaskConical, FileText, ShieldAlert, Database } from "lucide-react";
import { apiFetch } from "../api/client";
import { useAuthStore } from "../store/authStore";

export const ResearchAdminView: React.FC = () => {
  const qc = useQueryClient();
  const role = useAuthStore((s) => s.user?.role_name);

  const [expTitle, setExpTitle] = useState("Sub-surface Drip Nitrogen Trial");
  const [expHyp, setExpHyp] = useState("Fertigation reduces N runoff by 28% while holding yield constant.");
  const [expCrop, setExpCrop] = useState("maize");
  const [reportText, setReportText] = useState<string | null>(null);
  const [profileJson, setProfileJson] = useState<string | null>(null);

  const expQ = useQuery({
    queryKey: ["experiments"],
    queryFn: () => apiFetch<Array<{ id: string; title: string; hypothesis: string; crop_name: string; status: string }>>("/research/experiments"),
  });
  const catalogQ = useQuery({
    queryKey: ["data-catalog"],
    queryFn: () => apiFetch<{ datasets: Array<{ id: string; name: string; row_count: number; quality_score: number }>; airflow_dags: Array<{ dag_id: string; schedule: string }> }>("/data-engineering/catalog"),
  });
  const adminQ = useQuery({
    queryKey: ["admin-overview"],
    enabled: role === "admin",
    queryFn: () => apiFetch<{ user_count: number; users: Array<{ id: string; email: string; role_name: string }> }>("/admin/overview"),
  });
  const usageQ = useQuery({
    queryKey: ["admin-usage"],
    enabled: ["admin", "business", "analyst"].includes(role || ""),
    queryFn: () =>
      apiFetch<{
        organization_name: string;
        plan_tier: string;
        quotas: Record<string, { used: number; limit: number; pct: number }>;
      }>("/admin/subscription-usage"),
  });
  const matrixQ = useQuery({
    queryKey: ["admin-matrix"],
    enabled: role === "admin",
    queryFn: () => apiFetch<Array<{ role: string; permissions: string[] }>>("/admin/permissions-matrix"),
  });

  const createExp = useMutation({
    mutationFn: () =>
      apiFetch("/research/experiments", {
        method: "POST",
        body: JSON.stringify({ title: expTitle, hypothesis: expHyp, crop_name: expCrop }),
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["experiments"] }),
  });

  const genReport = useMutation({
    mutationFn: async () => {
      const rep = await apiFetch<{ id: string }>("/reports/generate", { method: "POST" });
      const token = useAuthStore.getState().tokens?.access_token;
      const res = await fetch(`/api/v1/reports/${rep.id}/export?fmt=markdown`, {
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      });
      return res.text();
    },
    onSuccess: (md) => setReportText(md),
  });

  const runProfiler = useMutation({
    mutationFn: () =>
      apiFetch<Record<string, unknown>>("/data-engineering/profile", {
        method: "POST",
        body: JSON.stringify([
          { nitrogen_n: 82, ph: 6.4, moisture: 28 },
          { nitrogen_n: 96, ph: 6.7, moisture: 31 },
          { nitrogen_n: 74, ph: 6.2, moisture: 25 },
        ]),
      }),
    onSuccess: (res) => setProfileJson(JSON.stringify(res, null, 2)),
  });

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
          <h3 className="font-semibold flex items-center gap-2 mb-3"><FlaskConical className="w-4 h-4 text-indigo-500" /> Research Trial Workspace</h3>
          <div className="space-y-2 mb-3">
            <input value={expTitle} onChange={(e) => setExpTitle(e.target.value)} className="w-full px-3 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-transparent text-sm" />
            <input value={expHyp} onChange={(e) => setExpHyp(e.target.value)} className="w-full px-3 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-transparent text-sm" />
            <input value={expCrop} onChange={(e) => setExpCrop(e.target.value)} className="w-40 px-3 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-transparent text-sm" />
          </div>
          <button
            onClick={() => createExp.mutate()}
            disabled={!["admin", "researcher", "agronomist"].includes(role || "")}
            className="px-4 py-2 rounded-lg bg-indigo-600 disabled:opacity-50 text-white text-xs font-medium"
          >
            Launch Experiment
          </button>
          <div className="mt-3 space-y-2 text-xs">
            {(expQ.data || []).map((e) => (
              <div key={e.id} className="p-2.5 rounded bg-slate-50 dark:bg-slate-800/70">
                <strong>{e.title}</strong> ({e.crop_name}) — {e.status}
              </div>
            ))}
          </div>
        </div>

        <div className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
          <div className="flex items-center justify-between mb-3">
            <h3 className="font-semibold flex items-center gap-2"><FileText className="w-4 h-4 text-emerald-500" /> Executive Report Export</h3>
            <button onClick={() => genReport.mutate()} className="px-3 py-1.5 rounded-lg bg-emerald-600 text-white text-xs font-medium">Generate & Export Markdown</button>
          </div>
          {reportText && (
            <pre className="p-3 rounded-xl bg-slate-950 text-emerald-300 text-xs overflow-x-auto max-h-56">{reportText}</pre>
          )}
        </div>

        <div className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
          <div className="flex items-center justify-between mb-3">
            <h3 className="font-semibold flex items-center gap-2"><Database className="w-4 h-4 text-sky-500" /> Data Catalog & Profiler</h3>
            <button onClick={() => runProfiler.mutate()} className="px-3 py-1.5 rounded-lg bg-sky-600 text-white text-xs font-medium">Profile Sample Batch</button>
          </div>
          <div className="text-xs text-slate-500 mb-2">
            Airflow DAGs Registered: <strong>{catalogQ.data?.airflow_dags?.length ?? 0}</strong> • Datasets: <strong>{catalogQ.data?.datasets?.length ?? 0}</strong>
          </div>
          {profileJson && (
            <pre className="p-3 rounded-xl bg-slate-950 text-sky-300 text-[11px] overflow-x-auto max-h-48">{profileJson}</pre>
          )}
        </div>

        <div className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
          <h3 className="font-semibold flex items-center gap-2 mb-3"><ShieldAlert className="w-4 h-4 text-rose-500" /> Admin Console & Tenant Users</h3>
          {role !== "admin" ? (
            <div className="text-xs text-slate-500">Admin role required to inspect tenant user directory. Active role: <strong className="capitalize">{role}</strong>.</div>
          ) : (
            <div className="space-y-2 text-xs">
              <div>Active Tenant Users: <strong>{adminQ.data?.user_count ?? 0}</strong></div>
              {(adminQ.data?.users || []).map((u) => (
                <div key={u.id} className="p-2 rounded bg-slate-50 dark:bg-slate-800/70 flex justify-between">
                  <span>{u.email}</span>
                  <span className="capitalize font-semibold">{u.role_name}</span>
                </div>
              ))}
              {usageQ.data && (
                <div className="pt-2 border-t border-slate-200 dark:border-slate-800 space-y-1">
                  <div className="font-semibold">Org: {usageQ.data.organization_name} ({usageQ.data.plan_tier})</div>
                  {Object.entries(usageQ.data.quotas).map(([k, q]) => (
                    <div key={k} className="flex justify-between text-[11px]">
                      <span className="capitalize">{k}</span>
                      <span>{q.used} / {q.limit} ({q.pct}%)</span>
                    </div>
                  ))}
                </div>
              )}
              {(matrixQ.data || []).length > 0 && (
                <div className="pt-2 text-[11px] text-slate-500">
                  RBAC Roles Configured: {matrixQ.data?.length}
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
