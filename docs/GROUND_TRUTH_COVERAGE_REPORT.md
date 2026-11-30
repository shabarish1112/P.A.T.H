# Ground-truth coverage audit

Generated from the locked Level 4.1 artifacts; original evaluations remain preserved.

Active operational dataset: 39030076-9e22-4f97-9d16-ff4b0f186be1. 1000 records / 1000 unique transaction labels; 0 duplicates; 0 unresolved references. All labels describe unusual_processing_hour.

| Financial year | Positive transactions |
| --- | --- |
| 2011-12 | 40 |
| 2012-13 | 78 |
| 2013-14 | 62 |
| 2014-15 | 53 |
| 2015-16 | 61 |
| 2016-17 | 93 |
| 2017-18 | 66 |
| 2018-19 | 51 |
| 2019-20 | 60 |
| 2020-21 | 72 |
| 2021-22 | 67 |
| 2022-23 | 70 |
| 2023-24 | 80 |
| 2024-25 | 64 |
| 2025-26 | 70 |
| 2026-27 | 13 |

Only transactions have independent positive labels. Related identifiers are affected context, not independently verified positive entities:

| Related grain reference | Distinct affected IDs |
| --- | --- |
| invoice_id | 996 |
| contractor_id | 637 |
| project_id | 907 |
| agency_id | 403 |

Protected population by dataset version:

| Version | Scenario records |
| --- | --- |
| 39030076-9e22-4f97-9d16-ff4b0f186be1 | 1000 |
| 6ed0bec0-43ab-43c2-aff1-a72ea7d06190 | 250 |
| cb84a287-fcb9-41c7-acda-c9e274204484 | 1000 |

The original source lacks independent scenario-group metadata and explicit negative labels. Unlabelled does not mean verified normal. Protected per-record truth stays in the evaluator and ignored audit artifacts.
