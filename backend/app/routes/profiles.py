from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response

from app.core.config import Settings, get_settings
from app.core.security import require_role
from app.repositories.base import get_database
from app.repositories.profiles import ProfileRepository
from app.repositories.settings import SettingsRepository, get_settings_repository
from app.schemas.auth import AuthUser
from app.schemas.enums import Role
from app.schemas.profiles import AssistantAnswer, AssistantRequest, EntityKind, EntityProfile, ProfileList
from app.services.assistant_service import AssistantService
from app.services.dependencies import get_transaction_service
from app.services.profile_service import ProfileService
from app.services.transaction_service import TransactionService

router = APIRouter(tags=['Profiles and investigation assistant'])
Reader = Annotated[AuthUser, Depends(require_role(Role.analyst, Role.reviewer, Role.admin))]


def get_profiles(settings: Annotated[SettingsRepository, Depends(get_settings_repository)]) -> ProfileService:
    return ProfileService(ProfileRepository(get_database()), settings)


@router.get('/profiles/{kind}', response_model=ProfileList)
def profiles(
    kind: EntityKind,
    _: Reader,
    response: Response,
    service: Annotated[ProfileService, Depends(get_profiles)],
    q: Annotated[str, Query(max_length=160)] = '',
    cursor: Annotated[str, Query(max_length=160)] = '',
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> ProfileList:
    response.headers['Cache-Control'] = 'private, no-store'
    return service.list(kind, q, cursor, limit)


@router.get('/profiles/{kind}/detail', response_model=EntityProfile)
def profile_detail(
    kind: EntityKind,
    _: Reader,
    response: Response,
    service: Annotated[ProfileService, Depends(get_profiles)],
    name: Annotated[str, Query(min_length=1, max_length=160)],
) -> EntityProfile:
    response.headers['Cache-Control'] = 'private, no-store'
    return service.detail(kind, name)


@router.post('/assistant/explain', response_model=AssistantAnswer)
def assistant(
    body: AssistantRequest,
    _: Reader,
    response: Response,
    profiles: Annotated[ProfileService, Depends(get_profiles)],
    transactions: Annotated[TransactionService, Depends(get_transaction_service)],
    settings_repo: Annotated[SettingsRepository, Depends(get_settings_repository)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> AssistantAnswer:
    response.headers['Cache-Control'] = 'private, no-store'
    return AssistantService(profiles, transactions, settings_repo, settings).explain(body)
