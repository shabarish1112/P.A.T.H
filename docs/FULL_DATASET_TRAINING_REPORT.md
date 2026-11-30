# Actual population and resource scope

Generated from the locked Level 4.1 artifacts; original evaluations remain preserved.

Operational eligible population: 200000 transactions; all 1000 original positive labels survived source/eligibility checks. No full 200000-row training claim is made. The separate constructed cohort has 8732 records and all 8732 historical feature rows were processed. Training used 2828, validation 2292 and test 3612 distinct observations. Final scoring repeats the same 3612 rows across 12 frozen model/seed choices; it is not 43344 independent observations.

Current resource evidence: 8243508 KiB physical RAM total, 806508 KiB free. API process peak working set 319803392 bytes since startup, including diagnostics and experiments; not isolated detector memory.

Full national extraction/training remains deferred with approximately 0.8 GiB free physical RAM. Original extractor retains many Python snapshot objects and is not certified for that memory budget. New research persistence supports resumable 500-row batches; the first live run preceded that optimization and its timings include individual writes. Exact-config resume and sealed-holdout protection are regression-tested. No GPU or production throughput claim is made.
