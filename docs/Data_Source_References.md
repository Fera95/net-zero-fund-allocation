# Data Source References

| Dataset | Publisher | URL | Version / Period | Date Accessed |
|---|---|---|---|---|
| GHG emissions | DESNZ | https://www.gov.uk/government/statistics/uk-local-authority-and-regional-greenhouse-gas-emissions-statistics-2005-to-2024 | 2005–2024 release | 14 Dec 2026 |
| Renewable electricity | DESNZ | https://www.gov.uk/government/statistics/regional-renewable-statistics | 2014–2025 release | 14 Dec 2026 |
| Waste collection | Defra | https://www.gov.uk/government/statistics/local-authority-collected-waste-management-annual-results | 2024/25 | 14 Dec 2026 |
| Local Authority District centroids (map plotting, Issue #15) | ONS Open Geography Portal | https://open-geography-portalx-ons.hub.arcgis.com/datasets/ons::local-authority-districts-may-2023-boundaries-uk-buc | May 2023 (LAD23CD) | 16 Dec 2026 |
| Optional extension dataset | TBD | TBD | TBD | Not yet decided |

## Notes
- GHG grain: LA Code × Year × Sub-sector × Gas. Key = `Local Authority Code`.
- Renewable grain: LA Code × Technology, split across 12 yearly sheets (2014–2025). Key = `Local Authority Code [note 1]`.
- Waste grain: Authority × Period × Question. No LA code column — join key is `Authority` (name), will need a name→code lookup.
- Boundary changes to handle in Silver: Cumbria/North Yorkshire 2023 reorg (new unitary authorities, incl. Cumberland Council); Somerset Waste Partnership → Somerset Council.