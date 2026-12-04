# Cloud-Based Machine Learning for Sleep Treatment Effect Analysis

An exploratory machine learning project for estimating paired sleep-efficiency differences between **Temazepam and Placebo**, with a containerized inference API deployed and evaluated on **OpenStack (private cloud)** and **Yandex Cloud (public cloud)**. Developed for the Modern Cloud Computing Technologies course at Peter the Great St. Petersburg Polytechnic University (SPbPU).

The project combines:

- Sleep data analysis
- Treatment-effect analysis
- Machine Learning
- FastAPI
- Docker
- Public and private cloud deployment
- Reproducible performance benchmarking and comparative analysis

> **Important:** This project is an educational and exploratory proof-of-concept.
> It is not intended for clinical diagnosis, treatment recommendation, or medical decision-making.


**Experimental highlights:** 63,200 measured requests | 66 measured runs | zero reported failures or non-2xx responses | 33 cloud-performance figures. Preliminary and warm-up requests are excluded.

[Private-cloud experiments](results/cloud/openstack/OPENSTACK_EXPERIMENTS.md) · [Public-cloud experiments](results/cloud/yandex/YANDEX_EXPERIMENTS.md) · [Comparative evaluation](results/cloud/comparison/CLOUD_COMPARISON.md)

---

## Project Overview

This project investigates whether Machine Learning can be used to estimate how sleep outcomes change under **Temazepam treatment compared with Placebo**.

The analysis is based on the **Sleep-EDF Expanded – Sleep Telemetry** dataset from PhysioNet.

Each subject has two recorded nights:

- one **Placebo** night
- one **Temazepam** night

This paired design allows us to calculate an observed treatment effect for each participant.

The main outcome used for the deployed model is:

```text
Treatment Effect =
Sleep Efficiency under Temazepam
-
Sleep Efficiency under Placebo
```

A positive value means that Sleep Efficiency was higher during the Temazepam night.

A negative value means that Sleep Efficiency was lower during the Temazepam night.

---

## Dataset

Dataset:

**Sleep-EDF Expanded – Sleep Telemetry subset**

Source:

https://physionet.org/content/sleep-edfx/1.0.0/

The Sleep Telemetry subset contains:

```text
22 subjects
44 sleep recordings
22 Placebo nights
22 Temazepam nights
```

Each recording contains:

- PSG data
- sleep-stage annotations
- subject metadata
- treatment condition

The raw EDF files are **not included in this repository**.

---

## Data Processing

The processing pipeline extracts sleep-stage information from the hypnogram files and calculates sleep-related features.

The main extracted features include:

```text
Total Recording Time
Total Sleep Time
Sleep Efficiency
Sleep Onset Latency
Wake After Sleep Onset (WASO)
Wake Time
N1 Sleep
N2 Sleep
N3 Sleep
REM Sleep
```

Sleep stages 3 and 4 in the original annotations are combined into modern **N3 / Deep Sleep**.

---

## Treatment Effect Analysis

For each subject, the paired treatment effect is calculated as:

```text
Temazepam outcome - Placebo outcome
```

For Sleep Efficiency, the individual treatment effects showed considerable variability between participants.

```text
Positive treatment effects: 14 subjects
Negative treatment effects: 8 subjects
```

Mean Sleep Efficiency treatment effect:

```text
+2.32 percentage points
```

This variability motivated the exploration of individualized treatment-effect prediction.

---

## Statistical Results

The paired analysis produced the following average differences.

| Outcome | Placebo Mean | Temazepam Mean | Mean Effect |
|---|---:|---:|---:|
| Sleep Efficiency (%) | 88.26 | 90.58 | +2.32 |
| Total Sleep Time (min) | 427.57 | 442.16 | +14.59 |
| Sleep Onset Latency (min) | 23.00 | 17.43 | -5.57 |
| WASO (min) | 41.57 | 32.86 | -8.70 |

A paired Wilcoxon analysis produced:

| Outcome | p-value |
|---|---:|
| Sleep Efficiency | 0.063 |
| Total Sleep Time | 0.144 |
| Sleep Onset Latency | 0.423 |
| WASO | 0.027 |

