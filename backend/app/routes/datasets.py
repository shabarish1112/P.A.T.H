from __future__ import annotations

import os
from typing import Annotated, Any

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, Query, Request, UploadFile
from fastapi import Path as ApiPath
from pymongo.database import Database
from starlette.concurrency import run_in_threadpool

from app.core.cache import CacheBackend
from app.core.config import Settings, get_settings
from app.core.security import require_role
from app.repositories.base import get_database
from app.schemas.auth import AuthUser
from app.schemas.datasets import DatasetDeleteResponse, DatasetListResponse, DatasetUploadResponse
from app.schemas.enums import Role
from app.services.audit_service import AuditService
from app.services.bundle_service import BundleService
from app.services.dataset_service import DatasetService
from app.services.dependencies import (
    get_audit_service,
    get_cache_dependency,
    get_dataset_service,
    get_model_service,
)
from app.services.model_service import ModelService

router = APIRouter(prefix='/datasets', tags=['Datasets'])


@router.post(
    '/bundle', status_code=201, summary='Validate seven files, train, score and activate a synthetic pack'
)
async def upload_bundle(
    request: Request,
    background_tasks: BackgroundTasks,
    files: Annotated[list[UploadFile], File()],
    actor: Annotated[AuthUser, Depends(require_role(Role.admin))],
    db: Annotated[Database[Any], Depends(get_database)],
    settings: Annotated[Settings, Depends(get_settings)],
    cache: Annotated[CacheBackend, Depends(get_cache_dependency)],
    audit: Annotated[AuditService, Depends(get_audit_service)],
    models: Annotated[ModelService, Depends(get_model_service)],
    confirm_replace: bool = False,
) -> dict[str, Any]:
    if os.environ.get('VERCEL') == '1':
        raise HTTPException(
            409,
            (
                'Seven-file classifier training requires a persistent local backend; '
                'hosted training is unavailable'
            ),
        )
    result = await run_in_threadpool(BundleService(db, settings, cache).ingest, files, actor, confirm_replace)
    audit.record(
        actor,
        'dataset.bundle.import',
        'dataset',
        result['dataset_id'],
        {'transactions': result['transactions'], 'files': len(result['files'])},
        request.state.request_id,
    )
    job = models.queue_automatic(result['dataset_id'], actor)
    if models.settings.model_execution_mode == 'inline':
        background_tasks.add_task(models.execute_automatic, job.job_id, actor)
    result['analysis_job'] = job.model_dump(mode='json')
    return result


@router.post(
    '/upload',
    response_model=DatasetUploadResponse,
    status_code=201,
    summary='Validate and activate a CSV dataset',
)
async def upload_dataset(
    request: Request,
    background_tasks: BackgroundTasks,
    file: Annotated[UploadFile, File(description='UTF-8 CSV')],
    actor: Annotated[AuthUser, Depends(require_role(Role.admin))],
    service: Annotated[DatasetService, Depends(get_dataset_service)],
    audit: Annotated[AuditService, Depends(get_audit_service)],
    models: Annotated[ModelService, Depends(get_model_service)],
    confirm_replace: Annotated[bool, Query(description='Required when replacing an active dataset')] = False,
) -> DatasetUploadResponse:
    result = await service.upload(file, request, actor, confirm_replace)
    audit.record(
        actor,
        'dataset.upload',
        'dataset',
        result.dataset_id,
        {'filename': result.filename, 'rows': result.rows_accepted},
        request.state.request_id,
    )
    job = models.queue_automatic(result.dataset_id, actor)
    if models.settings.model_execution_mode == 'inline':
        background_tasks.add_task(models.execute_automatic, job.job_id, actor)
    result.analysis_job = job
    return result


@router.get('', response_model=DatasetListResponse, summary='List datasets')
def list_datasets(
    _: Annotated[AuthUser, Depends(require_role(Role.analyst, Role.reviewer, Role.admin))],
    service: Annotated[DatasetService, Depends(get_dataset_service)],
) -> DatasetListResponse:
    return service.list_datasets()


@router.delete('/{dataset_id}', response_model=DatasetDeleteResponse, summary='Delete an inactive dataset')
def delete_dataset(
    dataset_id: Annotated[str, ApiPath(min_length=16, max_length=64, pattern=r'^[a-f0-9]+$')],
    request: Request,
    actor: Annotated[AuthUser, Depends(require_role(Role.admin))],
    service: Annotated[DatasetService, Depends(get_dataset_service)],
    audit: Annotated[AuditService, Depends(get_audit_service)],
) -> DatasetDeleteResponse:
    result = service.delete_dataset(dataset_id)
    audit.record(actor, 'dataset.delete', 'dataset', dataset_id, {}, request.state.request_id)
    return result
