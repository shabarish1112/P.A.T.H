from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response

from app.core.security import require_role
from app.schemas.anomalies import AnomalyFilters, AnomalyListResponse
from app.schemas.auth import AuthUser
from app.schemas.enums import Role
from app.services.anomaly_service import AnomalyService
from app.services.dependencies import get_anomaly_service

router = APIRouter(prefix='/anomalies', tags=['Anomalies'])


@router.get('', response_model=AnomalyListResponse, summary='List Top-K anomalies for the active model run')
def list_anomalies(
    response: Response,
    _: Annotated[AuthUser, Depends(require_role(Role.analyst, Role.reviewer, Role.admin))],
    service: Annotated[AnomalyService, Depends(get_anomaly_service)],
    filters: Annotated[AnomalyFilters, Query()],
) -> AnomalyListResponse:
    response.headers['Cache-Control'] = 'private, no-store'
    return service.list(filters)


@router.get('/export', response_class=Response, summary='Export all matching screening observations')
def export_anomalies(
    _: Annotated[AuthUser, Depends(require_role(Role.analyst, Role.reviewer, Role.admin))],
    service: Annotated[AnomalyService, Depends(get_anomaly_service)],
    filters: Annotated[AnomalyFilters, Query()],
) -> Response:
    return Response(
        service.export(filters),
        media_type='text/csv',
        headers={
            'Content-Disposition': 'attachment; filename="path-screening-observations.csv"',
            'Cache-Control': 'private, no-store',
        },
    )