These results should be interpreted as **exploratory** because of the small sample size and multiple statistical comparisons.

---

## Machine Learning Model

The deployed prediction model uses:

```text
Model: Ridge Regression
Input features:
- Age
- Sex

Target:
Individual Sleep Efficiency Treatment Effect
(Temazepam - Placebo)
```

Only simple pretreatment demographic variables are used in the deployed model.

This avoids using post-treatment outcome information as predictive input.

---

## Model Evaluation

Because the dataset contains only 22 subjects, model evaluation was performed using:

```text
Leave-One-Out Cross-Validation (LOOCV)
```

Results:

```text
MAE  = 4.40 percentage points
RMSE = 5.45 percentage points
R²   = -0.14
```

Mean-effect baseline:

```text
MAE  = 4.52
RMSE = 5.35
R²   = -0.10
```

The negative R² indicates that **Age and Sex alone do not provide strong predictive power for individual treatment-effect heterogeneity**.

This is an important result of the experiment rather than something hidden by the project.

The primary purpose of the deployed model is therefore to demonstrate an end-to-end **Machine Learning + API + Container + Cloud deployment workflow**.

---

## Treatment Effect Distribution

The project contains generated analysis figures inside the `results/` directory.

### Individual Sleep Efficiency Effects

![Paired Sleep Efficiency](results/paired_sleep_efficiency.png)

### Treatment Effect Distribution

![Treatment Effect Distribution](results/treatment_effect_distribution.png)

### Age vs Treatment Effect

![Age vs Treatment Effect](results/age_vs_treatment_effect.png)

---

## System Architecture

```mermaid
flowchart TD
    A[Sleep-EDF Sleep Telemetry] --> B[Metadata and sleep feature extraction]
    B --> C[Paired treatment-effect analysis]
    C --> D[Ridge Regression and LOOCV]
    D --> E[Serialized model and metadata]
    E --> F[FastAPI and Uvicorn]
    F --> G[Docker image]
    G --> H[OpenStack VM - private cloud]
    G --> I[Yandex Cloud VM - public cloud]
    H --> J[Internal loopback benchmark]
    I --> K[Internal loopback benchmark]
    H --> L[Remote Windows client via VPN and SSH]
    I --> M[Remote Windows client via SSH]
    J --> N[Saved logs and comparative analysis]
    K --> N
    L --> N
    M --> N
```

The same application, trained model and main pinned runtime dependencies were used in both environments. API host ports are bound to VM loopback; authorized clients access the service through SSH forwarding. OpenStack access also requires the university VPN. The application does not implement its own authentication or production TLS termination. Worker scaling is within one VM, not distributed horizontal scaling.

---

## REST API

The trained model is exposed using **FastAPI**.

Available endpoints:

| Endpoint | Method | Description |
|---|---|---|
| `/` | GET | Basic API information |
| `/health` | GET | Service health check |
| `/model-info` | GET | Model metadata and limitations |
| `/predict` | POST | Predict treatment effect |

FastAPI automatically provides interactive Swagger documentation at:

```text
http://127.0.0.1:8000/docs
```

---

## Prediction Example

Request:

```json
{
  "age": 48,
  "sex": "Female"
}
```

Example response:

```json
{
  "age": 48,
  "sex": "Female",
  "treatment": "Temazepam",
  "control": "Placebo",
  "predicted_treatment_effect": 2.552,
  "unit": "Sleep Efficiency percentage points",
  "interpretation": "Positive values indicate higher predicted Sleep Efficiency with Temazepam compared with Placebo. Negative values indicate lower predicted Sleep Efficiency.",
  "warning": "Exploratory proof-of-concept only. The model was trained on 22 subjects and is not intended for clinical decisions."
}
```

---

## Project Structure

