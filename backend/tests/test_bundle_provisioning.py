from unittest.mock import MagicMock

from scripts import provision_mongo


def test_bundle_grants_stay_collection_scoped_and_do_not_reset_passwords(monkeypatch):
    database = MagicMock()
    database.name = 'isolated_test'
    monkeypatch.setattr(provision_mongo, 'initialize_database', lambda db: None)
    database.command.side_effect = lambda command, *args, **kwargs: (
        {'roles': [{}]} if command == 'rolesInfo' else {'users': [{}]}
    )
    provision_mongo.provision_database(database, 'existing_app', 'unused-placeholder')
    role_call = next(call for call in database.command.call_args_list if call.args[0] == 'updateRole')
    privileges = role_call.kwargs['privileges']
    for name in ('entity_masters', 'supervised_models', 'bundle_chunks'):
        grant = next(item for item in privileges if item['resource']['collection'] == name)
        assert grant['resource']['db'] == 'isolated_test'
        assert set(grant['actions']) <= {
            'find',
            'insert',
            'update',
            'remove',
            'createIndex',
            'listIndexes',
            'createCollection',
            'collMod',
        }
    audit = next(item for item in privileges if item['resource']['collection'] == 'audit_logs')
    assert set(audit['actions']) == {'find', 'insert', 'listIndexes'}
    update = next(call for call in database.command.call_args_list if call.args[0] == 'updateUser')
    assert 'pwd' not in update.kwargs
    assert update.kwargs['roles'] == [{'role': 'pathApplication', 'db': 'isolated_test'}]
