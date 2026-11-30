"""Generate, validate or import a versioned government ecosystem dataset."""

import argparse
import json
from pathlib import Path

from app.government.simulation import simulate
from app.government.storage import import_directory, validate_directory


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['generate', 'validate', 'import', 'migrate', 'enrich'])
    parser.add_argument('--directory', type=Path)
    parser.add_argument('--dataset-id')
    parser.add_argument('--config', type=Path)
    parser.add_argument('--source', type=Path)
    args = parser.parse_args()
    if args.action == 'enrich':
        from app.db.mongo import get_db
        from app.government.lifecycle import enrich

        if not args.dataset_id:
            parser.error('--dataset-id is required for enrichment')
        print(json.dumps(enrich(get_db(), args.dataset_id), indent=2))
        return
    if args.directory is None:
        parser.error('--directory is required for this action')
    if args.action == 'migrate':
        from app.government.migration import migrate_national

        if args.source is None:
            parser.error('--source is required for migration')
        result = migrate_national(args.source, args.directory)
    elif args.action == 'generate':
        config = json.loads(args.config.read_text()) if args.config else {}
        result = simulate(args.directory, config)
    elif args.action == 'validate':
        result = validate_directory(args.directory)
        if not result['valid']:
            raise SystemExit(json.dumps(result))
    else:
        from app.db.mongo import get_db

        result = {'dataset_id': import_directory(get_db(), args.directory)}
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
