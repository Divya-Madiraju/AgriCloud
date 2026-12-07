import React, { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer } from "recharts";
import { Building2, TrendingUp, PackageCheck, CloudLightning } from "lucide-react";
import { apiFetch } from "../api/client";

export const EnterprisePortfolioView: React.FC = () => {
  const [areaInput, setAreaInput] = useState("40");

  const portfolioQ = useQuery({
    queryKey: ["ent-portfolio"],
    queryFn: () =>
      apiFetch<{
        farm_count: number;
        field_count: number;
        total_area_hectares: number;
        mean_ndvi: number | null;
        mean_soil_suitability: number | null;
        financials: { total_income_usd: number; total_expense_usd: number; net_margin_usd: number; portfolio_roi_pct: number };
      }>("/enterprise/portfolio"),
  });

  const compareQ = useQuery({
    queryKey: ["ent-farms-compare"],
    queryFn: () =>
      apiFetch<
        Array<{
          farm_id: string;
          farm_name: string;
          region: string;
          area_hectares: number;
          performance_score: number;
          net_margin_usd: number;
        }>
      >("/enterprise/farms/compare"),
  });

  const supplyQ = useQuery({
    queryKey: ["ent-supply-opt"],
    queryFn: () =>
      apiFetch<{
        total_inventory_value_usd: number;
        low_stock_sku_count: number;
        reorder_recommendations: Array<{ sku: string; name: string; days_of_cover: number; suggested_order_qty: number; estimated_cost_usd: number }>;
      }>("/enterprise/supply-optimization"),
  });

  const weatherRiskQ = useQuery({
    queryKey: ["ent-weather-risk"],
    queryFn: () =>
      apiFetch<{
        observation_count: number;
        high_risk_events: number;
        regional_summary: Array<{ region: string; observations: number; avg_temp_c: number; high_risk_count: number }>;
      }>("/enterprise/weather-risk-summary"),
  });

  const profMut = useMutation({
    mutationFn: () =>
      apiFetch<{
        recommended_most_profitable_crop: string;
        scenarios: Array<{ crop: string; expected_yield_t_ha: number; forecast_price_usd_t: number; net_profit_usd: number; roi_pct: number }>;
      }>("/enterprise/profitability-forecast", {
        method: "POST",
        body: JSON.stringify({ area_hectares: Number(areaInput) || 25 }),
      }),
  });

  const p = portfolioQ.data;
  const farms = compareQ.data || [];

  return (
    <div className="space-y-6">
      {portfolioQ.isError && (
        <div role="alert" className="p-3 rounded-xl bg-rose-50 dark:bg-rose-950/50 text-rose-700 dark:text-rose-200 text-xs">
          Failed to load portfolio metrics.
        </div>
      )}

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="p-4 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
          <div className="text-xs text-slate-500">Portfolio Farms / Area</div>
          <div className="text-2xl font-bold mt-1">{p?.farm_count ?? 0} / {p?.total_area_hectares ?? 0} ha</div>
        </div>
        <div className="p-4 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
          <div className="text-xs text-slate-500">Mean Portfolio NDVI</div>
          <div className="text-2xl font-bold mt-1 text-emerald-600">{p?.mean_ndvi ?? "—"}</div>
        </div>
        <div className="p-4 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
          <div className="text-xs text-slate-500">Net Margin</div>
          <div className="text-2xl font-bold mt-1">${p?.financials.net_margin_usd ?? 0}</div>
        </div>
        <div className="p-4 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
          <div className="text-xs text-slate-500">Portfolio ROI</div>
          <div className="text-2xl font-bold mt-1 text-amber-500">{p?.financials.portfolio_roi_pct ?? 0}%</div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
          <h3 className="font-semibold flex items-center gap-2 mb-3">
            <Building2 className="w-4 h-4 text-emerald-500" /> Multi-Farm Performance Score Comparison
          </h3>
          {farms.length === 0 ? (
            <div className="text-xs text-slate-500 py-8 text-center">No farms registered in this organization yet.</div>
          ) : (
            <div className="h-52">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={farms}>
                  <XAxis dataKey="farm_name" tick={{ fontSize: 11 }} />
                  <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="performance_score" fill="#16a34a" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        <div className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
          <div className="flex items-center justify-between mb-3">
            <h3 className="font-semibold flex items-center gap-2"><TrendingUp className="w-4 h-4 text-amber-500" /> Crop Profitability Forecaster</h3>
            <div className="flex gap-2 items-center">
              <input value={areaInput} onChange={(e) => setAreaInput(e.target.value)} className="w-20 px-2 py-1 rounded border border-slate-300 dark:border-slate-700 bg-transparent text-xs" />
              <button onClick={() => profMut.mutate()} className="px-3 py-1.5 rounded-lg bg-amber-600 text-white text-xs font-medium">Run Forecast</button>
            </div>
          </div>
          {profMut.data ? (
            <div className="space-y-2 text-xs">
              <div>Top Crop: <strong className="capitalize text-emerald-600">{profMut.data.recommended_most_profitable_crop}</strong></div>
              <table className="w-full text-left">
                <thead className="text-slate-500 border-b border-slate-200 dark:border-slate-800">
                  <tr><th className="py-1">Crop</th><th className="py-1">Price/t</th><th className="py-1">Net Profit</th><th className="py-1">ROI</th></tr>
                </thead>
                <tbody>
                  {profMut.data.scenarios.map((s) => (
                    <tr key={s.crop} className="border-b border-slate-100 dark:border-slate-800/60">
                      <td className="py-1 capitalize font-medium">{s.crop}</td>
                      <td className="py-1">${s.forecast_price_usd_t}</td>
                      <td className="py-1">${s.net_profit_usd}</td>
                      <td className="py-1">{s.roi_pct}%</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <div className="text-xs text-slate-500 py-8 text-center">Click Run Forecast to rank crop profitability using live yield & market ML models.</div>
          )}
        </div>

        <div className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
          <h3 className="font-semibold flex items-center gap-2 mb-3"><PackageCheck className="w-4 h-4 text-sky-500" /> Supply Chain Reorder Optimization</h3>
          <div className="text-xs text-slate-500 mb-2">
            Inventory Value: <strong>${supplyQ.data?.total_inventory_value_usd ?? 0}</strong> • Low Stock SKUs: <strong>{supplyQ.data?.low_stock_sku_count ?? 0}</strong>
          </div>
          {(supplyQ.data?.reorder_recommendations || []).map((r) => (
            <div key={r.sku} className="p-2 rounded bg-slate-50 dark:bg-slate-800/70 text-xs flex justify-between mb-1">
              <span>{r.sku} ({r.days_of_cover}d cover)</span>
              <span className="font-semibold text-amber-600">Order {r.suggested_order_qty} (${r.estimated_cost_usd})</span>
            </div>
          ))}
        </div>

        <div className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
          <h3 className="font-semibold flex items-center gap-2 mb-3"><CloudLightning className="w-4 h-4 text-rose-500" /> Regional Weather-Risk Exposure</h3>
          <div className="text-xs text-slate-500 mb-2">
            Total Observations: <strong>{weatherRiskQ.data?.observation_count ?? 0}</strong> • High-Risk Events: <strong className="text-rose-500">{weatherRiskQ.data?.high_risk_events ?? 0}</strong>
          </div>
          {(weatherRiskQ.data?.regional_summary || []).map((reg) => (
            <div key={reg.region} className="p-2 rounded bg-slate-50 dark:bg-slate-800/70 text-xs flex justify-between mb-1">
              <span>{reg.region} ({reg.avg_temp_c}°C avg)</span>
              <span>{reg.high_risk_count} high-risk</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
