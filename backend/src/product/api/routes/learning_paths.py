"""Authenticated REST endpoints for querying, executing, and archiving learning paths."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status

from product.api.dependencies import get_current_user, get_learning_path_service
from product.api.schemas.learning_paths import (
    LearningPathDetailResponse,
    LearningPathSummaryResponse,
    UpdateItemProgressRequest,
)
from product.application.learning_path_service import LearningPathService
from product.domain.learning_paths import (
    InvalidDeliverableError,
    LearningPathNotFoundError,
    LearningPathStateConflictError,
    SectionItemNotFoundError,
    SectionLockedError,
)
from product.infrastructure.db.models.user import User

router = APIRouter(prefix="/api/v1/learning-paths", tags=["learning-paths"])


def _raise_http_for_domain_error(exc: Exception) -> None:
    if isinstance(exc, (LearningPathNotFoundError, SectionItemNotFoundError)):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    if isinstance(exc, (LearningPathStateConflictError, SectionLockedError)):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    if isinstance(exc, InvalidDeliverableError):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc
    raise exc


@router.get("", response_model=list[LearningPathSummaryResponse])
async def list_learning_paths(
    briefing_id: uuid.UUID | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    learning_path_service: LearningPathService = Depends(get_learning_path_service),
) -> list[LearningPathSummaryResponse]:
    """Lista as trilhas sintetizadas do usuário autenticado (com filtro opcional por `briefing_id`)."""
    summaries = await learning_path_service.list_learning_paths(
        user_id=current_user.id,
        briefing_id=briefing_id,
    )
    return [LearningPathSummaryResponse.model_validate(s) for s in summaries]


@router.get("/{learning_path_id}", response_model=LearningPathDetailResponse)
async def get_learning_path(
    learning_path_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    learning_path_service: LearningPathService = Depends(get_learning_path_service),
) -> LearningPathDetailResponse:
    """Retorna os detalhes da trilha aplicando bloqueio sequencial server-side nas seções `LOCKED`."""
    try:
        detail = await learning_path_service.get_learning_path(
            user_id=current_user.id,
            learning_path_id=learning_path_id,
        )
    except Exception as exc:
        _raise_http_for_domain_error(exc)
        raise

    return LearningPathDetailResponse.model_validate(detail)


@router.patch(
    "/{learning_path_id}/items/{item_id}/progress",
    response_model=LearningPathDetailResponse,
)
async def update_item_progress(
    learning_path_id: uuid.UUID,
    item_id: uuid.UUID,
    payload: UpdateItemProgressRequest,
    current_user: User = Depends(get_current_user),
    learning_path_service: LearningPathService = Depends(get_learning_path_service),
) -> LearningPathDetailResponse:
    """Atualiza o progresso (`status`, `notes`, `deliverable_url`) de um item em seção `UNLOCKED`."""
    try:
        detail = await learning_path_service.update_item_progress(
            user_id=current_user.id,
            learning_path_id=learning_path_id,
            item_id=item_id,
            overrides=payload.to_domain_overrides(),
        )
    except Exception as exc:
        _raise_http_for_domain_error(exc)
        raise

    return LearningPathDetailResponse.model_validate(detail)


@router.post(
    "/{learning_path_id}/archive",
    response_model=LearningPathDetailResponse,
)
async def archive_learning_path(
    learning_path_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    learning_path_service: LearningPathService = Depends(get_learning_path_service),
) -> LearningPathDetailResponse:
    """Arquiva uma trilha `ACTIVE`, bloqueando novas atualizações de progresso."""
    try:
        detail = await learning_path_service.archive_learning_path(
            user_id=current_user.id,
            learning_path_id=learning_path_id,
        )
    except Exception as exc:
        _raise_http_for_domain_error(exc)
        raise

    return LearningPathDetailResponse.model_validate(detail)
