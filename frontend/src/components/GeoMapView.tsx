import React from "react";
import { useQuery } from "@tanstack/react-query";
import { Compass } from "lucide-react";
import { apiFetch } from "../api/client";
import type { Field } from "../types/agricloud";

export const GeoMapView: React.FC = () => {
  const fieldsQ = useQuery({
    queryKey: ["fields"],
    queryFn: () => apiFetch<{ items: Field[] }>("/fields"),
  });
  const fields = fieldsQ.data?.items || [];

  // Normalize polygon coordinates into a 480x260 SVG viewport
  const allPts: Array<[number, number]> = [];
  fields.forEach((f) => {
    const coords = (f.boundary_geojson as { coordinates?: number[][][] })?.coordinates?.[0] || [];
    coords.forEach(([lon, lat]) => allPts.push([lon, lat]));
  });

  const minLon = allPts.length ? Math.min(...allPts.map((p) => p[0])) : 75.85;
  const maxLon = allPts.length ? Math.max(...allPts.map((p) => p[0])) : 75.87;
  const minLat = allPts.length ? Math.min(...allPts.map((p) => p[1])) : 30.89;
  const maxLat = allPts.length ? Math.max(...allPts.map((p) => p[1])) : 30.91;

  const spanLon = Math.max(0.001, maxLon - minLon);
  const spanLat = Math.max(0.001, maxLat - minLat);

  const project = (lon: number, lat: number) => {
    const x = 30 + ((lon - minLon) / spanLon) * 420;
    const y = 230 - ((lat - minLat) / spanLat) * 200;
    return `${x.toFixed(1)},${y.toFixed(1)}`;
  };

  return (
    <div className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
      <h3 className="font-semibold flex items-center gap-2 mb-4">
        <Compass className="w-4 h-4 text-emerald-500" /> Geospatial Field Boundary Map ({fields.length} Polygons)
      </h3>
      {fields.length === 0 ? (
        <div className="text-xs text-slate-500 py-8 text-center">
          Register a GeoJSON field in Farms & Soil to visualize field boundaries and centroids.
        </div>
      ) : (
        <svg viewBox="0 0 480 260" className="w-full h-64 rounded-xl bg-emerald-950/10 dark:bg-slate-950 border border-slate-200 dark:border-slate-800">
          {fields.map((f, idx) => {
            const ring = (f.boundary_geojson as { coordinates?: number[][][] })?.coordinates?.[0] || [];
            const pts = ring.map(([lon, lat]) => project(lon, lat)).join(" ");
            const [cx, cy] = project(f.centroid_lon, f.centroid_lat).split(",").map(Number);
            const palette = ["#16a34a", "#0284c7", "#d97706", "#7c3aed"];
            const color = palette[idx % palette.length];
            return (
              <g key={f.id}>
                <polygon points={pts} fill={color} fillOpacity={0.28} stroke={color} strokeWidth={2} />
                <circle cx={cx} cy={cy} r={4} fill={color} />
                <text x={cx + 6} y={cy + 4} fontSize="10" fill="currentColor">
                  {f.name} ({f.area_hectares} ha)
                </text>
              </g>
            );
          })}
        </svg>
      )}
    </div>
  );
};
