export type UserRole =
  | "farmer"
  | "agronomist"
  | "researcher"
  | "supplier"
  | "business"
  | "admin"
  | "gov_official"
  | "analyst";

export interface User {
  id: string;
  tenant_id: string;
  email: string;
  full_name: string;
  role_name: UserRole;
  region: string;
  language: string;
  is_active: boolean;
  created_at: string;
}

export interface TokenPair {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
}

export interface Farm {
  id: string;
  tenant_id: string;
  name: string;
  region: string;
  country: string;
  climate_zone: string;
  total_area_hectares: number;
  latitude: number;
  longitude: number;
  irrigation_source: string;
  organic_certified: boolean;
}

export interface Field {
  id: string;
  farm_id: string;
  name: string;
  area_hectares: number;
  soil_type: string;
  centroid_lat: number;
  centroid_lon: number;
  current_crop: string | null;
  boundary_geojson: Record<string, unknown>;
}

export interface SoilSample {
  id: string;
  field_id: string;
  nitrogen_n: number;
  phosphorus_p: number;
  potassium_k: number;
  ph: number;
  organic_carbon_pct: number;
  moisture_pct: number;
  fertility_class: string | null;
  suitability_score: number | null;
  sampled_at: string;
}

export interface CropRecommendation {
  recommended_crop: string;
  confidence: number;
  candidates: { crop: string; confidence: number; suitability_notes: string }[];
  feature_importance: Record<string, number>;
  model_version: string;
  dataset_provenance: string;
}

export interface MLModelInfo {
  id: string;
  name: string;
  algorithm: string;
  version: string;
  metrics: Record<string, unknown>;
  provenance: string;
}
