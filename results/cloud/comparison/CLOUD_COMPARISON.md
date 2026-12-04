# Comparative evaluation: OpenStack and Yandex Cloud

## Research objective

Compare deployment portability, internal API throughput and latency, application-level worker scaling, observed resource consumption and remote responsiveness of the same exploratory sleep treatment effect inference service on a university private cloud and a public cloud. The service uses a containerized FastAPI application and a small Ridge Regression model. This is a cloud engineering comparison, not a clinical validation study.

## Experimental scope and comparability

| Item | OpenStack | Yandex Cloud |
|---|---|---|
| Experiment date (UTC) | 25 Nov 2026 | 3 Dec 2026 |
| VM allocation | 2 vCPUs, 4 GB RAM | 2 vCPUs, 4 GiB RAM |
| Guest OS | Ubuntu 24.04.4 LTS | Ubuntu 24.04.5 LTS |
| Guest CPU generation | Haswell | Ice Lake |
| Storage | 40 GB provisioned | 20 GiB HDD |
| Internal tool | ApacheBench 2.3 | ApacheBench 2.3 |
| Runtime | Same main pinned versions and model | Same main pinned versions and model |
| Remote access | University VPN + SSH tunnel | Public-IP SSH tunnel |
| Internal measured requests | 31,000 | 31,000 |
| Remote measured requests | 600 | 600 |
| Measured runs | 33 | 33 |

Total: **63,200 measured requests in 66 runs**, zero reported failures and non-2xx responses in the supplied summaries. Preliminary, warm-up and preflight requests are excluded. Internal HTTP success is not a semantic check of every prediction; remote requests were validated by the benchmark client. Zero observed errors does not establish production reliability.

The repeated internal tests use three independent runs per setting in the experimental sense of separate executions, not a statistical guarantee of independence. Error bars represent sample SD across those runs. Internal P95 bars represent means of per-run P95, whereas remote P95 is pooled over successful requests. Resource results use one matched 3,000-request run per worker count at C=10. Full protocols are documented in the [OpenStack experiment](../openstack/OPENSTACK_EXPERIMENTS.md), [OpenStack remote experiment](../openstack/remote_latency/REMOTE_LATENCY_EXPERIMENT.md) and [Yandex experiment](../yandex/YANDEX_EXPERIMENTS.md).

## 1. Baseline performance

Both platforms use one worker for this series. C denotes concurrency.

| Endpoint | C | OpenStack req/s | Yandex req/s | OpenStack mean ms | Yandex mean ms |
|---|---:|---:|---:|---:|---:|
| /health | 1 | 450.16 | 870.29 | 2.223 | 1.149 |
| /health | 10 | 721.61 | 1149.73 | 13.875 | 8.699 |
| /predict | 1 | 142.41 | 391.97 | 7.050 | 2.551 |
| /predict | 10 | 133.74 | 455.95 | 74.772 | 21.933 |

At C=10, Yandex prediction throughput was approximately 3.41 times the OpenStack baseline, with mean latency 70.67% lower. This describes the tested VMs, not an intrinsic advantage of all public clouds.

![Baseline throughput](figures/endpoint_throughput.png)
![Baseline mean latency](figures/endpoint_mean_latency.png)
![Baseline P95](figures/endpoint_p95.png)

## 2. Worker scaling

The worker-comparison series is separate from the baseline series. At C=10:

| Metric | OpenStack 1W | OpenStack 2W | Yandex 1W | Yandex 2W |
|---|---:|---:|---:|---:|
| Throughput (req/s) | 137.98 | 354.83 | 457.45 | 514.74 |
| Mean latency (ms) | 72.488 | 28.209 | 21.861 | 19.429 |
| Mean P95 (ms) | 87.33 | 46.00 | 26.00 | 30.67 |

| Change from one to two workers | OpenStack | Yandex |
|---|---:|---:|
| C=1 throughput | -10.55% | -1.24% |
| C=10 throughput | +157.15% | +12.52% |
| C=10 mean latency | -61.08% | -11.12% |
| C=10 mean P95 | -47.33% | +17.95% |

