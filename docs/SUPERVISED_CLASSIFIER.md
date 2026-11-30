# Supervised synthetic-payment baseline

P.A.T.H. now supports a separate supervised classifier trained from the synthetic
transaction labels. It does not replace IF/EIF/DIF, declare fraud, or use Ollama
to calculate scores. ML Control shows the active imported pack's held-out evaluation,
or the offline baseline when no pack is active. Single CSV uploads retain the
existing anomaly workflow.

## Import all seven files through the application

1. Sign in as an administrator and open **Datasets**.
2. Under **Import complete training pack**, select `data/synthetic_10000.zip`,
   or select all seven CSVs together from `data/synthetic_10000`.
3. Review **File assignments**. Original CSV filenames are required. A ZIP can
   contain the files at its root or inside one shared folder, as the generator creates.
4. Check replacement confirmation if another dataset is active.
5. Click **Import, train and score** and keep the page open until it completes.
   IF, EIF and DIF then run automatically in the background. Follow **Automatic ML analysis**
   for progress; the dashboard activates the IF result once all three finish.

The importer checks all payment-to-master IDs and exact names, complete label
joins, entity label totals, numeric values, and strictly chronological splits.
Any invalid payment rejects the complete pack. Files have a combined upload
limit of MAX_UPLOAD_MB (default 25 MiB); expanded ZIP data is capped at four times
that limit, up to 100 MiB. Per-file rows are capped by MAX_ROWS, ML_MAX_ROWS and
100,000. Archives with unsafe paths, duplicate names or unexpected files fail.

All seven originals are stored as dataset-scoped bounded chunks in MongoDB;
master records, model parameters, evaluation and all payment scores also persist
there. Labels validate/train/evaluate; they never enter prediction features.
Importing a complete pack archives the previous active dataset rather than
deleting it. Login accounts and the offline model files remain unchanged.

**Supervised payment results** on Datasets supports review filtering, pagination
and investigation links. Each score identifies its train, validation or test
group. Investigation displays the score separately from IF/EIF/DIF evidence.
Profiles show the linked master and aggregated payment review counts/highest
score. These are not independently trained vendor/agency fraud probabilities.
Only held-out test metrics measure unseen-period performance.

Training/scoring runs in the upload request on a bounded worker thread (up to
three minutes in the frontend). Import/model leases prevent overlapping runs;
activation occurs only after staging completes. Handled failures clean up staged
data and preserve the previous active dataset. A process crash can leave inactive
staging documents; inspect/recover these operationally. Set reverse-proxy request
timeouts accordingly; larger workloads need a durable job worker. A request timeout
does not cancel server work: refresh Dataset history before retrying.

The three new collections need the same scoped application privileges as the existing
dataset collections. For an existing local installation, run from the project root:

```powershell
.\backend\.venv\Scripts\python.exe backend/scripts/bootstrap_local_mongo.py
```

This uses the existing privileged local provisioning configuration, adds only the
listed collection permissions, and does not change existing passwords. Restart
the backend afterward. New Docker installations receive the grants through the
updated Mongo init script; existing Docker volumes need the equivalent privileged
provisioning update. Do not give the application identity a root role.
The new collections/indexes are additive and created during provisioning/startup.
Inactive bundle data is included in dataset deletion and retention cleanup.

## Train automatically from the labeled pack

Run in PowerShell from `C:\Users\shaba\Desktop\PATH`:

```powershell
.\backend\.venv\Scripts\python.exe backend/scripts/fraud_classifier.py train
```

This joins `transactions.csv`, `transaction_labels.csv`, and `temporal_splits.csv`
by unique transaction ID. Missing/extra/duplicate labels, invalid amounts, missing
invoice information, and overlapping split dates fail rather than silently
training on incorrect records. It currently accepts only the documented synthetic
label source, not real review actions as fraud ground truth.

Outputs in `.local/fraud-classifier/`:

- `model.json`: numeric scaler and logistic-regression parameters; no executable pickle.
- `evaluation.json`: validation/test metrics, confusion matrices, scenario breakdown,
  input checksums, chosen threshold, and limitations.
- `test_predictions.csv`: individual held-out predictions with synthetic labels for inspection.

