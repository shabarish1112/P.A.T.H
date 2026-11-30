from app.government.geography import curated_regions


def test_curated_reference_has_explicit_provenance_and_selected_verified_dates():
    rows = curated_regions()
    assert len(rows) == 36
    assert sum(row['entity_type'] == 'state' for row in rows) == 28
    assert len({row['id'] for row in rows}) == 36
    telangana = next(row for row in rows if row['name'] == 'Telangana')
    assert telangana['effective_from'] == '2014-06-02'
    assert all(row['official_lgd_code'] is None for row in rows)
    assert all(row['verification_status'] == 'curated_fixture_not_LGD_export' for row in rows)
