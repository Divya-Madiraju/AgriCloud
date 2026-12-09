import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CloudRain, Bug, Droplets, Sprout } from "lucide-react";
import { apiFetch } from "../api/client";
import { ErrorAlert, extractErrorMessage } from "./ErrorAlert";
import type { Field } from "../types/agricloud";

export const AgronomyOpsView: React.FC = () => {
  const qc = useQueryClient();
  const fieldsQ = useQuery({ queryKey: ["fields"], queryFn: () => apiFetch<{ items: Field[] }>("/fields") });
  const weatherQ = useQuery({ queryKey: ["weather"], queryFn: () => apiFetch<{ items: Array<{ id: string; region: string; temperature_c: number; risk_type: string; risk_level: string }> }>("/weather/observations") });
  const irrQ = useQuery({ queryKey: ["irrigation"], queryFn: () => apiFetch<{ items: Array<{ id: string; crop_name: string; et0_mm_day: number; recommended_water_mm: number; duration_minutes: number; rationale: string }> }>("/irrigation/schedules") });
  const fertQ = useQuery({ queryKey: ["fertilizer"], queryFn: () => apiFetch<{ items: Array<{ id: string; crop_name: string; nitrogen_kg_ha: number; phosphorus_kg_ha: number; potassium_kg_ha: number; product_blend: string }> }>("/fertilizer/records") });

  const fields = fieldsQ.data?.items || [];
  const [selectedField, setSelectedField] = useState("");
  const fieldId = selectedField || fields[0]?.id || "";

  const [region, setRegion] = useState("Punjab");
  const [temp, setTemp] = useState("31");
  const [humidity, setHumidity] = useState("64");
  const [rain, setRain] = useState("4");
  const [cropName, setCropName] = useState("wheat");
  const [moisture, setMoisture] = useState("22");
  const [pestResult, setPestResult] = useState<string | null>(null);
  const [diseaseResult, setDiseaseResult] = useState<string | null>(null);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [uploadingImage, setUploadingImage] = useState(false);

  const weatherMut = useMutation({
    mutationFn: () =>
      apiFetch("/weather/observations", {
        method: "POST",
        body: JSON.stringify({ region, temperature_c: Number(temp), humidity_pct: Number(humidity), rainfall_mm: Number(rain) }),
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["weather"] }),
  });

  const irrMut = useMutation({
    mutationFn: () =>
      apiFetch("/irrigation/schedule", {
        method: "POST",
        body: JSON.stringify({
          field_id: fieldId,
          crop_name: cropName,
          temperature_c: Number(temp),
          humidity_pct: Number(humidity),
          soil_moisture_pct: Number(moisture),
          rainfall_forecast_mm: Number(rain),
        }),
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["irrigation"] }),
  });

  const fertMut = useMutation({
    mutationFn: () =>
      apiFetch("/fertilizer/recommend", {
        method: "POST",
        body: JSON.stringify({ field_id: fieldId, crop_name: cropName, target_yield_t_ha: 5.5 }),
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["fertilizer"] }),
  });

  const pestMut = useMutation({
    mutationFn: () =>
      apiFetch<{ pest_species: string; infestation_level: string; ipm_recommendation: string }>("/pests/assess", {
        method: "POST",
        body: JSON.stringify({ field_id: fieldId, crop_name: cropName, trap_count: 16, leaf_damage_pct: 14, humidity_pct: Number(humidity) }),
      }),
    onSuccess: (res) => setPestResult(`${res.pest_species} (${res.infestation_level}): ${res.ipm_recommendation}`),
  });

  const handleImageUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file || !fieldId) return;
    setUploadError(null);
    setUploadingImage(true);
    try {
      const form = new FormData();
      form.append("field_id", fieldId);
      form.append("crop_name", cropName);
      form.append("image", file);
      const res = await apiFetch<{ predicted_disease: string; confidence: number; treatment_plan: string }>("/disease/detect", {
        method: "POST",
        body: form,
      });
      setDiseaseResult(`${res.predicted_disease} (${Math.round(res.confidence * 100)}%): ${res.treatment_plan}`);
    } catch (err) {
      setUploadError(extractErrorMessage(err) || "Disease image upload failed");
    } finally {
      setUploadingImage(false);
      e.target.value = "";
    }
  };

  return (
    <div className="space-y-6">
      <ErrorAlert
        message={uploadError}
        errors={[weatherMut.error, irrMut.error, fertMut.error, pestMut.error]}
      />
      <div className="p-4 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 flex flex-wrap gap-3 items-center">
        <span className="text-xs font-semibold uppercase text-slate-500">Active Field:</span>
        <select value={fieldId} onChange={(e) => setSelectedField(e.target.value)} className="px-3 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm">
          {fields.length === 0 && <option value="">Register a field in Farms tab first</option>}
          {fields.map((f) => <option key={f.id} value={f.id}>{f.name}</option>)}
        </select>
        <input value={cropName} onChange={(e) => setCropName(e.target.value)} placeholder="Crop" className="px-3 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent text-sm w-32" />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
          <h3 className="font-semibold flex items-center gap-2 mb-3"><CloudRain className="w-4 h-4 text-sky-500" /> Weather & Climate Risk</h3>
          <div className="grid grid-cols-4 gap-2 mb-3">
            <input value={region} onChange={(e) => setRegion(e.target.value)} className="px-2 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-transparent text-sm" />
            <input value={temp} onChange={(e) => setTemp(e.target.value)} className="px-2 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-transparent text-sm" />
            <input value={humidity} onChange={(e) => setHumidity(e.target.value)} className="px-2 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-transparent text-sm" />
            <input value={rain} onChange={(e) => setRain(e.target.value)} className="px-2 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-transparent text-sm" />
          </div>
          <button onClick={() => weatherMut.mutate()} disabled={weatherMut.isPending} className="px-4 py-2 rounded-lg bg-sky-600 disabled:opacity-50 text-white text-sm font-medium">Analyze Weather Risk</button>
          <ul className="mt-3 space-y-1 text-xs">
            {(weatherQ.data?.items || []).slice(0, 3).map((w) => (
              <li key={w.id} className="p-2 rounded bg-slate-50 dark:bg-slate-800/70">
                {w.region}: {w.temperature_c}C — Risk: <strong className="uppercase">{w.risk_type} ({w.risk_level})</strong>
              </li>
            ))}
          </ul>
        </div>

        <div className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
          <h3 className="font-semibold flex items-center gap-2 mb-3"><Bug className="w-4 h-4 text-rose-500" /> PyTorch Disease Vision & Pest IPM</h3>
          <div className="space-y-3">
            <label className="block text-xs text-slate-500">
              Upload Leaf Image (PNG/JPG) for PyTorch LeafDiseaseNet
              <input type="file" accept="image/*" onChange={handleImageUpload} disabled={!fieldId || uploadingImage} className="mt-1 block w-full text-xs" />
            </label>
            {diseaseResult && <div className="p-2.5 rounded-lg bg-rose-50 dark:bg-rose-950/40 text-xs">{diseaseResult}</div>}
            <button onClick={() => pestMut.mutate()} disabled={!fieldId} className="px-4 py-2 rounded-lg bg-amber-600 disabled:opacity-50 text-white text-sm font-medium">
              Run Pest Trap Risk Assessment
            </button>
            {pestResult && <div className="p-2.5 rounded-lg bg-amber-50 dark:bg-amber-950/40 text-xs">{pestResult}</div>}
          </div>
        </div>

        <div className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
          <h3 className="font-semibold flex items-center gap-2 mb-3"><Droplets className="w-4 h-4 text-cyan-500" /> Smart Irrigation (ET0 + ML)</h3>
          <div className="flex gap-2 mb-3 items-center">
            <label className="text-xs">Soil Moisture %<input value={moisture} onChange={(e) => setMoisture(e.target.value)} className="ml-2 w-20 px-2 py-1 rounded border border-slate-300 dark:border-slate-700 bg-transparent text-sm" /></label>
            <button onClick={() => irrMut.mutate()} disabled={!fieldId} className="px-4 py-2 rounded-lg bg-cyan-600 disabled:opacity-50 text-white text-sm font-medium">Generate Schedule</button>
          </div>
          {(irrQ.data?.items || []).slice(0, 2).map((s) => (
            <div key={s.id} className="mt-2 p-2.5 rounded bg-slate-50 dark:bg-slate-800/70 text-xs">
              ET0: <strong>{s.et0_mm_day} mm/d</strong> • Apply <strong>{s.recommended_water_mm} mm</strong> ({s.duration_minutes} min) — {s.rationale}
            </div>
          ))}
        </div>

        <div className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
          <h3 className="font-semibold flex items-center gap-2 mb-3"><Sprout className="w-4 h-4 text-emerald-500" /> Fertilizer NPK Planner</h3>
          <button onClick={() => fertMut.mutate()} disabled={!fieldId} className="px-4 py-2 rounded-lg bg-emerald-600 disabled:opacity-50 text-white text-sm font-medium mb-3">Compute NPK Prescription</button>
          {(fertQ.data?.items || []).slice(0, 2).map((f) => (
            <div key={f.id} className="mt-2 p-2.5 rounded bg-slate-50 dark:bg-slate-800/70 text-xs">
              N: <strong>{f.nitrogen_kg_ha}</strong>, P: <strong>{f.phosphorus_kg_ha}</strong>, K: <strong>{f.potassium_kg_ha}</strong> kg/ha — {f.product_blend}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
