import numpy as np
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error


def forecast(trend):
    if len(trend) < 12:
        return {
            "available": False,
            "reason": "At least 12 months required",
            "points": [],
        }
    y = np.array([r["revenue"] for r in trend])
    t = np.arange(len(y))

    def features(t):
        return np.column_stack(
            [t, np.sin(t * 2 * np.pi / 12), np.cos(t * 2 * np.pi / 12)]
        )

    model = LinearRegression().fit(features(t[:-3]), y[:-3])
    mae = float(mean_absolute_error(y[-3:], model.predict(features(t[-3:]))))
    model.fit(features(t), y)
    pred = model.predict(features(np.arange(len(y), len(y) + 6)))
    return {
        "available": True,
        "model": "Linear trend + annual seasonality",
        "holdout_mae": round(mae, 2),
        "training_months": len(y),
        "points": [
            {"month": f"M+{i+1}", "revenue": round(max(0, float(v)), 2)}
            for i, v in enumerate(pred)
        ],
        "note": "Six-month baseline; last three months held out for validation. Synthetic data; not a guarantee.",
    }
