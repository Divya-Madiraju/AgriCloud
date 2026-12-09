import React, { useState } from "react";
import { QueryClient, QueryClientProvider, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  LayoutDashboard,
  Sprout,
  CloudSun,
  TrendingUp,
  Bot,
  Truck,
  FlaskConical,
  Satellite,
  Radio,
  Building2,
  Moon,
  Sun,
  LogOut,
  Bell,
  Database,
} from "lucide-react";
import { apiFetch, logoutSession } from "./api/client";
import { AuthPanel } from "./components/AuthPanel";
import { AgronomyOpsView } from "./components/AgronomyOpsView";
import { DataEngineeringView } from "./components/DataEngineeringView";
import { EnterprisePortfolioView } from "./components/EnterprisePortfolioView";
import { FarmFieldView } from "./components/FarmFieldView";
import { GeoMapView } from "./components/GeoMapView";
import { IntelligenceMarketView } from "./components/IntelligenceMarketView";
import { IoTMonitoringView } from "./components/IoTMonitoringView";
import { LandingPage } from "./components/LandingPage";
import { PlatformAIView } from "./components/PlatformAIView";
import { ResearchAdminView } from "./components/ResearchAdminView";
import { SatelliteAnalyticsView } from "./components/SatelliteAnalyticsView";
import { SupplyEquipmentView } from "./components/SupplyEquipmentView";
import { useAuthStore } from "./store/authStore";
import type { Farm, Field } from "./types/agricloud";

const queryClient = new QueryClient();

type TabId = "overview" | "enterprise" | "farms" | "agronomy" | "satellite" | "iot" | "markets" | "supply" | "platform" | "lakehouse" | "research";

