# Sealed research benchmark v1

Generated from the locked Level 4.1 artifacts; original evaluations remain preserved.

ID: path-research-benchmark-v1. Operational scope: 39030076-9e22-4f97-9d16-ff4b0f186be1. Records are separate from every ecosystem source collection.

| Partition | Observations | Positive | Scenario/control groups |
| --- | --- | --- | --- |
| train | 2828 | 72 | 2804 |
| validation | 2292 | 288 | 2196 |
| test | 3612 | 288 | 3516 |

Configuration checksum: 04b857f8f8834d5b57f190e9caa075103d9591b106fbe9761d4c73451a4d316a. Feature checksum: f2b36047a9923e183cb7315aa283bf72b5fe590fa2aea4dd6100eccfafa145ff. Record checksum: 7ac6f564a84cf533094912aa8d5d93e16aef3e272130490a82cb374dd293cfe2.

The 8732 controlled records use 1000 pre-2017 financial context templates from the published national counterpart. The protected baseline has no recorded_at, so it was not backfilled or modified. New atomic synthetic payment/invoice/measurement/approval snapshots have explicit observation/availability dates. This is not a re-extraction of 8732 original payments.

Training occurs in calendar 2017, validation in 2022 and testing in 2025. Group IDs are opaque; related payment events remain within one partition. Final record IDs and checksums were sealed before experiments. Only training/validation labels were read during selection; final labels opened after candidate IDs and thresholds were frozen. The holdout is permanently consumed. Repeating tuning returns 409. Exact-configuration recovery from an infrastructure failure reuses checksummed candidate artifacts; it cannot change a frozen selection.

Controls are explicitly constructed consistent observations, including documented emergency approvals, high-value valid payments and duplicate precursors. They are not claims of real-world normality. Positive prevalence is deliberately enriched for research; it is not national operational prevalence.
