"""MODELS 08, 17, 18: Market Price Forecasting, Demand Forecasting, and Farm Profitability Prediction."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List

import numpy as np
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.metrics import mean_absolute_error, mean_absolute_percentage_error, r2_score
from sklearn.model_selection import train_test_split

from ml.datasets.agronomy_datasets import generate_market_dataset


@dataclass
class MarketForecastModel:
    price_models: Dict[str, GradientBoostingRegressor]
    demand_models: Dict[str, GradientBoostingRegressor]
    metrics: Dict[str, Any]
    version: str = "market-gbm-v1.0.0"

    @classmethod
    def train(cls, seed: int = 42) -> "MarketForecastModel":
        df = generate_market_dataset(n_days=365, seed=seed)
        price_models: Dict[str, GradientBoostingRegressor] = {}
        demand_models: Dict[str, GradientBoostingRegressor] = {}
        maes, mapes, r2s = [], [], []

        for commodity, sub in df.groupby("commodity"):
            X = sub[["day_index", "month_sin", "month_cos", "demand_index"]].values
            y_p = sub["price_per_tonne"].values
            X_tr, X_te, y_tr, y_te = train_test_split(X, y_p, test_size=0.2, shuffle=False)
            p_reg = GradientBoostingRegressor(random_state=seed)
            p_reg.fit(X_tr, y_tr)
            preds = p_reg.predict(X_te)
            price_models[str(commodity)] = p_reg
            maes.append(float(mean_absolute_error(y_te, preds)))
            mapes.append(float(mean_absolute_percentage_error(y_te, preds)))
            r2s.append(float(r2_score(y_te, preds)))

            Xd = sub[["day_index", "month_sin", "month_cos"]].values
            yd = sub["demand_index"].values
            d_reg = GradientBoostingRegressor(random_state=seed)
            d_reg.fit(Xd, yd)
            demand_models[str(commodity)] = d_reg

        return cls(
            price_models=price_models,
            demand_models=demand_models,
            metrics={
                "avg_mae_usd": round(float(np.mean(maes)), 2),
                "avg_mape": round(float(np.mean(mapes)), 4),
                "avg_r2": round(float(np.mean(r2s)), 4),
                "dataset_provenance": "synthetic_market_simulation",
            },
        )

    def forecast(self, commodity: str, horizon_days: int = 14) -> Dict[str, Any]:
        key = commodity.lower()
        p_model = self.price_models.get(key) or self.price_models["wheat"]
        d_model = self.demand_models.get(key) or self.demand_models["wheat"]
        points: List[Dict[str, Any]] = []
        base_day = 365
        for offset in range(1, horizon_days + 1):
            d = base_day + offset
            msin = float(np.sin(2 * np.pi * (d % 365) / 365.0))
            mcos = float(np.cos(2 * np.pi * (d % 365) / 365.0))
            dem = float(d_model.predict([[d, msin, mcos]])[0])
            price = float(p_model.predict([[d, msin, mcos, dem]])[0])
            points.append(
                {
                    "day_offset": offset,
                    "predicted_price_usd": round(price, 2),
                    "predicted_demand_index": round(dem, 3),
                }
            )
        return {
            "commodity": key,
            "horizon_days": horizon_days,
            "forecast": points,
            "model_version": self.version,
            "dataset_provenance": "synthetic_market_simulation",
        }


def predict_farm_profitability(
    area_hectares: float,
    expected_yield_t_ha: float,
    price_per_tonne: float,
    input_cost_per_ha: float,
) -> Dict[str, Any]:
    """MODEL 18: Farm Profitability & Break-even Prediction."""
    total_yield = area_hectares * expected_yield_t_ha
    gross_revenue = total_yield * price_per_tonne
    total_cost = area_hectares * input_cost_per_ha
    net_profit = gross_revenue - total_cost
    roi_pct = (net_profit / total_cost * 100.0) if total_cost > 0 else 0.0
    breakeven_yield = (total_cost / (area_hectares * price_per_tonne)) if (area_hectares * price_per_tonne) > 0 else 0.0
    return {
        "gross_revenue_usd": round(gross_revenue, 2),
        "total_cost_usd": round(total_cost, 2),
        "net_profit_usd": round(net_profit, 2),
        "roi_pct": round(roi_pct, 2),
        "breakeven_yield_t_ha": round(breakeven_yield, 2),
    }


_CACHED_MARKET: MarketForecastModel | None = None


def get_market_model() -> MarketForecastModel:
    global _CACHED_MARKET
    if _CACHED_MARKET is None:
        _CACHED_MARKET = MarketForecastModel.train()
    return _CACHED_MARKET
