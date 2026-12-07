"""Locust Load & Performance Test Profile for AgriCloud API."""

from __future__ import annotations

from uuid import uuid4

from locust import HttpUser, between, task


class AgriCloudUser(HttpUser):
    wait_time = between(0.5, 2.0)
    token: str = ""

    def on_start(self) -> None:
        email = f"loadtest_{uuid4().hex[:8]}@agricloud.io"
        resp = self.client.post(
            "/api/v1/auth/register",
            json={
                "email": email,
                "password": "StrongPassword123!",
                "full_name": "Load Test Farmer",
                "tenant_name": "PerfOrg",
                "role_name": "farmer",
            },
        )
        if resp.status_code == 201:
            self.token = resp.json()["tokens"]["access_token"]

    @task(3)
    def health(self) -> None:
        self.client.get("/health")

    @task(2)
    def readiness(self) -> None:
        self.client.get("/health/ready")

    @task(2)
    def enterprise_portfolio(self) -> None:
        if not self.token:
            return
        self.client.get("/api/v1/enterprise/portfolio", headers={"Authorization": f"Bearer {self.token}"})

    @task(2)
    def crop_recommend(self) -> None:
        if not self.token:
            return
        self.client.post(
            "/api/v1/crops/recommend",
            headers={"Authorization": f"Bearer {self.token}"},
            json={
                "nitrogen_n": 90,
                "phosphorus_p": 48,
                "potassium_k": 42,
                "ph": 6.4,
                "temperature_c": 24.5,
                "humidity_pct": 80,
                "rainfall_mm": 210,
            },
        )