```text
sleep-treatment-cloud-ml/
├── app/
│   └── app.py
├── model/
│   ├── model_metadata.json
│   └── treatment_effect_model.joblib
├── src/
│   ├── analyze_effects.py
│   ├── analyze_treatment_effect.py
│   ├── build_cate_dataset.py
│   ├── extract_sleep_features.py
│   ├── prepare_metadata.py
│   ├── train_effect_model.py
│   ├── train_final_model.py
│   ├── analyze_cloud_benchmarks.py
│   ├── benchmark_remote_api.py
│   ├── analyze_remote_latency.py
│   └── compare_clouds.py
├── results/
│   ├── paired_analysis.csv
│   ├── statistical_results.csv
│   ├── paired_sleep_efficiency.png
│   ├── treatment_effect_distribution.png
│   ├── age_vs_treatment_effect.png
│   └── cloud/
│       ├── openstack/
│       │   ├── OPENSTACK_EXPERIMENTS.md
│       │   ├── sleep-cloud-benchmarks/
│       │   ├── analysis/
│       │   └── remote_latency/
│       ├── yandex/
│       │   ├── YANDEX_EXPERIMENTS.md
│       │   ├── sleep-cloud-benchmarks/
│       │   ├── analysis/
│       │   └── remote_latency/
│       └── comparison/
│           ├── CLOUD_COMPARISON.md
│           ├── figures/
│           └── comparative CSV summaries
├── .dockerignore
├── .gitignore
├── Dockerfile
├── requirements.txt
├── requirements-analysis.txt
└── README.md
```

Selected files are shown; the original dataset and compressed cloud benchmark archives are excluded from Git.

---

## Running the API Locally

Install the required Python packages:

```bash
pip install -r requirements.txt
```

Start the FastAPI server:

```bash
python -m uvicorn app.app:app --reload
```

Open:

```text
http://127.0.0.1:8000/docs
```

---

## Running with Docker

Build the Docker image:

```bash
docker build -t sleep-treatment-api .
```

Run the container:

```bash
docker run --rm -p 127.0.0.1:8000:8000 sleep-treatment-api
```

Then open:

```text
http://127.0.0.1:8000/docs
```

Health check:

```text
GET /health
```

Expected response:

```json
{
  "status": "healthy"
}
```

---

## Docker Architecture

The Docker image contains only the components required to serve the model:

```text
Python Runtime
      +
FastAPI
      +
Machine Learning Dependencies
      +
Trained Model
      +
Model Metadata
```

Large raw EDF dataset files are excluded from the Docker image.

This keeps the deployment environment separate from the research dataset.

---

## Cloud Computing Goal

The course project investigates portability and performance of a containerized ML inference service in public and private infrastructure. It compares internal throughput and latency, the effect of Uvicorn worker count, sampled CPU and memory consumption, and end-to-end remote latency.

### Deployment environments

| Component | OpenStack | Yandex Cloud |
|---|---|---|
| Cloud model | University private cloud | Public cloud (Compute Cloud) |
| VM allocation | 2 vCPUs, 4 GB RAM | 2 vCPUs, 4 GiB RAM |
| Guest CPU generation | Haswell | Ice Lake |
| Guest OS | Ubuntu 24.04.4 LTS | Ubuntu 24.04.5 LTS |
| Storage | 40 GB provisioned | 20 GiB HDD |
| Runtime | Docker, FastAPI, Uvicorn | Docker, FastAPI, Uvicorn |
| Remote access | VPN + SSH tunnel | Restricted SSH ingress + SSH tunnel |
| Measured requests | 31,600 | 31,600 |

Both deployments were completed and functionally verified. No active public API port, public endpoint URL or live VM availability is assumed by this README. AWS, SageMaker and Kubeflow are potential alternative technologies, not deployed components of the measured system.

### Experimental protocol (per cloud)

| Series | Runs | Measured requests |
|---|---:|---:|
| Baseline: health/predict, one worker, C=1 and 10 | 12 | 12,000 |
| Prediction: one/two workers, C=1 and 10 | 12 | 12,000 |
| Initial resource measurement | 1 | 1,000 |
| Matched resource measurements, C=10 | 2 | 6,000 |
| Sequential remote health/predict, two workers | 6 | 600 |
| **Total** | **33** | **31,600** |

Internal ApacheBench tests use a fixed synthetic payload and run on the VM. Repeated settings use three runs of 1,000 requests; C denotes concurrency. Resource tests use Docker stats. Remote tests use three runs of 100 measured requests per endpoint, five warm-up requests per run and two-second pauses. Internal P95 values are averages of per-run percentiles; remote P95 is pooled over successful requests. Error bars for repeated internal tests represent sample standard deviation across three runs.

