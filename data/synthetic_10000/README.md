# P.A.T.H. synthetic research data

All organizations, payments, identifiers and outcomes are fictional. These files support development and
simulation evaluation, not real-world fraud-accuracy claims.

## Files and use

- On Datasets, use **Import complete training pack** to upload this ZIP or select all seven CSVs.
  Confirm replacement when needed, then click **Import, train and score**. All files are assigned by name.
  IF, EIF and DIF also start automatically after uploading; follow **Automatic ML analysis** for progress.
- For anomaly screening alone, the separate single-file uploader still accepts **transactions.csv only**.
- **vendors.csv** and **agencies.csv** are linked master tables imported by the complete-pack workflow.
  Every listed entity has at least two transactions. Entity profiles appear from the uploaded
transactions.
- **transaction_labels.csv** contains intentionally simulated case labels, stored separately from
  predictor data.
- **vendor_labels.csv** and **agency_labels.csv** count involvement in those simulated transactions.
  Involvement
  does not establish an organization's intent or make an entire organization a confirmed case.
- **temporal_splits.csv** assigns earlier records to train, then validation and later test periods
  without
  splitting a calendar day across periods. These are assignments, not fitted models or performance
results.
- **manifest.json** contains reproducibility seed, record counts and SHA-256 checksums.

## Scenarios

Ordinary payments coexist with inflated amounts, duplicate invoice payments, payments after cancellation,
and groups of payments below a per-approval limit whose combined value exceeds it. Counterexamples
include
large approved payments, legitimate payment batches and zero-value reversals.

The transaction target `is_simulated_fraud` is an artificial scenario assignment. It is not the same
target
as `injected_anomaly`: deliberately unusual legitimate payments also have injected_anomaly=true.
The latter column is for P.A.T.H.'s existing optional anomaly metrics and is excluded from its model
features.

## Important modeling details

The complete-pack importer validates every join and all entity label totals, trains the supervised
baseline using the supplied temporal split, and persists scores for all payments. Master and label
files are stored with that dataset. Profiles summarize scored payments; they do not independently
predict a vendor's or agency's guilt. Single CSV uploads retain the separate IF/EIF/DIF workflow.

Supervised context uses strictly earlier dates and preprocessing fits train only. Validation selects
the review threshold; test labels are held out. Targets, scenario names, generated IDs and anomaly
labels are excluded from predictors. Cancellation outcomes are excluded because their availability
at payment time is not established, so those cases may be missed. Scores are uncalibrated synthetic
pattern estimates, not real-world fraud probabilities. Shared entities can occur across periods;
unseen-entity generalization needs an additional grouped evaluation.

Agencies here are fictional spending units rather than a claim that 10,000 real departments exist.
Each has
two separately named programmes with independent fiscal-year sanctions. Names and IDs are consistent
within
this pack. Bank and tax references start with SYN and are deliberately not valid real account/tax
identifiers.
Transaction IDs are assigned after shuffling so scenario blocks do not occupy a predictable ID range.
The long tail includes sparse histories. Labels identify injected scenarios, not every possible
statistical outlier.

The default 50,000-row transaction file fits the project's default ML row limit. Upload it manually
to avoid
silently replacing an existing active dataset. Review held-out metrics after complete-pack training,
and follow automatic IF/EIF/DIF progress on Datasets. See docs/SUPERVISED_CLASSIFIER.md in the project.

Reproduce from the backend folder using:
` .\.venv\Scripts\python.exe scripts/generate_synthetic_pack.py --output ../data/new_synthetic_pack`
The generator refuses to overwrite existing folders or ZIP archives.
