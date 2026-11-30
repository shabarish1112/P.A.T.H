"""Validated, dataset-scoped seven-file import and supervised scoring."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import tempfile
import uuid
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from zipfile import BadZipFile, ZipFile

from fastapi import HTTPException, UploadFile
from pymongo.database import Database

from app.core.cache import CacheBackend
from app.core.config import Settings
from app.ml.supervised import NOTICE, features, probabilities, train
from app.repositories.datasets import DatasetRepository
from app.repositories.leases import LeaseRepository
from app.repositories.settings import SettingsRepository
from app.schemas.auth import AuthUser
from app.services.dataset_service import validate_csv_rows

FILES = (
    'transactions.csv',
    'vendors.csv',
    'agencies.csv',
    'transaction_labels.csv',
    'vendor_labels.csv',
    'agency_labels.csv',
    'temporal_splits.csv',
)


def unpack(files: list[UploadFile], max_bytes: int) -> dict[str, bytes]:
    """Read bounded input. Never extract uploaded paths or execute archive content."""
    if not files or len(files) > 7:
        raise ValueError('Select one ZIP or exactly seven CSV files')
    raw: dict[str, bytes] = {}
    total = 0
    for file in files:
        name = file.filename or ''
        if name in raw:
            raise ValueError('Duplicate filenames are not allowed')
        content = file.file.read(max_bytes - total + 1)
        total += len(content)
        if total > max_bytes:
            raise HTTPException(413, 'Combined upload exceeds the configured size limit')
        raw[name] = content
    if len(raw) == 1 and next(iter(raw)).lower().endswith('.zip'):
        expanded_limit = min(max_bytes * 4, 100 * 1024 * 1024)
        try:
            with ZipFile(io.BytesIO(next(iter(raw.values())))) as archive:
                entries = archive.infolist()
                if len(entries) > 10:
                    raise ValueError('ZIP contains too many entries')
                names = [entry.filename for entry in entries if not entry.is_dir()]
                parts = [name.split('/') for name in names]
                if any(
                    len(path) > 2 or any(piece in ('', '.', '..') for piece in path) or '\\' in '/'.join(path)
                    for path in parts
                ):
                    raise ValueError('ZIP contains unsafe or deeply nested paths')
                folders = {path[0] for path in parts if len(path) == 2}
                if len(folders) > 1 or (folders and any(len(path) == 1 for path in parts)):
                    raise ValueError('ZIP files must share a single folder')
                names = [path[-1] for path in parts]
                if len(names) != len(set(names)) or set(names) - set(FILES) - {'README.md', 'manifest.json'}:
                    raise ValueError('ZIP must contain only the seven CSVs and optional README/manifest')
                if sum(entry.file_size for entry in entries) > expanded_limit:
                    raise HTTPException(413, 'Expanded ZIP exceeds the allowed size')
                raw = {}
                for entry in entries:
                    name = entry.filename.split('/')[-1]
                    if name in FILES and not entry.is_dir():
                        with archive.open(entry) as handle:
                            raw[name] = handle.read(entry.file_size + 1)
        except (BadZipFile, RuntimeError, NotImplementedError) as error:
            raise ValueError('Invalid, encrypted, or unsupported ZIP file') from error
    if set(raw) != set(FILES):
        raise ValueError('Required filenames: ' + ', '.join(FILES))
    return raw


def parse_files(contents: dict[str, bytes], max_rows: int) -> dict[str, list[dict[str, str]]]:
    parsed = {}
    for name, data in contents.items():
        reader = csv.DictReader(io.StringIO(data.decode('utf-8-sig')))
        headers = reader.fieldnames or []
        if (
            not headers
            or len(headers) != len(set(headers))
            or any('.' in key or key.startswith('$') for key in headers)
        ):
            raise ValueError(f'{name}: invalid or duplicate CSV column names')
        rows: list[dict[str, str]] = []
        for row in reader:
            if len(rows) >= max_rows:
                raise HTTPException(413, f'{name} exceeds the row limit')
            if None in row or any(value is None or len(value) > 2000 for value in row.values()):
                raise ValueError(f'{name}: malformed row or oversized cell')
            rows.append(row)
        if not rows:
            raise ValueError(f'{name}: file is empty')
        parsed[name] = rows
    return parsed


def index(rows: list[dict[str, str]], key: str) -> dict[str, dict[str, str]]:
    result = {row[key]: row for row in rows}
    if len(result) != len(rows) or '' in result:
        raise ValueError(f'{key} must be nonempty and unique')
    return result


def validate_relationships(data: dict[str, list[dict[str, str]]]) -> None:
    transactions = data['transactions.csv']
    labels = index(data['transaction_labels.csv'], 'transaction_id')
    if index(transactions, 'transaction_id').keys() != labels.keys():
        raise ValueError('Transaction labels must match all payments exactly')
    counts: dict[str, Counter[str]] = {'vendor': Counter(), 'agency': Counter()}
    positives: dict[str, Counter[str]] = {'vendor': Counter(), 'agency': Counter()}
    for kind in ('vendor', 'agency'):
        plural = 'vendors' if kind == 'vendor' else 'agencies'
        masters = index(data[f'{plural}.csv'], f'{kind}_id')
        entity_labels = index(data[f'{kind}_labels.csv'], f'{kind}_id')
        if masters.keys() != entity_labels.keys():
            raise ValueError(f'{kind} labels must match the master file exactly')
        names = [row[f'{kind}_name'] for row in masters.values()]
        if len(names) != len(set(names)) or any(not name or name != name.strip() for name in names):
            raise ValueError(f'{kind} names must uniquely identify entities within the pack')
        for row in transactions:
            entity_id = row[f'{kind}_id']
            if entity_id not in masters or masters[entity_id][f'{kind}_name'] != row[kind]:
                raise ValueError(f'Payment {row["transaction_id"]}: {kind} ID/name does not match its master')
            counts[kind][entity_id] += 1
            target = labels[row['transaction_id']]['is_simulated_fraud'].lower()
            if target not in ('true', 'false', '1', '0'):
                raise ValueError('Transaction labels must be boolean')
            positives[kind][entity_id] += int(target in ('true', '1'))
        if masters.keys() != counts[kind].keys():
            raise ValueError(f'Every {kind} master must link to at least one payment')
        for key, label in entity_labels.items():
            expected = positives[kind][key] > 0
            if (
                int(label['transaction_count']) != counts[kind][key]
                or int(label['simulated_fraud_payment_count']) != positives[kind][key]
                or label['has_simulated_fraud_payment'].lower() not in ('true', 'false', '1', '0')
                or (label['has_simulated_fraud_payment'].lower() in ('true', '1')) != expected
            ):
                raise ValueError(f'{kind} label totals do not reconcile for {key}')


class BundleService:
    def __init__(self, db: Database[Any], settings: Settings, cache: CacheBackend):
        self.db, self.settings, self.cache = db, settings, cache

    def ingest(self, files: list[UploadFile], actor: AuthUser, confirm_replace: bool) -> dict[str, Any]:
        leases = LeaseRepository(self.db)
        dataset_id = uuid.uuid4().hex
        settings = SettingsRepository(self.db)
        if not leases.acquire('dataset_activation', dataset_id, 3600):
            raise HTTPException(409, 'Another dataset upload is in progress')
        if not leases.acquire('model_run', dataset_id, 3600):
            leases.release('dataset_activation', dataset_id)
            raise HTTPException(409, 'Wait for the current model run to finish')
        committed = False
        try:
            if settings.get('active_dataset_id') and not confirm_replace:
                raise HTTPException(409, 'Confirm replacement of the current active dataset')
            contents = unpack(files, self.settings.max_upload_mb * 1024 * 1024)
            data = parse_files(contents, min(self.settings.max_rows, self.settings.ml_max_rows, 100000))
            validate_relationships(data)
            normalized, total, issues = validate_csv_rows(
                contents['transactions.csv'].decode('utf-8-sig'), self.settings.ml_max_rows
            )
            if issues or total != len(normalized):
                raise ValueError(
                    'Every payment must pass CSV validation; '
                    + (issues[0].reason if issues else 'invalid rows')
                )
            with tempfile.TemporaryDirectory(prefix='path-pack-') as temporary:
                root = Path(temporary)
                for name, content in contents.items():
                    (root / name).write_bytes(content)
                report = train(root, root / 'trained')
                artifact = json.loads((root / 'trained/model.json').read_text(encoding='utf-8'))
            matrix = features(data['transactions.csv'])
            scores = probabilities(matrix, artifact)
            splits = index(data['temporal_splits.csv'], 'transaction_id')
            summaries: dict[str, dict[str, dict[str, Any]]] = {
                kind: defaultdict(
                    lambda: {
                        'payment_count': 0,
                        'review_count': 0,
                        'max_score': 0.0,
                        'notice': 'Aggregated payment signals, not an entity fraud probability.',
                    }
                )
                for kind in ('vendor', 'agency')
            }
            batch: list[dict[str, Any]] = []
            for row, original, score, inputs in zip(
                normalized, data['transactions.csv'], scores, matrix, strict=True
            ):
                signals = []
                if inputs[-1]:
                    signals.append(
                        'The supplied record shows a positive payment after the recorded cancellation date.'
                    )
                if inputs[6]:
                    signals.append('This vendor used the same invoice ID on an earlier payment date.')
                for position, comparison, key in (
                    (1, 'the supplied invoice amount', 'invoice_amount'),
                    (2, 'the supplied approved amount', 'approved_amount'),
                ):
                    if inputs[position] >= 2:
                        if float(original[key]) == 0:
                            signals.append(
                                f'The payment is positive but {comparison} is zero; '
                                'check the supplied record.'
                            )
                        else:
                            signals.append(
                                f'Payment is about {inputs[position]:.1f} times {comparison}; '
                                'ratios are capped at 100.'
                            )
                if inputs[5] >= 3:
                    signals.append(
                        f'This vendor received {int(inputs[5])} earlier payments in the preceding 30 days.'
                    )
                prediction = {
                    'score': float(score),
                    'review_recommended': bool(score >= artifact['threshold']),
                    'split': splits[str(row['transaction_id'])]['split'],
                    'notice': NOTICE,
                    'threshold': artifact['threshold'],
                    'signals': signals[:3],
                }
                batch.append({**row, 'dataset_id': dataset_id, 'supervised_prediction': prediction})
                for kind in ('vendor', 'agency'):
                    summary = summaries[kind][original[f'{kind}_id']]
                    summary['payment_count'] += 1
                    summary['review_count'] += int(prediction['review_recommended'])
                    summary['max_score'] = max(summary['max_score'], float(score))
                if len(batch) == 500:
                    self.db.transactions.insert_many(batch)
                    batch = []
            if batch:
                self.db.transactions.insert_many(batch)
            for kind in ('vendor', 'agency'):
                plural = 'vendors' if kind == 'vendor' else 'agencies'
                masters = [
                    {
                        'dataset_id': dataset_id,
                        'kind': plural,
                        'name': row[f'{kind}_name'],
                        'master': row,
                        'prediction_summary': summaries[kind][row[f'{kind}_id']],
                    }
                    for row in data[f'{plural}.csv']
                ]
                for start in range(0, len(masters), 500):
                    self.db.entity_masters.insert_many(masters[start : start + 500])
            for name, content in contents.items():
                for offset in range(0, len(content), 1024 * 1024):
                    self.db.bundle_chunks.insert_one(
                        {
                            'dataset_id': dataset_id,
                            'filename': name,
                            'offset': offset,
                            'content': content[offset : offset + 1024 * 1024],
                        }
                    )
            self.db.supervised_models.insert_one(
                {
                    'dataset_id': dataset_id,
                    'artifact': artifact,
                    'evaluation': report,
                    'created_at': datetime.now(UTC),
                }
            )
            manifest = [
                {
                    'filename': name,
                    'rows': len(data[name]),
                    'sha256': hashlib.sha256(contents[name]).hexdigest(),
                }
                for name in FILES
            ]
            self.db.datasets.insert_one(
                {
                    'dataset_id': dataset_id,
                    'filename': 'Seven-file training pack',
                    'row_count': len(normalized),
                    'created_by': actor.id,
                    'created_at': datetime.now(UTC),
                    'status': 'ready',
                    'bundle_manifest': manifest,
                }
            )
            if not leases.renew('dataset_activation', dataset_id, 3600) or not leases.renew(
                'model_run', dataset_id, 3600
            ):
                raise HTTPException(409, 'Import lease expired; retry the upload')
            settings.set('active_dataset_id', dataset_id)
            committed = True
            self.cache.invalidate('analytics:')
            self.cache.invalidate('transactions:')
            self.cache.invalidate('anomalies:')
            return {
                'dataset_id': dataset_id,
                'files': manifest,
                'transactions': len(normalized),
                'vendors': len(data['vendors.csv']),
                'agencies': len(data['agencies.csv']),
                'review_recommended': int((scores >= artifact['threshold']).sum()),
                'test': report['splits']['test'],
                'notice': NOTICE,
                'scope': 'Scores cover train, validation and test records; only test metrics are held out.',
            }
        except (ValueError, KeyError, UnicodeError, csv.Error) as error:
            raise HTTPException(422, f'Pack validation failed: {str(error)[:400]}') from error
        finally:
            if not committed:
                DatasetRepository(self.db).delete(dataset_id)
            leases.release('model_run', dataset_id)
            leases.release('dataset_activation', dataset_id)
