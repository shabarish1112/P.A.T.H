"""Read-only publication of the offline classifier's held-out evaluation."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pymongo.database import Database

from app.core.security import require_role
from app.ml.supervised import NOTICE
from app.repositories.base import get_database
from app.repositories.settings import SettingsRepository
from app.schemas.auth import AuthUser
from app.schemas.enums import Role

router = APIRouter(prefix='/models/supervised', tags=['Models'])
REPORT_PATH = Path(__file__).resolve().parents[3] / '.local/fraud-classifier/evaluation.json'


@router.get('/evaluation', summary='Read the separate synthetic classifier evaluation')
def evaluation(
    response: Response,
    _: Annotated[AuthUser, Depends(require_role(Role.analyst, Role.reviewer, Role.admin))],
    db: Annotated[Database[Any], Depends(get_database)],
) -> dict[str, Any]:
    response.headers['Cache-Control'] = 'private, no-store'
    dataset_id = SettingsRepository(db).get('active_dataset_id')
    trained = db.supervised_models.find_one({'dataset_id': dataset_id}) if dataset_id else None
    if trained:
        report = trained['evaluation']
        dataset = db.datasets.find_one({'dataset_id': dataset_id}) or {}
        return {
            'available': True,
            'dataset_id': dataset_id,
            'notice': NOTICE,
            'test': report['splits']['test'],
            'threshold': report['threshold'],
            'limitations': report['limitations'],
            'files': dataset.get('bundle_manifest', []),
            'source': 'active_bundle',
        }
    if not REPORT_PATH.is_file():
        return {'available': False, 'notice': NOTICE}
    try:
        report = json.loads(REPORT_PATH.read_text(encoding='utf-8'))
        return {
            'available': True,
            'notice': NOTICE,
            'test': report['splits']['test'],
            'threshold': report['threshold'],
            'limitations': report['limitations'],
            'source': 'offline_baseline',
        }
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise HTTPException(status_code=503, detail='Classifier evaluation is unavailable') from error


@router.get('/payments', summary='Browse scored payments in the active seven-file pack')
def payments(
    response: Response,
    _: Annotated[AuthUser, Depends(require_role(Role.analyst, Role.reviewer, Role.admin))],
    db: Annotated[Database[Any], Depends(get_database)],
    offset: Annotated[int, Query(ge=0, le=100000)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
    review_only: bool = True,
) -> dict[str, Any]:
    response.headers['Cache-Control'] = 'private, no-store'
    dataset_id = SettingsRepository(db).get('active_dataset_id')
    if not dataset_id or not db.supervised_models.find_one({'dataset_id': dataset_id}):
        return {'dataset_id': dataset_id, 'items': [], 'total': 0, 'notice': NOTICE}
    filt = {'dataset_id': dataset_id}
    if review_only:
        filt['supervised_prediction.review_recommended'] = True
    rows = list(
        db.transactions.find(
            filt,
            {
                '_id': 0,
                'transaction_id': 1,
                'vendor': 1,
                'agency': 1,
                'amount_paise': 1,
                'supervised_prediction': 1,
            },
        )
        .sort([('supervised_prediction.score', -1), ('transaction_id', 1)])
        .skip(offset)
        .limit(limit)
    )
    return {
        'dataset_id': dataset_id,
        'items': rows,
        'total': db.transactions.count_documents(filt),
        'notice': NOTICE,
    }