Existing model directories are never overwritten. To retrain, use
`train --output .local/fraud-classifier-next` and inspect its evaluation before
choosing to replace any existing model. The ML Control card reads the default
directory only. A new server/deployment without these local files shows an
untrained state; artifacts are intentionally Git-ignored.

## Score another CSV

```powershell
.\backend\.venv\Scripts\python.exe backend/scripts/fraud_classifier.py predict --transactions data/synthetic_10000/transactions.csv --output .local/payment_scores.csv
```

The example re-scores the supplied pack; it is **not an independent evaluation**.
For genuinely new payments, change `--transactions` to a new file. Optionally add
`--history path/to/earlier_payments.csv`; history must end strictly before the new
file starts. Without history, each entity starts with no prior context and the
output explicitly identifies that limitation. New files do not need labels.

Required columns: `transaction_id,date,vendor,agency,amount,invoice_amount,approved_amount,invoice_id`.
Amounts are nonnegative rupees; dates are ISO dates. Names must identify the same
entity consistently. Invoice IDs may be blank, but then duplicate-invoice context
is unavailable. Additional fields are ignored. The normal anomaly upload does
not retain all invoice columns, so score the original CSV through this command.
Files are limited to 100,000 records; prediction files are never overwritten.

The output contains `synthetic_pattern_score` and `review_recommended`. The score
is an **uncalibrated synthetic-pattern estimate**, not a real-world fraud probability.
Scoring does not change the active dataset, anomaly rankings, or review history.

## How it learns and avoids leakage

The balanced logistic-regression baseline learns from ten numeric features:
amount, invoice/approval ratios, ratios to earlier vendor/agency payments,
earlier 30-day payment count, whether the invoice appeared on an earlier date,
and history-availability indicators. Ratios are capped at 100 for stability.

All contextual features use strictly earlier dates. Same-day payments cannot
influence each other's context; later validation/test payments cannot change
earlier training features. Context can update from earlier *unlabeled* payments
within validation/test, matching sequential processing. Scaling fits train only;
maximum validation F1 selects the threshold. Test labels never choose parameters.
The trained model is not refit after evaluation.

Classifier version 2 uses an optional ISO date in `cancelled_on`. A positive payment
has a cancellation signal only when that date is strictly earlier than the
payment date. Blank, same-day, or later dates do not supply that signal. Use a
trusted cancellation record that was available at payment time. Backfilled
dates can invalidate a real-world evaluation. The model still excludes outcome
flags, scenario names, and target labels from predictors.

New bundle imports train version 2. Previously imported datasets retain their
stored scores. To update those scores, import the original seven-file bundle
as a new dataset after deploying the updated code and confirming replacement.
Version 1 numeric artifacts remain compatible with the scoring command.

On the supplied held-out synthetic split, version 2 identified 60 of 60
cancellation cases, compared with 0 of 60 in version 1. Overall precision rose
from 96.2% to 98.3% and recall from 77.2% to 86.3%. Split-payment detection
fell from 79 to 56 of 109. This split had already been inspected to diagnose
the cancellation gap. A separate 50,000-row synthetic pack generated with seed
20261116 gave the following results on its 12,548 test payments. Neither model
was refit or retuned on this pack.

| Measure | Version 1 | Version 2 |
|---|---:|---:|
| Precision | 97.2% | 98.4% |
| Recall | 76.9% | 86.9% |
| Cancellation cases detected | 0/57 | 57/57 |
| Split payments detected | 64/89 | 43/89 |

Release verification still requires a production-like import and review smoke
test with MongoDB and the deployment proxy. Verify cancellation date provenance
and review performance against independently labeled records before use on real
payments.

This is a useful baseline, not a production fraud detector. Shared entities occur
across time periods; grouped unseen-entity evaluation, real verified outcomes,
event-time feature availability, calibration, drift monitoring, and operational
approval are still required before real-world decisions. Never treat a vendor
or agency with a flagged payment as proven dishonest.

## Verification

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest tests/test_supervised.py --no-cov
```

Tests check saved-model parity with sklearn, future/same-day leakage protection,
excluded outcome fields, split/label integrity, history boundaries, overwrite
protection, and authenticated evaluation access. Frontend tests cover the
evaluation, untrained, and retry states.
