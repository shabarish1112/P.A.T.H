"""Curated state/UT fixture; no invented official codes or administrative boundaries."""

NAMES = (
    'Andhra Pradesh',
    'Arunachal Pradesh',
    'Assam',
    'Bihar',
    'Chhattisgarh',
    'Goa',
    'Gujarat',
    'Haryana',
    'Himachal Pradesh',
    'Jharkhand',
    'Karnataka',
    'Kerala',
    'Madhya Pradesh',
    'Maharashtra',
    'Manipur',
    'Meghalaya',
    'Mizoram',
    'Nagaland',
    'Odisha',
    'Punjab',
    'Rajasthan',
    'Sikkim',
    'Tamil Nadu',
    'Telangana',
    'Tripura',
    'Uttar Pradesh',
    'Uttarakhand',
    'West Bengal',
    'Andaman and Nicobar Islands',
    'Chandigarh',
    'Dadra and Nagar Haveli and Daman and Diu',
    'Delhi',
    'Jammu and Kashmir',
    'Ladakh',
    'Lakshadweep',
    'Puducherry',
)
CHANGES = {
    'Telangana': (
        '2014-06-02',
        'Andhra Pradesh',
        'https://www.rbi.org.in/Scripts/NotificationUser.aspx?Id=8910',
    ),
    'Jammu and Kashmir': (
        '2019-10-31',
        'Jammu and Kashmir (former state)',
        'https://mha.gov.in/jammu-kashmir-ladakh-affairs',
    ),
    'Ladakh': (
        '2019-10-31',
        'Jammu and Kashmir (former state)',
        'https://www.pib.gov.in/PressReleasePage.aspx?PRID=1590112',
    ),
    'Dadra and Nagar Haveli and Daman and Diu': (
        '2020-01-26',
        None,
        'https://www.indiacode.nic.in/indiacode/handle/123456789/13079?view_type=browse',
    ),
}


def curated_regions() -> list[dict]:
    result = []
    for index, name in enumerate(NAMES):
        change = CHANGES.get(name)
        result.append(
            {
                'id': f'PATH-GEO-{index + 1:02d}',
                'name': name,
                'entity_type': 'state' if index < 28 else 'union_territory',
                'country': 'India',
                'official_lgd_code': None,
                'reference_source': 'https://lgdirectory.gov.in/',
                'reference_retrieval_date': '2026-11-26',
                'verification_status': 'curated_fixture_not_LGD_export',
                'effective_from': change[0] if change else None,
                'effective_to': None,
                'historical_date_verified': bool(change),
                'predecessor_name': change[1] if change else None,
                'historical_source': change[2] if change else None,
            }
        )
    return result
