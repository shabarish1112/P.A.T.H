# Geographic coverage audit

Active dataset audited: cb84a287-fcb9-41c7-acda-c9e274204484

Read-only queries ran against the active preserved MongoDB dataset. Geography was assessed from stored fields, not inferred from agency names or entity counts.

| Collection | Rows | Missing state ID | Missing district ID | Missing city ID |
|---|---:|---:|---:|---:|
| government_organizations | 95 | 95 | 95 | 95 |
| contractors | 1000 | 1000 | 1000 | 1000 |
| projects | 5000 | 5000 | 5000 | 5000 |
| tenders | 5000 | 5000 | 5000 | 5000 |
| invoices | 80000 | 80000 | 80000 | 80000 |
| financial_transactions | 200000 | 200000 | 200000 | 200000 |

Only organization records carry a state name, Karnataka, on 75 agency records. No canonical state, union territory, district, city, village, rural jurisdiction or contractor location identifiers are stored in the audited collections. Verified state/UT/district/city coverage and multi-state contractor counts therefore cannot be established. Missing data is not evidence of zero actual geographic activity.

State-level project, tender, invoice and transaction totals and disbursements cannot be assigned to verified states. The actual transaction grouping has a null state bucket, shown below. Invalid relationships, duplicates and historical assignments cannot be certified without reference records.

## Actual MongoDB aggregation results

```json
{
  "dataset_id": "cb84a287-fcb9-41c7-acda-c9e274204484",
  "collections": {
    "government_organizations": {
      "count": 95,
      "geographic_fields": {
        "state": {
          "distinct_values": [
            "Karnataka"
          ],
          "missing": 20
        },
        "state_id": {
          "distinct_values": [],
          "missing": 95
        },
        "district_id": {
          "distinct_values": [],
          "missing": 95
        },
        "city_id": {
          "distinct_values": [],
          "missing": 95
        },
        "village_id": {
          "distinct_values": [],
          "missing": 95
        },
        "jurisdiction": {
          "distinct_values": [],
          "missing": 95
        },
        "registered_state_id": {
          "distinct_values": [],
          "missing": 95
        },
        "operating_state_ids": {
          "distinct_values": [],
          "missing": 95
        }
      }
    },
    "contractors": {
      "count": 1000,
      "geographic_fields": {
        "state": {
          "distinct_values": [],
          "missing": 1000
        },
        "state_id": {
          "distinct_values": [],
          "missing": 1000
        },
        "district_id": {
          "distinct_values": [],
          "missing": 1000
        },
        "city_id": {
          "distinct_values": [],
          "missing": 1000
        },
        "village_id": {
          "distinct_values": [],
          "missing": 1000
        },
        "jurisdiction": {
          "distinct_values": [],
          "missing": 1000
        },
        "registered_state_id": {
          "distinct_values": [],
          "missing": 1000
        },
        "operating_state_ids": {
          "distinct_values": [],
          "missing": 1000
        }
      }
    },
    "projects": {
      "count": 5000,
      "geographic_fields": {
        "state": {
          "distinct_values": [],
          "missing": 5000
        },
        "state_id": {
          "distinct_values": [],
          "missing": 5000
        },
        "district_id": {
          "distinct_values": [],
          "missing": 5000
        },
        "city_id": {
          "distinct_values": [],
          "missing": 5000
        },
        "village_id": {
          "distinct_values": [],
          "missing": 5000
        },
        "jurisdiction": {
          "distinct_values": [],
          "missing": 5000
        },
        "registered_state_id": {
          "distinct_values": [],
          "missing": 5000
        },
        "operating_state_ids": {
          "distinct_values": [],
          "missing": 5000
        }
      }
    },
    "tenders": {
      "count": 5000,
      "geographic_fields": {
        "state": {
          "distinct_values": [],
          "missing": 5000
        },
        "state_id": {
          "distinct_values": [],
          "missing": 5000
        },
        "district_id": {
          "distinct_values": [],
          "missing": 5000
        },
        "city_id": {
          "distinct_values": [],
          "missing": 5000
        },
        "village_id": {
          "distinct_values": [],
          "missing": 5000
        },
        "jurisdiction": {
          "distinct_values": [],
          "missing": 5000
        },
        "registered_state_id": {
          "distinct_values": [],
          "missing": 5000
        },
        "operating_state_ids": {
          "distinct_values": [],
          "missing": 5000
        }
      }
    },
    "invoices": {
      "count": 80000,
      "geographic_fields": {
        "state": {
          "distinct_values": [],
          "missing": 80000
        },
        "state_id": {
          "distinct_values": [],
          "missing": 80000
        },
        "district_id": {
          "distinct_values": [],
          "missing": 80000
        },
        "city_id": {
          "distinct_values": [],
          "missing": 80000
        },
        "village_id": {
          "distinct_values": [],
          "missing": 80000
        },
        "jurisdiction": {
          "distinct_values": [],
          "missing": 80000
        },
        "registered_state_id": {
          "distinct_values": [],
          "missing": 80000
        },
        "operating_state_ids": {
          "distinct_values": [],
          "missing": 80000
        }
      }
    },
    "financial_transactions": {
      "count": 200000,
      "geographic_fields": {
        "state": {
          "distinct_values": [],
          "missing": 200000
        },
        "state_id": {
          "distinct_values": [],
          "missing": 200000
        },
        "district_id": {
          "distinct_values": [],
          "missing": 200000
        },
        "city_id": {
          "distinct_values": [],
          "missing": 200000
        },
        "village_id": {
          "distinct_values": [],
          "missing": 200000
        },
        "jurisdiction": {
          "distinct_values": [],
          "missing": 200000
        },
        "registered_state_id": {
          "distinct_values": [],
          "missing": 200000
        },
        "operating_state_ids": {
          "distinct_values": [],
          "missing": 200000
        }
      }
    }
  },
  "disbursements_by_stored_state": [
    {
      "_id": null,
      "transactions": 200000,
      "amount_paise": {
        "low": -1703537889,
        "high": 17,
        "unsigned": false
      }
    }
  ],
  "projects_by_stored_state": [
    {
      "_id": null,
      "count": 5000
    }
  ]
}
```

Queries used dataset_id equality; distinct(field), countDocuments with $exists:false, and $group by stored state with sum(amount_paise). The executed query source is .local/geographic-audit.js. No source records were modified.

## National migration follow-up — 27 November 2026

The original audit above remains the preserved baseline assessment. National dataset 39030076-9e22-4f97-9d16-ff4b0f186be1 now has project-derived geographic references and activity mapped to all 36 current jurisdictions. Curated references total 40 including country and predecessor jurisdictions; synthetic places total 2,340. There are no officially verified imported LGD records. Actual MongoDB counts and source classifications are captured in NATIONAL_DATASET_MIGRATION_REPORT.md and .local/national-verification.json.
