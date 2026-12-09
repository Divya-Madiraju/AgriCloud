import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer } from "recharts";
import { MapPin, FlaskConical, Sparkles, PlusCircle } from "lucide-react";
import { apiFetch } from "../api/client";
import { ErrorAlert } from "./ErrorAlert";
import type { CropRecommendation, Farm, Field, SoilSample } from "../types/agricloud";

export const FarmFieldView: React.FC = () => {
  const qc = useQueryClient();
  const [farmName, setFarmName] = useState("Sunrise Precision Farm");
  const [farmRegion, setFarmRegion] = useState("Punjab");
  const [areaHa, setAreaHa] = useState("25");
  const [lat, setLat] = useState("30.901");
  const [lon, setLon] = useState("75.857");

  const [selectedFarmId, setSelectedFarmId] = useState("");
  const [fieldName, setFieldName] = useState("North Block A");
  const [soilType, setSoilType] = useState("alluvial_loam");

  const [selectedFieldId, setSelectedFieldId] = useState("");
  const [nitrogen, setNitrogen] = useState("85");
  const [phosphorus, setPhosphorus] = useState("48");
  const [potassium, setPotassium] = useState("44");
  const [ph, setPh] = useState("6.5");
  const [rain, setRain] = useState("210");
  const [temp, setTemp] = useState("25");
  const [recResult, setRecResult] = useState<CropRecommendation | null>(null);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);

  const farmsQ = useQuery({
    queryKey: ["farms"],
    queryFn: () => apiFetch<{ items: Farm[] }>("/farms"),
  });
  const fieldsQ = useQuery({
    queryKey: ["fields"],
    queryFn: () => apiFetch<{ items: Field[] }>("/fields"),
  });
  const soilQ = useQuery({
    queryKey: ["soil"],
    queryFn: () => apiFetch<{ items: SoilSample[] }>("/soil/samples"),
  });

  const farms = farmsQ.data?.items || [];
  const fields = fieldsQ.data?.items || [];
  const soils = soilQ.data?.items || [];

  const activeFarmId = selectedFarmId || farms[0]?.id || "";
  const activeFieldId = selectedFieldId || fields[0]?.id || "";

  const createFarm = useMutation({
    mutationFn: () =>
      apiFetch<Farm>("/farms", {
        method: "POST",
        body: JSON.stringify({
          name: farmName,
          region: farmRegion,
          total_area_hectares: Number(areaHa),
          latitude: Number(lat),
          longitude: Number(lon),
        }),
      }),
    onSuccess: (f) => {
      setSelectedFarmId(f.id);
      setStatusMsg(`Registered farm '${f.name}'.`);
      qc.invalidateQueries({ queryKey: ["farms"] });
    },
  });

  const createField = useMutation({
    mutationFn: () => {
      const f = farms.find((x) => x.id === activeFarmId);
      const baseLat = f?.latitude ?? 30.9;
      const baseLon = f?.longitude ?? 75.85;
      return apiFetch<Field>("/fields", {
        method: "POST",
        body: JSON.stringify({
          farm_id: activeFarmId,
          name: fieldName,
          soil_type: soilType,
          boundary_geojson: {
            type: "Polygon",
            coordinates: [[
              [baseLon, baseLat],
              [baseLon + 0.004, baseLat],
              [baseLon + 0.004, baseLat + 0.004],
              [baseLon, baseLat + 0.004],
              [baseLon, baseLat],
            ]],
          },
        }),
      });
    },
    onSuccess: (fld) => {
      setSelectedFieldId(fld.id);
      setStatusMsg(`Created field '${fld.name}' (${fld.area_hectares} ha).`);
      qc.invalidateQueries({ queryKey: ["fields"] });
    },
  });

  const submitSoilAndRecommend = useMutation({
    mutationFn: async () => {
      if (activeFieldId) {
        await apiFetch<SoilSample>("/soil/samples", {
          method: "POST",
          body: JSON.stringify({
            field_id: activeFieldId,
            nitrogen_n: Number(nitrogen),
            phosphorus_p: Number(phosphorus),
            potassium_k: Number(potassium),
            ph: Number(ph),
          }),
        });
        qc.invalidateQueries({ queryKey: ["soil"] });
      }
      return apiFetch<CropRecommendation>("/crops/recommend", {
        method: "POST",
        body: JSON.stringify({
          field_id: activeFieldId || undefined,
          nitrogen_n: Number(nitrogen),
          phosphorus_p: Number(phosphorus),
          potassium_k: Number(potassium),
          ph: Number(ph),
          rainfall_mm: Number(rain),
          temperature_c: Number(temp),
          top_k: 4,
        }),
      });
    },
    onSuccess: (res) => {
      setRecResult(res);
      setStatusMsg(`AI recommended '${res.recommended_crop}' (${Math.round(res.confidence * 100)}% confidence).`);
    },
  });

  const importanceData = recResult
    ? Object.entries(recResult.feature_importance).map(([feature, weight]) => ({
        feature,
        weight: Number((weight * 100).toFixed(1)),
      }))
    : [];

  return (
    <div className="space-y-6">
      <ErrorAlert errors={[createFarm.error, createField.error, submitSoilAndRecommend.error]} />
      {statusMsg && (
        <div className="p-3 rounded-xl bg-emerald-50 dark:bg-emerald-950/50 border border-emerald-200 dark:border-emerald-800 text-emerald-800 dark:text-emerald-200 text-sm">
          {statusMsg}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm">
          <h3 className="font-semibold text-base flex items-center gap-2 mb-4">
            <MapPin className="w-4 h-4 text-emerald-600" /> 1. Register Farm & GeoJSON Field
          </h3>
          <div className="grid grid-cols-2 gap-3 mb-3">
            <input value={farmName} onChange={(e) => setFarmName(e.target.value)} placeholder="Farm Name" className="px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent text-sm" />
            <input value={farmRegion} onChange={(e) => setFarmRegion(e.target.value)} placeholder="Region" className="px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent text-sm" />
            <input value={areaHa} onChange={(e) => setAreaHa(e.target.value)} placeholder="Area (ha)" className="px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent text-sm" />
            <div className="grid grid-cols-2 gap-2">
              <input value={lat} onChange={(e) => setLat(e.target.value)} placeholder="Lat" className="px-2 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent text-sm" />
              <input value={lon} onChange={(e) => setLon(e.target.value)} placeholder="Lon" className="px-2 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent text-sm" />
            </div>
          </div>
          <button
            onClick={() => createFarm.mutate()}
            disabled={createFarm.isPending}
            className="px-4 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white text-sm font-medium inline-flex items-center gap-1.5"
          >
            <PlusCircle className="w-4 h-4" /> Register Farm
          </button>

          <hr className="my-4 border-slate-200 dark:border-slate-800" />

          <div className="grid grid-cols-3 gap-2 mb-3">
            <select
              value={activeFarmId}
              onChange={(e) => setSelectedFarmId(e.target.value)}
              className="px-2 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm"
            >
              {farms.length === 0 && <option value="">No farms yet</option>}
              {farms.map((f) => (
                <option key={f.id} value={f.id}>{f.name}</option>
              ))}
            </select>
            <input value={fieldName} onChange={(e) => setFieldName(e.target.value)} placeholder="Field Name" className="px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent text-sm" />
            <input value={soilType} onChange={(e) => setSoilType(e.target.value)} placeholder="Soil Type" className="px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent text-sm" />
          </div>
          <button
            onClick={() => createField.mutate()}
            disabled={!activeFarmId || createField.isPending}
            className="px-4 py-2 rounded-lg bg-slate-800 dark:bg-slate-700 hover:bg-slate-700 disabled:opacity-50 text-white text-sm font-medium"
          >
            Register GeoJSON Field Polygon
          </button>

          <div className="mt-4 text-xs text-slate-500 dark:text-slate-400">
            Active Farms: <strong>{farms.length}</strong> • Active Fields: <strong>{fields.length}</strong> • Soil Samples: <strong>{soils.length}</strong>
          </div>
        </div>

        <div className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm">
          <h3 className="font-semibold text-base flex items-center gap-2 mb-4">
            <FlaskConical className="w-4 h-4 text-amber-600" /> 2. Soil Intelligence & AI Crop Recommendation
          </h3>
          <div className="grid grid-cols-3 gap-2 mb-3">
            <select
              value={activeFieldId}
              onChange={(e) => setSelectedFieldId(e.target.value)}
              className="col-span-3 px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm"
            >
              <option value="">Direct Soil Input (or select Field)</option>
              {fields.map((fld) => (
                <option key={fld.id} value={fld.id}>{fld.name} ({fld.area_hectares} ha)</option>
              ))}
            </select>
            <label className="text-xs">N (kg/ha)<input value={nitrogen} onChange={(e) => setNitrogen(e.target.value)} className="w-full mt-1 px-2 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-transparent text-sm" /></label>
            <label className="text-xs">P (kg/ha)<input value={phosphorus} onChange={(e) => setPhosphorus(e.target.value)} className="w-full mt-1 px-2 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-transparent text-sm" /></label>
            <label className="text-xs">K (kg/ha)<input value={potassium} onChange={(e) => setPotassium(e.target.value)} className="w-full mt-1 px-2 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-transparent text-sm" /></label>
            <label className="text-xs">pH<input value={ph} onChange={(e) => setPh(e.target.value)} className="w-full mt-1 px-2 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-transparent text-sm" /></label>
            <label className="text-xs">Rainfall (mm)<input value={rain} onChange={(e) => setRain(e.target.value)} className="w-full mt-1 px-2 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-transparent text-sm" /></label>
            <label className="text-xs">Temp (C)<input value={temp} onChange={(e) => setTemp(e.target.value)} className="w-full mt-1 px-2 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-transparent text-sm" /></label>
          </div>
          <button
            onClick={() => submitSoilAndRecommend.mutate()}
            disabled={submitSoilAndRecommend.isPending}
            className="px-4 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white text-sm font-semibold inline-flex items-center gap-2"
          >
            <Sparkles className="w-4 h-4" /> Analyze Soil & Recommend Crop
          </button>

          {recResult && (
            <div className="mt-4 p-4 rounded-xl bg-slate-50 dark:bg-slate-800/70 border border-slate-200 dark:border-slate-700">
              <div className="flex items-center justify-between">
                <div>
                  <div className="text-xs uppercase tracking-wider text-slate-500">Top AI Recommendation</div>
                  <div className="text-2xl font-bold capitalize text-emerald-600 dark:text-emerald-400">
                    {recResult.recommended_crop}
                  </div>
                </div>
                <div className="text-right">
                  <div className="text-lg font-bold">{(recResult.confidence * 100).toFixed(1)}%</div>
                  <div className="text-[11px] text-slate-500">{recResult.model_version}</div>
                </div>
              </div>
              <div className="mt-3 h-40">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={importanceData}>
                    <XAxis dataKey="feature" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar dataKey="weight" fill="#16a34a" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
              <div className="text-[11px] text-slate-500 mt-1">Provenance: {recResult.dataset_provenance}</div>
            </div>
          )}
        </div>
      </div>

      {soils.length > 0 && (
        <div className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
          <h3 className="font-semibold mb-3 text-sm">Recent Soil Diagnostics</h3>
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="text-xs uppercase text-slate-500 border-b border-slate-200 dark:border-slate-800">
                <tr>
                  <th className="py-2">NPK</th>
                  <th className="py-2">pH</th>
                  <th className="py-2">Fertility Class</th>
                  <th className="py-2">Suitability Score</th>
                </tr>
              </thead>
              <tbody>
                {soils.slice(0, 6).map((s) => (
                  <tr key={s.id} className="border-b border-slate-100 dark:border-slate-800/60">
                    <td className="py-2">{s.nitrogen_n}/{s.phosphorus_p}/{s.potassium_k}</td>
                    <td className="py-2">{s.ph}</td>
                    <td className="py-2 capitalize font-medium">{s.fertility_class}</td>
                    <td className="py-2">{s.suitability_score}/100</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
};
