import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer } from "recharts";
import {
  Bot,
  Cpu,
  Sparkles,
  Send,
  RefreshCw,
  Layers,
  Compass,
  FlaskConical,
  ScanLine,
  RotateCcw,
  Rocket,
  AlertTriangle,
} from "lucide-react";
import { apiFetch } from "../api/client";
import type { Field, MLModelInfo } from "../types/agricloud";

interface HolisticRec {
  domain: string;
  title: string;
  priority: string;
  action: string;
  confidence: number;
  assumptions: string[];
  limitations: string[];
}

interface MultimodalResult {
  predicted_yield_t_ha: number;
  confidence_low_t_ha: number;
  confidence_high_t_ha: number;
  risk_tier: string;
  risk_confidence: number;
  projected_gross_revenue_usd: number;
  feature_store_version: number;
  modalities_integrated: string[];
}

interface VisionSaliencyResult {
  predicted_disease: string;
  confidence: number;
  calibration_certainty: number;
  severity: string;
  treatment_plan: string;
  explainability: {
    method: string;
    heatmap: number[][];
  };
}

export const PlatformAIView: React.FC = () => {
  const qc = useQueryClient();
  const fieldsQ = useQuery({ queryKey: ["fields"], queryFn: () => apiFetch<{ items: Field[] }>("/fields") });
  const [selectedFieldId, setSelectedFieldId] = useState<string>("");
  const fieldId = selectedFieldId || fieldsQ.data?.items?.[0]?.id || "";

  const [question, setQuestion] = useState("How should I optimize split nitrogen and drip irrigation?");
  const [ragRes, setRagRes] = useState<{
    answer: string;
    sources?: string[];
    confidence?: number;
    abstained?: boolean;
  } | null>(null);
  const [docTitle, setDocTitle] = useState("");
  const [docContent, setDocContent] = useState("");

  const [xaiRes, setXaiRes] = useState<{
    predicted_label?: string;
    feature_contributions: Record<string, number>;
  } | null>(null);
  const [cfRes, setCfRes] = useState<{
    baseline_yield_t_ha: number;
    counterfactual_yield_t_ha: number;
    recommended_adjustments: Record<string, number>;
  } | null>(null);
  const [benchRes, setBenchRes] = useState<{
    champion: string;
    leaderboard: Array<{ algorithm: string; metric_name: string; mean_score: number }>;
  } | null>(null);
  const [retrainMsg, setRetrainMsg] = useState<string | null>(null);
  const [mmRes, setMmRes] = useState<MultimodalResult | null>(null);
  const [visionRes, setVisionRes] = useState<VisionSaliencyResult | null>(null);
  const [visionFile, setVisionFile] = useState<File | null>(null);
  const [statusNote, setStatusNote] = useState<string | null>(null);

  const modelsQ = useQuery({ queryKey: ["mlops-models"], queryFn: () => apiFetch<MLModelInfo[]>("/mlops/models") });
  const versionsQ = useQuery({
    queryKey: ["mlops-versions"],
    queryFn: () =>
      apiFetch<Array<{ id: string; model_name: string; version: string; is_production: boolean }>>("/mlops/versions"),
  });
  const experimentsQ = useQuery({
    queryKey: ["mlops-experiments"],
    queryFn: () =>
      apiFetch<
        Array<{
          id: string;
          experiment_name: string;
          model_name: string;
          algorithm: string;
          version: string;
          random_seed: number;
          artifact_sha256: string;
          duration_ms: number;
        }>
      >("/mlops/experiments"),
  });
  const evalSuiteQ = useQuery({
    queryKey: ["mlops-eval-suite"],
    queryFn: () =>
      apiFetch<{
        tasks_evaluated: number;
        models: Array<{ task: string; model: string; version: string; primary_metric: Record<string, number> }>;
      }>("/mlops/evaluation/suite"),
  });
  const holisticQ = useQuery({
    queryKey: ["holistic-recs", fieldId],
    enabled: Boolean(fieldId),
    queryFn: () =>
      apiFetch<{
        field_name: string;
        data_completeness_score: number;
        recommendations: HolisticRec[];
      }>(`/recommendations/holistic/${fieldId}`),
    retry: false,
  });

  const askMut = useMutation({
    mutationFn: () =>
      apiFetch<{ answer: string; sources?: string[]; confidence?: number; abstained?: boolean }>("/assistant/query", {
        method: "POST",
        body: JSON.stringify({ question, field_id: fieldId || undefined }),
      }),
    onSuccess: (res) => setRagRes(res),
  });

  const ingestDocMut = useMutation({
    mutationFn: () =>
      apiFetch("/assistant/ingest", {
        method: "POST",
        body: JSON.stringify({
          slug: docTitle.toLowerCase().replace(/[^a-z0-9]+/g, "-").slice(0, 60) || "custom-sop",
          title: docTitle,
          category: "tenant_sop",
          content: docContent,
          tags: ["agronomy", "sop"],
        }),
      }),
    onSuccess: () => {
      setStatusNote(`Ingested verified tenant KB doc '${docTitle}'`);
      setDocTitle("");
      setDocContent("");
    },
  });

  const multimodalMut = useMutation({
    mutationFn: () => apiFetch<MultimodalResult>(`/mlops/multimodal/predict/${fieldId}`, { method: "POST" }),
    onSuccess: (res) => {
      setMmRes(res);
      qc.invalidateQueries({ queryKey: ["holistic-recs", fieldId] });
    },
  });

  const visionMut = useMutation({
    mutationFn: async () => {
      if (!visionFile || !fieldId) throw new Error("Select a field and leaf image");
      const form = new FormData();
      form.append("field_id", fieldId);
      form.append("crop_name", "wheat");
      form.append("image", visionFile);
      return apiFetch<VisionSaliencyResult>("/disease/analyze-explain", {
        method: "POST",
        body: form,
      });
    },
    onSuccess: (res) => setVisionRes(res),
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

  const cfMut = useMutation({
    mutationFn: () =>
      apiFetch<{ baseline_yield_t_ha: number; counterfactual_yield_t_ha: number; recommended_adjustments: Record<string, number> }>(
        "/mlops/explain/counterfactual",
        {
          method: "POST",
          body: JSON.stringify({
            features: { ndvi_mean: 0.55, nitrogen_n: 60, ph: 5.7 },
            target_yield_gain_pct: 10.0,
          }),
        }
      ),
    onSuccess: (res) => setCfRes(res),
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

  const runExpMut = useMutation({
    mutationFn: () =>
      apiFetch<{ version: string; model_name: string }>("/mlops/experiments/run", {
        method: "POST",
        body: JSON.stringify({
          experiment_name: "studio-reproducible-run",
          model_name: "multimodal_yield_intelligence",
          seed: 42,
          hyperparameters: { test_size: 0.2 },
          auto_promote: false,
        }),
      }),
    onSuccess: (res) => {
      setStatusNote(`Tracked experiment completed for ${res.model_name} (${res.version})`);
      qc.invalidateQueries({ queryKey: ["mlops-experiments"] });
      qc.invalidateQueries({ queryKey: ["mlops-versions"] });
    },
  });

  const deployMut = useMutation({
    mutationFn: (args: { model_name: string; version: string }) =>
      apiFetch(`/mlops/models/${args.model_name}/deploy`, {
        method: "POST",
        body: JSON.stringify({ version: args.version }),
      }),
    onSuccess: () => {
      setStatusNote("Promoted selected model version to production");
      qc.invalidateQueries({ queryKey: ["mlops-versions"] });
    },
  });

  const rollbackMut = useMutation({
    mutationFn: (modelName: string) =>
      apiFetch(`/mlops/models/${modelName}/rollback`, {
        method: "POST",
        body: JSON.stringify({}),
      }),
    onSuccess: () => {
      setStatusNote("Rolled back production pointer to prior version");
      qc.invalidateQueries({ queryKey: ["mlops-versions"] });
    },
  });

  const xaiChart = xaiRes
    ? Object.entries(xaiRes.feature_contributions).map(([feature, contribution]) => ({ feature, contribution }))
    : [];

  return (
    <div className="space-y-6">
      {statusNote && (
        <div className="p-3 rounded-xl bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800 text-xs flex justify-between">
          <span>{statusNote}</span>
          <button onClick={() => setStatusNote(null)} className="underline">Dismiss</button>
        </div>
      )}

      {/* Field Selector + Multimodal Intelligence */}
      <div className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h3 className="font-semibold flex items-center gap-2">
              <Layers className="w-4 h-4 text-emerald-600" /> Multimodal Agricultural Intelligence & Holistic AI Recommendations
            </h3>
            <p className="text-xs text-slate-500">
              Fuses Satellite, Weather, Soil, IoT Sensors, Crop History & Market Data via Phase 6 Feature Store
            </p>
          </div>
          <div className="flex items-center gap-2">
            <select
              value={fieldId}
              onChange={(e) => setSelectedFieldId(e.target.value)}
              className="px-3 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent text-xs"
            >
              {(fieldsQ.data?.items ?? []).length === 0 ? (
                <option value="">No fields created</option>
              ) : (
                (fieldsQ.data?.items ?? []).map((f) => (
                  <option key={f.id} value={f.id}>
                    {f.name} ({f.current_crop || "unassigned"})
                  </option>
                ))
              )}
            </select>
            <button
              disabled={!fieldId || multimodalMut.isPending}
              onClick={() => multimodalMut.mutate()}
              className="px-3 py-1.5 rounded-lg bg-emerald-600 text-white text-xs font-medium disabled:opacity-50"
            >
              Run 6-Modality Fusion
            </button>
          </div>
        </div>

        {mmRes && (
          <div className="grid grid-cols-1 sm:grid-cols-4 gap-3 text-xs">
            <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/70">
              <div className="text-slate-500">Multimodal Yield</div>
              <div className="text-lg font-bold text-emerald-600">{mmRes.predicted_yield_t_ha} t/ha</div>
              <div className="text-[11px] text-slate-400">CI: {mmRes.confidence_low_t_ha}–{mmRes.confidence_high_t_ha}</div>
            </div>
            <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/70">
              <div className="text-slate-500">Risk Tier</div>
              <div className="text-lg font-bold capitalize">{mmRes.risk_tier.replace("_", " ")}</div>
              <div className="text-[11px] text-slate-400">Conf: {Math.round(mmRes.risk_confidence * 100)}%</div>
            </div>
            <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/70">
              <div className="text-slate-500">Projected Gross Revenue</div>
              <div className="text-lg font-bold">${mmRes.projected_gross_revenue_usd}</div>
              <div className="text-[11px] text-slate-400">Feature Store v{mmRes.feature_store_version}</div>
            </div>
            <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/70">
              <div className="text-slate-500">Modalities Integrated</div>
              <div className="font-semibold mt-1">{mmRes.modalities_integrated.join(", ")}</div>
            </div>
          </div>
        )}

        {holisticQ.data && (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3 pt-2">
            {holisticQ.data.recommendations.map((rec) => (
              <div key={rec.domain} className="p-3.5 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700 text-xs space-y-1.5">
                <div className="flex justify-between items-center">
                  <span className="uppercase text-[10px] font-semibold text-emerald-600 flex items-center gap-1">
                    <Compass className="w-3 h-3" /> {rec.domain.replace("_", " ")}
                  </span>
                  <span className="px-1.5 py-0.5 rounded bg-slate-200 dark:bg-slate-700 text-[10px]">
                    Conf {Math.round(rec.confidence * 100)}%
                  </span>
                </div>
                <div className="font-semibold">{rec.title}</div>
                <p className="text-slate-600 dark:text-slate-300 leading-snug">{rec.action}</p>
                <div className="text-[10px] text-slate-500">
                  <strong>Assumptions:</strong> {rec.assumptions[0]}
                </div>
                <div className="text-[10px] text-amber-600 dark:text-amber-400">
                  <strong>Limitations:</strong> {rec.limitations[0]}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* RAG Assistant & Spatial CNN Vision Saliency */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 space-y-3">
          <h3 className="font-semibold flex items-center gap-2"><Bot className="w-4 h-4 text-emerald-500" /> AI Agronomic RAG Assistant</h3>
          <div className="flex gap-2">
            <input
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              className="flex-1 px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent text-sm"
            />
            <button onClick={() => askMut.mutate()} className="px-4 py-2 rounded-lg bg-emerald-600 text-white text-sm font-medium inline-flex items-center gap-1">
              <Send className="w-4 h-4" /> Ask
            </button>
          </div>
          {ragRes && (
            <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-800/70 text-xs space-y-2">
              <div className="flex items-center justify-between">
                <span className={`px-2 py-0.5 rounded text-[10px] font-semibold ${ragRes.abstained ? "bg-amber-100 text-amber-700" : "bg-emerald-100 text-emerald-700"}`}>
                  {ragRes.abstained ? "Safe Abstention (Unsupported Query)" : `Grounded | Conf ${Math.round((ragRes.confidence ?? 0) * 100)}%`}
                </span>
              </div>
              <div className="whitespace-pre-line leading-relaxed">{ragRes.answer}</div>
              {(ragRes.sources ?? []).length > 0 && (
                <div className="text-[11px] text-slate-500 pt-1 border-t border-slate-200 dark:border-slate-700">
                  <strong>Sources:</strong> {ragRes.sources?.join(" | ")}
                </div>
              )}
            </div>
          )}
          <div className="pt-2 border-t border-slate-200 dark:border-slate-800 space-y-2">
            <div className="text-[11px] font-semibold text-slate-500">Ingest Verified Tenant Agronomy Document</div>
            <div className="flex gap-2">
              <input
                placeholder="Doc Title (e.g., Wheat Rust SOP)"
                value={docTitle}
                onChange={(e) => setDocTitle(e.target.value)}
                className="flex-1 px-2.5 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent text-xs"
              />
              <button
                disabled={!docTitle || docContent.length < 15 || ingestDocMut.isPending}
                onClick={() => ingestDocMut.mutate()}
                className="px-3 py-1.5 rounded-lg border border-emerald-600 text-emerald-600 text-xs font-medium disabled:opacity-40"
              >
                Ingest KB
              </button>
            </div>
            <textarea
              rows={2}
              placeholder="Verified agronomic guidance content (min 15 chars)..."
              value={docContent}
              onChange={(e) => setDocContent(e.target.value)}
              className="w-full px-2.5 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent text-xs"
            />
          </div>
        </div>

        {/* Computer Vision Spatial CNN + 8x8 Saliency */}
        <div className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="font-semibold flex items-center gap-2"><ScanLine className="w-4 h-4 text-sky-500" /> Spatial CNN Leaf Vision & Occlusion Saliency</h3>
            <button
              disabled={!visionFile || !fieldId || visionMut.isPending}
              onClick={() => visionMut.mutate()}
              className="px-3 py-1.5 rounded-lg bg-sky-600 text-white text-xs font-medium disabled:opacity-50"
            >
              Analyze & Explain Leaf
            </button>
          </div>
          <input
            type="file"
            accept="image/*"
            onChange={(e) => setVisionFile(e.target.files?.[0] ?? null)}
            className="text-xs file:mr-3 file:py-1.5 file:px-3 file:rounded-lg file:border-0 file:bg-slate-100 dark:file:bg-slate-800 file:text-xs"
          />
          {visionRes ? (
            <div className="space-y-3 text-xs">
              <div className="flex items-center justify-between p-3 rounded-xl bg-slate-50 dark:bg-slate-800/60">
                <div>
                  <div className="font-semibold">{visionRes.predicted_disease}</div>
                  <div className="text-[11px] text-slate-500">{visionRes.treatment_plan}</div>
                </div>
                <div className="text-right">
                  <div className="font-bold text-sky-600">{Math.round(visionRes.confidence * 100)}% conf</div>
                  <div className="text-[10px] text-slate-400">Certainty {Math.round(visionRes.calibration_certainty * 100)}%</div>
                </div>
              </div>
              <div>
                <div className="text-[11px] text-slate-500 mb-1">8x8 Spatial Occlusion Saliency Map (Lesion Importance)</div>
                <div className="grid grid-cols-8 gap-1 max-w-[220px]">
                  {visionRes.explainability.heatmap.flatMap((row, rIdx) =>
                    row.map((val, cIdx) => (
                      <div
                        key={`${rIdx}-${cIdx}`}
                        title={`(${rIdx},${cIdx}): ${val}`}
                        className="w-6 h-5 rounded-sm border border-slate-200 dark:border-slate-700"
                        style={{ backgroundColor: `rgba(239, 68, 68, ${Math.max(0.08, val)})` }}
                      />
                    ))
                  )}
                </div>
              </div>
            </div>
          ) : (
            <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-800/50 text-xs text-slate-500 flex items-center gap-2">
              <AlertTriangle className="w-4 h-4 text-amber-500 shrink-0" />
              Upload a leaf image and select a field to compute disease probabilities, Shannon entropy calibration, and an 8x8 occlusion sensitivity map.
            </div>
          )}
        </div>
      </div>

      {/* XAI, Counterfactuals, Retraining & Experiment Lifecycle */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
          <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
            <h3 className="font-semibold flex items-center gap-2"><Sparkles className="w-4 h-4 text-amber-500" /> Explainable AI (XAI) & Model Retraining</h3>
            <div className="flex flex-wrap gap-1.5">
              <button onClick={() => xaiMut.mutate()} className="px-2.5 py-1 rounded-lg bg-amber-600 text-white text-xs font-medium">
                Explain Crop AI
              </button>
              <button onClick={() => cfMut.mutate()} className="px-2.5 py-1 rounded-lg bg-emerald-600 text-white text-xs font-medium">
                Counterfactual +10%
              </button>
              <button onClick={() => benchMut.mutate()} className="px-2.5 py-1 rounded-lg bg-violet-600 text-white text-xs font-medium">
                Run CV Benchmark
              </button>
              <button onClick={() => retrainMut.mutate()} className="px-2.5 py-1 rounded-lg bg-slate-800 dark:bg-slate-700 text-white text-xs font-medium inline-flex items-center gap-1">
                <RefreshCw className="w-3 h-3" /> Drift Retrain
              </button>
            </div>
          </div>

          {retrainMsg && <div className="p-2 rounded bg-emerald-50 dark:bg-emerald-950/40 text-xs mb-2">{retrainMsg}</div>}
          {cfRes && (
            <div className="p-2.5 rounded-xl bg-emerald-50 dark:bg-emerald-950/40 text-xs mb-2">
              Counterfactual Target: <strong>{cfRes.baseline_yield_t_ha}</strong> -&gt; <strong>{cfRes.counterfactual_yield_t_ha} t/ha</strong>{" "}
              (NDVI +{cfRes.recommended_adjustments.ndvi_delta ?? 0}, N +{cfRes.recommended_adjustments.nitrogen_delta_kg_ha ?? 0} kg/ha)
            </div>
          )}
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
        </div>

        {/* Experiment Tracking, Deployment & Rollback */}
        <div className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="font-semibold flex items-center gap-2"><FlaskConical className="w-4 h-4 text-violet-500" /> ML Experiment Tracking & Rollback</h3>
            <div className="flex gap-2">
              <button onClick={() => runExpMut.mutate()} className="px-2.5 py-1 rounded-lg bg-violet-600 text-white text-xs font-medium">
                + Run Seed-42 Experiment
              </button>
              <button onClick={() => rollbackMut.mutate("crop_recommendation")} className="px-2.5 py-1 rounded-lg border border-slate-300 dark:border-slate-700 text-xs inline-flex items-center gap-1">
                <RotateCcw className="w-3 h-3" /> Rollback Crop AI
              </button>
            </div>
          </div>

          <div className="space-y-1.5 text-xs">
            {(versionsQ.data ?? []).slice(0, 4).map((v) => (
              <div key={v.id} className="p-2 rounded-lg bg-slate-50 dark:bg-slate-800/70 flex items-center justify-between">
                <span>
                  <strong>{v.model_name}</strong> ({v.version}){" "}
                  {v.is_production && <span className="px-1.5 py-0.5 rounded bg-emerald-100 text-emerald-700 text-[10px]">PROD</span>}
                </span>
                {!v.is_production && (
                  <button
                    onClick={() => deployMut.mutate({ model_name: v.model_name, version: v.version })}
                    className="text-sky-600 hover:underline inline-flex items-center gap-1"
                  >
                    <Rocket className="w-3 h-3" /> Deploy
                  </button>
                )}
              </div>
            ))}
            {(experimentsQ.data ?? []).slice(0, 3).map((e) => (
              <div key={e.id} className="text-[11px] text-slate-500 flex justify-between">
                <span>{e.experiment_name}: {e.model_name} (seed={e.random_seed})</span>
                <span className="font-mono">sha:{e.artifact_sha256.slice(0, 10)}</span>
              </div>
            ))}
          </div>

          {evalSuiteQ.data && (
            <div className="pt-2 border-t border-slate-200 dark:border-slate-800">
              <div className="text-xs font-medium mb-1.5">7-Model Leakage-Safe Evaluation Benchmark Suite</div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-1.5 text-[11px]">
                {evalSuiteQ.data.models.map((m) => (
                  <div key={m.task} className="p-2 rounded bg-slate-50 dark:bg-slate-800/50 flex justify-between gap-2">
                    <span className="truncate font-medium">{m.task}</span>
                    <span className="text-emerald-600 font-semibold">
                      {Object.entries(m.primary_metric).map(([k, v]) => `${k}:${v}`).join(" ")}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Registry */}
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
