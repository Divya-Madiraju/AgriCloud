import { describe, it, expect, beforeEach } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import App from "../App";
import { useAuthStore } from "../store/authStore";

describe("AgriCloud Enterprise Frontend", () => {
  beforeEach(() => {
    localStorage.clear();
    useAuthStore.setState({ user: null, tokens: null, darkMode: false });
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

  it("renders authenticated multi-tab dashboard when user is logged in", () => {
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
    expect(useAuthStore.getState().user).toBeNull();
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
