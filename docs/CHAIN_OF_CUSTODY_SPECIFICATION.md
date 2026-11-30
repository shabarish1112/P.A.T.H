# Chain of custody specification

Evidence registration freezes content SHA-256, source dataset/type/id/version, recorder and timestamp in the case revision chain. Manual verification, transfer and custody notes append through immutable commands. Accessing evidence and exporting reports additionally writes `investigation_custody`: dataset/case/evidence, sequence, actor, time, action, case revision, content checksum and previous event checksum. A compound unique index serializes each evidence journal; contention retries three times and fails closed with 409.

Runtime privileges permit insert/find, not update/delete, for custody/case/grant/policy records. Before access/export the current stored evidence snapshot checksum is verified. Reader exports cannot expose restricted evidence. Reports and ordinary GET access therefore create audit records intentionally.

This detects changes within the stored chains; it does not prevent a database superuser from rewriting an entire chain or establish legal non-repudiation. Independent immutable backups, external timestamping, key management and formal evidence policies remain production requirements. Journal pagination is bounded; the current UI initially loads 25 entries.
