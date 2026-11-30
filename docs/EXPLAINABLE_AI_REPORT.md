# Explainable observations
Each persisted detection records dataset, entity, observation date, detector/model version, feature schema, raw and validation-normalized score, threshold revision, priority, snapshot ID, context, missingness and stored supporting references.

The strongest observed training-median deviations provide contextual financial observations. These comparisons explicitly are not causal attributions, SHAP values or isolation-tree feature contributions. Missing values imputed for modeling are not presented as observed evidence. Related invoices/contracts/projects/contractors/agencies link to canonical stored records.

Correlation uses actual invoice or contract reference (otherwise entity ID) and observation month. Individual model alerts remain intact; group IDs identify shared evidence windows. Financial exposure is not summed across duplicate detections. More sophisticated multi-event correlation is not implemented. Existing Ollama integration remains an optional restricted evidence selector; no LLM assigns anomaly scores or makes findings.