Across both clouds, the saved summaries record **63,200 measured requests in 66 runs**, with zero reported failures and non-2xx responses. This does not establish production reliability or semantic correctness of every internal prediction.

## Comparative Performance Results

### Baseline performance

At one worker and C=10, the tested Yandex Cloud VM achieved approximately 3.41 times the prediction throughput of the OpenStack VM and 70.67% lower mean latency.

| Metric: /predict, C=10 | OpenStack | Yandex Cloud |
|---|---:|---:|
| Throughput (requests/s) | 133.74 | 455.95 |
| Mean latency (ms) | 74.772 | 21.933 |
| Mean P95 (ms) | 91.67 | 26.00 |

![Baseline throughput](results/cloud/comparison/figures/endpoint_throughput.png)
![Baseline mean latency](results/cloud/comparison/figures/endpoint_mean_latency.png)

### Worker scaling

The worker-comparison series is separate from the baseline series. At C=10:

| Metric | OpenStack 1W | OpenStack 2W | Yandex 1W | Yandex 2W |
|---|---:|---:|---:|---:|
| Throughput (requests/s) | 137.98 | 354.83 | 457.45 | 514.74 |
| Mean latency (ms) | 72.488 | 28.209 | 21.861 | 19.429 |
| Mean P95 (ms) | 87.33 | 46.00 | 26.00 | 30.67 |

| Change from one to two workers | OpenStack | Yandex Cloud |
|---|---:|---:|
| Throughput | +157.15% | +12.52% |
| Mean latency | -61.08% | -11.12% |
| Mean P95 | -47.33% | +17.95% |

At C=1, adding a worker reduced throughput by 10.55% on OpenStack and 1.24% on Yandex Cloud. Two workers do not improve every metric; the Yandex C=10 result shows a throughput versus tail-latency trade-off.

![Worker throughput](results/cloud/comparison/figures/worker_throughput.png)
![Worker P95 latency](results/cloud/comparison/figures/worker_p95.png)

### Resource consumption

| Sampled peak | OpenStack 1W | OpenStack 2W | Yandex 1W | Yandex 2W |
|---|---:|---:|---:|---:|
| CPU (%) | 96.99 | 142.78 | 101.08 | 171.57 |
| RAM (MiB) | 106.8 | 232.1 | 106.4 | 231.7 |

The second worker added 125.3 MiB of sampled peak RAM on each platform. Docker CPU is scaled per logical CPU, so it can exceed 100%. These results come from one matched 3,000-request run per worker configuration at C=10 and do not establish true maximum resource consumption.

![Peak observed RAM](results/cloud/comparison/figures/resource_ram.png)

### Remote latency

| Metric (ms) | OpenStack health | Yandex health | OpenStack predict | Yandex predict |
|---|---:|---:|---:|---:|
| Mean | 138.03 | 140.80 | 144.07 | 150.96 |
| P95 | 201.23 | 193.36 | 205.16 | 194.03 |
| Maximum | 356.61 | 537.37 | 1153.65 | 2296.58 |

All 1,200 measured remote requests succeeded. Yandex prediction mean latency was 4.78% higher but P95 was 5.43% lower. Its observed 2.297-second maximum is retained; the cause is unknown. Mean remote performance was relatively close despite the large internal throughput difference. The distinct network paths and measurement sessions prevent isolating the network contribution or attributing the differences solely to the cloud provider.

![Remote mean latency](results/cloud/comparison/figures/remote_mean.png)

### Detailed experimental documentation

- [OpenStack deployment and internal experiments](results/cloud/openstack/OPENSTACK_EXPERIMENTS.md)
- [OpenStack remote latency protocol and results](results/cloud/openstack/remote_latency/REMOTE_LATENCY_EXPERIMENT.md)
- [Yandex Cloud deployment and experiments](results/cloud/yandex/YANDEX_EXPERIMENTS.md)
- [Comparative evaluation, all 11 comparison figures and CSV links](results/cloud/comparison/CLOUD_COMPARISON.md)

The cloud analysis produces 33 figures in total: 11 per platform and 11 comparative figures.

