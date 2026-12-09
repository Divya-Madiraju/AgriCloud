import { describe, it, expect, beforeEach, afterEach, vi } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import App from "../App";
import { AgronomyOpsView } from "../components/AgronomyOpsView";
import { FarmFieldView } from "../components/FarmFieldView";
import { apiFetch, logoutSession } from "../api/client";
import { useAuthStore } from "../store/authStore";

describe("AgriCloud Enterprise Frontend", () => {
  beforeEach(() => {
    localStorage.clear();
    useAuthStore.setState({
      user: null,
      tokens: null,
      darkMode: false,
      redirectToLogin: false,
      redirectReason: null,
    });
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("renders public landing page and opens authentication view", () => {
    render(<App />);
    expect(screen.getByText(/Precision Intelligence for the Entire Agricultural Lifecycle/i)).toBeInTheDocument();
    const cta = screen.getByRole("button", { name: /Launch Workspace/i });
    fireEvent.click(cta);
    expect(screen.getByText(/Create AgriCloud Workspace/i)).toBeInTheDocument();
  });

  it("toggles between Register and Sign In modes", () => {
    render(<App />);
    fireEvent.click(screen.getByRole("button", { name: /Launch Workspace/i }));
    fireEvent.click(screen.getByRole("button", { name: /Sign In/i }));
    expect(screen.getByText(/Sign In to AgriCloud/i)).toBeInTheDocument();
  });

  it("renders authenticated multi-tab dashboard when user is logged in", async () => {
    useAuthStore.setState({
      user: {
        id: "user-1",
        tenant_id: "tenant-12345678",
        email: "farmer@agricloud.io",
        full_name: "Aarav Patel",
        role_name: "farmer",
        region: "Punjab",
        language: "en",
        is_active: true,
        created_at: new Date().toISOString(),
      },
      tokens: {
        access_token: "fake-jwt",
        refresh_token: "fake-refresh",
        token_type: "bearer",
        expires_in: 1800,
      },
    });

    render(<App />);
    expect(screen.getAllByText(/Executive Overview/i).length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText(/Farms, Soil & Crop AI/i)).toBeInTheDocument();
    expect(screen.getByText(/AI Assistant, XAI & MLOps/i)).toBeInTheDocument();

    fireEvent.click(screen.getByText(/Enterprise Portfolio/i));
    expect(screen.getByText(/Multi-Farm Performance Score Comparison/i)).toBeInTheDocument();

    fireEvent.click(screen.getByText(/AI Assistant, XAI & MLOps/i));
    expect(screen.getByText(/MLOps Model Registry/i)).toBeInTheDocument();
    expect(screen.getByText(/Explainable AI \(XAI\) & Model Retraining/i)).toBeInTheDocument();
    expect(screen.getByText(/Multimodal Agricultural Intelligence & Holistic AI Recommendations/i)).toBeInTheDocument();
    expect(screen.getByText(/Spatial CNN Leaf Vision & Occlusion Saliency/i)).toBeInTheDocument();
    expect(screen.getByText(/ML Experiment Tracking & Rollback/i)).toBeInTheDocument();

    fireEvent.click(screen.getByText(/Satellite & NDVI Analytics/i));
    expect(screen.getByText(/Cross-Field Vegetation Health Comparison/i)).toBeInTheDocument();

    fireEvent.click(screen.getByText(/IoT & Live Sensor Alerts/i));
    expect(screen.getByText(/Real-Time Field IoT & Sensor Anomaly Console/i)).toBeInTheDocument();

    fireEvent.click(screen.getByText(/Supply Chain & Equipment/i));
    expect(screen.getByText(/Verified Suppliers/i)).toBeInTheDocument();

    fireEvent.click(screen.getByText(/Research, Data & Admin/i));
    expect(screen.getByText(/Research Trial Workspace/i)).toBeInTheDocument();
    expect(screen.getByText(/Security, Performance & Infrastructure Health/i)).toBeInTheDocument();

    fireEvent.click(screen.getByText(/Big Data & Lakehouse/i));
    expect(screen.getByText(/Big Data Lakehouse, Streaming & Pipeline Orchestration/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Dark/i }));
    expect(useAuthStore.getState().darkMode).toBe(true);

    fireEvent.click(screen.getByRole("button", { name: /Logout/i }));
    await waitFor(() => expect(useAuthStore.getState().user).toBeNull());
    expect(await screen.findByText(/Sign In to AgriCloud/i)).toBeInTheDocument();
  });

  it("displays validation error for short password in registration form", async () => {
    render(<App />);
    fireEvent.click(screen.getByRole("button", { name: /Launch Workspace/i }));
    fireEvent.change(screen.getByPlaceholderText("Aarav Patel"), { target: { value: "Test Farmer" } });
    fireEvent.change(screen.getByPlaceholderText("farmer@agricloud.io"), { target: { value: "test@agri.io" } });
    fireEvent.change(screen.getByPlaceholderText("Min 8 characters"), { target: { value: "123" } });
    fireEvent.click(screen.getByRole("button", { name: /Create Account & Enter Cloud/i }));
    expect(await screen.findByRole("alert")).toHaveTextContent(/at least 8 characters/i);
  });
});

describe("Authentication Reliability (Refresh Rotation & Server Logout)", () => {
  const sampleUser = {
    id: "user-auth-1",
    tenant_id: "tenant-auth-1234",
    email: "farmer@agricloud.io",
    full_name: "Aarav Patel",
    role_name: "farmer" as const,
    region: "Punjab",
    language: "en",
    is_active: true,
    created_at: "2026-01-01T00:00:00Z",
  };
  const initialTokens = {
    access_token: "expired-access-1",
    refresh_token: "refresh-1",
    token_type: "bearer",
    expires_in: 1800,
  };

  beforeEach(() => {
    localStorage.clear();
    useAuthStore.getState().setAuth(sampleUser, initialTokens);
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("deduplicates concurrent 401 refreshes (single-flight) and retries each request once", async () => {
    let refreshCount = 0;
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = String(input);
      if (url === "/api/v1/auth/refresh") {
        refreshCount += 1;
        return new Response(
          JSON.stringify({
            access_token: "fresh-access-2",
            refresh_token: "refresh-2",
            token_type: "bearer",
            expires_in: 1800,
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        );
      }
      const authHdr = new Headers(init?.headers).get("Authorization");
      if (authHdr === "Bearer fresh-access-2") {
        return new Response(JSON.stringify({ path: url, ok: true }), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      }
      return new Response(JSON.stringify({ detail: "Expired" }), {
        status: 401,
        headers: { "Content-Type": "application/json" },
      });
    });

    const [a, b] = await Promise.all([
      apiFetch<{ ok: boolean }>("/farms"),
      apiFetch<{ ok: boolean }>("/fields"),
    ]);

    expect(a.ok).toBe(true);
    expect(b.ok).toBe(true);
    expect(refreshCount).toBe(1);
    expect(fetchSpy).toHaveBeenCalledTimes(5);
    expect(useAuthStore.getState().tokens?.access_token).toBe("fresh-access-2");
    expect(useAuthStore.getState().tokens?.refresh_token).toBe("refresh-2");
  });

  it("clears session and redirects to login UI when refresh fails", async () => {
    let refreshCount = 0;
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      if (String(input) === "/api/v1/auth/refresh") {
        refreshCount += 1;
        return new Response(JSON.stringify({ detail: "Refresh revoked" }), {
          status: 401,
          headers: { "Content-Type": "application/json" },
        });
      }
      return new Response(JSON.stringify({ detail: "Expired" }), {
        status: 401,
        headers: { "Content-Type": "application/json" },
      });
    });

    await expect(apiFetch("/farms")).rejects.toThrow(/Session expired/i);
    expect(refreshCount).toBe(1);
    expect(useAuthStore.getState().user).toBeNull();
    expect(useAuthStore.getState().redirectToLogin).toBe(true);
    expect(localStorage.getItem("agricloud_auth_v1")).toBeNull();

    render(<App />);
    expect(await screen.findByText(/Your session expired\. Please sign in again\./i)).toBeInTheDocument();
    expect(screen.getByText(/Sign In to AgriCloud/i)).toBeInTheDocument();
  });

  it("retries at most once without looping if retried request also returns 401", async () => {
    let refreshCount = 0;
    let resourceCalls = 0;
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      if (String(input) === "/api/v1/auth/refresh") {
        refreshCount += 1;
        return new Response(
          JSON.stringify({
            access_token: "fresh-access-still-rejected",
            refresh_token: "refresh-2",
            token_type: "bearer",
            expires_in: 1800,
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        );
      }
      resourceCalls += 1;
      return new Response(JSON.stringify({ detail: "Unauthorized" }), {
        status: 401,
        headers: { "Content-Type": "application/json" },
      });
    });

    await expect(apiFetch("/farms")).rejects.toThrow(/Unauthorized/i);
    expect(refreshCount).toBe(1);
    expect(resourceCalls).toBe(2);
    expect(useAuthStore.getState().user).toBeNull();
    expect(useAuthStore.getState().redirectToLogin).toBe(true);
  });

  it("calls POST /api/v1/auth/logout with refresh_token and clears local auth state", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(JSON.stringify({ message: "Logged out successfully" }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      }),
    );

    await logoutSession();

    expect(fetchSpy).toHaveBeenCalledWith(
      "/api/v1/auth/logout",
      expect.objectContaining({
        method: "POST",
        body: JSON.stringify({ refresh_token: "refresh-1" }),
      }),
    );
    expect(useAuthStore.getState().user).toBeNull();
    expect(useAuthStore.getState().tokens).toBeNull();
    expect(useAuthStore.getState().redirectToLogin).toBe(true);
    expect(localStorage.getItem("agricloud_auth_v1")).toBeNull();
  });

  it("displays leaf upload error in AgronomyOpsView without unhandled rejection", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith("/fields")) {
        return new Response(
          JSON.stringify({
            items: [{ id: "field-1", farm_id: "farm-1", name: "Plot A", area_hectares: 5, soil_type: "loam", boundary_geojson: {}, centroid_lat: 30, centroid_lon: 75, current_crop: "wheat" }],
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        );
      }
      if (url.endsWith("/disease/detect")) {
        return new Response(JSON.stringify({ detail: "Invalid image payload: corrupt PNG" }), {
          status: 422,
          headers: { "Content-Type": "application/json" },
        });
      }
      return new Response(JSON.stringify({ items: [] }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      });
    });

    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={qc}>
        <AgronomyOpsView />
      </QueryClientProvider>,
    );

    await screen.findByText("Plot A");
    const fileInput = screen.getByLabelText(/Upload Leaf Image/i) as HTMLInputElement;
    const badFile = new File(["not-an-image"], "bad.png", { type: "image/png" });
    fireEvent.change(fileInput, { target: { files: [badFile] } });

    expect(await screen.findByRole("alert")).toHaveTextContent(/Invalid image payload: corrupt PNG/i);
  });

  it("displays mutation failure alert in FarmFieldView", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = String(input);
      if (url.endsWith("/farms") && init?.method === "POST") {
        return new Response(JSON.stringify({ detail: "Total area must be positive" }), {
          status: 422,
          headers: { "Content-Type": "application/json" },
        });
      }
      return new Response(JSON.stringify({ items: [] }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      });
    });

    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={qc}>
        <FarmFieldView />
      </QueryClientProvider>,
    );

    fireEvent.click(screen.getByRole("button", { name: /Register Farm/i }));
    expect(await screen.findByRole("alert")).toHaveTextContent(/Total area must be positive/i);
  });
});
