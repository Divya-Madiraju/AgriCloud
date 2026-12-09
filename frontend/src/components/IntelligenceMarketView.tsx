import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer } from "recharts";
import { Satellite, TrendingUp, Package, Landmark } from "lucide-react";
import { apiFetch } from "../api/client";
import { ErrorAlert } from "./ErrorAlert";
import type { Field } from "../types/agricloud";

export const IntelligenceMarketView: React.FC = () => {
  const qc = useQueryClient();
  const fieldsQ = useQuery({ queryKey: ["fields"], queryFn: () => apiFetch<{ items: Field[] }>("/fields") });
  const fieldId = fieldsQ.data?.items?.[0]?.id || "";

  const [commodity, setCommodity] = useState("wheat");
  const forecastQ = useQuery({
    queryKey: ["market-forecast", commodity],
    queryFn: () => apiFetch<{ forecast: Array<{ day_offset: number; predicted_price_usd: number }> }>(`/market/forecast/${commodity}?horizon_days=14`),
  });
  const satQ = useQuery({
    queryKey: ["satellite"],
    queryFn: () => apiFetch<{ items: Array<{ id: string; ndvi: number; evi: number; stress_index: number; land_cover_class: string }> }>("/satellite/observations"),
  });
  const yieldQ = useQuery({
    queryKey: ["yield"],
    queryFn: () => apiFetch<{ items: Array<{ id: string; crop_name: string; predicted_yield_t_ha: number; confidence_low_t_ha: number; confidence_high_t_ha: number; estimated_harvest_days: number }> }>("/yield/predictions"),
  });
  const financeQ = useQuery({
    queryKey: ["finance"],
    queryFn: () => apiFetch<{ total_income_usd: number; total_expense_usd: number; net_margin_usd: number }>("/finance/summary"),
  });
  const subsidiesQ = useQuery({
    queryKey: ["subsidies"],
    queryFn: () => apiFetch<Array<{ id: string; code: string; title: string; max_grant_amount: number }>>("/subsidies/schemes"),
  });

  const satMut = useMutation({
    mutationFn: () => apiFetch("/satellite/observations", { method: "POST", body: JSON.stringify({ field_id: fieldId, red_band: 0.08, nir_band: 0.52 }) }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["satellite"] }),
  });

  const yieldMut = useMutation({
    mutationFn: () => apiFetch("/yield/predict", { method: "POST", body: JSON.stringify({ field_id: fieldId, crop_name: commodity, ndvi_mean: 0.71 }) }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["yield"] }),
  });

  const txMut = useMutation({
    mutationFn: () => apiFetch("/finance/transactions", { method: "POST", body: JSON.stringify({ tx_type: "income", category: "grain_sale", amount: 4200, description: `${commodity} forward contract` }) }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["finance"] }),
  });

  return (
    <div className="space-y-6">
      <ErrorAlert errors={[fieldsQ.error, satQ.error, yieldQ.error, financeQ.error, satMut.error, yieldMut.error, txMut.error]} />
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
          <div className="flex items-center justify-between mb-3">
            <h3 className="font-semibold flex items-center gap-2"><Satellite className="w-4 h-4 text-emerald-500" /> Satellite NDVI & Yield Forecast</h3>
            <div className="flex gap-2">
              <button onClick={() => satMut.mutate()} disabled={!fieldId} className="px-3 py-1.5 rounded-lg bg-emerald-600 disabled:opacity-50 text-white text-xs font-medium">Compute NDVI</button>
              <button onClick={() => yieldMut.mutate()} disabled={!fieldId} className="px-3 py-1.5 rounded-lg bg-indigo-600 disabled:opacity-50 text-white text-xs font-medium">Predict Yield</button>
            </div>
          </div>
          {(satQ.data?.items || []).slice(0, 2).map((s) => (
            <div key={s.id} className="p-2.5 rounded-lg bg-slate-50 dark:bg-slate-800/70 text-xs mb-2">
              NDVI: <strong>{s.ndvi}</strong> • EVI: <strong>{s.evi}</strong> • Class: <strong>{s.land_cover_class}</strong>
            </div>
          ))}
          {(yieldQ.data?.items || []).slice(0, 2).map((y) => (
            <div key={y.id} className="p-2.5 rounded-lg bg-indigo-50 dark:bg-indigo-950/40 text-xs mb-2">
              {y.crop_name}: <strong>{y.predicted_yield_t_ha} t/ha</strong> (CI: {y.confidence_low_t_ha}–{y.confidence_high_t_ha}) • Harvest in ~{y.estimated_harvest_days}d
            </div>
          ))}
        </div>

        <div className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
          <div className="flex items-center justify-between mb-3">
            <h3 className="font-semibold flex items-center gap-2"><TrendingUp className="w-4 h-4 text-amber-500" /> 14-Day Commodity Price Forecast</h3>
            <select value={commodity} onChange={(e) => setCommodity(e.target.value)} className="px-2 py-1 rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-xs">
              <option value="wheat">Wheat</option>
              <option value="rice">Rice</option>
              <option value="maize">Maize</option>
              <option value="soybean">Soybean</option>
              <option value="cotton">Cotton</option>
            </select>
          </div>
          <div className="h-48">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={forecastQ.data?.forecast || []}>
                <XAxis dataKey="day_offset" tick={{ fontSize: 11 }} />
                <YAxis domain={["auto", "auto"]} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Line type="monotone" dataKey="predicted_price_usd" stroke="#f59e0b" strokeWidth={2} dot={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
          <div className="flex items-center justify-between mb-3">
            <h3 className="font-semibold flex items-center gap-2"><Package className="w-4 h-4 text-emerald-500" /> Farm Finance Ledger</h3>
            <button onClick={() => txMut.mutate()} className="px-3 py-1.5 rounded-lg bg-emerald-600 text-white text-xs font-medium">+ Record Sale ($4,200)</button>
          </div>
          <div className="grid grid-cols-3 gap-3 text-center">
            <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/70">
              <div className="text-xs text-slate-500">Income</div>
              <div className="text-lg font-bold text-emerald-600">${financeQ.data?.total_income_usd ?? 0}</div>
            </div>
            <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/70">
              <div className="text-xs text-slate-500">Expense</div>
              <div className="text-lg font-bold text-rose-500">${financeQ.data?.total_expense_usd ?? 0}</div>
            </div>
            <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/70">
              <div className="text-xs text-slate-500">Net Margin</div>
              <div className="text-lg font-bold">${financeQ.data?.net_margin_usd ?? 0}</div>
            </div>
          </div>
        </div>

        <div className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
          <h3 className="font-semibold flex items-center gap-2 mb-3"><Landmark className="w-4 h-4 text-violet-500" /> Government Schemes & Subsidies</h3>
          <div className="space-y-2">
            {(subsidiesQ.data || []).map((sub) => (
              <div key={sub.id} className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/70 flex justify-between items-center text-xs">
                <div>
                  <div className="font-semibold">{sub.title}</div>
                  <div className="text-slate-500">{sub.code}</div>
                </div>
                <span className="font-bold text-emerald-600">Up to ${sub.max_grant_amount}</span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};
