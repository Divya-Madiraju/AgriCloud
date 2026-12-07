import React from "react";
import { Sprout, Satellite, Cpu, ShieldCheck, ArrowRight, Activity, Droplets, TrendingUp } from "lucide-react";

interface LandingPageProps {
  onGetStarted: () => void;
}

export const LandingPage: React.FC<LandingPageProps> = ({ onGetStarted }) => {
  const pillars = [
    {
      icon: Sprout,
      title: "Soil & Crop AI Advisor",
      desc: "RandomForest & GradientBoosting crop recommendation, NPK fertility scoring, and explainable feature weights.",
    },
    {
      icon: Satellite,
      title: "Satellite & Geospatial",
      desc: "Field polygon boundaries, NDVI/EVI/NDWI spectral stress analytics, and proximity spatial intelligence.",
    },
    {
      icon: Cpu,
      title: "18 Tested ML & Vision Models",
      desc: "PyTorch LeafDiseaseNet diagnostics, ET0 irrigation optimization, yield forecasting, and PSI/KS drift checks.",
    },
    {
      icon: ShieldCheck,
      title: "Multi-Tenant Enterprise Security",
      desc: "JWT refresh rotation, 8-role RBAC isolation, immutable audit trails, and Prometheus observability.",
    },
  ];

  return (
    <div className="min-h-screen bg-gradient-to-br from-emerald-950 via-slate-900 to-slate-950 text-white">
      <header className="max-w-7xl mx-auto px-6 py-6 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-emerald-500 flex items-center justify-center font-bold text-slate-950">
            AC
          </div>
          <div>
            <div className="font-bold text-lg tracking-tight">AgriCloud</div>
            <div className="text-xs text-emerald-300">AI-Powered Agriculture Intelligence Cloud</div>
          </div>
        </div>
        <button
          onClick={onGetStarted}
          className="px-5 py-2.5 rounded-lg bg-emerald-500 hover:bg-emerald-400 text-slate-950 font-semibold text-sm transition flex items-center gap-2"
        >
          Launch Workspace <ArrowRight className="w-4 h-4" />
        </button>
      </header>

      <main className="max-w-7xl mx-auto px-6 pt-12 pb-20">
        <div className="max-w-3xl">
          <span className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-emerald-500/15 border border-emerald-400/30 text-emerald-300 text-xs font-medium mb-6">
            <Activity className="w-3.5 h-3.5" /> 30 Interconnected Modules • 18 AI/ML Models • Multi-Tenant SaaS
          </span>
          <h1 className="text-4xl md:text-6xl font-extrabold tracking-tight leading-tight">
            Precision Intelligence for the Entire Agricultural Lifecycle
          </h1>
          <p className="mt-6 text-lg text-slate-300 leading-relaxed">
            Unify soil diagnostics, crop recommendations, satellite vegetation indices, IoT sensor streams,
            smart irrigation, yield forecasting, market intelligence, and agronomic RAG assistance in one cloud platform.
          </p>
          <div className="mt-8 flex flex-wrap gap-4">
            <button
              onClick={onGetStarted}
              className="px-6 py-3.5 rounded-xl bg-emerald-500 hover:bg-emerald-400 text-slate-950 font-bold flex items-center gap-2 shadow-lg shadow-emerald-500/25"
            >
              Sign In / Create Organization <ArrowRight className="w-5 h-5" />
            </button>
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6 mt-16">
          {pillars.map((p) => {
            const Icon = p.icon;
            return (
              <div
                key={p.title}
                className="p-6 rounded-2xl bg-white/5 border border-white/10 backdrop-blur hover:border-emerald-400/40 transition"
              >
                <Icon className="w-8 h-8 text-emerald-400 mb-4" />
                <h3 className="font-semibold text-lg mb-2">{p.title}</h3>
                <p className="text-sm text-slate-300 leading-relaxed">{p.desc}</p>
              </div>
            );
          })}
        </div>

        <div className="mt-16 grid grid-cols-1 md:grid-cols-3 gap-6">
          <div className="p-5 rounded-xl bg-slate-900/80 border border-slate-800 flex items-center gap-4">
            <Droplets className="w-8 h-8 text-sky-400" />
            <div>
              <div className="text-2xl font-bold">ET0 + ML</div>
              <div className="text-xs text-slate-400">Precision Irrigation Water Scheduling</div>
            </div>
          </div>
          <div className="p-5 rounded-xl bg-slate-900/80 border border-slate-800 flex items-center gap-4">
            <TrendingUp className="w-8 h-8 text-amber-400" />
            <div>
              <div className="text-2xl font-bold">42 Tables</div>
              <div className="text-xs text-slate-400">Normalized Multi-Tenant Agronomy Schema</div>
            </div>
          </div>
          <div className="p-5 rounded-xl bg-slate-900/80 border border-slate-800 flex items-center gap-4">
            <ShieldCheck className="w-8 h-8 text-emerald-400" />
            <div>
              <div className="text-2xl font-bold">8 Roles</div>
              <div className="text-xs text-slate-400">Farmer, Agronomist, Researcher, Supplier, Admin</div>
            </div>
          </div>
        </div>
      </main>
    </div>
  );
};