---

## Reproducibility

The repository separates raw research data, processing scripts, generated results, the serialized model and the deployment application. Raw Sleep-EDF files are excluded and must be obtained separately from PhysioNet. The existing model permits API experiments without re-downloading or retraining on the dataset. Full training reproduction may require configuring the original data paths and research dependencies.

To regenerate the cloud figures and summary tables from the saved data, run these commands from the repository root (Windows CMD or a shell supporting forward-slash paths):

```bash
python -m pip install -r requirements-analysis.txt
python src/analyze_cloud_benchmarks.py --platform openstack
python src/analyze_cloud_benchmarks.py --platform yandex --input results/cloud/yandex/sleep-cloud-benchmarks --output results/cloud/yandex/analysis
python src/analyze_remote_latency.py --platform openstack
python src/analyze_remote_latency.py --platform public --input results/cloud/yandex/remote_latency
python src/compare_clouds.py
```

The remote script uses `public` as the supported platform label for Yandex; its input path identifies the dataset. These commands analyze saved measurements, not live services. Comparative analysis validates summary CSVs, not an independent raw-log audit. Per-platform analysis produces five internal CSVs and eight internal figures; the saved remote dataset adds three CSVs and three figures per cloud. Comparison produces five CSVs and eleven figures.

For live remote experiments on authorized VMs, establish the SSH tunnels documented in the platform-specific guides. The service must be running; local forwarded ports 8001 (OpenStack) and 8004 (Yandex) target the two-worker service. Do not overwrite the original experimental dataset when repeating measurements.

The main dependencies are pinned, but all transitive dependencies and the base image digest are not locked in the Dockerfile. Hardware and network conditions cannot be guaranteed identical on a new VM.

---

## Limitations

The project has several important limitations:

- The dataset contains only 22 subjects.
- Available pretreatment demographic features are limited.
- Age and Sex alone show weak predictive power.
- The deployed model has negative cross-validation R².
- The analysis is exploratory rather than clinically validated.
- Sleep Efficiency is derived from the available annotated recording period.
- Statistical results should be interpreted cautiously because several outcomes were tested.
- The model must not be used for medical decision-making.
- The tested VMs differ in CPU generation, virtual CPU topology, storage and network access paths. Results are specific to those deployments, not a provider-wide ranking.
- Load generation shares the VM with the service; the workload uses one fixed prediction payload, two concurrency levels and limited repetitions.
- Resource peaks are sampled, and one matched run per worker setting is not sufficient to characterize long-term utilization.
- Internal and remote protocols differ, and network delay was not isolated. Latency spikes are retained; their causes are unknown.
- No statistical significance tests for cloud performance, actual comparative billing measurements, horizontal autoscaling, long-term availability or production security assessment were conducted.

---

## Future Work

Future extensions could include:

```text
Larger datasets
More pretreatment patient features
EEG-derived biomarkers
Advanced heterogeneous treatment-effect models
Causal Forests
Meta-learners
Neural treatment-effect models
Improved validation
Model monitoring
Higher-concurrency and sustained-load experiments
Horizontal scaling and automated provisioning
Measured cost/performance comparison
Kubeflow pipelines
```

A larger dataset with richer pretreatment information would be necessary for a more reliable personalized treatment-effect model.

---

## Technologies

```text
Python
Pandas
NumPy
SciPy
Scikit-learn
MNE
Matplotlib
Joblib
FastAPI
Uvicorn
Docker
OpenStack
Yandex Cloud
ApacheBench
SSH / OpenVPN
Cloud Computing
Machine Learning
```

---

## Educational Purpose

This repository demonstrates the workflow from:

```text
Medical Sleep Dataset
        ↓
Data Processing
        ↓
Statistical Analysis
        ↓
Machine Learning
        ↓
Model Evaluation
        ↓
REST API
        ↓
Docker
        ↓
Cloud Deployment
```

The emphasis is not only on model performance but also on **reproducibility, containerization, deployment, limitations, and cloud infrastructure**.

---

## Disclaimer

This software is provided for educational and research demonstration purposes only.

It is **not a medical device**, **not a clinical prediction system**, and **must not be used to recommend medication or treatment to patients**.
