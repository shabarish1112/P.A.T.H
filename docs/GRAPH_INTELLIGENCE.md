# Historical graph intelligence
GET /api/v1/forensics/graph/{contractor} reconstructs stored relationships known and effective by the chosen date. A contractor ego graph includes contract-backed agency/project/tender links and ownership-backed person/related-contractor links. Each edge retains actual evidence ID, kind and effective/recorded dates.

Degree, weighted degree, in/out degree, local degree centrality and connected components describe this bounded graph. Routine requests limit contract/ownership pages and each owner's related contractors. They do not load the national ecosystem or infer wrongdoing. The UI draws the first 30 nodes and lists the complete bounded edge evidence.

Missing JV/subcontract/account-token/official relationships are not invented. National betweenness, communities, all proposed node types and historical edge deletion intervals remain incomplete. Shared ownership is lawful context unless independent evidence establishes an issue.