At C=10, two-worker Yandex throughput remained 45.07% higher than two-worker OpenStack throughput. OpenStack, however, benefited more from the added worker. Yandex exhibited a throughput versus tail-latency trade-off. At C=1, neither deployment gained throughput from the second worker. The guest-reported CPU topology is a plausible contributor but the experiments do not establish causality. Worker processes are scaled within a single VM, not across VMs; no horizontal autoscaling has been tested.

![Worker throughput](figures/worker_throughput.png)
![Worker mean latency](figures/worker_mean_latency.png)
![Worker P95](figures/worker_p95.png)

## 3. Resource consumption

| Metric | OpenStack 1W | OpenStack 2W | Yandex 1W | Yandex 2W |
|---|---:|---:|---:|---:|
| Peak observed CPU (%) | 96.99 | 142.78 | 101.08 | 171.57 |
| Peak observed RAM (MiB) | 106.8 | 232.1 | 106.4 | 231.7 |

The second worker increased observed peak memory by 125.3 MiB on each deployment. Docker CPU can exceed 100% because the metric is scaled per logical CPU. These are sampled peaks, not true maximum utilization, aggregate CPU time or energy measurements. Similar memory footprints support portability of this workload, but do not imply identical costs or hardware efficiency.

![Peak observed CPU](figures/resource_cpu.png)
![Peak observed RAM](figures/resource_ram.png)

## 4. End-to-end remote performance

Both services use two workers. Each endpoint contributes 300 sequential measured requests per platform; all 1,200 remote requests succeeded.

| Metric (ms) | OpenStack health | Yandex health | OpenStack predict | Yandex predict |
|---|---:|---:|---:|---:|
| Mean | 138.03 | 140.80 | 144.07 | 150.96 |
| P50 | 126.29 | 133.92 | 129.24 | 134.50 |
| P95 | 201.23 | 193.36 | 205.16 | 194.03 |
| P99 | 269.87 | 262.15 | 323.63 | 310.43 |
| SD | 33.80 | 39.36 | 70.76 | 138.94 |
| Maximum | 356.61 | 537.37 | 1153.65 | 2296.58 |

Yandex prediction mean was 4.78% higher, while its P95 was 5.43% lower. Its observed maximum was approximately 1.99 times that of OpenStack, and its prediction latency SD was 96.37% higher. The long-latency observations are retained. Their causes are not known. These descriptive differences are not significance tests. Despite a large internal throughput difference, measured mean remote response times were relatively close. Network paths and test sessions differ, and internal and remote client methodologies differ; the results cannot isolate the network contribution or establish superiority of either provider's networking.

![Remote mean](figures/remote_mean.png)
![Remote P95](figures/remote_p95.png)
![Remote maximum](figures/remote_max.png)

## 5. Reproducible analysis

From the repository root, with the original benchmark summaries present:

```cmd
python -m pip install -r requirements-analysis.txt
python src\compare_clouds.py
```

The script reads the four summary CSV files from each platform, validates the expected experimental matrix and recorded request counts, and produces five CSV files and eleven PNG figures. It does not modify input data or execute requests against a live VM. It validates summaries, not independently re-auditing raw logs.

Outputs: [endpoint comparison](endpoint_comparison.csv), [worker comparison](worker_comparison.csv), [worker scaling](worker_scaling.csv), [resource comparison](resource_comparison.csv), [remote comparison](remote_comparison.csv).

Percentage change is calculated as `100 × (new − reference) / reference`. The cross-platform reference is OpenStack; the scaling reference is the corresponding one-worker result. Negative changes indicate reductions, not always improvements (the interpretation depends on the metric).

## 6. Conclusions and limitations

- The same containerized application was successfully deployed and functionally verified on both platforms.
- The tested Yandex VM had higher internal prediction throughput and lower internal latency under the measured conditions.
- OpenStack showed a larger throughput gain from two workers at C=10; Yandex showed higher throughput but worse P95 after adding the second worker.
- Both deployments had similar sampled memory footprints. End-to-end mean response times were close despite distinct network paths and different internal performance.
- Hardware, virtual CPU topology, shared infrastructure, fixed test order, co-located load generation, a single prediction payload, limited repetitions and different remote paths limit interpretation. These results do not prove maximum capacity, long-term reliability, clinical utility, or a provider-wide performance ranking. Actual comparative cost, horizontal scaling, automated provisioning and statistically powered comparisons remain outside the measured scope.
