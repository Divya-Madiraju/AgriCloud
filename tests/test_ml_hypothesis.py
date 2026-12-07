"""Property-Based & Edge-Case Tests for ML Agronomy Engines and Data Validation."""

from __future__ import annotations

from hypothesis import given, settings as h_settings
from hypothesis import strategies as st

from ml.mlops.drift import compute_psi, detect_feature_drift
from ml.pipelines.irrigation_fert import compute_hargreaves_et0, get_fertilizer_model
from ml.pipelines.market_finance import predict_farm_profitability
from ml.pipelines.satellite_iot import compute_vegetation_indices


@h_settings(max_examples=25)
@given(
    red=st.floats(min_value=0.01, max_value=0.9),
    nir=st.floats(min_value=0.01, max_value=0.9),
    blue=st.floats(min_value=0.01, max_value=0.9),
    swir=st.floats(min_value=0.01, max_value=0.9),
)
def test_vegetation_indices_bounded_property(red: float, nir: float, blue: float, swir: float) -> None:
    res = compute_vegetation_indices(red=red, nir=nir, blue=blue, swir=swir)
    assert -1.0 <= res["ndvi"] <= 1.0
    assert -1.0 <= res["evi"] <= 1.0
    assert -1.0 <= res["ndwi"] <= 1.0
    assert 0.0 <= res["stress_index"] <= 1.0


@h_settings(max_examples=25)
@given(
    temp=st.floats(min_value=-5.0, max_value=48.0),
    hum=st.floats(min_value=10.0, max_value=99.0),
    wind=st.floats(min_value=0.0, max_value=60.0),
)
def test_et0_positive_property(temp: float, hum: float, wind: float) -> None:
    et0 = compute_hargreaves_et0(temp, hum, wind)
    assert et0 >= 1.2


@h_settings(max_examples=20)
@given(
    area=st.floats(min_value=0.5, max_value=500.0),
    yld=st.floats(min_value=0.5, max_value=20.0),
    price=st.floats(min_value=50.0, max_value=2000.0),
    cost=st.floats(min_value=100.0, max_value=3000.0),
)
def test_profitability_identity_property(area: float, yld: float, price: float, cost: float) -> None:
    res = predict_farm_profitability(area, yld, price, cost)
    assert abs((res["gross_revenue_usd"] - res["total_cost_usd"]) - res["net_profit_usd"]) <= 0.05


def test_fertilizer_and_drift_edge_cases() -> None:
    fert = get_fertilizer_model().recommend("soybean", 90, 80, 90, 5.1, 3.5)
    assert fert["nitrogen_kg_ha"] >= 10.0
    assert compute_psi([1.0, 2.0], [1.0, 2.0]) == 0.0
    assert detect_feature_drift([1.0, 2.0], [1.0, 2.0])["drift_detected"] is False
