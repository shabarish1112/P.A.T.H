# Synthetic documents

Open `/documents` or Document revisions in an intelligence profile. Register a document against an existing canonical entity or case; choose its category, issue date, classification and text. The API accepts 50 categories. The published seed contains 24,000 documents across nine categories, including contractor evidence, first-contract agreement/work-order/security and actual financial statements. It does not seed unrelated documents merely when a page opens.

Open a document to preview text, inspect history or download. Every preview/download verifies SHA-256 and the watermark `SYNTHETIC DEMONSTRATION — NOT AN OFFICIAL GOVERNMENT DOCUMENT.` Plain-text rendering avoids executable HTML. No genuine signatures, taxpayer identities or official verification seals are generated.

Allowed states: draft -> submitted -> pending verification -> verified/rejected; rejected or expired -> new corrected draft; verified -> superseded/expired/archived; superseded -> archived. Corrections append a revision. Previous revision links retain scoped context. Verified means within the simulation. Expiration is a recorded transition, not a background scheduler.

Analysts can read public documents; reviewers/admins can read internal/restricted documents and mutate documents. All routes enforce the selected dataset and historical scope. Preview/download writes an access audit event and uses no-store. Metadata access is authenticated but lacks a dedicated per-document access audit event. Text is persisted alongside metadata; PDFs are not pre-generated. Downloads are text files.

Outstanding: all transaction/invoice/measurement/payment-authority document chains, automatic expiration scheduling, comprehensive representative category coverage and metadata access-event logging. Existing generic Documents tabs expose original canonical source metadata; Document revisions opens the new lifecycle store.


Status: Level 2 remains partially complete. See LEVEL_2_COMPLETION_REPORT.md for outstanding acceptance criteria.
