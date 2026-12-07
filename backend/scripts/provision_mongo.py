"""Privileged bootstrap; never run with the application database identity."""

from pymongo.database import Database

from app.db.mongo import initialize_database


def provision_evaluator(database: Database, username: str, password: str) -> None:
    """Separate read-only protected-label identity, never used by feature/training queries."""
    privileges = [
        {
            'resource': {'db': database.name, 'collection': 'ecosystem_anomaly_ground_truth'},
            'actions': ['find'],
        }
    ]
    privileges.append(
        {'resource': {'db': database.name, 'collection': 'forensic_research_labels'}, 'actions': ['find']}
    )
    role = 'pathForensicEvaluator'
    command = 'updateRole' if database.command('rolesInfo', role)['roles'] else 'createRole'
    database.command(command, role, privileges=privileges, roles=[])
    roles = [{'role': role, 'db': database.name}]
    if database.command('usersInfo', username)['users']:
        database.command('updateUser', username, roles=roles)
    else:
        database.command('createUser', username, pwd=password, roles=roles)


def provision_database(database: Database, username: str, password: str) -> None:
    initialize_database(database)
    database.audit_logs.create_index([('created_at', -1)])
    database.audit_logs.create_index([('expire_at', 1)], expireAfterSeconds=0)
    collections = (
        'transactions',
        'anomalies',
        'reviews',
        'refresh_tokens',
        'users',
        'datasets',
        'model_runs',
        'jobs',
        'settings',
        'login_attempts',
        'locks',
        'entity_masters',
        'supervised_models',
        'bundle_chunks',
    )
    privileges: list[dict[str, object]] = [
        {
            'resource': {'db': database.name, 'collection': name},
            'actions': [
                'find',
                'insert',
                'update',
                'remove',
                'createIndex',
                'listIndexes',
                'createCollection',
                'collMod',
            ],
        }
        for name in collections
    ]
    privileges.extend(
        [
            {'resource': {'db': database.name, 'collection': ''}, 'actions': ['listCollections']},
            {
                'resource': {'db': database.name, 'collection': 'audit_logs'},
                'actions': ['find', 'insert', 'listIndexes'],
            },
        ]
    )
    for name in database.list_collection_names():
        if name.startswith('ecosystem_') and 'ground_truth' not in name:
            actions = ['find', 'listIndexes']
            if name in ('ecosystem_case_versions', 'ecosystem_document_versions'):
                actions.extend(['insert', 'createIndex'])
            privileges.append({'resource': {'db': database.name, 'collection': name}, 'actions': actions})
    for name in (
        'intelligence_cash',
        'intelligence_invoices',
        'intelligence_read_models',
        'forensic_research_records',
    ):
        privileges.append({'resource': {'db': database.name, 'collection': name}, 'actions': ['find']})
    for name in (
        'intelligence_feature_snapshots',
        'intelligence_exceptions',
        'forensic_features',
        'forensic_jobs',
        'forensic_alerts',
        'forensic_evaluations',
        'forensic_research_jobs',
        'forensic_research_benchmarks',
        'financial_detection_jobs',
        'financial_observations',
        'national_feature_snapshots',
    ):
        privileges.append(
            {
                'resource': {'db': database.name, 'collection': name},
                'actions': ['find', 'insert', 'update', 'createIndex', 'listIndexes'],
            }
        )
    privileges.append(
        {
            'resource': {'db': database.name, 'collection': 'intelligence_exception_reviews'},
            'actions': ['find', 'insert', 'createIndex', 'listIndexes'],
        }
    )
    for name in (
        'intelligence_risk_rules',
        'intelligence_risk_assessments',
        'forensic_models',
        'forensic_reviews',
        'forensic_activations',
        'forensic_thresholds',
        'forensic_research_reports',
        'forensic_experiments',
        'forensic_promotions',
        'investigation_versions',
        'investigation_grants',
        'investigation_policies',
        'investigation_custody',
        'investigation_parts',
    ):
        privileges.append(
            {
                'resource': {'db': database.name, 'collection': name},
                'actions': ['find', 'insert', 'createIndex', 'listIndexes'],
            }
        )
    command = 'updateRole' if database.command('rolesInfo', 'pathApplication')['roles'] else 'createRole'
    database.command(command, 'pathApplication', privileges=privileges, roles=[])
    roles = [{'role': 'pathApplication', 'db': database.name}]
    if database.command('usersInfo', username)['users']:
        database.command('updateUser', username, roles=roles)
    else:
        database.command('createUser', username, pwd=password, roles=roles)
