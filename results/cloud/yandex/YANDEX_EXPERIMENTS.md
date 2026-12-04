# Yandex Cloud public-cloud experiments

**Experiment date:** 3 December 2026 (UTC)
**Application:** Sleep Treatment Effect API
**Repository revision on VM:** `5163d6e` (application/runtime files unchanged from `273d625`)

## 1. Objective and environment

Deploy the same exploratory ML inference service used in the OpenStack private-cloud experiment and measure its internal API performance, worker scaling, resource consumption and remote response latency.

| Component | Configuration |
|---|---|
| Platform | Yandex Cloud Compute Cloud, ru-central1-d |
| VM | 2 vCPUs, 4 GiB allocated RAM, 20 GiB HDD |
| Guest CPU | Intel Xeon Ice Lake; one reported core with two threads |
| Guest OS | Ubuntu 24.04.5 LTS, x86_64, KVM |
| Docker / ApacheBench | 29.1.3 / 2.3 |
| Image | `sleep-treatment-api:v2`, observed ID `d23dec465d90` |
| Runtime | Python 3.13.5, FastAPI 0.165.0, Uvicorn 0.54.0 |
| ML libraries | scikit-learn 1.6.1, NumPy 2.1.3, SciPy 1.15.3, pandas 2.2.3, Joblib 1.4.2 |
| Model | StandardScaler + Ridge Regression, age and sex inputs |
| Access | SSH key authentication, restricted SSH ingress, API published on VM loopback only |

The observed Python base image digest and main runtime package versions match the OpenStack experiment. The Dockerfile does not lock the base-image digest or every transitive dependency, and identical image IDs are not claimed. The VM's CPU generation, reported topology and storage differ from OpenStack. No claim is made about provider-wide performance.

## 2. Deployment and functional verification

On an authorized Linux VM, from the repository root, the following commands reproduce the tested setup (use unused container names and ports):

```bash
sudo docker build -t sleep-treatment-api:v2 .
sudo docker run -d --name sleep-treatment-api-v2 \
  -p 127.0.0.1:8002:8000 sleep-treatment-api:v2
sudo docker run -d --name sleep-treatment-api-w2 \
  -p 127.0.0.1:8003:8000 sleep-treatment-api:v2 \
  uvicorn app.app:app --host 0.0.0.0 --port 8000 --workers 2
curl -sS http://127.0.0.1:8003/health
curl -sS -X POST http://127.0.0.1:8003/predict \
  -H 'Content-Type: application/json' -d '{"age":48,"sex":"Female"}'
```

Both worker configurations returned healthy status and the expected fixed prediction of +2.552 sleep-efficiency percentage points. The remote connection forwarded Windows loopback port 8004 to VM loopback port 8003. SSH connection establishment was intermittently unsuccessful; the tunnel was established and all measured remote requests subsequently succeeded. No credentials or live IP addresses are required for reproduction of the saved analysis.

The ML model was trained on only 22 subjects. Its prediction is an exploratory proof of concept, not a clinically validated treatment recommendation.

## 3. Experimental design

ApacheBench ran on the same VM as the containers, using loopback, default connection behavior (no explicit keep-alive), and a fixed synthetic prediction body. Five-second pauses separated repeated runs. Worker comparisons alternated one and two workers for each repetition; only one container received benchmark load at a time. Both containers remained running. Unlike OpenStack, the initial resource-monitoring run was performed after the worker comparison.

| Series | Design | Runs | Measured requests |
|---|---|---:|---:|
| Baseline | 1 worker; health and predict; C=1,10; 3 × 1,000 per setting | 12 | 12,000 |
| Worker comparison | Predict; 1,2 workers; C=1,10; 3 × 1,000 per setting | 12 | 12,000 |
| Initial resource run | Predict; 1 worker; C=10; 1,000 | 1 | 1,000 |
| Matched resource runs | Predict; 1 and 2 workers; C=10; 3,000 each | 2 | 6,000 |
| Remote | 2 workers; health and predict; sequential; 3 × 100 per endpoint | 6 | 600 |
| Total | Excludes preliminary checks and warm-ups | 33 | 31,600 |

For internal tests, latency is the first ApacheBench `Time per request` value. Repeated-run results use arithmetic means and sample SD; mean P95 is the mean of per-run percentiles, not a pooled percentile. Docker stats were sampled before, during and after load; effective intervals were about two seconds. There were 22 samples in the three monitoring logs.

## 4. Internal results

### Baseline (one worker)

| Endpoint | C | Throughput (req/s) | Mean latency (ms) | Mean P95 (ms) |
|---|---:|---:|---:|---:|
| /health | 1 | 870.29 ± 1.56 | 1.149 ± 0.002 | 1.00 ± 0.00 |
| /health | 10 | 1149.73 ± 17.68 | 8.699 ± 0.134 | 10.33 ± 0.58 |
| /predict | 1 | 391.97 ± 3.12 | 2.551 ± 0.021 | 3.00 ± 0.00 |
| /predict | 10 | 455.95 ± 0.16 | 21.933 ± 0.008 | 26.00 ± 0.00 |

![Baseline throughput](analysis/endpoint_throughput_rps.png)

### Worker comparison

