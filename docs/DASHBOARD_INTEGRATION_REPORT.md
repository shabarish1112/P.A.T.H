# Dashboard integration report

The settings active_dataset_id pointer is now authoritative for both the legacy transaction pipeline and ecosystem registry. Older ecosystem-only installations retain a compatibility fallback until a canonical dataset is selected. Selecting a legacy dataset does not silently serve a different ecosystem dataset.

Import stages records, validates counts, builds the legacy read model, marks readiness and activates the same dataset ID. Read-model records exclude protected labels. Existing transaction APIs, summary analytics, model inputs, investigation and review interfaces resolve through the established settings repository. Incompatible older model runs remain excluded by the existing dataset/run match check.

The legacy and canonical national disbursement sums independently equal 75,605,873,439 paise. Both transaction APIs count 200,000 records. Dataset selection is administrator-only, records an audit intent through the existing audit service, invalidates analytics caches and reloads UI state to clear cursors. Rollback to the preserved baseline and reactivation were verified in a real browser.

The executive dashboard now includes database-derived contract, contractor, project and geographic expenditure metrics and an explicit dataset selector. Geographic filters in that panel apply to that panel; complete application-wide department/scheme/city filters remain pending. Current ML endpoints retain their existing behavior; no new model training or accuracy claim was made. Existing ML row limits may need configuration for 200,000-row execution.

The verified instance uses the isolated path_government database. Existing local deployment .env files were preserved. Configure the backend for this database deliberately before expecting the national selector in another running instance.

Government ecosystem versions are excluded from the legacy retention sweep and reject legacy deletion requests. This preserves their prepared read models for rollback. The dedicated preservation test covers both behaviors; ordinary inactive legacy CSV retention remains available.
