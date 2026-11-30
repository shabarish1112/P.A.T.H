# Geographic reference sources

Reviewed 26 November 2026.

- LGD describes itself as the authoritative directory of revenue and local-government entities and lists 28 states and 8 union territories. https://lgdirectory.gov.in/
- Ministry of Panchayati Raj explains separate revenue and local-government hierarchies. https://panchayat.gov.in/lgd/
- The OGD LGD catalog was accessible, but did not expose downloadable resource rows in the returned page. https://data.gov.in/catalog/local-government-directory-lgd

The LGD state-code report link could not be fetched in this environment because its session/CSRF link returned a cache miss. No complete official district/city/village export or licensed boundary file has been downloaded. The application therefore uses a clearly labeled curated state/UT fixture with null official codes. This fixture is not evidence of pan-India project coverage. No administrative boundary shapes or coordinates have been invented.

Selected historical dates have independent official provenance:

- Telangana, 2 June 2014. https://www.rbi.org.in/Scripts/NotificationUser.aspx?Id=8910
- Jammu and Kashmir UT and Ladakh UT, 31 October 2019. https://www.pib.gov.in/PressReleasePage.aspx?PRID=1590112
- Merged Dadra and Nagar Haveli and Daman and Diu UT, 26 January 2020. https://www.indiacode.nic.in/indiacode/handle/123456789/13079?view_type=browse

The fixture deliberately leaves unknown establishment dates null. Full historical predecessor records, district changes, renamings and geographic relationship validation are pending.
