import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bot, Cpu, Radio, Send } from "lucide-react";
import { apiFetch } from "../api/client";
import type { Field, MLModelInfo } from "../types/agricloud";

export const PlatformAIView: React.FC = () => {
  const qc = useQueryClient();
  const fieldsQ = useQuery({ queryKey: ["fields"], queryFn: () => apiFetch<{ items: Field[] }>("/fields") });
  const fieldId = fieldsQ.data?.items?.[0]?.id || "";

  const [question, setQuestion] = useState("How should I optimize split nitrogen and drip irrigation?");
  const [answer, setAnswer] = useState<string | null>(null);

  const modelsQ = useQuery({ queryKey: ["mlops-models"], queryFn: () => apiFetch<MLModelInfo[]>("/mlops/models") });
  const devicesQ = useQuery({ queryKey: ["iot-devices"], queryFn: () => apiFetch<Array<{ id: string; device_uid: string; device_type: string; battery_pct: number; status: string }>>("/iot/devices") });

  const askMut = useMutation({
    mutationFn: () =>
      apiFetch<{ answer: string; citations: Array<{ title: string }> }>("/assistant/query", {
        method: "POST",
        body: JSON.stringify({ question, field_id: fieldId || undefined }),
      }),
    onSuccess: (res) => setAnswer(res.answer),
  });

  const devMut = useMutation({
    mutationFn: () =>
      apiFetch("/iot/devices", {
        method: "POST",
        body: JSON.stringify({ field_id: fieldId, device_uid: `NODE-${Date.now().toString().slice(-5)}`, device_type: "soil_moisture_probe" }),
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["iot-devices"] }),
  });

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
            <h3 className="font-semibold flex items-center gap-2"><Radio className="w-4 h-4 text-sky-500" /> IoT Field Sensors</h3>
            <button onClick={() => devMut.mutate()} disabled={!fieldId} className="px-3 py-1.5 rounded-lg bg-sky-600 disabled:opacity-50 text-white text-xs font-medium">
              + Provision Sensor
            </button>
          </div>
          <div className="space-y-2">
            {(devicesQ.data || []).map((d) => (
              <div key={d.id} className="p-2.5 rounded-lg bg-slate-50 dark:bg-slate-800/70 flex justify-between text-xs">
                <span><strong>{d.device_uid}</strong> ({d.device_type})</span>
                <span className="text-emerald-600 font-medium">{d.status} • {d.battery_pct}%</span>
              </div>
            ))}
          </div>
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
