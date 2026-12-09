import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer, Legend } from "recharts";
import { Satellite, AlertTriangle, Layers } from "lucide-react";
import { apiFetch } from "../api/client";
import { ErrorAlert } from "./ErrorAlert";
import type { Field } from "../types/agricloud";

interface SeriesPoint {
  id: string;
  captured_at: string;
  ndvi: number;
  evi: number;
  ndwi: number;
  stress_index: number;
  ndvi_delta: number;
  is_anomaly: boolean;
}

export const SatelliteAnalyticsView: React.FC = () => {
  const qc = useQueryClient();
  const fieldsQ = useQuery({ queryKey: ["fields"], queryFn: () => apiFetch<{ items: Field[] }>("/fields") });
  const fields = fieldsQ.data?.items || [];
  const [selectedField, setSelectedField] = useState("");
  const fieldId = selectedField || fields[0]?.id || "";

  const tsQ = useQuery({
    queryKey: ["sat-ts", fieldId],
    enabled: Boolean(fieldId),
    queryFn: () =>
      apiFetch<{
        observation_count: number;
        ndvi_mean: number;
        latest_ndvi: number | null;
        ndvi_delta: number;
        anomaly_count: number;
        health_status?: string;
        series: SeriesPoint[];
      }>(`/satellite/fields/${fieldId}/timeseries`),
  });

  const compareQ = useQuery({
    queryKey: ["sat-compare"],
    queryFn: () =>
      apiFetch<
        Array<{
          field_id: string;
          field_name: string;
          area_hectares: number;
          current_crop: string | null;
          latest_ndvi: number | null;
          stress_index: number | null;
          land_cover_class: string;
        }>
      >("/satellite/geospatial/compare"),
  });

  const batchMut = useMutation({
    mutationFn: () =>
      apiFetch(`/satellite/fields/${fieldId}/batch-ingest`, {
        method: "POST",
        body: JSON.stringify([
          { red_band: 0.08, nir_band: 0.52, blue_band: 0.05, swir_band: 0.21 },
          { red_band: 0.09, nir_band: 0.49, blue_band: 0.05, swir_band: 0.22 },
          { red_band: 0.14, nir_band: 0.41, blue_band: 0.06, swir_band: 0.26 },
        ]),
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["sat-ts", fieldId] });
      qc.invalidateQueries({ queryKey: ["sat-compare"] });
    },
  });

  const chartData = (tsQ.data?.series || []).map((pt, idx) => ({
    obs: `#${idx + 1}`,
    ndvi: pt.ndvi,
    evi: pt.evi,
    ndwi: pt.ndwi,
  }));

  return (
    <div className="space-y-6">
      <ErrorAlert errors={[fieldsQ.error, tsQ.error, compareQ.error, batchMut.error]} />
      <div className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
        <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
          <h3 className="font-semibold flex items-center gap-2">
            <Satellite className="w-4 h-4 text-emerald-500" /> Satellite Vegetation Time-Series & Anomaly Analytics
          </h3>
          <div className="flex items-center gap-2">
            <select
              value={fieldId}
              onChange={(e) => setSelectedField(e.target.value)}
              className="px-3 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-xs"
            >
              {fields.length === 0 && <option value="">Register a field first</option>}
              {fields.map((f) => (
                <option key={f.id} value={f.id}>{f.name}</option>
              ))}
            </select>
            <button
              onClick={() => batchMut.mutate()}
              disabled={!fieldId || batchMut.isPending}
              className="px-3 py-1.5 rounded-lg bg-emerald-600 disabled:opacity-50 text-white text-xs font-medium"
            >
              Ingest 3-Scene Series
            </button>
          </div>
        </div>

        <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mb-4">
          <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/70">
            <div className="text-[11px] text-slate-500">Mean NDVI</div>
            <div className="text-xl font-bold">{tsQ.data?.ndvi_mean ?? 0}</div>
          </div>
          <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/70">
            <div className="text-[11px] text-slate-500">Latest NDVI</div>
            <div className="text-xl font-bold text-emerald-600">{tsQ.data?.latest_ndvi ?? "—"}</div>
          </div>
          <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/70">
            <div className="text-[11px] text-slate-500">Period Delta</div>
            <div className="text-xl font-bold">{tsQ.data?.ndvi_delta ?? 0}</div>
          </div>
          <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/70">
            <div className="text-[11px] text-slate-500 flex items-center gap-1">
              <AlertTriangle className="w-3 h-3 text-amber-500" /> Anomalies
            </div>
            <div className="text-xl font-bold text-amber-500">{tsQ.data?.anomaly_count ?? 0}</div>
          </div>
        </div>

        <div className="h-56">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={chartData}>
              <XAxis dataKey="obs" tick={{ fontSize: 11 }} />
              <YAxis domain={[-0.5, 1]} tick={{ fontSize: 11 }} />
              <Tooltip />
              <Legend />
              <Line type="monotone" dataKey="ndvi" stroke="#16a34a" strokeWidth={2} />
              <Line type="monotone" dataKey="evi" stroke="#0284c7" strokeWidth={2} />
              <Line type="monotone" dataKey="ndwi" stroke="#f59e0b" strokeWidth={2} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
        <h3 className="font-semibold flex items-center gap-2 mb-3">
          <Layers className="w-4 h-4 text-sky-500" /> Cross-Field Vegetation Health Comparison
        </h3>
        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead className="uppercase text-slate-500 border-b border-slate-200 dark:border-slate-800">
              <tr>
                <th className="py-2">Field</th>
                <th className="py-2">Area (ha)</th>
                <th className="py-2">Latest NDVI</th>
                <th className="py-2">Stress Index</th>
                <th className="py-2">Classification</th>
              </tr>
            </thead>
            <tbody>
              {(compareQ.data || []).map((row) => (
                <tr key={row.field_id} className="border-b border-slate-100 dark:border-slate-800/60">
                  <td className="py-2 font-medium">{row.field_name}</td>
                  <td className="py-2">{row.area_hectares}</td>
                  <td className="py-2 font-semibold text-emerald-600">{row.latest_ndvi ?? "—"}</td>
                  <td className="py-2">{row.stress_index ?? "—"}</td>
                  <td className="py-2 capitalize">{row.land_cover_class.replace(/_/g, " ")}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
