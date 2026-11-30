from copy import deepcopy
from datetime import date

import pytest

from scripts.generate_government_ecosystem import generate, validate


def test_connected_government_foundation():
    cutoff = date(2026, 11, 26)
    records = generate(10, 42, cutoff)
    assert records == generate(10, 42, cutoff)
    broken = deepcopy(records)
    broken['payments'][0]['contract_id'] = 'missing'
    with pytest.raises(ValueError, match='reference'):
        validate(broken, cutoff)
    broken = deepcopy(records)
    broken['invoices'][0]['net_paise'] += 1
    with pytest.raises(ValueError, match='reconciliation'):
        validate(broken, cutoff)
