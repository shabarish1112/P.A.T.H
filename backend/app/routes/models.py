from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Path, Request, Response, status

from app.core.security import require_role
from app.schemas.auth import AuthUser
from app.schemas.enums import Role
from app.schemas.models import ModelJobResponse, RunRequest
from app.services.audit_service import AuditService
from app.services.dependencies import get_audit_service, get_model_service
from app.services.model_service import ModelService

router = APIRouter(prefix='/models', tags=['Models'])


@router.get(
    '/automatic', response_model=ModelJobResponse | None, summary='Automatic analysis for the active dataset'
)
def automatic_status(
    response: Response,
    _: Annotated[AuthUser, Depends(require_role(Role.analyst, Role.reviewer, Role.admin))],
    service: Annotated[ModelService, Depends(get_model_service)],
) -> ModelJobResponse | None:
    response.headers['Cache-Control'] = 'private, no-store'
    return service.latest_automatic()


@router.post(
    '/automatic', response_model=ModelJobResponse, status_code=202, summary='Retry IF, EIF and DIF together'
)
def automatic_retry(
    background_tasks: BackgroundTasks,
    request: Request,
    actor: Annotated[AuthUser, Depends(require_role(Role.analyst, Role.reviewer, Role.admin))],
    service: Annotated[ModelService, Depends(get_model_service)],
    audit: Annotated[AuditService, Depends(get_audit_service)],
) -> ModelJobResponse:
    from fastapi import HTTPException

    dataset_id = service.settings_repo.get('active_dataset_id')
    import os

    if os.environ.get('VERCEL') == '1':
        raise HTTPException(
            409, 'Analysis requires a persistent local worker; hosted training is unavailable'
        )
    if not dataset_id:
        raise HTTPException(409, 'Upload a dataset first')
    current = service.latest_automatic()
    if current and current.status in ('queued', 'running'):
        return current
    job = service.queue_automatic(dataset_id, actor)
    try:
        audit.record(
            actor,
            'model.automatic.queued',
            'model_job',
            job.job_id,
            {'dataset_id': dataset_id},
            request.state.request_id,
        )
        if service.settings.model_execution_mode == 'inline':
            background_tasks.add_task(service.execute_automatic, job.job_id, actor)
    except Exception:
        service.models.update_job(job.job_id, status='failed', progress=100, message='Scheduling failed')
        raise
    return job


@router.post(
    '/run',
    response_model=ModelJobResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary='Queue one anomaly model run',
)
def run_model_job(
    body: RunRequest,
    background_tasks: BackgroundTasks,
    request: Request,
    actor: Annotated[AuthUser, Depends(require_role(Role.analyst, Role.reviewer, Role.admin))],
    service: Annotated[ModelService, Depends(get_model_service)],
    audit: Annotated[AuditService, Depends(get_audit_service)],
) -> ModelJobResponse:
    job = service.start_job(body, actor)
    try:
        audit.record(
            actor,
            'model.run.queued',
            'model_job',
            job.job_id,
            body.model_dump(mode='json'),
            request.state.request_id,
        )
        if service.settings.model_execution_mode == 'inline':
            background_tasks.add_task(service.execute_job, job.job_id, body, actor)
    except Exception:
        service.models.release_lock(job.job_id)
        service.models.update_job(job.job_id, status='failed', message='Scheduling failed')
        raise
    return job


@router.get('/jobs/{job_id}', response_model=ModelJobResponse, summary='Get model-job progress')
def get_model_job(
    job_id: Annotated[str, Path(min_length=16, max_length=64, pattern=r'^[a-f0-9-]+$')],
    _: Annotated[AuthUser, Depends(require_role(Role.analyst, Role.reviewer, Role.admin))],
    service: Annotated[ModelService, Depends(get_model_service)],
) -> ModelJobResponse:
    return service.get_job(job_id)


@router.post(
    '/jobs/{job_id}/cancel',
    response_model=ModelJobResponse,
    summary='Cancel at the next safe model checkpoint',
)
def cancel_model_job(
    job_id: Annotated[str, Path(min_length=16, max_length=64, pattern=r'^[a-f0-9-]+$')],
    request: Request,
    actor: Annotated[AuthUser, Depends(require_role(Role.admin))],
    service: Annotated[ModelService, Depends(get_model_service)],
    audit: Annotated[AuditService, Depends(get_audit_service)],
) -> ModelJobResponse:
    from fastapi import HTTPException

    row = service.get_job(job_id)
    if row.status not in ('queued', 'running'):
        raise HTTPException(409, 'Analysis has already finished')
    audit.record(actor, 'model.cancel_requested', 'model_job', job_id, {}, request.state.request_id)
    if row.status == 'queued':
        # Compare-and-set prevents cancelling a newly claimed job without setting its checkpoint flag.
        service.models.db.jobs.update_one(
            {'job_id': job_id, 'status': 'queued'},
            {'$set': {'status': 'failed', 'message': 'Cancelled before execution', 'cancel_requested': True}},
        )
    service.models.db.jobs.update_one(
        {'job_id': job_id, 'status': 'running'}, {'$set': {'cancel_requested': True}}
    )
    return service.get_job(job_id)
