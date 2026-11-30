# Model registry and thresholds
POST /api/v1/forensics/jobs performs feature generation, training, chronological score evaluation and registration. Model records pin dataset/schema/configuration, seed, split counts/fingerprint, dependency versions, CPU environment, timings, checksum and JSON artifact size. Artifacts stay under the server-controlled ignored .local/forensic-artifacts directory; no model-upload endpoint exists.

Admin activation appends entity-grain revisions with previous_model_id. Activating a previously registered model performs research rollback; it does not delete models or alerts. Research-evaluated status means the workflow completed, not that detection efficacy or production quality passed a gate. Current poor labeled performance must not be represented as validated production detection.

Threshold preview uses validation scores; apply appends an expected-revision-controlled threshold version with a reason. Inference preserves earlier threshold detections and review decisions. JSON artifacts and Mongo metadata must be backed up together. Local artifact storage, bounded model lists and manual research approval require further deployment hardening.

