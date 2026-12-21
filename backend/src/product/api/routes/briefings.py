"""Authenticated REST endpoints for structured briefings, proposals, feedback, approval, and fork."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Path, status

from product.api.dependencies import get_briefing_service, get_current_user
from product.api.schemas.briefings import (
    ApproveProposalResponse,
    BriefingResponse,
    BriefingWithJobResponse,
    CreateBriefingRequest,
    ForkBriefingRequest,
    JobAcceptedResponse,
    ProposalVersionResponse,
    SubmitFeedbackRequest,
)
from product.api.schemas.jobs import JobRunResponse
from product.application.briefing_service import BriefingService
from product.domain.briefings import (
    BriefingAlreadyApprovedError,
    BriefingNotFoundError,
    InvalidFeedbackError,
    ProposalNotFoundError,
    ProposalStateConflictError,
)
from product.domain.jobs import JobConflictError
from product.infrastructure.db.models.user import User

router = APIRouter(prefix="/api/v1/briefings", tags=["briefings"])


def _raise_http_for_domain_error(exc: Exception) -> None:
    if isinstance(exc, (BriefingNotFoundError, ProposalNotFoundError)):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    if isinstance(
        exc,
        (BriefingAlreadyApprovedError, ProposalStateConflictError, JobConflictError),
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    if isinstance(exc, InvalidFeedbackError):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc
    raise exc


@router.post(
    "",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=BriefingWithJobResponse,
)
async def create_briefing(
    payload: CreateBriefingRequest,
    current_user: User = Depends(get_current_user),
    briefing_service: BriefingService = Depends(get_briefing_service),
) -> BriefingWithJobResponse:
    """Cria um novo briefing em `PLANNING` e enfileira a geração da proposta `v1`."""
    try:
        briefing, job_run = await briefing_service.create_briefing(
            user_id=current_user.id,
            briefing_input=payload.to_contract_input(),
        )
    except Exception as exc:
        _raise_http_for_domain_error(exc)
        raise

    return BriefingWithJobResponse(
        briefing=BriefingResponse.model_validate(briefing),
        job=JobRunResponse.model_validate(job_run),
    )


@router.get("", response_model=list[BriefingResponse])
async def list_briefings(
    current_user: User = Depends(get_current_user),
    briefing_service: BriefingService = Depends(get_briefing_service),
) -> list[BriefingResponse]:
    """Lista os briefings pertencentes ao usuário autenticado."""
    briefings = await briefing_service.list_briefings(user_id=current_user.id)
    return [BriefingResponse.model_validate(b) for b in briefings]


@router.get("/{briefing_id}", response_model=BriefingResponse)
async def get_briefing(
    briefing_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    briefing_service: BriefingService = Depends(get_briefing_service),
) -> BriefingResponse:
    """Retorna os detalhes de um briefing do usuário autenticado."""
    try:
        briefing = await briefing_service.get_briefing(
            user_id=current_user.id,
            briefing_id=briefing_id,
        )
    except Exception as exc:
        _raise_http_for_domain_error(exc)
        raise

    return BriefingResponse.model_validate(briefing)


@router.post(
    "/{briefing_id}/fork",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=BriefingWithJobResponse,
)
async def fork_briefing(
    briefing_id: uuid.UUID,
    payload: ForkBriefingRequest | None = None,
    current_user: User = Depends(get_current_user),
    briefing_service: BriefingService = Depends(get_briefing_service),
) -> BriefingWithJobResponse:
    """Deriva um novo briefing independente em `PLANNING` sem alterar a origem."""
    overrides = payload.to_domain_overrides() if payload is not None else None
    try:
        forked, job_run = await briefing_service.fork_briefing(
            user_id=current_user.id,
            source_briefing_id=briefing_id,
            overrides=overrides,
        )
    except Exception as exc:
        _raise_http_for_domain_error(exc)
        raise

    return BriefingWithJobResponse(
        briefing=BriefingResponse.model_validate(forked),
        job=JobRunResponse.model_validate(job_run),
    )


@router.get("/{briefing_id}/proposals", response_model=list[ProposalVersionResponse])
async def list_proposals(
    briefing_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    briefing_service: BriefingService = Depends(get_briefing_service),
) -> list[ProposalVersionResponse]:
    """Lista todas as versões (`v1..vN`) de proposta de um briefing do usuário."""
    try:
        proposals = await briefing_service.list_proposals(
            user_id=current_user.id,
            briefing_id=briefing_id,
        )
    except Exception as exc:
        _raise_http_for_domain_error(exc)
        raise

    return [ProposalVersionResponse.model_validate(p) for p in proposals]


@router.post(
    "/{briefing_id}/proposals/{version_number}/feedback",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=JobAcceptedResponse,
)
async def submit_proposal_feedback(
    briefing_id: uuid.UUID,
    payload: SubmitFeedbackRequest,
    version_number: int = Path(..., ge=1),
    current_user: User = Depends(get_current_user),
    briefing_service: BriefingService = Depends(get_briefing_service),
) -> JobAcceptedResponse:
    """Envia feedback sobre a proposta `DRAFT` atual e enfileira revisão (`vN+1`)."""
    try:
        job_run = await briefing_service.submit_feedback(
            user_id=current_user.id,
            briefing_id=briefing_id,
            version_number=version_number,
            user_feedback=payload.user_feedback,
        )
    except Exception as exc:
        _raise_http_for_domain_error(exc)
        raise

    return JobAcceptedResponse(job=JobRunResponse.model_validate(job_run))


@router.post(
    "/{briefing_id}/proposals/{version_number}/approve",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=ApproveProposalResponse,
)
async def approve_proposal(
    briefing_id: uuid.UUID,
    version_number: int = Path(..., ge=1),
    current_user: User = Depends(get_current_user),
    briefing_service: BriefingService = Depends(get_briefing_service),
) -> ApproveProposalResponse:
    """Aprova a proposta `DRAFT` vigente, congela o briefing e enfileira a síntese."""
    try:
        briefing, proposal, job_run = await briefing_service.approve_proposal(
            user_id=current_user.id,
            briefing_id=briefing_id,
            version_number=version_number,
        )
    except Exception as exc:
        _raise_http_for_domain_error(exc)
        raise

    return ApproveProposalResponse(
        briefing=BriefingResponse.model_validate(briefing),
        proposal=ProposalVersionResponse.model_validate(proposal),
        job=JobRunResponse.model_validate(job_run),
    )
