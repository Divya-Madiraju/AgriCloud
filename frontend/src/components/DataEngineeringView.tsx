import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer } from "recharts";
import {
  Database,
  Layers,
  Workflow,
  Activity,
  ShieldCheck,
  Cpu,
  RefreshCw,
  Play,
  GitBranch,
} from "lucide-react";
import { apiFetch } from "../api/client";
import type { Field } from "../types/agricloud";

interface LakePartition {
  id: string;
  zone: string;
  domain: string;
  partition_key: string;
  version: string;
  storage_uri: string;
  checksum_sha256: string;
  row_count: number;
  size_bytes: number;
  created_at: string | null;
}

interface QualityReport {
  id: string;
  dataset_name: string;
  domain: string;
  row_count: number;
  rules_passed: number;
  rules_failed: number;
  quality_score: number;
  passed: boolean;
  created_at: string | null;
}

interface DagRun {
  id: string;
  dag_id: string;
  status: string;
  trigger_type: string;
  execution_order: string[];
  started_at: string | null;
  completed_at: string | null;
  tasks: Array<{
    task_id: string;
    status: string;
    attempts: number;
    duration_ms: number;
    error_message: string | null;
  }>;
}

interface AvailableDag {
  dag_id: string;
  schedule: string;
  tasks: string[];
}

interface OlapResponse {
  total_fact_rows: number;
  by_region: Array<{
    region: string;
    observations: number;
    total_area_ha: number;
    avg_ndvi: number | null;
    avg_yield_t_ha: number | null;
  }>;
  by_crop: Array<{
    crop_name: string;
    observations: number;
    avg_yield_t_ha: number | null;
    avg_ndvi: number | null;
  }>;
}

interface StreamMetrics {
  topic: string;
  consumer_group: string;
  partitions: number;
  total_messages: number;
  total_committed: number;
  total_lag: number;
  dlq_messages: number;
}

interface LineageResponse {
  nodes: string[];
  edges: Array<{
    id: string;
    source: string;
    target: string;
    transformation: string;
    pipeline_run_id: string;
  }>;
}

interface FeatureVectorResponse {
  id: string;
  entity_id: string;
  feature_group: string;
  version: number;
  features: Record<string, number>;
  computed_at: string;
}

