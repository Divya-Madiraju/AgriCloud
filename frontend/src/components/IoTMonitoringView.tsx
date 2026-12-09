import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer } from "recharts";
import { Radio, Droplets, BatteryWarning, Activity } from "lucide-react";
import { apiFetch } from "../api/client";
import { ErrorAlert } from "./ErrorAlert";
import type { Field } from "../types/agricloud";

export const IoTMonitoringView: React.FC = () => {
  const qc = useQueryClient();
  const fieldsQ = useQuery({ queryKey: ["fields"], queryFn: () => apiFetch<{ items: Field[] }>("/fields") });
  const fields = fieldsQ.data?.items || [];
  const [selectedField, setSelectedField] = useState("");
  const fieldId = selectedField || fields[0]?.id || "";

  const devicesQ = useQuery({
    queryKey: ["iot-devices"],
    queryFn: () =>
      apiFetch<Array<{ id: string; field_id: string; device_uid: string; device_type: string; battery_pct: number; status: string }>>(
        "/iot/devices"
      ),
  });

  const summaryQ = useQuery({
    queryKey: ["iot-summary", fieldId],
    enabled: Boolean(fieldId),
    queryFn: () =>
      apiFetch<{
        device_count: number;
        online_devices: number;
        low_battery_devices: number;
        anomaly_count: number;
        averages: { soil_moisture_pct: number; temperature_c: number; humidity_pct: number };
        irrigation_recommendation: { recommended_water_mm: number; duration_minutes: number; rationale: string };
        recent_readings: Array<{ id: string; metric_name: string; metric_value: number; unit: string; is_anomaly: boolean }>;
      }>(`/iot/fields/${fieldId}/summary`),
  });

  const devMut = useMutation({
    mutationFn: () =>
      apiFetch("/iot/devices", {
        method: "POST",
        body: JSON.stringify({
          field_id: fieldId,
          device_uid: `NODE-${Date.now().toString().slice(-5)}`,
          device_type: "multi_probe",
        }),
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["iot-devices"] });
      qc.invalidateQueries({ queryKey: ["iot-summary", fieldId] });
    },
  });

  const simBatchMut = useMutation({
    mutationFn: () => {
      const targetDev = (devicesQ.data || []).find((d) => d.field_id === fieldId) || devicesQ.data?.[0];
      if (!targetDev) {
        return Promise.reject(new Error("Provision an IoT device before ingesting telemetry."));
      }
      return apiFetch("/iot/telemetry/batch", {
        method: "POST",
        body: JSON.stringify([
          { device_id: targetDev.id, metric_name: "soil_moisture", metric_value: 17.5, unit: "%" },
          { device_id: targetDev.id, metric_name: "temperature", metric_value: 29.4, unit: "C" },
          { device_id: targetDev.id, metric_name: "humidity", metric_value: 56.0, unit: "%" },
        ]),
      });
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["iot-summary", fieldId] });
      qc.invalidateQueries({ queryKey: ["notifications"] });
    },
  });

  const chartData = (summaryQ.data?.recent_readings || [])
    .slice(0, 10)
    .reverse()
    .map((r, i) => ({ label: `${r.metric_name.slice(0, 5)}#${i + 1}`, value: r.metric_value }));

  return (
    <div className="space-y-6">
      <ErrorAlert errors={[fieldsQ.error, devicesQ.error, summaryQ.error, devMut.error, simBatchMut.error]} />
      <div className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
        <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
          <h3 className="font-semibold flex items-center gap-2">
            <Radio className="w-4 h-4 text-sky-500" /> Real-Time Field IoT & Sensor Anomaly Console
          </h3>
          <div className="flex flex-wrap gap-2">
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
            <button onClick={() => devMut.mutate()} disabled={!fieldId || devMut.isPending} className="px-3 py-1.5 rounded-lg bg-sky-600 disabled:opacity-50 text-white text-xs font-medium">
              + Provision Sensor
            </button>
            <button onClick={() => simBatchMut.mutate()} disabled={!devicesQ.data?.length || simBatchMut.isPending} className="px-3 py-1.5 rounded-lg bg-emerald-600 disabled:opacity-50 text-white text-xs font-medium">
              Ingest Sensor Batch
            </button>
          </div>
        </div>

        <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mb-4">
          <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/70">
            <div className="text-[11px] text-slate-500">Avg Soil Moisture</div>
            <div className="text-xl font-bold text-cyan-600">{summaryQ.data?.averages.soil_moisture_pct ?? 0}%</div>
          </div>
          <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/70">
            <div className="text-[11px] text-slate-500">Avg Temperature</div>
            <div className="text-xl font-bold">{summaryQ.data?.averages.temperature_c ?? 0}°C</div>
          </div>
          <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/70">
            <div className="text-[11px] text-slate-500 flex items-center gap-1"><Activity className="w-3 h-3 text-rose-500" /> Anomalies</div>
            <div className="text-xl font-bold text-rose-500">{summaryQ.data?.anomaly_count ?? 0}</div>
          </div>
          <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/70">
            <div className="text-[11px] text-slate-500 flex items-center gap-1"><BatteryWarning className="w-3 h-3 text-amber-500" /> Low Battery</div>
            <div className="text-xl font-bold">{summaryQ.data?.low_battery_devices ?? 0}</div>
          </div>
        </div>

        {summaryQ.data?.irrigation_recommendation && (
          <div className="p-3.5 rounded-xl bg-cyan-50 dark:bg-cyan-950/40 border border-cyan-200 dark:border-cyan-800 text-xs mb-4 flex items-center gap-2">
            <Droplets className="w-4 h-4 text-cyan-600 shrink-0" />
            <span>
              <strong>Live Auto-Irrigation Advice:</strong> Apply{" "}
              <strong>{summaryQ.data.irrigation_recommendation.recommended_water_mm} mm</strong> (
              {summaryQ.data.irrigation_recommendation.duration_minutes} min) — {summaryQ.data.irrigation_recommendation.rationale}
            </span>
          </div>
        )}

        <div className="h-48">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={chartData}>
              <XAxis dataKey="label" tick={{ fontSize: 11 }} />
              <YAxis tick={{ fontSize: 11 }} />
              <Tooltip />
              <Bar dataKey="value" fill="#0284c7" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>
    </div>
  );
};
