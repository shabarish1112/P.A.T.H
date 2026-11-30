"""Bounded historical fact graph; degree/components describe this subgraph only."""

from collections import defaultdict, deque
from typing import Any

from pymongo.database import Database

from app.government.forensic_features import known_scope


def graph(db: Database[Any], dataset: str, contractor: str, cutoff: str, limit: int = 100) -> dict[str, Any]:
    edges = []
    nodes: dict[str, dict[str, Any]] = {}

    def edge(
        source_kind: str,
        source: str,
        target_kind: str,
        target: str,
        relation: str,
        row: dict[str, Any],
        kind: str,
        weight: int = 1,
    ) -> None:
        start, end = source_kind + ':' + source, target_kind + ':' + target
        nodes[start] = {'id': start, 'kind': source_kind, 'entity_id': source}
        nodes[end] = {'id': end, 'kind': target_kind, 'entity_id': target}
        edges.append(
            {
                'source': start,
                'target': end,
                'relationship': relation,
                'weight': weight,
                'effective_from': row['effective_from'],
                'recorded_at': row.get('recorded_at'),
                'evidence': {'kind': kind, 'id': row['id']},
                'fact_status': 'stored',
            }
        )

    scope = known_scope(dataset, cutoff) | {'contractor_id': contractor}
    for row in db.ecosystem_contracts.find(scope, {'_id': 0}).sort('id', 1).limit(limit):
        for key, target_kind in [
            ('agency_id', 'agencies'),
            ('project_id', 'projects'),
            ('tender_id', 'tenders'),
        ]:
            if row.get(key):
                edge(
                    'contractors',
                    contractor,
                    target_kind,
                    row[key],
                    'awarded_contract',
                    row,
                    'contracts',
                    row.get('approved_paise', 0),
                )
    for row in db.ecosystem_ownership_relationships.find(scope, {'_id': 0}).sort('id', 1).limit(limit):
        person = row.get('person_id') or row.get('owner_id')
        if person:
            edge(
                'persons',
                person,
                'contractors',
                contractor,
                row.get('relationship_type', 'owns'),
                row,
                'ownership',
            )
            for related in db.ecosystem_ownership_relationships.find(
                known_scope(dataset, cutoff) | {'person_id': person}, {'_id': 0}
            ).limit(20):
                if related.get('contractor_id') != contractor:
                    edge(
                        'persons',
                        person,
                        'contractors',
                        related['contractor_id'],
                        'shared_owner',
                        related,
                        'ownership',
                    )
    adjacency: dict[str, set[str]] = defaultdict(set)
    weighted: dict[str, int] = defaultdict(int)
    incoming: dict[str, int] = defaultdict(int)
    outgoing: dict[str, int] = defaultdict(int)
    for row in edges:
        adjacency[row['source']].add(row['target'])
        adjacency[row['target']].add(row['source'])
        weighted[row['source']] += row['weight']
        weighted[row['target']] += row['weight']
        outgoing[row['source']] += 1
        incoming[row['target']] += 1
    unseen = set(nodes)
    components = []
    while unseen:
        queue, component = deque([min(unseen)]), []
        while queue:
            node = queue.popleft()
            if node not in unseen:
                continue
            unseen.remove(node)
            component.append(node)
            queue.extend(sorted(adjacency[node] & unseen))
        components.append(component)
    for key, node_data in nodes.items():
        node_data.update(
            degree=len(adjacency[key]),
            weighted_degree=weighted[key],
            in_degree=incoming[key],
            out_degree=outgoing[key],
            degree_centrality=len(adjacency[key]) / max(len(nodes) - 1, 1),
        )
    return {
        'nodes': list(nodes.values()),
        'edges': edges,
        'components': components,
        'as_of': cutoff,
        'dataset_id': dataset,
        'limit': limit,
        'bounded': True,
        'notice': (
            'Stored historical facts in a bounded contractor subgraph. Shared ownership is not '
            'evidence of wrongdoing; centrality is local, not national.'
        ),
    }
