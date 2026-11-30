# Historical reconstruction report

Implemented a shared historical query scope in app/government/history.py and applied it to ecosystem list and detail APIs. List endpoints support as_of, known_as_of, financial_year (starting year), date_from and date_to. Detail endpoints support as_of and known_as_of.

Validity intervals use inclusive effective_from and exclusive effective_to. known_as_of requires a recorded_at value no later than the knowledge date. Legacy records without recorded_at are excluded under that filter, because their historical availability cannot be established. Financial-year filtering covers 1 April through the following 31 March. Inverted explicit date ranges return 422.

Tests verify that future versions, late-recorded changes and rows with unknown recording dates are excluded. Existing immutable procurement records are filtered, but full contractor version reconstruction and replacement of base identity attributes from historical versions are pending. Current stored financial records have no comprehensive bitemporal change history.

The frontend keeps the selected as_of date on principal registry and related-record links. It does not yet expose the complete historical query scope or preserve all investigation context.


## National integration follow-up

Actual contractor versions now replace mutable identity context in profile summaries, with effective/known scope applied to related metrics, source sections and geographic labels. The national dataset has 3,000 versions and 16,000 annual/interim financial statements. A bounded timeline merges persisted source events with same-day cursor ordering and excludes future facts. Broad organization/director/status lifecycle simulation remains incomplete.
