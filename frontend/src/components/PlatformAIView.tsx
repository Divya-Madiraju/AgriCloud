import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer } from "recharts";
import { Bot, Cpu, Sparkles, Send, RefreshCw } from "lucide-react";
import { apiFetch } from "../api/client";
import type { Field, MLModelInfo } from "../types/agricloud";

export const PlatformAIView: React.FC = () => {
  const qc = useQueryClient();
  const fieldsQ = useQuery({ queryKey: ["fields"], queryFn: () => apiFetch<{ items: Field[] }>("/fields") });
  const fieldId = fieldsQ.data?.items?.[0]?.id || "";

  const [question, setQuestion] = useState("How should I optimize split nitrogen and drip irrigation?");
  const [answer, setAnswer] = useState<string | null>(null);
  const [xaiRes, setXaiRes] = useState<{
    predicted_label?: string;
    feature_contributions: Record<string, number>;
  } | null>(null);
  const [benchRes, setBenchRes] = useState<{
    champion: string;
    leaderboard: Array<{ algorithm: string; metric_name: string; mean_score: number }>;
  } | null>(null);
  const [retrainMsg, setRetrainMsg] = useState<string | null>(null);

  const modelsQ = useQuery({ queryKey: ["mlops-models"], queryFn: () => apiFetch<MLModelInfo[]>("/mlops/models") });
  const versionsQ = useQuery({
    queryKey: ["mlops-versions"],
    queryFn: () => apiFetch<Array<{ id: string; model_name: string; version: string; is_production: boolean }>>("/mlops/versions"),
  });

  const askMut = useMutation({
    mutationFn: () =>
      apiFetch<{ answer: string; citations: Array<{ title: string }> }>("/assistant/query", {
        method: "POST",
        body: JSON.stringify({ question, field_id: fieldId || undefined }),
      }),
    onSuccess: (res) => setAnswer(res.answer),
  });

  const xaiMut = useMutation({
    mutationFn: () =>
      apiFetch<{ predicted_label?: string; feature_contributions: Record<string, number> }>("/mlops/explain", {
        method: "POST",
        body: JSON.stringify({
          model_name: "crop_recommendation",
          features: { N: 85, P: 48, K: 42, temperature_c: 24.5, humidity_pct: 82, ph: 6.4, rainfall_mm: 220 },
        }),
      }),
    onSuccess: (res) => setXaiRes(res),
  });

  const benchMut = useMutation({
    mutationFn: () =>
      apiFetch<{ champion: string; leaderboard: Array<{ algorithm: string; metric_name: string; mean_score: number }> }>(
        "/mlops/benchmark",
        { method: "POST", body: JSON.stringify({ task: "crop_recommendation" }) }
      ),
    onSuccess: (res) => setBenchRes(res),
  });

  const retrainMut = useMutation({
    mutationFn: () =>
      apiFetch<{ retrained: boolean; promoted: boolean; version?: string }>("/mlops/retrain", {
        method: "POST",
        body: JSON.stringify({
          model_name: "crop_recommendation",
          reference_values: [1, 2, 3, 4, 5, 6],
          current_values: [25, 26, 27, 28, 29, 30],
        }),
      }),
    onSuccess: (res) => {
      setRetrainMsg(`Retrained=${String(res.retrained)}, Promoted=${String(res.promoted)}, Version=${res.version || "unchanged"}`);
      qc.invalidateQueries({ queryKey: ["mlops-versions"] });
    },
  });

  const xaiChart = xaiRes
    ? Object.entries(xaiRes.feature_contributions).map(([feature, contribution]) => ({ feature, contribution }))
    : [];

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
          <h3 className="font-semibold flex items-center gap-2 mb-3"><Bot className="w-4 h-4 text-emerald-500" /> AI Agronomic RAG Assistant</h3>
          <div className="flex gap-2 mb-3">
            <input
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              className="flex-1 px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent text-sm"
            />
            <button onClick={() => askMut.mutate()} className="px-4 py-2 rounded-lg bg-emerald-600 text-white text-sm font-medium inline-flex items-center gap-1">
              <Send className="w-4 h-4" /> Ask
            </button>
          </div>
          {answer && (
            <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-800/70 text-xs whitespace-pre-line leading-relaxed">
              {answer}
            </div>
          )}
        </div>

        <div className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
          <div className="flex items-center justify-between mb-3">
            <h3 className="font-semibold flex items-center gap-2"><Sparkles className="w-4 h-4 text-amber-500" /> Explainable AI (XAI) & Model Retraining</h3>
            <div className="flex gap-2">
              <button onClick={() => xaiMut.mutate()} className="px-3 py-1.5 rounded-lg bg-amber-600 text-white text-xs font-medium">
                Explain Crop AI
              </button>
              <button onClick={() => benchMut.mutate()} className="px-3 py-1.5 rounded-lg bg-violet-600 text-white text-xs font-medium">
                Run CV Benchmark
              </button>
              <button onClick={() => retrainMut.mutate()} className="px-3 py-1.5 rounded-lg bg-slate-800 dark:bg-slate-700 text-white text-xs font-medium inline-flex items-center gap-1">
                <RefreshCw className="w-3 h-3" /> Drift Retrain
              </button>
            </div>
          </div>

          {retrainMsg && <div className="p-2 rounded bg-emerald-50 dark:bg-emerald-950/40 text-xs mb-2">{retrainMsg}</div>}
          {xaiRes && (
            <div className="h-40 mb-2">
              <div className="text-xs text-slate-500 mb-1">Local Attribution Drivers for <strong>{xaiRes.predicted_label}</strong></div>
              <ResponsiveContainer width="100%" height="85%">
                <BarChart data={xaiChart}>
                  <XAxis dataKey="feature" tick={{ fontSize: 10 }} />
                  <YAxis tick={{ fontSize: 10 }} />
                  <Tooltip />
                  <Bar dataKey="contribution" fill="#f59e0b" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
          {benchRes && (
            <div className="text-xs space-y-1">
              <div>Champion Algorithm: <strong className="text-emerald-600">{benchRes.champion}</strong></div>
              {benchRes.leaderboard.map((row) => (
                <div key={row.algorithm} className="flex justify-between p-1.5 rounded bg-slate-50 dark:bg-slate-800/70">
                  <span>{row.algorithm}</span>
                  <span className="font-semibold">{row.metric_name}: {row.mean_score}</span>
                </div>
              ))}
            </div>
          )}
          {(versionsQ.data || []).length > 0 && (
            <div className="mt-2 text-[11px] text-slate-500">
              Persisted Versions: {versionsQ.data?.length} (Latest: {versionsQ.data?.[0]?.version})
            </div>
          )}
        </div>
      </div>

      <div className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
        <h3 className="font-semibold flex items-center gap-2 mb-4"><Cpu className="w-4 h-4 text-violet-500" /> MLOps Model Registry (18 Production Models)</h3>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
          {(modelsQ.data || []).map((m) => (
            <div key={m.id} className="p-3.5 rounded-xl bg-slate-50 dark:bg-slate-800/70 border border-slate-200 dark:border-slate-700 text-xs">
              <div className="flex justify-between font-semibold mb-1">
                <span>{m.id}: {m.name}</span>
                <span className="text-emerald-600">{m.version}</span>
              </div>
              <div className="text-slate-500">{m.algorithm}</div>
              <div className="text-[11px] text-slate-400 mt-1">Provenance: {m.provenance}</div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
