# Performance benchmarks — closure increment

Authenticated sequential HTTP on the same Windows development machine. Dataset: 939,116 canonical records plus 80,500 published enrichment records and a 200,000-row legacy read model. One first request and ten warm samples per endpoint; nearest-rank p95 is the maximum of ten warm samples. Zero HTTP errors in all measured paths.

Intel(R) Core(TM) i5-8350U CPU @ 1.70GHz; RAM 8441352192 bytes.

The before batch ran before enrichment on a fresh API process. The after batch used a restarted process, but browser requests had already touched some routes. OS/Mongo caches were NOT cleared. These are first-request/warm figures, not verified cold-cache or production load measurements.

| Endpoint | Before first / median / p95 ms | After first / median / p95 ms |
|---|---:|---:|
| `/api/analytics/summary` | 313.00 / 13.91 / 22.69 | 36.78 / 25.65 / 41.82 |
| `/api/v1/ecosystem/contractors?limit=25` | 18.46 / 17.54 / 36.52 | 30.06 / 20.70 / 26.08 |
| `/api/v1/ecosystem/profile/contractors/SYN-CON-0` | 112.53 / 73.66 / 96.32 | 120.22 / 74.65 / 86.61 |
| `/api/v1/ecosystem/profile/contractors/SYN-CON-0?as_of=2018-03-31` | Not available before implementation | 82.87 / 67.01 / 80.06 |
| `/api/transactions?limit=25` | 16.26 / 14.17 / 16.77 | 36.31 / 21.90 / 34.96 |
| `/api/v1/ecosystem/projects?state_id=PATH-GEO-11&limit=25` | 51.74 / 31.96 / 61.17 | 28.08 / 21.56 / 23.91 |
| `/api/v1/ecosystem/search/all?q=SYN-CON-0` | 85.31 / 71.25 / 81.87 | 94.19 / 72.22 / 112.01 |
| `/api/v1/governance/cases?limit=25` | Not available before implementation | 46.66 / 25.86 / 33.84 |
| `/api/v1/governance/documents?contractor_id=SYN-CON-0&limit=25` | Not available before implementation | 32.77 / 25.51 / 30.81 |
| `/api/v1/governance/contractors/SYN-CON-1/lifecycle?as_of=2017-03-31&compare_to=2022-03-31` | Not available before implementation | 98.96 / 92.51 / 120.90 |

Raw samples: .local/closure-before-benchmark.json and .local/closure-after-benchmark.json. Compound dataset/entity/effective-date/revision indexes were added for lifecycle reads; dataset/id/revision uniqueness protects revisions. No new query-plan or load certification is claimed.

## Level 3 local measurements, 27 November 2026

Before read models, expenditure took 25,177 ms and invoice analysis exceeded 90 seconds. Current unfiltered local calls measured expenditure 5,126 ms, payments 5,980 ms, risk 5,148 ms and executive 3,848 ms. These are single measurements, not p95.

Five sequential warm requests with financial_year=2024&limit=3 measured nearest-rank p95 of 104 ms expenditure, 155 ms payments and 218 ms risk. Raw samples: .local/level3-warm-benchmark.json. No cold-cache, concurrency or production load claim. Published derived projections contain 200,000 cash rows and 80,000 invoices, without adding source transactions. Runtime has read-only projection access; explicit privileged rebuild is required after source corrections.

## Level 4 measured execution

The 900-snapshot transaction benchmark processed 300 training, 300 validation and 300 test observations. Four CPU algorithms completed; full API wall time was 45.108 seconds including streamed historical extraction, registration, protected evaluation and inference. Per-model timing/artifact sizes are in MODEL_COMPARISON_REPORT.md. Six additional analytical grains each completed a 30-snapshot IF smoke run. These are bounded samples, not full 200,000-observation model evaluation.

Windows reported 8,243,508 KiB total physical RAM and only 803,088 KiB free before the run. Full extraction/training was deferred rather than risking an out-of-memory failure. Peak working set and full throughput were not measured. Browser training ran more slowly when full regressions competed for memory; sequential verification is used. No production concurrency claim.