export const DataEngineeringView: React.FC = () => {
  const qc = useQueryClient();
  const [selectedFieldId, setSelectedFieldId] = useState<string>("");
  const [statusBanner, setStatusBanner] = useState<string | null>(null);

  const partitionsQ = useQuery({
    queryKey: ["dp-partitions"],
    queryFn: () => apiFetch<{ total: number; items: LakePartition[] }>("/data-platform/lake/partitions"),
  });

  const olapQ = useQuery({
    queryKey: ["dp-warehouse-olap"],
    queryFn: () => apiFetch<OlapResponse>("/data-platform/warehouse/olap"),
  });

  const qualityQ = useQuery({
    queryKey: ["dp-quality-reports"],
    queryFn: () => apiFetch<{ total: number; items: QualityReport[] }>("/data-platform/quality/reports"),
  });

  const pipelinesQ = useQuery({
    queryKey: ["dp-pipelines"],
    queryFn: () => apiFetch<{ available_dags: AvailableDag[]; runs: DagRun[] }>("/data-platform/pipelines/runs"),
  });

  const streamMetricsQ = useQuery({
    queryKey: ["dp-stream-metrics"],
    queryFn: () => apiFetch<StreamMetrics>("/data-platform/streams/metrics?topic=iot.telemetry&consumer_group=agricloud-default"),
  });

  const lineageQ = useQuery({
    queryKey: ["dp-lineage"],
    queryFn: () => apiFetch<LineageResponse>("/data-platform/lineage"),
  });

  const fieldsQ = useQuery({
    queryKey: ["fields"],
    queryFn: () => apiFetch<{ items: Field[]; total: number }>("/fields"),
  });

  const effectiveFieldId = selectedFieldId || fieldsQ.data?.items?.[0]?.id || "";

  const featuresQ = useQuery({
    queryKey: ["dp-features", effectiveFieldId],
    enabled: Boolean(effectiveFieldId),
    queryFn: () => apiFetch<FeatureVectorResponse>(`/data-platform/feature-store/${effectiveFieldId}`),
    retry: false,
  });

  const ingestBronzeMut = useMutation({
    mutationFn: () =>
      apiFetch<LakePartition>("/data-platform/lake/ingest-bronze", {
        method: "POST",
        body: JSON.stringify({
          domain: "soil_telemetry",
          records: [
            { field_id: effectiveFieldId || "demo-field", ph: 6.7, moisture: 31.4, nitrogen: 84 },
            { field_id: effectiveFieldId || "demo-field", ph: 6.9, moisture: 29.8, nitrogen: 88 },
          ],
        }),
      }),
    onSuccess: (p) => {
      setStatusBanner(`Ingested Bronze partition ${p.version} (${p.row_count} rows, sha256:${p.checksum_sha256.slice(0, 10)})`);
      qc.invalidateQueries({ queryKey: ["dp-partitions"] });
    },
  });

  const promoteMut = useMutation({
    mutationFn: (partitionId: string) =>
      apiFetch<{ promoted: boolean; row_count?: number; quality_score: number }>(
        `/data-platform/lake/promote/${partitionId}`,
        {
          method: "POST",
          body: JSON.stringify({
            required_fields: ["field_id", "ph"],
            quality_rules: [
              { type: "not_null", column: "field_id" },
              { type: "range", column: "ph", min: 3.0, max: 9.5 },
            ],
          }),
        }
      ),
    onSuccess: (res) => {
      setStatusBanner(
        res.promoted
          ? `Promoted to Silver (${res.row_count} curated rows, score=${res.quality_score})`
          : `Promotion blocked by Quality Gate (score=${res.quality_score})`
      );
      qc.invalidateQueries({ queryKey: ["dp-partitions"] });
      qc.invalidateQueries({ queryKey: ["dp-quality-reports"] });
      qc.invalidateQueries({ queryKey: ["dp-lineage"] });
    },
  });

  const eltMut = useMutation({
    mutationFn: () =>
      apiFetch<{ date_key: number; dimensions_upserted: number; facts_loaded: number }>(
        "/data-platform/warehouse/run-elt",
        { method: "POST" }
      ),
    onSuccess: (res) => {
      setStatusBanner(`Warehouse ELT completed: ${res.facts_loaded} fact rows loaded (${res.dimensions_upserted} dims upserted).`);
      qc.invalidateQueries({ queryKey: ["dp-warehouse-olap"] });
    },
  });

  const materializeMut = useMutation({
    mutationFn: () =>
      apiFetch<FeatureVectorResponse>(`/data-platform/feature-store/materialize/${effectiveFieldId}`, {
        method: "POST",
      }),
    onSuccess: (res) => {
      setStatusBanner(`Materialized Feature Store vector v${res.version} for field ${res.entity_id.slice(0, 8)}`);
      qc.invalidateQueries({ queryKey: ["dp-features", effectiveFieldId] });
    },
  });

  const runDagMut = useMutation({
    mutationFn: (dagId: string) =>
      apiFetch<DagRun>(`/data-platform/pipelines/run/${dagId}`, {
        method: "POST",
        body: JSON.stringify({ trigger_type: "manual", context: {} }),
      }),
    onSuccess: (run) => {
      setStatusBanner(`DAG ${run.dag_id} finished with status '${run.status}'`);
      qc.invalidateQueries({ queryKey: ["dp-pipelines"] });
    },
  });

  const retryRunMut = useMutation({
    mutationFn: (runId: string) =>
      apiFetch<DagRun>(`/data-platform/pipelines/runs/${runId}/retry`, { method: "POST" }),
    onSuccess: (run) => {
      setStatusBanner(`Retried DAG ${run.dag_id} -> status '${run.status}'`);
      qc.invalidateQueries({ queryKey: ["dp-pipelines"] });
    },
  });

  const produceStreamMut = useMutation({
    mutationFn: () =>
      apiFetch("/data-platform/streams/produce", {
        method: "POST",
        body: JSON.stringify({
          topic: "iot.telemetry",
          key: effectiveFieldId || "sensor-01",
          value: { device_id: "probe-01", metric_name: "soil_moisture", metric_value: 32.4, is_anomaly: false },
        }),
      }),
    onSuccess: () => {
      setStatusBanner("Published keyed IoT telemetry frame to partitioned Kafka WAL");
      qc.invalidateQueries({ queryKey: ["dp-stream-metrics"] });
    },
  });

  const consumeStreamMut = useMutation({
    mutationFn: () =>
      apiFetch<{ consumed_count: number }>("/data-platform/streams/consume", {
        method: "POST",
        body: JSON.stringify({ topic: "iot.telemetry", consumer_group: "agricloud-default", max_records: 100, commit: true }),
      }),
    onSuccess: (res) => {
      setStatusBanner(`Consumed ${res.consumed_count} stream records & updated consumer-group offsets`);
      qc.invalidateQueries({ queryKey: ["dp-stream-metrics"] });
    },
  });

  const partitions = partitionsQ.data?.items ?? [];
  const dags = pipelinesQ.data?.available_dags ?? [];
  const runs = pipelinesQ.data?.runs ?? [];
  const reports = qualityQ.data?.items ?? [];
  const edges = lineageQ.data?.edges ?? [];
  const nodes = lineageQ.data?.nodes ?? [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold flex items-center gap-2">
            <Database className="w-5 h-5 text-emerald-600" />
            Big Data Lakehouse, Streaming & Pipeline Orchestration
          </h2>
          <p className="text-xs text-slate-500">
            Medallion Data Lake (Bronze/Silver), Star-Schema Warehouse OLAP, Kafka Stream Metrics, Airflow DAGs & Feature Store
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            onClick={() => ingestBronzeMut.mutate()}
            className="px-3 py-1.5 rounded-lg bg-emerald-600 text-white text-xs font-medium hover:bg-emerald-700"
          >
            + Ingest Bronze Batch
          </button>
          <button
            onClick={() => eltMut.mutate()}
            className="px-3 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 text-xs font-medium hover:bg-slate-100 dark:hover:bg-slate-800"
          >
            Run Warehouse ELT
          </button>
        </div>
      </div>

      {statusBanner && (
        <div className="p-3 rounded-xl bg-emerald-50 dark:bg-emerald-950/50 border border-emerald-200 dark:border-emerald-800 text-xs text-emerald-800 dark:text-emerald-200 flex justify-between items-center">
          <span>{statusBanner}</span>
          <button onClick={() => setStatusBanner(null)} className="text-emerald-600 underline text-[11px]">
            Dismiss
          </button>
        </div>
      )}

      {/* Top KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="p-4 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
          <div className="text-xs text-slate-500 flex items-center gap-1.5">
            <Layers className="w-4 h-4 text-amber-500" /> Lake Partitions
          </div>
          <div className="text-2xl font-bold mt-1">{partitionsQ.data?.total ?? 0}</div>
          <div className="text-[11px] text-slate-500 mt-0.5">
            Bronze: {partitions.filter((p) => p.zone === "bronze").length} | Silver: {partitions.filter((p) => p.zone === "silver").length}
          </div>
        </div>

        <div className="p-4 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
          <div className="text-xs text-slate-500 flex items-center gap-1.5">
            <Activity className="w-4 h-4 text-sky-500" /> Kafka Stream Lag
          </div>
          <div className="text-2xl font-bold mt-1">{streamMetricsQ.data?.total_lag ?? 0}</div>
          <div className="text-[11px] text-slate-500 mt-0.5">
            Produced: {streamMetricsQ.data?.total_messages ?? 0} | DLQ: {streamMetricsQ.data?.dlq_messages ?? 0}
          </div>
        </div>

        <div className="p-4 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
          <div className="text-xs text-slate-500 flex items-center gap-1.5">
            <Database className="w-4 h-4 text-emerald-500" /> Warehouse Fact Rows
          </div>
          <div className="text-2xl font-bold mt-1">{olapQ.data?.total_fact_rows ?? 0}</div>
          <div className="text-[11px] text-slate-500 mt-0.5">
            Regions: {olapQ.data?.by_region?.length ?? 0} | Crops: {olapQ.data?.by_crop?.length ?? 0}
          </div>
        </div>

        <div className="p-4 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
          <div className="text-xs text-slate-500 flex items-center gap-1.5">
            <ShieldCheck className="w-4 h-4 text-violet-500" /> Quality Audit Reports
          </div>
          <div className="text-2xl font-bold mt-1">{reports.length}</div>
          <div className="text-[11px] text-slate-500 mt-0.5">
            Passed: {reports.filter((r) => r.passed).length} / {reports.length}
          </div>
        </div>
      </div>

      {/* Warehouse OLAP Chart & Feature Store */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="p-5 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
          <h3 className="font-semibold text-sm mb-3">Historical Warehouse OLAP Rollups (by Region)</h3>
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={olapQ.data?.by_region ?? []}>
                <XAxis dataKey="region" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="total_area_ha" name="Area (ha)" fill="#10b981" radius={[6, 6, 0, 0]} />
                <Bar dataKey="avg_yield_t_ha" name="Avg Yield (t/ha)" fill="#0ea5e9" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="p-5 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 space-y-3">
          <div className="flex items-center justify-between gap-2">
            <h3 className="font-semibold text-sm flex items-center gap-1.5">
              <Cpu className="w-4 h-4 text-emerald-600" /> Online & Offline Feature Store
            </h3>
            <button
              disabled={!effectiveFieldId || materializeMut.isPending}
              onClick={() => materializeMut.mutate()}
              className="px-2.5 py-1 rounded-lg bg-emerald-600 text-white text-xs disabled:opacity-50"
            >
              Materialize Vector
            </button>
          </div>
          <select
            value={effectiveFieldId}
            onChange={(e) => setSelectedFieldId(e.target.value)}
            className="w-full px-3 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent text-xs"
          >
            {(fieldsQ.data?.items ?? []).length === 0 ? (
              <option value="">No fields created yet</option>
            ) : (
              (fieldsQ.data?.items ?? []).map((f) => (
                <option key={f.id} value={f.id}>
                  {f.name} ({f.current_crop || "unassigned"} - {f.area_hectares} ha)
                </option>
              ))
            )}
          </select>
          {featuresQ.data ? (
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-2 text-xs">
              {Object.entries(featuresQ.data.features).map(([k, v]) => (
                <div key={k} className="p-2 rounded-lg bg-slate-50 dark:bg-slate-800/70">
                  <div className="text-[10px] text-slate-500 truncate">{k}</div>
                  <div className="font-semibold">{String(v)}</div>
                </div>
              ))}
            </div>
          ) : (
            <div className="text-xs text-slate-500 py-4">
              Select a field and click Materialize Vector to compute versioned soil/NDVI/weather/IoT features.
            </div>
          )}
        </div>
      </div>

      {/* Airflow DAG Pipeline Orchestrator + Kafka Stream Console */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="p-5 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 space-y-3">
          <h3 className="font-semibold text-sm flex items-center gap-1.5">
            <Workflow className="w-4 h-4 text-emerald-600" /> Airflow DAGs & Pipeline Recovery
          </h3>
          <div className="space-y-2">
            {dags.map((dag) => (
              <div
                key={dag.dag_id}
                className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/60 flex items-center justify-between gap-2"
              >
                <div>
                  <div className="font-medium text-xs">{dag.dag_id}</div>
                  <div className="text-[11px] text-slate-500">
                    Cron: {dag.schedule} | Tasks: {dag.tasks.join(" -> ")}
                  </div>
                </div>
                <button
                  onClick={() => runDagMut.mutate(dag.dag_id)}
                  className="px-2.5 py-1 rounded-lg bg-emerald-600 text-white text-xs flex items-center gap-1"
                >
                  <Play className="w-3 h-3" /> Run DAG
                </button>
              </div>
            ))}
          </div>
          {runs.length > 0 && (
            <div className="space-y-1.5 pt-2 border-t border-slate-200 dark:border-slate-800">
              <div className="text-[11px] font-medium text-slate-500">Recent Pipeline Executions</div>
              {runs.slice(0, 4).map((r) => (
                <div key={r.id} className="flex items-center justify-between text-xs py-1">
                  <span>
                    <span className="font-medium">{r.dag_id}</span>{" "}
                    <span
                      className={`px-1.5 py-0.5 rounded text-[10px] ${
                        r.status === "succeeded"
                          ? "bg-emerald-100 text-emerald-700"
                          : "bg-rose-100 text-rose-700"
                      }`}
                    >
                      {r.status}
                    </span>{" "}
                    <span className="text-[11px] text-slate-400">({r.trigger_type})</span>
                  </span>
                  <button
                    onClick={() => retryRunMut.mutate(r.id)}
                    className="text-xs text-sky-600 hover:underline flex items-center gap-1"
                  >
                    <RefreshCw className="w-3 h-3" /> Retry
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="p-5 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="font-semibold text-sm flex items-center gap-1.5">
              <Activity className="w-4 h-4 text-sky-500" /> Kafka Stream Partitions & Consumer Lag
            </h3>
            <div className="flex gap-2">
              <button
                onClick={() => produceStreamMut.mutate()}
                className="px-2.5 py-1 rounded-lg bg-sky-600 text-white text-xs"
              >
                Produce Event
              </button>
              <button
                onClick={() => consumeStreamMut.mutate()}
                className="px-2.5 py-1 rounded-lg border border-slate-300 dark:border-slate-700 text-xs"
              >
                Consume Group
              </button>
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3 text-xs">
            <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/60">
              <div className="text-slate-500">Topic</div>
              <div className="font-semibold mt-0.5">{streamMetricsQ.data?.topic ?? "iot.telemetry"}</div>
            </div>
            <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/60">
              <div className="text-slate-500">Partitions</div>
              <div className="font-semibold mt-0.5">{streamMetricsQ.data?.partitions ?? 4}</div>
            </div>
            <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/60">
              <div className="text-slate-500">Total Committed Offset</div>
              <div className="font-semibold mt-0.5">{streamMetricsQ.data?.total_committed ?? 0}</div>
            </div>
            <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/60">
              <div className="text-slate-500">Dead-Letter Queue</div>
              <div className="font-semibold mt-0.5">{streamMetricsQ.data?.dlq_messages ?? 0}</div>
            </div>
          </div>

          {/* SVG Data Lineage Visualization */}
          <div className="pt-2 border-t border-slate-200 dark:border-slate-800">
            <div className="text-xs font-medium flex items-center gap-1.5 mb-2">
              <GitBranch className="w-3.5 h-3.5 text-emerald-600" /> Dataset Lineage & Provenance Graph
            </div>
            {edges.length === 0 ? (
              <div className="text-xs text-slate-500">
                Ingest and promote a Bronze partition to generate Bronze -&gt; Silver lineage edges.
              </div>
            ) : (
              <div className="overflow-x-auto">
                <svg viewBox="0 0 560 120" className="w-full h-28 bg-slate-50 dark:bg-slate-950 rounded-xl p-2">
                  {nodes.slice(0, 6).map((node, idx) => {
                    const x = 15 + (idx % 3) * 185;
                    const y = 18 + Math.floor(idx / 3) * 55;
                    return (
                      <g key={node}>
                        <rect x={x} y={y} width={160} height={32} rx={8} fill="#10b981" fillOpacity={0.16} stroke="#10b981" />
                        <text x={x + 8} y={y + 20} fontSize={10} fill="currentColor">
                          {node.length > 24 ? `${node.slice(0, 22)}..` : node}
                        </text>
                      </g>
                    );
                  })}
                </svg>
                <div className="mt-1 space-y-1">
                  {edges.slice(0, 3).map((e) => (
                    <div key={e.id} className="text-[11px] text-slate-500">
                      {e.source} -&gt; {e.target} ({e.transformation})
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Medallion Data Lake Partitions Table */}
      <div className="p-5 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
        <h3 className="font-semibold text-sm mb-3">Medallion Data Lake Partitions (Bronze / Silver / Gold)</h3>
        {partitions.length === 0 ? (
          <div className="text-xs text-slate-500">No lake partitions cataloged yet. Click &ldquo;Ingest Bronze Batch&rdquo; above.</div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="text-left text-slate-500 border-b border-slate-200 dark:border-slate-800">
                  <th className="py-2 pr-3">Zone</th>
                  <th className="py-2 pr-3">Domain</th>
                  <th className="py-2 pr-3">Version</th>
                  <th className="py-2 pr-3">Partition Key</th>
                  <th className="py-2 pr-3">Rows</th>
                  <th className="py-2 pr-3">SHA-256</th>
                  <th className="py-2">Action</th>
                </tr>
              </thead>
              <tbody>
                {partitions.slice(0, 8).map((p) => (
                  <tr key={p.id} className="border-b border-slate-100 dark:border-slate-800/60">
                    <td className="py-2 pr-3 uppercase font-semibold">{p.zone}</td>
                    <td className="py-2 pr-3">{p.domain}</td>
                    <td className="py-2 pr-3">{p.version}</td>
                    <td className="py-2 pr-3 font-mono text-[11px]">{p.partition_key}</td>
                    <td className="py-2 pr-3">{p.row_count}</td>
                    <td className="py-2 pr-3 font-mono text-[11px]">{p.checksum_sha256.slice(0, 12)}</td>
                    <td className="py-2">
                      {p.zone === "bronze" && (
                        <button
                          onClick={() => promoteMut.mutate(p.id)}
                          className="text-emerald-600 hover:underline font-medium"
                        >
                          Promote to Silver
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
};
