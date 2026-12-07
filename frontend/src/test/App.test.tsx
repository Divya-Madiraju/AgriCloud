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
    expect(screen.getByText(/AI Assistant, IoT & MLOps/i)).toBeInTheDocument();

    fireEvent.click(screen.getByText(/AI Assistant, IoT & MLOps/i));
    expect(screen.getByText(/MLOps Model Registry/i)).toBeInTheDocument();

    fireEvent.click(screen.getByText(/Supply Chain & Equipment/i));
    expect(screen.getByText(/Verified Suppliers/i)).toBeInTheDocument();

    fireEvent.click(screen.getByText(/Research, Data & Admin/i));
    expect(screen.getByText(/Research Trial Workspace/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Dark/i }));
    expect(useAuthStore.getState().darkMode).toBe(true);
  });
});
