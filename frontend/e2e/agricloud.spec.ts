import { test, expect } from "@playwright/test";

test.describe("AgriCloud End-to-End Critical Workflows", () => {
  test("registration, farm/field creation, soil & crop recommendation, satellite & IoT navigation", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByText(/Precision Intelligence for the Entire Agricultural Lifecycle/i)).toBeVisible();

    await page.getByRole("button", { name: /Launch Workspace/i }).click();
    const uniqueEmail = `e2e_${Date.now()}@agricloud.io`;
    await page.getByPlaceholder("Aarav Patel").fill("Playwright Agronomist");
    await page.getByPlaceholder("farmer@agricloud.io").fill(uniqueEmail);
    await page.getByPlaceholder("Min 8 characters").fill("StrongPass123!");
    await page.getByRole("button", { name: /Create Account & Enter Cloud/i }).click();

    await expect(page.getAllByText(/Executive Overview/i).first()).toBeVisible();

    await page.getByRole("button", { name: /Register Farm/i }).click();
    await page.getByRole("button", { name: /Register GeoJSON Field Polygon/i }).click();
    await page.getByRole("button", { name: /Analyze Soil & Recommend Crop/i }).click();
    await expect(page.getByText(/Top AI Recommendation/i)).toBeVisible();

    await page.getByText(/Satellite & NDVI Analytics/i).click();
    await expect(page.getByText(/Cross-Field Vegetation Health Comparison/i)).toBeVisible();

    await page.getByText(/IoT & Live Sensor Alerts/i).click();
    await expect(page.getByText(/Real-Time Field IoT & Sensor Anomaly Console/i)).toBeVisible();

    await page.getByText(/AI Assistant, XAI & MLOps/i).click();
    await expect(page.getByText(/Explainable AI \(XAI\) & Model Retraining/i)).toBeVisible();
  });
});
