
import argparse
import time
import platform
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import sklearn

from sklearn.linear_model import Ridge, RidgeCV
from sklearn.model_selection import LeaveOneOut
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

parser = argparse.ArgumentParser()
parser.add_argument("--environment", required=True)
args = parser.parse_args()

ENVIRONMENT = args.environment
REPETITIONS = 30

df = pd.read_csv("cate_dataset.csv")

features = ["age", "sex"]
target = "treatment_effect_sleep_efficiency"

X = df[features]
y = df[target]

test_inputs = pd.DataFrame({
    "age": [18, 18, 25, 48, 48],
    "sex": [0, 1, 0, 0, 1]
})


def create_model():
    return Pipeline([
        ("scaler", StandardScaler()),
        ("ridge", Ridge(alpha=10.0))
    ])


def run_loocv():

    X_array = X.values
    y_array = y.values

    predictions = np.zeros(len(df))
    baseline = np.zeros(len(df))

    for train_idx, test_idx in LeaveOneOut().split(X_array):

        model = Pipeline([
            ("scaler", StandardScaler()),
            ("ridge", RidgeCV(
                alphas=[0.01, 0.1, 1.0, 10.0, 100.0],
                cv=5
            ))
        ])

        model.fit(
            X_array[train_idx],
            y_array[train_idx]
        )

        predictions[test_idx[0]] = model.predict(
            X_array[test_idx]
        )[0]

        baseline[test_idx[0]] = y_array[train_idx].mean()

    return predictions, baseline


records = []

with threadpool_limits(limits=1):

    # Warm-up runs, excluded from measurements
    run_loocv()

    warmup_model = create_model()
    warmup_model.fit(X, y)
    warmup_model.predict(test_inputs)

    for run in range(1, REPETITIONS + 1):

        start = time.perf_counter()
        run_loocv()
        loocv_ms = (time.perf_counter() - start) * 1000

        model = create_model()

        start = time.perf_counter()
        model.fit(X, y)
        training_ms = (time.perf_counter() - start) * 1000

        start = time.perf_counter()
        model.predict(test_inputs)
        inference_ms = (time.perf_counter() - start) * 1000

        records.append({
            "environment": ENVIRONMENT,
            "run": run,
            "loocv_ms": loocv_ms,
            "training_ms": training_ms,
            "inference_ms": inference_ms
        })

        print(f"Run {run}/{REPETITIONS} completed")


results = pd.DataFrame(records)

summary = results[
    ["loocv_ms", "training_ms", "inference_ms"]
].agg(["mean", "median", "std", "min", "max"]).T

results.to_csv(
    f"timing_{ENVIRONMENT}.csv",
    index=False
)

summary.to_csv(
    f"timing_summary_{ENVIRONMENT}.csv"
)

metadata = {
    "environment": ENVIRONMENT,
    "python": platform.python_version(),
    "os": platform.platform(),
    "numpy": np.__version__,
    "pandas": pd.__version__,
    "sklearn": sklearn.__version__,
    "repetitions": REPETITIONS,
    "numerical_library_thread_limit": 1,
    "dataset_sha256": hashlib.sha256(
        Path("cate_dataset.csv").read_bytes()
    ).hexdigest()
}

Path(f"timing_metadata_{ENVIRONMENT}.json").write_text(
    json.dumps(metadata, indent=4),
    encoding="utf-8"
)

print("\n=== PERFORMANCE SUMMARY (ms) ===")
print(summary.round(4))

print("\nBenchmark completed successfully.")
