from fastapi import APIRouter, Depends, HTTPException, Request, Response, status

from product.api.dependencies import (
    get_app_settings,
    get_auth_service,
    get_current_user,
)
from product.api.schemas.auth import LoginRequest, RegisterRequest, UserPublicResponse
from product.application.auth_service import AuthService
from product.config import Settings
from product.domain.auth import (
    DuplicateEmailError,
    InvalidCredentialsError,
    InvalidEmailError,
    RateLimitExceededError,
    WeakPasswordError,
)
from product.infrastructure.db.models.user import User

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


def _set_session_cookie(response: Response, raw_token: str, settings: Settings) -> None:
    response.set_cookie(
        key=settings.session_cookie_name,
        value=raw_token,
        max_age=settings.session_ttl_seconds,
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
        path="/",
    )


def _clear_session_cookie(response: Response, settings: Settings) -> None:
    response.delete_cookie(
        key=settings.session_cookie_name,
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
        path="/",
    )


@router.post(
    "/register",
    status_code=status.HTTP_201_CREATED,
    response_model=UserPublicResponse,
)
async def register(
    payload: RegisterRequest,
    response: Response,
    auth_service: AuthService = Depends(get_auth_service),
    settings: Settings = Depends(get_app_settings),
) -> UserPublicResponse:
    try:
        user, raw_token = await auth_service.register(
            name=payload.name,
            email=payload.email,
            password=payload.password,
        )
    except (InvalidEmailError, WeakPasswordError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc
    except DuplicateEmailError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    _set_session_cookie(response, raw_token, settings)
    return UserPublicResponse.model_validate(user)


@router.post(
    "/login",
    status_code=status.HTTP_200_OK,
    response_model=UserPublicResponse,
)
async def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    auth_service: AuthService = Depends(get_auth_service),
    settings: Settings = Depends(get_app_settings),
) -> UserPublicResponse:
    client_ip = request.client.host if request.client else "unknown"
    try:
        user, raw_token = await auth_service.login(
            email=payload.email,
            password=payload.password,
            client_ip=client_ip,
        )
    except RateLimitExceededError as exc:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=str(exc),
            headers={"Retry-After": str(exc.retry_after_seconds)},
        ) from exc
    except InvalidCredentialsError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
        ) from exc

    _set_session_cookie(response, raw_token, settings)
    return UserPublicResponse.model_validate(user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    request: Request,
    response: Response,
    _current_user: User = Depends(get_current_user),
    auth_service: AuthService = Depends(get_auth_service),
    settings: Settings = Depends(get_app_settings),
) -> Response:
    raw_token = request.cookies.get(settings.session_cookie_name)
    await auth_service.logout(raw_token=raw_token)
    _clear_session_cookie(response, settings)
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.get(
    "/me",
    status_code=status.HTTP_200_OK,
    response_model=UserPublicResponse,
)
async def get_me(
    current_user: User = Depends(get_current_user),
) -> UserPublicResponse:
    return UserPublicResponse.model_validate(current_user)
