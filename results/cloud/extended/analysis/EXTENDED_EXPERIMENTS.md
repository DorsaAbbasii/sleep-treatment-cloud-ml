# Extended benchmark: 50 randomized repetitions per configuration

## Scope and validation

This study extends the original 63,200-request comparison without replacing or pooling the original runs. OpenStack ran on 8 December 2026 (08:43–09:51 UTC) and Yandex Cloud on 4 December 2026 (13:05–13:52 UTC). Each VM ran 50 blocks, with all eight baseline and worker-comparison configurations appearing once per block in a randomized order. The schedule (seed 20261204), 1,000 requests per run, five-second pause, localhost port mapping and synthetic prediction payload were identical. The baseline uses one worker; the worker comparison uses one or two workers at concurrency 1 or 10. Baseline and worker-comparison series are separate even where their settings coincide. All 800 run logs, their event records, manifests and stderr logs were checked. Each stderr file contained normal ApacheBench progress messages only. All 800,000 requests completed, with zero reported failures and non-2xx responses. This is not a semantic check of every prediction or a demonstration of production reliability.

The original and extended experiments together account for 863,200 measured requests in 866 runs, excluding pilot/preflight/warm-up requests. Resource monitoring and remote latency were not repeated in this extension. The earlier charts for those metrics remain original measurements.

## Results

The new baseline prediction at concurrency 10 yielded 141.769 req/s on OpenStack and 453.505 req/s on Yandex (3.20 times as high). Mean latency was 70.705 ms versus 22.053 ms (68.81% lower). These differences describe the tested environments.

Worker-comparison results, concurrency 10, mean [nominal 95% t interval]:

| Metric | OpenStack 1W | OpenStack 2W | Yandex 1W | Yandex 2W |
|---|---:|---:|---:|---:|
| Throughput (req/s) | 142.76 [139.54, 145.98] | 343.42 [339.59, 347.25] | 452.37 [451.06, 453.69] | 512.54 [510.81, 514.26] |
| Mean latency (ms) | 70.38 [69.13, 71.64] | 29.16 [28.84, 29.49] | 22.11 [22.04, 22.17] | 19.51 [19.45, 19.58] |
| Mean per-run P95 (ms) | 88.08 [87.06, 89.10] | 47.52 [47.01, 48.03] | 26.44 [26.23, 26.65] | 31.00 [30.75, 31.25] |

| Change from one to two workers, C=10 | Original OpenStack | Extended OpenStack | Original Yandex | Extended Yandex |
|---|---:|---:|---:|---:|
| Throughput | +157.15% | +140.55% | +12.52% | +13.30% |
| Mean latency | -61.08% | -58.57% | -11.12% | -11.74% |
| Mean per-run P95 | -47.33% | -46.05% | +17.95% | +17.25% |

Original values are documented in the [original comparison](../../comparison/CLOUD_COMPARISON.md). In the extended study, the second worker still benefits concurrent throughput on both VMs, with a larger relative gain on OpenStack. Yandex still shows a tail-latency trade-off at concurrency 10. At concurrency 1, throughput decreased on both VMs (-9.57% and -3.13%). The direction of the principal original findings is reproduced, although effect sizes differ.

![Baseline throughput](figures/baseline_throughput_rps.png)

![Worker throughput](figures/worker-comparison_throughput_rps.png)

![Worker P95](figures/worker-comparison_p95_ms.png)

![Distribution of throughput](figures/worker_throughput_rps_boxplot.png)

![Throughput over time](figures/worker_throughput_sequence.png)

## Statistical method and limitations

The unit of replication is one benchmark run, not one HTTP request. Summary CSVs provide the mean, sample SD, median, observed min/max, coefficient of variation and lag-one Pearson correlation across 50 run observations. Nominal two-sided Student-t intervals use mean +/- 2.009575 * SD / sqrt(50), with 49 degrees of freedom. Worker comparisons also calculate within-block paired differences and nominal intervals for the mean difference. Percentage changes are ratios of means, not averages of per-block percentage changes. P50/P95/P99 are summaries of per-run percentiles (not pooled percentiles over individual requests). No response-level latency series is available in these ApacheBench logs. Zero SD in rounded integer percentile measurements does not imply zero underlying timing uncertainty.

All blocks were collected in one session per VM; randomization reduces order bias but does not establish independent sampling across days or eliminate temporal dependence. The nominal intervals quantify within-session variability under the independence assumption; they do not capture provider-wide uncertainty. For example, OpenStack 2-worker C=1 per-run P95 has lag-one correlation approximately 0.44. The two cloud sessions occurred on different dates, CPU and storage configurations differ, the load generator is co-located with the server, and only one synthetic prediction payload is used. Cross-cloud results are descriptive and not paired by real time; no causal provider effect, maximum capacity, clinical accuracy, or real cost comparison is inferred. No actual clinical recommendations are made.

## Reproduction

From the repository root, with the original downloaded archives or their extracted directories under `results/cloud/extended/{platform}/`:

```cmd
python -m pip install -r requirements-analysis.txt
python src\analyze_extended_clouds.py
```

The script uses Python 3.10+ and matplotlib 3.10 (tested in the analysis environment with matplotlib 3.10.8). It reads archives directly when available, otherwise reads their extracted directories. It validates the schedule, payload, expected configurations, counts, timing fields and progress logs. It produces four CSV files, a validation JSON and nine figures without making live network requests or modifying original logs. The original acquisition script is `src/extended_cloud_benchmark.py`.

- [Run-level results](extended_runs.csv)
- [Statistical summaries](extended_summary.csv)
- [Worker scaling and paired differences](extended_worker_scaling.csv)
- [Cloud comparison](extended_cloud_comparison.csv)
- [Validation](validation.json)

Original downloaded archive SHA256 digests:

- OpenStack: `9fa2e8328123a4d11290016582b5d618f35b94de554ef1c2494f84e85ad150c9`
- Yandex: `35feadea553dfbea89607f38b3fd2a85c1572c9ea14dfd716e1d4760c4fafbd5`