| Workers | C | Throughput (req/s) | Mean latency (ms) | Mean P95 (ms) |
|---|---:|---:|---:|---:|
| 1 | 1 | 389.65 ± 2.97 | 2.567 ± 0.020 | 3.00 ± 0.00 |
| 1 | 10 | 457.45 ± 0.69 | 21.861 ± 0.033 | 26.00 ± 0.00 |
| 2 | 1 | 384.84 ± 3.28 | 2.598 ± 0.022 | 3.00 ± 0.00 |
| 2 | 10 | 514.74 ± 6.54 | 19.429 ± 0.248 | 30.67 ± 0.58 |

At C=10, two workers increased mean throughput by 12.52% and reduced mean latency by 11.12%, while mean P95 increased by 17.95%. At C=1 throughput declined by 1.24%. Two workers are therefore a throughput/latency trade-off, not an unconditional improvement.

![Worker throughput](analysis/worker_throughput_rps.png)
![Worker P95](analysis/worker_p95_ms.png)

### Matched resource runs (one run per setting)

| Metric | 1 worker | 2 workers |
|---|---:|---:|
| Requests / concurrency | 3000 / 10 | 3000 / 10 |
| Duration (s) | 6.674 | 5.834 |
| Throughput (req/s) | 449.52 | 514.20 |
| Mean latency (ms) | 22.246 | 19.448 |
| P95 (ms) | 27 | 31 |
| Peak observed CPU (%) | 101.08 | 171.57 |
| Peak observed RAM (MiB) | 106.4 | 231.7 |
| Peak observed memory (%) | 2.72 | 5.92 |
| Monitoring samples | 8 | 8 |

Docker CPU uses approximately 100% per logical CPU, so 200% corresponds to both vCPUs. Resource peaks are sampled observations, not true instantaneous maxima. The extra worker added 125.3 MiB of peak observed memory. The initial resource run separately recorded 449.47 req/s, 22.248 ms mean latency, 27 ms P95 and six monitoring samples. All 31,000 saved internal requests completed; ApacheBench reported zero failures and zero non-2xx responses.

![Observed CPU](analysis/resource_cpu_pct.png)
![Observed RAM](analysis/resource_ram_mib.png)

## 5. Remote latency

The Windows Python client used the same sequential benchmark protocol as the OpenStack remote experiment: three runs of 100 measured requests per endpoint, five warm-up requests per run, two-second pauses, 10-second HTTP timeout setting, fixed payload, response validation, fresh HTTP requests, and two Uvicorn workers. The measured interval covers request opening through complete response-body read and closure, before JSON validation. Percentiles use nearest rank over pooled successful observations. The network path differs: SSH over a public-IP connection rather than the university VPN/SSH path used for OpenStack.

| Metric | /health | /predict |
|---|---:|---:|
| Successful / measured | 300/300 | 300/300 |
| Throughput (req/s) | 7.096708 | 6.618000 |
| Mean (ms) | 140.798802 | 150.957398 |
| Sample SD (ms) | 39.364670 | 138.939462 |
| P50 (ms) | 133.9242 | 134.5004 |
| P95 (ms) | 193.3575 | 194.0289 |
| P99 (ms) | 262.1467 | 310.4346 |
| Maximum (ms) | 537.3729 | 2296.5811 |

All 600 measured requests succeeded with zero reported transport errors and non-2xx responses. The maximum prediction latency of approximately 2.297 s is retained; its cause is unknown. This is measured end-to-end response latency, not isolated network latency or maximum server capacity.

![Remote latency summary](remote_latency/figures/remote_latency_summary.png)
![Remote latency sequence](remote_latency/figures/remote_latency_sequence.png)
![Remote latency ECDF](remote_latency/figures/remote_latency_ecdf.png)

## 6. Reproduction and data integrity

The original compressed archive was transferred and verified on the VM and Windows using SHA-256:

`bb50a2dcd2e5dc04b5883dd9adabc8538bb7246acb9d3ab53ea8fcf090cde0d1`

The extracted dataset contained 32 TXT files (30 benchmark/monitor logs and two environment/package records). The local analysis validated 24 repeated runs, three resource runs, 22 resource samples and 31,000 internal requests. The remote analyzer validated 600 measured requests against the summaries. From the repository root:

```cmd
python -m pip install -r requirements-analysis.txt
python src\analyze_cloud_benchmarks.py --platform yandex --input results/cloud/yandex/sleep-cloud-benchmarks --output results/cloud/yandex/analysis
python src\analyze_remote_latency.py --platform public --input results/cloud/yandex/remote_latency
```

`public` is the supported remote-script platform label; the directory identifies Yandex Cloud. These analysis commands operate on saved data and need no running VM. See [internal summaries](analysis/), [remote request data](remote_latency/remote_requests.csv) and [cloud comparison](../comparison/CLOUD_COMPARISON.md).

## 7. Limitations

The experiments compare two particular deployments, not identical physical hardware. Shared infrastructure, co-located ApacheBench, fixed test order and payload, differing resource-test durations, three repeated runs per condition and one resource run per worker count limit generalization. CPU topology may contribute to the different scaling behavior, but the cause was not isolated. Remote network paths and measurement sessions differ. No actual comparative billing measurements, horizontal autoscaling tests, long-term availability measurements, clinical accuracy claims or statistical significance claims are supported by this experiment.
