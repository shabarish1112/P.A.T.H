# Fund flow model
External edges represent actual eligible ledger transactions. Ordinary payments run agency → contractor; negative cash returns reverse direction and retain a signed net cash effect. Unknown accounts remain unknown.

Internal department → agency release edges come from stored release records and appear separately in the UI. They never add to external expenditure. Each edge links to a source registry record. Both edge lists are bounded; totals describe the selected scope rather than the visible page.

The current visualization is an expandable evidence-backed relationship list. It is not a full Sankey, inferred bank-account network or national graph-centrality engine. Missing intermediate accounts are not generated.

