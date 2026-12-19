# Managed machine learning: Yandex DataSphere

## Scope

This extension complements the existing OpenStack and Yandex Compute Cloud Docker API experiments with managed notebook computing in Yandex DataSphere. Training, evaluation and batch inference were executed inside JupyterLab on configuration c1.4 (4 vCPU, 32 GB RAM). The notebook experiment is distinct from managed endpoint deployment: no DataSphere inference node was created, and no automatic scaling experiment was completed.

## Dataset and model

The same 22-subject paired Sleep-EDF Expanded sleep-telemetry dataset derivative (`cate_dataset.csv`) was used locally and in DataSphere. Target: observed Temazepam minus placebo sleep efficiency, in percentage points. Features: age and sex (Female=0, Male=1). Both timing metadata files record SHA-256 `f25ba3997c4712866c382a9d187572ac44eeadd848650d85d85dedcafda82fb6`, independently verified against the supplied source CSV when assembling this package. The participant-level CSV and per-subject prediction export are intentionally excluded; prepare the dataset using the existing project workflow and authorized source data. The notebook copy preserves original code cells but clears outputs for privacy and reproducibility.

Evaluation used leave-one-out cross-validation (22 outer folds), with a StandardScaler and RidgeCV (alphas 0.01, 0.1, 1, 10, 100; five-fold inner CV). The scaler is fitted on each outer training set before RidgeCV performs its inner splits; this reproduces the original workflow but does not fit preprocessing independently within every inner split. The final model uses StandardScaler and Ridge(alpha=10), fitted on all 22 subjects. The reference baseline predicts the outer-training mean. This educational model is not clinically validated.

| Method | MAE (pp) | RMSE (pp) | R² |
|---|---:|---:|---:|
| Ridge Regression | 4.4011 | 5.4463 | -0.1365 |
| Mean baseline | 4.5193 | 5.3520 | -0.0975 |

Ridge has slightly lower MAE but worse RMSE and R² than the baseline; the negative R² does not support strong predictive performance. The focus is infrastructure and reproducibility, not a medical recommendation.

## Timing protocol

Identical benchmark code: 30 measured repetitions per environment after one warm-up per operation, with numerical libraries limited to one thread. Each repetition runs the 22-fold evaluation, fits a fresh final model, and predicts five fixed examples. The reported durations exclude environment startup, file loading, network/API round trips and deployment. The local system used Windows 11 / Python 3.13.5 / scikit-learn 1.6.1; DataSphere used Linux / Python 3.10.12 / scikit-learn 1.2.2. Full metadata is included. Hardware and library differences are confounding factors.

| Operation | Local mean (ms) | DataSphere mean (ms) | Local median (ms) | DataSphere median (ms) | Local SD (ms) | DataSphere SD (ms) |
|---|---:|---:|---:|---:|---:|---:|
| LOOCV | 752.532 | 741.677 | 537.890 | 742.058 | 384.663 | 5.853 |
| Final fit | 2.687 | 3.227 | 2.068 | 3.201 | 1.266 | 0.171 |
| Five predictions | 1.035 | 1.101 | 0.786 | 1.099 | 0.508 | 0.043 |

DataSphere exhibited much lower observed LOOCV variability (coefficient of variation approximately 0.79% versus 51.12%). The local median was lower for all three operations. Local timing changed substantially over the sequence; the cause is unknown. All 30 runs are retained in each environment. These are descriptive results from one session per environment; nominal Student t intervals in `comparison_statistics.csv` assume conditions not established here and should not be treated as evidence of statistical significance or a universal cloud advantage.

![LOOCV execution sequence](figures/loocv_ms_sequence.png)

![Relative timing variability](figures/timing_variability.png)

Additional figures in `figures/` show the other operation sequences and timing distributions.

## ONNX and deployment status

A conversion of the full scaler-plus-Ridge pipeline to ONNX (opset 15, float32 input of shape [N, 2]) and an ONNX Runtime comparison on five examples were reported successful during the DataSphere session. The reported maximum absolute prediction difference was approximately 1.36e-7 percentage points. The actual ONNX file and verification CSV are not included in this package, so that comparison is not independently revalidated here. The included notebook is the earlier training/benchmark version; it does not contain the later ONNX cells.

Model registration was blocked by the message `Project does not have any Jupyter kernels`, despite successful notebook code execution. The cause was not established. The planned managed inference node and horizontal autoscaling remain untested. Do not equate notebook inference or the existing VM worker experiments with managed endpoint autoscaling.

## Reproduction

To regenerate descriptive statistics and all seven charts from the recorded measurements, install NumPy, pandas, SciPy and Matplotlib, then run `python analyze_timings.py` from this folder. This requires neither the participant-level dataset nor cloud access.

For new benchmark runs, copy your authorized `cate_dataset.csv` into a separate working directory with `benchmark_ml.py`. Install NumPy, pandas, scikit-learn and threadpoolctl. Match the environment metadata when possible. Run `python benchmark_ml.py --environment local` locally and `python benchmark_ml.py --environment datasphere` in DataSphere. The notebook can also reproduce the original workflow in a separate JupyterLab working directory containing the dataset. Do not overwrite the archived measurements with a new run. Do not publish generated per-subject outputs or sensitive files without checking redistribution permissions.