const DashboardShell: React.FC = () => {
  const qc = useQueryClient();
  const { user, darkMode, toggleDarkMode } = useAuthStore();
  const handleLogout = async () => {
    await logoutSession();
    qc.clear();
  };
  const [activeTab, setActiveTab] = useState<TabId>("overview");
  const [showNotifs, setShowNotifs] = useState(false);

  const farmsQ = useQuery({ queryKey: ["farms"], queryFn: () => apiFetch<{ items: Farm[]; total: number }>("/farms") });
  const fieldsQ = useQuery({ queryKey: ["fields"], queryFn: () => apiFetch<{ items: Field[]; total: number }>("/fields") });
  const notifQ = useQuery({
    queryKey: ["notifications"],
    queryFn: () => apiFetch<Array<{ id: string; title: string; message: string; is_read: boolean }>>("/notifications"),
  });

  const markAllReadMut = useMutation({
    mutationFn: () => apiFetch("/notifications/mark-all-read", { method: "POST" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["notifications"] }),
  });

  const navItems: Array<{ id: TabId; label: string; icon: React.ComponentType<{ className?: string }> }> = [
    { id: "overview", label: "Executive Overview", icon: LayoutDashboard },
    { id: "enterprise", label: "Enterprise Portfolio", icon: Building2 },
    { id: "farms", label: "Farms, Soil & Crop AI", icon: Sprout },
    { id: "agronomy", label: "Weather, Disease & Irrigation", icon: CloudSun },
    { id: "satellite", label: "Satellite & NDVI Analytics", icon: Satellite },
    { id: "iot", label: "IoT & Live Sensor Alerts", icon: Radio },
    { id: "markets", label: "Yield, Market & Finance", icon: TrendingUp },
    { id: "supply", label: "Supply Chain & Equipment", icon: Truck },
    { id: "platform", label: "AI Assistant, XAI & MLOps", icon: Bot },
    { id: "lakehouse", label: "Big Data & Lakehouse", icon: Database },
    { id: "research", label: "Research, Data & Admin", icon: FlaskConical },
  ];

  return (
    <div className="min-h-screen flex bg-slate-50 dark:bg-slate-950 text-slate-900 dark:text-slate-100">
      <aside className="w-64 bg-white dark:bg-slate-900 border-r border-slate-200 dark:border-slate-800 p-4 flex flex-col justify-between">
        <div>
          <div className="flex items-center gap-2.5 px-2 py-3 mb-6">
            <div className="w-9 h-9 rounded-xl bg-emerald-600 text-white font-bold flex items-center justify-center">
              AC
            </div>
            <div>
              <div className="font-bold text-sm">AgriCloud</div>
              <div className="text-[11px] text-slate-500 capitalize">{user?.role_name} Workspace</div>
            </div>
          </div>

          <nav className="space-y-1">
            {navItems.map((item) => {
              const Icon = item.icon;
              const active = activeTab === item.id;
              return (
                <button
                  key={item.id}
                  onClick={() => setActiveTab(item.id)}
                  className={`w-full flex items-center gap-2.5 px-3 py-2.5 rounded-xl text-sm font-medium transition ${
                    active
                      ? "bg-emerald-600 text-white shadow-sm"
                      : "text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800"
                  }`}
                >
                  <Icon className="w-4 h-4" />
                  <span>{item.label}</span>
                </button>
              );
            })}
          </nav>
        </div>

        <div className="pt-4 border-t border-slate-200 dark:border-slate-800 space-y-2">
          <div className="px-2 text-xs text-slate-500 truncate">{user?.email}</div>
          <div className="flex gap-2">
            <button
              onClick={toggleDarkMode}
              className="flex-1 py-2 rounded-lg border border-slate-200 dark:border-slate-700 text-xs flex items-center justify-center gap-1"
            >
              {darkMode ? <Sun className="w-3.5 h-3.5" /> : <Moon className="w-3.5 h-3.5" />}
              {darkMode ? "Light" : "Dark"}
            </button>
            <button
              onClick={handleLogout}
              className="flex-1 py-2 rounded-lg bg-rose-50 dark:bg-rose-950/50 text-rose-600 dark:text-rose-300 text-xs flex items-center justify-center gap-1"
            >
              <LogOut className="w-3.5 h-3.5" /> Logout
            </button>
          </div>
        </div>
      </aside>

      <main className="flex-1 p-6 md:p-8 overflow-y-auto">
        <header className="flex items-center justify-between mb-6">
          <div>
            <h1 className="text-2xl font-bold tracking-tight">
              {navItems.find((i) => i.id === activeTab)?.label}
            </h1>
            <p className="text-xs text-slate-500">
              Tenant: {user?.tenant_id.slice(0, 8)} • Region: {user?.region}
            </p>
          </div>
          <button
            onClick={() => setShowNotifs((v) => !v)}
            className="flex items-center gap-2 px-3 py-1.5 rounded-full bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 text-xs hover:border-emerald-500"
          >
            <Bell className="w-3.5 h-3.5 text-amber-500" />
            <span>{(notifQ.data || []).filter((n) => !n.is_read).length} Unread Alerts</span>
          </button>
        </header>

        {showNotifs && (
          <div className="mb-6 p-4 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 text-xs">
            <div className="flex justify-between items-center mb-2">
              <strong>Notifications Center</strong>
              <button onClick={() => markAllReadMut.mutate()} className="text-emerald-600 hover:underline">Mark All Read</button>
            </div>
            {(notifQ.data || []).length === 0 ? (
              <div className="text-slate-500">No alerts recorded.</div>
            ) : (
              (notifQ.data || []).slice(0, 5).map((n) => (
                <div key={n.id} className="py-1 border-b border-slate-100 dark:border-slate-800">
                  <strong>{n.title}</strong> — {n.message}
                </div>
              ))
            )}
          </div>
        )}

        {activeTab === "overview" && (
          <div className="space-y-6">
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
              <div className="p-5 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
                <div className="text-xs text-slate-500">Registered Farms</div>
                <div className="text-3xl font-bold mt-1">{farmsQ.data?.total ?? 0}</div>
              </div>
              <div className="p-5 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
                <div className="text-xs text-slate-500">Mapped GeoJSON Fields</div>
                <div className="text-3xl font-bold mt-1">{fieldsQ.data?.total ?? 0}</div>
              </div>
              <div className="p-5 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
                <div className="text-xs text-slate-500">Active AI/ML Models</div>
                <div className="text-3xl font-bold mt-1 text-emerald-600">18</div>
              </div>
              <div className="p-5 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
                <div className="text-xs text-slate-500">Platform Role</div>
                <div className="text-2xl font-bold mt-1 capitalize">{user?.role_name}</div>
              </div>
            </div>
            <FarmFieldView />
            <GeoMapView />
          </div>
        )}
        {activeTab === "enterprise" && <EnterprisePortfolioView />}
        {activeTab === "farms" && (
          <div className="space-y-6">
            <FarmFieldView />
            <GeoMapView />
          </div>
        )}
        {activeTab === "agronomy" && <AgronomyOpsView />}
        {activeTab === "satellite" && <SatelliteAnalyticsView />}
        {activeTab === "iot" && <IoTMonitoringView />}
        {activeTab === "markets" && <IntelligenceMarketView />}
        {activeTab === "supply" && <SupplyEquipmentView />}
        {activeTab === "platform" && <PlatformAIView />}
        {activeTab === "lakehouse" && <DataEngineeringView />}
        {activeTab === "research" && <ResearchAdminView />}
      </main>
    </div>
  );
};

export const AppContent: React.FC = () => {
  const user = useAuthStore((s) => s.user);
  const redirectToLogin = useAuthStore((s) => s.redirectToLogin);
  const clearRedirect = useAuthStore((s) => s.clearRedirect);
  const [showAuth, setShowAuth] = useState(false);

  if (user) {
    return <DashboardShell />;
  }
  if (redirectToLogin || showAuth) {
    return (
      <AuthPanel
        initialMode={redirectToLogin ? "login" : "register"}
        onBack={() => {
          clearRedirect();
          setShowAuth(false);
        }}
      />
    );
  }
  return <LandingPage onGetStarted={() => setShowAuth(true)} />;
};

export const App: React.FC = () => (
  <QueryClientProvider client={queryClient}>
    <AppContent />
  </QueryClientProvider>
);

export default App;
