from collections.abc import Iterable
from urllib.parse import urlsplit

from fastapi.responses import JSONResponse
from starlette.requests import Request
from starlette.types import ASGIApp, Receive, Scope, Send

MUTATING_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})


def _extract_origin(value: str) -> str:
    parsed = urlsplit(value.strip())
    if not parsed.scheme or not parsed.netloc:
        return ""
    return f"{parsed.scheme.lower()}://{parsed.netloc.lower()}"


class CSRFOriginMiddleware:
    """Proteção complementar contra CSRF validando Origin/Referer em métodos mutáveis.

    Regras aplicadas a POST, PUT, PATCH e DELETE:
    - Se `Origin` (ou `Referer`) estiver presente, precisa pertencer às origens permitidas.
    - Se a requisição carregar cookie de sessão sem `Origin` nem `Referer`, é bloqueada
      (defesa em profundidade para sessões baseadas em cookie HttpOnly).
    """

    def __init__(
        self,
        app: ASGIApp,
        *,
        allowed_origins: Iterable[str],
        session_cookie_name: str,
    ) -> None:
        self._app = app
        self._allowed_origins = frozenset(
            _extract_origin(origin) for origin in allowed_origins if _extract_origin(origin)
        )
        self._session_cookie_name = session_cookie_name

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return

        request = Request(scope)
        if request.method not in MUTATING_METHODS:
            await self._app(scope, receive, send)
            return

        origin = request.headers.get("origin")
        referer = request.headers.get("referer")
        has_session_cookie = self._session_cookie_name in request.cookies

        if origin is not None:
            if _extract_origin(origin) not in self._allowed_origins:
                await self._reject(scope, receive, send, "Origem não autorizada (CSRF).")
                return
        elif referer is not None:
            if _extract_origin(referer) not in self._allowed_origins:
                await self._reject(scope, receive, send, "Referer não autorizado (CSRF).")
                return
        elif has_session_cookie:
            await self._reject(
                scope,
                receive,
                send,
                "Cabeçalho Origin ou Referer obrigatório para requisições autenticadas.",
            )
            return

        await self._app(scope, receive, send)

    @staticmethod
    async def _reject(scope: Scope, receive: Receive, send: Send, detail: str) -> None:
        response = JSONResponse(status_code=403, content={"detail": detail})
        await response(scope, receive, send)
