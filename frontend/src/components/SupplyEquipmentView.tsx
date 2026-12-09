import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Truck, Boxes, Wrench, Plus } from "lucide-react";
import { apiFetch } from "../api/client";
import { ErrorAlert } from "./ErrorAlert";

export const SupplyEquipmentView: React.FC = () => {
  const qc = useQueryClient();
  const [supName, setSupName] = useState("Kisan BioInputs Ltd");
  const [supCategory, setSupCategory] = useState("fertilizer");
  const [supRegion, setSupRegion] = useState("Punjab");
  const [supEmail, setSupEmail] = useState("orders@kisanbio.io");

  const [itemSku, setItemSku] = useState("UREA-46-50KG");
  const [itemName, setItemName] = useState("Neem-Coated Urea 50kg");
  const [itemQty, setItemQty] = useState("15");
  const [itemPrice, setItemPrice] = useState("18.5");

  const [eqName, setEqName] = useState("Autonomous Boom Sprayer");
  const [eqType, setEqType] = useState("sprayer");

  const suppliersQ = useQuery({
    queryKey: ["suppliers"],
    queryFn: () => apiFetch<Array<{ id: string; name: string; category: string; region: string; rating: number }>>("/supply/suppliers"),
  });
  const inventoryQ = useQuery({
    queryKey: ["inventory"],
    queryFn: () => apiFetch<Array<{ id: string; sku: string; name: string; quantity: number; unit: string; unit_price: number; low_stock: boolean }>>("/supply/inventory"),
  });
  const ordersQ = useQuery({
    queryKey: ["orders"],
    queryFn: () => apiFetch<Array<{ id: string; item_name: string; quantity: number; total_amount: number; status: string }>>("/supply/orders"),
  });
  const equipQ = useQuery({
    queryKey: ["equipment"],
    queryFn: () => apiFetch<Array<{ id: string; name: string; equipment_type: string; hours_operated: number; status: string }>>("/equipment"),
  });

  const addSupplier = useMutation({
    mutationFn: () =>
      apiFetch("/supply/suppliers", {
        method: "POST",
        body: JSON.stringify({ name: supName, category: supCategory, region: supRegion, contact_email: supEmail }),
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["suppliers"] }),
  });

  const addInventory = useMutation({
    mutationFn: () =>
      apiFetch("/supply/inventory", {
        method: "POST",
        body: JSON.stringify({
          sku: itemSku,
          name: itemName,
          category: "fertilizer",
          quantity: Number(itemQty),
          unit: "bags",
          unit_price: Number(itemPrice),
          reorder_threshold: 20,
        }),
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["inventory"] }),
  });

  const placeOrder = useMutation({
    mutationFn: () =>
      apiFetch("/supply/orders", {
        method: "POST",
        body: JSON.stringify({ item_name: itemName, quantity: 40, total_amount: 40 * Number(itemPrice) }),
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["orders"] }),
  });

  const addEquipment = useMutation({
    mutationFn: () =>
      apiFetch("/equipment", {
        method: "POST",
        body: JSON.stringify({ name: eqName, equipment_type: eqType, hours_operated: 120 }),
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["equipment"] }),
  });

  return (
    <div className="space-y-6">
      <ErrorAlert errors={[addSupplier.error, addInventory.error, placeOrder.error, addEquipment.error]} />
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
          <h3 className="font-semibold flex items-center gap-2 mb-3"><Truck className="w-4 h-4 text-emerald-500" /> Verified Suppliers</h3>
          <div className="grid grid-cols-2 gap-2 mb-3">
            <input value={supName} onChange={(e) => setSupName(e.target.value)} className="px-2.5 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-transparent text-sm" />
            <input value={supCategory} onChange={(e) => setSupCategory(e.target.value)} className="px-2.5 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-transparent text-sm" />
            <input value={supRegion} onChange={(e) => setSupRegion(e.target.value)} className="px-2.5 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-transparent text-sm" />
            <input value={supEmail} onChange={(e) => setSupEmail(e.target.value)} className="px-2.5 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-transparent text-sm" />
          </div>
          <button onClick={() => addSupplier.mutate()} className="px-4 py-2 rounded-lg bg-emerald-600 text-white text-xs font-medium inline-flex items-center gap-1">
            <Plus className="w-3.5 h-3.5" /> Add Supplier
          </button>
          <div className="mt-3 space-y-2">
            {(suppliersQ.data || []).map((s) => (
              <div key={s.id} className="p-2.5 rounded-lg bg-slate-50 dark:bg-slate-800/70 flex justify-between text-xs">
                <span><strong>{s.name}</strong> ({s.category})</span>
                <span className="text-slate-500">{s.region} • ★ {s.rating}</span>
              </div>
            ))}
          </div>
        </div>

        <div className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
          <h3 className="font-semibold flex items-center gap-2 mb-3"><Boxes className="w-4 h-4 text-amber-500" /> Inventory & Procurement Orders</h3>
          <div className="grid grid-cols-2 gap-2 mb-3">
            <input value={itemSku} onChange={(e) => setItemSku(e.target.value)} className="px-2.5 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-transparent text-sm" />
            <input value={itemName} onChange={(e) => setItemName(e.target.value)} className="px-2.5 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-transparent text-sm" />
            <input value={itemQty} onChange={(e) => setItemQty(e.target.value)} className="px-2.5 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-transparent text-sm" />
            <input value={itemPrice} onChange={(e) => setItemPrice(e.target.value)} className="px-2.5 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-transparent text-sm" />
          </div>
          <div className="flex gap-2">
            <button onClick={() => addInventory.mutate()} className="px-3 py-2 rounded-lg bg-amber-600 text-white text-xs font-medium">Add Stock</button>
            <button onClick={() => placeOrder.mutate()} className="px-3 py-2 rounded-lg bg-slate-800 dark:bg-slate-700 text-white text-xs font-medium">Place Reorder (40 units)</button>
          </div>
          <div className="mt-3 space-y-1.5 text-xs">
            {(inventoryQ.data || []).map((i) => (
              <div key={i.id} className="p-2 rounded bg-slate-50 dark:bg-slate-800/70 flex justify-between">
                <span>{i.sku} — {i.name} ({i.quantity} {i.unit})</span>
                {i.low_stock && <span className="px-2 py-0.5 rounded bg-rose-100 dark:bg-rose-900/60 text-rose-700 dark:text-rose-200 font-semibold">Low Stock</span>}
              </div>
            ))}
            {(ordersQ.data || []).slice(0, 3).map((o) => (
              <div key={o.id} className="p-2 rounded bg-emerald-50 dark:bg-emerald-950/40 flex justify-between">
                <span>Order: {o.item_name} × {o.quantity}</span>
                <span className="font-semibold">${o.total_amount} ({o.status})</span>
              </div>
            ))}
          </div>
        </div>
      </div>

      <div className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
        <h3 className="font-semibold flex items-center gap-2 mb-3"><Wrench className="w-4 h-4 text-sky-500" /> Machinery & Field Equipment</h3>
        <div className="flex flex-wrap gap-2 mb-3">
          <input value={eqName} onChange={(e) => setEqName(e.target.value)} className="px-3 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-transparent text-sm" />
          <input value={eqType} onChange={(e) => setEqType(e.target.value)} className="px-3 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-transparent text-sm" />
          <button onClick={() => addEquipment.mutate()} className="px-4 py-1.5 rounded-lg bg-sky-600 text-white text-xs font-medium">Register Asset</button>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          {(equipQ.data || []).map((e) => (
            <div key={e.id} className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/70 text-xs">
              <div className="font-semibold">{e.name}</div>
              <div className="text-slate-500 capitalize">{e.equipment_type} • {e.hours_operated} hrs • {e.status}</div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
